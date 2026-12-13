"""Prompt segmenter on the exact approved crop. Point prompts select regions;
no outline coordinates or drawn facial features are used in geometry.
"""
from pathlib import Path
import os,json
import torch,numpy as np
from PIL import Image,ImageDraw
from transformers import SamModel, SamProcessor
image=Image.open('source.png').convert('RGB')
id='facebook/sam-vit-base'
r=Path.home()/'.cache/huggingface/hub/models--facebook--sam-vit-base'
model=SamModel.from_pretrained(id,use_safetensors=True)
p=SamProcessor.from_pretrained(id)
dev='mps' if torch.backends.mps.is_available() else 'cpu'
model=model.to(dev).eval()
enc=p(images=image,return_tensors='pt')
sz=enc['original_sizes']
if 'reshaped_input_sizes' in enc: res=enc['reshaped_input_sizes']
else: res=torch.tensor([[round(image.height*1024/image.width),1024]])
with torch.inference_mode(): emb=model.get_image_embeddings(enc['pixel_values'].to(dev))
# Each prompt is a few interior/exterior clicks on the original image.
# Whole character, face, and hair prompts are separate; retain exact boundary
# pixels from the decoder rather than making a polygon from these points.
prompts={
'character':[[[290,118],[403,131],[420,69],[284,34],[179,127],[488,153]],[[152,65],[543,82],[581,122],[102,96],[240,39],[490,16]]],
'face':[[[405,126],[428,139],[403,151],[448,118],[417,103],[404,84]],[[362,107],[392,53],[472,133],[454,161],[435,86],[339,145],[312,118],[470,89]]],
'hair':[[[297,102],[348,86],[405,60],[435,69],[223,122],[182,157],[487,151]],[[396,134],[449,142],[407,87],[465,121],[100,96],[540,80],[442,155]]],
'far_hair':[[[476,75],[490,100],[499,139],[491,160]],[[460,119],[445,106],[535,112],[466,143],[474,32]]],
'ears':[[[281,23],[480,42]],[[315,40],[449,57],[545,70],[264,17]]],
'eye_and_lens':[[[401,85],[418,96],[397,94],[435,106]],[[385,67],[417,66],[381,105],[447,97],[392,118],[407,60]]],
'far_lens':[[[460,107],[469,118],[463,122]],[[474,97],[484,112],[445,126],[484,128],[451,93]]]
}
plate=np.asarray(image)/255
out={}
for name,(pos,neg) in prompts.items():
 a=p(images=image,input_points=[[pos+neg]],input_labels=[[[1]*len(pos)+[0]*len(neg)]],return_tensors='pt')
 with torch.inference_mode():
  r=model(image_embeddings=emb,input_points=a['input_points'].to(device=dev,dtype=torch.float32),input_labels=a['input_labels'].to(dev),multimask_output=True)
 masks=p.image_processor.post_process_masks(r.pred_masks.cpu(),sz,res,binarize=False)[0][0].numpy()
 print(name,r.iou_scores.cpu().numpy().tolist(),[(m>0).sum().item() for m in masks],flush=True)
 out[name]=masks
 np.savez_compressed('sam-masks.npz',**out)
# View the options as transparently labelled masks before committing to geometry.
rows=[]
palette={'character':(80,140,243),'face':(255,164,80),'hair':(56,195,152),'far_hair':(214,109,213),'ears':(255,96,96),'eye_and_lens':(251,190,74),'far_lens':(255,132,91)}
board=Image.new('RGB',(1154,1150),'#f8f7f4');d=ImageDraw.Draw(board)
for row,(name,masks) in enumerate(out.items()):
 d.text((16,row*160+4),name,fill='#242420')
 for j,m in enumerate(masks):
  rgb=plate.copy();mask=m>0
  rgb[mask]=.42*rgb[mask]+.58*np.array(palette[name])/255
  img=Image.fromarray(np.uint8(rgb*255));img=img.crop((45,0,565,187)).resize((370,133))
  board.paste(img,(15+377*j,row*160+22))
board.save('sam-board.jpg',quality=92)
