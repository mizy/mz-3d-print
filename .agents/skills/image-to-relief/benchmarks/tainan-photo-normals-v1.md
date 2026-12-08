# Tainan relief: similar predictions are not geometric agreement

Frozen Marigold normals on two independent original captures, **one held-out painted relief**. The two photos are processed separately. Neither is warped, cropped, relit, or substituted by the unmarked reference used for registration.

| Compared broad relief slopes | Global unsigned cosine | Relative RMSE after best global gain/sign |
| --- | ---: | ---: |
| DSC04102 vs projected 3D reference | 0.280 | 0.960 |
| DSC04147 vs projected 3D reference | 0.304 | 0.953 |
| DSC04102 vs DSC04147 | 0.880 | 0.475 |

The two predictions agree much more with each other than with the measured geometry. **Cross-capture agreement alone is not a useful acceptance test on this specimen.** A plausible failure is that the network retains stable painted/illustrated features as shape; the experiment does not isolate that cause. The fit in the right column uses the reference slope to allow one optimal global gain and sign, so it is an optimistic diagnostic, not deployable correction. Flat prediction would yield 1.0 in that column.

## Method and limits

- Source: [RTI–3D Auditable Registration Dataset, v1.0](https://zenodo.org/records/22047335), CC BY 4.0. Use the checksum CSV, original JPGs, the projected ROI NPZ and the author's 12-point affine report. [Photo registration](tainan-photo-registration-v1.md) supplies the independent pixel mapping.
- Compare only the broad 25–80 ROI-px Gaussian-sigma band, on the top 20% measured band slope magnitudes in a fixed common ROI (101,329 pixels). Transfer gradients with the projection Jacobian. A normal below the fixed positive-z validity threshold does not erase a pixel from the reference's scoring mask.
- The release's projection has about 6.79 comparison pixels of published registration RMSE. The reference PCA depth sign has not been independently established, so report unsigned agreement with the geometry. No metric scale, no fine-groove scores, and no change to the default model. Two captures count as one object, never as independent train/test objects.

## Replay

The JSON pins inputs, predictions, model and parameters. The inference script uses the existing Marigold verification dependencies and the local FP16 checkpoint pinned in the repository's DiLiGenT fixture. The score can be rerun from the prediction NPys without GPU/inference dependencies.

```sh
PYTHONPATH=./scripts python scripts/predict_tainan_photo_normals.py /path/to/release /path/to/checkpoint /tmp/tainan-pred
python scripts/benchmark_tainan_photo_normals.py /path/to/release /tmp/tainan-pred
```
