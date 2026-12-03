# Reply speed: tuning pass (Dec 3, 2026)

Branch `latency-tuning/romir`. Same model (`qwen3.8-flash`, thinking on), same prompt rules. All 43 scenarios
(38 old + 5 new receipt ones), 2 runs each, **main and this branch run side by side at the same time** so server load
is the same for both (`tests/out/lat/ab.sh`).

| | main | this branch | change |
|---|---|---|---|
| Runs passed | 84/86 | 84/86 | same |
| Seconds per turn, mean | 9.16 | **6.44** | −30% |
| Median | 8.34 | **5.94** | −29% |
| Slowest 10% (p90) | 13.61 | **10.45** | −23% |
| Receipt-photo turns, mean | 12.94 | **8.75** | −32% |
| Model calls per turn | 3.15 | **1.85** | −41% |
| Tokens per turn | 33,649 | **19,882** | −41% (cost too) |

Failures: main missed `edge_receipt_photo` (logged before asking) and `ex8` (wording); the branch missed `ex7b`
(asked a question it didn't need to; 9/9 on a rerun of the opt-out scenarios) and `ex8` (same wording check).

## Where the time went

Every model call costs at least ~1.2 s before it does anything (the endpoint is in Singapore; ~0.3 s of that is
network), ~2 s with our 10k-token prompt. Thinking is short (median ~45 reasoning tokens), so **the number of calls
is what matters**, not thinking. A typical turn on main made 3 calls:

1. thinking call → `log_expense`
2. thinking call → the confirmation written as **plain text** (never delivered), then a runner nudge
3. thinking call → the same text again, via `send_message`
4. no-thinking call → "Posted ✅" (nothing)

## What changed

- **`send_message(last: true)`** ends the turn once it's sent, skipping the "done" call (~1.4 s).
- **Tool results after a change say "confirm with send_message"** (`REPLY_HINT`), so the model sends instead of
  writing plain text.
- **Plain-text replies are delivered** on a turn someone @mentioned the bot, when nothing was sent yet: in every live
  case it was the reply itself, and the nudge only got the same words back ~2 s later. It's stored in history as a
  `send_message` call, so a "Confirm?" in it still counts next turn. Notes to itself ("No reply needed", "Posted")
  are not sent. Off with `QWEN_DELIVER_STRAY=0`; `QWEN_END_ON_LAST=0` turns off the `last` flag.
- **Receipt reader:** compact one-line JSON (fewer output tokens) cut a read from 3–7 s to ~2–2.6 s; several photos
  are read in parallel. The old prompt's example total ($217.81) leaked: the OCR model "read" it off a blurry
  receipt. Now a blurry receipt says "a receipt, but the total couldn't be read: ask for the amount". Totals given
  as text ("$115.57", "86,40") parse.
- **Opt-out guard:** someone who opted out of a category but is named in exact amounts or percentages is asked
  first (enforced in the runner, like the payer and leader guards).

## New receipt scenarios

`edge_receipt_categories` (gas → TRANSPORT, bar tab → DRINKS, "Priya paid"), `edge_receipt_two_photos`,
`edge_receipt_euro` (EUR receipt on a USD trip, comma decimals), `edge_receipt_unreadable` (blurry: ask, then log the
typed amount), `edge_receipt_followup` (photo with no split; the answer a turn later still logs it). Photos are in
`tests/fixtures/photos/`.

## Tried and not used

- `qwen-vl-ocr` for receipts: 0.7–1.6 s, but it swapped quantities and prices, dropped item prices and got tax wrong.
- Thinking off everywhere (earlier `tests/out/nothink`): 5.2 s/turn but twice the failures.

## Next ideas

- A Model Studio key in a US region would save ~0.2–0.3 s per call from Render (Oregon); needs a new key.
- The second call of a change turn (writing the confirmation) could run without thinking; untested.

Measure: `.venv/bin/python scripts/latency.py <transcript folder> ...` (per-call timing is in the transcripts now).
