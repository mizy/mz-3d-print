# 花田里的芙莉莲｜侧边一体浮雕

- 基线：蕾姆 250 × 100 × 70 mm 竖筋篮。保留平底、内侧 18 根筋、49 × 24 mm 取物口和背面原落款；更换三面外侧装饰。
- 确认稿见 `Reference/Frieren_Flower_Field_Side.png`。主角单独放长侧面，头发作为浅凸面重建，眼口按参考坐标修整；短边保留花，两个转角有连续的浅凸花茎。
- `STEP/Frieren_Flower_Field_Basket.step` 为一个合并实体，解析篮体配自由曲面浮雕。图案由本项目离线单图深度模型估计，结合图像明暗方向保留局部细节；深度是重新设计的浅浮雕，不是原画测量值。
- `QA/Frieren_Design_vs_STEP.jpg` 左图为确认稿，右图为该几何实渲染；`QA/Frieren_STEP_Views.jpg` 为几何正投影。造型检查与打印验证分开，未切片、未试打。
- 复现：以 `Source/Frieren/build_shell.py <latest> <工作目录>` 从蕾姆 STEP 建立无图案篮体。压缩的控制点文件解压为工作目录下 `freeform_maps.json`；再用 FreeCAD Python 运行 `Source/Frieren/freeform.py <工作目录> <latest>`。可从同一导出实体生成评审图和主页预览。

逐面复核：正面和左侧从已确认图分别定位，花瓣、花苞、草叶和人物外轮廓在各自板面注册。最新三面对照见 `QA/Frieren_Three_Faces_Compare.jpg`。右侧原稿无正投影，本轮使用较早花田方案透视拉正，作为暂定右侧，待确认。QA 的 IoU 相对描出的二维轮廓计算，不是原图像素一致度。

最新人脸修订：人物整体保持原图等比（0.22 mm／参考像素）。眼窝、虹膜、上睫、眉、鼻翼、唇缝从同一确认稿分别配准，局部采用单独曲面高度与加密控制网格。正面取消文字，仍保留花草和取物口。近景见 QA/Frieren_Face_Comparison.jpg。
