# 双光浅槽实验

默认仍是单图 Depth Anything；双光实验不改已确认的双夔 B。

训练以同一几何/漆线轮廓构建 2×2 配对：空白、仅漆线、真槽、带漆真槽；每一种各渲染两张来自相反水平光向的图。CNN 同时看两张 RGB、它们的相对变化和第一盏灯的方位，输出带正负号的局部毫米高度。训练只见折弯样条；验证留出波形、闭环和接近水平的方位（±30° 及其反向），并分别考察平底与弯底。双光输出目前只按**平背平坯**生成，不从照片恢复大范围曲面。

```bash
S=.agents/skills/image-to-relief
"$S/relief" train-opposed "$S/.runtime/opposed-custom.safetensors" --steps 1700
"$S/relief" opposed first.png opposite.png 新目录/coupon.stl \
  --weights "$S/.runtime/opposed-custom.safetensors" \
  --first-light-deg 14 --width-mm 40 --base-mm 1.6
```

拍摄实物时固定相机、曝光、白平衡、焦距和物件，只换到等高度的另一盏灯；照片必须像素对齐，不自动配准。方向是图像坐标：右 0°、下 90°、左 180°、上 −90°。训练基准是 20 mm 宽的 72 × 72 小块，推理会按物理尺度下采样至接近 3.55 像素/mm（不会为低清输入凭空补细节）。

可选 `--real-train 训练目录 --real-val 留出目录` 的参数读取本机有标签数据。每个 NPZ 含已对齐的 `first_rgb` / `opposite_rgb`（72 × 72 × 3、uint8）、`detail_mm`（72 × 72、±0.32 mm、平坯为 0）、`first_light_deg`（数值标量）；可选 `focus_mask` 标注关注区域，包括漆线假阳性。分组按实物或原始纹样，不要把同一物件换灯、裁切或旋转后分进训练和留出两边。用实际几何或扫描对齐来取标签；使用 Blender Position pass 时，按场景单位换算毫米，不以颜色作标签。

## 本机验证

- 1700 步 CPU 训练耗时约 2 分 25 秒。未见纹样和未见光向留出集，每种底面和曲线组合下各 40 对。真槽、带漆真槽按“中心平均凹深 >0.03 mm”均达 100%；这是合成结果，槽深像素 MAE 仍约 0.064–0.067 mm，漆线像素误刻最差子组 P95 0.046 mm。
- 独立 Blender 4.5.3 Cycles 渲染 40 × 40 mm 校准板，输入是同一镜头的两张渲染图，真值来自正投影下已知的毫米表面，而非颜色。纯漆线区域预测起伏 P95 为 0.0053 mm；真槽 / 带漆真槽中心区域真值平均约 0.223 mm，重建平均 0.117 / 0.130 mm，仍明显偏浅。结果只说明能把漆线与浅槽区分开，还没证明可从实拍准确量槽深。
- 本机留存 `.runtime/opposed-calibration/` 的模型、两张输入、闭合校准 STL 和读回验证。脚本为 `tests/render_opposed_calibration.py` 和 `tests/score_opposed_calibration.py`。无切片、无打印。双夔原图只有一张，独立单图回归保留旧结果。
