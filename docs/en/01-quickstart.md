[← back home](../../README.md)

# 01 · Quickstart

Get Swift-1.5 (Qwen3.8-Flash-Next GSQ-RCO / IQ3_S) answering on Strata, on a 2080 Ti modded to 22 GB VRAM, in about the time it takes to download the model. The single most important knob is one environment variable — set it from the first launch, not later.

> This guide uses placeholder paths (`~/Strata`, `~/Strata-data`). Swap them for your own. All commands assume a Windows 11 x64 box; the same flow applies on Linux/macOS with POSIX paths.

---

## 1 · Prerequisites

| Requirement | Minimum | Notes |
|---|---|---|
| GPU | NVIDIA RTX 2080 Ti (22 GB modded) | `sm_75`; the 22 GB mod is a hardware job, this repo covers the software layer only |
| VRAM headroom | ~15 GB free after desktop | engine keeps KV + resident experts on-card; `--vram-reserve-mib 1500` in the config |
| System RAM | 64 GB | the MoE planner streams experts from RAM; the arena locks 4640 MiB under 54–58 GiB free |
| OS | Windows 11 x64 | Linux/macOS also run Strata; numbers here are Windows/sm_75 |
| CUDA | 13.0 | engine ships `sm_75 / 86 / 89 / 120` builds |
| Disk | ~40 GB free per quant tier | multi-shard GGUF; keep shards in one folder |

A 24 GB card (3090, modded 2080 Ti) clears this comfortably. A stock 11 GB 2080 Ti runs the same stack with a smaller resident set — expect lower decode.

---

## 2 · Install Strata

Grab the installer for your platform and run it. The first launch pulls the GPU-matched engine build (here `sm_75`), so the initial start is slower than later ones.

- Source: <https://github.com/Niko1221/Strata>
- Site / docs: <https://www.stratat.com>

After install you should have an app + Terminal (this repo's numbers: **0.2.23**) and an engine binary at:

```
~/Strata/terminal/engine/strata.exe
```

Confirm the engine architecture line in the engine log matches your GPU:

```bash
# expect sm_75 on a 2080 Ti
findstr /i "engine sm_" %USERPROFILE%\Strata\terminal\strata-swift.log
```

---

## 3 · Download Swift-1.5 IQ3_S (multi-shard)

The model ships as a **2-shard GGUF**. Download both shards into one folder and keep them together — the engine loads shard 1 and finds shard 2 by name. Point the config at `-00001-of-00002.gguf`; do not concatenate the shards.

```bash
# keep both shards in the same directory; load shard 1 only
hf download ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF \
    --include "*IQ3_S*" \
    --local-dir ~/Strata-data/models/swift-IQ3_S
```

For the vision path (optional), grab the matching projector:

```bash
# mmproj lives alongside the model; strata-vision.exe + BF16 mmproj reads images
# file: mmproj-Swift-Qwen3.8-Flash-Next-BF16.gguf
```

> 📐 `IQ3_S` is the tier used in every benchmark here. Other tiers (IQ3_XXS, IQ2_XS) exist — see [05 HW/SW Environment](05-hw-sw-environment.md) for the quant-tier table.

---

## 4 · Launch with this repo's config

Copy the sanitized example config to a local file and edit the paths and GPU id. It is a working config — the adopted tuning is already in it.

```bash
# from the repo root
cp config/strata-swift-iq3_s.example.json  ~/strata/config/strata-swift-iq3_s.json
# then edit: exe / args paths, gpu id, port
```

The config carries the load-bearing pieces:

```jsonc
{
  "args": [
    "--native", "~/Strata-data/models/swift-IQ3_S/Swift-...-IQ3_S-00001-of-00002.gguf",
    "--max-context", "131072",
    "--kv", "int8",
    "--kv-resident", "32768",
    "--spec", "4",
    "--spec-min-p", "0.70",
    "--conversation-cache-min-tokens", "192",
    "--vram-reserve-mib", "1500",
    "--vision"
  ],
  "env": {
    "STRATA_ROUTE_TAIL_SKIP": "7",   // ← the adopted tuning: decode +21% on this box
    "STRATA_BF16_TC": "1",
    "STRATA_PIN_RESERVE_MIB": "2048"
  },
  "port": 8080,
  "gpu": 0
}
```

> ⚠️ **`STRATA_ROUTE_TAIL_SKIP=7` is the whole reason this page exists.** Since Strata 0.2.17 its default flipped on→off, and on this box off→7 is decode **50.5 → 61.1–62.8 tok/s (+21%~24%)**. The flag also **changes the output text**, so pin it to one value if you compare quality across versions. See [03 Tuning Parameters](03-tuning-parameters.md) and [04 Pitfalls](04-pitfalls.md).

Launch it. **Run the engine as a detached / long-lived process** — a normal child shell that gets reaped takes the engine down the moment the tool call returns (pitfall 7):

```bash
# detached on Windows: a new, independent console that outlives the launcher
start "" /D "%USERPROFILE%\Strata" ^
  "%USERPROFILE%\Strata\.venv\Scripts\python.exe" ^
  "%USERPROFILE%\Strata\serve\server.py" ^
  --engine strata --config "%USERPROFILE%\strata\config\strata-swift-iq3_s.json" --port 8080
```

On POSIX, background it into its own session so the driver can poll it:

```bash
setsid python ~/strata/serve/server.py \
  --engine strata --config ~/strata/config/strata-swift-iq3_s.json --port 8080 &
```

Startup takes ~30 s on this box (`ready_s ≈ 30`). The engine log shows `expert arena: locked 4640 MiB` on a healthy RAM-grab — that's the look of success, not a leak.

> ⚠️ Launching from a path with non-ASCII characters GBK-garbles the cmd one-liner on Windows. Keep run paths ASCII. (pitfall 3)

---

## 5 · Verify `/v1`

The endpoint is OpenAI-compatible on port 8080. Confirm the model id, then send one request.

```bash
# 1) is it up? (a stale engine on 8080 also answers — see pitfall 1)
curl http://127.0.0.1:8080/v1/models

# 2) one generation
curl http://127.0.0.1:8080/v1/chat/completions ^
  -H "Content-Type: application/json" ^
  -d "{\"model\":\"swift-1.5-iq3_s\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"max_tokens\":64,\"temperature\":0}"
```

Expected: a JSON response whose `model` echoes `swift-1.5-iq3_s` and whose `choices[0].message.content` is non-empty. Decode on the adopted config runs **55–63 tok/s**; the first cold generation is slower, steady-state is the median.

If `/v1/models` answers before you started anything, a **stale engine** owns the port — kill it before trusting any timing (pitfall 1).

---

## Next

- [02 Benchmark Methodology](02-benchmark-methodology.md) — how to measure this without fooling yourself.
- [03 Tuning Parameters](03-tuning-parameters.md) — every parameter, adopted vs rejected, with log evidence.
- [04 Pitfalls](04-pitfalls.md) — the eight traps that cost the most time.
- [05 HW/SW Environment](05-hw-sw-environment.md) — full spec, quant tiers, model traits.
