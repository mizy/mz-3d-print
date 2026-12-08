# Tainan carved-panel benchmark: original-photo registration

This qualifies **two original photos of one held-out specimen**, not a trained-model improvement. Neither image was selected by model output: they are the first and last capture filenames in the release. The painted figures, shallow carved ornament, and visibly different illumination are useful for checking whether the same geometry survives a change of lighting. The camera/light poses are not independently calibrated here.

- Source: [RTI–3D Auditable Registration Dataset, v1.0](https://zenodo.org/records/22047335), CC BY 4.0. Use the archive's `checksums_sha256.csv`, the fixed unmarked session B reference PNG, and original `DSC04102.JPG` and `DSC04147.JPG` (paths and SHA-256 in the JSON). The photos are EXIF-oriented to 4000 × 6000, then resized to 900 × 1350 **for matching only**. Do not substitute the unmarked release PNG when evaluating original-image inference.
- Method: reciprocal SIFT ratio matches, projective fit on one parity of fixed 180 px checkerboard tiles, and residuals on the other parity. The JSON matrices map release reference coordinates directly to **EXIF-oriented original image pixels**. The 2D contact sheets are useful for checking the alignment visually, not for selecting a transform based on predicted geometry.
- Scores below are at 900 × 1350. The 95th percentile includes held-out mismatches rather than silently discarding them. Spatial support is the convex hull of held-out correspondences within 2 px, not valid 3D coverage.

| Original frame | Fit inliers | Held-out within 2 px | Held-out p95 | Spatial support |
| --- | ---: | ---: | ---: | ---: |
| DSC04102 | 487 | 467 / 502 | 2.25 px | 77.1% |
| DSC04147 | 594 | 528 / 559 | 2.06 px | 75.3% |

**Important limit:** this is photo-to-photo registration only. The release's projected 3D ROI-to-photo affine estimate has 6.79 px RMSE on its four published fixed validation points, which are not a new independent landmark set. Restrict an initial geometry score to broad 25–80 px structure, audit the ROI-to-photo transform separately, and report relative/unsigned metrics until depth sign and physical scale are independently established. There is no model score or default change in this report. Keep both captures grouped with the same specimen in any split.

## Replay

Extract the named files from the release and run:

```sh
python scripts/benchmark_tainan_photo_registration.py /path/to/extracted-release /tmp/tainan-registration --contact-sheets
```

Verified with Python 3.12, scikit-image 0.26.0, Pillow 12.3.0, NumPy 2.5.1 and SciPy 1.18.0. The source photos and contact sheets are not checked in.
