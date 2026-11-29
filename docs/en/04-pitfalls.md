[← back home](../../README.md)

# 04 · Pitfalls Handbook

The eight traps that cost the most time on this stack, each as **Symptom → Cause → Fix**. These are field findings, not theory: every one was hit on a real run, and every fix is in the repro driver (`scripts/sweep.py`) or the config. If a number on this box looks too good, too clean, or too fast to believe, the answer is usually on this page.

> 📐 The single recurring theme: **most bad numbers come from measuring the wrong process, the wrong state, or a config that has drifted between A and B.** The driver's preflight, the `ready_s ≈ 0` void rule, and the interleaved A/B all exist to catch these.

---

## 1 · Port-in-use silently poisons the whole measurement

> ⚠️ **The most expensive bug in the entire setup.** A clean, fast, perfectly-formed row — that measured last round's config.

**Symptom.** A benchmark row looks normal, decode is plausible, but the timing is *too fast to be a cold start*: **`ready_s ≈ 0.0`**. The variant "passes" every probe. You conclude X is faster, and the conclusion is wrong.

**Cause.** A **stale engine** is still bound to port 8080 from an earlier run. The sweep's child process launches, fails to bind the port (`port 8080 is already in use`), and exits — but the readiness poll (`GET /v1/models`) happily attaches to the **old** engine that answers instantly (`ready_s ≈ 0.0`). Every probe after that hits the previous config. You re-measure the same process and write a new CSV row labeled with this variant's name.

**Fix.**
- **Preflight the port** before every variant. The driver checks "is something already answering `/v1/models`?" and bails with `exit 3` rather than measure the wrong process:

  ```python
  if port_in_use():
      print("PREFLIGHT FAIL: port 8080 already answering /v1/models. "
            "Kill the stale engine first, then rerun. Refusing to measure the wrong process.")
      sys.exit(3)
  ```
- **Void any row with `ready_s ≈ 0`.** A real cold start on this box is `ready_s ≈ 30` s. Mark the row `WARN ready_s~0, likely stale engine` and do not average it.
- **Kill the stale engine first.** See pitfall 4 for killing the tree in a restricted shell.

---

## 2 · Pinned/locked long-doc garble

> ⚠️ **Subtle and dangerous: short tests look completely fine, long output corrupts.**

**Symptom.** Short generations are clean and correct. On long outputs — a long document, a long continuation, a multi-paragraph answer — the text degrades: repeats, drift, broken tokens partway through. Quick smoke tests (a few dozen tokens) never show it, so it hides behind a "working" config.

**Cause.** The pinned/locked expert arena path (the RAM-locked resident experts) has a long-context corner where the expert stream corrupts past a certain length. This is not unique to this box — community deployment tutorials for the same stack call out the same pinned/locked long-doc garble. It is a kernel/arena interaction, not your prompt.

**Fix.**
- **Always probe long output, not just short.** A short smoke test passing says nothing about long-doc stability. The `prefill4k` probe (and a long generation) is the test that surfaces it — the short chat/code/tool probes will not.
- When it appears, change the pinned/locking path, not your prompt. On this box the adopted config (with `STRATA_ROUTE_TAIL_SKIP=7`, which trims the expert stream) was the stable configuration across the runs in `data/ab-results.csv`.
- Treat "works on a 30-token reply, garbles on a 2K reply" as a pinned-arena symptom first, a model-quality complaint second.

---

## 3 · Non-ASCII path GBK-garble on Windows

> ⚠️ **Your command "runs" and the path in it turns to mojibake — and the engine starts with the wrong paths.**

**Symptom.** A cmd one-liner that references a path containing non-ASCII characters (a CJK folder name, a path with accents) runs, and the path in the executed command line is garbled — mojibake, `?`, or box characters. The engine launches on the wrong path, fails to find the model, or points at the wrong config.

**Cause.** On Windows, cmd passes command lines through the system codepage; on a non-UTF-8 (GBK) locale, non-ASCII bytes in the path mangle in transit. It is a codepage issue at the shell boundary, not a Strata issue.

