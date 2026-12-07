# Trip Bot deck: handoff (Dec 7, 2026)

Read this first. It is everything a new person or a new Claude session needs to keep working on the
Tech Treks Fall '26 showcase deck (mid-December, about 10 minutes, demo video near the end).

## What this is
A hand-built HTML/CSS/JS slide deck: 15 slides on a 1920×1080 canvas that scales to any screen.
It uses the same design system as the team's NYU PMC × Speqq case comp deck: Swiss editorial
layout, Geist and Geist Mono, pure black, one blue accent, and every animation waits for a click.
It replaced the earlier pptxgenjs/Google Slides version on Dec 7.

It is **not** a PowerPoint and can't be imported into Google Slides (the animations would be lost).
Present it from Chrome.

## Where it lives in the Trip Bot repo (`TechTreks-Project`)
| Path | What |
|---|---|
| `web/public/deck/` | The deck itself: `index.html`, `style.css`, `motion.js`, `deck.js`, `assets/`. Served by the website. |
| `docs/deck/HANDOFF.md` | This file. |
| `docs/deck/reference/` | The pre-rebuild content doc (`SLIDE_CONTENT.md`), the original brief, and `overview.png` (all 15 slides). |
| `scripts/render_deck.py` | Renders slides to PNG for checking (see below). |

The docs and the script sit outside `web/public/` on purpose: everything in `public/` is published on
the website.

Next.js serves everything in `web/public/` as static files, so:

- locally: `cd web && npm run dev`, then open **http://localhost:3000/deck/index.html**
- live, once deployed to Vercel: **https://tripbot-pearl.vercel.app/deck/index.html**

Notes:
- Use the full `/deck/index.html` address. Next doesn't map `/deck/` to `index.html` by itself.
  If you want `/deck` to work, add a rewrite in `web/next.config.ts`
  (`{ source: "/deck", destination: "/deck/index.html" }`); check the docs in
  `web/node_modules/next/dist/docs/` first, since this Next version differs from older ones.
- `web/proxy.ts` only matches `/accounts/*` and `/api/me/*`, so it doesn't touch `/deck`.
- All paths inside the deck are relative (`assets/…`, `style.css`), so it works from any folder.
- If the repo is public, the team photos in `assets/` will be public too.

## Presenting
- → / Space / clicker / click on the right two-thirds: next click-beat, then next slide.
- ← / click on the left third: back one beat, then back a slide (shown complete).
- **F** fullscreen · **N** speaker notes + timer (R resets it) · **P** print / save as PDF
  (every slide in its final state) · type a number + Enter to jump · `#/7` in the URL opens slide 7.
- Fonts (Google Fonts) and GSAP (jsDelivr) load from CDNs. Offline, the deck still shows every
  slide complete, just without motion. To be safe at the venue, either check the Wi-Fi or download
  `gsap.min.js` and the Geist fonts into the folder and point `index.html` at the local copies.

## Files (in `web/public/deck/`)
| File | What's in it |
|---|---|
| `index.html` | **All the copy**: slide text and speaker notes (`<aside class="notes">`). |
| `style.css` | Design tokens and layout, one section per slide. |
| `motion.js` | One beat script per slide, keyed by the slide's `data-fx`. No copy. |
| `deck.js` | Navigation, scaling, notes panel, print, review aids. |
| `assets/` | Team photos (small, under 210 KB each), the demo receipt, and `demo.mp4` once you add it. |

