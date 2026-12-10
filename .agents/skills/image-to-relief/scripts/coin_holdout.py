"""Build paired diffuse-texture renders and scan depths from two Nummi Digitali coins."""
import argparse
import hashlib
import json
import struct
import zipfile
from pathlib import Path

import numpy as np

SOURCES = {
    "26078": ("008", "a9a07051d6a88a7b75c4f2d23ba47c51b8eed27c012ba518fd2cd1396b4d79c2"),
    "26269": ("009", "51fa344da8c2edb2ac15050540d9bc48f9faf6997c05477b3bba55eb564bd710"),
}
DOI = "https://doi.org/10.1371/journal.pone.0332151"
SIZE = 320


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def mesh_triangles(data):
    """Read only the identity-transformed indexed triangle meshes in the pinned archives."""
    meshes = []

    def scan(start, end, mesh=None):
        while start + 6 <= end:
            kind, size = struct.unpack_from("<HI", data, start)
            pos, stop = start + 6, start + size
            if not pos <= stop <= end:
                raise ValueError("3DS chunk exceeds parent")
            if kind in (0x4D4D, 0x3D3D):
                scan(pos, stop)
            elif kind == 0x4000:
                scan(data.index(0, pos, stop) + 1, stop)
            elif kind == 0x4100:
                obj = {}
                scan(pos, stop, obj)
                meshes.append(obj)
            elif kind in (0x4110, 0x4120, 0x4140):
                cols = {0x4110: 3, 0x4120: 4, 0x4140: 2}[kind]
                dt = np.dtype("<u2" if kind == 0x4120 else "<f4")
                if mesh is None or pos + 2 > stop:
                    raise ValueError("unexpected 3DS array")
                count = struct.unpack_from("<H", data, pos)[0] * cols
                if pos + 2 + count * dt.itemsize > stop:
                    raise ValueError("3DS array exceeds chunk")
                mesh[kind] = np.frombuffer(data, dtype=dt, count=count, offset=pos+2).reshape(-1, cols)
            elif kind == 0x4160:
                identity = (1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0)
                if size != 54 or not np.allclose(struct.unpack_from("<12f", data, pos), identity):
                    raise ValueError("3DS object transform is not identity")
            start = stop
        if start != end:
            raise ValueError("incomplete 3DS chunk")

    scan(0, len(data))
    if not meshes:
        raise ValueError("3DS contains no triangle meshes")
    points, uv = [], []
    for mesh in meshes:
        faces = mesh[0x4120][:, :3]
        if len(mesh[0x4110]) != len(mesh[0x4140]) or faces.max() >= len(mesh[0x4110]):
            raise ValueError("mesh, face and UV indices do not agree")
        points.append(mesh[0x4110][faces])
        uv.append(mesh[0x4140][faces])
    return np.concatenate(points).astype(float), np.concatenate(uv).astype(float)


def raster(tri, uv, size):
    """Rasterize at pixel centers; a single winning triangle supplies both z and UV."""
    depth = np.full(size*size, -np.inf)
    uv_at = np.zeros((size*size, 2))
    for i in range(0, len(tri), 8192):
        a, t = tri[i:i+8192], uv[i:i+8192]
        lo = np.maximum(0, np.ceil(a[:, :, :2].min(1)).astype(int))
        hi = np.minimum(size-1, np.floor(a[:, :, :2].max(1)).astype(int))
        u, w = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
        area = u[:, 0]*w[:, 1] - u[:, 1]*w[:, 0]
        valid = (np.abs(area) > 1e-9) & (hi >= lo).all(1)
        a, t, lo, hi, u, w, area = (x[valid] for x in (a, t, lo, hi, u, w, area))
        dx = hi[:, 0]-lo[:, 0]+1
        count = dx*(hi[:, 1]-lo[:, 1]+1)
        idx = np.repeat(np.arange(len(a)), count)
        offset = np.arange(len(idx)) - (np.cumsum(count)-count)[idx]
        xx, yy = lo[idx, 0]+offset%dx[idx], lo[idx, 1]+offset//dx[idx]
        x, y = xx-a[idx, 0, 0], yy-a[idx, 0, 1]
        b = (x*w[idx, 1]-y*w[idx, 0])/area[idx]
        c = (u[idx, 0]*y-u[idx, 1]*x)/area[idx]
        ok = (b >= -1e-9) & (c >= -1e-9) & (b+c <= 1+1e-9)
        b, c, idx = b[ok], c[ok], idx[ok]
        pixel = yy[ok]*size+xx[ok]
        z = a[idx, 0, 2]+b*u[idx, 2]+c*w[idx, 2]
        order = np.lexsort((-z, pixel))
        chosen = order[np.r_[True, np.diff(pixel[order]) != 0]] if len(order) else order
        chosen = chosen[z[chosen] > depth[pixel[chosen]]]
        hit = idx[chosen]
        depth[pixel[chosen]] = z[chosen]
        uv_at[pixel[chosen]] = (t[hit, 0]+b[chosen, None]*(t[hit, 1]-t[hit, 0])
                                +c[chosen, None]*(t[hit, 2]-t[hit, 0]))
    return depth.reshape(size, size), uv_at.reshape(size, size, 2)


