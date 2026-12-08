"""Real Keyence microscope RGB and co-registered height; never image-derived truth."""
from __future__ import annotations
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import urllib.request
import zipfile

import numpy as np
from scipy.stats import rankdata

FIXTURE = Path(__file__).resolve().parents[1] / "benchmarks/hannover-notch-fixtures-v1.json"
ROOT = "https://data.uni-hannover.de/vault/imr/siemens/micro-topo/"


class BoundedRemoteZip(io.RawIOBase):
    """Read validated single byte ranges; never accept a whole-archive fallback."""
    def __init__(self, part: int):
        if part not in {3, 5}:
            raise ValueError("unknown fixture archive")
        self.url = ROOT + f"measurement_data_part_{part}.zip"
        self.pos = 0
        self.budget = 16 * 2**20
        _, self.size = self._get("bytes=-1", 1)
    def _get(self, header, count):
        if not 0 < count <= self.budget:
            raise IOError("range budget exceeded")
        req = urllib.request.Request(self.url, headers={"Range": header, "Accept-Encoding": "identity"})
        with urllib.request.urlopen(req, timeout=35) as stream:
            m = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", stream.headers.get("Content-Range", ""))
            if stream.status != 206 or m is None:
                raise IOError("expected HTTP 206 with exact byte range")
            start, end, total = map(int, m.groups())
            expected = f"bytes={start}-{end}" if not header.startswith("bytes=-") else f"bytes=-{total-start}"
            if end - start + 1 != count or expected != header:
                raise IOError("server returned the wrong range")
            data = stream.read(count + 1)
        if len(data) != count:
            raise IOError("short archive read")
        self.budget -= count
        return data, total
    def seekable(self):
        return True
    def readable(self):
        return True
    def tell(self):
        return self.pos
    def seek(self, offset, whence=0):
        result = (0, self.pos, self.size)[whence] + offset
        if result < 0:
            raise ValueError("negative archive offset")
        self.pos = result
        return result
    def read(self, n=-1):
        n = self.size - self.pos if n < 0 else min(n, self.size - self.pos)
        if n <= 0:
            return b""
        data, size = self._get(f"bytes={self.pos}-{self.pos+n-1}", n)
        if size != self.size:
            raise IOError("archive size changed")
        self.pos += n
        return data


def obtain(f, dest):
    # zipfile also validates member CRC on full reads; SHA-256 pins author bytes.
    with BoundedRemoteZip(f["part"]) as src, zipfile.ZipFile(src) as archive:
        blobs = [archive.read(name) for name in f["members"]]
    if [sha256(b).hexdigest() for b in blobs] != f["hashes"]:
        raise ValueError("unexpected source member bytes")
    rgb, h = [np.load(io.BytesIO(b), allow_pickle=False) for b in blobs]
    if h.shape != tuple(f["shape"]) or rgb.shape != (*h.shape, 3) or rgb.dtype != np.uint8:
        raise ValueError("unexpected camera grid")
    np.save(dest / (f["stem"]+".npy"), rgb, allow_pickle=False)
    # Author metadata: 0.1 nanometers per stored height digit.
    np.save(dest / (f["stem"]+"-mm.npy"), h.astype("float64") * 1e-7, allow_pickle=False)


def auc(score, positive):
    k = int(np.sum(positive))
    other = len(score) - k
    if min(k, other) < 1:
        raise ValueError("need both classes")
    return float((rankdata(score)[positive].sum() - k*(k+1)/2)/(k*other))


