---
name: image-to-relief
description: 在本机离线把照片、国风纹样或已知深度图转换为单面可打印浮雕 STL。适用于图生浮雕、浅槽细节校核与盖板浮雕小样；不用于完整 360° 重建或切片。
---

# 本地图生浮雕

本目录的 `relief` 就是转换入口，不依赖收费 API。默认用 Depth Anything V2 Small 推理相对深度，再生成带平背的封闭 STL；同时输出 16 位归一化高度图、同几何反向打光图（左右光向相反）、几何校核 JSON。模型见 [原项目与许可](https://github.com/DepthAnything/Depth-Anything-V2#license)。转换不联网、不上传输入，不自动替换已确认模型。

## 运行

在当前 3D 打印仓库根目录：

```bash
.agents/skills/image-to-relief/relief 输入图.png 新建输出/浮雕.stl \
  --width-mm 60 --base-mm 1.6 --relief-mm 1.2
```

- 照片与纹样默认使用神经网络。真正的高度图用 `--mode height`，白色为高、黑色为低；该模式不加载神经网络。不要把有阴影的原图冒充高度图。
- `--crop 左 上 右 下` 以校正 EXIF 方向后的原图像素为准，先裁含目标纹样的清晰局部。宽、深、底板厚度、起伏都用毫米；默认保留图像长宽比，只有明确要求时才加 `--depth-mm`。`--invert` 反转凹凸；`--samples` 只控制网格采样，并不会让模型找回没推理出的细纹。
- 单图只能估相对高低。检查龙眼、嘴沿、腹纹等细节在反向照明及剖面里是否仍在。把兽身上确定是凹槽的连续内纹当作局部几何，不把底板投影挖成沟。细纹不够时，先对照用户提供的图生 3D 网格；不要用锐化掩盖缺失或替换已确认版。
- 本引擎输出独立浮雕坯，不自带装配卡槽。合入顶板时只替换饰面，保留底座、边框和安装尺寸，按 `cad-prototype-review` 做几何对照；默认不切片、不提交推送。

## 本机训练与实验后端

要做**单张图直接预测浮雕高度**，用 `relief single`。这个独立模型不调用 Depth Anything，不要求第二张图或灯光参数；结果是相对名义底面的有符号毫米高度图（`.npy`），可直接导出 STL。训练和验证用法见 [单图浮雕模型](references/single-relief.md)。

可用 `relief train` 训练一个小型 CNN 残差头，跟默认深度模型合用。监督目标是带正负号的真实高度差；随机灯光、材质和漆线对照仅用于造训练数据。实验模型不会自动替代默认或已确认的 STL。命令、实测门槛和真实样本格式见 [本机训练说明](references/local-training.md)。

如果有同机位的两张真实反向打光照片，可显式试用 `relief train-opposed` / `relief opposed`。它预测平坯上的毫米深度，不是单图模式，不用翻转图像或 AI 重打光冒充第二张实拍。复训和校准见 [双光细节实验](references/opposed-light.md)。

实验性的 `relief train-intuition` / `relief intuition` 把整体粗形与局部修正分开输出。它只看一张图；用法、留出验证和适用范围见 [粗形与回看修正](references/intuition-relief.md)。

实验性 `relief intuition-native` 让修正支路直接读原图像素；训练、部署与留出验收见 [原图局部修正](references/native-detail.md)。

现有原图细节分支也可直接输出平板 STL，不需人工转高度图：

```bash
./relief INPUT.png OUTPUT.stl --mode intuition-native --width-mm 60 \
  --base-mm 1.6 --relief-mm 1.2 \
  --native-coarse-weights .runtime/intuition-v1/intuition.safetensors \
  --native-detail-weights .runtime/intuition-native-v2/detail.safetensors
```

该后端保留预测的相对凹凸，不用分位裁剪来把对比度拉满；浮雕跨度超限才统一缩幅。保留最小底厚并输出预览、16 位图和 JSON，其中记录底面参考高度与缩放比。毫米标定来自训练，不代表从任意照片恢复了真实尺寸。实验后端不替换默认。

## 本机网页

```bash
./relief web
```

打开 <http://127.0.0.1:8766/>。选择 PNG/JPEG/WebP，输入宽、最小底厚和浮雕总高度差。网页把模型预测的几何高度按稳健范围归一化到 8 个均匀 Z 档（不是把原图灰度分 8 色）；档位间由网格三角面衔接，未用到的档会淡显。预览可选 1×、2×、4×、8×，只放大底板以上的起伏，不改变下载或标尺。CLI 默认连续高度，需指定 `--height-levels 8` 才启用。默认使用仓库自训的实验权重（细槽尚未过几何验收）；也可选已经安装在本机的通用深度模型。在本机 WebGPU 浏览器中用原版 mz-3d-viewer 查看与下载同一份 STL。没有 WebGPU 时保留下载及两向打光图。对照区标明生成时实际提交的原图和所选模型；重新生成或换图会收起旧结果，正在计算的旧图不会出现在新图旁。网页只监听回环地址；不发给云服务，不应作为公网服务部署。输入图预测后删除，输出在临时目录中，在会话内保留至多 30 分钟 / 最近 8 份，服务退出即清理。没有切片或发送打印机。

默认正视打开深度视图。深度色阶按实际 STL 表面相对底板零面的毫米高差，不按离相机的距离；实体可换斜光方向；等高线显示真实外轮廓和可调间距的等高线，线框单独显示三角网格。切换不修改 STL 文件、模型或打印尺寸。页面同时标实际起伏，帮助区分模型预测太浅和显示角度的问题。

需重建查看器时运行 web/build-viewer.sh /path/to/mz-3d-viewer /path/to/esbuild [固定源提交]（已安装对应 checkout 的依赖）。固定源版本、许可和构建物随网页提交。用 node web/smoke.cjs 校准图.png 验证真实页面；需要 Playwright，已有本机 Chrome 可设置 CHROME 环境变量。另可运行 `node web/smoke-provenance.cjs A.png B.png B.stl B.json`，以 B 的真实结果测试两条显示路径下的延迟响应、换图、失败和重试。

## 首次部署或换机器

这台 Mac 已接入本地模型。新机器可在此目录用 Python 3.12–3.14 新建 `.venv`，安装 `requirements.txt`（安装时需要联网，或使用本地包缓存）。用 `.venv/bin/python scripts/setup_model.py` 校验并复制已有权重；没有缓存时，可显式加 `--download` 下载固定版本，或以 `--from-dir` 导入校验一致的本地副本。权重放在不入 Git 的 `.runtime/model/`。需要分别指定现有环境时用 `RELIEF_PYTHON` 和 `RELIEF_INFERENCE_PYTHON`，前者需要 NumPy/Pillow，后者需要 NumPy/PyTorch/Transformers。引擎默认自动选 MPS，否则 CPU，不需要 NVIDIA。

## 实验：网络直接预测八层

这是与网页默认预测不同的实验：共享多尺度特征，8 路输出直接学习高度档，
用嵌套占据图合成平背 STL。训练、独立对照和逐层读出见 [直接八层](references/direct-eight-layers.md)。
未过照片对扫描几何及正负形状的门槛，不更新网页默认模型。

## 逐层查看与手工修正（网页）
生成后打开「逐层查看与调整」，可单独看某一档。选目标档后，点相连区域或拖动小笔刷改档，可撤销或恢复原始分层。点击「应用到 3D 和 STL」才生成修订模型；预览放大不参与导出。旧 STL 不会被覆盖。编辑使用临时结果，结果过期需重新生成，不会自动保存原图。端到端检查见 `web/smoke-layers.cjs`。
