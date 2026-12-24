# Deploying Wandergrade

Goal: the **monthly email alert runs in the cloud** so it fires even when your
Mac is off. The dashboard hosting is optional (do Phase 2 only if you want to
open the page from anywhere).

---

## Phase 1 — Monthly email alerts via GitHub Actions (free, recommended)

This needs no server. GitHub runs `check.py` once a month on a schedule and
emails you a digest of favorable currencies.

### One-time setup

1. **Create a GitHub repo** (private is fine) and push this folder to it:
   ```bash
   cd "fx-tracker"
   git init
   git add .
   git commit -m "fx-tracker"
   git branch -M main
   git remote add origin https://github.com/<you>/fx-tracker.git
   git push -u origin main
   ```
   (`.gitignore` keeps `state.json` and any secrets out of the repo. `config.json`
   *is* committed — it holds your email address and settings, but **not** the
   password.)

2. **Add your email password as an encrypted secret:**
   - In the repo: **Settings → Secrets and variables → Actions → New repository secret**
   - Name: `FX_SMTP_PASSWORD`
   - Value: your Gmail **App Password** (16 chars)
   - This is encrypted by GitHub and never visible in logs.
   - Also add `FX_SMTP_USER` (the sending address) and `FX_ALERT_TO` (where the
     owner alert goes). CI reads SMTP settings from these env vars because the
     committed `config.json` is blank on purpose; without them the owner-alert
     step skips cleanly and the subscriber digest is unaffected.

3. **Turn email on** in `config.json` (kept blank in the repo — fill in locally,
   never commit a real address):
   ```json
   "email": { "enabled": true, "username": "you@example.com",
              "from_addr": "you@example.com", "to_addr": "you@example.com", ... }
   ```

### Test it immediately

- Repo → **Actions** tab → **Monthly USD favorability check** → **Run workflow**.
- It runs `check.py`; if any watched currency is favorable, you get an email.
- The schedule (`.github/workflows/monthly-check.yml`) then fires automatically
  at **13:00 UTC on the 1st of each month**. Change that cron line to retime it.

> Each run uses a fresh machine, so the 24h/30-day cooldown doesn't carry over —
> which is exactly what you want for a monthly digest: one email per month listing
> whatever is currently favorable.

---

## Phase 2 — Host the dashboard (optional)

Only needed if you want to load the web page remotely (not just locally via
`./run.sh`). The app is a single stdlib Python process, so any container host works.

### Render (easiest)

