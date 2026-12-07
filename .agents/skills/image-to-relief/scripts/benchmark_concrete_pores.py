"""Registered concrete RGB/confocal holdout: rank true pores and check appearance decoys."""
import argparse
from functools import lru_cache
import hashlib
from itertools import combinations
import json
from math import hypot
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


@lru_cache
def fixture():
    return json.loads((ROOT / "benchmarks/concrete-pores-fixtures-v1.json").read_text())


def capture_rows(spec):
    if "captures" in spec:
        rows = spec["captures"]
    else:
        rows = {key: dict(specimen=key, files=files, selection="v1")
                for key, files in spec["groups"].items()}
    if not rows or any(not key or Path(key).name != key or key in (".", "..")
                       for key in rows):
        raise ValueError("Invalid capture keys")
    for row in rows.values():
        if any(Path(name).name != name or name in (".", "..") for name in row["files"]):
            raise ValueError("Invalid data filename")
    return rows


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(path, sha):
    if digest(path) != sha:
        raise ValueError(f"Unexpected bytes in {path.name}")
    return path


def extract(height_archive, mask_archive, output, spec=None):
    spec = fixture() if spec is None else spec
    output.mkdir(exist_ok=True)
    with ZipFile(height_archive) as data, ZipFile(mask_archive) as masks:
        for row in capture_rows(spec).values():
            for name, record in row["files"].items():
                archive = masks if name.endswith("_Mask.png") else data
                member = record["member"]
                if archive.getinfo(member).file_size != record["size"]:
                    raise ValueError(f"Unexpected ZIP member size: {name}")
                raw = archive.read(member)
                if hashlib.sha256(raw).hexdigest() != record["sha256"]:
                    raise ValueError(f"Unexpected ZIP member contents: {name}")
                path = output / name
                if path.exists():
                    check(path, record["sha256"])
                else:
                    with path.open("xb") as out:
                        out.write(raw)


def paths(data, group, spec=None):
    spec = fixture() if spec is None else spec
    return {name: check(data / name, record["sha256"])
            for name, record in capture_rows(spec)[group]["files"].items()}


def by_suffix(files, suffix):
    return next(path for name, path in files.items() if name.endswith(suffix))


def predict(data, checkpoint, output, spec=None):
    from martine.score_normals import (FIXTURE, MODEL, REVISION, MarigoldNormalsPipeline,
                                       sphere_check, torch, verify)

    spec = fixture() if spec is None else spec
    captures = capture_rows(spec)
    weights = json.loads(FIXTURE.read_text())["checkpoint_weights_sha256"]
    verify(checkpoint, weights)
    torch.set_num_threads(3)
    if not torch.backends.mps.is_available():
        raise RuntimeError("This pinned FP16 benchmark uses Apple MPS")
    output.mkdir()
    pipe = MarigoldNormalsPipeline.from_pretrained(
        checkpoint, variant="fp16", torch_dtype=torch.float16, local_files_only=True,
        use_safetensors=True,
    ).to("mps")
    pipe.set_progress_bar_config(disable=True)

    def infer(image, resolution=720):
        rng = torch.Generator(device="cpu").manual_seed(371)
        with torch.inference_mode():
            return pipe(image, processing_resolution=resolution, num_inference_steps=4,
                        ensemble_size=1, generator=rng, match_input_resolution=True,
                        output_type="np").prediction[0].astype(np.float32)

    axis = sphere_check(lambda image: infer(image, 448))
    hashes = {}
    for group, row in captures.items():
        files = row["files"]
        name = next(n for n in files if n.endswith("_rgb-image.png"))
        # Prediction only receives one RGB image; neither mask nor CSV is loaded.
        image = Image.open(check(data / name, files[name]["sha256"])).convert("RGB")
        normals = infer(image)
        if normals.shape != (image.height, image.width, 3) or not np.isfinite(normals).all():
            raise ValueError(f"Invalid normals for {group}")
        path = output / f"{group}.npy"
        np.save(path, normals, allow_pickle=False)
        hashes[path.name] = digest(path)
    payload = dict(model=MODEL, revision=REVISION, seed=371, resolution=720, steps=4,
                   ensemble=1, axis_check_resolution=448, axis_check=axis, normal_sha256=hashes)
    if "captures" in spec:
        payload["input_sha256"] = {
            group: next(rec["sha256"] for n, rec in row["files"].items() if n.endswith("_rgb-image.png"))
            for group, row in captures.items()}
    (output / "receipt.json").write_text(json.dumps(payload, indent=2) + "\n")


