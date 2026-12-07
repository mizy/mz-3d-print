"""Score independently captured flash/no-flash inputs against scanned surface normals."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image


SHIFT_OFFSETS_XY = ((0, 0), (-2, 0), (-1, 0), (1, 0), (2, 0),
                    (0, -2), (0, -1), (0, 1), (0, 2))

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "benchmarks/evalflash-fixtures-v1.json").read_text())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_inputs(data):
    for name, expected in SPEC["source_sha256"].items():
        if digest(data / name) != expected:
            raise ValueError(f"Unexpected fixture bytes: {name}")


def unit(value):
    return value / np.maximum(np.linalg.norm(value, axis=-1, keepdims=True), 1e-9)


def angle(a, b):
    return np.degrees(np.arccos(np.clip((unit(a) * unit(b)).sum(axis=-1), -1, 1)))


def fine_slopes(normal, mask):
    from scipy.ndimage import gaussian_filter

    slopes = normal[..., :2] / np.maximum(normal[..., 2:], .3)
    support = gaussian_filter(mask.astype("float32"), 4)
    smooth = gaussian_filter(slopes * mask[..., None], (4, 4, 0))
    return slopes - smooth / np.maximum(support[..., None], 1e-6)


def signed_direction(pred, truth, front):
    return np.where(front, (unit(pred) * unit(truth)).sum(axis=-1), 0)


def relative_slope_errors(detail, reference, edge):
    """Retain magnitude and sign; perturb registration only as a diagnostic."""
    y, x = np.where(edge)
    target = reference[y, x]
    magnitude = np.linalg.norm(target)
    h, w = edge.shape
    if (not np.isfinite(magnitude) or magnitude <= 1e-9
            or np.any((x < 2) | (x >= w - 2) | (y < 2) | (y >= h - 2))):
        raise ValueError("Slope diagnostic needs nonzero interior reference samples")
    return [float(np.linalg.norm(detail[y + dy, x + dx] - target) / magnitude)
            for dx, dy in SHIFT_OFFSETS_XY]


def run_predict(data, checkpoint, output):
    from martine.score_normals import (FIXTURE, MODEL, REVISION, Image, MarigoldNormalsPipeline,
                                      sphere_check, torch, verify)

    verify_inputs(data)
    weights = json.loads(FIXTURE.read_text())["checkpoint_weights_sha256"]
    verify(checkpoint, weights)
    torch.set_num_threads(3)
    if not torch.backends.mps.is_available():
        raise RuntimeError("This pinned FP16 benchmark uses Apple MPS")
    output.mkdir()
    pipe = MarigoldNormalsPipeline.from_pretrained(
        checkpoint, variant="fp16", torch_dtype=torch.float16,
        local_files_only=True, use_safetensors=True,
    ).to("mps")
    pipe.set_progress_bar_config(disable=True)

    def infer(image):
        rng = torch.Generator(device="cpu").manual_seed(371)
        with torch.inference_mode():
            return pipe(image, processing_resolution=448, num_inference_steps=4,
                        ensemble_size=1, generator=rng, match_input_resolution=True,
                        output_type="np").prediction[0].astype(np.float32)

    axis = sphere_check(infer)
    hashes = {}
    for obj in SPEC["regions"]:
        for suffix in ("", "_flash"):
            stem = obj.lower() + suffix
            # Pass only the unaltered RGB photograph. The mask and GT are scoring-only.
            image = Image.open(data / obj / (stem + ".png")).convert("RGB")
            path = output / (stem + ".npy")
            prediction = infer(image)
            if prediction.shape != (512, 512, 3) or not np.isfinite(prediction).all():
                raise ValueError(f"Invalid prediction: {stem}")
            np.save(path, prediction, allow_pickle=False)
            hashes[path.name] = digest(path)
    receipt = dict(model=MODEL, model_revision=REVISION, seed=371, resolution=448,
                   inference_steps=4, ensemble_size=1, axis_check=axis,
                   inputs=SPEC["source_sha256"], normal_sha256=hashes)
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


def load_case(data, predictions, obj, hashes):
    from scipy.ndimage import binary_erosion

    key = obj.lower()
    rgb_normals = np.asarray(Image.open(data / obj / (key + "_gt.png")))
    if rgb_normals.shape != (512, 512, 3) or rgb_normals.dtype != np.uint8:
        raise ValueError("Unexpected scan encoding")
    target = unit(rgb_normals.astype("float32") / 127.5 - 1)
    mask = binary_erosion(np.asarray(Image.open(data / obj / (key + "_mask.png"))
                                    .convert("L")) > 127, iterations=5)
    if int(mask.sum()) < 1000:
        raise ValueError("Empty or undersized fixture mask")
    pred = {}
    for light, suffix in (("no_flash", ""), ("flash", "_flash")):
        f = predictions / (key + suffix + ".npy")
        if digest(f) != hashes.get(f.name):
            raise ValueError(f"Unexpected cached normals: {f.name}")
        v = np.load(f, allow_pickle=False)
        if v.shape != target.shape or not np.isfinite(v).all():
            raise ValueError(f"Invalid cached normals: {f.name}")
        pred[light] = v
    return target, mask, pred


def score_case(target, mask, pred, regions):
    from scipy.ndimage import binary_erosion

    front = binary_erosion(mask & (target[..., 2] > .3), iterations=12)
    gt = fine_slopes(target, mask)
    area = np.linalg.norm(gt, axis=-1)
    whole = {s: float(angle(a, target)[mask].mean()) for s, a in pred.items()}
    row = dict(mask_pixels=int(mask.sum()), whole_mask_mae_deg=whole,
               worst_light_mae_deg=max(whole.values()),
               between_lights_deg=float(angle(pred["flash"], pred["no_flash"])[mask].mean()),
               rois={})
    for label, (x, y, x2, y2) in regions.items():
        roi = np.zeros_like(mask)
        roi[y:y2, x:x2] = True
        inside = roi & front
        if inside.sum() < 200:
            raise ValueError(f"Too few visible pixels: {label}")
        edge = inside & (area >= np.quantile(area[inside], .8)) & (area > 1e-6)
        if edge.sum() < 40:
            raise ValueError(f"No adequate detail slopes: {label}")
        scores = {}
        for light, raw in pred.items():
            detail = fine_slopes(raw, mask)
            # True identical/opposed vectors score +1/-1; a flat field scores zero.
            cosine = signed_direction(detail, gt, raw[..., 2] > .3)
            shift_errors = relative_slope_errors(detail, gt, edge)
            scores[light] = dict(relative_fine_slope_error=shift_errors[0],
                                 registration_sensitivity=list((min(shift_errors), max(shift_errors))),
                                 error_by_offset=shift_errors,
                                 angle_mae_deg=float(angle(raw, target)[inside].mean()),
                                 fine_signed_cosine=float(cosine[edge].mean()),
                                 fine_slope_energy_ratio=float(np.linalg.norm(detail[edge]) /
                                                               np.linalg.norm(gt[edge])))
        row["rois"][label] = dict(xyxy=[x, y, x2, y2], edge_pixels=int(edge.sum()),
                                  worst_fine_slope_error=max(s["relative_fine_slope_error"]
                                                             for s in scores.values()),
                                  worst_signed_cosine=min(s["fine_signed_cosine"]
                                                          for s in scores.values()), scores=scores)
    return row


def run_score(data, predictions, output):
    verify_inputs(data)
    receipt = json.loads((predictions / "receipt.json").read_text())
    if receipt["inputs"] != SPEC["source_sha256"]:
        raise ValueError("Predictions do not use the pinned captures")
    rows = {}
    for obj, regions in SPEC["regions"].items():
        target, mask, pred = load_case(data, predictions, obj, receipt["normal_sha256"])
        rows[obj] = score_case(target, mask, pred, regions)
    payload = dict(scope="Two held-out objects; one photograph per prediction; directions only.",
                   caveat="Internal registration uncertainty affects fine slopes; no fitted shift, metric depth, or STL claim.",
                   source_revision=SPEC["source_revision"], prediction=receipt, results=rows,
                   registration_diagnostic_offsets_xy=SHIFT_OFFSETS_XY,
                   relative_fine_slope_error_controls={"exact": 0, "flat": 1, "inverted": 2})
    with output.open("x") as stream:
        stream.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    predict = sub.add_parser("predict")
    score = sub.add_parser("score")
    for p, src in ((predict, "checkpoint"), (score, "predictions")):
        p.add_argument("data", type=Path)
        p.add_argument(src, type=Path)
        p.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "predict":
        run_predict(args.data, args.checkpoint, args.output)
    else:
        run_score(args.data, args.predictions, args.output)


if __name__ == "__main__":
    main()
