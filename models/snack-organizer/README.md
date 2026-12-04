# 国风零食栏

[打开本地项目评审](latest/index.html)。B 双夔菱锦与 D 三星堆栖枝鸟的浮雕、原纹样镂空四款共用外尺寸、封闭平底和五档挡片。外尺寸长 250 × 宽 100 × 高 100 mm；侧壁 1.4 mm、底板 1.6 mm。各打印一件盒体加一件挡片即可；带 `REFERENCE` 的装配不是打印排盘。当前为按确认图细化后的 CAD 评审，不是实物验证结论。

- `Design/`：确认图、藏品出处与早期外观图。D 以有细圆角边框的栖枝稿为现行参考，早期的面具稿不用于制造。
- [两盘 3MF 打印工程](latest/Print/Snack_Organizer_250x100x100_B_D_P1S_PETG.3mf)：B、D 各一盘，各带一片挡板。P1S / Generic PETG，盒底贴床，沿打印板 Y 方向放置。全局顶壳 5 层、底壳 3 层。盒体前后名义各留 3 mm；若需要 brim，先检查床边空间。未切片。
- [原纹样镂空版两盘 3MF](latest/Print/Pattern_Openwork_B_D_250x100x100_P1S_PETG.3mf)：B 双夔菱锦与 D 三星堆栖枝鸟各一盘，均含挡片。前壁保留各自主纹轮廓，两侧沿同款雷纹或太阳轮镂空。后壁、平底、取物缺口和五档挡片不变。曲线孔顶含局部桥接，未确认免支撑。
- `latest/STEP/`：盒体、挡片及就位装配。
- `latest/Source/parameters.json` 与 `build.py`：通用参数、真实 B-rep 建模；浮雕从确认图的正面、可见侧面分别做透视校正，再按像素坐标追踪轮廓、内纹和背景。CAD 高度以可打印的 0.8 mm 起伏内分层，不把阴影当实测深度。
- `latest/QA/geometry.json`：STEP 校验值、包络、挡片插入与视图检查。

Mac FreeCAD 1.0（从本目录运行）：

```sh
/Applications/FreeCAD.app/Contents/Resources/bin/python latest/Source/build.py
/Applications/FreeCAD.app/Contents/Resources/bin/python latest/Source/pattern_openwork.py
/Applications/FreeCAD.app/Contents/Resources/bin/python latest/Source/review.py
```

STEP 不带特征历史；需要改宽、深、高或配合时，从参数源重建。修改时应重新做包络、挡片插入、三视图检查。未切片。

3D 预览统一使用项目内共用的 `@mizy/mz-3d-viewer`（WebGPU）。直接打开本地 HTML，不需要联网；不支持 WebGPU 时仍可查看三视图和 STEP，不切换到另一套 3D 渲染器。仅刷新预览时运行 `review.py`，不重新导出 STEP。

`latest/Source/relief_trace.py` 保存可编辑的原图坐标轨迹；主页三视图和 3D 模型来自本版 STEP。

四款盒体的外背面均阴刻「芽＋立方体」原标志与「苗壮」落款，深 0.25 mm，局部余壁 1.15 mm。来源复用标志项目里的原始 SVG；项目主页可看背面正读图和各款模型。

镂空 3MF 可复现：在临时目录用 FreeCAD Python 运行 `openwork_tessellate.py <latest绝对路径>`，再用带 NumPy / trimesh 的 Python 运行 `openwork_pack.py <同目录原浮雕3MF绝对路径> <目标3MF>`。由 STEP 网格化，只复用通用打印预设，不复制原对象引用。
