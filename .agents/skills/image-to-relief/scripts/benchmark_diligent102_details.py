"""Score same-material real captures under opposing calibrated light directions."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from benchmark_concrete_pores import check, digest


def slopes(normal, valid):
    from scipy.ndimage import gaussian_filter

    p = np.stack((-normal[..., 0], normal[..., 1]), axis=-1)
    p = np.where(valid[..., None], p / np.maximum(normal[..., 2, None], .38), 0.)
    return gaussian_filter(p, [3, 3, 0]) - gaussian_filter(p, [20, 20, 0])


def score(pred, truth):
    energy = np.square(truth).sum()
    if energy <= 0:
        raise ValueError("No measured detail")
    dot = (pred * truth).sum(-1)
    cosine = dot / np.maximum(np.linalg.norm(pred, axis=-1) * np.linalg.norm(truth, axis=-1), 1e-9)
    return dict(positive=float(np.mean(dot > 0)), cosine=float(np.mean(cosine)),
                signed_gain=float(dot.sum() / energy),
                relative_error=float(np.sqrt(np.square(pred - truth).sum() / energy))), dot > 0


def predict(data, spec, checkpoint, output):
    from martine.score_normals import (FIXTURE, MODEL, REVISION, MarigoldNormalsPipeline,
                                       sphere_check, torch, verify)

    recipe = spec["prediction"]
    if (MODEL, REVISION) != (recipe["model"], recipe["revision"]):
        raise ValueError("Unexpected checkpoint revision")
    verify(checkpoint, json.loads(FIXTURE.read_text())["checkpoint_weights_sha256"])
    if not torch.backends.mps.is_available():
        raise RuntimeError("The pinned prediction uses Apple MPS")
    torch.set_num_threads(3)
    pipe = MarigoldNormalsPipeline.from_pretrained(
        checkpoint, variant="fp16", torch_dtype=torch.float16, local_files_only=True,
        use_safetensors=True).to("mps")
    pipe.set_progress_bar_config(disable=True)

    def infer(im, size):
        seed = torch.Generator(device="cpu").manual_seed(recipe["seed"])
        with torch.inference_mode():
            return pipe(im, processing_resolution=size, num_inference_steps=recipe["steps"],
                        ensemble_size=recipe["ensemble"], generator=seed, match_input_resolution=True,
                        output_type="np").prediction[0].astype(np.float32)

    axis = sphere_check(lambda im: infer(im, 448))
    files = {}
    for rel, pinned in recipe["files"].items():
        im = Image.open(check(data / rel, pinned["rgb_sha256"])).convert("RGB")
        normal = infer(im, recipe["resolution"])
        if normal.shape != (im.height, im.width, 3) or not np.isfinite(normal).all():
            raise ValueError(f"Invalid prediction: {rel}")
        path = (output / rel).with_suffix(".npy")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            np.save(f, normal, allow_pickle=False)
        files[rel] = dict(rgb_sha256=pinned["rgb_sha256"], normal_sha256=digest(path))
    with (output / "prediction.json").open("x") as out:
        out.write(json.dumps(dict(recipe, axis=axis, files=files), indent=2) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data", type=Path)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--predict-checkpoint", type=Path,
                    help="Write frozen one-photo predictions to output instead of scoring")
    ap.add_argument("--prediction-dir", type=Path)
    a = ap.parse_args()
    spec = json.loads(a.manifest.read_text())
    if a.predict_checkpoint:
        predict(a.data, spec, a.predict_checkpoint, a.output)
        return
    from scipy.io import loadmat
    from scipy.ndimage import distance_transform_edt

    prediction_dir = a.prediction_dir or a.data
    for name, sha in spec["source_sha256"].items():
        check(a.data / name, sha)
    rows = {}
    for shape, files in spec["shapes"].items():
        d = a.data / shape
        filenames = (d / "filenames.txt").read_text().split()
        lights = np.loadtxt(d / "light_directions.txt")
        if lights.shape != (len(filenames), 3) or not np.isfinite(lights).all():
            raise ValueError(f"Invalid calibration: {shape}")
        lights /= np.linalg.norm(lights, axis=-1, keepdims=True)
        expected = [filenames[int(np.argmax(lights @ [s * np.sqrt(1 - .65**2), 0, .65]))]
                    for s in (1, -1)]
        if files != expected:
            raise ValueError(f"Unexpected light selection: {shape}")
        gt = loadmat(d / "Normal_gt.mat")["Normal_gt"]
        mask = np.asarray(Image.open(d / "mask.png"), dtype=bool)
        if gt.shape != (*mask.shape, 3) or not np.isfinite(gt[mask]).all():
            raise ValueError("Invalid measured normal field")
        y, x = np.indices(mask.shape)
        axis = [float(np.corrcoef(gt[..., j][mask], u[mask])[0, 1])
                for j, u in enumerate([x, -y])]
        if min(axis) < .8 or np.median(gt[..., 2][mask]) < .5:
            raise ValueError(f"Unexpected scanner axes: {shape}")
        valid = mask & (gt[..., 2] > .5)
        interior = distance_transform_edt(valid) > 60
        target = slopes(gt, valid)
        magnitude = np.linalg.norm(target, axis=-1)
        support = interior & (magnitude >= np.quantile(magnitude[interior], .8))
        signs, scores = [], {}
        for photo in files:
            rel = f"{shape}/{photo}"
            pred = np.load(check((prediction_dir / rel).with_suffix(".npy"),
                                 spec["prediction"]["files"][rel]["normal_sha256"]), allow_pickle=False)
            if pred.shape != gt.shape or not np.isfinite(pred).all():
                raise ValueError(f"Unexpected prediction: {rel}")
            scores[photo], sign = score(slopes(pred, valid)[support], target[support])
            signs.append(sign)
        rows[shape] = dict(axis=axis, strong_detail_pixels=int(support.sum()), frames=scores,
                           positive_both=float(np.mean(signs[0] & signs[1])))
    with a.output.open("x") as out:
        out.write(json.dumps(rows, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
