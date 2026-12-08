# 打印基线（仓库内已有事实）

> 汇总日期：2026-12-07。只收敛本仓库 `README.md` 与 `models/` 下已有说明；没有写进仓库的参数一律标「待确认」，不按经验补数值。
> 本页是检索索引，不是新的切片承诺。具体模型仍以其 `README.md` / `MODEL.json` / 3MF 内保存的工程设置为准。

## 机器、材料与工艺

| 项目 | 仓库已有基线 | 来源 |
|---|---|---|
| 打印机 | Bambu Lab P1S，AMS 四槽 | `README.md` |
| 喷嘴 | 0.4 mm（多个模型说明一致；不是全库强制校验项） | `models/deepfish-figure/README.md`、`models/joycon-mecha-strap/PrintProjects/README.md`、`models/mark-miao-zhuang/README.md`、`models/dog-bowl-lv/Notes/user-bowl-project.md` |
| 全局默认耗材 | 待确认（仓库没有全库统一材料） | 仓库现有 `README.md` 与各模型说明未给出 |
| 已出现材料 | PETG Matte、普通 PETG、PLA Silk、PLA；按项目与盘次不同 | `models/deepfish-figure/README.md`、`models/idea-028-cloud-shelf-skadis/README.md`、`models/idea-003-memory-cpu-rack/makerworld-export/skadis-tray-makerworld/上传文案.txt` |
| 层高：可见面 | ≥ 0.12 mm | `README.md`、`models/deepfish-figure/README.md` |
| 层高：脸 / 头 | 0.08 mm | `README.md`、`models/deepfish-figure/README.md` |
| 层高：隐藏结构 / 底面 / 装配位 | 0.16–0.20 mm | `README.md`、`models/deepfish-figure/README.md` |
| 层高：个别模型实测 | 云朵托架主体 0.28 mm、装饰件 0.16 mm；Joy-Con 工程 0.2 mm | `models/idea-028-cloud-shelf-skadis/docs/DESIGN.md`、`models/joycon-mecha-strap/PrintProjects/README.md` |
| 首层高度 | 0.20 mm | `README.md`；`models/joycon-mecha-strap/PrintProjects/README.md` 也记录 0.2 mm 首层 |
| 首层线宽 | 0.5 mm | `README.md` |
| 首层速度 | 25–30 mm/s | `README.md` |
| 首层热床 | 75 ℃（README 基线）；项目内另有 PETG 70 ℃、PLA Silk 55 ℃、PLA 60 ℃ 的记录，按项目确认 | `README.md`、`models/deepfish-figure/README.md`、`models/deepfish-figure/01_当前_v2_2026-11-15/README.md`、`models/idea-003-memory-cpu-rack/makerworld-export/skadis-tray-makerworld/上传文案.txt` |
| 首层风扇 | 前 3 层辅助风扇关 | `README.md` |
| PETG 环境 | README 记录「打印时不要开外排风；穿堂风会让腔温掉到 5 ℃」；5 ℃ 为经验描述，仓库没有测量记录，按待确认处理 | `README.md` |

### 壁厚与稀疏填充

| 项目 | 仓库已有基线 | 来源 |
|---|---|---|
| 墙体组织（设计偏好） | 有内外两侧表面的筒壁等结构，优先「内侧 2 道墙 + 外侧 2 道墙」；余下内部优先稀疏填充。不是整个截面总共 2 道墙，也不是所有受力区只允许 2 道墙 | `README.md` |
| 加厚判断（设计偏好） | 厚度沿打印层高方向超过 4 层的区域，优先考虑加厚以留出稀疏填充空间；0.20 mm 层高时 4 层 = 0.80 mm，但该阈值不能直接当水平壁厚标准 | `README.md` |
| 全局默认壁厚（mm） | 待确认（仓库没有统一的切片器壁厚值） | 仓库现有文档未给出 |
| 已出现的局部壁厚 | LV 狗碗蓝色主体 3.2 → 2.8 mm，偏移后最小 2.04 mm；工作站杯壁 3.2 mm、底板 2.4 mm | `models/dog-bowl-lv/Notes/PRINT_TUNING--2026-11-16.md`、`models/workstation-modular/README.md` |
| 全局默认稀疏填充率 / 图案 | 待确认（仓库没有全库统一值） | 仓库现有文档未给出 |
| 已出现的填充参数 | 8% 陀螺（云朵托架主体、deepfish 部分盘）；15% 蜂窝（Joy-Con 工程）；15–20% gyroid/网格（内存架建议起点） | `models/idea-028-cloud-shelf-skadis/docs/DESIGN.md`、`models/deepfish-figure/README.md`、`models/joycon-mecha-strap/PrintProjects/README.md`、`models/idea-003-memory-cpu-rack/design-v3.md` |