1. Push the repo (Phase 1, step 1).
2. On [render.com](https://render.com): **New → Web Service → connect the repo.**
3. Render detects the `Dockerfile`. Leave defaults; it sets `$PORT` automatically
   (the server already reads it and binds `0.0.0.0`). Optional: set **Health Check
   Path** to `/healthz` (returns 200 without login).
4. **Add a dashboard login** (since the URL is public): in the service's
   **Environment** settings add `FX_DASH_USER` and `FX_DASH_PASSWORD`. When both
   are set the server requires HTTP Basic Auth on every request; when unset
   (local use) it stays open.
   - *Optional:* add `TRAVELPAYOUTS_TOKEN` (free, from travelpayouts.com) to enable
     the Flight prices tab; without it that tab shows a "not configured" note.
5. Deploy → you get a public URL like `https://fx-tracker.onrender.com`.

> Free Render web services sleep after ~15 min idle and take ~30s to wake on the
> next visit — fine for a dashboard you check occasionally.

Fly.io and Railway work the same way from the same `Dockerfile`.

### Dashboard login (built in)

The dashboard supports HTTP Basic Auth, enforced **only when** both
`FX_DASH_USER` and `FX_DASH_PASSWORD` are set:

- **Set them** for any public deploy (Render env vars, or the tunnel below) so the
  URL isn't wide open.
- **Leave them unset** for local use and the dashboard stays open (no login).

The SMTP password is never exposed either way — it's redacted in the API and read
from `FX_SMTP_PASSWORD`.

---

## Temporary public link via Cloudflare tunnel (no account)

For an instant `https://…trycloudflare.com` URL pointing at the dashboard running
on your Mac. Lives only while your Mac + the server + the tunnel run.

```bash
cd "fx-tracker"

# 1) Cloudflare's official tunnel tool (Apple-Silicon build)
curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-arm64.tgz -o cf.tgz
tar -xzf cf.tgz && chmod +x cloudflared && rm cf.tgz

# 2) Choose a dashboard login
export FX_DASH_USER="doug"
export FX_DASH_PASSWORD="pick-a-password"

# 3) Start the dashboard (with login) in the background
python3 server.py 8000 &

# 4) Open the tunnel — it prints your public https URL
./cloudflared tunnel --url http://localhost:8000
```

Open the printed URL, log in with the user/password from step 2. Press Ctrl+C in
the tunnel window to take it offline. (`cloudflared`/`cf.tgz` are gitignored.)

---

## What runs where

| Piece            | Where                | Always-on? | Cost |
|------------------|----------------------|------------|------|
| Monthly email    | GitHub Actions cron  | ✅ yes     | free |
| Dashboard (opt.) | Render/Fly/Railway   | ✅ yes*    | free tier |
| Local dashboard  | your Mac (`./run.sh`)| only when running | free |

\* free web tiers sleep when idle and wake on request.

## Guide snapshot: refreshes itself daily (manual rebuild is the fallback)

Every guide's title, meta description and server-rendered 💰/🛡️
lines quote two dated figures — the price level vs the US and the advisory
level ("As of Oct 2026") — from one document, served at `/guide-facts.json`.
The server keeps it current itself (`fxtracker/guide_facts.py`):

- **Daily recompute.** On Render (or locally with `GUIDE_FACTS_REFRESH=1`;
  `GUIDE_FACTS_REFRESH_DELAY` sets the first check, default 120 s after boot) a
  background thread checks every 6 h and, once a UTC day, recomputes the
  document from the server's own cached rates and advisories (what
  `/api/rates` and `/api/advisories` serve — in-process, never over HTTP) and
  the PPP table `/ppp.json` serves. It is stored in Upstash
  (`guidefacts:doc`, tagged with a hash of the code and content that make its
  strings), so a restart serves it at once. Log lines start `[guide-facts]`.
- **Previous copy kept** when an input failed (a rates 429 with nothing
  cached), is the cache's stale copy, is dated before the served copy, or
  looks truncated (under 75% of guides with a price figure or 90% with an
  advisory, or more than 3 guides losing one); it retries hourly.
- **Lastmods.** Each guide's sitemap `<lastmod>` is the day its own entry last
  changed (a figure, level, title or description) — a month boundary changes
  every "As of" and so re-dates the guides that print one. `/` and `/data`
  keep `public/content-stamp.txt`.
- **Edge cache.** Guide HTML is edge-cached 5 min, `/guide-facts.json` 10 min
  in browsers: a recompute shows within that.

**Fallback (rare): rebuild the committed copy.** `public/guide-facts.json` is
what a fresh deploy serves until its first check, what any deploy that changes
the title rules or content serves until then (a stored copy from other code is
ignored), and what a server whose inputs stay down keeps serving. Past 90
days its figures drop out, so `scripts/test_guide_meta.py` fails once it is 75
days old (and notes it from day 46). Rebuild it then, or if the logs show
`[guide-facts] … keeping the copy` for days:

```bash
/usr/bin/python3 scripts/parity/parity.py --refresh   # GET-only: production /api fixtures
git checkout scripts/parity/fixture_fl*.json          # keep the two fare fixtures: tests pin fares from them
curl -sf https://wandergrade.com/guide-facts.json -o public/guide-facts.json   # production's own last-changed dates
/usr/bin/python3 scripts/build_guide_facts.py         # same compute as the server, on the fixtures
/usr/bin/python3 scripts/test_guide_meta.py           # lengths, lockstep, attribution, fallback age
```

The curl line is what keeps each guide's real last-changed date (the sitemap's
`<lastmod>`): built over a months-old file, every guide is stamped with
today's. The build prints how many changed; "188 changed" means that line was
missed or failed. Commit `public/guide-facts.json` with
`scripts/parity/fixture_rates.json` and `fixture_advisories.json`, the two
inputs it is computed from, after the whole suite. Then deploy.

## The list pages: `/safe-and-cheap` and `/do-not-travel`

