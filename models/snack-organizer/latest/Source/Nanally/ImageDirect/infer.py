"""No landmark or part coordinates: use a complete, unwarped orthographic crop."""
import os
os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1",PYTORCH_ENABLE_MPS_FALLBACK="1")
import sys,time
from pathlib import Path
import numpy as np,torch
from PIL import Image
from diffusers import MarigoldNormalsPipeline
model=Path.home()/'projects/mz-3d-print/.agents/skills/image-to-relief/.runtime/marigold-normals-probe/checkpoint'
im=Image.open('concept.png').convert('RGB').crop((62,655,732,842))
im.save('source.png')
torch.set_num_threads(3)
d='mps' if torch.backends.mps.is_available() else 'cpu'
pipe=MarigoldNormalsPipeline.from_pretrained(model,variant='fp16',torch_dtype=torch.float16 if d=='mps' else torch.float32,local_files_only=True,use_safetensors=True).to(d)
pipe.set_progress_bar_config(disable=True)
with torch.inference_mode():
 n=pipe(im,processing_resolution=720,num_inference_steps=4,ensemble_size=1,generator=torch.Generator(device='cpu').manual_seed(371),match_input_resolution=True,output_type='np').prediction[0].astype(np.float32)
assert n.shape==(*np.array(im).shape[:2],3) and np.isfinite(n).all()
np.save('normals.npy',n,allow_pickle=False)
Image.fromarray(np.uint8(np.clip(n*.5+.5,0,1)*255)).save('normals.png')
print(d,n.shape,flush=True)
