# Synthetic lighting control for real DiLiGenT10² captures

[Capture and reference source](https://photometricstereo.github.io/diligent102.html).
The goal is to tell whether the frozen checkpoint can react to the reference geometry
in a simpler rendered image. This is **not** an improvement on real photos, training
data, a model choice, or a measurement of depth in millimetres.

Render the registered reference normals with a constant diffuse material, fixed
ambient 0.25 and diffuse 0.65, no camera-response fit, and each matched capture's
measured light direction. Score with the same reference support, band and frozen
Marigold recipe as the real-photo benchmark. The generated frames are separate from
the real-photo rows. Under this control, SPIKE 47 signed gain rises from effectively
zero to 0.596, and relative error drops from 1.000 to 0.517. SPIKE 31 remains weak
(error 0.981); GOLF 30 worsens (0.841 to 0.865). This shows the model can respond in
some lighting conditions; it does not isolate which real-image factors caused the gap.

Generate PNGs using `benchmark_diligent102_oracle_render.py DATA FIXTURE RENDERS`
with `diligent102-details-fixtures-v1.json` as FIXTURE. To compute render normals
with the already pinned runner, use a local copy of FIXTURE that changes only
`prediction.files[*].rgb_sha256` to the rendered PNG hashes, then run
`benchmark_diligent102_details.py RENDERS RENDER_FIXTURE PRED --predict-checkpoint CHECKPOINT`.
Place the generated PNGs beside the .npy files under PRED. Score with
`benchmark_diligent102_oracle_render.py DATA FIXTURE PRED --score-output REPLAY.json`.
