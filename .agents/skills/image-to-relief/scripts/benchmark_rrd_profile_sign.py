"""Measure local center-versus-shoulder polarity on held-out RRD real photos."""
import argparse
import json
from pathlib import Path

import numpy as np

RADII = (8, 16)
MIN_CONTRAST = 0.04  # fraction of the reference's percentile-normalized range


def profile(z, r, axis):
    f = np.moveaxis(z, axis, -1)
    return f[..., r:-r] - 0.5 * (f[..., :-2*r] + f[..., 2*r:])


def stable_masks(y, valid, r, axis):
    # Exclude clips and missing data along the full cross-section, not only its three probes.
    valid = valid & np.isfinite(y) & (y > .01) & (y < .99)
    seg = np.lib.stride_tricks.sliding_window_view(np.moveaxis(valid, axis, -1), 2*r+1, axis=-1)
    good = np.lib.stride_tricks.sliding_window_view(seg.all(axis=-1), (3, 3)).all(axis=(-2, -1))
    c = profile(y, r, axis)
    local = np.lib.stride_tricks.sliding_window_view(c, (3, 3))
    return (good & (local.min(axis=(-2, -1)) >= MIN_CONTRAST),
            good & (local.max(axis=(-2, -1)) <= -MIN_CONTRAST))


def paired_counts(z, r, axis, masks):
    c = profile(z, r, axis)[1:-1, 1:-1]
    return [int(np.count_nonzero((sgn*c > 1e-7) & mask))
            for sgn, mask in zip((1, -1), masks)]


def verify():
    t = np.linspace(-1, 1, 97)
    xx, yy = np.meshgrid(t, t)
    for axis in (0, 1):
        u = yy if axis == 0 else xx
        line = .5 + .1*xx - .05*yy
        assert np.max(np.abs(profile(line, 8, axis))) < 1e-12
        shape = line + .17*np.exp(-((u + .36)/.1)**2) - .17*np.exp(-((u - .36)/.1)**2)
        m = stable_masks(shape, np.ones(shape.shape, bool), 8, axis)
        assert all(a.any() for a in m)
        assert paired_counts(shape, 8, axis, m) == [int(a.sum()) for a in m]
        assert paired_counts(-shape, 8, axis, m) == [0, 0]
        assert paired_counts(line, 8, axis, m) == [0, 0]
        valid = np.ones(shape.shape, bool)
        if axis == 1:
            valid[:, ::8] = False
        else:
            valid[::8, :] = False
        assert not any(a.any() for a in stable_masks(shape, valid, 8, axis))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("fixture", "model", "fit", "weights", "native_coarse", "native_detail", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    if a.output.exists():
        p.error("Choose a fresh report path")
    verify()
    import torch
    from benchmark_gated_detail import context, run, sha
    from benchmark_native import input_rgb, model, predict
    from intuition_relief import load_model
    torch.set_num_threads(3)
    manifest = json.loads((a.fixture/"manifest.json").read_text())
    if (manifest["split"], manifest["input_kind"], manifest["archive_sha256"]) != (
        "external_holdout_only", "registered_real_photo",
        "cce3cef4d1713f919bd581e5d84155b0e8bdf6106809540a7357e5c21ef29fa0",
    ):
        p.error("Unexpected fixture or split")
    ctx = context(a.model, a.fit, a.weights)
    coarse = load_model(str(a.native_coarse))
    detail = model(a.native_detail, sha(a.native_coarse))
    names = ("native", "fitted_frozen_prior", "gated_candidate", "oracle", "flipped_oracle", "flat")
    report = dict(protocol="rrd-local-polarity-v1", source=manifest["source"],
                  archive_sha256=manifest["archive_sha256"], holdout_only=True,
                  radius_px=list(RADII), min_relative_reference_contrast=MIN_CONTRAST,
                  reference_stability="same sign above threshold under all +/-1 px offsets; not absolute registration proof",
                  note="Relative center vs shoulders, not millimetre depth or annotated individual grooves. "
                       "Panels share one site. The oracle uses reference depth, not a model.",
                  checkpoint_sha256={k:sha(getattr(a,k)) for k in ("fit","weights","native_coarse","native_detail")},
                  depth_model_sha256=sha(a.model/"model.safetensors"), per_panel={})
    for case in manifest["samples"]:
        folder = a.fixture/case["id"]
        with np.load(folder/"registered.npz", allow_pickle=False) as f:
            y, valid = f["height_relative"], f["valid"]
        rgb = input_rgb(folder/"photo.png", max(y.shape))
        if rgb.shape[-2:] != y.shape:
            raise ValueError("RGB and scan shape differ")
        z = predict(coarse, [detail], rgb[None])[0][0]
        maps = (z, *run(rgb, *ctx), y, -y, np.zeros_like(y))
        if any(v.shape != y.shape or not np.isfinite(v[valid]).all() for v in maps):
            raise ValueError("Malformed prediction")
        rows = {}
        for r in RADII:
            totals = np.zeros((len(names), 2), dtype=np.int64)
            counts = np.zeros(2, dtype=np.int64)
            for axis in (0, 1):
                masks = stable_masks(y, valid, r, axis)
                counts += [m.sum() for m in masks]
                totals += [paired_counts(v,r,axis,masks) for v in maps]
            if (counts < 100).any() or not (np.array_equal(totals[3], counts) and (totals[4:] == 0).all()):
                raise ValueError("Insufficient two-sided support or oracle control failed")
            rows[str(r)] = dict(reference_samples=counts.tolist(), sign_order=["raised","recessed"],
                                correct={n:t.tolist() for n,t in zip(names,totals)})
        report["per_panel"][case["id"]] = dict(photo_sha256=case["photo_sha256"],
                                                reference_sha256=case["registered_depth_sha256"], radii=rows)
        print("complete", case["id"], flush=True)
    report["panel_macro_rates"] = {}
    for r in map(str, RADII):
        rows = [row["radii"][r] for row in report["per_panel"].values()]
        report["panel_macro_rates"][r] = {
            n: np.mean([np.divide(q["correct"][n], q["reference_samples"]) for q in rows],axis=0).tolist()
            for n in names}
    with a.output.open("x") as f:
        f.write(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report["panel_macro_rates"], indent=2), flush=True)


if __name__ == "__main__":
    main()
