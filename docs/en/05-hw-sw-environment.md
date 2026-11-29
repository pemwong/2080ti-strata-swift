[← back home](../../README.md)

# 05 · HW/SW Environment

The exact machine and software these numbers came from. Read this before judging any verdict — the tuning is tied to this hardware (sm_75), this quant (IQ3_S), and this engine version (0.1.70). Move any of those three and the numbers move.

---

## 1 · Full hardware & software spec

| Item | Value |
|---|---|
| GPU | NVIDIA **RTX 2080 Ti**, VRAM **modded to 22 GB** (11×1 GB → 2 GB GDDR6 chips + strap resistor) |
| GPU arch | **`sm_75`** (Turing) — engine ships `sm_75 / 86 / 89 / 120`, this box uses sm_75 |
| OS | Windows 11 x64 |
| System RAM | 64 GB |
| CUDA | 13.0 |
| Strata app / Terminal | **0.2.23** (clone `v0.2.23-10`) |
| Strata engine | **0.1.70** |
| Model | Swift-1.5 Qwen3.8-Flash-Next **GSQ-RCO**, quant **IQ3_S**, GGUF **2-shard**, **multimodal** |
| Max context | `--max-context 131072` (128K) |
| KV | `--kv int8`, `--kv-resident 32768` |
| Endpoint | port `8080`, OpenAI-compatible `/v1` |
| Expert arena | locks **4640 MiB** when **54–58 GiB** RAM is free |
| VRAM reserve | `--vram-reserve-mib 1500` |

> ⚠️ The 22 GB VRAM is a **hardware mod** (memory reball + strap resistor). It carries real risk (stability, RMA, bricking). This repo covers **only the software tuning layer** — the mod itself is out of scope.

**Memory tiering.** Strata runs the MoE across a 4-tier planner — **VRAM + RAM + CPU + SSD**. On this 22 GB / 64 GB box, active experts and KV sit in VRAM; the bulk of the expert set streams from RAM (the locked arena); cold experts fall to CPU/SSD. The arena lock of 4640 MiB is what keeps the hot expert working set pinned and reachable.

---

## 2 · Quant tiers

The model ships in multiple GGUF quant tiers. Each tier is **2 GGUF shards** — load shard 1 (`-00001-of-00002.gguf`) and the engine finds shard 2 by name. Keep the shards in one folder; do not concatenate.

| Tier | Status on this box | Size/shards | Notes |
|---|---|---|---|
| **IQ3_S** | ✅ **Used** for every benchmark here | 2 shards | The tier all README/doc numbers refer to |
| **IQ2_XS** | 🗑️ Downloaded, then deleted | 2 shards | Tried, not kept — not part of any result |
| **IQ3_XXS** | 📦 Exists upstream (not run here) | 2 shards | Published on the model repo; see source below |
| (other tiers) | 📦 Exist upstream | 2 shards each | The upstream repo ships more quants |

Source for tiers, sharding, and the publisher's headline claims:
<https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF>

> 📐 All tuning/decode numbers in this repo are **IQ3_S on sm_75**. A smaller quant (IQ2_XS, IQ3_XXS) changes memory pressure, expert residency, and text — it is a different baseline, not a faster version of the same line.

---

## 3 · Model traits

