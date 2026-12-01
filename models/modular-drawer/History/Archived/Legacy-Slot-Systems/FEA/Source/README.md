# 复算方法
用本机 cad-surface-mesher 的 .venv 和 structural-solver。临时输出不要写入本目录。

```sh
F="$HOME/projects/cad-surface-mesher"
export PYTHONPATH="$F/.agents/skills/structural-solver/scripts"
export DRAWER_FEA_OUT="$(mktemp -d)"
# 历史脚本位于 Legacy-Slot-Systems/FEA/Source；默认读取同一归档下的 STEP，可用 DRAWER_STEP_DIR 指定其他 STEP。
"$F/.venv/bin/python" run.py key .36 --fields
"$F/.venv/bin/python" run.py keeper .24 --fields
"$F/.venv/bin/python" run.py panel 2.4 --fields
"$F/.venv/bin/python" run.py paddle .34 --fields
"$F/.venv/bin/python" run.py drawer 2.8 --fields
"$F/.venv/bin/python" run.py rear 1.8 rear-after --fields
"$F/.venv/bin/python" render.py
```

结果同时给出了较粗网格尺寸：键 0.6、止退片 0.38、侧板 3.4、拨片 0.52、抽屉 3.8、后板 2.2 mm。后板旧版用削平前的相同文件名，将该目录设为 DRAWER_STEP_DIR，运行 `run.py rear 1.8 rear-before`。STEP 的 SHA 在结果 JSON 内。tipping.py 在 FreeCAD Python 中运行：输入闭合总成 STEP 和输出 JSON 路径。这里只做静力弹性筛查；打印材料和工艺未标定。
