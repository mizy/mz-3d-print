# 多频到高度：实验路径

把原图拆成三份：低频是模糊后保留的大尺度变化，中频是两种模糊尺度的差，高频是原图减去细尺度模糊。滤波尺度随画面短边变化，不用固定像素半径。三份相加能复原输入，但**亮度频率不是 Z 高度**。

网络分别预测粗几何、可正可负的中尺度起伏和细节。它用真实/已知几何的频带作监督；细节只能经过受监督的高度图进入最终八档输出，不能把 RGB 的高频原封不动写进网格。八档结果像积木切片一样嵌套到平底，STL 的相邻高度用短三角面过渡；不等同于让打印机切八层。

对照组使用完全相同的网络、几何监督、训练批、步数和初始参数，但三个支路都看原始 RGB，不做显式拆频。分开测轮廓、凹凸和纯光圈误雕，不用平均误差盖掉凹凸反号。

```bash
RELIEF_IMAGE_PYTHON="$(cat .runtime/geometry-python)" \
  "$(cat .runtime/inference-python)" scripts/train_frequency_height.py \
  .runtime/mesh-v2/labels /tmp/new-frequency-run --steps 288 \
  --real .runtime/rrd-borobudur/holdout

RELIEF_IMAGE_PYTHON="$(cat .runtime/geometry-python)" \
  "$(cat .runtime/inference-python)" scripts/predict_frequency_height.py \
  original.png /tmp/new-frequency-run/frequency.safetensors /tmp/frequency-maps.npz

"$(cat .runtime/geometry-python)" scripts/export_height_layers.py \
  /tmp/frequency-maps.npz /tmp/frequency.stl --width-mm 85 --base-mm 1.6 --relief-mm 1.4
```

NPZ 保存三份几何图（后两份保留正负号）、8 档置信度及 8 张承托掩模。实验权重不进发布默认。实拍只在留出评估，不冒充训练样本。

第二轮可加 `--controlled --steps 384`。它用训练用随机开口曲线构造同形换光、平面加亮纹、真凸线与真凹槽，同时上调少数高度档的权重。固定圆形光圈基准不训练。注意轮次与权重也变化，不把两轮差值归因于某一个改动；同轮两个头的比较才隔离拆频输入的作用。

[结果](../benchmarks/frequency-height-v1.json)：第 1 轮两个组都塌到中间档。第 2 轮同数据对照中，拆频让留出的角色和纹样重打光样本的平均档位偏差更小；恒定平面的光圈没再产生档位变化。但真凸环、真凹环也都漏掉，真实石雕平均档位误差基本相同（1.68 对 1.67）。同一实拍的频率结果导出封闭 STL，仅使用了 3 档。当前不足以默认上线；不能用只看“光圈变平” 当成恢复几何。

配对一致性续训：`scripts/train_frequency_pairs.py` 从同一频率权重出发，两组看同一批图，只比较有无配对损失。对扫描的档位误差低于同期对照，但比续训前更高；留出角色和漆线误雕退化，仍漏真凹环，不升级网页默认权重。[续训结果](../benchmarks/frequency-paired-consistency-v1.json)
