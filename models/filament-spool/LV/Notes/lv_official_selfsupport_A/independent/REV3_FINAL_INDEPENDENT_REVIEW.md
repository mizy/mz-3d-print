# LV rev3 independent review

STEP SHA256: 5acabebffae12bd0f9c9e569092f8e16929347f8a114bafcb97fea0aa4033fab

Original user project frozen SHA256: 0c2ed6c81a51750fe3e9d5beb36dfe809adec5e09428b4aba7db5b47cac8f4f3. No UI/project changes; no simulation or printing.

## Independent STEP and mesh
Both imported BRep solids valid. Each initial mesh contained 16 repeated-vertex, strictly zero-area triangles (16 boundary edges and 8 nonmanifold edges). Deleting ONLY these degenerate faces gives 0 boundary / 0 nonmanifold edges and watertight meshes. No points moved, no holes filled. Volume changes wide 0, narrow -2.91e-11 mm3. This cleanup is necessary for these slicing copies; do not call the untouched STEP triangulation flawless.

Wide: 376978 triangles; narrow: 363416 triangles.

## Actual sliced results (sum of separate plates, filament estimate)
PETG+ density1.27, .4 nozzle/.2 layer, 2 walls. All CLI return0, empty warning messages.
- lv_rev3: wide 60.040863g + narrow 58.405899g = 118.446762g
- lv_rev3_auto: wide 60.040874g + narrow 58.405899g = 118.446774g
- lv_rev3_low: wide 55.777336g + narrow 54.073845g = 109.851181g

Default:15%grid, top5/min1.0, bottom3/min0, supports off. Auto diagnostic changes ONLY enable_support to1; actual Support and Support interface extrusions are zero for both halves. Low trial retains2walls and bottom3, changes infill5%, top3/min.6 and bottommin.6; supports remain off. No one-wall experiment. Mesh XML identical across process variants; see rev3_config_audit.json.

Default/auto have no Overhang wall paths but Bridge remains: wide1.751059g (z1.8/2/2.2/2.8 and tiny .002877g atz32.8), narrow2.070191g (z1.8/2.2/2.8). Therefore no generated support is not proof of printability or strength. Low variant was not separately auto-support-tested.

## Motifs and limits
Inspected candidate_rev3/preview.png actual-CAD rendering and lv_motif.py: full L+V (all SVG paths), pointed flower, diamond flower and circular flower are visibly present; oldrev1/rev2 missingV are rejected studies. All8 main ribs visually continuous. Local nominal1.2mm stencil links in .4mm skin retain islands but are not strength-certified ribs; inspect physical two-layer skin/link durability. Approximation threshold .002mm is a 25-sample near-line/circle fit criterion, not a proven whole-curve error bound.
Sibling owns precise protected-region and assembly checks; this review does not independently certify continuous assembly trajectory, paper-core fit, fatigue, layer strength or A-slot retention. Always release parked filament before AMS feed/retract.

Default118.447g and low109.851g are not100g. Difference8.596g comes from process changes, not a new lighter geometry. Do not claim strength preserved or actual scale weight guaranteed. No further shaving of ribs/rim recommended merely to meet round target.
