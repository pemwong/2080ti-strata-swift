"""End-to-end seed check for Strata serve (issue #7497 / PR #7498).

What this settles, that #7498 lists as "Not run: end-to-end on real hardware":
  (A) two identical requests with seed:-1 -> answers DIFFER  (varying works)
  (B) two identical requests with no seed -> answers IDENTICAL (the default-pin symptom)

Run it against a live Strata `serve` engine. It only sends /v1/chat/completions
requests and prints a PASS/FAIL verdict; it writes nothing sensitive.

Usage:
    python verify_seed.py [--port 8000] [--model NAME] [--prompt TEXT] [--n 8]

This script is a contribution helper, not part of any benchmark; it touches no
engine code. Reproduction context: https://github.com/pemwong/2808ti-strata-swift
"""
import json, argparse, urllib.request, hashlib

PROMPT_DEFAULT = (
    "List 12 random-sounding items you might find in a junk drawer, "
    "numbered 1-12. Be terse."
)


def chat(port, model, messages, seed, temperature, max_tokens):
    payload = {
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if model:
        payload["model"] = model
    if seed is not None:
        payload["seed"] = seed  # int >= 0 fixed, -1 asks the engine to draw one
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        obj = json.loads(r.read().decode("utf-8"))
    return obj["choices"][0]["message"]["content"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--model", default="")
    ap.add_argument("--prompt", default=PROMPT_DEFAULT)
    ap.add_argument("--n", type=int, default=8, help="tokens to sample; >6 to expose seed drift")
    a = ap.parse_args()

    msgs = [{"role": "user", "content": a.prompt}]
    def get(seed):
        return chat(a.port, a.model, msgs, seed, 1.0, a.n)

    # (A) seed:-1 twice
    s1, s2 = get(-1), get(-1)
    # (B) no seed twice (the default-pinned path)
    d1, d2 = get(None), get(None)

    def h(t):
        return hashlib.sha256(t.encode("utf-8")).hexdigest()[:12]

    print(f"seed:-1 #1  {h(s1)}  {s1[:80]!r}")
    print(f"seed:-1 #2  {h(s2)}  {s2[:80]!r}")
    print(f"no-seed #1  {h(d1)}  {d1[:80]!r}")
    print(f"no-seed #2  {h(d2)}  {d2[:80]!r}")
    print()

    a_differs = (s1.strip() != s2.strip())
    b_same = (d1.strip() == d2.strip())
    print(f"(A) two seed:-1 requests DIFFER : {'YES' if a_differs else 'NO (varying did NOT take effect)'}")
    print(f"(B) two no-seed requests IDENTICAL: {'YES' if b_same else 'NO (engine is NOT seed-pinning by default)'}")
    print()
    if a_differs and b_same:
        print("VERDICT: matches #7497 hypothesis — default pins one seed; seed:-1 opts into variety. PASS for #7498.")
    elif a_differs and not b_same:
        print("VERDICT: no default pin observed here — #7497 symptom did not reproduce on this build/config.")
    elif not a_differs:
        print("VERDICT: seed:-1 had no effect on this build/config — #7498 opt-in not active here.")


if __name__ == "__main__":
    main()
