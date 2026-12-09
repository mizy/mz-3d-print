# mz-3d-print 校验器与打印基线收口报告

- 仓库：`/Users/mizy/projects/mz-3d-print`
- 日期：2026-12-08（UTC）
- HEAD：`38d79d3 fix(spool): connect LV hub tubes with radial ribs`（与开工基线一致，全程未 commit / push / 触发部署）
- 运行时：Node `v26.13.0`（CI 为 Node 20，脚本只使用 `node:fs` / `node:path` / `node:test` 等稳定 API）

## 1. 改动摘要（`git diff --stat`）

```
 .github/workflows/deploy.yml |  8 ++++++++
 README.md                    | 14 +++++++++++---
 index.html                   | 22 +++++++++++-----------
 models.json                  | 32 ++++++++++++++++----------------
 tools/build-site.mjs         | 43 ++++++++++++++++++++++++++++++++++++-------
 5 files changed, 82 insertions(+), 37 deletions(-)
```

新增（未跟踪）：

```
?? docs/PRINT-BASELINE.md        打印基线汇总，全部数值标注仓库内来源
?? tools/validate-models.mjs     元数据校验器（导出 validateModels / formatValidation，CLI 退出码 0/1/2）
?? tools/validate-models.test.mjs 校验器自测（node:test，7 个用例，fixture 建在 os.tmpdir）
```

`index.html` / `models.json` 的 diff 只是体积数值与生成顺序变化，字段形状未变；`models.json` 共 15 条、512 个 files，`bytes` 合计 `313903752 B`（= 299.4 MiB，与页面标注一致）。

## 2. 验收项与真实命令 / 退出码

| # | 验收项 | 命令 | 退出码 | 结果 |
|---|---|---|---|---|
| 1 | 校验器 | `node tools/validate-models.mjs` | **0** | `✓ 15 个模型全部通过` |
| 1b | 校验器 JSON | `node tools/validate-models.mjs --json` | **0** | `ok:true, checked:15, errors:[], warnings:[]` |
| 2 | 自测（第 1 次） | `node --test tools/validate-models.test.mjs` | **0** | 7 tests / 7 pass / 0 fail，167.7 ms |
| 2b | 自测（第 2 次） | `node --test tools/validate-models.test.mjs` | **0** | 7 tests / 7 pass / 0 fail，154.3 ms；两次仅 duration 不同 |
| 3 | 站点构建 | `node tools/build-site.mjs` | **0** | `✓ 15 个模型全部通过`；`index.html 已生成：15 个模型，共 299.4 MB` |
| 3b | 构建幂等 | 构建前后 `shasum -a 256` | — | 前后完全一致：`index.html 6e3b8e09…b091`、`models.json de7a68b9…f76a3` |
| 3c | 站点自检 | `node tools/check-site.mjs` | **0** | `site check passed` |
| 4 | 坏条目拦截 | 临时删除 `models/deepfish-figure/MODEL.json` 的 `title` 后 `node tools/build-site.mjs` | **1** | stderr：`模型元数据校验失败：` / `✗ idea-010: title -> 必填字段缺失`；两个产物 sha256 与失败前一致（未落盘） |
| 4b | 还原完整性 | 脚本内 `finally` 从备份还原 + `shasum` | — | `RESTORED=true`，MODEL.json sha256 恢复为 `7527250b…abe744`（与原始一致），复跑校验退出码 **0**，`git status` 无新增改动 |
| 5 | 基线文档来源路径 | 提取 `docs/PRINT-BASELINE.md` 反引号中的路径型引用并 `existsSync` | — | 21/21 存在，0 缺失（另 1 个裸 token `MODEL.json`、`top_z`、`tree(auto)`、公式等按设计跳过） |
| 6 | 交付物 | `outputs/closeout-report.md` | — | **本文件**（verify 唯一未通过项，已补齐） |
| 7 | CI 接入 | 读 `.github/workflows/deploy.yml` | — | 第 32–39 行：`Test validator`(32) → `Validate model metadata`(35) → `Check site`(38)，全部位于 `Stage public files`(41) / `configure-pages`(55) / `upload-pages-artifact`(57) / `deploy-pages`(62) 之前，无 `continue-on-error` |
| 8 | 未提交 / 未部署 | `git status -sb`、`git log --oneline`、`gh run list` | — | `main...origin/main` 无 ahead/behind；HEAD 仍为 `38d79d3`；最新 workflow 运行仍为 2026-12-08T06:55:30Z 的 `48006252237`（历史 push），本次无新运行 |

`typecheck` / `lint` 不可运行：仓库无 `package.json`、`tsconfig*.json`、eslint 配置，属既有仓库形态；构建以 `node tools/build-site.mjs`（退出码 0）、测试以 `node --test`（退出码 0）代偿。

## 3. 修复项（本次 fix 节点）

| 失败项 | 修复 | 复跑证据 |
|---|---|---|
| verify 第 6 项：`outputs/closeout-report.md` 不存在（`outputs/` 目录也不存在） | 新建 `outputs/closeout-report.md`，写入 8 项验收的真实命令 / 退出码、diff 摘要、坏条目拦截与还原证据、CI 接入位置、剩余风险 | 本文件存在且非空；文中每条命令的退出码均为本次实际复跑所得（见第 2 节） |

未放宽任何校验规则、未删除任何模型或资产、未 commit / push、未触发部署。坏条目测试对 `MODEL.json` 的临时改动已在同一脚本的 `finally` 中还原，并以 sha256 + `git status` 双重确认无残留。

## 4. 剩余风险（不阻塞收口，来自 review 的 SHOULD FIX / NIT）

1. **CI 不跑 build-site，索引漂移可能漏拦**：CI 只校验已提交的 `models.json` / `index.html`，若既有模型目录新增文件但未重建索引，或 `index.html` 与 `models.json` 不同步，当前流程不会报错。新增目录 / 字段 / 尺寸漂移可被拦。建议后续在 Validate 后追加 `node tools/build-site.mjs && git diff --exit-code -- models.json index.html`，或让 `check-site` 比对卡片 id / bytes。
2. **`MODEL.json` 缺 `id` 不报错**：`tools/validate-models.mjs` 仅在该字段存在时与目录名比对，与 README「MODEL.json 含 id」的声明不完全一致。建议强制 `meta.id` 存在且等于目录 id（会改变数据契约，需单独评估存量数据是否全部带 id）。
3. **LFS 文件的 `url` 语义**（NIT）：`models.json` 中 LFS 文件 `size` 为真实内容大小，`url` 仍是 `models/` 相对路径，Pages 产物内该路径实际是 LFS 指针文件；README 已有 LFS 指向 `media.githubusercontent.com` 的说明，可进一步在字段层面注明。
4. **自测边界**（NIT）：自测未覆盖「build-site 失败前不落盘」与 `downloads` / `gallery` 归属规则；这两点本次已由实跑证据补足（删除 title 后退出码 1 且两产物 sha256 未变），可作为可选集成用例后续补充。
