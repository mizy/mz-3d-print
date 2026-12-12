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

## 馆藏实物扫描：SMK 留出组

丹麦国家美术馆馆藏 [KAS2032](https://api.smk.dk/api/v1/art/?object_number=KAS2032) 和 [KAS2033](https://api.smk.dk/api/v1/art/?object_number=KAS2033) 都来自同一组作品，合并成一个外部留出组。馆方提供的 CC0 数字资料可从 [KAS2032 原文件说明](https://commons.wikimedia.org/wiki/File:Ubekendt,_Kongernes_tilbedelse,_,_KAS2032,_Statens_Museum_for_Kunst,_3D_model.stl) 和 [KAS2033 原文件说明](https://commons.wikimedia.org/wiki/File:Ubekendt,_Fremstillingen_i_templet_og_flugten_til_Egypten,_,_KAS2033,_Statens_Museum_for_Kunst,_3D_model.stl) 下载；原始 STL 不入库。报告固定了实际下载字节的 SHA-256。单位按 STL 头为 mm，但它是数字扫描副本的坐标尺寸，不当作馆藏原件的实际尺寸。

前面沿 −Y 对齐，保留扫描命中掩码和原坐标高度。用于打印的目标统一映射至 100 mm 宽、扫描第 1 至第 99 百分位相差 1.2 mm。**几何来自实物；四张输入是对原扫描正投影的合成打光，不是实拍。** 每次预测仍只看一张单图，避免把已知照明或者配对图给模型。没有用于优化模型或选超参。

```bash
./relief scan-holdout KAS2032.stl /tmp/smk2032 --facing=-y \
  --object-id KAS2032 --group smk-pulpit-kas2032-33 \
  --source-url 'https://api.smk.dk/api/v1/art/?object_number=KAS2032'
./relief benchmark-scan /tmp/smk2032 checkpoints/native-coarse.safetensors \
  checkpoints/native-detail.safetensors /path/to/candidate.safetensors \
  /tmp/smk2032-report.json --depth-model-dir .runtime/model
```

本轮轮廓结论：旧 Native 和本次候选的中心高度误差都未胜过恒平对照。现有 Depth Anything V2 的边坡误差在两件上分别低约 15% 和 18%，但中心高度误差一好一差；不能因此升级默认。下一步优先把预训练深度用作粗形先验，再用单独的训练集学习毫米尺度和细纹残差；同时保留同一套凹槽/漆线门槛及外部留出组。

### 预训练粗形校准试验

先冻结本地 Depth Anything V2 Small，再只用六件训练网格的 72 张重打光图拟合两项尺度（粗形、较细频段）；未看 SMK、独立校准板或双夔与美乐蒂数据来拟合。可用以下命令复跑：

```bash
./relief benchmark-prior .runtime/mesh-v2/labels .runtime/model \
  .runtime/opposed-calibration /tmp/prior-report.json \
  --scan /tmp/smk2032 --scan /tmp/smk2033
```

两个 SMK 留出块的中心高度误差较 Native 基线分别下降约 5.4%、6.6%，也都胜过恒平对照。仍不能把校准板上的真槽判成凹：方向错误，未过原有门槛。仅提交可复现的粗形实验和报告，不启用为网页默认。下一实验应在这个冻结粗形上学独立的带符号细纹残差；新增不相关的馆藏/实测数据用于真正的整件外部验证。

### 直接检查交付 STL

```bash
./relief benchmark-plate OUTPUT.stl OUTPUT.json .runtime/opposed-calibration/truth.npz /tmp/plate-report.json
```

输入校准板照片，并把 STL 宽度设为校准板的 40 mm。脚本独立回读送去打印的三角面：校验字节哈希、单一封闭实体、整面平背和最小底厚，再重投影量取局部槽深。它不看模型内部的高度阵列，不做切片。Native 基线两个光向生成的 STL 都通过几何检查，但 0.219 mm 的裸槽实际成为约 0.002–0.003 mm 微凸，带漆槽只剩不到 0.005 mm。说明损失在预测，不是 STL 的网格精度。

### 控制粗形滤波尺度

```bash
./relief benchmark-prior-scale .runtime/mesh-v2/labels .runtime/model .runtime/opposed-calibration \
  /tmp/prior-scale.json --native-coarse checkpoints/native-coarse.safetensors \
  --native-detail checkpoints/native-detail.safetensors --scan /tmp/smk2032 --scan /tmp/smk2033
```

旧方法固定 13 像素，换图尺寸就会改变粗细分界。仅在六个训练对象上做留一对象交叉验证，同时模拟三种画幅和采样；比较固定像素、比例尺度和两个物理尺度。由训练验证选出约 18% 画面宽度的分界，锁定尺度和权重后才跑馆藏组和凹槽板。相同渲染、相同评分：两件 SMK 的中心高度 MAE 对固定尺度分别从 0.2160 → 0.2110 mm、0.2363 → 0.2300 mm（降低 2.3%、2.7%）。边坡只小幅改善，仍比未校准通用深度弱；两种光照下的槽方向仍不对。不替换任何网页权重。

### 冻结粗形、训练带几何置信度的细纹

```bash
./relief train-gated-detail .runtime/mesh-v2/labels .runtime/model \
  benchmarks/real-scan-depth-prior-v1.json /tmp/train-cache.npz /tmp/gated.safetensors
./relief benchmark-gated-detail .runtime/mesh-v2/labels .runtime/opposed-calibration \
  .runtime/model benchmarks/real-scan-depth-prior-v1.json /tmp/gated.safetensors \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors \
  /tmp/gated-benchmark.json --scan /tmp/smk2032 --scan /tmp/smk2033 \
  --surfaces /tmp/gated-surfaces
```

残差头从 RGB 的局部明暗、坡度和固定粗形推断带正负的毫米细节，并用另一个头估计该处是否是真几何。训练含相同几何形状的纯漆／裸槽／带漆槽／凸线对照；每次输入一张图。整件留出与馆藏均未训练。这个试验固定上一轮 13 像素粗形（未切换到上文的归一化尺度），这样能单独检验细纹分支。训练权重和中间 STL 不放进仓库。

独立校准的槽深剖面 MAE 由 0.2187 降到 0.1933 mm（降低 11.6%）；交付 STL 中的带漆槽确实达到 −0.055 / −0.044 mm，旧版不足 0.005 mm。但裸槽仍只有 0.003 / 0.001 mm，第二光向把纯漆误挖成 0.022 mm，**不晋级**。两件 SMK 的边坡和中心误差没有越过回退容许值，不能取代槽形硬条件。下一轮测试训练时使用反向光的一致性，推理仍只需要单张；并继续找独立的浅槽实拍＋几何参考。

### 实拍照片与扫描配准：RRD Borobudur

[Frisky 等论文与原始数据入口](https://pmc.ncbi.nlm.nih.gov/articles/PMC7900221/) 提供了实拍 RGB 与扫描配准的相对深度。用论文的 [RGB/深度包](https://simpan.ugm.ac.id/s/9EU8gMckNx7k037) 下载，ZIP 的 SHA-256 固定在报告。取数字序号顺序前十张有效且不同的实拍（同一底片不得重复）。未见原图被放进训练；本轮只做外部留出。照片与真值同尺度裁切，保留有效像素掩码。发布包的注册真值是灰度 JPEG，不是可靠的公制深度；以较暗的石雕凸起作为编码方向，在报告里只评相对深度和坡向，不把数值解释成毫米。保留哈希和汇总，不再分发照片或深度图。

```bash
./relief prepare-rrd-holdout '/path/to/RRD Borobudur Image.zip' /tmp/rrd-held
./relief benchmark-rrd /tmp/rrd-held .runtime/model benchmarks/real-scan-depth-prior-v1.json \
  /tmp/gated.safetensors checkpoints/native-coarse.safetensors \
  checkpoints/native-detail.safetensors /tmp/rrd-report.json
```

十张实拍中，粗形先验与参考深度的平均相关从 Native 的 −0.082 到 +0.565，边缘坡向一致率 62.8% → 72.3%。两个细纹头加回去后，坡向一致率分别掉到 62.6% 和 54.0%。双光一致性训练虽然在合成校准板压住了纯漆误槽（绝对值不超过 0.005 mm），却把带漆槽也削弱到约 0.016–0.021 mm，未通过。不能把合成细纹的提升视为实拍泛化。下一轮优先避免细纹头覆盖粗形有把握的坡向，并加入独立、带公制真值的浅槽素材；这十张继续只做留出。

### 保护粗形边缘的方向约束

```bash
./relief benchmark-gradient-guard .runtime/mesh-v2/labels .runtime/opposed-calibration \
  .runtime/model benchmarks/real-scan-depth-prior-v1.json /tmp/gated.safetensors \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors \
  /tmp/rrd-held /tmp/guard-report.json --scan /tmp/smk2032 --scan /tmp/smk2033
```

用事先锁定的坡度前 20% 作为保护边，要求修正后保持同向且至少保留 30% 坡度。直接投影到同一张可积高度场；迭代未达到约束时向冻结粗形衰减残差。报告同时列出原样 Native、冻结粗形、无约束细纹和加约束四个结果，不在实拍留出上选参数。

实拍坡向一致率较无约束细纹从 62.6% 到 69.2%，但还低于冻结粗形的 72.3%，超出 2 个百分点回退容限。纯漆误槽缩小，裸槽仍然没量准，两块带漆槽深度也退步。在 164 个测试输入中有 68 个使用衰减回退；不能把这种压低修正量的做法当作真正找回细纹。保留实验和对照，不更换网页权重。下轮优先使用可独立解释的实测坡向训练信号，不调整留出门槛。

### 同机位真实光照与实测法线：DiLiGenT-Pi

[Wang 等 ICCV 数据集说明](https://photometricstereo.github.io/diligentpi.html) 和 [公开分发](https://www.kaggle.com/datasets/zaiyanyang/diligent-pi) 提供近似平面的实拍和扫描注册法线。分发页标记 CC BY-SA 4.0。只取两个对象 Astro、Bagua-R，每件固定三张不同灯向 001 / 018 / 030，每次只给模型一张图；6 次评估不是 6 件独立对象。对象和光源都未参与训练。对每张图应用统一曝光增益和 gamma，不用合成灯光。测量的是扫描给出的坡向而非法线积分伪造的公制深度，裸槽毫米门槛仍由原校准板检查。通过法线场可积性单独核验了行轴方向，不用模型结果决定真值符号。

每个目录（例如 `/tmp/pi-source/Astro/`）放分发包中对应 `DiLiGenT-Pi_gt/对象/Normal_gt.mat`、`mask.png`，以及 `DiLiGenT-Pi_release_mat/对象/` 下的 3 张 MAT、`filenames.txt`、`light_directions.txt`。不随仓库发布图像或扫描，只记录下载校验和与评分。

```bash
./relief prepare-pi-normals /tmp/pi-source /tmp/pi-held
./relief benchmark-pi-normals /tmp/pi-held .runtime/mesh-v2/labels .runtime/model \
  benchmarks/real-scan-depth-prior-v1.json /tmp/gated.safetensors \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors /tmp/pi-report.json
```

这组实拍的有效边缘坡向一致率：Native 51.2%，冻结粗形 58.4%，无约束细纹 40.1%，加方向约束 44.7%。与 RRD 的结论同向：约束能挡掉一部分细纹错误，但不能让细纹预测胜过原粗形。两套实测数据继续仅用于外部评估，不用于调参；模型和网页权重保持。

### 同一浮雕，反向打光

原来的 6 张实拍虽覆盖多个倾角，方位却集中在同一扇区。保留原基准，另从公开的灯位表为每件的 018、030 匹配方位反转、倾角不变的实拍（024、039；与镜像方向相差 1.1°–1.7°）。准备同一数据源下 `DiLiGenT-Pi/DiLiGenT-Pi_release_mat/{Astro,Bagua-R}/{024,039}.mat`，在原准备命令末尾加 `--opposite-lights` 并指定新输出目录，再用同一基准命令和权重运行。配对只用于评估：每次预测仍只输入一张照片。除了单张分数，再统计同一有效像素在两个灯位下是否都与扫描坡向同向；平坦预测不计为正确。两件物体共四对，不是四件独立样品。

[对照结果](diligent-pi-opposite-lights-v2.json)：新补四张上，Native 的单张坡向一致率平均 57.5%，冻结粗形 45.6%，方向反转会改变排序。看配对，Native 有 34.1% 的有效坡向两侧都对，冻结粗形 36.2%，加细纹后降到 16.9%，加方向约束后为 20.7%。原六张指标完全复现；不更换默认权重。这一组只检验实拍坡向，不代表槽深精度或其他物体表现。

### 独立的刻痕对照：同一枚虚拟硬币，刻前和刻后

[David A. Lewis，Coin-like，CC BY 4.0](https://doi.org/10.5281/zenodo.7585220) 提供同一场景刻前/刻后的 Blender 文件和 54 个灯位的原作者渲染（不是实拍）。作者的深度 PNG 在不同版本分别做了归一化，不能直接相减；直接沿原透视相机逐像素取首个可见表面的 Z，刻前后使用同一相机坐标。发布的标记版深度 PNG 与光线采样在 640×360 网格上仅差一个轮廓像素，物体内深度方向也相符。保留沟槽附近不变的区域作为对照，不把轮廓或未受影响的大背景计分。通过同灯位的“刻后预测 − 刻前预测”测刻痕响应，每次推理仍只有一张 RGB；这套数据不参与训练调参。真值用虚拟直径作为尺度，不与模型输出毫米值直接相减。

```bash
# 将作者 Coin-like.zip 解压到 /tmp/coin/source，原压缩包 MD5 f035998b1c705196433d6d868e43c27e
for variant in Before After; do
  blender --factory-startup --background --disable-autoexec \
    "/tmp/coin/source/Coin-Like $variant/Coin-Like $variant.blend" --python-exit-code 1 \
    --python scripts/coin_raycast.py -- "/tmp/coin/$variant.npz"
done
./relief benchmark-coin-marks /tmp/coin/source /tmp/coin .runtime/mesh-v2/labels \
  .runtime/model benchmarks/real-scan-depth-prior-v1.json /tmp/gated.safetensors \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors /tmp/coin/report.json
```

[结果](coin-incisions-v1.json)：一个样板的六种灯位，552 个刻痕像素。未经约束的细纹模型检出了 54.5% 的刻痕像素，但也误挖了 24.5% 的邻近平面（统一以输出变深超过 0.005 mm 计）。默认 Native 为 21.4% / 1.9%，受约束细纹为 25.2% / 4.5%。冻结粗形在这个浅刻样板上未达到检出阈值。细纹仍未达到独立实拍和现有校准门槛，不修改应用默认权重。

### 只有投影移动，平板不动

独立的 Blender 对照：同一块 40 mm 平板、同一相机和同一盏灯。只移动相机不可见的挡光片，另有无遮光参考。每次推理只输入一张图；评估时扣除未改照明区域的整体高度偏移，测阴影下凭空出现的槽或凸纹。它只诊断投影误判，不取代真槽或实拍门槛，不用作训练。

```bash
blender --factory-startup --background --disable-autoexec --python-exit-code 1 \
  --python tests/render_cast_shadow.py -- /tmp/cast-shadow
./relief benchmark-cast-shadow /tmp/cast-shadow .runtime/mesh-v2/labels \
  .runtime/model benchmarks/real-scan-depth-prior-v1.json /tmp/gated.safetensors \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors /tmp/shadow-report.json
```

[结果](cast-shadow-v1.json)：两个位置的阴影互不重叠。默认模型分别把约 63% 和 63% 的阴影像素误挖超过 0.005 mm；未约束细纹模型既挖沟也起凸，阴影区 95 分位绝对误差约 0.081–0.083 mm。粗形的误差有时方向相反，所以只看“误挖率”会漏掉假凸纹。这里是模型输出毫米值，不是物理实测。

### 实测微凹坑：NASA Langley 钛圆片

[NASA NTRS 20240002767](https://ntrs.nasa.gov/citations/20240002767) 将光学纹理和轮廓高度测在同一块 21 mm 圆片并配准；7.4 µm/像素，实测高度量化间隔 0.01 mm。发布的高度 TIFF 虽文档称单精度，实际为 float64，需要 `tifffile`。高度 CSV 的单位为毫米，凹坑低于参考平面。整件只作外部留出；不训练、不从图片亮度推导真值。这里是仪器采集的真实光学图，不是自然光拍摄的人像或石雕。

从 NASA 数据说明链接下载 `TTT_AM_315400_profilometry.zip`（SHA-256 `f64d9139042ba7adc0a7d6a4174a52c9745a7264d0dc1ddb6866d2f1d19913b0`）及 `disk_profilometry_top_height_metadata.csv`；不要下载 CT。将两个原始 TIFF 解压到 `/tmp/nasa-source`，并将高度 CSV 原样保存为 `height.csv`。准备器校验三份源文件哈希。几何 Python 需有 Pillow、NumPy、SciPy 和 tifffile。

```sh
./relief prepare-nasa-pits /tmp/nasa-source /tmp/nasa-pits
./relief benchmark-nasa-pits /tmp/nasa-pits .runtime/mesh-v2/labels \
  .runtime/model benchmarks/real-scan-depth-prior-v1.json /tmp/gated.safetensors \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors /tmp/nasa-pits-report.json
```

测前锁定 15 个 256×256 原分辨率裁片，共 58 个凹坑连通区域（真实深度至少 0.03 mm，保留内部有足够像素的区域，不是论文手描的 18 个）。对照在凹坑附近选真值距参考平面 ≤ 0.01 mm、亮度与坑内落在相同分箱的暗区。每次推理只给一张光学裁片；测凹坑内的中位高度减同裁片平面中位高度，各坑等权。阈值设为 0.03 mm，是测量量化间隔的三倍。模型值是导出前的标称毫米值，**不是这台打印机的可打印精度或已交付 STL 的实测值**。

[固定结果](nasa-pits-v1.json)：真凹坑中位深度 0.050 mm，默认 Native 反而预测为中位凸起 0.030 mm，58 个无一过检出线。较早的细纹实验头检出 33 个（56.9%），同时误挖 16.2% 的暗平面；后来加入实拍坡向的实验头只检出 8 个（13.8%），深度误差还不如全平。独立的采样审计显示，居中 2304 像素视野缩为 256 时，806 个触及凹坑的采样格只有 250 格被面积平均后仍达到 0.03 mm；这不是模型或 STL 的分数，不能把裁片分数当成整图分数。不改应用权重，后续用它补充而不是替代曲面纹样、错光与公制校准板。

### 已知法线正对照：区分积分误差和导出裁剪

可选 `--moge-weights` 分支把法线转成有符号高度。输入校准板真值的有限差分法线（不跑任何模型），固定 512 个长边采样和残差倍率 0.6。40 mm 宽时，裸槽局部肩部深差的真值为 −0.229 mm，积分后为 −0.112 mm，乘倍率后为 −0.067 mm。旧版在低平基面上裁剪到最小底厚后，交付 STL 只剩 −0.004 mm。新出口在厚度预算内平移整面，保留 −0.067 mm；超出预算时按同一比例压缩整个高度范围，不逐点截平凹槽。纯漆几何对照仍为零，STL 回读高度差小于 0.000001 mm。80 mm 打印宽度下，旧版约 −0.001 mm，平移后约 −0.030 mm；不能视为已经恢复真值。

`python -m unittest discover -s tests -p 'test_normal_detail.py'` 覆盖低／中／高基面、满幅高度预算、无残差和 STL 回读。以上是已知法线的转换检查，不是神经网络预测成绩。没有更新权重或网页默认。

NASA 的 58 个实测浅坑也有独立的转换诊断：

```bash
./relief benchmark-known-normals /path/to/prepared-nasa-fixture /tmp/nasa-known-normals.json
```

`known-normals-nasa-v1.json` 用实测高度反算已知法线，保留原始有效点、纯暗平面对照和 0.03 mm 槽深门槛。原尺度下，在 CLI 细节倍率之前，现有积分保住 0/58；只关闭低通后 10/58；再去掉坡度截断和陡坡掩码后 51/58。把 XY 展宽至 40 mm、保持 Z 时，即使去掉低通和陡坡约束，单靠固定高通仍让检测数归零。关闭三个限制后两种宽度皆为 51/58，局部深度平均误差约 0.003 mm。无效测点仅用于邻值填补，不给它们以及相邻梯度投票。**这是已知几何的转换上限，不是从照片恢复的成绩。** 真实预测法线还可能被错误光照带偏，不能据此关闭生产保护或替换网页权重。

### 人像细节：Arethusa 币面局部

[Sole 等人的扫描补充文件](https://doi.org/10.1371/journal.pone.0332151.s008)提供馆藏 N.I. 26078 的结构光几何。用 +Y 面、宽 40 mm、4 个固定合成光位和 4 个扫描图像上定义的区域，分别量头发、脸颊、脸部轮廓带和较平背景。此处毫米是归一化后的拟打印浮雕高度，不是馆藏尺寸；不使用受限制的馆藏照片或扫描贴图库，不做实拍配准或左右定向结论，也不把同一枚币的正反面当独立样本。

```bash
python scripts/prepare_nummi_26078.py /path/to/s008.zip /tmp/coin-26078.stl
./relief scan-holdout /tmp/coin-26078.stl /tmp/coin-26078-portrait \
  --object-id 26078 --group nummi-26078 --source-url 'https://doi.org/10.1371/journal.pone.0332151.s008' \
  --facing=+y --samples 256 --width-mm 40
./relief benchmark-portrait-roi /tmp/coin-26078-portrait benchmarks/nummi-26078-portrait-roi-v1.json \
  checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors .runtime/model /tmp/coin-26078-roi.json
```

头发 ROI 的 P90–P10 高度跨度：扫描参考 0.545 mm，本地默认 0.051 mm，通用深度对照 0.184 mm。脸部轮廓带为 0.234、0.052、0.127 mm。通用对照也明显过浅；拟合幅值不代表同时恢复线的位置和坡度。路径和扫描结果以哈希锁定，仅作留出评估，还不能代表其他人物或实拍。没有替换网页模型。

### 已知粗形对照：把粗形和细节网络的错误分开

只在评分时把真值缩到与模型一致的 72 像素粗形，再分别和原细节输出、
直接接收该粗形的细节输出比较。无效扫描点不参加低分辨率平均。
这是离线归因，不是单张图片的预测方案，也不改变网页权重。

```bash
./relief benchmark-coarse-oracle .runtime/nummi-26078/scan-+y \
  benchmarks/nummi-26078-portrait-roi-v1.json .runtime/opposed-calibration \
  .runtime/nasa-disk-holdout/verified-v1 checkpoints/native-coarse.safetensors \
  checkpoints/native-detail.safetensors /tmp/coarse-oracle.json
```

人像头发区域的高度对比为 0.545 mm，当前预测 0.051 mm，
仅退采样已知几何仍保留 0.529 mm。说明该样本首先卡在粗形预测，
不是 72 像素网格装不下头发起伏。另一方面，在细节网络里直接换成已知粗形，
把校准裸槽从约 −0.173 mm 填回到 −0.098 mm；NASA 坑的检出从
46/58 变为 22/58。结果表明不能只换粗形而沿用旧的细节网络；
该网络没有按新粗形训练，这个对照也不等于已证明重训后会如何。

## 真实双光：罗塞塔石碑刻纹

[Digital Epigraphy 的 BM_EA_24_part1](https://github.com/digitalepigraphy/RosettaStone/tree/941cd2d72156b41e569810aa4c9acd5f2a5531c5/BM_EA_24_part1) 提供左右打光的实拍及同组照片重建的相对高度图。数据仅用于本地非商业评测，不随仓库分发，也未用于训练。按上游查看器取 HSL 亮度，固定内部裁块；**参考高度由同组照片计算，不是独立扫描，也没有毫米标定**。不同光向各输入一张图，不把两张给模型。真槽和毫米深度继续由独立校准板和扫描把关。

将三张源 PNG 放进 `DIR`，按相同基线运行：

```bash
geo="$(cat .runtime/geometry-python)"
infer="$(cat .runtime/inference-python)"
"$geo" scripts/benchmark_rosetta_relative.py "$DIR" --prepare
for light in ImageLeft ImageRight; do
  RELIEF_IMAGE_PYTHON="$geo" "$infer" scripts/intuition_native.py \
     "$DIR/$light-crop.png" "$DIR/$light-native.npz" \
     checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors --max-edge 512
done
"$geo" scripts/benchmark_rosetta_relative.py "$DIR" --score /tmp/rosetta-relative.json
```

固定裁块上，实拍光差与来源高度图的横向坡度相关约 +0.844；单图 Native 的横向预测坡度与参考分别约 −0.221 和 +0.010，两个光向的预测横向坡度互相关为 −0.259。说明基线在此实拍对照下对光向敏感；不作绝对精度或通用泛化结论。仅入库工具及数值，不换权重。

### Martine 人物实拍与独立扫描

[Martine 数据集 v4（CC BY 4.0）](https://doi.org/10.7910/DVN/2BEPEH) 的 warrior_head 整件只用于外部留出。用实际 MVS d8 003 照片，不是扫描重打光。按[相机约定](https://github.com/martine-benchmark/martine-dataset/blob/main/docs/DATA_FORMAT.md#camera-conventions)将三角网格投回同一台相机，做透视正确的深度插值。独立扫描投影与官方遮罩的 IoU 为 99.94%；另外目视核对头盔边缘、鼻梁和胡须轮廓。用固定方框及三块 ROI，只评有效像素。遮罩和深度不进入推理。将独立深度图的第 1–99 百分位整体映到 1.2 mm 起伏（无逐区域、逐模型拟合），因此误差指目标打印浮雕，不是雕像原尺寸误差。

用官方数据文件 ID 14387441 的完整 d8 MVS TAR（MD5 `7d56a4ff0ac8a019a8d6958e62c082ee`），以及 ID 14479849 的 `gt.ply` 成员（HTTP 字节范围 513826816–862090698，校验 Content-Range 与报告中的 SHA-256）。数据不放进仓库。将 003.exr、003.png 遮罩和 sfm.json 分别存为 `003.exr`、`mask-003.png` 和 `mvs-d8-camera.json`。在 skill 目录复跑：

```bash
f="$PWD/.runtime/martine-probe"  # 只用独立的本地基准数据目录
g="$(cat .runtime/geometry-python)"
i="$(cat .runtime/inference-python)"
ffmpeg -loglevel error -y -gamma 2.2 -i "$f/003.exr" -frames:v 1 "$f/rgb-003.png"
clang++ -O3 -std=c++17 scripts/martine/raster.cpp -o "$f/raster-repro"
OPENBLAS_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 "$g" scripts/martine/project.py "$f" "$f/raster-repro"
# 先检查 landmarks-003.png，确认照片和网格的面部特征对齐。
RELIEF_IMAGE_PYTHON="$g" PYTHONPATH=scripts "$i" scripts/martine/score.py "$f" "$f/report-new.json"
```

旧网页模型在脸部和胡须强变化区域的坡向余弦为 −0.065 / −0.133；不重训的深度先验为 +0.737 / +0.413。这说明先验至少在本张实拍上找对了一部分凹凸方向，但坡度幅值依然弱，边坡误差大多与平面差不多。一张人物图也不能替代双光真槽与纯漆门槛。不升级网页权重。报告见 [martine-warrior-photo-v1.json](martine-warrior-photo-v1.json)。

### 冻结法线模型：同一实拍人物三机位

在上面的固定人物扫描上加测 069（侧面）和 072（斜侧）。输入仍是三张各自独立推理的原始实拍，不是把三张喂给模型，不是三个独立物体。用 [Marigold Normals v1.1 固定版本](https://huggingface.co/prs-eth/marigold-normals-v1-1/tree/09cfdd258cb281fa006cf1afcd2284376d16687d)，先用解析球检查 X、Y、Z 符号，再按三个机位各自固定的 ROI，比对扫描深度强边坡向。遮罩、深度及 ROI 不进入推理。三个实拍的扫描投影 IoU 均 ≥99.93%；源图、遮罩、相机、扫描及权重校验值见 [fixture 清单](martine-warrior-normal-fixtures-v1.json)。

复用前一节的扫描、栅格化程序和 d8 MVS TAR。另解出 069/072 的 EXR 及对应遮罩，文件名沿用 003 的规则。权重本机下载后校验，不随仓库分发；此轮环境 Diffusers 0.38.0、Transformers 5.17.0、Pillow 12.1.1、PyTorch 2.14.0，Apple MPS fp16。定版结果使用同一随机种子两次运行、报告逐字节相同。

```sh
for frame in 069 072; do
  ffmpeg -loglevel error -y -gamma 2.2 -i "$f/$frame.exr" -frames:v 1 "$f/rgb-$frame.png"
  OPENBLAS_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 "$g" scripts/martine/project.py "$f" "$f/raster-repro" --frame "$frame"
done
"$i" scripts/martine/score_normals.py "$f" /path/to/pinned-marigold-normals-fp16 /tmp/martine-normals.json
```

[固定报告](martine-warrior-normal-directions-v1.json)：正面脸部坡向余弦 0.737 → 0.953、胡须 0.413 → 0.797（相对冻结深度先验）；其余两机位的脸部为 0.951/0.890、胡须为 0.834/0.872。法线转成高度之后是否保得住细槽、读回 STL 的实际幅值以及纯漆误挖，**都还没通过验收**。因此不更新网页默认、生产权重或 STL 后端。

### 独立扫描实物：EvalFlash 闪光与常光对照

[EvalFlash](https://arxiv.org/abs/2608.25360) 给出同机位实拍和独立扫描生成的法线。两件整件留出的实物为 Guanyu、Lady。每次推理只读原始的闪光或无闪光 RGB，另一张图、扫描和前景遮罩都不输入模型。整件评分保留较差光照；面部与衣饰另有预先选定区域，统计细节坡向正负是否正确，恒平对照得零。比较不以预测去拟合参考的像素偏移，局部配准不确定性仍会影响细纹分数。

冻结 Marigold 的全前景平均法线误差，Guanyu 是 **24.01° → 28.35°**（无闪光 → 闪光），Lady 是 **18.52° → 19.03°**。Guanyu 面部的细坡向余弦 **0.165 → −0.231**，说明光照变化可以让局部坡向反过来。这是可复现的验收基准，不是新权重或毫米深度精度声明；真凹槽、漆线误刻与 STL 继续走单独的原门槛。

原图不入库。使用[固定发布版本](https://huggingface.co/datasets/richardchencccc/EvalFlash/tree/1b63327e12f14e053dcdb7fdcd3b6926ed0b3702/real_benchmark)中的两个目录和 [SHA-256 清单](evalflash-fixtures-v1.json)核对本地文件。原始素材的再分发许可未核实，不随代码分发。以下分别用已有 Marigold 推理环境与含 NumPy、Pillow、SciPy 的几何环境：

```bash
# 先按本页 Martine 基准准备同一个固定 Marigold checkpoint 和本机依赖。
deps=.runtime/marigold-normals-probe
PYTHONPATH="$PWD/$deps/deps:$PWD/$deps/more" "$(cat .runtime/inference-python)" \
  scripts/benchmark_evalflash.py predict /path/to/real_benchmark "$deps/checkpoint" /tmp/evalflash-pred
"$(cat .runtime/geometry-python)" scripts/benchmark_evalflash.py score \
  /path/to/real_benchmark /tmp/evalflash-pred /tmp/evalflash-score.json
```

本次基线见 [evalflash-marigold-v1.json](evalflash-marigold-v1.json)。

补充细坡度幅值验收：方向余弦不会惩罚「方向正确但只剩 1% 起伏」的结果。现在同一批固定扫描像素也计算细坡度向量的相对误差：准确为 0，平面为 1，等幅反向为 2。正式数字使用零偏移，两轴各 ±1、±2 像素只作配准敏感性说明，不能挑最佳偏移替代正式评分。Guanyu 面部无闪光 **0.978**、闪光 **1.128**；后者各固定偏移仍为 **1.061–1.146**，均劣于平面。Lady 面部与头发两种光照的区间都跨过 1，因此不据此给小变化排优劣。这里没有调整默认模型或毫米深度门槛。

### 独立显微实测：真凹孔的深浅排序

[Viktor Kostic 的抛光混凝土显微数据 v3](https://doi.org/10.5281/zenodo.18457948)（CC BY 4.0）提供已配准的单张 RGB、共焦高度和分区标注。[原论文](https://doi.org/10.1016/j.jobe.2026.115753)。
冻结两个不同试件 M1/M2 各一张图；模型只读 RGB，标注与扫描只用于评分。CSV 高度保留原始计数，不把未知的 Z 单位当毫米；只看凹凸和相对深浅，不作为 STL 的毫米精度或合成漆线测试。保存的数值是探索性基线；同一试件的像素、孔和孔对都不是独立样本。

按孔内中央相对周围浆体拟合平面的高度读数，排除浅到不足三倍背景波动的孔。孔口内接半径相差不超过 25%（另列 50% 对照），且扫描深度差超过两孔背景波动的合成量，才比较深浅。只有 M1 有足够接近宽度且深度有别的孔对；加入同一测量区域的亮度、孔口尺寸和固定值基线，避免把一律判为凹当成深度准确。另列有明显颜色反差、但扫描中心近似平坦的骨料对照；它不等同于纯平漆线。法线推理用原图和重复的固定权重（720 内部像素）；独立球面坐标预检使用已有 448 设定，和几何数值的矩形积分回归测试分开。

[可复现基线结果](concrete-pores-marigold-v1.json)：M1 相近孔径的 21 对中，模型排对 12 对，亮度对照排对 13 对。M2 没有满足该可分辨配对条件的孔；不把 M1 的结果当跨试件结论。

```bash
# 从 DOI 下载 test_files.zip 和 test_masks.zip；提取仅验证固定成员，不把数据提交到仓库。
gpy="$(cat .runtime/geometry-python)"
ipy="$(cat .runtime/inference-python)"
d=.runtime/marigold-normals-probe
"$gpy" scripts/benchmark_concrete_pores.py extract /path/to/test_files.zip /path/to/test_masks.zip .runtime/concrete-raw
PYTHONPATH="$PWD/$d/deps:$PWD/$d/more:$PWD/scripts/martine" "$ipy" \
  scripts/benchmark_concrete_pores.py predict .runtime/concrete-raw "$d/checkpoint" .runtime/concrete-pred
"$gpy" scripts/benchmark_concrete_pores.py score .runtime/concrete-raw .runtime/concrete-pred .runtime/concrete-report.json
"$gpy" -m unittest discover -s tests -p test_concrete_pores.py
```

### 真凹孔基准扩展：分开视野与试件

v2 保留 v1 两个视野，另收录 M3 的六个显微视野。O/U 各先固定索引 1 与 20；这四张没有通过宽度和深差两个条件的孔对，再从同一试件两边各选一个视野，按**作者掩膜**里相近宽度的候选孔对数排序（其次候选孔数，最后文件名），不看 RGB、深度排序或模型分数。正式比较仍在同一视野内进行；不要跨视野配对，也不要把 M3 的六个视野当作六件实物。报告区分模型和亮度同时排对、各自单独排对，以及两者都错，并保留没有合格孔对的视野。原毫米门槛与默认模型不变。

沿用上方命令，对 `extract`、`predict`、`score` 都加
`--manifest benchmarks/concrete-pores-fixtures-v2.json`，并使用新输出目录。
[第三件试件的结果](concrete-pores-marigold-v2.json) 单列于 `by_specimen.M3`。

### 混凝土实测正对照：固定积分器，替换法线来源

```sh
python scripts/benchmark_concrete_oracle.py DATA_DIR integration-oracle.json
```

沿用 v2 的试件、视野和孔筛选。实测高度只用于构建正对照法线，未输入模型。
[结果](concrete-pores-integration-oracle-v1.json)：M3 用模型法线只能保住 2/14 个凹孔的符号；
同一积分器用实测法线保住 14/14，相近孔径的深浅排序从 0/4 到 4/4。
三件试件合计，模型 19/33，正对照 33/33。视野内配对不独立。
这是积分环节保真能力的正对照，并非模型精度提升，也不是毫米深度或可打印性验证。

### 外观对照：相对排序不等于误挖

在 v2 的 `score` 命令追加 `--signed-decoys`，见[独立符号结果](concrete-pores-appearance-v2.json)。
M3-O-2 的 12 个外观对照里，10 个比模型预测的孔深中位数更低，但只有 3 个是负高度；
该参考中位数本身是正的。M3-O-1 没有合格真孔作相对参考，仍能测得 5 个外观对照中有 3 个是负高度。
预测单位不是毫米，零仅用来区分凹凸，机械上有意义的误挖仍须使用单独标定的板件阈值。

### 同材质异形状实拍：DiLiGenT10² GOLF/SPIKE

[原始数据](https://photometricstereo.github.io/diligent102.html)选两件 POM 试件，每件两张近反向光照照片，按标定方向选图，不看预测。
原始数据仅留本地。按 [清单](diligent102-details-fixtures-v1.json) 从归档提取指定文件，按试件目录平铺。
用 Marigold 推理环境运行（每次只输入一张 RGB，不输入光照、掩膜或真值）：

```sh
python scripts/benchmark_diligent102_details.py DATA benchmarks/diligent102-details-fixtures-v1.json PRED --predict-checkpoint CHECKPOINT
python scripts/benchmark_diligent102_details.py DATA benchmarks/diligent102-details-fixtures-v1.json RESULT.json --prediction-dir PRED
```

[结果](diligent102-details-marigold-v1.json) 用同一真值支撑比较局部坡度，不把球面大轮廓算成细节命中。
GOLF 两光照的带符号幅度约为参考的 0.7% 和 16.1%；SPIKE 两张都近乎抹平，一张的平均坡向反转。
每组只是一件试件，反向照明并非严格等仰角，不可推断任意凹凸或毫米深度。

### ETH3D：真实人物石刻与独立激光扫描

使用 [ETH3D high-res relief](https://www.eth3d.net/datasets) 中的 DSC_0436。作者把独立激光扫描投影到原始、有镜头畸变的 JPEG 网格；深度文件虽然同名，实际是逐像素 float32，缺测为 infinity。只下载 `relief_dslr_jpg.7z` 和 `relief_dslr_depth.7z`，分别从原包路径提取 DSC_0436、JPG 相机内参与外参。数据按 [ETH3D CC BY-NC-SA 4.0](https://www.eth3d.net/) 仅用于本地非商用验证，照片、深度、裁图与预测数组都不入库。引用 Schöps 等，[A Multi-View Stereo Benchmark with High-Resolution Images and Multi-Camera Videos](https://www.eth3d.net/data/schoeps2017cvpr.pdf)，CVPR 2017。所有同一场景的照片属同一留出组，不当成独立作品，不用来训练。

```bash
D=.runtime/eth3d-relief-v1  # 置入两个官方 7z 包后执行
(cd "$D" && bsdtar -xf relief_dslr_jpg.7z relief/images/dslr_images/DSC_0436.JPG \
  relief/dslr_calibration_jpg/cameras.txt relief/dslr_calibration_jpg/images.txt && \
  bsdtar -xf relief_dslr_depth.7z relief/ground_truth_depth/dslr_images/DSC_0436.JPG)
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
"$G" scripts/benchmark_eth3d_relief.py "$D" "$D/geometry.json" --write-rgb "$D/panel-rgb.npy"
"$I" scripts/infer.py "$D/panel-rgb.npy" "$D/frozen-depth-anything.npy" .runtime/model mps 720
"$G" scripts/benchmark_eth3d_relief.py "$D" "$D/report.json" \
  --prediction "$D/frozen-depth-anything.npy" --weights .runtime/model/model.safetensors
```

沿相机标定逆投影测四块肉眼平坦的邻近底面；逐块留出，90% 的平面残差最差为 1.19 mm。人物框内有 215,321 个有效扫描像素（34.4%）；不插补未扫描区域。去除底面后的冻结单图基线与扫描高度相关为 0.443。这一面超过 10 mm 的样本全是凸起，简单地判断「全凸」就能得 100% 方向命中，不能据此宣称识别凹凸。这个场景只补上**真实人物粗形对照**，不替代裸槽／漆线校准，也不用于评估打印 STL 的毫米精度。不更新模型或网页默认。

### Hannover Micro-Topo：真实刻槽与有纹理无刻槽对照

[Stefan Siemens, Micro-Topo-Dataset](https://doi.org/10.25835/pngok8op) 使用 Keyence VK-X210 共焦显微镜采集 RGB 和同像素网格的高度；预测只看单张 RGB，不读取共焦高度或激光强度。按作者标定，横纵采样为 1.401869 µm/pixel，高度每数字单位为 0.1 nm（数字单位不等于仪器测量精度）。按试件分组：`JC-Kerbe` 和 `JC-Ohne-Defekt` 各取作者目录第一张未编号的 10× 图。仅下载两个 ZIP 中固定的四个成员，大小受限的 HTTP Range + CRC + SHA-256 校验；原始数据、裁图和中间数组依 CC BY-NC 3.0 仅在本机非商用验证，不入 Git。

```sh
D=.runtime/hannover-notch-v1
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
"$G" scripts/benchmark_hannover_notch.py "$D" --acquire
for input in "$D"/*.npy; do
  case "$input" in *-mm.npy|*-depth.npy) continue ;; esac
  "$I" scripts/infer.py "$input" "${input%.npy}-depth.npy" .runtime/model mps 720
done
"$G" scripts/benchmark_hannover_notch.py "$D" "$D/report.json" --weights .runtime/model/model.safetensors
```

[验证结果](hannover-notch-depth-v1.json)：按实测扫描固定刻槽中线与两侧，396 行剖面中 110 行实测凹深超过 10 µm；冻结基线把这 110 行全部判成了凸起，简单亮度对照判对 26 行。逐像素比较槽芯与肩部位置，AUC 为 0.361，亮度对照为 0.427。无人工刻槽的试件仍有真实磨纹，去掉平面后的绝对地形残差 P99 为 7.06 µm；其暗纹不能称为纯颜色负对照。行和像素不是独立作品，预测值不是毫米。这不是双光照、涂漆误挖或实物打印验收；不更换默认权重，不调低原验收门槛。

#### 区分「位置找不准」与「看见了，但凹凸判反」

补入另一件独立试件 `JC-Rillen` 的真实窄槽。每行只在槽外的两侧拟合直线，分别从扫描高度、模型预测和亮度中扣除倾斜；筛选只用扫描结果（槽芯低于基线至少 10 µm），不看预测。把每行槽芯和两侧比较后再平均 AUC，不把整块图像较高或较低误计为局部信号。[固定成员与窗口](hannover-signed-profile-fixtures-v1.json) · [报告](hannover-signed-profiles-v1.json)。

```sh
D=.runtime/hannover-signed-profiles-v1
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
"$G" scripts/benchmark_hannover_signed_profiles.py "$D" --acquire
for input in "$D"/*.npy; do
  case "$input" in *-mm.npy|*-depth.npy) continue ;; esac
  "$I" scripts/infer.py "$input" "${input%.npy}-depth.npy" .runtime/model mps 720
done
"$G" scripts/benchmark_hannover_signed_profiles.py "$D" "$D/report.json" --weights .runtime/model/model.safetensors
```

刻痕和窄槽分别有 105 和 425 行进入剖面筛选（算法与上一节不同，不能直接比较行数）。冻结基线两件都是 0 行方向正确；沿行去倾斜后，模型仍将槽芯排为凸起，AUC 均为 0.0；诊断性反号后均为 1.0。扫描自身 AUC 为 0.983 和 1.0。这两件试件并不证明任意浅槽都会反向，也不支持全局反号：ETH3D 人物凸刻基准的相关系数会由 +0.443 变为 −0.443。下一步需要同尺度真实凸纹和无起伏的涂色对照约束局部修正，不更新推理或 STL 默认行为。

#### 网页默认模型：拆开看粗形和细纹

同一实测窗口直接复测本机网页的 Intuition Native 权重。原始 RGB 无损封装为 PNG，保持 1024 × 768；评分独立读取扫描，以及粗形、细纹修正及两者之和。没有用这些试件调参。

```sh
D=.runtime/hannover-signed-profiles-v1
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
"$G" scripts/benchmark_hannover_native.py "$D" benchmarks/hannover-native-signed-v1.json --inference-python "$I"
```

[报告](hannover-native-signed-v1.json)：刻痕及窄槽的粗形都判对 0 行；完整预测分别判对 0/105、11/425 行，局部 AUC 为 0.153、0.227。细纹支路单独评分约 0.49，接近随机，不能独立纠正粗形的方向。下一步应测带几何证据的有符号中尺度修正，同时继续用真实凸起和无起伏的颜色对照约束；不把「统一反号」当修复。不修改模型权重、STL 或原晋级门槛。

### Middlebury 棋盘：真实平面色差与凸起同测

[Mobile Stereo 2021](https://vision.middlebury.edu/stereo/data/scenes2021/) 的 `chess1` 同时有原始实拍、同机位闪光实拍和独立的结构光视差。署名 Guanghan Pan、Tiansheng Sun、Toby Weed、Daniel Scharstein 等。下载[场景原目录](https://vision.middlebury.edu/stereo/data/scenes2021/data/chess1/) 的 `im0.png`、`disp0.pfm`、`calib.txt` 和 `ambient/F0/im0e0.png` 到同一目录；输入字节有固定 SHA-256，不重新分发现实图或视差。PFM 参考[官方格式](https://vision.middlebury.edu/stereo/submit3/upload-format.html)，其标记在此用于选择端序，不乘到视差上。

```sh
D=.runtime/middlebury-chess1
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
"$G" scripts/benchmark_middlebury_chess.py "$D" "$D/metric-screen.json" --verify-geometry-only
for n in im0 im0e0; do
  RELIEF_IMAGE_PYTHON="$G" "$I" scripts/intuition_native.py "$D/$n.png" "$D/$n.npz" checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors
done
"$G" scripts/benchmark_middlebury_chess.py "$D" benchmarks/middlebury-chess-native-contrast-v1.json
```

[报告](middlebury-chess-native-contrast-v1.json)：校准相机三维坐标拟合平面，五处拟合区不包含三个留出区。实测暗格和亮格分别距平面 −0.24、+0.19 mm；真实上凸棋子 +18.97 mm。默认模型在非闪光的实拍把棋子排得比两块棋盘都低，闪光实拍才排对；暗格在两张图中都预测比亮格高，符号与实测微小差异相反。闪光图色差的预测幅度 0.0147，已经略大于棋子超过两格的幅度 0.0138（均为模型相对值，并非 mm）。该单场景可用于大尺度对照，不是纯涂漆、严格亚像素配准或打印精度门槛；两张照片不当成独立场景。未改默认权重。

### Middlebury chess1: five exposures at fixed ambient L0

[Same scene and left camera, official exposure originals](https://vision.middlebury.edu/stereo/data/scenes2021/data/chess1/ambient/L0/), named locally `l0-e0.png` through `l0-e4.png`. Exposure e2 is byte-identical to the original default image. Generate corresponding NPZ files with `./relief intuition-native IMAGE OUTPUT checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors`, then run `scripts/benchmark_middlebury_chess.py DATA REPORT --exposure-series` with the geometry Python. The original no-flag report is unchanged.

Frozen combined prediction ranked the measured raised chess piece below both flat-tile controls at all five ambient exposures. The three locally unclipped exposures e0–e2 retain the same incorrect sign, while the previously tested flash photo ranks it correctly. Changing exposure alone did not recover the raised feature on this single scene; this does not establish which flash-dependent cue is responsible. The false tile contrast weakens and changes sign at e4, but that exposure clips at least one channel for 38–41% of the tile probe pixels and has up to one pixel of local registration discrepancy. Do not treat this as a corrected geometry result or fit model settings against these held probes. No weights or default settings changed.

### Farman Anubis：先验证刻纹标签对错位的敏感度

使用 [Digne 等的原始坐标扫描](https://www.ipol.im/pub/art/2011/dalmm_ps/revisions/2011-09-27/dalmm.html#anubis-bas-relief)（数据 CC BY 3.0，原始文件不入仓）。Python 3.11+ / NumPy：`python scripts/screen_farman_anubis.py scan.tar.gz report.json`。原始 12 道正面扫描按奇偶点拆分取样，0.25 mm 网格；两半是同一套扫描，不是独立测量。以水平两侧等距的扫描样本去除局部倾斜，要求两半均有至少 0.10 mm 的同向起伏，再模拟各个方向在指定半径内的局部平移。像素数不是刻槽数量。

[可复现结果](farman-anubis-registration-sensitivity-v1.json)：在裙褶区用 ±1 mm 肩点时，名义 788 个凹槽采样像素在模拟 1 mm 错位时无一始终保持凹形，577 个在某些偏移下甚至呈凸起。±3 mm 肩点时，同一裙褶窗在 1 mm 偏移下仍有 328 个稳定凹形与 345 个稳定凸形采样像素；头饰同尺度只余 5 个稳定凹形采样像素。疑似平坦区没有过阈值的同向局部起伏，但尚未确认实拍颜色对照。现阶段只考虑将较宽裙褶用于首轮照片验证；细头饰和窄槽必须先改善实拍对准。这里只验证扫描标签是否对位移稳健，不证明照片已经配准或模型更准确，权重不变。

#### 同一张石刻原图：默认模型粗形方向复核

沿用 ETH3D DSC_0436 的原图、独立扫描、裁剪和底面参考。把 `panel-rgb.npy` 按原像素转成无损 PNG；用 `./relief intuition-native INPUT.png OUT.npz checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors`，再给前述评分命令加 `--native-prediction OUT.npz --native-weights checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors`。程序核对预测输入原像素及粗形加细纹等于输出，原命令不变。

[报告](eth3d-relief-native-branches-v1.json)：减去平面区域的估计斜坡后，冻结 Depth Anything 相关系数 +0.443；网页默认 Intuition Native 粗形 −0.520、合成 −0.519（不减斜坡时合成也为负，−0.442）。细纹支路单独 +0.054，未修复粗形。固定间距且不跨缺测的水平像素对中，默认模型对上升／下降方向分别判对约 28%／72%，整体反号不能同时改进两组。竖直方向只有 4 对上升点，不作归纳。单场景不证明其他题材、毫米深度或 STL 精度；不改默认模型。

### Tainan Ciji temple: does the native detail head repair broad shape?

The earlier [Tainan normals benchmark](tainan-photo-normals-v1.md) tests a different network. This test applies the workbench's frozen Intuition Native coarse and detail branches to the same two original photos, one at a time. It compares all three height maps with a projected independent 3D scan, in the same broad 25–80 pixel Gaussian band. The release is Hsieh, Chao, Shih, Li, Lu and Huang's [RTI–3D registration dataset v1.0](https://doi.org/10.5281/zenodo.22047335), CC BY 4.0. Images and scans are not redistributed.

The shared test mask uses scan coverage, the highest 20% of scanned band-slope magnitudes and common image support. An independently fixed center and four 7 px translations probe sensitivity to alignment (published affine landmark RMSE about 6.79 comparison pixels). They do not estimate confidence intervals or validate fine carvings. Use unsigned slope cosine because the release PCA normal is not established as a sign reference. Two separate input photos still count as one held-out object.

```sh
# From the image-to-relief directory. Unpack the dataset release separately.
DATA=/path/to/extracted/release
OUT=/tmp/tainan-native-output
mkdir -p "$OUT"
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
for name in DSC04102 DSC04147; do
  RELIEF_IMAGE_PYTHON="$G" "$I" scripts/intuition_native.py \
    "$DATA/data/rti_images/$name.JPG" "$OUT/$name.npz" \
    checkpoints/native-coarse.safetensors checkpoints/native-detail.safetensors
done
"$G" scripts/benchmark_tainan_native.py "$DATA" "$OUT" "$OUT/report.json"
```

[Results and provenance](tainan-native-height-v1.json): nominal unsigned slope cosine is 0.016 / 0.013 for coarse, 0.101 / 0.296 for detail alone, and 0.024 / 0.026 for the sum (DSC04102 / DSC04147, respectively). The combined model still has almost no agreement with measured broad shape even though its two predictions agree with each other at 0.998 (signed cosine). Small gains from the detail branch do not recover the shape; the second capture's gain even changes sign under an alignment offset. Thus cross-capture consistency by itself is a poor acceptance gate on this real object. This is not a new model, a print-fidelity score, or proof that paint caused the error. No default weights or STL behavior changed.

**Frozen general-depth comparison.** To rule out a failure shared by all single-image estimators, rerun the same Tainan masks and offsets with the frozen [Depth Anything V2 Small](https://github.com/DepthAnything/Depth-Anything-V2#license) model scored as an additional candidate. No blending, sign choice, or scale fitting occurs. The prior reads the same EXIF-corrected, verified RGB as the native branch; the inference worker alone downsamples to the requested 720 px maximum edge (rounded to the network patch size).

```sh
"$G" scripts/benchmark_tainan_native.py "$DATA" "$OUT" "$OUT/with-prior.json" \
  --prior-model .runtime/model --inference-python "$I" --prior-device mps
```

[Comparison results](tainan-depth-anything-comparison-v1.json): the prior scores 0.829 / 0.721 at the nominal alignment versus 0.024 / 0.026 for the native sum. Across the fixed offsets, the gain over native is at least 0.745 / 0.611. This shows that substantially better broad geometry is observable from each photo independently on this case. It does not establish concavity or metric depth because the score is unsigned, and this is one carved object. Keep the original app default: the same frozen prior failed the signed Hannover narrow-groove test. Use signed controls to qualify any later coarse-branch integration.

### Frozen relative-depth scale transfer: keep coarse and detail separate

Test the box averaging window already selected **on training groups** in [the scale experiment](real-scan-prior-scale-v1.json): nearest odd window at 13/72 of image width, omitting padding from the average. On frozen Depth Anything Small outputs, score raw disparity, the coarse average, and the complementary subtraction separately. No scale sweep, polarity flip, or fit to the three test objects. This isolates the effect of the window; it is not the full learned correction model.

```sh
G="$(cat .runtime/geometry-python)"
"$G" scripts/benchmark_frozen_prior_bands.py \
  .runtime/eth3d-relief-v1 .runtime/hannover-signed-profiles-v1 \
  .runtime/model/model.safetensors /tmp/frozen-prior-bands.json
```

[Results](frozen-prior-bands-v1.json): on the ETH3D stone panel, signed relief-height correlation to the scan is +0.443 for raw disparity, −0.024 for the coarse average, and +0.442 for the complementary band, after each input has the same substrate reference fitted and removed. This panel's thresholded subset contains raised pixels only; the correlation is not a two-class concavity test. On the two Hannover steel objects all three outputs still give 0/105 and 0/425 negative groove-core calls. Width-relative blur can therefore discard the geometry signal on a real carved panel without fixing the sign of true narrow grooves. The cutoff remains a training result, not a deployment rule. No model, STL generation, or default settings changed.

### Hannover: separate controlled cropping from magnification

Using the two previously pinned Hannover specimens and scoring windows, compare the frozen Depth Anything V2 Small full frame at requested 720 and 1024 px, an oracle crop at nearly the same effective input pixel scale as the full 720 frame, and the same crop at 720 px. Take the crop as the bounding rectangle of every original scoring window plus fixed 32 × 24 px margins, clamped to frame bounds, without choosing a crop after inspecting the predictions. This changes the available context and, in the magnified run, the input resolution; patch rounding prevents a perfectly matched resampling scale.

```sh
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
"$G" scripts/benchmark_hannover_crop_context.py .runtime/hannover-signed-profiles-v1 \
  .runtime/model /tmp/hannover-crop-context.json --inference-python "$I"
```

[Results](hannover-crop-context-v1.json): all four modes remained at **0/105** and **0/425** negative core calls on the two real cuts, including a greater than twofold increase in input pixels per original pixel along each dimension for JC-Rillen versus full 720. Window-based AUC remained 0 except one value of 0.0024 after matched-scale cropping. Therefore crop/scale alone was not a fix in these two specimens. This is not a claim about every crop, other depth networks, or final STL geometry. No weights or defaults changed.

### Borobudur：同一石刻的局部凸起、凹下分开计分

[RRD 原始研究](https://doi.org/10.1016/j.dib.2021.106853) 提供同一遗址的实拍和由扫描网格配准的灰度深度。用已固定的 ZIP（SHA-256 见[结果](rrd-local-polarity-v1.json)）通过 `prepare_rrd_holdout.py` 重建 10 个留出板面；不提交原图或深度。每个板面在 X、Y 两方向分别取中心相对等距肩点的高差，距离固定为 8/16 个采样像素（图宽 448 px）。只在连续扫描有效、未截幅、且参考高差在中心移动 ±1 px 时仍超过相对范围 4% 的位置计分。先按每板统计，再平均；空间像素不是独立样本，10 块来自同一遗址。这里测局部凹凸，不把石刻的相对灰度深度当毫米，不等同于人工标注细槽，也未证明原始扫描像素级配准精度。

```sh
D=.runtime/rrd-borobudur
G="$(cat .runtime/geometry-python)"
I="$(cat .runtime/inference-python)"
# 若尚未准备，重建到不存在的目录：
# "$G" scripts/prepare_rrd_holdout.py "$D/registered-rgb-depth.zip" "$D/holdout"
RELIEF_IMAGE_PYTHON="$G" "$I" scripts/benchmark_rrd_profile_sign.py \
  "$D/holdout" .runtime/model .runtime/prior-calibration-v1/repro.json \
  .runtime/gated-detail-v1/weights.safetensors checkpoints/native-coarse.safetensors \
  checkpoints/native-detail.safetensors "$D/local-polarity-replay.json"
```

8 px 时，网页现用模型的凸/凹命中率是 67.7%/69.9%，冻结 Depth Anything 经固定既有拟合后为 79.9%/81.3%；16 px 时分别为 65.7%/63.3% 和 82.8%/84.4%。实验细节修正没有保住冻结先验在两种尺度上的优势。参考回放全部判对、反号与平面均不命中；没有更换默认权重。此结果只支持在下一轮训练中保住中尺度先验，Hannover 真细槽仍另测，不能据此提升权重。

### Skoltech3D 彩陶罐：同一预测进网页八档前后

[完整步骤与结果](skoltech-pot-loopback-v1.md)。独立实拍＋配准扫描：通用深度连续场的局部方向正确率 84–93%，编成网页真实下载的八档 STL 后降至 58–73%。逐点重放与下载顶面一致；未改变网页默认、未标定绝对深度，不把方向分数当作可打印细槽验收。

### Hannover：量化前后直接回读 STL

复跑两个有独立显微扫描的实拍样本，沿用上面的固定剖面与扫描门槛。用同一份冻结预测分别输出连续 STL 及 2026-12-11 网页使用的八档映射（P2–P98、512 长边采样、40 mm 画幅、1.6 mm 底厚和 1.4 mm 起伏预算）；从交付 STL 的实际三角面按图像像素中心读高，双肩去倾斜。用 ±0.001 mm 作为 STL 数值死区，只比凹凸方向，不拿成品毫米和原试件的显微深度直接比较。

`python scripts/benchmark_hannover_stl_stages.py .runtime /tmp/hannover-stl-stages.json` 读取前文的已取得 RGB/扫描/冻结深度缓存和 Native 缓存（分别在 `hannover-signed-profiles-v1` 和 `hannover-native-default-20261209` 子目录）。未缓存的 Native 结果可按上一节同权重调用 `scripts/intuition_native.py` 生成同名 NPZ，仅在本机评测；不分发原始资产或模型。见[精确回读报告](hannover-stl-stages-v1.json)。

在 JC-Kerbe 刻痕上，Native 的 105 条实测凹形剖面全部仍是凸形；连续 STL 凸起中位量约 0.018 mm，八档扩大至 0.164 mm。JC-Rillen 上，八档的凹形计数表面上由 7/425 变成 45/425，但剖面凸起中位量由 0.007 mm 增至 0.058 mm。冻结通用深度在两件的连续和八档 STL 中均未命中有效凹形。故不能只按少数符号翻转评估量化改进；这不是跨物件成功率，也不更换默认权重或网页设置。

### Hannover 真凹槽：分别检查粗形与细节修正

```bash
PYTHONPATH=scripts "$(cat .runtime/geometry-python)" \
  scripts/benchmark_hannover_native_branches.py .runtime /tmp/hannover-native-branches.json
```

沿用已有 Hannover 真槽测线与 Native 粗形／修正缓存，不重跑模型、不调整标注。每条测线从左右肩部扣除线性坡度；只移动预测采样位置，扫描真值不动。比较原配准与半径 2 像素内 13 种整数偏移。用 SHA-256 固定两件实物各自的缓存与扫描，报告不包含原始数据。

[结果](hannover-native-branch-attribution-v1.json)：在 105 条缺口和 425 条沟槽测线里，粗形在全部偏移下均把中心预测得更高。原配准处，细节修正在其中 43 + 206 条测线上有向下信号；合成结果最终只有 0 + 11 条判对。对这两块实物，错误已出现在粗形，不只是后处理或 STL 量化的问题。测线并非独立样本；也不能据此扩大细节修正或翻转符号，仍须同时过真实凸纹、平面漆线和真槽验收。
