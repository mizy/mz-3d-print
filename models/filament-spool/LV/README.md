# LV · OPEN ARCH 大面积错位长窗

[当前评审宽半盘](Latest/LV_Scale_QuarterParking_wide.step) · [当前评审窄半盘](Latest/LV_Scale_QuarterParking_narrow.step) · [几何检查](Latest/LV_CAD_Check.json)

2026-12-02 修复：2026-12-01 打印件的内外筒在中段完全断开。原4根径向桥正好落在开窗角度上，被外窗切掉了外端。现在在内外窗不重叠的16条实心窄带里各补一根1.2mm径向筋，宽半到z25.7、窄半到z20.7，直接连接内外筒。

## 上一版模型（2026-11-19）
- [宽半盘 LV_OPEN_ARCH_A_wide.step](Models/StaggeredThickWall/LV_OPEN_ARCH_A_wide.step)
- [窄半盘 LV_OPEN_ARCH_A_narrow.step](Models/StaggeredThickWall/LV_OPEN_ARCH_A_narrow.step)
- [内外筒 CAD 剖切预览](Models/StaggeredThickWall/LV_OPEN_ARCH_CUTAWAY.png)

两文件各为一个有效原生BRep，各自居中，不是组合摆放位姿。已替代8小窗版，旧版移至可恢复废纸篓；现有3MF没有替换，打印时请自行换成新模型。

每层8个均匀长窗，内外错位22.5°。50°尖拱顶替代遮挡孔的宽斜膜；宽外窗延伸至z36、窄外窗23.2、内窗28。保留实际插接/卡扣段，不再把所有z26以上一律封死。最大开窗角宽20°，两层不径向对穿。

参数/完整边界说明：[源码 README](Source/StaggeredThickWall/lv_staggered_source/README.md)。共享基线11条相对链接保持不变。生成器默认识别当前项目输出目录，直接产出宽/窄STEP。

从本项目目录执行：
```sh
python Source/StaggeredThickWall/lv_staggered_source/build_light.py
```

CAD：保护区域差分0，16处/半的窗口及对侧壁探针通过，16根径向筋让z8–24的中段截面恢复为单连通；44°/50°名义组装无干涉。前提为两外盘面相距67.4mm、窄半先绕X180°再绕Z旋转。不是实物装配或强度合格证明。

名义孔径55mm，整件Ø54.9mm通孔体无碰撞；筒径81.7/81.3mm，定位键局部R43.7需纸芯对应缺口；主筋间轴向包络60.2mm。纸芯实际尺寸未测，不能保证任意耗材挂载。

本次未做FEA或实物强度测试；新增径向筋只解决内外筒连接，不承诺满卷、疲劳或AMS动态载荷。检查数据在当前Models目录，源码可调整尺寸后再验证。

[模块化料盘项目主页](../index.html)
