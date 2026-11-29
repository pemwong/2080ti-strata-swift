<!--
README 美化模板 · 面向「本地大模型 benchmark / 调优实测」类仓库
渲染目标：GitHub（GitHub-Flavored Markdown + 白名单内联 HTML）。全文不含自定义 CSS / JS / React。
用法：把 {…} 换成你自己的实测值；整段卡片式复制粘贴即可，删掉用不上的段，但保留段的相对顺序。
惯例标记：〔惯例〕= 社区广泛采用且可核实的排版做法；〔建议〕= 针对 benchmark 仓库的取舍经验。
-->

<p align="center">
  <img src="docs/figures/banner.png" alt="banner：{GPU 型号/显存} × {推理引擎} × {模型 + 量化档}" width="880">
</p>

<h1 align="center">{项目名} · {GPU} × {引擎} × {模型} 本机实测</h1>

<p align="center">
<b>{项目名}</b> 在 {单卡型号 / 显存} 上跑 {模型全称 + 量化档} + {推理引擎} 的可复现 A/B 实测、调优结论与踩坑清单，附原始数据、复现脚本与失败样本。
</p>

> 注释：banner 放在所有文字之前，用 `<p align="center">` 包 `<img>` 并给死宽度 880，是为了让 4K 截图不撑破 GitHub 版心、也不触发移动端横向滚动〔惯例〕；紧随其后的一句话定位控制在 120 字内，因为首屏读者只扫两行——「什么卡跑什么模型」和「我能拿走什么」。

---

<p align="center">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/github/license/{owner}/{repo}?style=flat-square&label=license"></a>
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2011%20x64-0078D4?style=flat-square&logo=windows&logoColor=white">
  <img alt="CUDA" src="https://img.shields.io/badge/CUDA-13.0-76B900?style=flat-square&logo=nvidia&logoColor=white">
  <img alt="Quant" src="https://img.shields.io/badge/quant-IQ3__S-orange?style=flat-square">
  <a href="../../actions/workflows/bench.yml"><img alt="bench" src="https://img.shields.io/github/actions/workflow/status/{owner}/{repo}/bench.yml?style=flat-square&label=bench"></a>
</p>

> 注释：badge 一行 5 个、统一 `style=flat-square`，对应读者做决策时真会查的五件事——能不能商用（License）、在我机器上跑不跑得动（Platform / CUDA）、我下哪个档（Quant）、数据是不是还在更新（build）。静态指标用 `img.shields.io/badge/`、动态指标用 `img.shields.io/github/...` 端点，能点回证据就套 `<a>`〔惯例〕；超过 6~8 个徽章会变成噪音并在手机端折行，装饰性徽章（"made with ❤️"）一律不加〔惯例〕。注意 shields 的静态徽章里空格要写成 `%20`、下划线要写成双下划线（`IQ3__S` 才渲染成 `IQ3_S`）。

---

## 目录

