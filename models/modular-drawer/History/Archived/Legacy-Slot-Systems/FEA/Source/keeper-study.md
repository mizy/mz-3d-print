# 止退键复算
- 旧件用上一轮保存的 STEP 和 run.py keeper .24。新件用本评审的 `06_Transverse_Keeper.step`。在结构仿真器 scripts 加入 PYTHONPATH 后，运行 `study.py <STEP> <.20 或 .30> <已有输出目录> keeper`。
- 侧推代理用 FreeCAD Python 运行 `frame_proxy.py <单格骨架 STEP> <代理 STEP>`。旧版和本轮 STEP 各构造一次，使用同一六个实体接桥。分析用 `study.py <代理 STEP> <3.9 或 4.8> <已有输出目录> frame-before`，新件末参数 `frame-revised`。代理只供仿真，不是制造模型。
- 结果 JSON 记录几何散列、网格、反力能量校核和最大值。图上的位移为比例图；PIN 与刚性接桥未建立多体滑动接触，实物松量不得由此推断。