def project(archive, coin, output):
    from io import BytesIO
    from PIL import Image
    supplement, agreed_hash = SOURCES[coin]
    if digest(archive) != agreed_hash:
        raise ValueError("unexpected archive SHA-256")
    with zipfile.ZipFile(archive) as src:
        points, uv = mesh_triangles(src.read(coin+"_2.3ds"))
        texture = np.asarray(Image.open(BytesIO(src.read(coin+"_2.png"))).convert("RGB"))
    for name, sign in (("A", 1), ("B", -1)):
        tri = points[:, :, [0, 2, 1]].copy() * [sign, -1, sign]
        low, high = tri[:, :, :2].min((0, 1)), tri[:, :, :2].max((0, 1))
        tri[:, :, :2] = (tri[:, :, :2]-(low+high)/2)*((SIZE-17)/max(high-low))+(SIZE-1)/2
        depth, texel = raster(tri, uv, SIZE)
        valid = np.isfinite(depth)
        height, width = texture.shape[:2]
        x = np.rint(texel[:, :, 0]*(width-1)).astype(int).clip(0, width-1)
        y = np.rint((1-texel[:, :, 1])*(height-1)).astype(int).clip(0, height-1)
        rgb = texture[y, x].copy()
        rgb[~valid] = 45
        q1, q99 = np.percentile(depth[valid], [1, 99])
        if not q99 > q1:
            raise ValueError("degenerate scan range")
        dest = output / coin / name
        dest.mkdir(parents=True)
        Image.fromarray(rgb).save(dest/"texture-render.png")
        np.savez_compressed(dest/"projection.npz",
                            rgb=np.moveaxis(rgb.astype(np.float32)/255, -1, 0),
                            height_relative=np.where(valid, (depth-q1)/(q99-q1), 0),
                            valid=valid)


def evaluate(fixtures, model_dir):
    import torch
    from benchmark_scan import depth_control
    torch.set_num_threads(4)
    files = [fixtures / coin / face / "projection.npz" for coin in SOURCES for face in ("A", "B")]
    with_arrays = []
    for path in files:
        with np.load(path, allow_pickle=False) as data:
            with_arrays.append(tuple(data[k] for k in ("rgb", "height_relative", "valid")))
    predictions = depth_control(np.stack([d[0] for d in with_arrays]), model_dir, 1)
    out = {
        "case_kind": "scan_aligned_photo_texture_render_not_raw_photo",
        "used_for": "external_diagnostic_held_out_by_coin_no_training",
        "height_units": "relative within face; truth clipped at scan P01 and P99; not mm",
        "depth_anything_sha256": digest(model_dir/"model.safetensors"),
        "groups": {},
    }
    for path, (_, depth, mask), pred in zip(files, with_arrays, predictions):
        coin, face = path.parent.parent.name, path.parent.name
        s, h = SOURCES[coin]
        group = out["groups"].setdefault(coin, {"source": DOI+".s"+s, "archive_sha256": h, "faces": {}})
        truth, p = depth[mask].clip(0, 1), pred[mask]
        th = float(np.median(truth))
        group["faces"][face] = {
            "render_sha256": digest(path.parent/"texture-render.png"),
            "surface_pixels": int(mask.sum()),
            "depth_anything_correlation": round(float(np.corrcoef(truth, p)[0, 1]), 6) if p.std() else None,
            "depth_anything_relative_mae": round(float(np.abs(truth-p).mean()), 6),
            "oracle_constant_median_relative_mae": round(float(np.abs(truth-th).mean()), 6),
        }
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    build = modes.add_parser("build")
    build.add_argument("coin", choices=SOURCES)
    build.add_argument("archive", type=Path)
    build.add_argument("output", type=Path)
    score = modes.add_parser("score")
    score.add_argument("fixtures", type=Path)
    score.add_argument("model_dir", type=Path)
    score.add_argument("report", type=Path)
    args = parser.parse_args()
    if args.mode == "build":
        project(args.archive, args.coin, args.output)
    else:
        with args.report.open("x") as out:
            json.dump(evaluate(args.fixtures, args.model_dir), out, indent=2)
            out.write("\n")


if __name__ == "__main__":
    main()