### 支撑策略

| 项目 | 仓库已有基线 | 来源 |
|---|---|---|
| README 全局基线 | `tree(auto)`、45°、`critical_regions_only=1`、`top_z` 0.32、`XY` 0.35、界面 2 层 / 间距 0.5、8 mm brim | `README.md` |
| deepfish 局部设置 | 2026-11-15 起允许同材质支撑：`support_top_z_distance=0.32`、界面 3 层、XY 0.6；另一成功盘记录 top Z 0.32、XY 0.35、界面 2 层 / 间距 0.5 | `models/deepfish-figure/README.md`、`models/deepfish-figure/01_当前_v2_2026-11-15/README.md` |
| 使用方式 | README 全局值与 deepfish 局部值不完全相同；按具体模型说明和切片预览确认，不把局部值当全库默认 | `README.md`、`models/deepfish-figure/README.md` |
| 可免支撑的情况 | 平放、平整背面贴床、浮雕面朝上的试片/印章/装饰件可不用支撑；贴床面开凹槽的吊牌可不做支撑 | `models/idea-004-lithophane-fuchun/report.json`、`models/idea-005-anime-relief/report-s105.json`、`models/idea-008-miao-watermark/stamp-report.json`、`models/kaka-tag-circle/README.md`、`models/idea-028-cloud-shelf-skadis/docs/DESIGN.md` |
| 支撑高度风险 | deepfish v1 同料 PETG 树撑最高到 70.7 mm，记录显示支撑也在晃；无支撑大件因 1372 / 907 mm² 悬空被否决 | `models/deepfish-figure/02_历史_v1_2026-11-14/README.md`、`models/deepfish-figure/01_当前_v2_2026-11-15/README.md` |

### 首层附着与件间距

| 项目 | 仓库已有基线 | 来源 |
|---|---|---|
| 洗板 | 温水 + 洗洁精洗板 | `README.md` |
| brim 基线 | 8 mm brim（支撑基线内） | `README.md` |
| 已出现的 brim | 5 mm（云朵托架主体、deepfish 小件/多盘）、8 mm（deepfish 蓝盘大件）、自动 brim（Joy-Con 工程） | `models/idea-028-cloud-shelf-skadis/docs/DESIGN.md`、`models/deepfish-figure/README.md`、`models/joycon-mecha-strap/PrintProjects/README.md` |
| 多件间距 | ≥ `2 × brim_width + 2 mm`；5 mm brim → 12 mm，8 mm brim → 18 mm。Bambu 自动摆盘默认 2 mm，不能直接切 | `models/deepfish-figure/README.md` |

## 常见失败模式与处置

