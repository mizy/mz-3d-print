"""Read verified local MoGe-2 ONNX normals; no download or image upload."""
import argparse
import hashlib
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F

PIN = '24eacb5dc7a2c54c7bc98f7de085ffbed79ad006ea5b664c2c2cdc02ff3a52f0'

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('weights',type=Path)
    args=p.parse_args()
    with args.weights.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=PIN:
            p.error('MoGe-2 ONNX SHA-256 differs from the published artifact')
    try:
        import onnxruntime as ort
    except ImportError:
        p.error('Install onnxruntime in the inference environment for this optional backend')
    image=np.load(args.input,allow_pickle=False)
    ih,iw=image.shape[:2]
    scale=518/max(ih,iw)
    h,w=(max(28,round(v*scale)) for v in (ih,iw))
    rgb=F.interpolate(torch.tensor(image.transpose(2,0,1).copy())[None].float()/255,
                      size=(h,w), mode='bilinear',align_corners=False,antialias=True).numpy()
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=4
    opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(args.weights),sess_options=opts,providers=['CPUExecutionProvider'])
    normal,mask=session.run(['normal','mask'],{'image':rgb,'num_tokens':np.asarray(1200,dtype=np.int64)})
    if normal.shape!=(1,h,w,3) or mask.shape!=(1,h,w):
        p.error(f'Unexpected MoGe output shapes: {normal.shape}, {mask.shape}')
    with args.output.open('xb') as f:
        np.save(f,np.concatenate((normal[0],mask[0,:,:,None]),axis=-1),allow_pickle=False)

if __name__=='__main__':
    main()
