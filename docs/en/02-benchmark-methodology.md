[← back home](../../README.md)

# 02 · Benchmark Methodology

The headline claim of this repo is one number: `STRATA_ROUTE_TAIL_SKIP=7` buys **+21% decode**. That number is only trustworthy because of *how* it was measured. On this box, single samples lie: run-to-run drift on an identical config spans 55.2–62.8 tok/s (±6%), which is bigger than most tuning effects. This page is the measurement discipline that separates a real +21% from noise.

> 📐 **Everything here is single-box, single-version.** Strata 0.2.23 / engine 0.1.70, sm_75, IQ3_S, 64 GB RAM. Numbers do **not** transfer to other hardware, quants, or engine versions. Reproduce locally before you act on any verdict.

---

## 1 · Why single samples can't be trusted

A cold engine takes ~30 s to start (`ready_s ≈ 30`), the first generations warm caches, and the MoE planner re-decides expert residency turn by turn. So the same config produces a band, not a point:

| Source of variance | Magnitude on this box |
|---|---|
| Run-to-run decode drift (identical config) | 55.2 – 62.8 tok/s = **±6%** |
| One restart → one sample | can shift the median by >5% on its own |
| Engine version change (0.2.14→0.2.23) | changes kernel defaults, **changes the text**, shifts every baseline |
| Free-RAM at launch | changes the expert-arena grab, which changes residency |

A "57.6 vs 54.5, so X is 6% better" single-sample comparison is **inside the noise band** and is not a finding. Most of the rejections in this repo started as apparent wins and died under re-testing.

---

## 2 · Adjudication discipline (the rule that kills false positives)

Pick the test size from the gap you are chasing:

| Observed gap (single sample) | Verdict path |
|---|---|
| **≥ 10%** | Believable across restarts — a single well-formed sample is enough to act on. |
| **3% – 10%** | Not believable on one sample. Re-test **same engine, interleaved A/B, ≥ 6 samples/group**, and compare medians. |
| **< 3%** | Noise. Do not chase it. |

Worked examples from the data:

