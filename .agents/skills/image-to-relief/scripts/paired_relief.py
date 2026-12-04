"""Parametric relief / pigment counterfactuals, sharing exact planar layout and illumination."""
import numpy as np


def geometry(rng, x, y, family, flat=False):
    theta = rng.uniform(0, 2*np.pi)
    u = np.cos(theta)*x + np.sin(theta)*y - rng.uniform(-.20,.20)
    v = -np.sin(theta)*x + np.cos(theta)*y - rng.uniform(-.15,.15)
    length = rng.uniform(.34,.70)
    width = rng.uniform(.038,.088)
    if family == 'spline':
        c = rng.uniform(-.64,.64)*v*v+rng.uniform(-.36,.36)*v
        end = np.maximum(abs(v)-length,0)
        distance = np.hypot(u-c,end)
    elif family == 'wave':
        c = rng.uniform(.14,.25)*np.sin(rng.uniform(4,7)*v+rng.uniform(-1,1))
        end = np.maximum(abs(v)-length,0)
        distance = np.hypot(u-c,end)
    elif family == 'ring':
        angle = np.arctan2(u,v)
        distance = abs(np.hypot(u,v) - length*(.78+.15*np.cos(3*angle)))
    else:
        raise ValueError(f'Unknown geometry family: {family}')
    section = rng.choice(['rounded', 'v', 'u'] if family=='spline' else ['rounded','u'])
    ratio = distance/width
    if section == 'rounded':
        shape = .5+.5*np.cos(np.pi*np.minimum(1,ratio))
    elif section=='v':
        shape = np.maximum(0,1-ratio)
    else:
        shape = np.clip((1-ratio)/.45,0,1)
    # Millimetre-valued cross section below a shared curved blank.
    base = np.zeros_like(x) if flat else rng.uniform(.1,1.1)*np.exp(
        -((x-rng.uniform(-.35,.35))**2/.48 + (y-rng.uniform(-.35,.35))**2/.58))
    pigment = np.clip(rng.uniform(.40,.87) + rng.uniform(0,.034) *
                      np.sin(rng.uniform(9,30)*u+rng.uniform(-18,18)*v),.16,.98)
    return base,pigment,shape


def make_pair(seed, x, y, style_func, render_func, detail_limit,
              family='spline', lighting='upper-left', flat=False):
    rng = np.random.default_rng(seed)
    base, pigment, shape = geometry(rng,x,y,family,flat)
    style = style_func(rng,lighting)
    # Reflectance remains independent from physical depth, including dirty grooves.
    depth = rng.uniform(.13,detail_limit)
    ink = rng.uniform(.12,.68)
    groove_ink = rng.uniform(0,.32) if rng.random()<.4 else 0
    # Use the exact same noise as well; avoid training on rendering artifacts.
    noise_seed = int(rng.integers(2**32))
    masks = shape>.58
    if not masks.any():
        raise RuntimeError('No raster samples in motif center')
    rows=[]
    for sign, darkness in ((-1,groove_ink),(1,0),(0,ink),(0,0)):
        delta = sign*depth*shape
        rgb=render_func(base+delta,pigment*(1-darkness*shape),
                        np.random.default_rng(noise_seed),style)
        rows.append((rgb,(delta/detail_limit)[None].astype(np.float32),masks))
    return rows
