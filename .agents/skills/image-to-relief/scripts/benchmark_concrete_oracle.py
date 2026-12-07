"""Check whether the fixed integrator can preserve true pore signs and relative depth."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter

from benchmark_concrete_pores import (
    ROOT, by_suffix, capture_rows, compare, digest, integrate, paths, regions,
)


def scan_normals(height):
    """Positive control from measured slopes, not a model input."""
    valid = np.isfinite(height) & (height > 0)
    if not valid.any():
        raise ValueError("No valid measured heights")
    nearest = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    gy, gx = np.gradient(gaussian_filter(height[tuple(nearest)], 2.))
    scale = max(1., 2 * float(np.quantile(np.hypot(gx[valid], gy[valid]), .999)))
    normals = np.stack((-gx / scale, gy / scale, np.ones_like(gx)), axis=-1)
    return normals / np.linalg.norm(normals, axis=-1, keepdims=True)


def readout(row):
    return dict(pores=row["supported_pores"], negative=row["predicted_negative"],
                same_width=row["paired"]["1.25"]["scores"]["model"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = ROOT / "benchmarks/concrete-pores-fixtures-v2.json"
    baseline = ROOT / "benchmarks/concrete-pores-marigold-v2.json"
    spec = json.loads(manifest.read_text())
    frozen = json.loads(baseline.read_text())
    captures = capture_rows(spec)
    if frozen["prediction"]["input_sha256"] != {
            key: next(rec["sha256"] for n, rec in row["files"].items() if n.endswith("_rgb-image.png"))
            for key, row in captures.items()}:
        raise ValueError("Frozen baseline does not match the RGB inputs")
    result = {}
    for key, row in captures.items():
        files = paths(args.data, key, spec)
        z = np.loadtxt(by_suffix(files, ".csv"), delimiter=";")
        labels = np.asarray(Image.open(by_suffix(files, "_Mask.png")).convert("L"))
        oracle = integrate(scan_normals(z))
        scored = compare(regions(labels, z, np.zeros_like(z), oracle, 255), [])
        reference = readout(frozen["results"][key])
        measured = readout(scored)
        if reference["pores"] != measured["pores"] or (
                sum(reference["same_width"].values()) != sum(measured["same_width"].values())):
            raise ValueError(f"Oracle did not replay fixed evaluation selection: {key}")
        result[key] = dict(specimen=row["specimen"], predicted_normals=reference,
                           scan_normals=measured)
    payload = dict(scope="Positive integration control, not image inference or absolute depth. "
                         "Same-field pairs share pores and are not independent.",
                   fixture_sha256=digest(manifest), baseline_sha256=digest(baseline),
                   captures=result)
    with args.output.open("x") as stream:
        stream.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