| Trait | What it means |
|---|---|
| **GSQ-RCO** | A quantization/derivative scheme targeting the base model at lower size. Upstream pitch vs base: **≈63% fewer thinking tokens, ~1.8× speedup, <1% accuracy loss**. (Publisher's claim — verify on your box; it is not measured in this repo.) |
| **Thinking-token optimization** | The "Swift" line is tuned to emit **fewer reasoning/thinking tokens** before the answer, which is the main source of its speed edge. The driver counts `reasoning_content` separately from `content`, so reasoning output is visible in the probe logs. |
| **Multimodal (vision)** | Reads images via **`strata-vision.exe` + a BF16 mmproj** (`mmproj-Swift-Qwen3.8-Flash-Next-BF16.gguf`). The vision path runs CPU-side (`gpu: false`, `max_tokens: 300`, `threads: 6`) in the example config. |
| **128K context** | `--max-context 131072`. Long-doc prefill is where the `prefill4k` probe and KV/q4 effects show up. |
| **MoE, multi-shard** | Mixture-of-experts, streamed across the 4-tier planner; 2-shard GGUF. The **expert stream is the throughput bottleneck** — the reason drafting tricks like `--suffix-draft` lose end-to-end (see [03](03-tuning-parameters.md)). |

---

## 4 · Speculative decoding: DFlash2 is hard-excluded for swift

> ⚠️ **DFlash2 speculative decoding does not apply to this model.** The engine's own selector excludes it.

The engine matches a model against a regex to decide whether DFlash2 speculative decoding applies. The exclusion pattern is:

```
coder | nvfp4 | swift
```

The model name contains **`swift`**, so **DFlash2 is hard-excluded** for it. Do not expect a DFlash2 speedup on Swift-1.5 — the engine will not engage it. The speculative path that *does* run here is MTP (`--spec 4`, `--mtp`), and the sampling tests confirm sampled requests still run MTP (`drafts accepted 252 of 323`).

If you are chasing "speculative decoding gains" on swift, the lever is MTP + the expert stream (`STRATA_ROUTE_TAIL_SKIP`), **not** DFlash2.

---

## 5 · Version history that affects comparability

The benchmark window spans Strata **0.2.14 → 0.2.23**. Several changes move the baseline, so a number from 0.2.14 is not comparable to 0.2.23:

| Version | Change | Effect on this box |
|---|---|---|
| **0.2.17** | `STRATA_ROUTE_TAIL_SKIP` default flipped **on → off** | Slows the default path (here 50.5 off vs 61+ on). On RTX 5090: off 73.4 / on 94.5 = ×1.29. **Also changes the text.** |
| **0.2.17** | RAM reserve **24 GB → 17 GB** | More experts fit in RAM; on a 64 GB box the RAM-copy budget goes **40 → 47 GiB**. |
| **0.2.16** | Directory-layout refactor (engine/app/terminal/docs/tools); agent-workspace-in-a-big-git-repo warning | An agent workspace inside a huge git repo **slows every turn** — gitignore the big dirs. |
| **0.2.20** | Unified **4-tier GPU+RAM+CPU+SSD MoE planner**; Unsloth GGUF lossless direct run; CUDA `sm_60..sm_121` | Broader arch coverage; planner is the current one. |
| **0.1.70** (engine) | Default kernels change swift's text on IQ3_S | Greedy output diverges vs older kernels; **bit-equivalence does not hold** here. |

> 📐 The practical rule (from [04 Pitfalls](04-pitfalls.md) #6): pin the kernel/route switches to one value and re-baseline on every version bump. Cross-version baselines are **non-comparable** by default.

---

## 6 · As an agent brain (measured)

This box's IQ3_S isn't only chat: it ran end-to-end as a **local agent brain** — one session, 34 steps, file read/write / tool calls / multi-doc output all worked; decode ~**61.8 tok/s**; prompt-cache hit ~**57%** (~3.19 M input tokens, 1.82 M cached).

> 📐 22G 2080 Ti + IQ3_S **qualifies as an agent brain**, but the **single-request queue** (see [04](04-pitfalls.md) #8) makes it **strong serial, weak parallel** — good for single-path multi-step orchestration, not high-concurrency fan-out. Route fan-out to cloud / multi-GPU (see [06](06-cloud-agent-collab.md)).

---

## 7 · Local vs cloud: cost & trade-off (order of magnitude)

| Axis | Local (this 22G card) | Cloud API |
|---|---|---|
| Per-run cost | ~350 W full-load × ~1.1 h ≈ **0.39 kWh of power** (power only, hardware depreciation excluded) | same ~3.28 M tokens of cloud calls (token-billed, clearly higher magnitude than local power) |
| Order of magnitude | local typically **1–2 orders lower** | high |
| Speed | limited by the single-request queue (04 #8) | concurrent, quota-limited |
| Data | **stays on-box** | egress |

> One line: want **cheap + data-on-box** → local (tolerate queue, slower); want **concurrency + zero-setup** → cloud (pay + data egress). No free lunch — pick by what this run values.

---

## 8 · Reference machine, condensed

```
GPU      RTX 2080 Ti · 22 GB VRAM (modded) · sm_75
OS       Windows 11 x64   RAM 64 GB   CUDA 13.0
Strata   app/Terminal 0.2.23 · engine 0.1.70
Model    Swift-1.5 Qwen3.8-Flash-Next GSQ-RCO · IQ3_S · 2-shard GGUF · multimodal
Ctx      131072 (128K) · KV int8 · kv-resident 32768 · arena lock 4640 MiB @ 54–58 GiB free
Endpoint 8080 · OpenAI-compatible /v1
Adopted  STRATA_ROUTE_TAIL_SKIP=7 · --conversation-cache-min-tokens 192
Excluded DFlash2 spec-decode (regex excludes swift)
```

- [01 Quickstart](01-quickstart.md) — stand this stack up.
- [03 Tuning Parameters](03-tuning-parameters.md) — the adopted/rejected verdicts for this exact environment.
