# DiLiGenT10²: six-light local-detail control

The [original capture set](https://photometricstereo.github.io/diligent102.html) provides
registered CAD reference normals and calibrated illumination. Select six unique captures
per specimen by nearest calibrated directions to an evenly spaced ring (z=0.65).
Only the selected image members and intensity files are added to the local dataset,
not to Git; their checksums are in the fixture. Use the same reference-normal
support and 3–20 pixel detail band as diligent102-details-marigold-v1.json.

With light strengths accounted for, fit one Lambertian normal to the six brightness
values. Drop readings at 0–5 or 250–255 (8-bit); label a pixel reliable only if
at least three lights remain and the condition number is ≤4. The fixed-support
score uses an explicitly labeled full-light fallback for rejected pixels; the
reliable score additionally excludes pixels whose filtering neighborhood materially
uses that fallback. In this run both masks coincide on each specimen.

| Specimen | Six-light signed slope gain | Single-photo gains | Six-light relative error | Best single-photo error |
| --- | ---: | ---: | ---: | ---: |
| GOLF_POM | 0.156 | 0.007, 0.161 | 0.851 | 0.841 |
| SPIKE_POM | 0.095 | 0.00003, -0.00013 | 0.911 | 1.000 |

A gain of 1 would match the reference detail amplitude in the least-squares sense;
relative error 1 is the flat-detail baseline. SPIKE contains recoverable directional
evidence across lighting, but amplitude remains weak, and GOLF does not improve
on the best single photo. No height in mm was measured. This is a multi-photo
diagnostic only, not a candidate for the single-photo web or STL pipeline.

Replay using the same local dataset layout and frozen Marigold predictions as the
single-photo benchmark, plus the members listed in the ring fixture:

```sh
python scripts/benchmark_diligent102_multilight.py DATA_DIR \
  benchmarks/diligent102-details-fixtures-v1.json \
  benchmarks/diligent102-multilight-fixtures-v1.json /tmp/ring-replay.json
```
