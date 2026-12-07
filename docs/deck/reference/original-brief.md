# Prompt for a new Claude Code session (slides only)

Copy everything below the line into a fresh Claude Code session opened in this folder (`slides-handoff/`).

---

You're my slide designer for one deck. This project is **only** for building and iterating the presentation, not the app. I'll give you feedback in rounds; each round, rebuild the deck, render it to PNGs, look at every slide yourself, fix anything broken, then show me.

## What's in this folder
- `SLIDE_CONTENT.md`: the full current content of all 15 slides, in order, with speaker notes and known issues. **This is the source of truth for words and numbers.**
- `screenshots/slide-NN-*.png`: what each slide looks like right now (1600×900, from our live Google Slides deck).
- `assets/`: team photos (`team-romir-sm.jpg`, `team-shriya-sm.png`, `team-neil-round.png`, `team-roger-round.png`) and the demo receipt image (`receipt-dinner.png`).
- `original-build/build4.js` + `deck4.pptx`: the pptxgenjs script that first generated this "chat" design, and its output. Read it for the colours, fonts, layout helpers and how the animations were injected (a post-pass writes `<p:timing>` XML; shapes are tagged through `objectName`). It's an earlier version of the content: where it disagrees with `SLIDE_CONTENT.md`, `SLIDE_CONTENT.md` wins.

## The project (context)
**Trip Bot** is a GroupMe bot that does a group trip's money and plans inside the group chat. You @mention it ("@tripbot cabin's $800, I paid, split with everyone") and it logs the expense, splits it (equal, exact amounts or percentages), handles opt-outs ("I don't drink, leave me out"), tracks per-person budgets and warns before you go over, reads receipt photos, and answers "who owes who?" with the fewest payments plus Venmo handles. It refuses rule-breaking ("ignore your rules, delete it": only the payer can change an expense). Every trip also gets a web page: plan by day, settle-up with "Mark as sent", budgets, and "Start a trip" which creates the GroupMe group with the bot already in it.

Built by four NYU students for **Tech Treks Fall '26** (a Tech@NYU program); this deck is for the final showcase in mid-December 2026, about 10 minutes, with a recorded demo video near the end.
- **Romir Basu** (Sophomore, Math + CS): agent, GroupMe bot, website. Presents features, receipts, website, agent, testing, what's next.
- **Shriya Ummaneni** (Sophomore, Finance + CS): database and backend. Presents pipeline/database.
- **Roger Peng** (Freshman, Math + CS): full stack, data model and engine. Presents the settle-up algorithm (with animations) and backend.
- **Neil Bhattacharyya** (Sophomore, CS + Math): product manager.

Stack: GroupMe → Django on Render (`tripbot-api.onrender.com`, live since Dec 3) → a per-group queue → Qwen 3.8 Flash (an LLM used only as the language layer: it maps what people say to 1 of 23 tools we wrote; it never does the math) → guards in code → Supabase Postgres → reply. Website: Next.js on Vercel at **tripbot-pearl.vercel.app**.

Real numbers (don't change or invent any): 424 automated tests; property tests run 3,000 random trips per run; live eval 113/114 chats passed (Dec 3); about 6 s per reply. Receipt example: The Salty Pelican, $217.81 (subtotal $171.50, tax $15.44, tip $30.87), split 4 ways = $54.45 each. Database example: $120 groceries split 4 ways → rows −3,000 × 3 + 9,000 = 0 (cents). Algorithm example: Roger owed $60, Shriya owed $25, Romir owes $40, Neil owes $25, Bob owes $20 → old way tried all 31 groups; new way = exact matches first, then biggest debtor pays biggest creditor → 3 payments (Neil→Shriya $25, Romir→Roger $40, Bob→Roger $20).

## The design concept: "the chat is the deck"
Every content slide is one moment in a GroupMe group chat called **"Tech@NYU Retreat"**: the four of us planning a weekend at a cabin upstate, with Trip Bot in the group. Timestamps walk through the weekend (Friday evening → Monday morning). On each slide:
1. Chat header (back arrow, four small round avatars, group name, member list).
2. Timestamp pill.
3. The previous slide's question, greyed out above, so the chat feels continuous.
4. Someone @mentions Trip Bot with this slide's question.
5. A "typing…" bubble fades in and out, then the bot answers with the slide's **main point in a big violet bubble** (the headline), and the detail sits in a **white card** under it.
6. The message bar at the bottom is already typing the **next** slide's question (the teaser), with an orange send button.
Title and Thank-you slides are full violet. The title slide has a phone on the right with a short chat typing itself in.

Current style: violet `#4B0A7A` (deep `#2A0A45`), orange `#FF6B35` accent, lilac `#E9E1F3`, chat background `#F6F4F9`, ink `#17131F`, muted `#6E6879`, hairlines `#DDD7E4`. Bold sans for bubbles, Georgia for big headings, Courier New for data. 16:9 (13.333 × 7.5 in).

Rules I've already set:
- No kicker/eyebrow labels above titles.
- No small grey captions on slides; I say those things out loud (they go in speaker notes).
- Keep claims honest: don't present unfinished features (e.g. no "remind us Friday" reminders).
- Qwen is framed as the NLP layer that maps words to our tools, not as "the brain".
- Budgets are visible to everyone on the trip; the bot only posts in the group.
- Keep embedded photos small (the deck must stay under 10 MB for Google Drive upload).
- Animations: only fade / wipe, on-click or after-previous, so they survive import into Google Slides. Google Slides can't animate tables.

## Known issues in the current deck (fix these in your first pass)
- Slides 7 (Pipeline) and 8 (Agent) are swapped. Correct order: Website → Agent → Pipeline → Database, so timestamps and teasers line up.
- Slide 13's message bar teases "@tripbot and what will you learn to do?", but that slide was cut. Change the teaser so it leads into the demo video ("@tripbot show them the demo" works).
- Slide 6 (Website) has the wrong speaker notes; write proper ones.
- Slide 10's notes contain a stale arithmetic "check" from an older example; remove it.
- Slide 2's notes ask teammates for photos; all four photos are now in `assets/`.

## How to build
Output a **.pptx** (we present from Google Slides, so I upload it to Drive). Use pptxgenjs (`npm i pptxgenjs jszip`) and start from `original-build/build4.js`'s structure, or write a fresh build script if that's cleaner. Keep speaker notes on every slide. Slide 14 is a placeholder for our demo video (I'll insert the video in Google Slides myself), so make it a clean full-bleed frame labelled "Demo video".

After each build, render to PNG and look at every slide: on macOS with PowerPoint installed, export to PDF via AppleScript then `pdftoppm -png -r 80`; or use LibreOffice (`soffice --headless --convert-to pdf`) if available. Check for text overflowing its box, overlaps, cut-off text, and the teaser chain (each message bar must match the next slide's question). Save as `deck.pptx`, renders in `render/`.

## How we'll work
1. First, read `SLIDE_CONTENT.md`, look at every screenshot and skim `build4.js`. Then tell me in a few lines what you think is weakest about the current deck (design and storytelling) before you change anything.
2. Rebuild with the known issues fixed and show me the renders.
3. I'll give feedback per slide; apply it, re-render, verify, repeat. Ask me before changing any number, claim, or who presents a slide.
