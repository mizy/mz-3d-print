# 国风顶盖

A 缠枝莲、B 双夔菱锦、C 燕云锦。A、C 沿用确认图片的浮雕；B 使用苗壮提供的图生 3D 网格，把正面的龙眼、腹纹和卷纹以几何方式接入统一盖板，不再从阴影猜深度。生成网格原有的外框和底面不参与拼接，纹样空隙由连续底板承托。

共同的底座取原短槽 STEP，外廓 154.3 × 240 mm，R4.6 圆角和连续边框一致。B 总高约 5.96 mm；A、C 约 5.23 mm。四段短槽和安装尺寸不变。每格一片，建议纹样朝上、槽面朝床。STL 是单个封闭网格，不是三角面转换的 STEP。未切片、未试打。

## 复现

令 `latest` 指向模块化抽屉当前目录，`scratch` 为独立输出目录。

- A、C：先用 FreeCAD Python 跑 `Source/prepare_rounded_base.py <latest> <scratch>`，再用 Python（NumPy、SciPy、Pillow）跑 `Source/build_image_relief.py <latest> <scratch>`。该脚本还可生成 B 旧对照及用于预览的 `B_preview.npz`，但不要覆盖改版后的 B 交付文件。
- B：编译 `Source/raster_generated_b.cpp`，在独立输出目录执行，参数为 `Reference/B_Paired_Kui_Brocade_Generated_3D_Source.stl`，生成 `raster.bin`。随后运行 `Source/build_generated_b.py <latest> <输出目录> <原网格文件> <含 B_preview.npz 的 scratch>`。前者的投影坐标按当前这份原网格标定，更换原网格时需重新确认朝向和裁边。
- `QA/validation.json` 记录最终 STL 的 SHA-256、尺寸和几何检查。B 底部 490 个三角面及离外边界 3.8 mm 内的边框几何逐一保持原样。