def integrate(normals):
    """Integrate at one pixel of spacing in both axes, including rectangular captures."""
    ny, nx = normals.shape[:2]
    x, y, z = normals.transpose(2, 0, 1)
    valid = z > .38
    denom = np.where(valid, z, 1.)

    def taper(n):
        j = np.arange(n)
        return np.minimum(1., np.minimum(j, n - 1 - j) / max(2, n * .08))

    window = taper(ny)[:, None] * taper(nx)[None, :]
    gx = np.where(valid, np.clip(-x / denom, -1.5, 1.5), 0.) * window
    gy = np.where(valid, np.clip(y / denom, -1.5, 1.5), 0.) * window
    fx = np.fft.rfftfreq(nx)[None, :]
    fy = np.fft.fftfreq(ny)[:, None]
    k2 = fx * fx + fy * fy
    f = -1j / (2 * np.pi) * (fx * np.fft.rfft2(gx) + fy * np.fft.rfft2(gy))
    return np.fft.irfft2(f / np.where(k2 > 0, k2, 1), s=(ny, nx), axes=(0, 1)) * window


def regions(labels, height, luma, predicted, cls):
    from scipy.ndimage import distance_transform_edt, find_objects, label

    valid = np.isfinite(height) & (height > 0)
    ids, _ = label(labels == cls)
    areas = np.bincount(ids.ravel())
    rows = []
    h, w = labels.shape
    p = 28
    for index, (ys, xs) in enumerate(find_objects(ids), start=1):
        if not (400 <= areas[index] <= .08 * labels.size):
            continue
        y0, x0, y1, x1 = ys.start-p, xs.start-p, ys.stop+p, xs.stop+p
        if min(y0, x0, h-y1, w-x1) < 0:
            continue
        roi = np.s_[y0:y1, x0:x1]
        q = ids[roi] == index
        distance = distance_transform_edt(q)
        outer = distance_transform_edt(~q)
        radius = float(distance.max())
        ring = (outer >= 5) & (outer <= 25) & (labels[roi] == 0) & valid[roi]
        core = (distance >= max(3., .35 * radius)) & valid[roi]
        if ring.sum() < 300 or core.sum() < 100:
            continue
        y, x = np.indices(q.shape)
        basis = np.stack((np.ones(q.shape), x, y), axis=-1)

        def detrend(a):
            a = a[roi]
            fit = np.linalg.lstsq(basis[ring], a[ring], rcond=None)[0]
            return a - basis @ fit

        residual = detrend(height)
        gray = luma[roi]
        rows.append(dict(xyxy=[x0, y0, x1, y1], area=int(areas[index]), radius_px=radius,
                         ref_counts=float(np.median(residual[core])),
                         ring_rms_counts=float(np.std(residual[ring])),
                         pred_px=float(np.median(detrend(predicted)[core])),
                         luma=float(np.median(gray[core]) - np.median(gray[ring]))))
    return rows


def compare(pores, aggregates, paired_overlap=False, signed_decoys=False):
    from scipy.stats import spearmanr

    supported = [r for r in pores if r["ref_counts"] < -3 * r["ring_rms_counts"]]
    decoys = [r for r in aggregates if (abs(r["ref_counts"]) < r["ring_rms_counts"]
                                       and abs(r["luma"]) >= 10)]
    probes = {"model": lambda q: -q["pred_px"], "width": lambda q: q["radius_px"],
              "darkness": lambda q: -q["luma"], "fixed": lambda q: 0}
    comp = {}
    for ratio in (1.25, 1.50):
        pairs = [(a, b) for a, b in combinations(supported, 2)
                 if max(a["radius_px"], b["radius_px"]) <= ratio * min(a["radius_px"], b["radius_px"])
                 and abs(a["ref_counts"] - b["ref_counts"]) > hypot(a["ring_rms_counts"], b["ring_rms_counts"])]
        result = {}
        for name, estimate in probes.items():
            counts = {"correct": 0, "reversed": 0, "tied": 0}
            for a, b in pairs:
                delta = estimate(a) - estimate(b)
                key = ("tied" if abs(delta) <= 1e-8 else
                       "correct" if delta * (b["ref_counts"] - a["ref_counts"]) > 0 else
                       "reversed")
                counts[key] += 1
            result[name] = counts
        comp[str(ratio)] = dict(pairs=len(pairs), scores=result)
        if paired_overlap:
            overlap = dict(both=0, model_only=0, darkness_only=0, neither=0)
            for a, b in pairs:
                truth = b["ref_counts"] - a["ref_counts"]
                model_delta = probes["model"](a) - probes["model"](b)
                dark_delta = probes["darkness"](a) - probes["darkness"](b)
                mc = abs(model_delta) > 1e-8 and model_delta * truth > 0
                dc = abs(dark_delta) > 1e-8 and dark_delta * truth > 0
                key = "both" if mc and dc else "model_only" if mc else "darkness_only" if dc else "neither"
                overlap[key] += 1
            comp[str(ratio)]["overlap"] = overlap
    measured = np.array([r["ref_counts"] for r in supported])
    pred = np.array([r["pred_px"] for r in supported])
    rank = (float(spearmanr(measured, pred).statistic)
            if len(pred) > 2 and np.ptp(measured) > 0 and np.ptp(pred) > 0 else None)
    result = dict(supported_pores=len(pred), predicted_negative=int((pred < 0).sum()),
                signed_depth_rank=rank, paired=comp, appearance_decoys=len(decoys),
                decoys_deeper_than_median_pore=(sum(bool(r["pred_px"] < np.median(pred)) for r in decoys)
                                                if len(pred) else None))
    if signed_decoys:
        # Signed depth remains defined when no pore qualifies as a reference.
        result["appearance_signed"] = dict(
            predicted_negative=sum(r["pred_px"] < 0 for r in decoys),
            relative_pore_median_px=float(np.median(pred)) if len(pred) else None,
            controls=[dict(region_px=r["xyxy"], measured_height_counts=r["ref_counts"],
                           ring_rms_counts=r["ring_rms_counts"],
                           predicted_height_px=r["pred_px"], luma_delta=r["luma"])
                      for r in decoys])
    return result


