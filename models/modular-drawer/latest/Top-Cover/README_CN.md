# 通用短槽顶盖

每侧前后各一段 18.4 mm 短槽，对应现有侧板的两段定位榫，槽间保持实面。每格同一件，154.3 × 240 × 4.2 mm。横向模数 154.7 mm，中缝 0.4 mm，各占半块共用侧板。2×2 顶层同一模型打两片。

- 打印 `STEP/Repeating_Short_Slot_Top_Cover.step`，光面贴床、槽朝上。
- 装配：翻面，盖板前缘比骨架前缘靠前 6 mm，先把四段槽从上方套上榫，再向后推到齐平。需要约 3 mm 上抬空间，不能水平从最前端一路插入。
- 末端侧隙每侧名义值 0.10 mm，槽壁限制过推。非过盈锁、非承重隔板，实物松紧待试。
- 双格、三格总装 STEP 只用于审阅。QA 含 192 个落位和短推采样、抽屉与拨片干涉核对，不含切片。

复现：用 FreeCAD Python 执行 `Source/build_top_cover.py <latest目录> <输出目录>`，再执行 `Source/build_top_cover_review.py <latest目录> <含STEP与fit.json的目录> <输出HTML>`。