- [核心结论速览](#核心结论速览)
- [快速上手](#快速上手)
- [数据与脚本清单](#数据与脚本清单)
- [文档导航](#文档导航)
- [复现与图表](#复现与图表)
- [参考来源](#参考来源)
- [免责声明与许可](#免责声明与许可)

> 注释：TOC 只列 5~7 个一级入口，不铺到三级——benchmark 仓库的读者是来找数字和命令的，目录越短越像索引而不像说明书〔建议〕。锚点按 GitHub 规则生成：全文小写、空格转连字符、标点符号被删、重复标题追加 `-1/-2`，中文标题原样保留，所以标题里别放 `&`（`A & B` 会变成 `#a--b` 双连字符而失效）〔惯例〕。改标题后必须回头改锚点，否则目录是死的。

---

## 核心结论速览

**一句话：** {在这台机器上唯一值得抄的结论，例如：把 `{FLAG}` 钉回 `{值}`，decode 中位从 {X} 提到 {Y} tok/s}。

| 场景 | 基线（默认配置） | 调优后 | 变化 | 样本 |
|---|---:|---:|---:|---|
| 对话 / 代码短请求 decode 中位 | {50.5} tok/s | {61.1} tok/s | **+21%** | n={30} |
| ~9K token 长文档 prefill+decode | {41.8} tok/s | {61.0} tok/s | **+46%** | n={10} |
| 128K 上下文峰值显存 | {18.6} GiB | {19.2} GiB | +3% | n={3} |
| 首 token 延迟（p50 / p95） | {1.9} s / {3.4} s | {1.7} s / {2.9} s | −11% | n={30} |

- **只抄一条就够**：{结论 A：唯一被采纳的参数，写清生效版本边界}。
- **别抄这些**：{结论 B：在这张卡上更慢/更差的参数，直接点名，省别人的时间}。
- **版本陷阱**：{结论 C：某个 flag 在 {版本号} 前后默认值反转，跨版本比性能前必须钉死}。
- **可信区间**：以上数字是 n={样本数}、单机单版本，波动 ±{X}%；跨卡/跨版本请当方向而非绝对值。
- 原始数据：`data/{文件名}.csv`；失败样本：`data/{文件名}.jsonl`。

> 注释：表格放最前面，是因为这类仓库 80% 的访问只读这一屏；列顺序固定为「场景 → 基线 → 调优后 → 变化 → 样本」，最后一列必须有，否则数字不可信〔建议〕。要点 3~5 条、每条一句、动词开头，不写背景故事；把「样本数 / 单机」写进表格与要点里，是 benchmark README 的诚实底线。

---

## 快速上手

前置：{驱动版本} + {CUDA 版本}、{显存下限} GiB、{引擎版本}；模型放 `~/models/`。

```bash
# 1) 拉仓库与复现脚本
git clone https://github.com/{owner}/{repo}.git ~/{repo}
cd ~/{repo}

# 2) 模型落到本地（{分片数} 个 GGUF 分片，放同一目录）
export MODEL_DIR=~/models/{model-name}-{quant}
ls "$MODEL_DIR"   # 期望看到 {model}-00001-of-0000{n}.gguf ...

# 3) 按实测配置起服务（端口 8080，OpenAI 兼容）
export STRATA_ROUTE_TAIL_SKIP=7          # 关键：这条决定 +21%
strata serve --model "$MODEL_DIR" \
  --max-context 131072 --kv int8 --kv-resident 32768 \
  --host 127.0.0.1 --port 8080

# 4) 冒烟测试（期望返回 JSON，含 usage.completion_tokens）
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"{model}","messages":[{"role":"user","content":"用一句话说明什么是 MoE"}],"max_tokens":64}'
```

> 注释：命令块整段可复制、路径统一用 `~` 占位且不写死用户名，是本类仓库最低成本的可用性〔惯例〕；把「决定性能的关键环境变量」放在启动命令之前而不是埋在配置文件里，读者才知道哪一行不能改〔建议〕。每段代码前一句中文说明它验证什么，比代码里堆注释更省眼睛。

---

## 数据与脚本清单

| 路径 | 内容 | 规模 | 生成方式 |
|---|---|---|---|
| `data/{bench}-{date}.csv` | {每次请求的 tok/s、TTFT、显存快照} | {1.2 MB / 2 400 行} | `scripts/run_bench.sh` |
| `data/{failures}.jsonl` | {失败/降级样本，含引擎日志尾} | {86 行} | 同上，`--keep-failures` |
| `scripts/run_bench.sh` | {固定 prompt 集、重复 n 次、输出 CSV} | {1 个脚本} | 手写 |
| `scripts/plot.py` | {读 CSV 出图，写入 `docs/figures/`} | {1 个脚本} | 手写 |
| `config/{engine}.example.json` | {脱敏后的完整启动配置} | {1 个文件} | 从实机配置删路径 |

> 注释：清单用表格而不是段落，四列固定为「路径 → 内容 → 规模 → 从哪来」，因为读者要判断的是「这堆数据值不值得下」和「能不能自己重跑」〔建议〕；示例配置必须脱敏（路径换 `~`、密钥删除），并在表里标明「脱敏」二字，避免有人直接拿去跑出不同结果。

---

## 文档导航

```text
docs/
├── 00-overview.md          # 项目定位与结论索引
├── 01-environment.md       # 硬件/驱动/CUDA/引擎版本快照
├── 02-tuning.md            # 逐参数 A/B 与采纳/否决理由
├── 03-pitfalls.md          # 踩坑与规避（含失败样本）
├── 04-reproduce.md         # 从零复现的完整步骤
└── figures/                # banner、曲线、显存截图
```

- [环境与版本快照](docs/01-environment.md) — 先看这个，确认你和我的差异在哪
- [调优台账](docs/02-tuning.md) — 每个参数的 n、中位数、判定
- [踩坑手册](docs/03-pitfalls.md) — 报错原文 + 处置
- [复现指南](docs/04-reproduce.md) — 一键脚本与手工步骤

> 注释：README 只留结论与入口，长文全部下沉到 `docs/`，并用一段 `text` 代码块画目录树〔惯例〕——代码块保持等宽字形，缩进即层级，比嵌套列表更快看出结构；树下面再给 3~4 条「先看哪个」的引导链接，因为目录树只说明有什么、不说明该读什么。

---

## 复现与图表

1. 对齐版本：按 `docs/01-environment.md` 装驱动/CUDA/引擎，版本不一致就先别比数字。
2. 固定输入：`scripts/run_bench.sh --prompts data/prompts.jsonl --repeat {n}`，同一 prompt 集、同一 `max_tokens`。
3. 采集：每轮记录 decode tok/s、TTFT、峰值显存；剔除首轮预热。
4. 出图：`python scripts/plot.py --in data/{bench}-{date}.csv --out docs/figures/`。
5. 交叉验证：把 `{FLAG}` 关掉重跑一遍，确认差值方向稳定再写进 README。

<p align="center">
  <img src="docs/figures/decode-vs-context.png" alt="decode tok/s 随上下文长度变化：默认配置 vs 钉住 {FLAG}" width="720">
</p>

> 图 1：{decode 吞吐 vs 上下文长度}，{n=30}，误差棒为 p10–p90。

> 注释：复现写成 5 步有序列表，每步一个动作 + 一个可核对产物，读者卡在哪步一目了然〔建议〕；图统一放 `docs/figures/` 用相对路径引用，并给 `alt` 与 `width="720"`——GitHub 会把裸图按原尺寸铺满版心，宽图必须限宽〔惯例〕；图下用一行 caption 写清变量、样本量与误差定义，比把结论塞进图里更耐看。

---

## 参考来源

- GitHub 官方 README 指南：<https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes>
- GitHub 标题锚点（TOC 链接）规则：<https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#section-links>
- Shields.io 徽章生成（静态 / 动态端点）：<https://shields.io/>
- README 范例合集（社区惯例参照）：<https://github.com/matiassingers/awesome-readme>
- 通用 README 骨架模板：<https://github.com/othneildrew/Best-README-Template>
- 引擎 / 模型原始文档：{引擎官方文档 URL}、{模型卡 URL}

> 注释：来源分两类写——「排版惯例出处」放在前面，说明本文的版式不是拍脑袋；「数据出处」放后面，指回引擎文档与模型卡，让读者能自己验证参数含义〔建议〕。链接用尖括号 `<https://…>` 包住，避免尾字符被当成标点吞掉，全部 https。

---

## 免责声明与许可

**范围。** 全部数据来自 **单台机器、单套版本**（{GPU} / {驱动} / {CUDA} / {引擎版本} / {量化档}），采样时间 {YYYY-MM}，样本数见各表。硬件批次、驱动、引擎版本、prompt 集任一变化都可能让结论失效。

**不构成建议。** 本项目不提供性能承诺或调优保证；**他人请以自己机器上的本地实测为准**，把本文的数字当方向假设而非结论。因照抄配置导致的降速、OOM、输出质量下降，作者不承担责任。

**第三方。** 模型权重、推理引擎、驱动归属各自许可方，本仓库不再分发权重，仅记录配置与观测值。

**许可。** 代码与脚本 {MIT}；文档与数据 {CC BY 4.0}。引用请注明仓库与采样日期。完整条款见 [LICENSE](LICENSE)。

> 注释：免责声明放在文末且用小标题分段（范围 / 不构成建议 / 第三方 / 许可），因为它是最后一道防线而不是免责套话：把「单机单版本」和「以本地实测为准」写成可执行的两句话，比一段长免责更有用〔建议〕；许可写清「代码」与「文档/数据」可能是两种协议，GitHub 侧栏才会正确识别 LICENSE〔惯例〕。
