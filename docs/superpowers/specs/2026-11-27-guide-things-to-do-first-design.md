# Guide: "Top things to do" first — short design

Status: draft for Doug's OK (2026-11-27). Commit on the round-15 branch as
`docs/superpowers/specs/2026-11-27-guide-things-to-do-first-design.md`.

## Intent (Doug)
A reader first decides whether they want to visit a country; logistics come after. The photos
and "Top things to do" both give the country's feel, so **Top things to do goes right after
the photos**, with the **trip / AI buttons next to it**; **everything else moves down** below it.

## New order (phone = DOM order)
1. Name · grades line (Overall, 💰, 🛡️ Safety, 🌤️, ✈️, 🧳 days) · "Is it cheap?" line — unchanged.
2. Photos — unchanged.
3. **Things to do in X**: profile chips, 🎒 Top things to do (rows with photos), then the
   🧳 Add to trip / ✨ AI buttons.
4. Jump buttons: 🌤️ When to go · 🏨 Where to stay ("What to do" dropped — it's right above).
5. The rest, in today's order: visa, safety detail, weather chart + the folded
   **📊 Month-by-month data** (see below), **🗓️ What's in season**, fares + FX, Where to stay +
   insurance — as round 15's two free columns from 900px (left: visa → safety → weather → fold →
   in season; right: Where to stay + insurance → fares + FX).
6. Crawler block, newsletter box, footer — unchanged.

## Month-by-month table folds away (Doug, 2026-11-27)
Doug: the guide should be pleasant to scroll for ideas; the bare month table (month, avg temp,
rain, weather score, ⚠, fare) is data for those who want it. He picked **"Fold it away"**: under
the weather bars a single **📊 Month-by-month data** button; tapping it opens the table in place.
The table stays in the page's HTML (it is what Google reads for "best time to visit X", the
guides' main search traffic, and why render_guide.month_table exists), collapsed by default
(`<details>`/`<summary>` or equivalent that keeps the rows in the DOM). `/guide/x#march` links
still work: a pre-paint inline script opens the fold when the hash names a month row, so the
row is there to scroll to. The colored weather bars, the fares strip and the FX line stay as they
are. Phones: chart → fold → What's in season. From 900px the fold sits under the chart in the
left column (an opened table fits the column width, as it fits 360px on a phone), What's in
season under it.

## My calls (Doug can overrule)
- **What's in season** leaves the things-to-do block and sits under the weather chart in When to
  go: it's about timing, and "everything else" moves down.
- **Buttons "next to it":** from 900px they sit at the right end of the "Things to do in X"
  heading line (no empty rail beside a long list); on phones they come right after the list
  (see the things, then add the country).
- **From 900px** the Top things to do rows run in two columns so a row isn't stretched across
  1158px with its photo far from its words.
- **Built into round 15** (not a separate round): both reshape the guide and its no-jump holds,
  so one build, one review, one gate. Round 15's two commits so far stay as the starting point.

## Approaches considered
- *Move only the rendered block (chosen):* the block moves in index.html; its height is held from
  first paint by a server stand-in (guide_sizers, like visa/safety/stays) and fixed-size photo
  slots, so nothing under it jumps when activities.json and the photos arrive.
- *Keep the server's crawler block on top and hand off to app.js there:* rejected — index.html
  records that removing it above other content pulled the page up 365-790px (CLS 0.11-0.24).

## Constraints
- CLS never worse than main, cold loads incl. first-reader-after-restart, 390/768/900/1000/1280,
  slow + fast, US/DE/GB readers. Stand-in height == drawn height on all guides.
- The crawler block (`#ssrGuide`) stays last; its hand-off (`ssrSpan`/`releaseSsrRoom`) must be
  re-checked because the activities no longer sit right above it.
- Zone markers (Canada avoid-zone ⓘ on activities), photo de-dupe with the hero
  (`activitySubject`), the Hostelworld/Booking stay logic and the late-shifts fare holds keep
  working. Dec 1 email byte-identical (the newsletter doesn't read the guide page; prove it).
- Phones: reading order = DOM order = the list above; screen readers follow it.

## Left to the builder
Exact stand-in markup, photo-slot sizes, heading-line wrapping of the buttons at 900-1000px,
the in-season block's spacing under the month table, tests (grid order, stand-in == drawn,
jump buttons).
