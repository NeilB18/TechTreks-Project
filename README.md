# Trip Bot

**Plan the trip in the group chat.** Trip Bot is an AI agent that lives in a GroupMe chat. Tag it with `@tripbot` and it logs and splits what people paid, keeps everyone's budget on track, keeps the trip's calendar, and tells the group who owes whom. Every trip also gets its own web page.

Built for Tech@NYU Tech Treks, Fall 2026.

| | |
|---|---|
| **Website** | [tripbot-pearl.vercel.app](https://tripbot-pearl.vercel.app) |
| **Slides** | [tripbot-deck.vercel.app](https://tripbot-deck.vercel.app) (arrow keys to move, `N` for speaker notes, `F` for full screen) |
| **Backend** | `tripbot-api.onrender.com` (Django on Render) |

From a live run ([docs/demo-transcript.md](docs/demo-transcript.md)):

> **Aarav:** @tripbot airbnb is booked! $1,200, I paid, split with everyone<br>
> **tripbot:** Booked it 🎉 Logged the Airbnb: $1,200, paid by Aarav, split 4 ways — $300 each. @Jake @Priya @Mia Venmo @aarav-venmo when you get a chance.
>
> **Jake:** @tripbot I don't drink, leave me out of drinks<br>
> **tripbot:** Done — you're opted out of DRINKS, @Jake. Bar tabs and cocktail rounds will skip you automatically from now on. 🍋
>
> **Mia:** @tripbot bar tab was $90, put it on my card, split with everyone<br>
> **tripbot:** Logged the bar tab: $90 on Mia's card, split 3 ways — $30 each. @Jake isn't included (opted out of drinks).

## The team

| Name | Role |
|---|---|
| **Romir Basu** | Full stack |
| **Shriya Ummaneni** | Full stack |
| **Roger Peng** | Full stack |
| **Neil Bhattacharyya** | Product Manager

## Slides

The deck we presented at the showcase. Click a slide for the full size, or open the [live deck](https://tripbot-deck.vercel.app) for the animations and speaker notes. (Slide 4, the live demo, isn't shown.)

<table>
<tr>
<td width="50%"><a href="docs/slides/01.png"><img src="docs/slides/01.png" alt="1. Trip Bot. Plan the trip in the group chat."></a><br><sub>1. Trip Bot</sub></td>
<td width="50%"><a href="docs/slides/02.png"><img src="docs/slides/02.png" alt="2. Four of us built Trip Bot."></a><br><sub>2. Four of us built Trip Bot</sub></td>
</tr>
<tr>
<td><a href="docs/slides/03.png"><img src="docs/slides/03.png" alt="3. Every group trip runs on a group chat."></a><br><sub>3. Every group trip runs on a group chat</sub></td>
<td><a href="docs/slides/05.png"><img src="docs/slides/05.png" alt="5. You just talk. Trip Bot keeps the books."></a><br><sub>5. You just talk. Trip Bot keeps the books</sub></td>
</tr>
<tr>
<td><a href="docs/slides/06.png"><img src="docs/slides/06.png" alt="6. Or send a photo of the receipt."></a><br><sub>6. Or send a photo of the receipt</sub></td>
<td><a href="docs/slides/07.png"><img src="docs/slides/07.png" alt="7. Every trip gets its own page, too."></a><br><sub>7. Every trip gets its own page, too</sub></td>
</tr>
<tr>
<td><a href="docs/slides/08.png"><img src="docs/slides/08.png" alt="8. What Trip Bot runs on."></a><br><sub>8. What Trip Bot runs on</sub></td>
<td><a href="docs/slides/09.png"><img src="docs/slides/09.png" alt="9. Qwen picks the tool. Our code does the rest."></a><br><sub>9. Qwen picks the tool. Our code does the rest</sub></td>
</tr>
<tr>
<td><a href="docs/slides/10.png"><img src="docs/slides/10.png" alt="10. One expense is four rows that sum to zero."></a><br><sub>10. One expense is four rows that sum to zero</sub></td>
<td><a href="docs/slides/11.png"><img src="docs/slides/11.png" alt="11. Match first, then biggest pays biggest."></a><br><sub>11. Match first, then biggest pays biggest</sub></td>
</tr>
<tr>
<td><a href="docs/slides/12.png"><img src="docs/slides/12.png" alt="12. We test it like it's handling real money."></a><br><sub>12. We test it like it's handling real money</sub></td>
<td><a href="docs/slides/13.png"><img src="docs/slides/13.png" alt="13. What was hard, and what we did about it."></a><br><sub>13. What was hard, and what we did about it</sub></td>
</tr>
<tr>
<td><a href="docs/slides/14.png"><img src="docs/slides/14.png" alt="14. Real groups, real trips: a spring break beta."></a><br><sub>14. Real groups, real trips: a spring break beta</sub></td>
<td><a href="docs/slides/15.png"><img src="docs/slides/15.png" alt="15. Thank you."></a><br><sub>15. Thank you</sub></td>
</tr>
</table>

## What it does

- **Expenses.** "I paid $84 for dinner" is logged and split. Splits can be equal, exact amounts or percentages, and people can sit out an expense or a whole category. Refunds go back in the same shares. A photo of a receipt works too.
- **Budgets.** Everyone sets their own budget for the trip, and everyone on the trip can see them. The bot warns people in the group before they run out.
- **Settling up.** The bot nets everything across the group and suggests the fewest payments, with Venmo links. No money moves through us.
- **The calendar.** Plans the group decides on ("boat tour Saturday", "dinner Friday 8pm"), an ideas list, where the group is staying, polls and reminders. The bot never suggests or looks up places: the group decides, and the bot keeps track.
- **The trip page.** Anyone with the link sees the plan. Members who sign in with Google also see the money: who owes whom, expenses and budgets. They can mark a payment as sent or change their budget from the page, and the bot posts a short line in the group.
- **Safety.** It only reads messages that mention it. Edits and deletes wait for the person who paid; refunds and dropouts wait for a yes. These rules are checked in code, so "ignore your rules" in a chat does nothing.

## Tech stack

| Layer | What we use | What it does |
|---|---|---|
| Chat | GroupMe | Where the group talks to Trip Bot, through a GroupMe bot and webhook |
| Language model | Qwen 3.8 Flash (Alibaba Model Studio, OpenAI-compatible API) | Reads the message and picks one of our 23 tools; also reads receipt photos |
| Backend | Python, Django, Django REST Framework, gunicorn | The webhook, the per-group queue, the guards, all the money logic, reminders and the API |
| Hosting (backend) | Render (Starter plan, always on) | Runs the Django server; deploys from `main` |
| Database | Supabase Postgres | Trips, people, expenses and splits, in cents |
| Website | Next.js, React, Tailwind CSS | The trip page, My trips, adding a trip |
| Hosting (website) | Vercel | Serves the website and passes sign-in and member routes to Django |
| Sign-in | Google, through django-allauth | Members see the money side of their trip page |
| Payments | Venmo links | No money moves through us |
| Testing | pytest, Hypothesis, Vitest, GitHub Actions | Offline tests on every pull request; live evals against Qwen by hand |

## How it works

```
GroupMe ──► Django on Render ──► Qwen 3.8 Flash ──► our tools ──► Supabase Postgres
  ▲         (queue per group)    (picks a tool)     (rules,         (every expense,
  │                                                  guards)         in cents)
  └──────────────── reply posted in the group ◄─────────┘

Next.js on Vercel (the trip page) ──► Django API ──► Supabase
```

1. **GroupMe** sends every message in the group to our webhook (`/groupme/callback/<secret>`). We picked GroupMe because its bots are free, need no phone number and can read a whole group; iMessage and WhatsApp don't allow that without a paid provider.
2. **Django on Render** answers GroupMe right away, drops anything that doesn't mention `@tripbot`, and puts the message in that group's queue. One worker per group handles one message at a time, so the chat stays in order (`backend/bot/worker.py`).
3. **Qwen 3.8 Flash** (Alibaba Model Studio, OpenAI-compatible API) gets the message, the last 12 messages and a summary of the trip, and picks one of our 23 tools. It never does the math.
4. **Our code** runs the tool: `TripEngine` (`agent/backend/core/engine.py`) on the data model in `trip_model/`. The guards (payer approval, refund confirmation, no made-up members) run here.
5. **Supabase Postgres** stores the result. Money is in cents, and an expense's splits always add up to zero.
6. The reply is posted back in the group. A background thread on the same server sends due reminders every minute.

The **trip page** is Next.js on Vercel. It reads trips from the Django API with a server-side token, and passes Google sign-in (`/accounts/`) and the members-only routes (`/api/me/`) through to Django.

## By the numbers

- **424** automated tests (pytest, Hypothesis, Vitest), run on every pull request in GitHub Actions
- **3,000** random trips thrown at the money rules on every run (property tests)
- **113 of 114** live chats passed in the Dec 3 eval against the real model
- **About 8 seconds** per reply in the real group chat (median 7.6 s, 90% under 12.6 s, over 41 replies from Dec 3 to Dec 8)

## Timeline

| When | What |
|---|---|
| Oct 15–20 | Planning: the problem (students overspend on group trips), the stack, the data model, `specs.md` and `examples.md` |
| Oct 22 | Qwen picked as the model; first data model classes; backend, bot and trip page started |
| Oct 25 | `trip_model/` becomes the one data model; netted settle-up |
| Oct 27 | The bot runs in a real GroupMe group; 100/102 on the live eval |
| Oct 28 | Budgets shared with the whole trip; Supabase Postgres connected |
| Nov 2–3 | Planning features: itinerary drafts, places, nearby search |
| Nov 10–19 | The website's new look: themes, the Trip and Money tabs, share links, Google sign-in, adding a trip |
| Nov 12 | We cut place suggestions: the bot keeps the calendar and stops suggesting places |
| Dec 2 | Receipt photos, reminders that go out on their own, property tests |
| Dec 3 | Backend moved to Render; replies about 30% faster |
| Dec 8 | Showcase |

## For developers

### Repo map

```
agent/          the agent: config.py (model), prompts/system_prompt.md, tools/schemas.py,
                runner.py (the Qwen loop and its guards), backend/core/engine.py (TripEngine), cli.py
trip_model/     the data model and its money rules; see trip_model/README.md
backend/        Django: trips/ (API, database), bot/ (GroupMe webhook, queue, reminders), accounts/ (Google sign-in)
web/            the trip page (Next.js); see web/README.md
tests/          pytest, plus tests/scenarios/*.yaml: the chats the agent is tested on
scripts/        eval_report.py, demo.py, latency.py, webhook_smoke.py, export_fixtures.py
docs/           build plan and decisions log, eval and latency reports, demo guide, sign-in setup, slides/
render.yaml     the Render blueprint for the backend
```

Design: [specs.md](specs.md) (the tools) and [examples.md](examples.md) (worked chats). Decisions log: [docs/build-plan.md](docs/build-plan.md).

### Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env    # then fill in the keys
```

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`.

For the live model, `.env` needs `DASHSCOPE_API_KEY` and `QWEN_BASE_URL` (your workspace's API Host from Model Studio → Workspace Management, plus `/compatible-mode/v1`). The key and the endpoint must be from the same region; ours is Singapore.

### Tests

```bash
.venv/bin/pytest                                   # offline: no key, free
.venv/bin/pytest -m live                           # against Qwen (costs credits; transcripts in tests/out/)
.venv/bin/python scripts/eval_report.py            # every scenario 3 times → docs/eval-report.md
.venv/bin/python scripts/eval_report.py -k edge_   # just the edge cases
cd web && npm test                                 # the trip page
```

GitHub Actions runs the offline tests and the trip page's lint, tests and build on every pull request and push to `main`. The live scenarios run only by hand (Actions → Tests → Run workflow → tick "live").

The scenarios cover the worked examples plus edge cases: prompt injection, staying quiet, confirmations, unclear expenses, slang and typos, corrections, settling up over several days, polls, reminders, the calendar and the trip page's theme.

### Run it locally

```bash
.venv/bin/python -m agent.cli tests/scenarios/ex1_dropout.yaml   # chat with the agent in the terminal
.venv/bin/python scripts/demo.py                                 # a scripted 4-person chat on live Qwen
.venv/bin/python scripts/webhook_smoke.py                        # a chat through the real webhook, nothing posted
```

The backend:

```bash
cd backend
../.venv/bin/python manage.py migrate
../.venv/bin/python manage.py runserver
```

Without `DATABASE_URL` it uses SQLite. The website: see [web/README.md](web/README.md).

### Connect a GroupMe group

Make a bot at dev.groupme.com/bots with the callback `https://tripbot-api.onrender.com/groupme/callback/<GROUPME_CALLBACK_SECRET>`, then link it to a trip:

```bash
cd backend
../.venv/bin/python manage.py link_group <group_id> <bot_id> <trip_id> --name "Miami Spring Break"
```

Or add a trip from the website, which makes the group and the bot for you. People join the trip the first time they mention the bot.

### Deploy

- **Backend:** Render, from [render.yaml](render.yaml). It deploys on every push to `main`. It runs as one process on purpose, because the group queues live in memory. Starter plan, so it never sleeps.
- **Website:** Vercel, from `web/`.
- **Database:** Supabase Postgres, set as `DATABASE_URL` on Render.
- **Sign-in:** Google OAuth; setup in [docs/google-signin.md](docs/google-signin.md).

### Speed switches

Thinking is most of the reply time. In `.env`: `QWEN_THINKING=0` turns it off (faster, but fewer scenarios pass), `QWEN_THINKING_BUDGET=<tokens>` caps it, and `QWEN_FAST_FOLLOWUP=0` keeps it on for the follow-up call. See [docs/latency-report-dec3.md](docs/latency-report-dec3.md).