Two server-rendered, JavaScript-free pages (`fxtracker/render_lists.py`;
routes, memo and sitemap entries in `server.py`) built from what the server
already caches: the three advisory feeds, the guide-facts snapshot, climate,
health, the price-level history and, for the dollar column, the cached
`/api/rates` rows (never computed for the page: the server warms them once
~15 s after boot, and the column is left out until they are there). Every
count, row and as-of date is computed at render time; the render is memoized
on the input documents' identity, so a request is a dict lookup. When an
advisory feed is down with nothing cached the page still renders, says which
column is "not loaded", and goes out with `Cache-Control: no-store` so
Cloudflare never keeps the thin copy; a feed whose refresh is failing (the
last good copy served) is noted by its fetch time and sent `no-store` too.
Trailing slashes 301; anything deeper 404s. Tests, no network:
`/usr/bin/python3 scripts/test_list_pages.py`.

## Advisory feeds: when one fails (and the copy kept in Upstash)

The guides draw no stays, map or tours (Hostelworld, Vrbo, Stay22,
GetYourGuide, Viator) where any of the three governments (US, Canada,
Germany) rates the country Level 4 in its own list (`server.py`
`_guide_no_bookings`, app.js `guideNoBookings`). When a feed can't be read:

- **On its way** (the first fetch after a boot): the stays are held without
  the map's box and the guide goes out `no-store` (`dnt_pending` in
  `/api/advisories`). Never for long: a fetch that fails ends it at once, and
  one that hangs is given up on 45 s after it began (`ADV_PENDING_MAX`).
- **Failed** (`dnt_failed`): it says nothing. The lists in hand decide, the
  guides keep their stays, map and tours (Level 4 from a list in hand still
  removes them), and pages are cached as usual. Before round 30 a failed list
  blanked "Where to stay" on every guide: Germany's feed
  (`www.auswaertiges-amt.de/opendata/travelwarning`) has answered automated
  clients with a bot-check page since 2026-12-13, and the first restart after
  that dropped the good copy the server held in memory.
  - **The US list** is the exception: while it isn't in hand, its own levels
    in the guide-facts snapshot (recomputed daily from it and kept in
    Upstash, `fxtracker/guide_facts.py`) stand in for its Level 4s, as they
    already do on `/cheapest`. The guide is served at that snapshot's level
    anyway, so Chad and Uganda (Level 4 to the US alone) keep no stays or
    tours through a US outage.
  - **What a failed list with nothing remembered lets through:** the
    countries only it rates Level 4. On 2026-12-13 (every list working, 26
    countries flagged) that is Venezuela for Canada and Saudi Arabia for
    Germany (live now: Germany fails and production has no stored copy yet);
    Chad and Uganda (US only) and the Palestinian Territories (US and
    Germany) stay covered by the US snapshot. Each gap closes once that
    feed works once after this deploy (its list is then saved), and opens
    again only while storage is down or, at a restart, once the saved copy
    is over 30 days old.
  - **Pinned since round 31** (`server.py` `PINNED_DNT`, Doug 2026-12-14,
    while Germany's feed failed and Canada's hung from Render): that gap is
    closed by hand for Venezuela (`"ca"`) and Saudi Arabia (`"de"`). While
    that government's list is not in hand (on its way, or failed with
    nothing remembered) the country counts as its Level 4 everywhere the
    guide applies one, as with that list in hand: no stays, map, tours, fare
    search link or month-table fares; `data-nostay`; marked in every
    `/api/advisories` answer. Once the list is in hand (fetched or
    remembered) it decides and the pin says nothing. No new wording, and
    nothing names who says it. To review it, with every list in hand (no
    `dnt_failed` or `dnt_pending` in the answer, which a pin would also
    mark), list every country some government rates Level 4 and the US
    doesn't (the US list has its snapshot), `dnt_unlisted` included:

    ```bash
    curl -s https://wandergrade.com/api/advisories | jq -c '[.items[] | select(.dnt and (.dnt | index("us") | not)) | .iso] + (.dnt_unlisted // {} | to_entries | map(select(.value | index("us") | not) | .key))'
    ```

    Each needs a pin. A country Canada and Germany both flag (`["ca","de"]`,
    none on 2026-12-13) needs one, to either: that government's list flags
    it whenever it is in hand. Add a new one; drop one no longer listed
    (harmless while its list is in hand, but it would hold the country
    through an outage).
  - **Every list failed, none on its way, nothing remembered:** no guide
    draws stays or tours, as before round 30 (`/api/advisories` answers 500,
    so the browser has no list to decide by; the server serves no stays
    stand-in and `data-nostay` so nothing collapses under the reader).
