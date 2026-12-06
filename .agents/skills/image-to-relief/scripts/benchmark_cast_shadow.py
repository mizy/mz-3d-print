"""Measure false relief under a moving shadow with unchanged geometry."""
import argparse
import json
from pathlib import Path

import numpy as np


def shadow_masks(clear, shaded):
    blocked = (clear - shaded).mean(0)
    interior = np.zeros_like(blocked, dtype=bool)
    interior[16:-16, 16:-16] = True
    shadow = interior & (blocked > .08)
    reference = interior & (abs(blocked) < .008)
    if min(shadow.sum(), reference.sum()) <= 100:
        raise ValueError("Expected a distinct shadow and unshadowed reference")
    return shadow, reference


def measure(clear, shaded, shadow, reference):
    delta = shaded - clear
    delta -= np.median(delta[reference])
    signal = delta[shadow]
    return dict(
        shadow_median_delta_mm=float(np.median(signal)),
        shadow_abs_delta_p95_mm=float(np.percentile(abs(signal), 95)),
        unchanged_abs_delta_p95_mm=float(np.percentile(abs(delta[reference]), 95)),
        artificial_groove_fraction=float(np.mean(signal < -.005)),
        artificial_ridge_fraction=float(np.mean(signal > .005)),
    )


def main():
    from benchmark_gated_detail import setup, sha
    from benchmark_gradient_guard import gradient_guard
    from intuition_relief import input_rgb

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fixture", "labels", "model", "fit", "weights", "native_coarse", "native_detail", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output path")
    root = args.fixture
    infer = setup(args)

    def run(rgb):
        heights = infer(rgb)
        return (*heights, gradient_guard(*heights[1:])[0])

    clear = input_rgb(root / "clear.png", 240)
    base = run(clear)
    results, masks = {}, []
    for side in ("left", "right"):
        path = root / f"{side}.png"
        shaded = input_rgb(path, 240)
        shadow, reference = shadow_masks(clear, shaded)
        masks.append(shadow)
        results[side] = dict(
            image_sha256=sha(path),
            shadow_pixels=int(shadow.sum()),
            measures={k: measure(d0, d1, shadow, reference)
                      for k, d0, d1 in zip(("native", "prior", "gated", "guard"), base, run(shaded))},
        )
    if np.any(masks[0] & masks[1]):
        raise ValueError("Expected disjoint shadow positions")
    report = dict(
        method="camera-invisible-occluder-heldout-v1",
        geometry="identical flat plane at world Z=0",
        provenance="Blender-rendered diagnostic; no real-photo or physical millimeter label inferred",
        clear_sha256=sha(root / "clear.png"),
        checkpoint_sha256={k: sha(getattr(args, k)) for k in ("fit", "weights", "native_coarse", "native_detail")},
        results=results,
    )
    with args.output.open("x") as file:
        file.write(json.dumps(report, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
