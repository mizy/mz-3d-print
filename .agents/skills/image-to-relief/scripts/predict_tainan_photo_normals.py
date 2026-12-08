from pathlib import Path
import argparse,json
from martine.score_normals import FIXTURE,MODEL,REVISION,MarigoldNormalsPipeline,sphere_check,torch,verify,digest
from PIL import Image,ImageOps
import numpy as np
ap=argparse.ArgumentParser(description='Frozen single-photo Marigold benchmark prediction on Apple MPS.')
ap.add_argument('release_root',type=Path)
ap.add_argument('checkpoint',type=Path)
ap.add_argument('out',type=Path)
ap.add_argument('--registration',type=Path,default=Path(__file__).resolve().parents[1]/'benchmarks/tainan-photo-registration-v1.json')
a=ap.parse_args()
d=a.release_root
out=a.out
out.mkdir(parents=True,exist_ok=True)
weights=a.checkpoint
verify(weights,json.loads(FIXTURE.read_text())['checkpoint_weights_sha256'])
torch.set_num_threads(3)
pipe=MarigoldNormalsPipeline.from_pretrained(weights,variant='fp16',torch_dtype=torch.float16,local_files_only=True,use_safetensors=True).to('mps')
pipe.set_progress_bar_config(disable=True)
def infer(image,size):
 with torch.inference_mode():
  return pipe(image,processing_resolution=size,num_inference_steps=4,ensemble_size=1,generator=torch.Generator(device='cpu').manual_seed(371),match_input_resolution=True,output_type='np').prediction[0].astype(np.float32)
axis=sphere_check(lambda im:infer(im,448))
data={}
reg=json.loads(a.registration.read_text())
for k in ('DSC04102','DSC04147'):
 p=d/'data/rti_images'/f'{k}.JPG'
 row=reg['frames'][k]
 assert digest(p)==row['sha256']
 # Uniform resize only; no perspective warp, crop or relighting before inference.
 im=ImageOps.exif_transpose(Image.open(p)).convert('RGB').resize(tuple(row['comparison_size']),Image.Resampling.LANCZOS)
 pp=infer(im,720)
 assert pp.shape==(1350,900,3) and np.isfinite(pp).all()
 np.save(out/f'{k}_marigold.npy',pp,allow_pickle=False)
 data[k]={'original_sha256':digest(p),'prediction_sha256':digest(out/f'{k}_marigold.npy')}
 print(k,flush=True)
(out/'marigold-prediction.json').write_text(json.dumps(dict(model=MODEL,revision=REVISION,seed=371,resolution=720,steps=4,ensemble=1,axis=axis,files=data),indent=2)+'\n')