- **Remembered** (`fxtracker/advmemory.py`): every good fetch saves that
  government's own list to Upstash as `advmem:us`, `advmem:ca`, `advmem:de`
  (the payload as cached, with its fetch time; about 94, 42 and 41 KB; a
  30-day expiry, renewed by each good fetch: one write per list per 6-hour
  refresh and per boot). When a fetch fails with nothing in hand (a boot
  during an outage), or is still running 43 s after it began (a feed hanging
  on its timeouts: read 2 s before `ADV_PENDING_MAX` so the copy is in by
  then), the server reads that key (time-boxed to 2 s, at most once per 10
  minutes) and serves the copy marked stale, as an old copy in memory is:
  the guide badge's tip keeps its own "fetched" day, and the list pages say
  "refresh failing, showing the copy from … ago" and go out `no-store`. The
  feed is retried every 10 minutes and the first good fetch replaces it.
  The 30 days apply to the stored copy (the key expires, and a copy read
  back older than that is ignored, so after a restart the other lists
  decide); a copy already in memory is served until a good fetch replaces
  it or the server restarts, as an old in-memory copy always has been (no
  age limit on the advisory cache: Top Picks reads it too).
  Never another government's list standing in for one (`fallback_for`).
  Without Upstash (local runs) there is no memory; the rest holds.
- **Logs:** `[adv-memory] de: the list fetched … UTC is in hand (its feed
  failing)`, `[adv-memory] … not saved/not read: …`. Tests, no network:
  `scripts/test_adv_memory.py`, `scripts/test_any_dnt.py`.

## Canada's safety notes: the copy kept for a restart or an outage

The notes on the guides and the Safety table ("Avoid all travel" areas, the
crime and health chips) come from Canada's per-country file
(`data.international.gc.ca/travel-voyage/cta-cap-<iso>.json`), fetched when a
reader or a render needs them and held in memory for 6 hours. On 2026-12-23 a
deploy emptied that memory while the feed hung from Render, and six guides had
no notes for hours. Now (`fxtracker/watchouts.py`, `fxtracker/watchmem.py`):

- **What is kept, and where:** each country's last good notes, in Upstash as
  `wo:<ISO>` (written after a good fetch, only when the notes changed or the
  last write is a day old) and in the committed `fxtracker/watchouts_seed.json`.
  The newer of the two is used. Failed, 404 and empty answers are never kept,
  and while the copy is under 30 days old and has notes, a 404 or a page
  without any counts as a failure (every country in the feed had notes on
  2026-12-23), so files moved or emptied can't blank the guides unseen.
- **For how long:** 30 days; an older copy is ignored. One already in the
  server's memory serves until Canada answers or the server restarts.
- **When it is served:** Canada is asked first, always. A reader waits 2.5
  seconds (the AI prompts are drawn at 3); then, or as soon as the fetch
  fails, `/api/watchouts` answers with the copy plus `"as_of": "YYYY-MM-DD"`,
  the UTC day it was fetched, and goes out `no-store`. An answer without
  `as_of` is Canada's current one. With no copy either: `"failed": true` and
  no notes, after 10 seconds at most.
- **Fetches:** four at once at most, and a failed country is left alone for 10
  minutes. A late answer still replaces the copy. A country a reader is
  waiting for goes first, unspaced. Page renders ask for every guide past its
  6 hours, so theirs are two at once at most, start 5 seconds apart, and stop
  for 10 minutes after any fetch Canada didn't answer (see the limit below).
  The weekly health refresh (next section) takes its turns on that same line,
  after them. A made-up country code is answered empty without asking Canada.
- **Logs:** one line per failure, none on success, which is where to look for
  the cause next time:
  `[watchouts] JO: URLError after 64.5s (<urlopen error timed out>); serving the copy of 2026-12-23 23:05 UTC`
  (or `nothing to serve`). `URLError … timed out` never got a connection;
  `TimeoutError` got one and then no reply. `[watch-memory] …` lines are
  storage or the seed.
