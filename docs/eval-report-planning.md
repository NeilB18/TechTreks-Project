# Agent eval report

- **Model:** `qwen3.8-flash` (thinking on)
- **Date:** 2026-12-02
- **Runs:** 21 (7 scenarios)
- **Overall:** 18/21 runs passed (86%); 6/7 scenarios passed every run

Each run plays a scenario's chat messages to the agent against a fresh fake trip, then checks what it did (tool calls, who it messaged, what changed) and that no budget leaked into the group.

| Scenario | Source | What it checks | Passed | Avg sec / turn | Avg tokens / turn |
|---|---|---|---|---|---|
| `edge_plan_shared_slot` | edge case | A named slot is saved as that slot, and two plans can share one without asking | ⚠️ 0/3 | 15.1 | 41,404 |
| `edge_lodging` | edge case | Where we're staying is saved from chat as written, and anyone can correct it | ✅ 3/3 | 8.0 | 37,260 |
| `edge_no_place_lookups` | edge case | Asked to find or plan places, the bot says in one short line that it doesn't look up places | ✅ 3/3 | 5.9 | 19,834 |
| `edge_plan_idea_to_day` | edge case | Putting an idea on a day uses the idea and takes it off the ideas list | ✅ 3/3 | 11.3 | 40,098 |
| `edge_plan_one_step_at_a_time` | edge case | One thing stays one thing, with no made-up time; no day means the ideas list; questions and chatter save nothing | ✅ 3/3 | 6.0 | 29,251 |
| `edge_plan_remove_important` | edge case | Removing an activity marked important waits for a yes; a plain one goes right away | ✅ 3/3 | 7.1 | 33,355 |
| `edge_plan_same_time` | edge case | Two plans at exactly the same clock time get an "are you sure?", and save on a yes | ✅ 3/3 | 8.2 | 34,474 |

## What went wrong

**`edge_plan_shared_slot`** (0/3)
- message to group must not contain '?': "Added 📝 La Mar for Sunday, Mar 14 lunch — it shares the slot with Versailles Restaurant, so you can split up. Want me to (1×)
- message to group must not contain '?': "Added La Mar to Sunday, Mar 14 lunch — it sits alongside Versailles Restaurant, so nobody's bumped. 🍽️ @Mia who's doing  (1×)
- message to group must not contain '?': "Added La Mar to Sunday, Mar 14 at lunch 🌊 — same slot as Versailles Restaurant, since some of you are splitting up. Want (1×)


Reproduce: `.venv/bin/python scripts/eval_report.py` (transcripts in `tests/out/`).
