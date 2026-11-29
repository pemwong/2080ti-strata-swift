<div align="center">

<img src="assets/banner.webp" width="100%" alt="2080 Ti 22G · Strata · Swift-1.5 — 解码 61 tok/s 实测" />

# 2080 Ti 22G × Strata × Swift-1.5

**在魔改 22GB 显存的 RTX 2080 Ti 上，用 Strata 引擎跑 Swift-1.5（Qwen3.8-Flash-Next GSQ-RCO / IQ3_S）的实测、调优与防踩坑手册**

[English](README.md) · **简体中文**

![Platform](https://img.shields.io/badge/platform-Windows%2011%20x64-0078D4?logo=windows&logoColor=white)
![GPU](https://img.shields.io/badge/GPU-RTX%202080%20Ti%20%C2%B7%2022GB-76B90E?logo=nvidia&logoColor=white)
![Engine](https://img.shields.io/badge/Strata-0.2.23%20%2F%20engine%200.1.70-6E56CF)
![Model](https://img.shields.io/badge/Model-Swift--1.5%20IQ3__S-orange?logo=huggingface&logoColor=white)
![Ctx](https://img.shields.io/badge/context-128K-2ea44f)
![License](https://img.shields.io/badge/license-MIT-blue)

</div>

> 本仓库整理 **2026 年 11 月（截至 11-29）** 在 2080 Ti 22G 上、用 Strata 跑 Swift-1.5 的**真实 A/B 实测数据**、调优结论、复现脚本与踩坑对策，供同好获得启发并复现。
> 数据为**单台机器、单版本**结果，跨硬件/版本不可直接外推；所有结论标注样本数与适用边界。
>
> ⚠️ **本仓库是「带数字的经验账本」，不是可外推的基准**——头条增益含未拆分的混合效应。读任何结论前，先看 [07 局限性与证据边界](docs/zh/07-局限性与证据边界.md)。

---

## 目录 / Contents

- [这是什么](#这是什么)
- [环境与版本](#环境与版本)
- [核心结论一览](#核心结论一览)
- [快速上手](#快速上手)
- [数据与脚本](#数据与脚本)
- [文档导航](#文档导航)
- [本仓库如何生成](#本仓库如何生成)
- [免责声明](#免责声明)
- [参考来源](#参考来源)

---

## 这是什么

**Swift-1.5** 是 Qwen3.8-Flash-Next 的一个 GSQ-RCO 衍生 GGUF 量化版（多分片、多模态，主打「思考 token 更少 + 约 1.8x 提速」）。**Strata** 是一个开源本地推理引擎，擅长把超大 MoE 模型在「显存 + 内存 + CPU + SSD」四层里跑起来。

本仓库回答一个很具体的问题：**一张消费级、改到 22GB 显存的老卡，怎么把这套组合调到能干活，以及路上有哪些坑。** 它不是教程复读，是**带数字的实测账本**。

---

## 环境与版本

| 项 | 值 |
|---|---|
| GPU | NVIDIA **RTX 2080 Ti**，显存**魔改 22 GB**（11×1GB→2GB GDDR6 颗粒 + 电阻 strap 改造） |
| 系统 | Windows 11 x64 |
| 内存 | 64 GB（专家 arena 实测在 54–58 GiB 空闲下成功锁到 4640 MiB） |
| CUDA | 13.0；引擎编译 archs `sm_75 / 86 / 89 / 120`（本机走 **sm_75**） |
| Strata | app / Terminal **0.2.23**，engine **0.1.70** |
| 模型 | Swift-1.5 Qwen3.8-Flash-Next **GSQ-RCO**，量化 **IQ3_S**，GGUF 2 分片，**多模态** |
| 上下文 | `--max-context 131072`（128K） |
| KV | `--kv int8`，`--kv-resident 32768` |
| 引擎端口 | `8080`，OpenAI 兼容 `/v1` |

> 完整可跑配置见 [`config/strata-swift-iq3_s.example.json`](config/strata-swift-iq3_s.example.json)（已脱敏，路径为占位符）。

---

## 核心结论一览

### ① 唯一被采用的调优：`STRATA_ROUTE_TAIL_SKIP=7`

同机器、同引擎、同 prompt 下，把「路由尾部跳过」开回 7：

| 场景 | 关（默认 0.2.17+） | 开（`=7`） | 变化 | n |
|---|---:|---:|---:|---:|
| decode 中位（chat/code/tool 三探针） | **50.5** tok/s | **59.6** tok/s（区间 58.6–62.8） | **+18%**（对中位）/ +24%（对最高单次） | 关 1 / 开 4 |
| ~9K token 长文探针 | 41.8 tok/s | 61.0 tok/s | +46% | 各 1 |

引擎日志实证：`route tail skip: 28254 missed experts skipped`。

> 📐 **证据边界**：基线 50.5 是 **n=1** 且该次 **arena 锁定状态未记录**（CSV 无 `arena` 列）；tail7 的 4 个同配置样本中位 **59.55**、区间 58.6–62.8。故 +18~24% 是「tail skip 提速」与「锁内存 vs 回退 resident」的**混合效应、无法拆分**，待 arena 锁定下交错各 ≥3 次复测给单一口径。旧版头条下限 **61.1 在仓库数据中查无出处，已废弃**。详见 [07 局限性与证据边界](docs/zh/07-局限性与证据边界.md)。
> ⚠️ 该开关 0.2.17 起默认从「开」变「关」，且**会改变输出文本**——跨版本比性能/质量必须把它钉死成同一值。

### ② 被否决的参数（本机更慢，别抄）

| 参数 | decode 中位 | 结论 |
|---|---:|---|
| `--suffix-draft 64` | 57.6 | 草稿接受率 6/8 仍慢——专家流才是瓶颈，**否决** |
| `--conversation-cache-mib 4096` | 55.6 | 翻倍缓存无增益，**否决** |
| `--spec-min-p 0.80` | 54.7 | 提高起草门槛反掉速，**否决** |
| `--kv q4_0` | 54.6 | 且长文 TTFT **7.2 → 10.3 s** 明显变差，**否决** |
| `STRATA_DOT_X4=0`（关） | 54.5 | 关掉亏 10~13%——这把「白捡刀」**保持默认开** |
| `STRATA_SM75_PERF=0`（关） | 54.5 / 60.07 | 两轮**互相打架**（关 54.5 vs 复测 60.07，差 10%），方向不稳，按尺子判为**未验证**；保持引擎默认开 |

### ③ 多轮 KV 复用：长资料第 2 轮起 TTFT 暴跌 ~88%

`--conversation-cache-min-tokens` 默认 1024 下，~4K token 长资料的逐轮首字延迟：

| 轮次 | 第 1 轮 | 第 2 轮 | 第 3 轮 | 第 4 轮 |
|---|---:|---:|---:|---:|
| TTFT (s) | **3.26** | **0.39** | 0.38 | 0.47 |

把阈值降到 `192` 后，卡在 192–1024 的中短请求第 2 轮 TTFT **0.33 → 0.15 s**（引擎日志 `prompt 280 tokens = 275 reused + 5 read`）。→ **已采用**。

### ④ 「采样税」是假信号：别为速度去改采样温度

交错 9+9 样本复测中位：temp 0 **57.24** / temp 0.8 **56.42**（−1.4%＝噪声带内）。引擎日志坐实**采样请求照样跑 MTP 投机解码**。→ 未见显著采样税。**⚠️ 边界**：9+9 逐样本原始表**未入库**；而仓库唯一的采样对照（supplement F1 temp0 58.65 vs F3 temp0.8 52.22）显示 **−11.0%**，方向相反——故本结论**降级为「未测出显著差异、单样本曾现 −11%、需更多样本」**，不作定论。详见 [07 §3.3](docs/zh/07-局限性与证据边界.md)。

> 📐 **判优纪律**：跨重启的单样本只认 ≥10% 的差；3%–10% 一律要**同引擎、交错、≥6 样本/组**复测。本仓库多条「否决」都靠这条抓出来是噪声。

---

## 快速上手

```bash
# 1) 装 Strata（Win/Linux/macOS 安装包，首次启动按显卡下引擎）
#    https://github.com/Niko1221/Strata  ·  https://www.stratat.com

# 2) 下 Swift-1.5 IQ3_S（GGUF 多分片，放同一目录，加载分片 1，引擎自动找分片 2）
hf download <swift-iq3_s-repo> --local-dir ./models/swift-IQ3_S

# 3) 用本仓库示例配置（改路径、改显卡号），起引擎
#    关键 env：STRATA_ROUTE_TAIL_SKIP=7   （本仓库实测 +21%）
strata --config ./config/strata-swift-iq3_s.example.json   # 路径改成你自己的

# 4) 连 OpenAI 兼容接口
curl http://127.0.0.1:8080/v1/models
```

> 完整参数逐条说明见 [`docs/zh/03-调优参数.md`](docs/zh/03-调优参数.md)。

---

## 数据与脚本

| 文件 | 说明 |
|---|---|
| [`data/ab-results.csv`](data/ab-results.csv) | 13 轮 A/B 全量（基线 / tail7 / 各否决项） |
| [`data/ab-results-supplement.csv`](data/ab-results-supplement.csv) | 4 轮补测（多轮缓存 / 采样 / coupled-draft） |
| [`data/charts/`](data/charts/) | decode tok/s 对比图、逐轮 TTFT 曲线 |
| [`scripts/sweep.py`](scripts/sweep.py) | 复现驱动：派生配置→起引擎→流式探针→杀树→等内存回血→写 CSV（含端口占用 preflight 防测错进程） |
| [`config/strata-swift-iq3_s.example.json`](config/strata-swift-iq3_s.example.json) | 脱敏示例配置（路径占位、无 key） |
| [`variants.json`](variants.json) | `sweep.py` 变体定义——⚠️ 仅覆盖 13 行中的 7 行、命名部分不一致（见 [07 §3.7](docs/zh/07-局限性与证据边界.md)） |
| [`design-demos/`](design-demos/) | 云端 agent README 模板 + 设计三方向门留痕 |
| [`CHANGELOG.md`](CHANGELOG.md) | 结论/修订的批次记录（账本可追） |

运行复现：

```bash
export STRATA_CONFIG=./config/strata-swift-iq3_s.json   # 你的真实配置（勿提交）
export STRATA_SERVER=/path/to/strata/serve/server.py
export STRATA_ENGINE_PY=/path/to/.venv/bin/python
export SWEEP_OUTDIR=./data
python scripts/sweep.py --variants ./variants.json --rounds 3
```

### 图表

**Decode 吞吐 A/B**（绿=采用，橙=否决，灰=基线）

![Decode throughput A/B](data/charts/decode-tok-s.svg)

**多轮 KV 复用：逐轮 TTFT 暴跌**（默认 1024 档；右侧为中短请求降到 192 的效果）

![Multi-turn TTFT](data/charts/ttft-multiturn.svg)

---

## 文档导航

| 中文 | English |
|---|---|
| [01 快速上手](docs/zh/01-快速上手.md) | [01 Quickstart](docs/en/01-quickstart.md) |
| [02 测试方法论](docs/zh/02-测试方法论.md) | [02 Benchmark Methodology](docs/en/02-benchmark-methodology.md) |
| [03 调优参数](docs/zh/03-调优参数.md) | [03 Tuning Parameters](docs/en/03-tuning-parameters.md) |
| [04 防踩坑手册](docs/zh/04-防踩坑手册.md) | [04 Pitfalls](docs/en/04-pitfalls.md) |
| [05 软硬件环境](docs/zh/05-软硬件环境.md) | [05 HW/SW Environment](docs/en/05-hw-sw-environment.md) |
| [06 云端 agent 协作实例](docs/zh/06-云端agent协作实例.md) | [06 Cloud Agent Collaboration](docs/en/06-cloud-agent-collab.md) |
| [07 局限性与证据边界](docs/zh/07-局限性与证据边界.md) | [07 Limitations & Evidence](docs/en/07-limitations-and-evidence.md) |

---

## 本仓库如何生成

**本仓库的全部产物，都由本仓库所测量的这套栈本身端到端自主产出** —— 2080 Ti 22G + Strata + Swift-1.5 IQ3_S，运行在 **DSH** agent harness 里。产物包括：中英两份 README、中英各 6 篇文档、两张 SVG 图表、两份 CSV、复现脚本 `sweep.py`、banner 装饰图、README 模板。主会话以本机 IQ3_S 当 **agent 大脑**做多步编排（读写文件 / 调工具 / 产文档，见 [05 §6](docs/zh/05-软硬件环境.md)）；可外发的子任务路由到**云端 agent**（README 模板来自一次 `doubao/auto` 外包运行，见 [06](docs/zh/06-云端agent协作实例.md)）；banner 由生图模型生成。这是一份**自举记录**：一台本地、零额外调用成本的大模型大脑，端到端产出一个完整开源仓库。**人工角色**＝定方向、验收、脱敏与事实复核（凡涉事实 / 对外发布的内容由人来核，见 [06 §4](docs/zh/06-云端agent协作实例.md)）。

---

## 免责声明

- 全部性能数字来自**单台 2080 Ti 22G / 单版本 Strata**，不构成跨硬件、跨版本基线；他人复现请以本地实测为准。
- 「魔改 22GB 显存」涉及硬件改装，风险自负；本仓库只记录软件层调优，不涉及改卡指导。
- 配置示例**不含**任何密钥；`mcp_servers` 等字段若含 token，发布前务必删除。仓库 `.gitignore` 已屏蔽 `*.env`、`config/*.local.json`。
- 上游模型/引擎的许可与更新以 [Niko1221/Strata](https://github.com/Niko1221/Strata)、模型发布方（Hugging Face）的官方为准。

## 参考来源

- Strata 官网与文档 — https://www.stratat.com ／ https://github.com/Niko1221/Strata
- Swift-1.5 Qwen3.8-Flash-Next GSQ-RCO GGUF（量化档位与分片说明）— https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF
- Strata 部署 Qwen3.8-Flash-Next 教程与踩坑（知乎）— https://zhuanlan.zhihu.com/p/2092162301562458403
- Strata 本地部署教程与 QA（IT香蕉）— https://itbanana.com/blog/tech/strata-local-llm-deployment
- Strata 项目解读（博客园）— https://www.cnblogs.com/zhangmingcheng/p/23453475

---

<div align="center">

**如果这份账本帮你少踩坑，给个 ⭐ 就是最大的鼓励。**

MIT License · 2026

</div>
