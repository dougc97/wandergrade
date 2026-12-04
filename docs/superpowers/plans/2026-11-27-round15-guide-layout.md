# Round 15 — guide layout: "Top things to do" first + two free columns — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On every guide, "Things to do in X" (with the 🧳/✨ buttons) sits right under the photos, and the logistics below it flow as two free columns from 900px — with no layout shift and the Dec 1 email untouched.

**Architecture:** Pure re-placement of existing blocks in `public/index.html`, a split of `renderActivity` into the things-to-do block and a new What's-in-season block, and server stand-ins (`fxtracker/guide_sizers.py`, `.gsizer` pattern, `holdSizer`) so every moved block has its drawn height from the first paint. Builds on branch `r15/guide-columns` (efa5198 two free columns, d592971 GB-nations fare hold), merged up to the latest main first.

**Tech Stack:** stdlib Python server (`server.py`, `fxtracker/`), one front-end file `public/app.js` (ship `app.min.js` via `scripts/build_min_js.py`), `public/styles.css`; tests are `scripts/test_*.py` (some run JS under `jsc`); headless CLS tools in `scripts/dev/` (`split_cls.mjs`, `wikicache.mjs`).

**Spec:** `/Users/doug/Desktop/Claude Workspace/docs/specs/2026-11-27-guide-things-to-do-first-design.md` (approved 2026-11-27, "ok, your calls sound good"), plus round 15's approved two-free-columns design as recorded in commit efa5198's message.

## Global Constraints

