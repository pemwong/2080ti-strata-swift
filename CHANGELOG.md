# Changelog

本项目是「带数字的经验账本」。本文件按批次记录**什么时候得出/修订了哪条结论**，让账本可追。

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)；日期为本地实测批次日期。

## [Unreleased] — 2026-11-30（外部互评后改进）

接受一次外部模型静态评估（综合 6.0/10「内容 A 级 / 证据 B− 级」），据其 P0/P1/P2 批评逐条自查改进：

### Added
- `docs/zh/07-局限性与证据边界.md` + `docs/en/07-limitations-and-evidence.md`：主动交底证据等级、已知局限、做不到的项与原因（基线 n=1 / arena 未记录 / 采样税数据打架 / tail_skip 无扫描 / 零质量指标 / 128K 未压测 / 复现链断裂 / 日志未入库 / 上游未联网核实 / 文档矛盾）。
- `data/README.md`：数据字典（列含义 / 单位 / n / 条件）。
- README 顶部「经验账本 ≠ 基准」证据等级声明。

### Changed
- 头条 `STRATA_ROUTE_TAIL_SKIP=7` 增益表述：删除仓库无出处的下限 **61.1**，改用可核对的 **中位 59.6（区间 58.6–62.8）/ n=4 / +18%（对中位）**；补 `n` 列与「arena 状态未记录、+18~24% 是混合效应」证据边界注。
- `STRATA_SM75_PERF` 行：「复测持平＝无增益」自相矛盾 → 改为「两轮 54.5 vs 60.07 互相打架、方向不稳、判为未验证」。
- 「采样税」结论降级：9+9 逐样本未入库，且仓库 F1/F3 显示 −11%，从「无采样税」降为「未测出显著差异、需更多样本」。
- 03 噪声带下限 55.2（无数据出处）→ 实测区间 58.65–62.80（±3.5%）。
- 06 验收数字 131 行 → 实测 174 行 / 8 个二级标题（照抄子 agent 自报当实证之误，已订正）。
- directions-gate 死引用「见 design-demos/ 三张图」→ 改为「选定 banner 在 assets，三方向图未入仓」。

### Security
- `.gitignore` 补 `config/*.json` + `!config/*.example.json`：堵住「复制示例改真实 key 后整文件提交」的密钥入历史缺口。

## 2026-11-29 — 首版账本

- 13 轮 A/B + 4 轮补测 CSV、双语 README/docs(01–06)、复现驱动 `sweep.py`、两张 SVG 图表、脱敏示例配置。
- 采纳 `STRATA_ROUTE_TAIL_SKIP=7` + `--conversation-cache-min-tokens 192`；否决 suffix-draft / conv-cache-mib4096 / spec-min-p0.80 / kv q4_0。
- 云端子 agent（doubao/auto）产出 README 模板，记录入 06；自举声明入 README 与 06。
- 全仓脱敏；banner（方向 C）+ 三方向门 gate 留痕。
- 单 commit `f77f796`（本地 git init，未 push，发布须人工 GO）。
