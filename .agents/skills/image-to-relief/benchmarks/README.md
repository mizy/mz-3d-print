# 单图浮雕基准
- 先跑固定 Blender 板：每个方向分别输入一张图，检查漆线、裸槽、带漆槽。分数是槽中心到局部肩部的有符号毫米差，不把整体高度偏移算成槽深。
- 双夔与美乐蒂按整件留出。每件固定 18 个裁块 × 4 种光照，测整体、去均值和边坡误差。几何来自已知网格，RGB 是合成重打光，不是实拍。原图视觉对照另做，不冒充已有对齐深度标签。
- 复跑需用此前的 labels、两张 Blender 图及 truth.npz。合成板源见 tests/render_opposed_calibration.py；项目原模型的高度标签提取见 scripts/mesh_relief_labels.py 与 references/single-relief.md。报告写入标签、图片及权重的 SHA-256。
- 晋级：槽剖面平均误差至少减少 0.01 mm；四种真槽观测都超过 0.03 mm 凹深、纯漆预测不超过 0.02 mm；两整件的中心化误差及高变化区域边坡误差不得超过报告门槛。通过后也需做真实数据和网页 STL 复核。

```bash
./relief benchmark-native .runtime/mesh-v2/labels .runtime/opposed-calibration \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors \
  /path/to/candidate.safetensors /tmp/new-report.json
```

`native-v1-profile-focus.json` 是一次负结果：同一网络从基线再训练 900 步，并直接监督中心-肩部高度差。槽剖面 MAE 0.2187 → 0.2158 mm，低于改善门槛，裸槽近乎仍是平的。没有替换权重。下一优先项是加入独立的真实浮雕几何和可控照明，不在同一块板上反复调参。
