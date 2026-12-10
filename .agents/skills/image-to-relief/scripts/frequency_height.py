"""Explicit image-frequency routes to three signed geometry maps and eight height bands."""
import math
import torch
from torch import nn
from torch.nn import functional as F
from height_layer_net import LEVELS, block

ARCH="frequency-to-eight-height-v1"


def blur(x,sigma):
    r=math.ceil(3*sigma)
    t=torch.arange(-r,r+1,dtype=x.dtype,device=x.device)
    k=(-.5*(t/sigma)**2).exp()
    k=(k/k.sum()).repeat(x.shape[1],1,1)
    y=F.conv2d(F.pad(x,(r,r,0,0),mode="reflect"),k[:,None],groups=x.shape[1])
    return F.conv2d(F.pad(y,(0,0,r,r),mode="reflect"),k[:,None].transpose(-1,-2),groups=x.shape[1])


def bands(x):
    n=min(x.shape[-2:])
    fine=blur(x,n*.015)
    coarse=blur(x,n*.071)
    return coarse,fine-coarse,x-fine


class FrequencyHeight(nn.Module):
    def __init__(self,split=True):
        super().__init__()
        self.split=split
        self.low=nn.Sequential(block(3,16,2),block(16,16,2),block(16,16))
        self.medium=block(3+16,16,2)
        self.high=block(3+16+16,12)
        self.lift=nn.Conv2d(16,1,1)
        self.form=nn.Conv2d(16,1,1)
        self.detail=nn.Conv2d(12,1,1)
        # Fine-scale RGB has no free path to the printed layers: it must pass
        # through a supervised signed geometry map.
        self.layers=nn.Sequential(block(16+3,16),nn.Conv2d(16,LEVELS,1))

    def forward(self,rgb):
        a,b,c=bands(rgb) if self.split else (rgb,rgb,rgb)
        up=lambda x:F.interpolate(x,size=rgb.shape[-2:],mode="bilinear",align_corners=False)
        lo=up(self.low(a))
        mid=up(self.medium(torch.cat((2*b if self.split else b,lo),1)))
        hi=self.high(torch.cat((4*c if self.split else c,lo,mid),1))
        maps=torch.cat((self.lift(lo).sigmoid(),.40*self.form(mid).tanh(),.24*self.detail(hi).tanh()),1)
        return self.layers(torch.cat((lo,maps),1)),maps