**Fix.**
- **Keep every run path ASCII.** Install root, model dir, config dir, sweep out-dir — all ASCII. The example config's `_paths_note` says the same.
- If you must, run from a UTF-8 codepage (`chcp 65001`), but ASCII paths are the reliable fix. The driver comment carries the rule: *"Keep run paths ASCII: a cmd one-liner with a non-ASCII path GBK-garbles."*

---

## 4 · Can't kill the process tree in a restricted/sandboxed shell

> ⚠️ **The engine won't die, the port stays busy, and you cannot run the benchmark cleanly.**

**Symptom.** You try to kill the engine and its children:

```
taskkill /F /T /PID <pid>
→ Access is denied.
```

The process tree survives, port 8080 stays occupied, and the next run trips pitfall 1.

**Cause.** You are in a **read-only / sandboxed / restricted execution environment** that does not grant process-kill rights. `taskkill /F /T` is refused at the policy layer, not because the PID is wrong.

**Fix.**
- **Use the host's external process / process-tree kill tool** (the one the harness/agent environment provides), which runs outside the restricted sandbox and has the rights.
- **Or run the driver where it has permission** — launch the sweep from a normal, non-sandboxed shell so `taskkill` is allowed.
- The driver's kill path is `taskkill /T /PID` (graceful tree kill) → wait → `taskkill /F /T /PID` (force) on Windows, and `killpg(SIGTERM)` → `SIGKILL` on POSIX. Those work only where the shell has the rights.

---

## 5 · Arena RAM edge — the scary log lines that are normal

> ⚠️ **Two log lines that look like a leak / a crash. They are not. Do not chase them.**

**Symptom.** The engine log shows, at start, something like:

```
not enough RAM for the expert arena
cudaHostRegister of the whole arena FAILED
```

And right after a restart, free RAM reads ~4.2 GB — which reads like a memory leak.

**Cause.** Under low free RAM, the engine cannot lock the full expert arena into pinned host memory, so it **falls back to resident** (experts kept in normal RAM). `cudaHostRegister of the whole arena FAILED` is the **normal fallback line** printed when the big pin fails — the engine handles it. The low free-RAM reading right after a restart is the look of a **successful arena lock** (the arena grabbed its pin), not a leak.

**Fix.**
- **`not enough RAM for the expert arena` → expect fallback to resident.** Free more RAM before launch (close the browser, kill the stale engine) so the arena can lock; on this box the arena locks **4640 MiB** when **54–58 GiB** is free.
- **`cudaHostRegister of the whole arena FAILED` → ignore it.** It is the documented fallback. **Zeroing the pin reserve (`STRATA_PIN_RESERVE_MIB=0`) does not recover it** — the D1-pin0 run in the data confirms it does not help, so don't waste a re-test on it.
- **~4.2 GB free right after restart = the arena locked successfully.** Read it as success. The driver's `arena_state()` parses these lines and reports `ARENA OK <MiB>/<s>` vs `ARENA FAIL->resident` so you see the state, not just the scary text.

---

## 6 · Cross-version non-comparability (kernels change text)

> ⚠️ **You compared two engine versions and concluded the newer one is "worse." You actually changed the kernel defaults, which changed the text.**

**Symptom.** Across a version bump (0.2.14 → 0.2.23) the same prompt produces different output, speed moves, and your old quality/latency baselines stop matching. A "regression" appears that isn't a regression.

**Cause.** 0.1.70's **default kernel set already changes swift's text** on this box's IQ3_S. At temperature 0, greedy outputs diverge:

| Switch | greedy output diverges at |
|---|---|
| tail7 default | char **272** |
| `STRATA_SM75_PERF=0` | char **387** |
| `STRATA_DOT_X4=0` | char **3** |

"Turing kernel bit-equivalence" **does not hold** on IQ3_S here. On top of that, 0.2.17 flipped `STRATA_ROUTE_TAIL_SKIP` default on→off (which changes text *and* speed), and 0.2.17 changed the RAM reserve 24 GB → 17 GB (which changes how many experts fit in RAM: on a 64 GB box, 40 → 47 GiB). So two version-level defaults moved *and* the kernels changed.

