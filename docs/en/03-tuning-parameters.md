[← back home](../../README.md)

# 03 · Tuning Parameters

Every knob we tested on this box, with its verdict and the evidence behind it. One is adopted, one cache threshold is adopted, several are rejected, two defaults must stay **on**. Numbers are decode median (tok/s) on Strata 0.2.23 / engine 0.1.70, IQ3_S, sm_75 — single-box, reproduce locally.

> 📐 The same-config (tail7 on) decode band is **58.65–62.80 tok/s (±3.5%)**, 4 samples. A verdict counts only against the adjudication rule in [02 Benchmark Methodology](02-benchmark-methodology.md): ≥10% on a clean sample, 3–10% needs interleaved ≥6/group re-tests. (The old lower bound 55.2 had no data source; corrected — see [07](07-limitations-and-evidence.md).)

---

## 0 · `args` vs `env` — what the config actually reads

A Strata config has several fields; **only `args` and `env` take effect**.

| Field | Live? | Notes |
|---|---|---|
| `args` | ✅ live | CLI flags handed to the engine (`--max-context`, `--kv`, `--spec`, …). Each entry is a flag + value pair. |
| `env` | ✅ live | Environment variables set for the engine process (`STRATA_ROUTE_TAIL_SKIP`, `STRATA_BF16_TC`, `STRATA_PIN_RESERVE_MIB`, …). |
| `args_written` | ❌ inert | A leftover written by the setup flow. The engine does **not** read it. Editing it changes nothing. |

> ⚠️ If you tune a flag in `args_written`, it does nothing — put it in `args` (CLI flag) or `env` (env var). This bit the setup flow; the field is harmless but dead.

The sweep driver overlays both: `set`/`remove` edit `args`, `env` merges into `env`. That is how each variant differs from a known-good base.

---

## 1 · Adopted ✅

These are in the shipped example config. Keep them.

### `STRATA_ROUTE_TAIL_SKIP=7` — the headline tuning

| Scenario | Off (0.2.17+ default) | On (`=7`) | Delta |
|---|---:|---:|---:|
| decode median (chat/code/tool) | **50.5** | **61.1–62.8** | **+21% ~ +24%** |
| ~9K-token long-doc probe | 41.8 | 61.0 | **+46%** |

Engine log proof: `route tail skip: 28254 missed experts skipped (29593 entries)`. It skips route-tail experts that never get selected, trimming the expert stream that is the real bottleneck.

> ⚠️ Since Strata **0.2.17** this flag flipped from **on → off** by default, and it **changes the output text** (greedy output diverges at char 272 vs baseline). On an RTX 5090 the upstream report is off **73.4** / on **94.5** tok/s = ×1.29 — same direction, bigger magnitude. Pin it to one value when comparing quality across versions.

### `--conversation-cache-min-tokens 192` — multi-turn cache threshold

Multi-turn KV reuse already fires at the default `1024`. For a ~4K-token document, per-round TTFT:

| Round | 1st | 2nd | 3rd | 4th |
|---|---:|---:|---:|---:|
| TTFT (s) | **3.26** | **0.39** | 0.38 | 0.47 |

Lowering the threshold to `192` pulls **mid-length requests (192–1024 tokens)** into the cache: round-2 TTFT for a 280-token request drops **0.33 → 0.15 s**. Engine log: `prompt 280 tokens = 275 reused + 5 read`. → **Adopted** (it only widens what gets cached; it never makes a cached round slower).

---

## 2 · Rejected ❌

Slower on this box — **do not copy these**. Each was tested against the adopted baseline.

| Parameter | decode median | Why rejected |
|---|---:|---|
| `--suffix-draft 64` | 57.6 | Prompt-lookup drafting (new in 0.2.23). Draft accepted **6/8** yet the run was *slower* than tail7 — the **expert stream is the bottleneck**, not token generation, so adding a draft path costs more than it saves. |
| `--conversation-cache-mib 4096` | 55.6 | Doubling the conversation cache (2048→4096 MiB) gives **no gain** — the working set already fits; more cache is dead memory. |
| `--spec-min-p 0.70 → 0.80` | 54.7 | Raising the speculative draft-acceptance threshold **loses speed** — drafts get rejected more often, MTP idles. Keep `0.70`. |
| `--kv int8 → q4_0` | 54.6 | Saves RAM, and **the long-doc 4K TTFT degrades 7.2 → 10.3 s** (caught by the `prefill4k` probe, invisible on short prompts). Quality risk on top. |

