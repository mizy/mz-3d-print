"""Apply the frozen Hannover windows to the model used by the local web app."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

from benchmark_hannover_signed_profiles import FIXTURE, MIN_DEPTH_MM, compare

ROOT = FIXTURE.parents[1]


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, help="Previously acquired Hannover signed fixture directory")
    parser.add_argument("report", type=Path)
    parser.add_argument("--inference-python", default=sys.executable)
    args = parser.parse_args()
    coarse = ROOT / "checkpoints/native-coarse.safetensors"
    detail = ROOT / "checkpoints/native-detail.safetensors"
    report = {
        "source": "https://doi.org/10.25835/pngok8op",
        "minimum_scan_depth_mm": MIN_DEPTH_MM,
        "fixtures_sha256": file_sha(FIXTURE),
        "model": "Intuition Native (local web default); original RGB resolution",
        "checkpoint_sha256": {"coarse": file_sha(coarse), "detail": file_sha(detail)},
        "scope": ("Two independent steel specimens, not independent rows. Signed groove diagnostic only; "
                  "not a physical STL depth measurement, a texture-only control, or model promotion."),
        "results": {},
    }
    with tempfile.TemporaryDirectory(prefix="hannover-native-") as scratch:
        for fixture in json.loads(FIXTURE.read_text()):
            stem = fixture["stem"]
            rgb_path = args.data / (stem + ".npy")
            scan_path = args.data / (stem + "-mm.npy")
            rgb = np.load(rgb_path, allow_pickle=False)
            scan = np.load(scan_path, allow_pickle=False)
            png, prediction = Path(scratch) / (stem + ".png"), Path(scratch) / (stem + ".npz")
            Image.fromarray(rgb).save(png)
            subprocess.run([args.inference_python, str(ROOT / "scripts/intuition_native.py"),
                            str(png), str(prediction), str(coarse), str(detail)],
                           env={**os.environ, "RELIEF_IMAGE_PYTHON": sys.executable}, check=True)
            with np.load(prediction, allow_pickle=False) as result:
                np.testing.assert_allclose(result["rgb"].transpose(1, 2, 0) * 255, rgb, atol=0.001)
                np.testing.assert_allclose(result["height"], result["coarse"] + result["correction"])
                parts = {part: compare(fixture, scan, result[part], rgb)
                         for part in ("coarse", "correction", "height")}
            full = parts["height"]
            report["results"][fixture["group"]] = {
                "rgb_sha256": file_sha(rgb_path), "scan_sha256": file_sha(scan_path),
                "scored_profiles": full["scored_profiles"], "scan_core_median_mm": full["scan_core_median_mm"],
                "local_signed_metrics": {part: scores["readouts"]["disparity"] for part, scores in parts.items()},
            }
    args.report.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
