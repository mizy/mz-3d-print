"""Read exported STLs from known relief heights to separate meshing and Z quantization from inference."""
import argparse
import json
from pathlib import Path

import numpy as np

from benchmark_plate import evaluate
from export_height_layers import compose
from relief import quantize_height_field, write_stl

BASE_MM = 1.6
SPAN_MM = 1.4
LEVELS = 8


def fixed_mm_bands(height_mm, base=BASE_MM, span=SPAN_MM):
    """Place nominal zero on a grid level, reserving space below it for a measured valley."""
    step = span / (LEVELS - 1)
    anchor = int(np.ceil(max(0., -float(np.min(height_mm))) / step - 1e-10))
    if anchor > LEVELS - 1 or height_mm.max() > (LEVELS - 1 - anchor) * step + 1e-10:
        raise ValueError("Known geometry does not fit the available physical levels")
    return np.floor(height_mm / step + anchor + .5).astype(np.intp), base + anchor * step


def oracle(truth, output):
    with np.load(truth, allow_pickle=False) as data:
        h = data["detail_mm"].astype(np.float64)
        width = float(data["board_width_mm"])
    if not np.isfinite(h).all() or not np.isfinite(width) or width <= 0:
        raise ValueError("Invalid calibrated board")
    depth = width * h.shape[0] / h.shape[1]
    shift = BASE_MM - min(0., float(h.min()))
    with_scale, q = quantize_height_field(h + shift, BASE_MM, SPAN_MM, LEVELS, shift)
    bands, anchor = fixed_mm_bands(h)
    z_fixed, counts = compose(bands[None] >= np.arange(LEVELS)[:, None, None], BASE_MM, SPAN_MM)
    modes = {
        "continuous_mm": ((h + shift)[::-1], {"reference_z_mm": shift}),
        "eight_fixed_mm": (z_fixed, {"reference_z_mm": anchor, "samples_per_level": counts.tolist()}),
        "eight_percentile_contrast": (with_scale[::-1], q),
    }
    output.mkdir(parents=True)
    results = {}
    for name, (z, policy) in modes.items():
        stl, receipt = output/(name+".stl"), output/(name+".json")
        receipt.write_text(json.dumps(write_stl(stl, z, width, depth))+"\n")
        scored = evaluate(stl, receipt, truth, BASE_MM)
        scored["placement"] = policy
        scored["groove_absolute_error_mm"] = {
            k: abs(v["truth"] - v["stl"])
            for k, v in scored["signed_profiles_mm"].items()
            if k in ("groove", "painted_groove")
        }
        results[name] = scored
    return {
        "kind": "true_known_height_export_no_rgb_no_inference_no_slicing",
        "uniform_z_step_mm": SPAN_MM/(LEVELS-1),
        "nominal_base_mm": BASE_MM,
        "results": results,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("truth", type=Path)
    p.add_argument("output_directory", type=Path)
    a = p.parse_args()
    result = oracle(a.truth, a.output_directory)
    (a.output_directory/"report.json").write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
