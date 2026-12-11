"""Isolate XY sampling losses with exact STL readback of a known narrow groove."""
import argparse
import json
import struct
from pathlib import Path

import numpy as np
from relief import STL, resize, sha, write_stl

WIDTH = 250.0
DEPTH = 8.0
SOURCE_SAMPLES = 1400
BASE = 1.6
ZERO = 2.2
STEP = 0.2
GROOVE_WIDTH = .60
GROOVE_DEPTH = .219
PHASES = (0., .25, .5, .75)


def read_top_profile(path, receipt, nx):
    with path.open("rb") as src:
        src.seek(80)
        (count,) = struct.unpack("<I", src.read(4))
    if path.stat().st_size != 84 + count * STL.itemsize or count != receipt["triangles"] or sha(path) != receipt["sha256"]:
        raise ValueError("STL bytes do not match export receipt")
    tri = np.fromfile(path, dtype=STL, offset=84)["vertex"].astype(np.float64)
    projected = .5 * np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2]
    selected = projected > 0
    if (
        np.count_nonzero(selected) != 2 * 31 * (nx - 1)
        or not np.isclose(projected[selected].sum(), WIDTH * DEPTH)
        or not np.isclose(-projected[projected < 0].sum(), WIDTH * DEPTH)
        or not np.all(tri[projected < 0, :, 2] == 0)
    ):
        raise ValueError("Expected full upper and flat back footprints")
    v = tri[selected].reshape(-1, 3)
    z = v[:, 2]
    levels = (z - BASE) / STEP
    if not np.allclose(levels, np.rint(levels), atol=1e-5) or np.min(levels) < -1e-5 or np.max(levels) > 7 + 1e-5:
        raise ValueError("Top vertices off the eight anchored levels")
    relative = z - np.median(z)
    return float(relative[np.argmax(abs(relative))])


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    x = (np.arange(SOURCE_SAMPLES) + .5) * WIDTH / SOURCE_SAMPLES
    results = {}
    for nx in (512, 1024):
        rows = []
        for phase in PHASES:
            location = WIDTH / 2 + phase * WIDTH / 512
            known = -GROOVE_DEPTH * np.maximum(0, 1 - abs(x - location) / (GROOVE_WIDTH / 2))
            continuous = resize(known[None].astype(np.float32), (32, nx))
            z = ZERO + STEP * np.clip(np.floor(continuous / STEP + .5), -3, 4)
            path = output / f"groove-{nx}-{phase}.stl"
            receipt = write_stl(path, z, WIDTH, DEPTH)
            actual = read_top_profile(path, receipt, nx)
            rows.append({
                "phase_in_default_cells": phase,
                "source_min_mm": float(known.min()),
                "continuous_grid_min_mm": float(continuous.min()),
                "stl_signed_peak_relative_mm": actual,
                "classification": "retained" if actual < -STEP / 2 else "flat" if abs(actual) <= STEP / 2 else "reversed",
                "sha256": receipt["sha256"],
            })
        results[str(nx)] = rows
    report = {
        "scope": "known geometry only; no RGB, model, webpage defaults or slicing",
        "width_mm": WIDTH, "depth_mm": DEPTH,
        "source_x_samples": SOURCE_SAMPLES, "mesh_y_samples": 32,
        "exact_groove_width_mm": GROOVE_WIDTH, "exact_groove_depth_mm": -GROOVE_DEPTH,
        "tier_step_mm": STEP, "design_zero_mm": ZERO,
        "results": results,
    }
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_output_directory", type=Path)
    args = p.parse_args()
    result = run(args.new_output_directory)
    for nx, rows in result["results"].items():
        print(f"{nx}: " + ", ".join(row["classification"] for row in rows))


if __name__ == "__main__":
    main()
