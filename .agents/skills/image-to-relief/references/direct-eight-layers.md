# 直接预测八层：实验路线

现有网页的八档是连续高度预测后的离散化，不是这个模型。把错误的几何量化不会修复错判。

## 模型和合成

- RGB 在一个共享的多尺度编码器里提取轮廓及整体关系。解码输出 8 张同尺寸的置信度图，每档有不同的输出神经元，而非先输出一张连续高度图。
- 同一像素的 8 档使用 softmax。训练既监督最终档号，也监督每道高度门槛的累计占据，让偏 1 档和偏 5 档有不同代价。
- 取每个 XY 像素的最高置信档号。第 k 层占据范围是档号 ≥ k 的像素；更高层严格包含于下一层承托范围内，不出现悬空层。导出直接合并这些掩模，不再拉伸或者量化深度。层间的网格用短过渡面衔接。
- 目前是实验路径，不替换网页权重。一个档的输出、光照造成的假台阶，以及凹凸反号都应视为未通过。只有一张截图时不把结果图反当成源图或训练标签。

## 可复现对照

给两个模型相同的编码器初始权重、训练批和更新次数：一个直接预测 8 档，另一个回归连续高度后取最近档。留出整个双夔、整个美乐蒂；每个 16 张是已知几何的重打光，不冒充实拍。在外部真实照片上用 Borobudur 已配准的扫描检查档位误差和层掩模 IoU（同一遗址的十块板，不等于十个独立场景）。单独合成的漆线、实际凸线和凹槽检查方向；不把 Borobudur 平均肩部差当成裸槽准确率。

```bash
RELIEF_IMAGE_PYTHON="$(cat .runtime/geometry-python)" \
  "$(cat .runtime/inference-python)" scripts/train_height_layers.py \
  .runtime/mesh-v2/labels /tmp/new-direct-run \
  --steps 360 --balance --real .runtime/rrd-borobudur/holdout

RELIEF_IMAGE_PYTHON="$(cat .runtime/geometry-python)" \
  "$(cat .runtime/inference-python)" scripts/predict_height_layers.py \
  original.png /tmp/new-direct-run/direct.safetensors /tmp/sample-layers.npz

"$(cat .runtime/geometry-python)" scripts/export_height_layers.py \
  /tmp/sample-layers.npz /tmp/sample.stl --relief-mm 1.4
```

NPZ 中分别保留 8 档概率、每个像素的获选档和 8 张占据图。实验权重、原图及未公开样本不随代码提交。

## 首轮结果

[数值报告](../benchmarks/direct-height-layers-v1.json)保留了 240 步不加权与 360 步加权两个实验。第一轮在 Boro_1 只用了第 4 档；第二轮增加了使用档位，但并没有改善几何正确性：真实配准照片上，直接分层平均错 2.13 档，匹配的连续对照错 1.78 档；24 个合成裸槽中分别判对 0 个和 11 个。两轮步数不同，这不能单独归因于加权。网页继续使用此前的权重，不把工程链路连通当成模型通过。

下一步先在训练集引入同几何、不同光线/底色及“只有光圈、几何仍平”的成对样本，再对照冻结的预训练图像特征有无改善。仍直接监督各层轮廓，不用连续深度图当真值。保持当前外部真实照片、独立真槽与漆线控制不变，避免为了占满八档而制造假高度。
