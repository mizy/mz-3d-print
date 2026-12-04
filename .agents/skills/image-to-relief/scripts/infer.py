"""Depth Anything V2 Small worker; reads only trusted local model weights."""
import argparse
import os
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import numpy as np
import torch
from torch.nn import functional as F
from transformers import AutoModelForDepthEstimation

p = argparse.ArgumentParser()
p.add_argument("input", type=Path)
p.add_argument("output", type=Path)
p.add_argument("model", type=Path)
p.add_argument("device", choices=["auto", "cpu", "mps"])
p.add_argument("resolution", type=int)
args = p.parse_args()
device = args.device
if device == "auto":
    device = "mps" if torch.backends.mps.is_available() else "cpu"
if device == "mps" and not torch.backends.mps.is_available():
    p.error("Metal/MPS unavailable; use --device cpu or auto")
if device == "cpu":
    torch.set_num_threads(min(6, os.cpu_count() or 1))
model = AutoModelForDepthEstimation.from_pretrained(
    str(args.model.resolve()), local_files_only=True, trust_remote_code=False,
    use_safetensors=True,
).eval().to(device)
rgb = np.load(args.input, allow_pickle=False)
h, w = rgb.shape[:2]
scale = args.resolution / max(h, w)
shape = tuple(max(14, round(side * scale / 14) * 14) for side in (h, w))
x = torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).float() / 255
x = F.interpolate(x, size=shape, mode="bicubic", antialias=True, align_corners=False).clamp_(0, 1)
# Official checkpoint RGB normalization and ViT patch multiple.
mean = x.new_tensor([.485, .456, .406]).view(1, 3, 1, 1)
std = x.new_tensor([.229, .224, .225]).view(1, 3, 1, 1)
with torch.inference_mode():
    d = model(pixel_values=((x - mean) / std).to(device)).predicted_depth.to("cpu")
    d = F.interpolate(d[:, None], size=(h, w), mode="bicubic", align_corners=False)[0, 0]
np.save(args.output, d.numpy(), allow_pickle=False)
print(f"Depth Anything V2 Small | {device} | input {shape[1]}x{shape[0]}", flush=True)