def evaluate(f, data):
    stem = f["stem"]
    load = lambda suffix: np.load(data / f"{stem}{suffix}.npy", allow_pickle=False)
    rgb, z, pred = load(""), load("-mm"), load("-depth")
    if z.shape != tuple(f["shape"]) or rgb.shape != (*z.shape,3) or pred.shape != z.shape:
        raise ValueError("mismatched registered grids")
    if not (np.isfinite(pred).all() and rgb.dtype == np.uint8):
        raise ValueError("unexpected model array")
    y, x = np.indices(z.shape)
    good = (z > 0) & np.isfinite(z)
    gray = rgb @ np.array([.2126,.7152,.0722])
    if f["group"] == "JC-Kerbe":
        # Fixed diagonal corridor picked from the scan before predictions were inspected.
        cx = np.rint(950 - 1.15*np.arange(len(z))).astype(int)
        offset = x-cx[:,None]
        rows = (y[:,0] >= 170) & (y[:,0] <= 565)
        left = (offset >= -180)&(offset <= -125)
        right = (offset >= 125)&(offset <= 180)
        body = abs(offset) <= 38
        rows &= np.logical_and.reduce([(mask & good).sum(axis=1) >= .9*mask.sum(axis=1) for mask in (left,right,body)])
        chosen = rows[:,None] & (left|right|body) & good
        def relative(a):
            # Fit the local cross-section from shoulders, not from the observed notch.
            def summary(mask):
                return np.array([np.median(a[i, (mask&good)[i]]) for i in np.where(rows)[0]])
            return summary(body) - (summary(left)+summary(right))/2
        delta = relative(z)
        pred_delta, dark_delta = relative(pred), relative(gray)
        ref_sign = delta < -0.01
        if not np.any(ref_sign):
            raise ValueError('no measured notch rows exceed 0.01 mm')
        return {"valid_pixels":int(chosen.sum()),"scored_rows":int(rows.sum()),
                "reference_median_mm":float(np.median(delta)),
                "rows_at_least_0.01_mm_deep":int(ref_sign.sum()),
                "relative_disparity_median":float(np.median(pred_delta)),
                "correct_depression_sign_rows":int((pred_delta[ref_sign]<0).sum()),
                "darker_baseline_rows":int((dark_delta[ref_sign]<0).sum()),
                "relative_notch_core_auc":auc(-pred[chosen],body[chosen]),
                "darker_baseline_notch_core_auc":auc(-gray[chosen],body[chosen])}
    roi = good & (x>=64)&(x<960)&(y>=64)&(y<704)
    design = np.stack([np.ones(roi.sum()),x[roi]/1024,y[roi]/768],axis=1)
    def residual(a):
        v=a[roi].astype(float)
        return v - design@np.linalg.lstsq(design,v,rcond=None)[0]
    texture = residual(gray)
    h, d = residual(z),residual(pred)
    dark = texture <= np.quantile(texture,.1)
    bright = texture >= np.quantile(texture,.9)
    return {"valid_pixels":int(roi.sum()),
            "reference_abs_residual_p99_mm":float(np.quantile(abs(h),.99)),
            "dark_minus_bright_reference_mm":float(np.median(h[dark])-np.median(h[bright])),
            "dark_minus_bright_relative_disparity":float(np.median(d[dark])-np.median(d[bright]))}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("data",type=Path)
    p.add_argument("report",type=Path,nargs="?")
    p.add_argument("--acquire",action="store_true")
    p.add_argument("--weights",type=Path)
    a = p.parse_args()
    fixtures = json.loads(FIXTURE.read_text())
    if a.acquire:
        a.data.mkdir(parents=True,exist_ok=True)
        for f in fixtures:
            obtain(f,a.data)
        return
    if not a.report or not a.weights:
        p.error("score requires report path and --weights")
    scores = {f["group"]:evaluate(f,a.data) for f in fixtures}
    report = {"source":"https://doi.org/10.25835/pngok8op","license":"CC BY-NC 3.0; local noncommercial validation only",
              "model":"Depth Anything V2 Small; RGB only; requested 720 px",
              "weights_sha256":sha256(a.weights.read_bytes()).hexdigest(),
              "scope":"Two physically distinct specimens: one bare notch, one textured control without deliberate defect; rows are not independent. Relative model output is not millimeters. Not a painted negative, opposite-light pair, or print qualification.",
              "scores":scores}
    a.report.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")

if __name__ == "__main__":
    main()
