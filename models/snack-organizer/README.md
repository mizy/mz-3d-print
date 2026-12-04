# 国风零食栏

[打开本地项目评审](latest/index.html)。B 双夔与 D 三星堆·栖枝共用参数、平底盒体和五档挡片。各打印一件盒体加一件挡片即可；带 `REFERENCE` 的装配不是打印排盘。当前为按确认图细化后的 CAD 评审，不是实物验证结论。

- `Design/`：确认图、藏品出处与早期外观图。D 以有细圆角边框的栖枝稿为现行参考，早期的面具稿不用于制造。
- [两盘 3MF 打印工程](latest/Print/Snack_Organizer_B_D_P1S_PETG.3mf)：B、D 各一盘，各带一片挡板。P1S / Generic PETG，未切片。
- `latest/STEP/`：盒体、挡片及就位装配。
- `latest/Source/parameters.json` 与 `build.py`：通用参数、真实 B-rep 建模；浮雕从确认图的正面、可见侧面分别做透视校正，再按像素坐标追踪轮廓、内纹和背景。CAD 高度以可打印的 0.8 mm 起伏内分层，不把阴影当实测深度。
- `latest/QA/geometry.json`：STEP 校验值、包络、挡片插入与视图检查。

Mac FreeCAD 1.0（从本目录运行）：

```sh
/Applications/FreeCAD.app/Contents/Resources/bin/python latest/Source/build.py
/Applications/FreeCAD.app/Contents/Resources/bin/python latest/Source/review.py
```

STEP 不带特征历史；需要改宽、深、高或配合时，从参数源重建。修改时应重新做包络、挡片插入、三视图检查。未切片。

3D 预览统一使用项目内共用的 `@mizy/mz-3d-viewer`（WebGPU）。直接打开本地 HTML，不需要联网；不支持 WebGPU 时仍可查看三视图和 STEP，不切换到另一套 3D 渲染器。仅刷新预览时运行 `review.py`，不重新导出 STEP。

原图、旧 STEP 与新版 STEP 的四组对照在项目主页。`latest/Source/relief_trace.py` 保存可编辑的原图坐标轨迹；`latest/QA/relief-fit.json` 记录共享盒体未被削去、每款 25 个插入姿态无可测干涉。

两款盒体的外背面均阴刻「芽＋立方体」原标志与「苗壮」落款，深 0.35 mm，局部余壁 1.85 mm。来源复用标志项目里的原始 SVG；项目主页可看背面正读图。