- CLS never worse than main (= the branch's merge base after Task 1): cold loads, slow (150 ms, 1.6 Mbps) and fast, US / DE / GB readers (saved From and first-visit geo), 390 / 768 / 900 / 1000 / 1280, top and scrolled 2000, PLUS the first reader of an origin after a server restart; medians of 3 loads; repeat anything worse 3 more times.
- Stand-in height == drawn height for every moved block on all 190 guides at 390 / 768 / 1000 / 1280.
- Phone (below 900px) reading order = DOM order = screen-reader order: photos → things to do → 🧳/✨ → jump buttons → visa → safety → weather chart → 📊 month-by-month fold (closed) → What's in season → fares + FX → Where to stay + insurance.
- The month table stays in the page's HTML (folded), because it is what Google reads for "best time to visit X".
- `#ssrGuide` (crawler block) stays last in the card; never add an h1 to it.
- Never touch `drawMap`, `startGlobe`, `drawGlobe`. No class name starting ad/adv/sponsor/banner/promo.
- Dec 1 USD email byte-identical (`scripts/digest_golden/usd_sha256.json`); all 10 editions' renders unchanged.
- Commits as Doug <291570524+dougc97@users.noreply.github.com>, message ends `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`; never push; rebuild `app.min.js` + `.sha256` after any app.js edit.
- /usr/bin/python3 only; no requests to wandergrade.com, the onrender host, prf.hn/hostelworld, stay22, booking.com, travelpayouts; Wikimedia only via `scripts/dev/wikicache.mjs`; one headless Chrome at a time.
- Minimal on-page text (Doug's design direction): no new explanatory sentences; ⓘ for detail.

## Review Focus

1. A reader whose travel month differs from the server's (`?vmn=`, a month-bar click, a local date in another month): What's in season's tags change wording ("in season" / "not in Mar") — the block must not change height. → Task 4 test `season_height_month_independent`.
2. A guide whose activities have NO resolvable photos, or photos that fail to load: rows must keep the same height as with photos. → Task 2 test `thumb_slot_fixed`.
3. Countries where bookings are unknown at first paint (advisories still loading) or "do not travel": the Viator tours button inside the things-to-do block must not appear/disappear with a shift. → Task 2 test `tours_held_like_stays`.
4. Long country names at 900-1000px ("the Democratic Republic of the Congo", "Saint Vincent and the Grenadines", "the United Kingdom"): heading + two buttons on one line must wrap the heading, never overlap or push the buttons to a second line inconsistently between stand-in and drawn. → Task 3 test `buttons_heading_long_names`.
5. In-app guide switch (pick another guide in the selector) and Back/Forward: the moved blocks re-render without leaving the previous guide's content or height behind. → Task 5 headless check `inapp_switch`.

---

### Task 1: Bring r15 up to date and commit the docs

**Files:**
- Modify (merge): everything the merge touches, chiefly `public/styles.css`, `public/index.html`, `fxtracker/guide_sizers.py`, `server.py`, `public/app.js`, `scripts/test_guide_grid_order.py`
- Create: `docs/superpowers/specs/2026-11-27-guide-things-to-do-first-design.md`, `docs/superpowers/plans/2026-11-27-round15-guide-layout.md` (copies of the workspace files)

**Interfaces:**
- Produces: branch `r15/guide-columns` containing the latest main (which contains r13 late-shifts: `{{FM_PICK}}`, `data-fmy/fmn`, `.guidefares[hidden]` display:none and the `margin-top: 14px` FX-gap rule from ec3456d).

- [ ] **Step 1:** `git fetch` the local repo; merge into `r15/guide-columns` the newest of: `origin/main`, or `r13b/ship` if origin/main does not yet contain commit ec3456d. Resolve conflicts keeping both intents: r15's `.lcol`/`.gcol` wrappers and holds, late-shifts' `{{FM_PICK}}` before `.farecol`, its FX-gap rule (re-check it inside r15's `.gcol` flex column, where margins no longer collapse through `.farecol`), its fare-strip holds.
  Known conflicts (found by the r13b gate's static merge check): (1) `server.py` `_fare_strip_hint` — main replaced its body with `return _fare_strip_known(DEFAULT_ORIGIN, iso) is True`; d592971's England/Scotland/Wales fix (look rows up by `iso[:2]`) must move INTO `_fare_strip_known` (key `iso[:2]`) so `_fare_strip_others` agrees — keeping d592971's old body would list every cached origin in `data-fmn` for GB-ENG/SCT/WLS and `_FM_PICK` would drop the room for readers whose strip draws. (2) `scripts/test_guide_grid_order.py`: r15's PHONE list and `.lcol`/`.gcol` grouping check must allow `{{GUIDE_VISA_ALT}}` (inside `.lcol`) and `{{FM_PICK}}` (inside `.gcol`) — both expand to `<template>`/`<script>` only. The FX-gap rule on main is now the single selector `#tab-guide[data-fm] .farecol:not(.loading) > #guideFares[hidden] ~ #guideFx { margin-top: 14px; }` (d483a66); it stays right inside `.gcol`.
- [ ] **Step 2:** Rebuild `app.min.js`; run ALL `scripts/test_*.py` one by one, parity USD and `--all`, `build_min_js.py --check`. Expected: all pass. Then a CLS pair for the merge itself: `/guide/croatia`, geo DE (first visit), 1280×900 and 390×844, slow, scrolled 2000, merged branch vs main: not worse.
- [ ] **Step 3:** Copy the spec and this plan into `docs/superpowers/`; commit "Merge main into r15/guide-columns; add round 15 spec and plan".

### Task 2: "Things to do in X" moves under the photos, held from first paint

**Files:**
- Modify: `public/index.html` (move `<div id="actDetail" class="bestdetail">` to directly after `#guideHero`; drop the `🎒 What to do` button from `nav.guidejump`, which now follows the things-to-do block)
- Modify: `public/app.js` `renderActivity(iso)` (≈11774): drop the What's-in-season half (moved in Task 4); keep heading, profile chips, Top things to do list, Viator tours button, summary line, visited tag
- Modify: `public/app.js` `loadActivityThumbs` (≈11840): fills slots that already have their size
- Modify: `fxtracker/guide_sizers.py`: add `acts(iso, name_in_text, no_bookings)`; `server.py`: new token `{{GUIDE_ACTS}}` inside `#actDetail`, filled wherever `GUIDE_STAY` is (same Level 4 / no-bookings rules)
- Modify: `public/styles.css`: `.actthumbslot` fixed box; `#actDetail:empty` per-width holds for in-app guides; from 900px `.actlist` in two columns
- Test: `scripts/test_guide_grid_order.py`, new `scripts/test_acts_standin.py`

**Interfaces:**
- Produces: `guide_sizers.acts(iso: str, name_in_text: str, no_bookings: bool) -> str` — `_wrap(iso, inner)` markup identical in structure and text to what `renderActivity` draws (heading h2, chips, h3 "🎒 Top things to do", `ul.actlist` rows each with a fixed `span.actthumbslot`, the tours block present/absent by the same rule as the stays stand-in, summary line); `#actDetail` keeps its id and class.

- [ ] **Step 1: Write the failing tests.** In `test_guide_grid_order.py`: the served guide's card order is `#guideHero`, `#actDetail`, `nav.guidejump`, `.guidegrid`, …, `#ssrGuide` last; `nav.guidejump` has exactly `data-go="bestDetail"` and `data-go="guideStay"`. New `test_acts_standin.py`: for all 190 guides, `guide_sizers.acts` text and structure equal `renderActivity`'s output run under `jsc` with the same activities.json row (follow `test_stay_place.py`'s stand-in-equals-drawn approach); `thumb_slot_fixed`: `.actthumbslot` has a fixed `width: 84px; height: 58px` (the `.actthumb` size) in every media range and a row with an empty slot measures the same height as one with an image (headless, 3 guides, 390 and 1280); `tours_held_like_stays`: the tours block is in the stand-in exactly where the stays stand-in is served, and hidden-until-known keeps its room.
- [ ] **Step 2:** Run them; expected FAIL (order, missing `acts`, slot not fixed).
- [ ] **Step 3:** Implement. Empty slot look *(Doug-approved family: like the postcard's flag fallback)*: a soft tint box (`color-mix(in srgb, var(--green) 10%, var(--soft))`, radius 8px) with nothing in it; the image fades in over it. Two columns from 900px: `.actlist` as a 2-column grid (row order left-to-right, top-to-bottom), stand-in identical.
- [ ] **Step 4:** Run the tests; expected PASS. Then the hand-off: `ssrSpan`/`releaseSsrRoom` (app.js, near renderGuide ≈3030 and below) were tuned for the activities sitting right above `#ssrGuide`; with the activities held by their own stand-in, re-derive the hand-off so the crawler block's room is released once (two frames after the activities settle), the newsletter box never moves for a reader at/over/past it, and update the jsc hand-off cases in `test_guide_grid_order.py` to the new neighbour (`act.previousElementSibling` is no longer the rule over the activities).
- [ ] **Step 5:** Rebuild min.js; all tests; commit "Guide: Things to do right under the photos, held from the first paint".

### Task 3: The 🧳 / ✨ buttons join the things-to-do block

**Files:**
- Modify: `public/index.html` (`#guideAI` leaves `.guidegrid`; wrap `#actDetail` + `#guideAI` in `<div class="actwrap">`; DOM order `#actDetail` then `#guideAI`)
- Modify: `public/styles.css` (from 900px `.actwrap` places `#guideAI` at the right end of the "Things to do in X" heading line, the heading reserving the buttons' width so long names wrap the heading; below 900px `#guideAI` follows the list; remove r15's `#guideAI { grid-row: 1; grid-column: 2 }` and the 50%-width button rule where it no longer applies; r15's grid loses its AI cell: right column = `.gcol` from row 1)
- Modify: `fxtracker/guide_sizers.py` `ai()` docstring/sizes if the heading-line placement changes its one-row/two-row rule; `public/app.js` `renderGuideAI` (≈8614) only if markup must change
- Test: `scripts/test_guide_grid_order.py`

**Interfaces:**
- Consumes: Task 2's `#actDetail` position.
- Produces: `.actwrap` (no `ad*` prefix) containing `#actDetail`, `#guideAI`.

- [ ] **Step 1: Failing tests:** served order `#guideHero`, `.actwrap` [`#actDetail`, `#guideAI`], `nav.guidejump`, `.guidegrid`; `.guidegrid` no longer contains `#guideAI`; the r15 `top ==` check becomes `[("div.lcol", ["#guideVisa", "#guideSafety"]), ("#bestDetail", None), …]` with `.gcol` starting at row 1; `buttons_heading_long_names`: headless at 900, 1000, 1280 for CD, VC, GB-ENG, US, JP — the buttons' boxes never overlap the heading's text box and sit on the heading's first line, stand-in and drawn identical.
- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3:** Implement; re-tune the `.gcol`/`.lcol` holds for the grid without the AI row (re-measure the advisory/chart medians as efa5198 did, all 190 guides at 1280 and 1000).
- [ ] **Step 4:** Run; expected PASS. Rebuild min.js; all tests; commit "Guide: trip and AI buttons beside Things to do".

### Task 4: What's in season moves under the weather chart's month table

**Files:**
- Modify: `public/index.html` (new `<div id="guideSeason" class="guideseason">{{GUIDE_SEASON}}</div>` right after `{{GUIDE_MONTHS}}`, so phones read chart → month table → in season; from 900px the grid places it at the foot of the LEFT column, under the weather chart (and, after Task 4b, under the folded month table) beside `.gcol` — the spec's "left: visa → safety → weather → fold → in season")
- Modify: `public/app.js`: new `renderGuideSeason(iso)` drawing the "🗓️ What's in season …" heading + `.seasrow`s exactly as `renderActivity` did (zone markers, "not in <month>" wording kept); called wherever `renderActivity` was, and on travel-month changes
- Modify: `fxtracker/guide_sizers.py`: add `season(iso, month)`; `server.py`: fill `{{GUIDE_SEASON}}` for the guide month the grades use (`guide_lines.guide_month(today)`); `public/styles.css`: `#guideSeason:empty` holds; from 900px `.seasrow`s in two columns
- Test: new `scripts/test_season_standin.py`, `scripts/test_guide_grid_order.py`

**Interfaces:**
- Produces: `guide_sizers.season(iso: str, month: int) -> str` (`_wrap` markup == `renderGuideSeason`'s for that month); `renderGuideSeason(iso: string) -> void`.

- [ ] **Step 1: Failing tests:** stand-in == drawn (jsc) for all 190 guides at the server month; `season_height_month_independent`: headless at 390 and 1280 on JP, TH, IS, AU — the block's height for every month 1-12 equals the stand-in's (the row count is the country's whole seasonal list, only tag words change; if a tag's wording wraps differently, fix the CSS so `.seasrow` tag text never changes the row height, e.g. a fixed-width tag); phone order `{{GUIDE_MONTHS}}` → `#guideSeason` → `.farecol`; from 900px (headless, EG and JP at 1000 and 1280) `#guideSeason`'s left edge equals `#bestDetail`'s, and its top is below the chart's bottom (Task 4b then puts the fold between them).
- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3:** Implement; delete the `.actgrid` two-up layout (no longer used) and its test pins.
- [ ] **Step 4:** Run; expected PASS. Rebuild min.js; all tests; commit "Guide: What's in season under the month table".

### Task 4b: The month-by-month table folds away under the weather bars

**Files:**
- Modify: `fxtracker/render_guide.py` `month_table()` (≈640): wrap the table, its caption and hazard lines in `<details class="monthfold" id="when-to-go"><summary>📊 Month-by-month data</summary>…</details>` (keep the `#when-to-go` anchor and the `<tr id="january">…` row ids; no `ad*` class names); the summary is the only thing drawn closed
- Modify: `public/index.html`: an inline ES5 script right after `{{GUIDE_MONTHS}}` (like `_GUIDE_HOLD`) that sets the fold `open` before first paint when `location.hash` is `#when-to-go` or a month id
- Modify: `public/app.js`: wherever app.js shows/hides the served table on an in-app country switch, act on the fold; `public/styles.css`: summary styled like the guide's other small pill buttons (`.guidejump button` look), the opened table fitting the left column from 900px (as it fits 360px on a phone)
- Modify: `public/styles.css` grid placement from 900px: chart → fold → `#guideSeason` at the foot of the left column (Task 4), month table no longer a full-width row
- Test: `scripts/test_guide_grid_order.py`, `scripts/test_month_table*.py` / whichever tests pin `month_table` (grep `month_table`, `when-to-go`)

**Interfaces:**
- Consumes: Task 4's `#guideSeason` placement.
- Produces: `details.monthfold#when-to-go` closed by default, rows in the DOM.

- [ ] **Step 1: Failing tests:** served guide HTML for all guides with a table: the table sits inside a closed `details.monthfold` whose `summary` text is "📊 Month-by-month data"; all 12 `<tr id=month>` present in the HTML; headless `hash_opens`: `/guide/japan#march` at 390 and 1280 loads with the fold open and the March row scrolled into view, CLS not worse than `/guide/japan#march` on the base; `fold_closed_height`: at 390/1000/1280 the closed fold's height equals the stand-in's (no shift), and opening it is a user action (excluded from CLS).
- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run; expected PASS; Dec 1 email byte-identical (the newsletter doesn't use month_table — prove with goldens); rebuild min.js; all tests; commit "Guide: month-by-month table folds away under the weather bars".

### Task 5: Measure everything, then the gap and order checks

**Files:**
- Modify: `scripts/dev/split_cls.mjs` if it needs the new ids; scratch output only under the session scratchpad
- Test: headless runs (no new repo test unless a check is cheap to keep)

- [ ] **Step 1: CLS table** (Global Constraints matrix) for egypt, japan, portugal, thailand, morocco, ethiopia, afghanistan (Level 4), saudi-arabia (no stays), england, croatia; branch vs a git archive of the merge base; report medians and every worse case with repeats.
- [ ] **Step 2: Stand-in == drawn sweep**, all 190 guides × 390/768/1000/1280 for `#actDetail`, `#guideAI`, `#guideSeason`, plus the existing blocks.
- [ ] **Step 3: `inapp_switch`:** Japan → Croatia → Back → Forward via the selector at 390 and 1280: no leftover content, 0 console errors, no layout shift outside 500 ms of the input.
- [ ] **Step 4: Gap table** as efa5198 measured it (blank under the shorter column, all 190 guides at 1280 and 1000, main vs branch) and the 10 worst.
- [ ] **Step 5:** Screenshots at 390 and 1280 of JP and EG top half (scratch only); commit any tool tweaks "Round 15 checks".
