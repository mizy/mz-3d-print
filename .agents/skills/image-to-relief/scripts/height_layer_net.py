"""Direct eight-layer silhouette network; no scalar-depth input or post-quantization."""
import torch
from torch import nn
from torch.nn import functional as F

LEVELS = 8
ARCH = "direct-height-layers-v1"


def block(a, b, stride=1):
    return nn.Sequential(nn.Conv2d(a,b,3,stride,1), nn.GroupNorm(4,b), nn.SiLU(),
                         nn.Conv2d(b,b,3,1,1), nn.GroupNorm(4,b), nn.SiLU())


class HeightLayerNet(nn.Module):
    def __init__(self, continuous=False):
        super().__init__()
        self.full = block(3,16)
        self.half_encoder = block(16,24,2)
        self.quarter = block(24,32,2)
        self.context = block(32,32,2)
        self.decode = block(16+24+32+32+32,24)
        # Each plane has its own output neurons. The scalar head is an ablation.
        self.head = nn.Conv2d(24,1 if continuous else LEVELS,1)

    def forward(self, rgb):
        a = self.full(rgb)
        b = self.half_encoder(a)
        c = self.quarter(b)
        d = self.context(c)
        context = d.mean((-2,-1),keepdim=True).expand(-1,-1,*a.shape[-2:])
        up = lambda x: F.interpolate(x, size=a.shape[-2:], mode="bilinear", align_corners=False)
        return self.head(self.decode(torch.cat((a,up(b),up(c),up(d),context),1)))


def layer_loss(logits, labels, weight=None):
    """Exact bands plus an ordinal loss for the nested support masks."""
    p = logits.softmax(1)
    # At height k, material covers pixels on k or any higher band. Softmax
    # makes these cumulative masks nested even before the network is trained.
    survival = p.flip(1).cumsum(1).flip(1)[:,1:]
    layers = torch.arange(1,LEVELS,device=labels.device)[None,:,None,None]
    target = labels[:,None] >= layers
    categorical = F.cross_entropy(logits,labels,reduction="none")
    distance = (survival-target.to(survival)).abs().mean(1)
    total = categorical + 2.0*distance
    return total.mean() if weight is None else (total*weight).sum()/weight.sum()


def combine_layers(logits):
    """One printable top band per XY; no holes between any occupied layers."""
    labels = logits.argmax(1)
    k = torch.arange(LEVELS,device=labels.device)[None,:,None,None]
    probability = logits.softmax(1)
    return labels, labels[:,None] >= k, probability
