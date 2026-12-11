# 实拍彩陶罐：连续深度 → 网页八档 → STL

使用 [Skoltech3D](https://skoltech3d.appliedai.tech/) 的 `brown_relief_pot`，与先前绿壶物件不同。用同相机、原 RGB + 已配准的扫描投影深度；两个机位各三种原始灯光，六次都单独输入一张。整件留出，未用于训练或调参。原始数据按数据集许可使用（CC BY-NC 4.0），本仓不包含原图、扫描、模型权重或导出网格。输入文件、归档成员与 SHA-256：[`manifest.json`](skoltech-pot-fixture/manifest.json)，只从官方归档提取所需成员即可。

| 机位、灯光 | Depth 原始连续场 | 同场映射成连续毫米 | Depth 网页八档 STL | Native 默认网页八档 STL |
|---|---:|---:|---:|---:|
| 0000 环境 | 90.47% | 89.78% | 61.89% | 50.02% |
| 0000 左灯 | 87.66% | 87.53% | 63.55% | 48.42% |
| 0000 右灯 | 90.00% | 89.85% | 60.84% | 54.86% |
| 0033 环境 | 89.45% | 89.03% | 73.32% | 53.31% |
| 0033 左灯 | 84.34% | 84.21% | 57.65% | 55.69% |
| 0033 右灯 | 93.03% | 92.95% | 66.68% | 53.98% |

分数是先独立剔除扫描和预测的大尺度曲面，再在固定裁区比较相距 8 像素、实测相机轴高低差至少 0.4 mm 的点对；分别平衡两轴的上升、下降，平坦不计正确。这个分数不是绝对毫米误差，也不是凹槽剖面或精细文字的验收。**不去曲面直接看下载网格**，通用深度的 63–81% 合格扫描点对落在预测同一高度，因而变平。去曲面本身可让原始台阶产生残差斜率，不能把去面后的零平坦率当作细节保留。单物件的六张图不是六件独立物品。

通用模型在这个宽纹物件上提供了较好的连续形状；连续毫米映射没有明显吞掉方向，后续八档归一化和取档损失较大。此结论只归因于该物件的**整个八档处理**，不等于独立区分了二次截幅与舍入。保留默认及细槽验收门槛；下一步仅在独立校准数据研究更好保留局部层差的八档映射，继续用陶罐做外部复验。单纯切换通用模型不解决细槽反向。

## 复跑

用带同一模型权重的本地网页（`./relief web`，仅回环端口 8766）。几何和服务代码与 `939d4d6` 一致。设 `SKILL` 为此技能目录的绝对路径，从原始文件目录运行，脚本校验官方归档成员的文件名、长度和 SHA-256：

```sh
FIXTURE="$SKILL/benchmarks/skoltech-pot-fixture"
"$GEOMETRY_PYTHON" "$FIXTURE/predict_loopback.py"
```

脚本在 `loopback/` 中保存固定裁图、网页 STL 和核对过 SHA-256 的 QA。接下来生成相同裁图的连续场，Apple MPS、长边推理分辨率 518；替换推理设备时可能需要重新运行网页及连续场而不能保证复现原报表中的哈希。

```sh
for img in loopback/*@best.png; do
  name=$(basename "${img%.png}")
  "$GEOMETRY_PYTHON" -c 'import sys,numpy as np; from PIL import Image; np.save(sys.argv[2], np.asarray(Image.open(sys.argv[1]).convert("RGB")), allow_pickle=False)' "$img" "$name.npy"
  "$INFERENCE_PYTHON" "$SKILL/scripts/infer.py" "$name.npy" "$name-frozen.npy" "$SKILL/.runtime/model" mps 518
done
"$GEOMETRY_PYTHON" "$FIXTURE/score_loopback.py" "$SKILL/scripts"
```

参数固定 85 mm 宽、1.6 mm 最小底厚、1.4 mm 总浮雕高差、8 档（相隔 0.2 mm）。检测下载字节的 SHA-256、封闭同向网格、平背、顶面覆盖及各档占用数；从真实导出三角面读取点对，不读网页截图。Depth 的连续场通过同一映射和取档逐顶点重放，与下载 STL 一致。结果：[详细分数和哈希](skoltech-pot-loopback-v1.json)。
