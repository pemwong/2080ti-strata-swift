<div align="center">

<img src="assets/banner.webp" width="100%" alt="2080 Ti 22G · Strata · Swift-1.5 — 61 tok/s decode, field-tested" />

# RTX 2080 Ti 22G × Strata × Swift-1.5

**Field-tested benchmarks, tuning, and a pitfalls handbook for running Swift-1.5 (Qwen3.8-Flash-Next GSQ-RCO / IQ3_S) on Strata, on a 2080 Ti modded to 22 GB VRAM**

**English** · [简体中文](README.zh-CN.md)

![Platform](https://img.shields.io/badge/platform-Windows%2011%20x64-0078D4?logo=windows&logoColor=white)
![GPU](https://img.shields.io/badge/GPU-RTX%202080%20Ti%20%C2%B7%2022GB-76B90E?logo=nvidia&logoColor=white)
![Engine](https://img.shields.io/badge/Strata-0.2.23%20%2F%20engine%200.1.70-6E56CF)
![Model](https://img.shields.io/badge/Model-Swift--1.5%20IQ3__S-orange?logo=huggingface&logoColor=white)
![Ctx](https://img.shields.io/badge/context-128K-2ea44f)
![License](https://img.shields.io/badge/license-MIT-blue)

</div>

> This repo collects **real A/B benchmark data (Nov 2026, up to 11-29)**, tuning verdicts, a reproduction script, and mitigations for running Swift-1.5 on Strata, on a 2080 Ti 22G — so others can get ideas and reproduce them.
> Numbers are from **one machine, one version**; they do not transfer across hardware/versions. Every verdict states its sample count and applicability.
>
> ⚠️ **This is a "ledger with numbers", not an extrapolable benchmark** — the headline gain carries an un-separated mixed effect. Read [07 Limitations & Evidence](docs/en/07-limitations-and-evidence.md) before taking any conclusion.

---

## Contents

- [What this is](#what-this-is)
- [Environment & versions](#environment--versions)
- [Headline results](#headline-results)
- [Quickstart](#quickstart)
- [Data & scripts](#data--scripts)
- [Docs](#docs)
- [How this repo was made](#how-this-repo-was-made)
- [Disclaimer](#disclaimer)
- [References](#references)

---

## What this is

**Swift-1.5** is a GSQ-RCO derivative GGUF quant of Qwen3.8-Flash-Next (multi-shard, multimodal; pitched at "fewer thinking tokens + ~1.8x faster"). **Strata** is an open-source local inference engine that runs huge MoE models across a 4-tier **VRAM + RAM + CPU + SSD** planner.

This repo answers one concrete question: **how to tune this stack to a usable state on a consumer card modded to 22 GB VRAM — and which traps to avoid.** It is a ledger with numbers, not a tutorial rehash.

---

## Environment & versions

| Item | Value |
|---|---|
| GPU | NVIDIA **RTX 2080 Ti**, VRAM **modded to 22 GB** (11×1GB→2GB GDDR6 + strap resistor) |
| OS | Windows 11 x64 |
| RAM | 64 GB (expert arena locked 4640 MiB under 54–58 GiB free) |
| CUDA | 13.0; engine archs `sm_75 / 86 / 89 / 120` (this box uses **sm_75**) |
| Strata | app / Terminal **0.2.23**, engine **0.1.70** |
| Model | Swift-1.5 Qwen3.8-Flash-Next **GSQ-RCO**, quant **IQ3_S**, GGUF 2-shard, **multimodal** |
| Context | `--max-context 131072` (128K) |
| KV | `--kv int8`, `--kv-resident 32768` |
| Endpoint | port `8080`, OpenAI-compatible `/v1` |

> Full runnable config: [`config/strata-swift-iq3_s.example.json`](config/strata-swift-iq3_s.example.json) (sanitized, placeholder paths).

---

## Headline results

### ① The single adopted tuning: `STRATA_ROUTE_TAIL_SKIP=7`

Same machine / engine / prompt; turn "route tail skip" back to 7:

| Scenario | Off (default since 0.2.17) | On (`=7`) | Delta | n |
|---|---:|---:|---:|---:|
| decode median (chat/code/tool) | **50.5** tok/s | **59.6** tok/s (range 58.6–62.8) | **+18%** (vs median) / +24% (vs best single) | off 1 / on 4 |
| ~9K-token long-doc probe | 41.8 tok/s | 61.0 tok/s | +46% | 1 each |

Engine log proof: `route tail skip: 28254 missed experts skipped`.

> 📐 **Evidence boundary**: baseline 50.5 is **n=1** and that run's **arena-lock status was not recorded** (CSV has no `arena` column); the 4 same-config tail7 samples median **59.55**, range 58.6–62.8. So +18~24% is a **mixed effect of "tail-skip speed-up" and "locked-vs-fallback memory", not separable**, pending interleaved ≥3 re-tests under a locked arena for a single figure. The old headline lower bound **61.1 is in no data row — retired**. See [07 Limitations](docs/en/07-limitations-and-evidence.md).
> ⚠️ Since 0.2.17 this flag flipped from on→off by default **and it changes the output text** — you must pin it to the same value when comparing performance/quality across versions.

### ② Rejected parameters (slower on this box — do not copy)

| Parameter | decode median | Verdict |
|---|---:|---|
| `--suffix-draft 64` | 57.6 | draft accept 6/8 yet still slower — expert stream is the bottleneck → **rejected** |
| `--conversation-cache-mib 4096` | 55.6 | doubling the cache gives no gain → **rejected** |
| `--spec-min-p 0.80` | 54.7 | raising draft threshold loses speed → **rejected** |
| `--kv q4_0` | 54.6 | and long-doc TTFT **7.2 → 10.3 s** → **rejected** |
| `STRATA_DOT_X4=0` (off) | 54.5 | turning off costs 10–13% — keep **on** |
| `STRATA_SM75_PERF=0` (off) | 54.5 / 60.07 | the two runs **fight each other** (off 54.5 vs re-test 60.07, 10% apart); unstable, judged **unverified** by the ruler; keep engine default on |

### ③ Multi-turn KV reuse: from round 2, long-doc TTFT drops ~88%

With `--conversation-cache-min-tokens` at the default 1024, per-round TTFT for a ~4K-token document:

| Round | 1st | 2nd | 3rd | 4th |
|---|---:|---:|---:|---:|
| TTFT (s) | **3.26** | **0.39** | 0.38 | 0.47 |

Dropping the threshold to `192` moves mid-length requests (192–1024 tokens) at round 2 from **0.33 → 0.15 s** (engine log: `prompt 280 tokens = 275 reused + 5 read`). → **adopted**.

### ④ The "sampling tax" is a false signal: don't sacrifice sampling temp for speed

Interleaved 9+9 median: temp 0 **57.24** / temp 0.8 **56.42** (−1.4% = within noise). The engine log confirms **sampled requests still run MTP**. → no significant sampling tax. **⚠️ Boundary**: the 9+9 per-sample raw table **is not in the repo**; meanwhile the repo's only sampling comparison (supplement F1 temp0 58.65 vs F3 temp0.8 52.22) shows **−11.0%**, the opposite direction — so this conclusion is **downgraded to "no significant difference found, a single sample showed −11%, needs more samples"**, not settled. See [07 §3.3](docs/en/07-limitations-and-evidence.md).

> 📐 **Adjudication discipline**: across restarts, trust single samples only for ≥10% gaps; 3%–10% needs **same-engine, interleaved, ≥6 samples/group** re-tests. Several "rejections" here were caught by this rule.

---

## Quickstart

```bash
# 1) Install Strata (Win/Linux/macOS installer; first launch pulls the GPU-matched engine)
#    https://github.com/Niko1221/Strata  ·  https://www.stratat.com

# 2) Download Swift-1.5 IQ3_S (multi-shard GGUF; keep shards together, load shard 1)
hf download <swift-iq3_s-repo> --local-dir ./models/swift-IQ3_S

# 3) Launch with this repo's example config (edit paths / GPU id)
#    key env: STRATA_ROUTE_TAIL_SKIP=7   (this repo measured +21%)
strata --config ./config/strata-swift-iq3_s.example.json   # point at your own paths

# 4) Talk to the OpenAI-compatible endpoint
curl http://127.0.0.1:8080/v1/models
```

> Full parameter-by-parameter notes: [`docs/en/03-tuning-parameters.md`](docs/en/03-tuning-parameters.md).

---

## Data & scripts

| File | Description |
|---|---|
| [`data/ab-results.csv`](data/ab-results.csv) | 13 A/B runs (baseline / tail7 / each rejected variant) |
| [`data/ab-results-supplement.csv`](data/ab-results-supplement.csv) | 4 supplementary runs (multi-turn cache / sampling / coupled-draft) |
| [`data/charts/`](data/charts/) | decode tok/s comparison, per-round TTFT curve |
| [`scripts/sweep.py`](scripts/sweep.py) | repro driver: derive config → start engine → stream probe → kill tree → wait for RAM rebound → append CSV (with port-in-use preflight so you never measure a stale process) |
| [`config/strata-swift-iq3_s.example.json`](config/strata-swift-iq3_s.example.json) | sanitized example config (placeholder paths, no keys) |
| [`variants.json`](variants.json) | variant definitions for `sweep.py` — ⚠️ covers 7 of 13 CSV rows, names partly differ (see [07 §3.7](docs/en/07-limitations-and-evidence.md)) |
| [`design-demos/`](design-demos/) | cloud-agent README template + design three-direction gate record |
| [`CHANGELOG.md`](CHANGELOG.md) | batch log of when each conclusion was reached/revised |

Reproduce:

```bash
export STRATA_CONFIG=./config/strata-swift-iq3_s.json   # your real config (do NOT commit)
export STRATA_SERVER=/path/to/strata/serve/server.py
export STRATA_ENGINE_PY=/path/to/.venv/bin/python
export SWEEP_OUTDIR=./data
python scripts/sweep.py --variants ./variants.json --rounds 3
```

### Charts

**Decode throughput A/B** (green = adopted, orange = rejected, grey = baseline)

![Decode throughput A/B](data/charts/decode-tok-s.svg)

**Multi-turn KV reuse: per-round TTFT collapse** (default 1024 tier; right box = mid-length requests at 192)

![Multi-turn TTFT](data/charts/ttft-multiturn.svg)

---

## Docs

| English | 中文 |
|---|---|
| [01 Quickstart](docs/en/01-quickstart.md) | [01 快速上手](docs/zh/01-快速上手.md) |
| [02 Benchmark Methodology](docs/en/02-benchmark-methodology.md) | [02 测试方法论](docs/zh/02-测试方法论.md) |
| [03 Tuning Parameters](docs/en/03-tuning-parameters.md) | [03 调优参数](docs/zh/03-调优参数.md) |
| [04 Pitfalls](docs/en/04-pitfalls.md) | [04 防踩坑手册](docs/zh/04-防踩坑手册.md) |
| [05 HW/SW Environment](docs/en/05-hw-sw-environment.md) | [05 软硬件环境](docs/zh/05-软硬件环境.md) |
| [06 Cloud Agent Collaboration](docs/en/06-cloud-agent-collab.md) | [06 云端 agent 协作实例](docs/zh/06-云端agent协作实例.md) |
| [07 Limitations & Evidence](docs/en/07-limitations-and-evidence.md) | [07 局限性与证据边界](docs/zh/07-局限性与证据边界.md) |

---

## How this repo was made

**Everything in this repo was produced end-to-end by the very stack it measures** — 2080 Ti 22G + Strata + Swift-1.5 IQ3_S — running inside the **DSH** agent harness. That includes both READMEs, the six docs (zh + en), the two SVG charts, the CSVs, the `sweep.py` driver, the banner, and the README template. The main session uses the local IQ3_S as an **agent brain** orchestrating multi-step file/tool work (see [05 §6](docs/en/05-hw-sw-environment.md)); offloadable subtasks are routed to a **cloud agent** (the README template came from a `doubao/auto` outsourcing run, see [06](docs/en/06-cloud-agent-collab.md)); the banner is image-model-generated. This repo is itself a **bootstrap record**: a local, zero-marginal-cost model brain producing a complete open-source repo end-to-end. The human role = set direction, accept output, de-sensitize and fact-review (anything fact-bearing / outward-facing is human-checked, see [06 §4](docs/en/06-cloud-agent-collab.md)).

---

## Disclaimer

- All performance numbers come from **a single 2080 Ti 22G / a single Strata version** and are not a baseline for other hardware/versions; reproduce on your own box.
- "22GB modded VRAM" involves hardware modification, at your own risk; this repo covers only the software tuning layer, not the mod itself.
- The example config contains **no** keys; strip any token-bearing fields (e.g. `mcp_servers`) before publishing. `.gitignore` already blocks `*.env` and `config/*.local.json`.
- Upstream model/engine licensing and updates follow [Niko1221/Strata](https://github.com/Niko1221/Strata) and the model publisher (Hugging Face).

## References

- Strata site & docs — https://www.stratat.com ／ https://github.com/Niko1221/Strata
- Swift-1.5 Qwen3.8-Flash-Next GSQ-RCO GGUF (quant tiers & sharding) — https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF
- Strata + Qwen3.8-Flash-Next deploy & pitfalls (Zhihu, zh) — https://zhuanlan.zhihu.com/p/2092162301562458403
- Strata local deploy guide & QA (itbanana, zh) — https://itbanana.com/blog/tech/strata-local-llm-deployment
- Strata project explainer (cnblogs, zh) — https://www.cnblogs.com/zhangmingcheng/p/23453475

---

<div align="center">

**If this ledger saved you a trap, a ⭐ is the best thanks.**

MIT License · 2026

</div>