### How a slide is built
- Each `<section class="slide">` is one slide. `data-fx="name"` picks its beat script in `motion.js`.
- `<span class="ln"><span>…</span></span>` is one headline line; it rises into place on entry.
- `.ask` is the chat message that opens the slide (teammate photo + bubble). `.typing` is Trip Bot's
  typing bubble, shown briefly before the headline (the headline is Trip Bot's answer).
- Elements with `class="fx"` fade in on entry. Elements with `data-beat="1"`, `"2"`, … appear on
  click 1, 2, … Slides with no script just reveal their `data-beat` elements in order.
- A beat script has `prep(slide)` (state before the first click), `beats[]` (one function per click,
  each adds tweens to a GSAP timeline) and `final(slide)` (the complete state, used for going back,
  jumping and printing). If you add a beat, update all three.
- Watch class names: CSS is global, and two slides using the same class (it happened with `.tb` and
  `.zero`) will style each other. Prefix new classes per slide.

### Checking your work
`scripts/render_deck.py` screenshots slides with headless Chrome at 1920×1080 into
`scripts/deck-render/` (git-ignored). Start the website first (`cd web && npm run dev`), then:

```
python scripts/render_deck.py                 # every slide, complete
python scripts/render_deck.py 10:0 10:2 10:5  # slide 10 after 0, 2 and 5 clicks
```

It loads the deck with `?static` (no motion, instant final states) and `?step=K` (open the slide as
if arriving from the previous one, then play K clicks). Those two URL params also work by hand in a
browser. Set `DECK_URL` if the deck isn't at `localhost:3000/deck/index.html`, and `CHROME` if Chrome
isn't found. Look at every render after a change: overflow, overlaps, cut-off text.

## Design rules (the team's standing rules, carried over from the case comp)
- Black `#000`, greys `#ededed` / `#b4b4b4` / `#7b7b7b`, hairlines `#2a2a2a`, panels `#111` / `#222`.
  One accent, blue `#5db2f7`, and it always means Trip Bot. Slide 1 alone is cream `#f5f1e8`.
  (Change the accent in one place: `--accent` in `style.css`.)
- Geist for everything, Geist Mono only for real data (amounts, cents, URLs). Headings weight 600,
  tracking -.03em.
- No eyebrow/kicker labels, no small grey captions, nothing under 20 px on the canvas, no glows,
  gradients or emoji. Detail goes in the speaker notes; we say it out loud.
- One idea per click; nothing auto-plays. Keep transitions short.
- No code names on screen (slide 7 says "Log an expense"; `log_expense` is in the notes).
- Keep claims honest: no unfinished features. Qwen is the language layer that maps words to our
  tools, never "the brain". Budgets are visible to everyone on the trip; the bot only posts in the group.
- Ask the team before changing any number, claim, or who presents a slide.

## The facts (don't change or invent)
424 automated tests · property tests run 3,000 random trips per run · live eval 113/114 chats passed
(Dec 3) · about 6 s per reply. Receipt: The Salty Pelican, $217.81 (subtotal $171.50, tax $15.44,
tip $30.87), 4 ways = $54.45 each. Database: $120 groceries split 4 ways → −3,000 × 3 + 9,000 = 0
cents. Algorithm: Roger owed $60, Shriya owed $25, Romir owes $40, Neil owes $25, Bob owes $20 → old
way checks 31 groups; new way = exact matches first, then biggest debtor pays biggest creditor →
Neil→Shriya $25, Romir→Roger $40, Bob→Roger $20. Stack: GroupMe → Django on Render
(tripbot-api.onrender.com, live since Dec 3) → per-group queue → Qwen 3.8 Flash (1 of 23 tools) →
guards in code → Supabase Postgres → reply. Website: Next.js on Vercel, tripbot-pearl.vercel.app.

## Slides and their clicks
| # | Slide | Presenter | Clicks |
|---|---|---|---|
| 1 | Title (cream): "Trip Bot / Plan the trip in the group chat." | — | next click: the dot floods the screen to black |
| 2 | Team: "Four of us built Trip Bot." | each says their part | none |
| 3 | Problem: "Every group trip runs on a group chat." | — | 1 chat floods, count runs to 400 · 2 Neil adds Trip Bot |
| 4 | Features: "You just talk. Trip Bot keeps the books." | Romir | 1–5 one row each |
| 5 | Receipts: "Or send a photo of the receipt." | Romir | 1 scan + amounts · 2 logged, $54.45 each · 3 same rules |
| 6 | Website: "Every trip gets its own page, too." | Romir | opens on Plan · 1 Settle up · 2 Budgets · 3 Start a trip |
| 7 | Agent: "Qwen maps what you say to what we built." | Romir | 1 words → tool · 2 tool runs, reply · 3 guard refuses |
| 8 | Pipeline: "The reply waits until your data is saved." | Shriya / Roger | 1–5 one step each, reply bubble on 5 |
| 9 | Database: "One expense is four rows that sum to zero." | Shriya | 1 bars grow · 2 they cancel, equation lands |
| 10 | Algorithm: "Match first, then biggest pays biggest." | Roger | 1 balances · 2 old way, 31 groups · 3–5 one payment each |
| 11 | Testing: "We test it like it's handling real money." | Romir | 1–4 one number each (count up) |
| 12 | What was hard | everyone | 1–4 one row each |
| 13 | What's next: "Real groups, real trips: a spring break beta." | Romir | 1–3 path to each milestone · 4 measure / need / build |
| 14 | Demo video | — | 1 the video plays |
| 15 | Thank you | — | none |

## Changes since `reference/SLIDE_CONTENT.md` (Dec 7)
- Order fixed: Website → Agent → Pipeline → Database (it was Pipeline before Agent).
- The message-bar teasers and timestamps are gone; each slide opens with the question instead.
- Slide 4, row 2: was "I don't drink, leave me out" → "Keeps you out of every drinks split". Now
  "I'm vegetarian, leave me out of the meat" → "Leaves you out of any split you opt out of", so it
  reads as covering everyone (diets, not drinking, skipping an activity).
- Slide 6 has real speaker notes (the old ones were copied from another slide).
- Slide 10: the stale arithmetic "check" in the notes is gone.
- Slide 14 opens with "@tripbot show them the demo" and plays the video on a click.
- Illustrative content made up for the deck: the filler chat lines on slide 3 ("who's bringing the
  speaker", "ok i give up", …) and the grey placeholder bars in slide 6's website mock (it shows no
  invented numbers; the only real ones are "Romir → Neil $40" and "Shriya $500").

## To do
1. **Demo video**: save it as `assets/demo.mp4` (keep it compressed; it's served from Vercel).
2. **Team feedback** on each slide (Romir is collecting it).
3. Optional: swap slide 6's mock for real screenshots of the live trip page (put PNGs in `assets/`
   and replace the `.pane` contents), now that the deck lives next to the website code.
4. Optional: bundle GSAP and the fonts locally for offline safety (see Presenting).
5. Optional: link the deck from the website (e.g. a footer link to `/deck/index.html`).
