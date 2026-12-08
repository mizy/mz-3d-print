"""Compare the same frozen model on real frames and separate reference-derived renders."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.io import loadmat
from scipy.ndimage import distance_transform_edt

from benchmark_diligent102_details import check, score, slopes


def render(normal, mask, light):
    light = light / np.linalg.norm(light)
    lum = np.where(mask, .25 + .65 * np.maximum(0, normal @ light), .065)
    return Image.fromarray(np.round(255 * lum).astype(np.uint8)).convert("RGB")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("fixture", type=Path)
    ap.add_argument("renders", type=Path)
    ap.add_argument("--score-output", type=Path,
                    help="Score render predictions instead of generating input images")
    a = ap.parse_args()
    spec = json.loads(a.fixture.read_text())
    for rel, sha in spec["source_sha256"].items():
        check(a.data / rel, sha)
    pred = json.loads((a.renders / "prediction.json").read_text()) if a.score_output else None
    if pred:
        for key in ("model", "revision", "seed", "resolution", "steps", "ensemble"):
            if pred[key] != spec["prediction"][key]:
                raise ValueError(f"Render and real inference differ in {key}")
    results = {}
    for shape, names in spec["shapes"].items():
        base = a.data / shape
        gt = loadmat(base / "Normal_gt.mat")["Normal_gt"]
        mask = np.asarray(Image.open(base / "mask.png"), dtype=bool)
        if a.score_output:
            valid = mask & (gt[..., 2] > .5)
            truth = slopes(gt, valid)
            interior = distance_transform_edt(valid) > 60
            mag = np.linalg.norm(truth, axis=-1)
            detail = interior & (mag >= np.quantile(mag[interior], .8))
        else:
            lights = np.loadtxt(base / "light_directions.txt")
            lookup = (base / "filenames.txt").read_text().split()
        for name in names:
            rel = f"{shape}/{name}"
            output = a.renders / rel
            if not a.score_output:
                output.parent.mkdir(parents=True, exist_ok=True)
                with output.open("xb") as f:
                    render(gt, mask, lights[lookup.index(name)]).save(f, format="PNG")
                continue
            check(output, pred["files"][rel]["rgb_sha256"])
            record = {}
            for label, path, source in (("real", a.data / rel, spec["prediction"]),
                                        ("oracle_render", output, pred)):
                normal = np.load(check(path.with_suffix(".npy"), source["files"][rel]["normal_sha256"]),
                                 allow_pickle=False)
                if normal.shape != gt.shape or not np.all(np.isfinite(normal)):
                    raise ValueError(f"Invalid normals: {path}")
                record[label] = score(slopes(normal, valid)[detail], truth[detail])[0]
            results[rel] = record
    if a.score_output:
        with a.score_output.open("x") as f:
            f.write(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
