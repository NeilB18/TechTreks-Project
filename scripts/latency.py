"""Where a turn's seconds go, from eval transcripts (scripts/eval_report.py --out-dir ...).

    .venv/bin/python scripts/latency.py tests/out/lat/base1 tests/out/lat/budget512

Per folder: pass rate, seconds per turn (mean / median / p90), model calls per turn, and how the time splits
between thinking calls, no-thinking calls and photo reading. Needs transcripts made after per-call timing was added.
"""

import json
import statistics as st
import sys
from pathlib import Path


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else 0


def summarize(folder: Path) -> dict:
    runs = passed = 0
    turns, calls, photo = [], [], []
    for path in sorted(folder.glob("*.json")):
        transcript = json.loads(path.read_text())
        runs += 1
        passed += not any(t.get("failures") for t in transcript)
        for t in transcript:
            if not t.get("seconds"):
                continue
            turns.append(t)
            calls += t.get("calls") or []
            if t.get("photo_seconds"):
                photo.append(t["photo_seconds"])
    secs = [t["seconds"] for t in turns]
    think = [c for c in calls if c.get("thinking")]
    fast = [c for c in calls if not c.get("thinking")]

    def avg(cs, k):
        vals = [c.get(k) or 0 for c in cs]
        return st.mean(vals) if vals else 0
    return {
        "folder": folder.name, "runs": runs, "passed": passed, "turns": len(turns),
        "mean": st.mean(secs) if secs else 0, "median": st.median(secs) if secs else 0, "p90": pct(secs, 0.9),
        "calls_per_turn": len(calls) / max(len(turns), 1),
        "think_calls": len(think), "think_s": avg(think, "seconds"), "think_reasoning": avg(think, "reasoning"),
        "fast_calls": len(fast), "fast_s": avg(fast, "seconds"),
        "prompt_tok": avg(calls, "prompt"), "cached_tok": avg(calls, "cached"),
        "photo_n": len(photo), "photo_s": st.mean(photo) if photo else 0,
    }


def main() -> None:
    rows = [summarize(Path(f)) for f in sys.argv[1:]]
    head = ("folder", "pass", "s/turn mean", "median", "p90", "calls/turn", "think call s", "reasoning tok",
            "no-think call s", "prompt tok", "cached tok", "photo s")
    print("| " + " | ".join(head) + " |")
    print("|" + "---|" * len(head))
    for r in rows:
        print(f"| {r['folder']} | {r['passed']}/{r['runs']} | {r['mean']:.2f} | {r['median']:.2f} | {r['p90']:.2f} "
              f"| {r['calls_per_turn']:.2f} | {r['think_s']:.2f} ({r['think_calls']}) | {r['think_reasoning']:.0f} "
              f"| {r['fast_s']:.2f} ({r['fast_calls']}) | {r['prompt_tok']:.0f} | {r['cached_tok']:.0f} "
              f"| {r['photo_s']:.2f} ({r['photo_n']}) |")


if __name__ == "__main__":
    main()
