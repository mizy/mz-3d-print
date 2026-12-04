"""Rectify the exact accepted front and right-side reference planes."""
import argparse
from PIL import Image
from pathlib import Path
from skimage.transform import ProjectiveTransform,warp
import numpy as np
parser=argparse.ArgumentParser();parser.add_argument('--design', type=Path, default=Path(__file__).resolve().parents[2]/'Design');parser.add_argument('--out', type=Path, required=True);args=parser.parse_args()
base=args.design
args.out.mkdir(parents=True,exist_ok=True)
faces={
'B-front':('Museum_Inspired_Concepts.png',[(393,449),(624,451),(625,580),(393,580)],(740,480)),
'B-side':('Museum_Inspired_Concepts.png',[(628,448),(803,178),(803,294),(628,581)],(1000,290)),
'D-front':('D_Sanxingdui_Bronze_Bird_Framed.png',[(239,412),(639,420),(639,625),(241,614)],(740,480)),
'D-side':('D_Sanxingdui_Bronze_Bird_Framed.png',[(653,426),(1003,102),(1003,291),(653,622)],(1000,290)),
}
for key,(f,pts,(w,h)) in faces.items():
 im=np.asarray(Image.open(base/f).convert('RGB'))
 scales=np.array([1536/1150,1024/766])
 p=ProjectiveTransform.from_estimate(np.array([(0,0),(w-1,0),(w-1,h-1),(0,h-1)]),np.array(pts)*scales)
 out=(warp(im,p,output_shape=(h,w))*255+.5).astype('uint8')
 Image.fromarray(out).save(args.out/f'rect-{key}.png')