> 📐 The `--suffix-draft` case is the most instructive: a high draft-acceptance rate (6/8) is **not** the goal. When the expert stream is the bottleneck, speculative drafting that "works" per token still loses end-to-end. Measure the bottleneck, not the sub-metric.

---

## 3 · Keep-ON defaults ⚠️

These default **on** in 0.1.70. Turning them off costs speed on this box — leave them on. Both change the output text, so treat them as quality baselines too.

### `STRATA_DOT_X4=0` (off) → rejected

| Config | decode median |
|---|---:|
| on (default, 4-row CPU expert kernel) | ~61 |
| `STRATA_DOT_X4=0` (off) | **54.5** |

Turning it off **costs 10–13%**. Keep **on**. Greedy output diverges at char 3 (the most text-changing of the three kernel switches).

### `STRATA_SM75_PERF=0` (off) → no gain, keep on

| Config | decode median |
|---|---:|
| on (default, sm_75 kernel family) | ~61 |
| `STRATA_SM75_PERF=0` (off) | **54.5** |

Two runs disagreed (the off run measured 54.5 once, ~51.6 in a 512-token re-test that came out **flat = no gain**). Net verdict: **no benefit to turning it off → keep on.** Output diverges at char 387.

> The 0.1.70 default kernel set **already changes swift's text** relative to "Turing bit-equivalent" expectations on this box's IQ3_S. Cross-version quality baselines are **non-comparable** — pin these switches if you are scoring quality, not speed.

---

## 4 · Sampling temperature: don't sacrifice it for speed ❌

The single-sample "11% sampling tax at temp 0.8" was noise. Interleaved 9+9:

| Temperature | decode median |
|---|---:|
| temp 0 | **57.24** |
| temp 0.8 | **56.42** |

Gap **−1.4%**, inside the ±6% band → **no difference**. The engine log confirms sampled requests **still run MTP** (`512 generated in 9099 ms (56.3 tok/s), drafts accepted 252 of 323`). → **There is no speed reason to lower your sampling temperature.**

---

## 5 · Not adopted: `--coupled-draft` (`STRATA_SPEC_COUPLED=1`)

At temp 0.8, one sample showed 52.22 → 54.44 (in the 3–10% band). **Single sample, never re-tested** → not adopted, and upstream docs report the speedup does not hold. If you want it, run the interleaved ≥6/group re-test first.

---

## Summary table

| Knob | Verdict | Evidence |
|---|---|---|
| `STRATA_ROUTE_TAIL_SKIP=7` | ✅ Adopted | 50.5 → 61.1–62.8 (+21%); long-doc 41.8 → 61.0 (+46%); log `28254 missed experts skipped` |
| `--conversation-cache-min-tokens 192` | ✅ Adopted | mid-length round-2 TTFT 0.33→0.15 s; log `280 tokens = 275 reused + 5 read` |
| `STRATA_DOT_X4` (default on) | ⚠️ Keep ON | off = 54.5, costs 10–13% |
| `STRATA_SM75_PERF` (default on) | ⚠️ Keep ON | off run flat on re-test = no gain |
| `--suffix-draft 64` | ❌ Rejected | 57.6, accept 6/8 yet slower — expert stream is bottleneck |
| `--conversation-cache-mib 4096` | ❌ Rejected | 55.6, no gain |
| `--spec-min-p 0.80` | ❌ Rejected | 54.7, raises rejection |
| `--kv q4_0` | ❌ Rejected | 54.6, 4K TTFT 7.2→10.3 s |
| lower temp for speed | ❌ Myth | 57.24 vs 56.42 = −1.4%, within noise |
| `--coupled-draft` | ❌ Not adopted | single sample, upstream says no |

- [02 Benchmark Methodology](02-benchmark-methodology.md) — the rule every verdict above was scored against.
- [04 Pitfalls](04-pitfalls.md) — the traps that make a "winning" number fake.