def summarize_specimens(captures, result):
    """Keep all pairs within fields; sum counts by specimen without treating views as objects."""
    specimens = {}
    for key, row in result.items():
        name = captures[key]["specimen"]
        group = specimens.setdefault(name, dict(captures=[], supported_pores=0,
                                                 predicted_negative=0, paired={}))
        group["captures"].append(key)
        for name in ("supported_pores", "predicted_negative"):
            group[name] += row[name]
        for ratio, observed in row["paired"].items():
            combined = group["paired"].setdefault(ratio, dict(pairs=0, overlap=dict.fromkeys(
                ("both", "model_only", "darkness_only", "neither"), 0)))
            combined["pairs"] += observed["pairs"]
            for name, count in observed["overlap"].items():
                combined["overlap"][name] += count
    return specimens


def score(data, predicted, output, spec=None, signed_decoys=False):
    spec = fixture() if spec is None else spec
    captures = capture_rows(spec)
    v2 = "captures" in spec
    receipt = json.loads((predicted / "receipt.json").read_text())
    if v2 and receipt.get("input_sha256") != {
            key: next(rec["sha256"] for n, rec in row["files"].items() if n.endswith("_rgb-image.png"))
            for key, row in captures.items()}:
        raise ValueError("Prediction receipt does not match the capture RGBs")
    result = {}
    for group in captures:
        files = paths(data, group, spec)
        normals_path = f"{group}.npy"
        normals = np.load(check(predicted / normals_path, receipt["normal_sha256"][normals_path]),
                          allow_pickle=False)
        height = np.loadtxt(by_suffix(files, ".csv"), delimiter=";")
        labels = np.asarray(Image.open(by_suffix(files, "_Mask.png")).convert("L"))
        rgb = np.asarray(Image.open(by_suffix(files, "_rgb-image.png")).convert("RGB"), dtype=float)
        if (height.shape != labels.shape or normals.shape != (*height.shape, 3)
                or rgb.shape != normals.shape or not np.isfinite(normals).all()
                or not set(np.unique(labels)).issubset({0, 128, 255})):
            raise ValueError(f"Unexpected fixture layout: {group}")
        luma = rgb @ np.array([.2126, .7152, .0722])
        prediction = integrate(normals)
        result[group] = compare(regions(labels, height, luma, prediction, 255),
                                regions(labels, height, luma, prediction, 128),
                                paired_overlap=v2, signed_decoys=signed_decoys)
    scope = ("Exploratory relative-depth diagnostic on one capture per held-out specimen; "
             "within-specimen pairs are dependent; aggregates are not paint-only.")
    if v2:
        scope = ("Three held-out specimens and eight captures. Same-field pairs only, "
                 "reported by capture and grouped by specimen. Aggregates are not paint-only.")
    payload = dict(scope=scope, source=spec["doi"], prediction=receipt, results=result)
    if v2:
        payload["by_specimen"] = summarize_specimens(captures, result)
    if signed_decoys:
        payload["appearance_note"] = ("Negative-height counts use zero as a sign boundary only, "
                                      "not a millimetre cut or calibrated magnitude threshold.")
    serialized = json.dumps(payload, indent=2, allow_nan=False) + "\n"
    with output.open("x") as stream:
        stream.write(serialized)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for name, nargs, action in [("extract", ("height_archive", "mask_archive", "output"), extract),
                                ("predict", ("data", "checkpoint", "output"), predict),
                                ("score", ("data", "predicted", "output"), score)]:
        sub = subs.add_parser(name)
        for arg in nargs:
            sub.add_argument(arg, type=Path)
        sub.add_argument("--manifest", type=Path)
        if name == "score":
            sub.add_argument("--signed-decoys", action="store_true")
        sub.set_defaults(run=action, positional=nargs)
    args = parser.parse_args()
    spec = json.loads(args.manifest.read_text()) if args.manifest else None
    extras = {"signed_decoys": True} if getattr(args, "signed_decoys", False) else {}
    args.run(*(getattr(args, x) for x in args.positional), spec=spec, **extras)


if __name__ == "__main__":
    main()
