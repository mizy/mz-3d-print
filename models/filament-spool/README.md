# 模块化料盘

[项目导览](index.html)：从同一入口看共享基准、香奈儿和 LV 的宽窄半盘、3D 与三视图。

| 目录 | 职责 |
| --- | --- |
| [Shared](Shared/README.md) | 官方接口参考、共用参数与卡扣、余量刻度和卡线槽算法 |
| [Chanel](Chanel/README.md) | 香奈儿盘面设计、上一版分件与原打印工程 |
| [LV](LV/README.md) | LV 盘面设计、错位尖拱筒、上一版分件与装配核对 |
| 各品牌 `Latest/` | 刻度窗与四卡槽的评审 STEP、几何检查，未切片。原打印工程不是本版。 |

## 量尺和线头

- 从盘外透过窗口读线卷外缘。刻度估算按 `m = 满卷净重 × (当前半径² − 纸芯半径²) / (满卷半径² − 纸芯半径²)`；不同纸芯、卷宽及线材应以实测为准。默认参数：1 kg、纸芯外径 Ø88 mm、满卷外径 Ø184 mm。
- 每个半盘有 4 道周向均布的贯通楔槽，入口 Ø3.2 mm，窄端 1.55 mm。把停用的 1.75 mm 线头穿过宽口，再顺槽滑向窄端。保留原圆形穿线孔作备用；不经过旧薄唇。打印件的紧度与寿命需实物确认。
- [卡线槽 CAD 装配检查](Shared/Notes/parking-fit.json)：四个宽窄分件共 16 处，均用 Ø1.70／1.75／1.80 mm 刚性线材验证入口、渐紧段与退回路径。Ø1.75 mm 线材从入口滑约 8 mm 遇到双侧接触；压紧后靠楔面摩擦，不是机械止退。解锁需退回宽口，夹持力仍须实测。
- 以旧 STEP 为底，改盘面而不重新导出薄壁筒或卡扣。CAD 核对不代表 AMS 实装、长期承载或夹线已验证。

## 复现本地导览与评审 STEP

在本目录执行，Mac 使用 FreeCAD 自带 Python：

```sh
F=/Applications/FreeCAD.app/Contents/Resources
export PYTHONPATH="$F/lib"
"$F/bin/python" Shared/Source/build_scale_parking_review.py Chanel Chanel/Latest
"$F/bin/python" Shared/Source/build_scale_parking_review.py LV LV/Latest
"$F/bin/python" Shared/Source/build_guide.py .
```

改参数请编辑 `Shared/Source/scale_parking.json` 并重新生成。标称克数只是参考，不是称重结果。3D 预览来自 BRep STEP；网页网格不用作打印本体。上一次打印工程保持原样，不替换。
