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
  one that hangs is given up on 45 s after it began (`ADV_PENDING_MAX`). Only
  that first fetch is waited for: once it has failed with nothing to serve, the
  later tries run in the background.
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
    nothing remembered), or leaves the country out, it counts as that
    government's Level 4 everywhere the guide applies one, as with the list in
    hand: no stays, map, tours, fare search link or month-table fares;
    `data-nostay`; marked in every `/api/advisories` answer. Once the list is
    in hand (fetched or remembered) and rates the country, it decides and the
    pin says nothing. No new wording, and nothing names who says it. To review
    it, with every list in hand (no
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
  Canada's levels are read back at every boot, before the first request, and
  asked for again 10 s later: the other two fill their gaps from the copy in
  hand without waiting.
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

## Canada's data: two lists, and the page files one request a minute

Global Affairs Canada moved its open data on 2026-12-09, but only half of what we
use. There are two lists now, on two hosts, and neither stands in for the other:

| | what it decides | where |
|---|---|---|
| **new list** | Canada's levels, and the date beside them, everywhere on the site; in the newsletter the levels, where the US list has a gap | `www.international.gc.ca/opendata/data/v2/countries` (`advisories.CA_FEED`) |
| **old list** | which page files to read, whether our copy is current, "as of 9 Dec", `built` in `/health.json` | `data.international.gc.ca/travel-voyage/index-alpha-eng.json` (`canada.LIST`), beside the page files (`canada.PAGE`) |

The page files hold the full text: the safety notes on the guides and the Safety
table, and the rows of `/health.json` (diseases, Canada's reasons). They and their
list have not been written since that day. The new list goes on, but has only a
summary per country, and dates every one of them later than its file. If those
dates decided what to read, all our copies would count as out of date for good,
and the server would ask a host that cuts us off for 230 files that never change.

- **The new list is an ordinary feed**, like the US's and Germany's (section
  above): every 6 hours and after each boot, three tries in 25 seconds, the copy
  in hand while it fails. It says nowhere how old it is: its `date-created` is the
  moment it was asked for. Its dates are of the last edit to a page, not of a
  change of level.
- **Rolling back past it** (to 70e6584 or older) puts the old list's levels back,
  those of 9 Dec. For a country whose level Canada has moved since, that and
  coming forward again are each recorded as a change, and `/do-not-travel` shows
  the wrong day: check those countries in `advchg:ca` and `advlvl:ca` (Upstash).
- **If Canada says where the full text is now:** put the pages' address in
  `canada.PAGE` and the list that dates them in `canada.LIST`. If that is the new
  list (`advisories.CA_FEED`), the two are one again: `canada.fetch_list` refuses
  it as it is (it doesn't say when it was written, and by its dates every page
  would be read every day), so it needs another day to go by; check that a page
  carries the same `friendly-date` as its row, and that `watchouts.from_feed` and
  `build_health.add_page` can read it, then rebuild the committed copies (below).

The rest of this section is about the page files. Everything the server asks their
host for goes through `fxtracker/canada.py`.

- **Its host cuts us off when we ask too much.** From Render's log of Dec 17 to
  24, 2026: the weekly health refresh at two pages a second was cut off after 12
  to 220 pages, four times a day; pages 5 seconds apart were cut off at about
  the 13th. So 5 seconds is safe from a Mac (236 pages went through on
  2026-12-23) but not from Render, and that refresh was a proven trigger. Cut
  off means no connection at all, to anything there, for anything from minutes
  to many hours. Whether asking meanwhile makes it last longer isn't known.
- **Their list decides what to read.** It says when each country's page was last
  published, and the page carries the same date. A copy with that date is
  Canada's current page, whatever its age, and isn't asked for again; one with
  an older date is. By the page's own date, not by when we read it: the files
  can stand still for weeks while the website goes on (from 2026-12-09), so a
  copy read yesterday can be older than a page dated last week.
- **The line:** one request a minute at most, one try each. The list first (at
  boot, then every 6 hours), then pages a reader opened, then changed pages, the
  highest levels first (93 of them on 2026-12-01: an hour and a half), then the
  safety net: every page once in 21 days even if its date never moved. That is
  about 28 lists and 80 pages in a week when nothing changes. A page that fails,
  or is still older than the list says, is asked for again after an hour, then 2,
  4, up to a day, behind the pages not yet tried. A minute is a guess with a wide
  margin, not a known limit.
- **When Canada refuses** (no connection, a timeout, a 429, or four other errors
  in a row) nothing is asked for 30 minutes, then an hour, doubling to 6, until
  the list, which goes first, gets an answer. With no copy of the list at all it
  is tried every 10 minutes.
- **What readers get:** always the copy in hand, at once. A page Canada has
  changed since goes out dated (`"as_of"`, "as of 9 Dec" on the guide: the day
  Canada had written its files when we read it) and `no-store` until the line has
  read the new one. After a day without a word from Canada every note is dated,
  by the day the last list came. Only a country with no copy
  anywhere waits, 10 seconds at most, four of those a minute, and gets
  `"failed": true` at once while Canada refuses. The guide and the Safety table
  then say Canada's notes couldn't be loaded, with a link to its own advisories.
- **A frozen list:** when Canada hasn't rewritten that list for over 7 days,
  every note says "as of" the day it did, since our copy matches a file that
  may be behind its website. It goes away with the next list. To drop this date,
  and only this one, `canada.FROZEN_DAYS = None`.
- **Copies:** each country's notes in Upstash (`wo:<ISO>`, 120 days) and in the
  committed `fxtracker/watchouts_seed.json`; the health rows in `health:doc` and
  `public/health.json`; their list in `ca:pages` (30 days; the levels are in
  `advmem:ca`). All read once at boot, before the first request. A 404 or a page
  without notes never replaces a copy that has some, nor one without health advice
  a country's row in `/health.json`; a list of under 150 countries, old or new, is
  no list. A copy the old list doesn't confirm is no longer shown at 30 days: the
  guide then says the notes couldn't be loaded.
- **`built` in `/health.json`** ("Health notes: …, as of" on /safe-and-cheap) is
  the day Canada wrote the old list its rows are current under, not the day we read
  them. It stays put while the list is frozen or a changed page is unread. The
  West Nile notes in it (ECDC, CDC) have their own date, and are read weekly.

**If Canada stops answering:** nothing to do for 30 days. Don't restart the
server: that costs one more request and helps nothing. The guides, the lists and
the Health column go on from the copies. But the notes have a deadline: 30 days
after the date in the log's last `page files' list of` line. A server started
later than that, by a deploy too, starts without that list, and drops every note
read over 30 days ago, "Avoid all travel" lines included, on every guide. (With
no such line at all since the deploy, it is 30 days after the committed copies
were read, 2027-01-22, restart or not.) Before then, point `canada.LIST` and
`canada.PAGE` at the new files, or rebuild the committed notes from a machine
Canada answers (below), which gives them 30 days more. To see what the server is
doing, in Render's log:

```
[canada] levels: 229 countries, the newest page dated 2026-12-23
[canada] page files' list of 2026-12-24 14:00 UTC: Canada generated it 2026-12-09 12:40 (Ottawa), 15 days ago; 0 of 229 countries have changed since our copies
[canada] no answer for cta-cap-jo.json after 20s (URLError: …timed out…); asking for nothing for 30 min
[canada] Canada answers again
[canada] JO: ValueError (a page without notes); the copy kept stays
[canada] JO: a page without a date; its file was written 2026-12-24 07:00
```

The first is the new list landing, the second the old one, which also comes at
boot for the one storage remembered; a new date in it after a freeze is where to
look for how many pages the line has to read. No such line for a day means that
list isn't landing (for the new one, `[refresh] advisories ca failed` says why). The
last two for many countries mean Canada has moved or changed its page files, and
the parser needs a look; nothing on the site is lost meanwhile.

**The committed copies** matter only with nothing stored. Changing
`build_health.py`, `advisories.py` or `westnile.py` drops the stored health rows
(their code tag), and changing what `watchouts.from_feed` returns needs
`watchmem.VERSION` raised, which drops the stored notes: the server then starts
from the committed file and reads what changed since, one page a minute. To
rebuild them, from a machine Canada answers (about 20 minutes each, a page every 5
seconds; either stops by itself and leaves the file alone if Canada does):

```bash
/usr/bin/python3 scripts/build_watchouts_seed.py
/usr/bin/python3 -m fxtracker.build_health
```

Tests, no network: `scripts/test_canada_line.py` (what is asked, and when; a week
simulated), `scripts/test_watch_memory.py`, `scripts/test_health_doc.py`.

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
  or one that ends "NOT COMPLETE", goes on from there when run again. Its last
  line says when Canada last wrote its data files, and how many countries its
  website has changed since: weeks ago means the check compared our copy with an
  old one, not with what travel.gc.ca says today.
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
