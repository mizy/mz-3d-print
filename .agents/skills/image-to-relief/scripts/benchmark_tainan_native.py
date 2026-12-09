"""Score coarse and detail height branches on one independently scanned relief."""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import gaussian_filter, map_coordinates

ROOT = Path(__file__).resolve().parents[1]
GEOM = 'data/projected_point_cloud_roi/target_relief_roi.npz'
AFFINE = 'results/affine_12/affine_report.json'
BAND = (25, 80)
OFFSETS = ((0, 0), (7, 0), (-7, 0), (0, 7), (0, -7))
BRANCHES = ('coarse', 'correction', 'height')


def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def band_support(valid):
    return [np.maximum(gaussian_filter(valid.astype(float), s), 1e-7) for s in BAND]


def slope(values, valid, denominator):
    values = np.where(valid, values, 0.)
    band = [gaussian_filter(values, s) / d for s, d in zip(BAND, denominator)]
    return np.stack(np.gradient(band[0] - band[1]), axis=-1)


def cosine(a, b):
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.clip(np.sum(a * b) / norm, -1., 1.)) if norm else 0.


def predict_prior(rgb, model, python, device):
    with tempfile.TemporaryDirectory(prefix='tainan-prior-') as directory:
        inp, out = (Path(directory)/f'{stem}.npy' for stem in ('input', 'depth'))
        np.save(inp, rgb, allow_pickle=False)
        subprocess.run([python, str(ROOT/'scripts/infer.py'), str(inp), str(out),
                        str(model), device, '720'], check=True)
        return np.load(out, allow_pickle=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('release', type=Path)
    ap.add_argument('predictions', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--registration', type=Path, default=ROOT/'benchmarks/tainan-photo-registration-v1.json')
    ap.add_argument('--weights', type=Path, nargs=2,
                    default=[ROOT/'checkpoints'/f'native-{name}.safetensors' for name in ('coarse', 'detail')])
    ap.add_argument('--prior-model', type=Path, help='Also score frozen Depth Anything V2 Small')
    ap.add_argument('--inference-python', default=sys.executable)
    ap.add_argument('--prior-device', default='auto', choices=('auto', 'cpu', 'mps'))
    a = ap.parse_args()
    prior_meta = None
    if a.prior_model is not None:
        config = a.prior_model/'config.json'
        checkpoint = a.prior_model/'model.safetensors'
        # Reuse the frozen checkpoint that was scored, not a different model variant.
        expected = '3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70'
        expected_config = 'c56698d3643dde1f83ea2212759e6b31a22b8f827246a36dd007ee8a22b3ff75'
        if sha(checkpoint) != expected or sha(config) != expected_config:
            raise ValueError('Expected the pinned Depth Anything V2 Small model')
        prior_meta = {'source': 'https://github.com/DepthAnything/Depth-Anything-V2',
                      'model_sha256': expected, 'config_sha256': expected_config,
                      'resolution': 720, 'scope': 'Uncalibrated prediction, not a coarse branch swap or an STL result.'}
    with (a.release/'checksums_sha256.csv').open(encoding='utf-8-sig') as f:
        pins = {row['relative_path']: row['sha256'] for row in csv.DictReader(f)}
    for path in (GEOM, AFFINE):
        if sha(a.release/path) != pins[path]:
            raise ValueError(f'Unexpected release bytes: {path}')
    with np.load(a.release/GEOM, allow_pickle=False) as data:
        xy, samples = data['pixel_xy'], data['pca'][:, 2]
    h, w = 1600, 900
    ids = np.ravel_multi_index((xy[:, 1], xy[:, 0]), (h, w))
    count = np.bincount(ids, minlength=h*w).reshape(h, w)
    scan = np.bincount(ids, weights=samples, minlength=h*w).reshape(h, w)/np.maximum(1, count)
    known = count > 0
    truth = slope(scan, known, band_support(known))
    mag = np.linalg.norm(truth, axis=-1)
    support = gaussian_filter(known.astype(float), BAND[0]) > .14
    support[:80] = support[-80:] = False
    support[:, :80] = support[:, -80:] = False
    affine = np.asarray(json.loads((a.release/AFFINE).read_text())['affine_matrix'])
    reg = json.loads(a.registration.read_text())
    yy, xx = np.mgrid[:h, :w]
    coords = np.stack((xx, yy, np.ones_like(xx)), axis=-1) @ affine.T
    frames = {}
    for name, row in reg['frames'].items():
        rel = f'data/rti_images/{name}.JPG'
        original, pred = a.release/rel, a.predictions/f'{name}.npz'
        if sha(original) != pins[rel] or pins[rel] != row['sha256']:
            raise ValueError(f'Unexpected source photograph: {name}')
        with np.load(pred, allow_pickle=False) as data:
            fields = {k: data[k].astype(np.float64) for k in BRANCHES}
            rgb = data['rgb']
        with Image.open(original) as image:
            image = ImageOps.exif_transpose(image).convert('RGB')
            factor = min(1, 1400/max(image.size))
            dims = tuple(round(i*factor) for i in image.size)
            original_rgb = np.asarray(image.resize(dims, Image.Resampling.LANCZOS))
            np.testing.assert_allclose(rgb.transpose(1, 2, 0)*255, original_rgb, atol=.001, rtol=0)
        prior_sha = None
        if prior_meta is not None:
            raw_prior = predict_prior(original_rgb, a.prior_model, a.inference_python, a.prior_device)
            prior_sha = hashlib.sha256(raw_prior.tobytes()).hexdigest()
            fields['prior'] = raw_prior.astype(np.float64)
        nw, nh = dims
        if any(f.shape != (nh, nw) or not np.isfinite(f).all() for f in fields.values()):
            raise ValueError(f'Invalid prediction field: {name}')
        np.testing.assert_allclose(fields['coarse']+fields['correction'], fields['height'], atol=1e-6)
        # Keep offsets in the published comparison-scale pixels, then convert to native inference pixels.
        p = coords @ np.asarray(row['ref_to_original_oriented']).T
        nx, ny = p[..., 0]/p[..., 2], p[..., 1]/p[..., 2]
        dx, dy = np.asarray(dims)/row['comparison_size']
        rw, rh = row['original_size']
        x, y = (nx+.5)*nw/rw-.5, (ny+.5)*nh/rh-.5
        support &= (x >= 16*dx) & (x < nw-16*dx) & (y >= 16*dy) & (y < nh-16*dy)
        frames[name] = (fields, x, y, dx, dy, sha(pred), pins[rel], prior_sha)
    support &= mag >= np.quantile(mag[support], .8)
    reference = truth[support]
    np.testing.assert_allclose([cosine(reference, reference), cosine(-reference, reference),
                                cosine(np.zeros_like(reference), reference)], [1, -1, 0], atol=1e-12)
    scores, nominal = {}, {}
    for name, (fields, x, y, dx, dy, pred_sha, jpg_sha, prior_sha) in frames.items():
        by_offset = {}
        for mx, my in OFFSETS:
            xp, yp = x+mx*dx, y+my*dy
            valid = (xp >= 0) & (xp < fields['height'].shape[1]-1) & (yp >= 0) & (yp < fields['height'].shape[0]-1)
            if not valid[support].all():
                raise ValueError('Offset would alter the fixed scoring support')
            denominator = band_support(valid)
            gradients = {k: slope(map_coordinates(fields[k], [yp, xp], order=1), valid, denominator)[support]
                         for k in fields if k != 'height'}
            # Resampling, band-pass and gradient are linear on this fixed mask.
            gradients['height'] = gradients['coarse'] + gradients['correction']
            if not (mx or my):
                nominal[name] = gradients
            by_offset[f'{mx},{my}'] = {k: abs(cosine(v, reference)) for k, v in gradients.items()}
        scores[name] = {'original_sha256': jpg_sha, 'prediction_sha256': pred_sha,
                        'unsigned_cosine_by_offset': by_offset,
                        'full_minus_coarse_over_offsets': [min(delta := [v['height']-v['coarse']
                           for v in by_offset.values()]), max(delta)]}
        if prior_sha is not None:
            scores[name]['prior_prediction_array_sha256'] = prior_sha
            gain = [v['prior']-v['height'] for v in by_offset.values()]
            scores[name]['prior_minus_native_height_over_offsets'] = [min(gain), max(gain)]
    first, second = nominal.values()
    result = {'source': 'https://doi.org/10.5281/zenodo.22047335', 'source_license': 'CC-BY-4.0',
              'geometry_sha256': pins[GEOM], 'affine_sha256': pins[AFFINE],
              'registration_sha256': sha(a.registration),
              'checkpoint_sha256': dict(zip(('coarse', 'detail'), map(sha, a.weights))),
              'object_count': 1, 'capture_count': len(frames), 'fixed_support_pixels': int(support.sum()),
              'band_gaussian_sigmas_roi_px': BAND, 'registration_offsets_comparison_px': OFFSETS,
              'controls_truth_negated_and_flat_signed_cosines': [1, -1, 0],
              'scope': 'Unsigned broad geometry agreement only; scan PCA sign unverified. Fixed offsets are a sensitivity probe, not an error model.',
              'results': scores,
              'nominal_cross_capture_signed_cosine': {k: cosine(first[k], second[k]) for k in first}}
    if prior_meta is not None:
        result['frozen_prior'] = prior_meta
    with a.output.open('x') as handle:
        handle.write(json.dumps(result, indent=2, allow_nan=False)+'\n')


if __name__ == '__main__':
    main()