- **tail7 = +21%** → over 10%, accepted on the first clean A/B (50.5 baseline vs 61.1–62.8). ✅
- **"sampling tax" = −11% at temp 0.8** → looked real on one sample; the interleaved 9+9 re-test gave temp0 median **57.24** vs temp0.8 median **56.42** (−1.4%, inside ±6%). The single sample was noise. The "tax" is a **false signal**. ✅ (rejected the rejection)
- **`--coupled-draft` 52.22 → 54.44** → a single sample, in the 3–10% band, never re-tested → **not adopted** (and upstream docs say the speedup doesn't hold).

> The interleaved A/B for the sampling test ran 18 samples total (9+9); the median gap was only **1.4%**. That is the floor of detectability on this box.

---

## 3 · A/B must be interleaved, and switches pinned

Two rules, both learned the hard way:

1. **Interleave.** Run A, B, A, B, … in the same session, not "all of A today, all of B tomorrow." An engine version bump, a reboot, or a different free-RAM level between the two halves silently contaminates the comparison.
2. **Pin the switches that change text.** `STRATA_ROUTE_TAIL_SKIP` (and the sm_75 / DOT_X4 kernel families) change the greedy output. The same prompt at temperature 0 diverges across them:

   | Config | greedy output diverges at |
   |---|---|
   | tail7 default vs baseline | char **272** |
   | `STRATA_SM75_PERF=0` | char **387** |
   | `STRATA_DOT_X4=0` | char **3** |

   So "Turing kernel bit-equivalence" **does not hold** on this box's IQ3_S. When you compare *quality* across versions, pin every kernel switch to one value and re-baseline — old quality baselines are not comparable.

---

## 4 · Port-in-use preflight (the silent killer)

The single most expensive bug in the whole measurement setup: a **stale engine** left on port 8080. Your sweep's child process starts, fails to bind (`port 8080 is already in use`), the readiness poll attaches to the **old** engine, and you re-measure last round's config while believing it's this round's. The tell-tale is a row with `ready_s ≈ 0.0`.

The driver refuses to do this. Before every variant it checks the port and bails:

```python
if port_in_use():                 # something already answers /v1/models
    print("PREFLIGHT FAIL: port 8080 already answering /v1/models. "
          "Kill the stale engine first. Refusing to measure the wrong process.")
    sys.exit(3)
```

Rules baked in:

- **Any row with `ready_s ≈ 0.0` is void.** Mark it, do not average it.
- A real cold start on this box is `ready_s ≈ 30`. If you see `0.0`, you measured the wrong process.

---

## 5 · The repro driver (`scripts/sweep.py`)

One loop, one CSV row per variant. Each pass:

```
derive run-config  →  start server.py (detached)  →  poll /v1 until ready
  →  stream-probe: chat / code / tool  (decode median, N rounds each)
  →  stream-probe: prefill4k  (one 4K prefill, TTFT + short decode)
  →  parse the engine log (arena state, engine version)
  →  kill the process tree
  →  wait for RAM to rebound (free ≥ 40 GiB, up to 180 s)
  →  append one CSV row
```

Box-specific paths come from the environment, never hard-coded:

| Env var | Meaning |
|---|---|
| `STRATA_CONFIG` | base JSON config (from `config/*.example.json`) |
| `STRATA_SERVER` | path to Strata `serve/server.py` |
| `STRATA_ENGINE_PY` | the Python that runs the engine (e.g. `.venv/Scripts/python`) |
| `STRATA_ENGINE_LOG` | live engine log, for arena-state / version parsing |
| `STRATA_PORT` | engine port (default 8080) |
| `SWEEP_OUTDIR` | where CSV / derived configs / logs land |

Run:

```bash
export STRATA_CONFIG=~/strata/config/strata-swift-iq3_s.json
export STRATA_SERVER=~/strata/serve/server.py
export STRATA_ENGINE_PY=~/strata/.venv/Scripts/python.exe
export STRATA_ENGINE_LOG=~/strata/terminal/strata-swift.log
export SWEEP_OUTDIR=./data
python scripts/sweep.py --variants ./variants.json --rounds 3
```

`variants.json` is a list of `{name, set, remove, env, note}`; the driver overlays each onto the base config (add/replace `args`, merge `env`) so every variant differs from a known-good baseline, not from drift.

**Warmup is discarded.** One chat probe runs first and is *not* counted; only the rounds after it feed the median.

---

## 6 · How decode median is computed

For each prompt the driver streams the response and times the decode window:

```python
ttft  = first_token_time - request_start
dec   = last_token_time - first_token_time
tok_s = completion_tokens / dec          # tokens/sec over the decode window
```

Then it reduces in two stages:

1. **Per prompt**: median of the `rounds` samples (default 3) for that prompt → `chat`, `code`, `tool` medians.
2. **Headline decode median**: the **median of those three prompt medians** → `decode_med`.

So `decode_med` is the middle of chat/code/tool, each already a median of 3. That double median is what the README table reports, and why the adopted config shows `decode_med` 55.2–62.8 across runs while staying inside one band.

> ⚠️ `completion_tokens` comes from the streamed `usage`. If the engine sends none, the driver falls back to a time-based estimate and marks it — treat any row missing a token count as unreliable for tok/s.

The three benchmark prompts (verbatim, Chinese — they probe chat prose, code, and a tool-call JSON shape):

| Prompt | Text |
|---|---|
| `chat` | 「用三句话解释什么是 MoE 模型里的专家路由，面向只懂一点的程序员。」 |
| `code` | 「写一个 Python 函数，读入一个目录，递归列出所有 .json 文件并返回按修改时间倒序的路径列表；只用标准库。」 |
| `tool` | 「下面这段用户请求，请输出一个 JSON 对象，包含字段 intent(枚举: query/create/update/delete)、need_clarification(布尔)。用户：帮我看看昨天的订单有没有没发货的，有的话催一下。」 |

---

## 7 · The `prefill4k` probe

The three short prompts measure steady-state **decode**. The `prefill4k` probe measures the **prefill/TTFT** side, where a long document stresses the 4K→resident path:

- Build a ~4K-token prompt (a filler paragraph repeated to length, ending with a one-word question).
- Stream it with `max_tokens = 32` — the model spends its time on the big prefill, then emits a tiny answer.
- Record **`prefill4k_ttft`** (time to first token after a 4K prefill) and a short decode rate.

Why it matters: short-prompt decode can look identical between two configs while the long-doc path diverges. The clearest example is `--kv q4_0`: it tied on short decode (54.6) **but the 4K prefill TTFT went 7.2 → 10.3 s** — a regression the short prompts completely hid. The `prefill4k` column is what catches it.

```
prefill4k_ttft (s)  — adopted config: ~7.2–7.7 s
                  — --kv q4_0:        10.3 s   ← flagged by this probe
```

---

## 8 · Reproduce locally

The honest summary line on every doc:

> ⚠️ These are numbers from **one machine and one engine version**. They are a *methodology* and a *starting point*, not a baseline for your hardware. Copy `sweep.py`, point it at your config, and rebuild the table yourself before you ship any of these verdicts to your own box.

- [03 Tuning Parameters](03-tuning-parameters.md) — the per-parameter verdicts this method produced.
- [04 Pitfalls](04-pitfalls.md) — the measurement and runtime traps this method is designed around.