- **A limit seen from a Mac** on 2026-12-23: after 13 requests in 20 seconds,
  and again after 10 in 16, Canada's host took no more connections from it
  (for over 13 minutes the first time), while 236 requests 5 seconds apart all went
  through. Very likely the server met the same limit, brought on by its own
  health refresh: overdue since Dec 7, it began 90 seconds after every restart
  and asked every half second. A minute after it was due following the 22:04
  ET restart, Jordan's notes were already the dated copy, and none had
  succeeded since Nov 30. Not proven: Render's logs weren't read. In that
  restart's, `URLError … timed out` lines from about 90 seconds after
  `[health] refresher started`, and a `[health] refresh failed (…)` later,
  would prove it (that version didn't log a refresh's start).
- **Rebuild the seed** before a deploy when it is over two weeks old, from a
  machine Canada answers (about 20 minutes, one request every 5 seconds: faster
  and Canada's host stops answering that machine for a while; a partial run
  leaves the file as it was), and commit it. Also after a change to what
  `watchouts.from_feed` returns, with `watchmem.VERSION` raised so stored
  copies are dropped too:

  ```bash
  /usr/bin/python3 -c "import json,time; t=[e['at'] for e in json.load(open('fxtracker/watchouts_seed.json'))['items'].values()]; print('oldest copy: %.0f days' % ((time.time()-min(t))/86400))"
  /usr/bin/python3 scripts/build_watchouts_seed.py
  ```

Tests, no network: `scripts/test_watch_memory.py`.

## /health.json: rebuilt weekly, one page every 5 seconds

The Health column, the diseases and Canada's reasons come from the same
per-country files. The server rebuilds the document itself once the copy it
serves is a week old (`fxtracker/health.py`, `fxtracker/build_health.py`): it
checks 15 minutes after boot, then every 6 hours.

- **One line to Canada.** The country pages the server asks for while no
  reader is waiting (this refresh's and the page renders' notes) go through
  one line in `fxtracker/watchouts.py`: one request per 5 seconds in all
  (`WARM_GAP`), the renders' first, nothing for 10 minutes after Canada gave
  no answer or a 429 (`WARM_HOLD`). The refresh also leaves the 5 seconds
  after a reader's fetch. Any new background use of that host must go through
  `watchouts.fetch_background` too.
