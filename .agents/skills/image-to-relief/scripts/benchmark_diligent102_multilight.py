"""Multi-light diagnostic for the same fixed 3–20 px support; not a single-image method."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.io import loadmat
from scipy.ndimage import distance_transform_edt, gaussian_filter

from benchmark_concrete_pores import check
from benchmark_diligent102_details import score, slopes


def select_ring(lights):
    angles = np.arange(6) * np.pi / 3.
    targets = np.stack([np.cos(angles) * np.sqrt(1 - .65**2),
                        np.sin(angles) * np.sqrt(1 - .65**2), np.full(6, .65)], axis=-1)
    return np.argmax(targets @ lights.T, axis=1)


def solve(lights, linear, raw):
    """Least squares per valid-light bitset; excluded pixels get a labeled all-light fallback."""
    good = (raw.min(axis=-1) > 5) & (raw.max(axis=-1) < 250)
    patterns = (good * (1 << np.arange(len(lights)))).sum(axis=-1)
    fit = linear @ np.linalg.pinv(lights).T
    reliable = np.zeros(patterns.shape, dtype=bool)
    for flags in np.unique(patterns):
        use = ((flags >> np.arange(len(lights))) & 1).astype(bool)
        if use.sum() < 3 or np.linalg.cond(lights[use]) > 4:
            continue
        region = patterns == flags
        fit[region] = linear[region][:, use] @ np.linalg.pinv(lights[use]).T
        reliable[region] = True
    norm = np.linalg.norm(fit, axis=-1, keepdims=True)
    return fit / np.maximum(norm, 1e-12), reliable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("base_fixture", type=Path)
    parser.add_argument("ring_fixture", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    base = json.loads(args.base_fixture.read_text())
    ring = json.loads(args.ring_fixture.read_text())
    for rel, sha in {**base["source_sha256"], **ring["source_sha256"]}.items():
        check(args.data / rel, sha)
    results = {}
    for shape in base["shapes"]:
        d = args.data / shape
        names = (d / "filenames.txt").read_text().split()
        lights = np.loadtxt(d / "light_directions.txt")
        lights /= np.linalg.norm(lights, axis=-1, keepdims=True)
        indices = select_ring(lights)
        photos = [names[i] for i in indices]
        if len(set(photos)) != 6 or photos != ring["frames"][shape]:
            raise ValueError(f"Unexpected ring: {shape}")
        lights = lights[indices]
        intensity = np.loadtxt(d / "light_intensities.txt")[indices]
        if intensity.shape != (6, 3) or not np.all(np.isfinite(intensity) & (intensity > 0)):
            raise ValueError(f"Bad light intensities: {shape}")
        rgb = np.stack([np.asarray(Image.open(d / p).convert("RGB")) for p in photos], axis=-2)
        # Scientific capture: use stored values, no fitted response curve or shape prior.
        gray = (rgb.astype(float) / (255. * intensity)).mean(axis=-1)
        pred, reliable = solve(lights, gray, rgb)
        gt = loadmat(d / "Normal_gt.mat")["Normal_gt"]
        mask = np.asarray(Image.open(d / "mask.png"), dtype=bool)
        valid = mask & (gt[..., 2] > .5)
        interior = distance_transform_edt(valid) > 60
        measured = slopes(gt, valid)
        magnitude = np.linalg.norm(measured, axis=-1)
        support = interior & (magnitude >= np.quantile(magnitude[interior], .8))
        reliable_detail = support & reliable & (gaussian_filter((valid & ~reliable).astype(float), 20) < .01)
        recovered = slopes(pred, valid)
        outcomes = dict(least_squares_full_support=score(recovered[support], measured[support])[0],
                        least_squares_reliable_support=(score(recovered[reliable_detail], measured[reliable_detail])[0]
                                                        if reliable_detail.any() else None))
        for p in base["shapes"][shape]:
            frozen = base["prediction"]["files"][f"{shape}/{p}"]["normal_sha256"]
            normal = np.load(check((d / p).with_suffix(".npy"), frozen), allow_pickle=False)
            outcomes["marigold_" + p + "_full_support"] = score(slopes(normal, valid)[support], measured[support])[0]
        results[shape] = dict(frames=photos, ring_condition=float(np.linalg.cond(lights)),
                              full_support_pixels=int(support.sum()), reliable_support_pixels=int(reliable_detail.sum()),
                              reliable_fraction=float(reliable_detail.sum() / support.sum()), scores=outcomes)
    with args.output.open("x") as f:
        f.write(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
