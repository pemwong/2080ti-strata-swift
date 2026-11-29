[← back home](../../README.md)

# 06 · Cloud agent collaboration: route out the offloadable work (a real run)

> §6 of [05](05-hw-sw-environment.md) showed this single card is "strong serial, weak parallel" as an agent brain. This doc is its **escape hatch** — when a subtask **doesn't depend on local private data, has a fixed format, and can be offloaded**, route it to a **cloud agent** and keep only the brain local. Below is a **real, completed run** plus its liveness/boundary rules.

---

## 1. What to route out, what to keep local

| Task trait | Goes | Why |
|---|---|---|
| Reads local private code / edits host / writes the memory tree | **local** | data stays on-box; the cloud can't and shouldn't see it |
| Fixed format, offloadable, wants public web lookups | **cloud** | the local engine's single-request queue would just queue it |
| Concurrent fan-out (many at once) | **cloud / multi-GPU** | parallel on one card = queuing (see [04](04-pitfalls.md) #8) |
| One-off, high-volume grunt work (templating, bulk rewrite) | **cloud** | burning local GPU-hours on it isn't worth it |

---

## 2. Routing mechanism (key: pass provider + model explicitly)

DSH subagent model-routing rules (verified):

- Subagent call with **no** `provider` / `model` → **inherits the parent session's route**. If the parent runs locally (this box: `strata / swift-1.5-iq3_s`), the child lands locally too and shares the single-request queue.
- Subagent call that **explicitly passes** `provider` + `model`, with that route in the subagent allowlist → uses **that route** (can be cloud).
- Route not in the allowlist → `MODEL_ROUTE_NOT_ALLOWED`, **no child session is created, cost is zero**.

> ⚠️ A trap this repo hit: **inherit-by-default** makes a task you *think* went to the cloud quietly queue on the local card. To truly go cloud, **hard-code provider+model in the call**.

---

## 3. A real run (this session)

The parent session runs on the local 2080 Ti 22G (`swift-1.5-iq3_s`). Offloaded an **offloadable template task**: produce a polished GitHub README template for the repo (pure Markdown + allowlisted inline HTML, no custom CSS/JS).

**Call params**: `provider=doubao`, `model=auto` (a cloud route over a CLI-outsourcing channel, driven by a DSH built-in connect plugin — not a hand-typed CLI).

**Real output** (accepted after checks):

| Check | Measured |
|---|---|
| Landed | 1 file, 11,928 bytes / **174 lines** (measured; the initial "131 lines" copied the sub-agent's self-report and was wrong — corrected) |
| Structure self-check | 10 `> note:` lines, one-to-one with the 10 required (**8 second-level headings** in the file, not "10 sections") |
| TOC anchors | all 7 anchors matched one-by-one, **no mismatch** |
| HTML compliance | `css_js_hits=0` (no `<style>`/`<script>`/`on*=`/`class=`); only GitHub-allowlisted tags `<p align=center>` / `<img>` / `<a>` |
| Web-verified | searched GitHub README layout conventions and **cited sources** (badge count/style, first-screen order, pushing long text into `docs/`, anchor-generation rules) |

The template: [`design-demos/cloud-readme-template.md`](../../design-demos/cloud-readme-template.md).

---

## 4. Liveness & boundaries (the temperament of an outsourcing channel, measured)

1. **Judge liveness by the file on disk, not by tool counts**: this CLI-outsourcing channel **does not forward host tools**, so host-side `tool/call` is always 0 — whether it worked can **only** be seen by **whether a file landed**. Calling it "idle" because "0 tool calls" = false negative.
2. **responseId may be unavailable**: in this run the channel **exposed no responseId to the child session**; the subagent honestly reported "can't provide it, won't fabricate one" — that's **correct**; judge liveness by the landed file, don't force it to invent a tracking id.
3. **Spot-check cited sources**: it cited URLs, but **this box can't verify them**; fetch-verify every citation before publishing (this repo deleted one off-topic external link for exactly this reason).
4. **Human-review the semantic layer**: hard format/line/word constraints hold; **factual linkage can be fabricated** (presenting points as "rewritten from the above") → anything fact-bearing, a human checks.
5. **Session cross-talk (fixed)**: early on all child sessions **shared one upstream conversation**, so a follow-up landed on the previous topic and returned "nothing new". Switching to **per-chat** (one conversation per child) fixed it.
6. **Clean up before delivery**: this kind of channel likes to **leave temp scripts** in the project dir; sweep them clean before release (see `.gitignore`).

---

## 5. Cost (echoes §7 of [05](05-hw-sw-environment.md))

The cloud bills per token / quota, roughly **1–2 orders of magnitude above** the local tier. Routing out buys you: **off the local single-request queue + web access + concurrency**; you pay: **money + data egress + source review**.

> One line: **local as the brain saves money and keeps data home; cloud as the outsourcing crew saves queue-time and time**; hard-code the provider on dispatch, don't let it silently fall back to the local queue.

---

## 6. The whole repo is this stack's bootstrap product

This doc is one slice of "a template collaboration"; scale it up and it **is** how this repo was made:

> **Every artifact** in this repo — the READMEs (zh + en), the six docs (zh + en), the two SVG charts, the two CSVs, the `sweep.py` driver, the banner, and the README template — was produced **end-to-end, by the very stack being measured** (2080 Ti 22G + Strata + Swift-1.5 IQ3_S) inside the **DSH** agent harness: the local IQ3_S acts as the agent brain orchestrating the bulk ([05 §6](05-hw-sw-environment.md)), offloadable subtasks route to a cloud agent (the template = a `doubao/auto` outsourcing run), the banner is image-model-generated. **The human only** sets direction, accepts, de-sensitizes and fact-reviews (§4).

It's bootstrap evidence: **a single local, zero-marginal-cost model brain produced a complete open-source repo end-to-end** — the thing it measures is itself. Full statement: the README's "How this repo was made".

---

## Related

- Single-request queue → [04 Pitfalls](04-pitfalls.md) #8
- Local vs cloud cost order-of-magnitude → [05 HW/SW](05-hw-sw-environment.md) §7
- The template → [`design-demos/cloud-readme-template.md`](../../design-demos/cloud-readme-template.md)
