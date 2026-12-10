# Nummi Digitali 古币留出诊断

来源：[Sole 等，Nummi Digitali，PLOS One](https://doi.org/10.1371/journal.pone.0332151)。官网下载 [26078](https://doi.org/10.1371/journal.pone.0332151.s008) 与 [26269](https://doi.org/10.1371/journal.pone.0332151.s009) 两份补件 ZIP，分别保存在 `/tmp/coin-008.zip` 和 `/tmp/coin-009.zip`。脚本验证完整 ZIP 的哈希；不随项目分发古币文件或纹理。

每件取 +Y、−Y 两个正投影。扫描网格的同一个可见三角形给出 Z 和相片衍生的 UV 颜色，两者使用相同像素网格。**输入是对照片纹理的正投影渲染，不是原始实拍照片，也没有新的光照模拟。** 两面是同一件，不能当作四件独立样本。用面内 p01–p99 规格化，评估相对形状，不报告毫米级精度；边缘也属于掩码内，不能把正相关当成刻纹方向或细节已通过。

从 `.agents/skills/image-to-relief` 运行（`.runtime/model` 为既有本机 Depth Anything V2 Small 权重）：

```bash
GEO="$(cat .runtime/geometry-python)"
INFER="$(cat .runtime/inference-python)"
FIXTURE="$(mktemp -d)"
"$GEO" scripts/coin_holdout.py build 26078 /tmp/coin-008.zip "$FIXTURE"
"$GEO" scripts/coin_holdout.py build 26269 /tmp/coin-009.zip "$FIXTURE"
"$INFER" scripts/coin_holdout.py score "$FIXTURE" .runtime/model "$FIXTURE/report.json"
PYTHONPATH=scripts "$GEO" tests/test_coin_holdout.py
```

[参考结果](coin-holdout-v1.json)：同一冻结的通用深度模型在四面均为正相关（0.27–0.77），但只有 26269 的两面相对高度误差胜过恒平对照；26078 的两面都明显输给恒平。恒平值取每面的真值中位数，是恒平方法所能达到的最低绝对误差，并不是可部署模型。此诊断可以发现粗形或高度尺度的问题，不能代替两光向实拍凹槽、真实人物和导出 STL 的验收；未用来训练或更换权重。