| 现象 | 仓库记录 | 处置 / 结论 | 来源 |
|---|---|---|---|
| 首层脱盘，继而炒面 | README 明确「首层脱盘是炒面的根因」；deepfish v1 也记录炒面 | 洗板；首层 0.20 mm / 线宽 0.5 / 25–30 mm/s；热床 75 ℃；前 3 层辅助风扇关；PETG 不开外排风 | `README.md`、`models/deepfish-figure/02_历史_v1_2026-11-14/README.md` |
| brim 连片 / 件间距不足 | deepfish 自动摆盘 2 mm 间距 + 5 mm brim，brim 连成一片；高件盘 2.5 mm 间距配 8 mm brim 被判必连片 | 按 `2 × brim + 2 mm` 重摆：5 mm brim ≥ 12 mm、8 mm brim ≥ 18 mm；不要直接采用自动摆盘默认 2 mm | `models/deepfish-figure/README.md`、`models/deepfish-figure/02_历史_v1_2026-11-14/README.md` |
| 翘边 | 云朵托架主体记录用 5 mm brim 防翘；README 首层脱盘处置见上 | 5 mm brim；首层参数与热床/风扇按 README；该模型未单独记录翘边失败复现 | `models/idea-028-cloud-shelf-skadis/docs/DESIGN.md`、`README.md` |
| 拉丝 | deepfish 默认用 Bambu PETG Matte 抗拉丝，245 ℃ / 风扇 50%；LV 狗碗 0.2 mm PETG Matte 实拍出现字母与四叶花沿走线拖细丝 | deepfish 按上述材料参数；LV 只改内外墙速度到标准档并把蓝件壁厚 3.2 → 2.8 mm，**未重打**，拉丝是否减少与手感仍待实物确认 | `models/deepfish-figure/README.md`、`models/dog-bowl-lv/Notes/PRINT_TUNING--2026-11-16.md` |
| 线材受潮 | deepfish：受潮会加重拉丝，但不是其两盘失败的主因 | 干燥温度 / 时长：待确认（仓库未记录） | `models/deepfish-figure/README.md` |
| 浅斜率台阶 | README：台阶宽度 `w = h / tanα`；α < 20° 的朝上面，降层高只是线性缓解（0.08 → 0.05 在 10° 处仍有 0.28 mm） | 分件竖打、改造型做棱面，或只对该段加高度范围修改器；本页只记录 README 已有公式与结论 | `README.md` |
| 细线 / 细节打不出 | 0.4 喷嘴、0.8 线宽；笔画低于 0.5 mm 会打不出来或断成虚线 | 脚本默认笔画外扩 0.15 mm；细小 Logo 先做小样，按实际喷嘴/工艺检查最小线宽 | `models/mark-miao-zhuang/README.md`、`models/mark-miaozhuang-three-variants/README_三种版本使用说明.txt` |
| 堵头 / 喷嘴堵塞 | 仓库现有 README 与模型说明未记录该失败及处置 | 待确认（没有清理、通针、换喷嘴或相关温度/材料处置参数） | 仓库现有文档未记录 |
| 支撑面粗糙 / 支撑不稳 | deepfish 同料树撑升到 70.7 mm 时晃动；蓝盘大件无支撑版因悬空过大被否决 | 检查悬空面积与支撑高度，改分件/朝向/支撑参数；具体界面参数按对应模型说明，不混用不同版本的 top Z / XY | `models/deepfish-figure/02_历史_v1_2026-11-14/README.md`、`models/deepfish-figure/01_当前_v2_2026-11-15/README.md` |
| 细刻字 / 亚喷嘴细节未解析 | LV 记录小刻字与极细矢量边缘尚未实打验证，切片可能不解析全部亚喷嘴细节 | 先做局部图案试印；底面凹刻检查首层桥接；不要以视觉锐利等同可无损打印 | `models/dog-bowl-lv/Notes/bottom-personal-mark.md`、`models/dog-bowl-lv/Notes/打印说明--c145e4f4cb.txt` |

## 仍未收敛的参数

以下项目在仓库现有文字中没有统一数值，统一标「待确认」，切片时以具体模型工程为准：

- 全局默认喷嘴温度、热床温度、风扇曲线（各项目分别记录，未形成全库基线）。
- 全局默认壁厚、顶底壳层数、稀疏填充率与图案。
- 全局默认回抽 / 擦料塔 / 打印速度 / 加速度。
- 堵头、断料、层错位等故障的排查与清理参数。
- 材料干燥温度与时长、不同品牌耗材的流量校准值。