**Fix.**
- **A/B must be interleaved** (same session, A,B,A,B…) so no version/RAM drift lands between the two halves.
- **Pin switches like `STRATA_ROUTE_TAIL_SKIP` to the same value** in both arms.
- Treat every version bump as a **new baseline**: re-measure, do not reuse old quality numbers. Cross-version quality baselines are **non-comparable** by default.

---

## 7 · Engine dies when the tool call ends

> ⚠️ **The engine is up, you probe it, the probe works — then it's gone. The next call can't connect.**

**Symptom.** You launch the engine from a tool call / shell, the readiness probe passes, you run a few requests, the call returns. A moment later the engine is dead; `/v1/models` refuses. Restarting "fixes" it until the next call ends.

**Cause.** The engine was started as a **normal child process of a shell that gets reaped** when the tool call completes. When the parent shell exits, the OS reaps the process group and the engine goes with it.

**Fix.**
- **Start the engine as a detached / long-lived process**, in its own console/session, so it survives the launcher:
  - Windows: `CREATE_NEW_CONSOLE | DETACHED` (the driver uses creation flags `0x00000208`); from a shell, `start "" /D <dir> python ... server.py ...`.
  - POSIX: `start_new_session=True` / `setsid ... &`.
- **Let the driver poll `/v1`** on the detached process, measure, then explicitly kill the tree (pitfall 4). Never rely on the launching call's lifetime to keep the engine alive.

---

## 8 · Single-request engine: concurrency = queuing, TTFT doubles

> ⚠️ On a single 2080 Ti, Strata **serves one request at a time by default** — concurrency doesn't accelerate, it queues.

**Symptom**
One client is smooth (decode ~62 tok/s). Hang up several requests at once (multi-agent orchestration / concurrent clients / parallel script probes) and **per-request time-to-first-token (TTFT) climbs by multiples**; throughput drops, not rises.

**Cause**
On this single-card config the engine **serves serially by default** (deployment note: "one 2080 Ti 22GB, the Strata engine handles one request at a time", default `parallel:1`). Extra requests go into a **queue** — not parallel compute.

**Measured**
Single path ~**43.8 s/step**; under 3-way concurrency the concurrent requests hit ~**85–89 s/step** (≈2x), and each step re-feeds a near-full context (~97K / 131K), squeezing the queue further.

**Fix**
- On one card **don't pile up concurrent agents**: run orchestration **serially**; don't parallelize for its own sake.
- Need real parallelism: use multi-GPU, or **route offloadable subtasks to the cloud** (separate endpoints, no shared queue — see [06](06-cloud-agent-collab.md)); keep this card to one path.
- When measuring throughput, attach **one client only**, so you don't misread queue time as the model being slow.

---

## Quick reference

| # | Trap | Tell-tale | One-line fix |
|---|---|---|---|
| 1 | Port-in-use poisons row | `ready_s ≈ 0.0` | Preflight port, `exit 3`, void `ready_s≈0` rows |
| 2 | Pinned long-doc garble | short OK, long corrupts | Probe long output; adopt the stable config; pin path |
| 3 | Non-ASCII path GBK-garble | mojibake in the path | Keep run paths ASCII |
| 4 | Can't kill tree (sandbox) | `taskkill` → Access denied | Use host external kill tool / run with permission |
| 5 | Arena RAM edge | `not enough RAM` / `cudaHostRegister FAILED` / 4.2 GB free | Normal fallback — free RAM, ignore the pin line, 4.2 GB = lock OK |
| 6 | Cross-version non-comparable | text/latency shifts on version bump | Interleave A/B, pin switches, re-baseline |
| 7 | Engine dies at call end | engine up then gone | Launch detached / long-lived |
| 8 | Single-request queue | concurrency → TTFT 2x, throughput flat/down | Don't pile concurrent agents on one card; route parallel work to cloud/multi-GPU; one client when benchmarking |

- [02 Benchmark Methodology](02-benchmark-methodology.md) — the measurement discipline these fixes enforce.
- [03 Tuning Parameters](03-tuning-parameters.md) — the config the adopted path runs on.
