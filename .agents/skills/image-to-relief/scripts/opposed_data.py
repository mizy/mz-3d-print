"""Opposite-light training data with independent geometry/albedo counterfactuals."""
import numpy as np
from paired_relief import geometry

CLASSES = ('blank', 'paint_only', 'groove', 'painted_groove')
SECTOR = np.pi / 6  # centered at 0 or 180°, never seen in training


def opposite_scene(seed, x, y, render, *, family, held_light=False, flat=False):
    rng = np.random.default_rng(seed)
    base, pigment, path = geometry(rng, x, y, family, flat)
    theta = rng.uniform(-SECTOR, SECTOR) if held_light else rng.uniform(SECTOR, np.pi-SECTOR)
    if rng.random() < .5:
        theta += np.pi
    elevation = rng.uniform(.40,.77)
    cos, sin = np.cos(theta), np.sin(theta)
    lx, ly, lz = cos*np.cos(elevation),sin*np.cos(elevation),np.sin(elevation)
    tint = rng.uniform(.64,1.16,3)
    ambient, gamma = rng.uniform(.16,.41),rng.uniform(.83,1.35)
    dark = rng.uniform(.16,.68)
    depth = rng.uniform(.13,.32)
    # All four scenes share paint footprint, nominal thickness, light/exposure, and noise.
    noise = rng.integers(2**32,size=2)
    out=[]
    for groove, paint in ((False,False),(False,True),(True,False),(True,True)):
        dz = -depth*path if groove else np.zeros_like(path)
        surface = base+dz
        ink = pigment*(1-dark*path) if paint else pigment
        a,b = [render(surface,ink,np.random.default_rng(noise[i]),(s*lx,s*ly,lz,tint,ambient,gamma))
               for i,s in enumerate((1,-1))]
        out.append((np.stack((a,b)), np.float32(dz), path>.56, float(theta)))
    return out
