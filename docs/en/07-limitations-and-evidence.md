[← Back home](../../README.md)

# 07 · Limitations & Evidence Boundaries

> This page is a **proactive disclosure**: which conclusions are well-evidenced, which are first-pass, which are an experience ledger rather than a citable benchmark, and which problems we **can't do yet** and why. It's in the repo so readers (and future reviewers) can see the boundaries without digging through the data themselves.

## One-line positioning

> **This repo is a "ledger with numbers", not an extrapolable benchmark.** Good for stealing ideas and dodging traps; not for citing "61 tok/s / +21%" as a conclusion. All numbers are one machine, one version — they don't transfer.

## 1. Evidence-grade legend

Every claim is tagged one of three:

| Tag | Meaning | Trust |
|---|---|---|
| **[measured]** | A matching row exists in `data/*.csv`, checkable | high (mind the n) |
| **[local-log]** | Excerpt from this box's engine log | medium (raw log not in repo, see §3.8) |
| **[upstream/community]** | External data (RTX 5090, upstream releases, community) | low (not independently web-verified, see §3.9) |

## 2. Evidence boundary of the headline

The "+21%~+24%" of `STRATA_ROUTE_TAIL_SKIP=7`:

- **Baseline 50.5 is n=1**, and that run's **arena-lock status was not recorded** (`ab-results.csv` header has no `arena` column; `sweep.py` writes it, the historical CSV didn't keep it).
- The **4 same-config samples** (tail7 on, kernels default): 62.80 / 59.43 / 59.67 / 58.65 → median **59.55**, mean 60.14, sd 1.89, range **58.6–62.8**.
- So the gain is **+17.9% vs median**, **+19.0% vs mean**, **+24.3% vs the single best**. The old headline range lower bound **61.1 exists in no data row of this repo** — retired.
- **Key confound**: the baseline note reads "expert arena grab under 54 GiB free RAM". If that run was an **arena fallback (resident)** measurement while the 4 tail7 samples were all `ARENA OK`, then how much of "+18~24%" comes from tail skip vs "locked memory vs fallback" **cannot be separated today**.
- **The only way to close it**: under a confirmed `ARENA OK`, re-run baseline and tail7 **interleaved, ≥3 each**, write `arena/ts/tokens/order` into the CSV, report "median ± range + n". This needs engine machine-time; this build environment has no engine, **not done** (see §4).

## 3. Known limitations (each checkable)

| # | Limitation | Status | Effect on grade |
|---|---|---|---|
| 3.1 | Baseline n=1, not interleaved | headline gain is a mixed effect, not split | headline → "preliminary + to be re-tested" |
| 3.2 | `arena` status not in historical CSV | can't backfill the baseline mode | see §2 |
| 3.3 | The sampling-tax "9+9 interleaved" per-sample table **is not in the repo** | the only sampling comparison in the repo is supplement F1(temp0) 58.65 vs F3(temp0.8) 52.22 = **−11.0%**, opposite to the documented "−1.4% no difference" | sampling-tax conclusion **downgraded**: no significant difference found (n=18 median), a single sample showed −11%, needs more samples |
| 3.4 | `tail_skip=7` has **no sweep curve** | no {0,4,7,12,16} decode/quality crossover; "7" = upstream default reproduced on this box, not a proven local optimum | "7 works" = reproduced-effective here, not "derived from a sweep" |
| 3.5 | **Zero quality metrics** | we adopted a flag that **changes output text** (greedy output diverges at char 272) yet have no accuracy / JSON-validity / code-runnability / blind eval | "divergence ≠ degradation"; the quality dimension is entirely missing |
| 3.6 | **128K not stress-tested** | badge `context-128K` and `--max-context 131072` are **config values**; all experiments top out ~9K. 128K TTFT / peak VRAM / OOM / KV decay — **not a single number** | 128K is a config claim, not a measured conclusion |
| 3.7 | Reproduction chain broken | `variants.json` defines only 7 of 13 variants, names partly mismatch the CSV; supplement's `mt_*` columns have **no driver** (sweep.py has no multiturn probe). The README command can't reproduce this CSV | data came from manual batches; the driver covers only part |
| 3.8 | **Log proofs not in the repo** | the cited engine-log lines (`28254 skipped`/`275 reused`/`56.3 tok/s drafts 252/323`/concurrency 43.8→85-89/34 steps 61.8 tok/s) are `*.log`, gitignored, not in the repo | anything tagged [local-log] is unverifiable by readers |
| 3.9 | Upstream refs not independently verified | RTX 5090 73.4/94.5, 0.2.16–0.2.20 version history, DFlash2 regex, external-link validity — the reviewing box had hijacked DNS, **not web-checked** | anything tagged [upstream/community] is unverified; cite at your own risk |
| 3.10 | Known doc contradictions | SM75 "off costs 10-13%" vs "re-test flat" self-contradict (really 54.5/60.07 two runs fighting); "7 traps" labeled, actually 8; EN 02 section count ≠ ZH; noise band 55.2 has no source (measured range 58.65–62.80) | fixed in-repo where possible; residue in §5 |

## 4. Why these are "not doable yet"

- **No engine to re-run**: baseline interleave (3.1/3.2), tail_skip sweep (3.4), 128K stress (3.6) all need machine-time on a 2080 Ti 22G with Strata + a locked arena; this build environment has no engine — **we can't run it, and won't invent numbers**.
- **Per-sample raw data not kept**: the sampling 9+9 per-sample table was never saved, **can't be recovered** (3.3) — we downgrade the conclusion, we don't fabricate raw data.
- **Quality gate needs an eval set**: 30–50 fixed prompts + rubric + blind eval is a separate work item, not done (3.5).

**Principle**: if a missing datum exists in our materials, add it; if it doesn't, **mark the boundary, don't fabricate**; if we can't run it, write "to be re-tested".

## 5. Reproduction guide (honest version)

- `python scripts/sweep.py --variants ./variants.json --rounds N` **runs the 7 defined variants** but **cannot produce** this 13+4-row CSV (incomplete variants, supplement has no driver, no multiturn probe).
- This CSV was produced by **manual batches**. To close the loop: complete the 13+4 `variants.json`, add `multiturn.py`, ingest the sampling raw table. On the repo roadmap, **not implemented**.

## 6. "The thing it measures is itself"

Every artifact in this repo was produced by **the very stack it measures** (2080Ti22G + Strata + Swift IQ3_S) inside DSH (see README "How this repo was made" and [06](06-cloud-agent-collab.md)).

This is **bootstrap evidence**: a local, zero-marginal-cost model brain producing an open-source repo end-to-end. But read it apart from the performance claims:

> **The bootstrap proves "this stack can act as an agent brain", not "61 tok/s extrapolates".** The former is capability evidence; the latter is benchmark data — read the latter discounted per §2.

---

## Related

- [02 Test methodology](02-benchmark-methodology.md) — the adjudication ruler
- [06 Cloud agent collaboration](06-cloud-agent-collab.md) — the bootstrap collaboration
- Review: this repo underwent one external-model static review (overall 6.0/10, "content A-grade / evidence B− grade"); this page is the **proactive disclosure and point-by-point response** to its P0/P1 critiques.
