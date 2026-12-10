"""Local photo/height map to a closed single-sided relief STL in millimetres."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
STL = np.dtype([("normal", "<f4", (3,)), ("vertex", "<f4", (3, 3)), ("attr", "<u2")])

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def resize(a, shape):
    return np.asarray(Image.fromarray(np.float32(a)).resize(
        (shape[1], shape[0]), Image.Resampling.BILINEAR), dtype=np.float32)

def height_field(a, shape, invert, gamma, base, relief):
    a = resize(a, shape)
    if not np.isfinite(a).all():
        raise ValueError("Depth contains nonfinite samples")
    lo, hi = np.percentile(a, (2, 98))
    if hi - lo <= 1e-7 * max(1, abs(hi), abs(lo)):
        raise ValueError("No usable variation in the height field")
    u = np.clip((a - lo) / (hi - lo), 0, 1)
    if invert:
        u = 1 - u
    # Image row zero is the back of the plate (+Y).
    return np.ascontiguousarray((base + relief * u ** gamma)[::-1])

def signed_height_field(a, shape, invert, base, limit):
    """Keep signed local differences; shift the plate to keep at least base mm."""
    a = resize(a, shape)
    if not np.isfinite(a).all():
        raise ValueError("Depth contains nonfinite samples")
    if invert:
        a = -a
    lo, hi = float(min(0, a.min())), float(max(0, a.max()))
    strength = min(1., limit / (hi-lo)) if hi > lo else 1.
    z = np.ascontiguousarray((base + (a-lo)*strength)[::-1])
    return z, {"native_mm_per_model_unit": .65, "export_scale": strength,
               "nominal_plane_z_mm": base-lo*strength,
               "prediction_range_mm": [float(a.min()), float(a.max())]}

def quantize_height_field(z, base_mm, range_mm, levels, reference_mm):
    """Map predicted geometry (not RGB) onto a fixed set of printable Z samples."""
    z = np.asarray(z, dtype=np.float64)
    lo, hi = np.percentile(z, (2, 98)).tolist()
    # A sparse engraving can occupy fewer than 2% of the samples.
    if hi - lo <= 1e-6:
        lo, hi = float(z.min()), float(z.max())
    nominal = np.linspace(base_mm, base_mm + range_mm, levels)
    if hi - lo <= 1e-6:
        bins = np.zeros(z.shape, dtype=np.intp)
        reference = base_mm
    else:
        def level_fraction(a):
            return np.clip((a - lo) / (hi - lo), 0., 1.)
        bins = np.floor(level_fraction(z) * (levels - 1) + .5).astype(np.intp)
        reference = float(base_mm + range_mm * level_fraction(reference_mm))
    return nominal[bins], {
        "levels": levels, "step_mm": range_mm / (levels - 1),
        "heights_mm": nominal.tolist(),
        "samples_per_level": np.bincount(bins.ravel(), minlength=levels).tolist(),
        "input_window_mm": [lo, hi], "reference_z_mm": reference,
    }


def mesh(z, w, d):
    ny, nx = z.shape
    x, y = np.meshgrid(np.linspace(0, w, nx), np.linspace(0, d, ny))
    t = np.arange(ny * nx, dtype=np.int32).reshape(z.shape)
    p = np.r_[t[0, :-1], t[:-1, -1], t[-1, :0:-1], t[:0:-1, 0]]
    s = len(t.ravel()) + np.arange(len(p), dtype=np.int32)
    a, b = np.roll(p, -1), np.roll(s, -1)
    v = np.r_[np.c_[x.ravel(), y.ravel(), z.ravel()],
              np.c_[x.ravel()[p], y.ravel()[p], np.zeros(len(p))],
              [[w/2, d/2, 0.0]]]
    l, r, u, q = [x.ravel() for x in (t[:-1, :-1], t[:-1, 1:], t[1:, :-1], t[1:, 1:])]
    f = np.concatenate((np.c_[l, r, u], np.c_[r, q, u],
                        np.c_[a, p, s], np.c_[s, b, a],
                        np.c_[b, s, np.full(len(p), len(v)-1)]))
    e = np.concatenate((f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]))
    _, k, count = np.unique(np.sort(e, axis=1), axis=0, return_inverse=True, return_counts=True)
    if not (np.all(count == 2) and np.all(np.bincount(k, weights=(e[:, 0] < e[:, 1])) == 1)):
        raise ValueError("Mesh has open, non-manifold or inconsistently oriented edges")
    return v, f

def write_stl(path, z, w, d):
    v, f = mesh(z, w, d)
    tri = v[f].astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    lengths = np.linalg.norm(n, axis=1)
    if np.any(lengths <= 0):
        raise ValueError("Degenerate triangles cannot be exported")
    records = np.zeros(len(tri), dtype=STL)
    records["vertex"], records["normal"] = tri, n / lengths[:, None]
    with path.open("xb") as out:
        out.write(b"image-to-relief | units: millimetres".ljust(80))
        out.write(struct.pack("<I", len(records)))
        records.tofile(out)
    readback = np.fromfile(path, dtype=STL, offset=84)
    if not np.array_equal(readback["vertex"], tri):
        raise ValueError("STL readback differs from the generated geometry")
    v64 = readback["vertex"].astype(np.float64)
    volume = np.einsum("ij,ij->i", v64[:, 0], np.cross(v64[:, 1], v64[:, 2])).sum() / 6
    if volume <= 0:
        raise ValueError("Expected positive closed-solid volume")
    return {
        "triangles": len(records), "bounds_mm": np.ptp(v, axis=0).round(5).tolist(),
        "signed_volume_mm3": round(float(volume), 5), "closed_oriented_mesh": True,
        "sha256": sha(path),
    }

def preview(z, w, d, path):
    gy, gx = np.gradient(z, d / (z.shape[0]-1), w / (z.shape[1]-1))
    vertical = np.sqrt(1 + gx**2 + gy**2)
    images = []
    for sign in (1, -1):
        light = np.clip((.61 - sign*(.57*gx + .54*gy)) / vertical, 0, 1)
        rgb = np.uint8(np.clip((.27 + .73*light[::-1])[:, :, None] *
                              np.asarray([159, 198, 183]), 0, 255))
        img = Image.fromarray(rgb)
        img.thumbnail((760, 600), Image.Resampling.LANCZOS)
        images.append(img)
    width, height = images[0].size
    board = Image.new("RGB", (2*width+8, height), "#ece9de")
    for j, img in enumerate(images):
        board.paste(img, (j*(width+8), 0))
    board.save(path)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="New .stl file. Existing outputs are never overwritten.")
    parser.add_argument("--mode", choices=["image", "height", "intuition-native"], default="image")
    parser.add_argument("--width-mm", type=float, required=True)
    parser.add_argument("--depth-mm", type=float, help="Y dimension. Default: retain cropped image aspect ratio.")
    parser.add_argument("--base-mm", type=float, default=1.6)
    parser.add_argument("--relief-mm", type=float, default=1.2)
    parser.add_argument("--height-levels", type=int, choices=[8], help="Normalize the height field to eight fixed Z levels")
    parser.add_argument("--crop", type=int, nargs=4, metavar=("L", "T", "R", "B"))
    parser.add_argument("--invert", action="store_true")
    parser.add_argument("--gamma", type=float, default=1)
    parser.add_argument("--samples", type=int, default=512, help="Samples on long edge (32–1024).")
    parser.add_argument("--resolution", type=int, choices=[392, 518, 700], default=518)
    parser.add_argument("--device", choices=["auto", "cpu", "mps"], default="auto")
    parser.add_argument("--model-dir", type=Path, default=ROOT / ".runtime" / "model")
    parser.add_argument("--native-coarse-weights", type=Path)
    parser.add_argument("--native-detail-weights", type=Path)
    extras = parser.add_mutually_exclusive_group()
    extras.add_argument("--detail-weights", type=Path, help="Experimental locally trained relief CNN .safetensors")
    extras.add_argument("--moge-weights", type=Path, help="Experimental verified local MoGe-2 ONNX normals")
    parser.add_argument("--detail-strength", type=float, default=.6, help="Neural residual multiplier, 0–1")
    args = parser.parse_args()
    detail_path = args.detail_weights or args.moge_weights
    if detail_path and (args.mode != "image" or not detail_path.is_file()):
        parser.error("An existing detail checkpoint requires --mode image")
    if not 0 <= args.detail_strength <= 1:
        parser.error("--detail-strength must be in 0..1")
    native = args.mode == "intuition-native"
    native_paths = [args.native_coarse_weights, args.native_detail_weights]
    if native and (any(p is None or not p.is_file() for p in native_paths) or args.gamma != 1):
        parser.error("intuition-native needs two local checkpoints and linear gamma")
    if not native and any(native_paths):
        parser.error("Native checkpoints require --mode intuition-native")
    detail_array = None
    native_report = None
    paths = {
        key: args.output.with_name(args.output.stem + suffix)
        for key, suffix in (("height", ".height.png"), ("preview", ".preview.png"), ("qa", ".json"))
    }
    if args.output.suffix.lower() != ".stl" or not 32 <= args.samples <= 1024:
        parser.error("Output must end in .stl; --samples must be 32–1024")
    if any(p.exists() for p in [args.output, *paths.values()]):
        parser.error("Output or companion file exists; choose a new filename")
    numeric = [args.width_mm, args.depth_mm, args.base_mm, args.relief_mm, args.gamma]
    if any(v is not None and (not math.isfinite(v) or v <= 0) for v in numeric):
        parser.error("All dimensions and gamma must be positive finite numbers")
    with Image.open(args.input) as raw:
        src = ImageOps.exif_transpose(raw)
        if args.crop:
            l, t, r, b = args.crop
            if not (0 <= l < r <= src.width and 0 <= t < b <= src.height):
                parser.error("Crop is outside the input image")
            src = src.crop(tuple(args.crop))
        if min(src.size) < 2 or max(src.size) / min(src.size) > 20:
            parser.error("Input must be at least 2 × 2 and no more elongated than 20:1")
        source_size = src.size
        if args.mode == "height":
            if src.mode not in ("L", "I", "F", "I;16", "I;16L", "I;16B"):
                parser.error("Height mode needs a real grayscale height map, not a color image")
            a = np.asarray(src, dtype=np.float32)
            weight = None
        elif native:
            weight = sha(native_paths[0])
            rgba = src.convert("RGBA")
            rgb = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
            try:
                with tempfile.TemporaryDirectory(prefix="relief-native-") as temp:
                    p, q = (Path(temp) / n for n in ("rgb.png", "height.npz"))
                    rgb.save(p)
                    run = subprocess.run(
                        [os.environ.get("RELIEF_INFERENCE_PYTHON", sys.executable),
                         str(ROOT / "scripts/intuition_native.py"), str(p), str(q),
                         *map(str, native_paths)],
                        env={**os.environ, "RELIEF_IMAGE_PYTHON": sys.executable},
                        stdout=subprocess.PIPE, text=True, check=True)
                    inference = json.loads(run.stdout)
                    with np.load(q, allow_pickle=False) as result:
                        a = np.asarray(result["height"], dtype=np.float32) * .65
            except subprocess.CalledProcessError as e:
                raise SystemExit(f"Native inference failed ({e.returncode}); no STL was written.") from e
        else:
            weights = args.model_dir / "model.safetensors"
            if not all((args.model_dir / f).is_file() for f in ("model.safetensors", "config.json")):
                parser.error("Local weights not found. Run scripts/setup_model.py first.")
            weight = sha(weights)
            rgba = src.convert("RGBA")
            rgba.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            rgb = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
            with tempfile.TemporaryDirectory(prefix="relief-depth-") as temp:
                p, q = (Path(temp) / n for n in ("rgb.npy", "depth.npy"))
                np.save(p, np.asarray(rgb), allow_pickle=False)
                try:
                    run = subprocess.run(
                        [os.environ.get("RELIEF_INFERENCE_PYTHON", sys.executable),
                         str(ROOT / "scripts/infer.py"), str(p), str(q),
                         str(args.model_dir), args.device, str(args.resolution)], check=True,
                        stdout=subprocess.PIPE, text=True,
                    )
                    inference = run.stdout.strip()
                    print(inference, flush=True)
                except subprocess.CalledProcessError as e:
                    raise SystemExit(f"Local inference failed ({e.returncode}); no STL was written.")
                a = np.load(q, allow_pickle=False)
                if detail_path:
                    detail_out = Path(temp) / "detail.npy"
                    extra_cmd = ["train_detail.py", "predict"] if args.detail_weights else ["infer_moge.py"]
                    subprocess.run([os.environ.get("RELIEF_INFERENCE_PYTHON", sys.executable),
                                    str(ROOT / "scripts" / extra_cmd[0]), *extra_cmd[1:],
                                    str(p), str(detail_out), str(detail_path)], check=True)
                    detail_array = np.load(detail_out, allow_pickle=False)
    w = args.width_mm
    d = args.depth_mm if args.depth_mm is not None else w * source_size[1] / source_size[0]
    scale = args.samples / max(w, d)
    shape = tuple(max(3, round(v * scale)) for v in (d, w))
    if native:
        z, native_report = signed_height_field(a, shape, args.invert, args.base_mm, args.relief_mm)
        native_report["detail_sha256"] = sha(native_paths[1])
    else:
        z = height_field(a, shape, args.invert, args.gamma, args.base_mm, args.relief_mm)
    detail_delta_range = None
    normal_fit = None
    if detail_array is not None:
        if args.moge_weights:
            from normal_detail import normal_detail
            detail_array = normal_detail(detail_array, w, d)
        if detail_array.ndim != 2 or not np.isfinite(detail_array).all():
            parser.error("Invalid neural residual array")
        residual = resize(detail_array, shape)[::-1]
        residual = np.clip(residual, -.32, .32) * args.detail_strength
        signed_residual = -residual if args.invert else residual
        if args.moge_weights:
            from normal_detail import fit_normal_relief
            updated, normal_fit = fit_normal_relief(z, signed_residual, args.base_mm, args.relief_mm)
        else:
            updated = np.clip(z + signed_residual, args.base_mm, args.base_mm + args.relief_mm)
        detail_delta_range = [round(float(np.min(updated-z)), 5), round(float(np.max(updated-z)), 5)]
        z = np.ascontiguousarray(updated)
    height_levels = None
    if args.height_levels:
        reference = native_report["nominal_plane_z_mm"] if native_report else args.base_mm
        z, height_levels = quantize_height_field(
            z, args.base_mm, args.relief_mm, args.height_levels, reference)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".relief-", dir=args.output.parent) as temp:
        temp = Path(temp)
        s = temp / args.output.name
        qa = write_stl(s, z, w, d)
        qa.update(mode=args.mode, model=("Intuition Native (experimental)" if native else "Depth Anything V2 Small") if weight else None,
                  model_sha256=weight, inference=inference if weight else None, input_sha256=sha(args.input), source_px=source_size,
                  crop=args.crop, base_mm=args.base_mm, grid_xy=list(reversed(shape)),
                  detail_backend="trained-cnn" if args.detail_weights else "moge-2-onnx" if args.moge_weights else None,
                  detail_checkpoint_sha256=sha(detail_path) if detail_path else None,
                  detail_strength=args.detail_strength if detail_path else None, detail_delta_range_mm=detail_delta_range)
        if height_levels is not None:
            qa["height_levels"] = height_levels
        if normal_fit is not None:
            qa["normal_fit"] = normal_fit
        if native_report is not None:
            qa["native_mapping"] = native_report
        h = np.uint16(np.clip(np.rint((z[::-1] - args.base_mm) / args.relief_mm * 65535), 0, 65535))
        Image.fromarray(h).save(temp / paths["height"].name)
        preview(z, w, d, temp / paths["preview"].name)
        (temp / paths["qa"].name).write_text(json.dumps(qa, indent=2) + "\n")
        # Publish by hard link on the same volume. This is atomic and never overwrites.
        created = []
        try:
            for f in [*paths.values(), args.output]:
                os.link(temp / f.name, f)
                created.append(f)
        except OSError:
            for f in created:
                f.unlink()
            raise
    print(json.dumps(qa, indent=2), flush=True)

if __name__ == "__main__":
    main()