- **Not on that line:** a reader's own fetch, which never waits. So more than
  about ten countries opened within 20 seconds on a server that has just
  restarted (a crawler that runs the page's scripts, say) can still get the
  server cut off; the guides then show the dated copies. Nor is the list of
  advisory levels, which doesn't heed the 10 minutes or start them: one
  request every 6 hours while Canada answers, three tries every 10 minutes
  while it doesn't, more often while the server has no copy of the list.
- **Why so slow:** the limit above. A refresh has some 231 pages to ask for,
  so it takes 20 to 40 minutes, longer while the guides are being crawled.
- **When Canada stops answering:** one try a page, and after four failures in
  a row (or more than five in all) the refresh stops, the copy in hand is
  served on, and the next 6-hourly check starts over. So does a restart in
  the middle of one. It also stops after 2 hours without a turn (`no turn to
  ask Canada in 2 h` in the log): any fetch that fails starts the 10 minutes
  again, so two pages that hang, opened by readers often enough, can hold the
  line for good while the others answer.
- **Logs:** `[health] refresh started …`, then `[health] rebuilt in …` or
  `[health] refresh failed after …`. `"built"` in the live `/health.json` is
  the day of the last good one: over 8 days old means they are failing.
- **Refresh `public/health.json` before a deploy** that changes
  `build_health.py`, `advisories.py` or `westnile.py`, or when it is over a
  week old, and commit it. Such a change makes the server drop the copy it
  stored and serve this file instead, however old. Start from the live copy,
  so its West Nile and any page that fails are the newest there are
  (about 20 minutes, from a machine Canada answers; if Canada stops answering
  it says so and leaves the file as it was):

  ```bash
  curl -sf https://wandergrade.com/health.json -o public/health.json
  /usr/bin/python3 -m fxtracker.build_health
  ```

Tests, no network: `scripts/test_health_pace.py`, `scripts/test_health_doc.py`.

## Guide pages: the other tabs' words served out of line

A `/guide/<slug>` page carries the whole app, and the four tabs it keeps
hidden (Top Picks, Trip, Wander List, Data) held some 620 of its 1,550 served
words, the same on every guide. On guides only, the server serves each of
their text runs as a `<!--tN-->` comment with the strings in one
`<script type="application/json" id="shellText">` (`server.py` `_text_out`),
and app.js `restoreShellText()` puts them back as one of those tabs opens,
before it shows; the hidden Data tab's currency table and "My currency" picker
are drawn when that tab opens (`dataTabDeferred`), and the guide's country
box holds only the country on show until it is first used
(`fillGuideCountries`; `scripts/dev/guide_countries_check.mjs`). Readers see
the same tabs (`scripts/dev/shell_text_check.mjs` compares them with a server
from before,
`scripts/dev/slow_adv_check.mjs` with `/api/advisories` slow to answer);
tests: `scripts/test_guide_meta.py`.

- **Undo:** `FX_GUIDE_TEXTOUT=0` in Render → Environment (the server restarts)
  serves every guide as before, byte for byte, and app.js holds nothing back
  on a page without `#shellText` (`SHELL_TEXT_OUT`), so a guide renders as
  before too: the Data tab's table and picker drawn at landing, the country
  box full (`scripts/dev/shell_text_switch_check.mjs` compares the rendered
  guides with a server from before). Purge `/guide/*` in Cloudflare, or wait
  out the 5-minute edge cache.
- **After a deploy:** purge `/guide/*` in Cloudflare first, or wait 5 minutes:
  until then the edge serves its pre-deploy copy of a guide, with the old
  app.js stamp, and the lines below read 0 marks and no restore. Then a guide
  holds one `#shellText` and 258 marks, the homepage none, and the stamped
  app.js has the restore (with the switch off, the first line reads 0):

```bash
curl -s https://wandergrade.com/guide/japan | grep -o '<!--t[0-9]*-->' | wc -l   # 258
curl -s https://wandergrade.com/ | grep -c 'shellText'                           # 0
curl -s "https://wandergrade.com$(curl -s https://wandergrade.com/guide/japan | grep -o '/app.js?v=[0-9]*')" | grep -c 'function restoreShellText'   # 1
```

## app.js: shipped minified, rebuilt after every edit

`/app.js` serves `public/app.min.js` (301 KB gzipped -> 143 KB), written by
`scripts/build_min_js.py` with a pinned esbuild (run through npx, so Node is
needed on the machine that builds, never on Render) beside
`public/app.min.js.sha256`, the hash of the app.js it was built from. The
server serves the copy only while that hash is app.js's own.

- **After editing app.js:** `/usr/bin/python3 scripts/build_min_js.py`, then
  commit `public/app.js`, `public/app.min.js` and `public/app.min.js.sha256`
  together. `scripts/test_min_js.py` fails until the copy is rebuilt.
- **Forgotten:** app.js goes out as written, never a stale copy, and the log
  says so once: `[min-js] serving app.js as written: app.min.js was built
  from app.js …`. A good boot logs `[min-js] serving app.min.js for /app.js`.
- **Merge conflict in app.min.js:** take either side, then rebuild.
- **Undo:** `FX_MIN_JS=0` in Render → Environment (the server restarts) serves
  app.js as written, under a new `?v=` stamp, so no browser keeps the copy.

```bash
/usr/bin/python3 scripts/build_min_js.py --check   # "app.min.js is current"
```

## Avoid-zone markers: Canada's words beside a place in its zone

A guide place inside one of Global Affairs Canada's regional "Avoid all
travel" blocks (Lalibela, Mount Cameroon, the Pamir Highway's Panj stretch)
carries an ⓘ after its label in "Top things to do" or "What's in season":
"Global Affairs Canada: “…” (travel.gc.ca, checked 2026-10-30)". Canada's
words only, never ours (`fxtracker/avoid_marks.py` says what is marked and
why). The table is the `marks` section of `scripts/stay-skip.json`, beside
the blocks' fingerprints and the stay chips' skips; `public/avoid-marks.json`
is generated from it, and the server's crawler block and app.js both draw
from that file (10 min browser cache, like the other data JSONs).

- **Monthly:** `gen_stay_spots.py --check` lists any marked row whose block
  is new, gone or reworded on Canada's live page, or whose words left it.
  Meanwhile the page drops that quote wherever Canada's live block is in hand
  (the server's cached notes; `/api/watchouts`, whose blocks carry `fp`).
  It takes about 20 minutes, one of Canada's pages at a time 5 s apart
  (Canada's host cuts off an address that asks faster), so run it in the
  background, one run at a time. Pages are kept for 12 h as they land (the
  folder is printed; delete it to read every page afresh): a run cut short,
  or one that ends "NOT COMPLETE", goes on from there when run again.
- **Re-check a row:** read the block on travel.gc.ca, update the `words`
  (Canada's, verbatim: ` … ` only where words are left out, neighbouring
  lines joined by a line break), `fp` and `checked` of every row quoting
  that block, and the block's `fp`, then
  `/usr/bin/python3 -m fxtracker.avoid_marks` and
  `/usr/bin/python3 scripts/test_avoid_marks.py`. Leave
  `scripts/fixtures/gac-2026-10-30` alone: the test holds only rows checked
  that day to it, and a row checked later to the table, its words verified
  on the live feed by the monthly `--check` (the folder's README says how to
  move the offline copies to a new day). Guide HTML changes, so it ships
  like any guide change (the edge cache follows the origin's 5 min).
- **Keyboard:** each ⓘ is a Tab stop whose tip shows on focus, also when Tab
  scrolls the page to reach it: `scripts/dev/zonemark_kbd_check.mjs`.

## Hero photos: Wikipedia titles, a skip list, and the sweep

A guide's hero carousel shows the lead image of each title in
`activities.json[iso].gallery` (up to six), resolved in the browser through
Wikipedia's pageimages API (`wikiIconic` in app.js). Wikipedia's editors
pick those images, so a gallery can quietly acquire a soft phone snapshot.
`public/photo-skip.json` lists file names a review rejected (2026-10: 895
photos viewed, 315 rejected); `wikiIconic` and `scripts/gen_og_images.py`
skip them. When editors swap an image the new file is unknown to the list
and shows.

Where no Wikipedia page leads with a good photo of a place, a gallery entry
can pin one Commons file instead of naming a title:
`{"file": "Lumley Beach Freetown.JPG", "label": "Lumley Beach"}` (the bare
Commons name, no `File:` prefix; `label` is the place, which the scripts use
wherever a title would be read as a name, e.g. the stay spots). `wikiIconic`
hands it to `commonsPhoto`, which reads Commons imageinfo (1600px thumb for
the hero and its size gate, the original for the lightbox) and applies
PHOTO_BAD and the skip list as for a title. A pinned file is our choice
rather than an editor's, so its licence is checked as well: only CC BY or
CC BY-SA (any version or port), CC0 or public domain show, matched on
extmetadata's LicenseShortName/License (`PHOTO_LICENCE_OK`, mirrored by
`scripts/gallery_entry.py`); anything else is left out with one
`console.info` naming the file. The author and licence for the credit line
come back in the same answer, so the credit costs no extra request.
`photo_sweep.py resolve "File:<name>"` shows a candidate with its licence,
and its verdict is recorded like any other file's. Commons can still delete,
relicense or shrink a pinned file, which the site then drops quietly, so
`sweep --changed` and `skip-check` ask Commons about each one and report it.

Rate the hero strip as well as the full frame: the desktop hero is a
1158x300 centre crop, which `resolve` and `sweep` save beside each copy
(`<name>_hero.jpg`, portraits flagged in the batches). A portrait, or a
branch across the subject, can pass whole and fail there (2026-10: Kambadaga
Falls and Ureca beach were pinned, then dropped for exactly that).

- Re-run the review tooling with `scripts/photo_sweep.py` (`resolve`,
  `sweep`, `batches`, `record`, `skip-check`; usage in its docstring; PIL only).
- `scripts/test_photo_skip.py` checks the list and every gallery offline.
- `scripts/dev/cdp.mjs` is the headless-Chrome driver the checks use
  (`CDP_TIMEOUT=50 node cdp.mjs ./script.mjs`); `scripts/dev/ig_story.mjs`
  renders the monthly Instagram-story graphic from the live Top Picks.

## Fare source test (finished)

From 2026-11-26 the server compared Travelpayouts' `aviasales/v3/grouped_prices`
(600 calls a minute) with today's `/v1/prices/monthly`, log only, for 14 days.
Same band on 92% of months, but this month and next read cheaper, so Doug kept
today's source (2026-12-12; readout `flight-shadow-readout-2026-12-12.md` in
the workspace folder beside the repo). Its code was removed in round 28.
