"""Check whether real scanned detail survives hypothetical local alignment error."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tarfile

import numpy as np

SOURCE = "https://www.ipol.im/pub/art/2011/dalmm_ps/revisions/2011-09-27/dalmm.html#anubis-bas-relief"
ARCHIVE_HASH = "41c69fadccc4587ad0a8b7d611f7eafb6390f05ee3adca09eab3e85914d99cc6"
ORIGIN = (-876, 226)
STEP = .25
SHAPE = (1182, 778)
WINDOWS = {"kilt_pleats": (211, 363, 263, 398),
           "headpiece": (238, 212, 271, 257),
           "visually_flat_candidate": (333, 164, 365, 196)}
DEPTH = .10


def raster(archive):
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != ARCHIVE_HASH:
            raise ValueError("Expected the original IPOL Anubis scan archive.")
    h, w = SHAPE
    counts = np.zeros((2, h*w), dtype=np.int32)
    sums = np.zeros((2, h*w))
    sweeps = set()
    with tarfile.open(archive, "r|gz") as stream:
        for item in stream:
            if not (item.isfile() and re.fullmatch(r"farman_anubis/A0_B0_(\d+).asc", item.name)):
                continue
            sweeps.add(item.name)
            with stream.extractfile(item) as raw:
                points = np.loadtxt(raw, dtype=np.float32)
            for i in range(2):
                xyz = points[i::2]
                x = np.floor((xyz[:, 0] - ORIGIN[0])/STEP).astype(int)
                y = np.floor((ORIGIN[1] - xyz[:, 1])/STEP).astype(int)
                good = (x >= 0) & (x < w) & (y >= 0) & (y < h)
                ids = (y*w + x)[good]
                counts[i] += np.bincount(ids, minlength=h*w)
                sums[i] += np.bincount(ids, weights=xyz[good, 2], minlength=h*w)
    if len(sweeps) != 12:
        raise ValueError(f"Expected 12 front sweeps; found {len(sweeps)}.")
    nz = counts > 0
    averages = np.divide(sums, counts, out=np.zeros_like(sums), where=nz)
    return averages.reshape(2, *SHAPE), nz.reshape(2, *SHAPE)


def evaluate(z, coverage, bounds, shoulder_mm, uncertainty_mm):
    x0, y0, x1, y1 = [2*i for i in bounds]  # source boxes are on the 0.5 mm raster
    k, r = round(shoulder_mm/STEP), round(uncertainty_mm/STEP)
    # Same eligible centers for every uncertainty radius; full border ensures no wrap.
    x0, x1 = x0+k+8, x1-k-8
    y0, y1 = y0+8, y1-8
    if not (x1 > x0 and y1 > y0 and r <= 8):
        raise ValueError("Window could not accommodate the shifted profiles.")
    lo = np.full((y1-y0, x1-x0), np.inf)
    hi = np.full_like(lo, -np.inf)
    valid = np.ones(lo.shape, dtype=bool)
    shifts = 0
    for dy in range(-r, r+1):
        for dx in range(-r, r+1):
            if dx*dx+dy*dy > r*r:
                continue
            shifts += 1
            yy = slice(y0+dy, y1+dy)
            xx = [slice(x0+dx+i, x1+dx+i) for i in (-k, 0, k)]
            a, b, c = (z[:, yy, p] for p in xx)
            valid &= np.logical_and.reduce([coverage[:, yy, p].all(0) for p in xx])
            # Front points are scanned from lower Z (verified against the raw plate face).
            d = (a+c)*.5-b
            lo = np.minimum(lo, d.min(0))
            hi = np.maximum(hi, d.max(0))
            if dx == dy == 0:
                base_lo, base_hi = d.min(0), d.max(0)
    trough = valid & (base_hi <= -DEPTH)
    peak = valid & (base_lo >= DEPTH)
    return {
        "offsets": shifts, "common_scan_pixels": int(valid.sum()),
        "nominal_trough_pixels": int(trough.sum()), "nominal_peak_pixels": int(peak.sum()),
        "trough_robust_pixels": int((trough & (hi <= -DEPTH)).sum()),
        "peak_robust_pixels": int((peak & (lo >= DEPTH)).sum()),
        "nominal_trough_pixels_with_opposite_peak": int((trough & (hi >= DEPTH)).sum()),
        "nominal_peak_pixels_with_opposite_trough": int((peak & (lo <= -DEPTH)).sum()),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    z, mask = raster(args.archive)
    out = {
        "source": SOURCE, "archive_sha256": ARCHIVE_HASH, "source_license": "CC BY 3.0",
        "scope": "Scan-only stress test for horizontal profiles, not a calibrated photo registration, model score or independent groove count.",
        "step_mm": STEP, "signed_threshold_mm": DEPTH,
        "scan_splits": "Even/odd rows of each front-facing sweep; sampling repeatability, not independent measurements.",
        "offsets": "All integer-grid translations in each disk, same window and common coverage within each shoulder spacing.",
        "origins": {"xy_mm": ORIGIN, "h_w": SHAPE},
        "windows": {name: {"crop_xyxy_0.5mm": bounds, "shoulder_profiles": {
            str(k): {str(r): evaluate(z, mask, bounds, k, r) for r in (0, .5, 1, 1.5, 2)}
            for k in (1, 2, 3)}} for name, bounds in WINDOWS.items()},
    }
    args.report.write_text(json.dumps(out, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
