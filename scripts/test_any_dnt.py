#!/usr/bin/env python3
"""No stays and no tours where ANY of the three governments says "do not
travel" — from hand-made advisory lists, no network, no server process.

    /usr/bin/python3 scripts/test_any_dnt.py

What it holds the code to:
  * fxtracker/advisories.py own_levels / dnt_for / dnt_sources: a government
    counts for its OWN Level 4 only (a gap it fills in another's list,
    stamped "via", is not read from there: Germany's own list rates Macau 1,
    whatever a stale fill says), a level written "4" is Level 4 and one that
    is no number rates nothing, two rows for one ISO count the most cautious
    (Gaza and the West Bank), a list not in hand is `unknown` and never a
    "no", and a territory a list doesn't rate on its own reads its parent
    there (the Faroes under Denmark, Guernsey and England under the UK)
    while one it does rate keeps its own;
  * server.py: /api/advisories marks every item some government's own list
    rates Level 4 (`dnt`, who says so), whichever list was asked for, names
    the lists not in hand (`dnt_pending`), never touches the cached payload;
    the guide's server render (_render_index) serves no stays stand-in and
    data-nostay for Burkina Faso, Saudi Arabia and Venezuela whichever ONE
    government says Level 4, and for the Faroes when Denmark's is, and
    serves Japan its stays; it writes Canada's and Germany's advisory
    stand-ins beside the US one with each government's level on #tab-guide
    (data-lvca, data-lvde), and the insurance stand-in wherever some
    government's reader gets the line (Burkina Faso: Germany's Level 2; not
    Afghanistan); index.html's first script (under jsc) picks the reader's
    stand-in and level before the first paint; the guide goes out no-store
    while a list is missing (unless one in hand already rules the country
    out); the missing list is fetched in the background, once while in
    flight and once per failure backoff (the real _cached runs, only the
    upstream call is stubbed), its stays stand-in held while in flight
    (no globe box, no-store, `dnt_pending`) for at most ADV_PENDING_MAX
    seconds; once its fetch has failed, or ran that long (`dnt_failed`,
    and no longer `dnt_pending`), the lists in hand decide (round 30,
    2026-12-13: Germany's feed behind a bot-check had blanked every
    guide's stays): Japan and Saudi Arabia (Germany's Level 4 alone) get
    their stays stand-in with the globe box and the tours stand-in, no
    data-nostay, cached as usual, while Burkina Faso (the US's and
    Canada's 4) and the Faroes (the US list's Denmark 4) still get none;
    with the US list failed, the guide-facts snapshot's own US levels stand
    in for its marks (Chad and Uganda, Level 4 to the US alone: data-nostay,
    no stays or tours stand-in, marked in the answer a US reader gets from
    Canada's list), never a gap-fill in the snapshot nor with the US list
    in hand; with every list failed and none on its way, no guide holds
    stays (data-nostay, no stand-ins; /api/advisories answers 500), as
    before round 30, while a list still on its way keeps them held;
  * app.js guideNoBookings (run under jsc on the server's own payloads):
    true for every flagged country under every source the reader picks,
    false for Japan, null (no bookings drawn yet) while the advisories load
    or a list is pending and nothing in hand flags the country (dntSettled:
    worth waiting for unless the fetch failed), and false again, the lists
    in hand deciding, once a list has failed — in the server's round-30
    shape and in the older one (a failed list named in dnt_pending too),
    and true for Chad and Uganda on Canada's list standing in for the US's;
    the stays, the tours button and the Trip tab's links read it —
    renderTripBook, run under jsc, draws Stays and Things to do only where
    it says false and redraws the rows once a pending list lands — and the
    insurance line keeps the reader's own level (guideAdvLevel);
  * round 31 (2026-12-14, server.PINNED_DNT): Venezuela (Canada's Level 4
    alone) and Saudi Arabia (Germany's alone) are held at that government's
    Level 4 while its list is not in hand, failed or pending — data-nostay,
    no stays or tours stand-in, cacheable, marked in every /api/advisories
    answer and true in app.js guideNoBookings and the Trip tab — and the pin
    says nothing once the list is in hand and rates the country, a remembered
    copy included (a Canada that no longer flags Venezuela: its stays back; one
    that leaves Venezuela out: still held); Japan and
    every other guide byte-identical with the pin on and off, and with every
    list in hand nothing changes. Round 30's rule for a failed list's sole
    Level 4 (above, Saudi Arabia standing in for such a country) runs with
    the pin off.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fxtracker import advisories as A  # noqa: E402
import server  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
PARENTS = server.guide_sizers.ADV_PARENT


def item(iso, level, **kw):
    return dict({"iso": iso, "country": iso, "level": level, "level_text": "", "link": "https://x/" + iso}, **kw)


def payload(src, rows):
    return {"items": rows, "count": len(rows), "source": src, "source_name": src}


# --- fixtures ---------------------------------------------------------------------
# Live on 2026-10-19: Burkina Faso US 4, CA 4, DE 2 (Teilreisewarnung); Saudi
# Arabia DE 4 (since 2026-10-11), US 3, CA 3; Venezuela CA 4, US 3, DE 2; Chad
# US 4, CA 3, DE 2. Japan 1 everywhere. Gaza (4) and the West Bank (3) are both
# PS. The US and Canada rate Denmark 4 here (made up) for the Faroes, which
# only Canada rates on its own (1). Macau: a stale gap-fill in the US list says DE 4, while
# Germany's own list says 1 — the fill is not Germany's word.
def lists(us_only=None):
    """The three lists; us_only=(iso, src) moves a country's only Level 4 to
    `src` (the others at 3, or 2 for Germany, which has no 3)."""
    us = [item("AF", 4), item("BF", 4), item("SA", 3), item("VE", 3), item("TD", 4), item("JP", 1), item("GB", 2),
          item("DK", 4), item("PS", 4), item("PS", 3), item("MO", 4, via="de", via_name="de"),
          item("FO", 1, via="ca", via_name="ca")]
    ca = [item("AF", 4), item("BF", 4), item("SA", 3), item("VE", "4"), item("TD", 3), item("JP", 1), item("GB", 2),
          item("DK", 4), item("FO", 1), item("MO", 2), item("PS", 4, via="us", via_name="us")]
    de = [item("AF", 4), item("BF", 2), item("SA", 4), item("VE", 2), item("TD", 2), item("JP", 1), item("GB", 1),
          item("DK", 1), item("PS", 4), item("MO", 1), item("XX", "n/a")]
    out = {"us": payload("us", us), "ca": payload("ca", ca), "de": payload("de", de)}
    if us_only:
        iso, src = us_only
        for s, p in out.items():
            for it in p["items"]:
                if it["iso"] == iso and not it.get("via"):
                    it["level"] = 4 if s == src else (2 if s == "de" else 3)
    return out


# --- advisories.py -----------------------------------------------------------------
P = lists()
own = {s: A.own_levels(p) for s, p in P.items()}
results.append(ok(own["ca"]["VE"] == 4 and "XX" not in own["de"], "a level written \"4\" is Level 4; one that is no number rates nothing"))
results.append(ok(own["us"]["PS"] == 4, "two rows for one ISO: the most cautious (Gaza 4 over the West Bank 3)"))
results.append(ok("MO" not in own["us"] and "FO" not in own["us"] and "PS" not in own["ca"], "a gap-fill (via) is not the list's own rating"))
flags, unknown = A.dnt_sources(P, PARENTS)
results.append(ok(flags.get("BF") == ["us", "ca"] and flags.get("SA") == ["de"] and flags.get("VE") == ["ca"]
                  and flags.get("TD") == ["us"] and flags.get("PS") == ["us", "de"],
                  "who says Level 4, in US-CA-DE order: %s" % {k: flags.get(k) for k in ("BF", "SA", "VE", "TD", "PS")}))
results.append(ok("JP" not in flags and "MO" not in flags and "GB" not in flags and unknown == [],
                  "Japan, the UK and Macau (a stale fill saying DE 4, Germany's own list 1) are not flagged"))
results.append(ok(A.dnt_for("GG", own, PARENTS) == [] and A.dnt_for("GB-ENG", own, PARENTS) == []
                  and A.dnt_for("FO", own, PARENTS) == ["us"] and flags.get("FO") == ["us"],
                  "a territory reads its parent where a list doesn't rate it (the Faroes: the US list's Denmark), "
                  "keeps its own where it does (Canada's 1, not its Denmark 4) (FO %s)" % A.dnt_for("FO", own, PARENTS)))
P2 = dict(P, us=dict(P["us"], items=[i for i in P["us"]["items"] if i["iso"] != "DK"]))
own2 = {s: A.own_levels(p) for s, p in P2.items()}
results.append(ok(A.dnt_for("FO", own2, PARENTS) == [], "no parent in a list: nothing borrowed from another list"))
miss = dict(P, de=None)
f3, u3 = A.dnt_sources(miss, PARENTS)
results.append(ok(u3 == ["de"] and "SA" not in f3 and f3.get("BF") == ["us", "ca"],
                  "a list not in hand is unknown, not a no: Saudi Arabia unflagged, Burkina Faso still flagged by the two in hand"))
f4, u4 = A.dnt_sources({"us": None, "ca": None, "de": None}, PARENTS)
results.append(ok(f4 == {} and u4 == ["us", "ca", "de"], "no list in hand: no flags, all three unknown"))

# --- server.py: the marks /api/advisories serves -----------------------------------
# The upstream fetch itself is stubbed (advisories.get_advisories), so the
# server's own _advisories_payload, _cached and its failure backoff run.
fetched = []
gate = {"mode": "fail", "event": None}


def fake_fetch(src):
    fetched.append(src)
    if gate["mode"] == "slow":
        gate["event"].wait(10)
        return json.loads(json.dumps(lists()[src]))
    raise RuntimeError("offline")


A.get_advisories = fake_fetch
server.flights.is_configured = lambda: False      # no fare warm-up to wait for
NOTES = {"iso": "", "source": "Global Affairs Canada", "watchouts": [], "regional": []}
notes_on = [False]
server.watchouts.cached = lambda iso: dict(NOTES, iso=iso) if notes_on[0] else None


def settle():
    """Let the background fetches started so far finish."""
    for _ in range(200):
        if not server._adv_warming:
            return
        time.sleep(0.02)


def load(P):
    settle()
    now = time.time()
    server._adv_cache.clear()
    server._upstream_fail.clear()
    server._adv_failed.clear()
    server._adv_asked.clear()
    server._adv_refresh_failing.clear()
    for s, p in P.items():
        if p is not None:
            server._adv_cache[s] = (now, p)


load(lists())
dnt = server._adv_dnt()
for s in ("us", "ca", "de"):
    served = server._with_dnt(server._adv_cache[s][1], dnt)
    by = {it["iso"]: it.get("dnt") for it in served["items"] if it.get("iso")}
    results.append(ok(by.get("BF") == ["us", "ca"] and by.get("SA") == ["de"] and by.get("VE") == ["ca"]
                      and by.get("JP") is None and "dnt_pending" not in served,
                      "/api/advisories?source=%s marks BF, SA and VE whoever says it, not JP" % s))
results.append(ok(not any("dnt" in it for p in lists().values() for it in p["items"])
                  and not any("dnt" in it for _t, p in server._adv_cache.values() for it in p["items"]),
                  "the cached payloads are left untouched"))
results.append(ok(server._adv_dnt() is dnt, "memoized while the cached lists are the same objects"))


def page(iso):
    return server._render_index(iso).decode("utf-8")


def tab(html_):
    m = re.search(r'<section class="tab" id="tab-guide"[^>]*>', html_)
    return m.group(0) if m else ""


def block(html_, el):
    m = re.search(r'<div id="%s" class="[^"]*">(.*?)</div>\s*<div id=' % el, html_, re.S)
    return m.group(1) if m else None


for iso in ("BF", "SA", "VE"):
    for src in ("us", "ca", "de"):
        load(lists(us_only=(iso, src)))
        h = page(iso)
        stay = block(h, "guideStay")
        results.append(ok('data-nostay="1"' in tab(h) and stay == "",
                          "%s, Level 4 by %s alone: data-nostay, no stays stand-in (%s, %r)" % (iso, src, tab(h), (stay or "")[:40])))
load(lists(us_only=("SA", "de")))
h = page("SA")
results.append(ok('data-for="SA"' in (block(h, "guideInsurance") or ""), "Saudi Arabia keeps the insurance stand-in (the US level, 3)"))
load(lists())
h = page("JP")
results.append(ok("data-nostay" not in tab(h) and 'data-for="JP"' in (block(h, "guideStay") or ""), "Japan: its stays stand-in, no data-nostay"))
h = page("FO")
results.append(ok('data-nostay="1"' in tab(h), "the Faroes: no stays where a list rates Denmark 4 and not the Faroes (the US list here)"))
load(lists(us_only=("TD", "us")))
results.append(ok('data-nostay="1"' in tab(page("TD")), "Chad, US Level 4 only: data-nostay (it has stay spots)"))

# The advisory stand-in and level for the reader's own government.
def sizers(html_, el):
    return re.findall(r'<div class="gsizer"[^>]*data-for="[^"]*"([^>]*)>', block(html_, el) or "")


notes_on[0] = True
load(lists())
h = page("BF")
results.append(ok(sizers(h, "guideSafety") == ["", ' data-src="ca"', ' data-src="de"']
                  and "Level 4 · Do not travel" in h and "Level 4 · Avoid all travel" in h and "Some regions" in h,
                  "Burkina Faso: the US, Canadian and German advisory stand-ins, Canada's and Germany's marked (%s)"
                  % sizers(h, "guideSafety")))
results.append(ok('data-lvca="4"' in tab(h) and 'data-lvde="2"' in tab(h),
                  "and each one's level on #tab-guide (%s)" % tab(h)))
results.append(ok('data-for="BF"' in (block(h, "guideInsurance") or ""),
                  "Burkina Faso keeps an insurance stand-in: a German-source reader (Level 2) gets the line"))
h = page("AF")
results.append(ok('<div id="guideInsurance" class="afflink"></div>' in h and 'data-lvca="4"' in tab(h) and 'data-lvde="4"' in tab(h),
                  "Afghanistan, Level 4 to all three: no insurance stand-in for anyone"))
h = page("JP")
results.append(ok('data-lvca="1"' in tab(h) and 'data-lvde="1"' in tab(h)
                  and 'data-for="JP"' in (block(h, "guideInsurance") or ""), "Japan: Level 1 to Canada and Germany"))
load(dict(lists(), de=None))
h = page("BF")
results.append(ok(sizers(h, "guideSafety") == ["", ' data-src="ca"'] and "data-lvde" not in tab(h),
                  "Germany's list not in hand: no German stand-in or level (the reader keeps the US one)"))
notes_on[0] = False
CSS = open(os.path.join(ROOT, "public", "styles.css"), encoding="utf-8").read()
results.append(ok('#tab-guide[data-gsrc="de"] #guideSafety > .gsizer[data-src="de"]' in CSS
                  and "#tab-guide[data-gsrc] #guideSafety > .gsizer:not([data-src])" in CSS
                  and '#tab-guide[data-level="4"] #guideInsurance:has(> .gsizer)' in CSS,
                  "styles.css shows the reader's stand-in only and drops the insurance one under their Level 4"))
# index.html's first script, under jsc: a German-source reader on Burkina Faso.
IDX = open(os.path.join(ROOT, "public", "index.html"), encoding="utf-8").read()
m = re.search(r'<script>(\(function\(\)\{try\{var o=localStorage\.getItem\("fx_origin"\).*?)</script>', IDX, re.S)
pre = m.group(1) if m else ""
prog = """
function el(a) { return { a: a, getAttribute: function (k) { return k in this.a ? this.a[k] : null; },
  setAttribute: function (k, v) { this.a[k] = String(v); }, removeAttribute: function (k) { delete this.a[k]; } }; }
const out = {};
for (const [name, src, attrs] of %s) {
  const t = el(attrs);
  var localStorage = { getItem: function (k) { return k === "wg_advsrc" ? src : null; } };
  var document = { getElementById: function () { return t; } };
  %s
  out[name] = t.a;
}
print(JSON.stringify(out));""" % (json.dumps([
    ["bf_de", "de", {"data-level": "4", "data-lvca": "4", "data-lvde": "2"}],
    ["bf_ca", "ca", {"data-level": "4", "data-lvca": "4", "data-lvde": "2"}],
    ["bf_us", "us", {"data-level": "4", "data-lvca": "4", "data-lvde": "2"}],
    ["sa_de", "de", {"data-level": "3", "data-lvca": "3", "data-lvde": "4"}],
    ["xx_de", "de", {"data-level": "2", "data-lvca": "2", "data-lvde": "0"}],
    ["nolist_de", "de", {"data-level": "4", "data-lvca": "4"}],
]), pre)
try:
    pj = json.loads(subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30).stdout)
except Exception as e:
    pj = {"error": str(e)}
results.append(ok(bool(pre) and (pj.get("bf_de") or {}).get("data-gsrc") == "de" and pj["bf_de"].get("data-level") == "2"
                  and pj["bf_ca"].get("data-gsrc") == "ca" and pj["bf_ca"].get("data-level") == "4"
                  and "data-gsrc" not in pj["bf_us"] and pj["bf_us"].get("data-level") == "4"
                  and pj["sa_de"].get("data-level") == "4" and "data-level" not in pj["xx_de"]
                  and "data-gsrc" not in pj["nolist_de"] and pj["nolist_de"].get("data-level") == "4",
                  "index.html's first script: the reader's source and its level before the first paint (%s)" % pj))

# Round 30's rule for a country one list alone rates Level 4, from here to round 31's section below:
# run with the pin off (PINNED_DNT, round 31), Saudi Arabia standing in for any such country no pin
# holds. Replaced, not edited: _adv_dnt's memo keys on the object.
PIN = server.PINNED_DNT
server.PINNED_DNT = {}

# Cache-Control while a list is missing, and the background fetch.
load(lists())
results.append(ok(server._guide_cache("JP") == "public, max-age=300", "all three in hand: the guide is cacheable"))
# Germany's list on its way (the fetch in flight): held, not known.
gate.update(mode="slow", event=threading.Event())
load(dict(lists(), de=None))
fetched.clear()
results.append(ok(server._guide_cache("JP") == "no-store" and server._guide_cache("SA") == "no-store",
                  "Germany's list missing: Japan and Saudi Arabia go out no-store"))
results.append(ok(server._guide_cache("BF") == "public, max-age=300", "Burkina Faso is ruled out by the lists in hand: cacheable"))
for _ in range(5):
    server._warm_adv_lists()
time.sleep(0.1)
results.append(ok(fetched == ["de"], "one fetch for the missing list while it is in flight, however many ask (%s)" % fetched))
served = server._with_dnt(server._adv_cache["us"][1], server._adv_dnt())
results.append(ok(served.get("dnt_pending") == ["de"] and "dnt_failed" not in served,
                  "dnt_pending names the list on its way; it hasn't failed (%s)" % {k: served.get(k) for k in ("dnt_pending", "dnt_failed")}))
results.append(ok('data-nostay' not in tab(page("SA")) and 'data-for="SA"' in (block(page("SA"), "guideStay") or ""),
                  "Saudi Arabia before Germany's list: its stays stand-in stays (held, not known)"))
# The stays' globe box (round 17) only with every list in hand: a block that a pending list later
# drops (none()) drops no more than it did before the globe.
pend = server._guide_sizers("PT", 1).get("GUIDE_STAY") or ""
results.append(ok("staytitle" in pend and "stayglobe" not in pend,
                  "a list on its way: Portugal's stays stand-in without the globe box"))
gate["event"].set()
settle()
results.append(ok("de" in server._adv_cache and not server._adv_dnt()["unknown"], "the list lands in the cache"))
results.append(ok('<div class="stayglobe" aria-hidden="true"></div>' in (server._guide_sizers("PT", 1).get("GUIDE_STAY") or ""),
                  "every list in hand: the stand-in has the globe box"))
results.append(ok('data-nostay="1"' in tab(page("SA")), "and Saudi Arabia's next render knows: data-nostay"))
# Germany's list failing: one fetch per backoff, then no stays drawn at all.
gate["mode"] = "fail"
load(dict(lists(), de=None))
fetched.clear()
server._guide_cache("JP")
settle()
for _ in range(5):
    server._guide_cache("JP")
    server._warm_adv_lists()
settle()
results.append(ok(fetched == ["de"], "a failed fetch is not retried inside its backoff (FAIL_RETRY): %s" % fetched))
served = server._with_dnt(server._adv_cache["us"][1], server._adv_dnt())
# Changed on purpose in round 30 (was: dnt_pending == dnt_failed == ["de"]): a failed list is no
# longer "pending", so a reader's page (and an older app.js, which waits on dnt_pending) doesn't wait.
results.append(ok("dnt_pending" not in served and served.get("dnt_failed") == ["de"],
                  "dnt_failed names it, dnt_pending doesn't: nothing to wait for (%s)"
                  % {k: served.get(k) for k in ("dnt_pending", "dnt_failed")}))
# Changed on purpose in round 30 (was: data-nostay, no stays stand-in, no-store on Japan): the lists in
# hand decide. Live from 2026-12-13 every guide had lost its stays, map and tours this way.
h = page("JP")
stay_jp = block(h, "guideStay") or ""
results.append(ok("data-nostay" not in tab(h) and 'data-for="JP"' in stay_jp
                  and '<div class="stayglobe" aria-hidden="true"></div>' in stay_jp
                  and 'class="guidetours"' in h
                  and server._guide_cache("JP") == "public, max-age=300",
                  "while Germany's fails, Japan gets its stays stand-in with the globe box and the tours stand-in, "
                  "no data-nostay, and is cached as usual (%s)" % tab(h)))
h = page("SA")
results.append(ok("data-nostay" not in tab(h) and 'data-for="SA"' in (block(h, "guideStay") or "")
                  and server._guide_cache("SA") == "public, max-age=300",
                  "Saudi Arabia, Level 4 to Germany alone: with Germany's list failed and nothing remembered, "
                  "the US and Canada (Level 3) decide: its stays"))
h = page("BF")
results.append(ok('data-nostay="1"' in tab(h) and (block(h, "guideStay") or "") == ""
                  and 'class="guidetours"' not in h,
                  "Burkina Faso, Level 4 to the US and Canada: still no stays and no tours"))
h = page("FO")
results.append(ok('data-nostay="1"' in tab(h), "the Faroes: still none where the US list rates Denmark 4 (territory -> parent)"))
results.append(ok(not server._guide_no_bookings("JP") and server._guide_no_bookings("BF")
                  and server._guide_no_bookings("FO") and not server._guide_no_bookings("SA"),
                  "_guide_no_bookings: the lists in hand only"))
gate.update(mode="slow", event=threading.Event())
gate["event"].set()
server._upstream_fail.clear()          # the backoff over
server._warm_adv_lists()
settle()
results.append(ok("de" not in server._adv_failed and not server._adv_dnt()["unknown"]
                  and "data-nostay" not in tab(page("JP")) and 'data-nostay="1"' in tab(page("SA")),
                  "back: the list is in; Japan keeps its stays, Saudi Arabia (Germany's Level 4) loses them again"))
# A fetch that hangs (a feed timing out, 3 x 20 s): held, but only ADV_PENDING_MAX seconds after it
# began; from then on it can't be waited for and the lists in hand decide, as for a failed one.
gate.update(mode="slow", event=threading.Event())
load(dict(lists(), de=None))
fetched.clear()
server._warm_adv_lists()
for _ in range(100):
    if "de" in server._adv_asked:
        break
    time.sleep(0.01)
d0 = server._adv_dnt()
held = (server._dnt_pending(d0) == ["de"] and server._dnt_failed(d0) == []
        and server._guide_cache("JP") == "no-store"
        and "stayglobe" not in (server._guide_sizers("PT", 1).get("GUIDE_STAY") or ""))
server._adv_asked["de"] -= server.ADV_PENDING_MAX      # it began 45 s ago and is still running
d1 = server._adv_dnt()
served = server._with_dnt(server._adv_cache["us"][1], d1)
results.append(ok(held and fetched == ["de"] and "de" in server._adv_warming and "de" not in server._adv_failed
                  and server._dnt_failed(d1) == ["de"] and "dnt_pending" not in served and served.get("dnt_failed") == ["de"]
                  and server._guide_cache("JP") == "public, max-age=300"
                  and '<div class="stayglobe" aria-hidden="true"></div>' in (server._guide_sizers("PT", 1).get("GUIDE_STAY") or ""),
                  "a fetch still running %ds after it began: no longer waited for (dnt_failed), Japan cacheable, the "
                  "globe box back; before that it was held (%s)" % (server.ADV_PENDING_MAX, held)))
gate["event"].set()
settle()
results.append(ok("de" in server._adv_cache and "de" not in server._adv_asked and not server._adv_dnt()["unknown"],
                  "and when it lands it is in hand, its clock cleared"))
APP0 = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()
results.append(ok(server.ADV_PENDING_MAX < 2 + 4 + 8 + 16 + 32 and "2000 * 2 ** n" in APP0 and "if (++n < 5) again()" in APP0,
                  "the server stops waiting (%ds) before app.js's last ask (2+4+8+16+32 = 62 s after its first answer)"
                  % server.ADV_PENDING_MAX))

# The US list failed with nothing remembered (round 30 review): the guide is served at the US level
# of the guide-facts snapshot (data-level), so that snapshot's own US Level 4s stand in for the US
# list's marks (as /cheapest has them, render_cheapest.context) — Chad and Uganda are Level 4 to the
# US alone, and the tip had served them with no data-nostay while app.js, reading Canada's list for a
# US reader (fallback_for), drew their stays and tours. A gap-fill in the snapshot (src "de") is not
# the US's word, and with the US list in hand the snapshot says nothing.
GLOBE_BOX = '<div class="stayglobe" aria-hidden="true"></div>'
REAL_GF = server.guide_facts.get_doc
GF = json.loads(json.dumps(REAL_GF() or {}))
GF.update(TD=dict(GF.get("TD") or {}, adv=4, src="us"), UG=dict(GF.get("UG") or {}, adv=4, src="us"),
          JP=dict(GF.get("JP") or {}, adv=1, src="us"), SA=dict(GF.get("SA") or {}, adv=3, src="us"),
          MO=dict(GF.get("MO") or {}, adv=4, src="de"))
server.guide_facts.get_doc = lambda: GF


def failed(*srcs):
    """Those lists failed, inside their backoff (no background fetch starts)."""
    for s in srcs:
        server._adv_failed.add(s)
        server._upstream_fail[("advisories", s)] = (time.time() + 600, "offline")


gate["mode"] = "fail"
load(dict(lists(), us=None))
failed("us")
d_us = server._adv_dnt()
results.append(ok(d_us["unknown"] == ["us"] and server._dnt_failed(d_us) == ["us"]
                  and d_us["flags"].get("TD") == ["us"] and d_us["flags"].get("UG") == ["us"]
                  and d_us["flags"].get("BF") == ["us", "ca"] and d_us["flags"].get("SA") == ["de"]
                  and "JP" not in d_us["flags"] and "MO" not in d_us["flags"],
                  "the US list failed: its snapshot's own Level 4s flag Chad and Uganda (not Macau's DE gap-fill, "
                  "not Japan), the US still unknown (%s)" % {k: d_us["flags"].get(k) for k in ("TD", "UG", "BF", "SA", "JP", "MO")}))
us_down = server._with_dnt(dict(server._adv_cache["ca"][1], fallback_for="us"), d_us)
US_DOWN = us_down                            # app.js reads it below (guideNoBookings under jsc)
by_down = {it["iso"]: it.get("dnt") for it in us_down["items"]}
results.append(ok(by_down.get("TD") == ["us"] and (us_down.get("dnt_unlisted") or {}).get("UG") == ["us"]
                  and us_down.get("dnt_failed") == ["us"] and "dnt_pending" not in us_down,
                  "and the US reader's answer (Canada's list, fallback_for) carries those marks: Chad on its row, "
                  "Uganda unlisted (%s, %s)" % (by_down.get("TD"), (us_down.get("dnt_unlisted") or {}).get("UG"))))
h = page("TD")
results.append(ok('data-level="4"' in tab(h) and 'data-nostay="1"' in tab(h) and (block(h, "guideStay") or "") == ""
                  and 'class="guidetours"' not in h and server._guide_no_bookings("TD"),
                  "Chad's guide: served at the snapshot's Level 4, data-nostay, no stays or tours stand-in (%s)" % tab(h)))
h = page("JP")
results.append(ok("data-nostay" not in tab(h) and GLOBE_BOX in (block(h, "guideStay") or "")
                  and server._guide_cache("JP") == "public, max-age=300",
                  "Japan keeps its stays stand-in with the globe box, cached as usual"))
gate.update(mode="slow", event=threading.Event())
load(dict(lists(), us=None))
server._warm_adv_lists()                     # the US fetch begins and hangs: on its way
for _ in range(100):
    if "us" in server._adv_asked:
        break
    time.sleep(0.01)
d_pend = server._adv_dnt()
results.append(ok(server._dnt_pending(d_pend) == ["us"] and server._guide_cache("TD") == "public, max-age=300"
                  and server._guide_cache("JP") == "no-store" and "stayglobe" not in (block(page("JP"), "guideStay") or ""),
                  "the US list on its way: Chad already ruled out by the snapshot (cacheable), Japan held (no-store, no globe box)"))
gate["event"].set()
settle()
load(lists())
GF["JP"] = dict(GF["JP"], adv=4)       # a snapshot that says what the US list in hand doesn't
results.append(ok(not server._guide_no_bookings("JP") and "JP" not in server._adv_dnt()["flags"],
                  "with the US list in hand its snapshot says nothing (Japan: the list's 1, not a made-up snapshot 4)"))
server.guide_facts.get_doc = REAL_GF

# Every list failed and nothing remembered (round 30 review): /api/advisories answers 500, app.js's
# guideNoBookings stays null and draws no stays, so the server holds no room for them either (as before
# round 30): a stays stand-in served there collapsed under the reader (Japan at 390, CLS 0.456).
gate["mode"] = "fail"
load({"us": None, "ca": None, "de": None})
failed("us", "ca", "de")
d_all = server._adv_dnt()
h = page("JP")
results.append(ok(server._dnt_failed(d_all) == ["us", "ca", "de"] and server._guide_no_bookings("JP")
                  and 'data-nostay="1"' in tab(h) and (block(h, "guideStay") or "") == ""
                  and 'class="guidetours"' not in h and server._guide_cache("JP") == "public, max-age=300",
                  "every list failed, nothing remembered: Japan gets data-nostay and no stays or tours stand-in (%s)" % tab(h)))
st_all = {}


class _Rec:
    path = "/api/advisories?source=us"

    def _send_json(self, data, code=200, extra=None):
        st_all.update(code=code, data=data)


server.Handler._handle_advisories(_Rec())
results.append(ok(st_all.get("code") == 500, "and /api/advisories answers 500 then (the browser has no list: null, no stays)"))
server._adv_failed.discard("de")            # Germany's fetch still on its way: wait for it, as at a boot
h = page("JP")
results.append(ok(not server._guide_no_bookings("JP") and "data-nostay" not in tab(h)
                  and 'data-for="JP"' in (block(h, "guideStay") or "") and server._guide_cache("JP") == "no-store",
                  "two failed, one on its way: Japan's stays held (stand-in, no-store), not given up"))
load({"us": None, "ca": None, "de": None})
results.append(ok(not server._guide_no_bookings("JP"),
                  "a boot (all three on their way): the stays held, as before"))

# --- app.js guideNoBookings under jsc --------------------------------------------------
APP = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()


def js_fn(name):
    m = re.search(r"^function %s\(.*?^\}" % name, APP, re.M | re.S)
    return m.group(0) if m else ""


def js_const(name):
    m = re.search(r"^const %s = .*?;$" % name, APP, re.M)
    return m.group(0) if m else ""


cases = {}
load(lists())
d = server._adv_dnt()
for s in ("us", "ca", "de"):
    cases[s] = server._with_dnt(server._adv_cache[s][1], d)
load(dict(lists(), de=None))
cases["us_pending"] = server._with_dnt(server._adv_cache["us"][1], server._adv_dnt())
server._adv_failed.add("de")
cases["us_failed"] = server._with_dnt(server._adv_cache["us"][1], server._adv_dnt())
# The shape before round 30 (a failed list in dnt_pending too), as a payload cached across the deploy.
cases["us_failed_old"] = dict(cases["us_failed"], dnt_pending=["de"], dnt_failed=["de"])
server._adv_failed.clear()
cases["us_down"] = US_DOWN
cases["none"] = None
prog = "\n".join([js_const("GUIDE_PARENT"), js_const("ADV_PARENT"), "let advisories = null;",
                  js_fn("advisoryMetaByIso"), js_fn("guideAdvLevel"), js_fn("guideNoBookings"),
                  js_const("dntSettled")]) + """
const C = %s, out = {};
for (const k in C) {
  advisories = C[k];
  out[k] = {};
  for (const iso of ["BF", "SA", "VE", "TD", "UG", "PS", "JP", "FO", "GG", "GB-ENG"]) out[k][iso] = guideNoBookings(iso);
  if (advisories) out[k].settled = dntSettled(advisories);
}
print(JSON.stringify(out));""" % json.dumps(cases)
try:
    js = json.loads(subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30).stdout)
except Exception as e:
    js = {"error": str(e)}
for s in ("us", "ca", "de"):
    r = js.get(s) or {}
    results.append(ok(all(r.get(i) is True for i in ("BF", "SA", "VE", "TD", "PS", "FO"))
                      and r.get("JP") is False and r.get("GG") is False and r.get("GB-ENG") is False,
                      "guideNoBookings, a %s reader: true for BF, SA, VE, TD, PS, FO; false for JP, GG, England (%s)" % (s, r)))
r = js.get("us_pending") or {}
results.append(ok(r.get("BF") is True and r.get("TD") is True and r.get("SA") is None and r.get("JP") is None
                  and r.get("settled") is False,
                  "a list pending: true where a list in hand says 4, null (nothing drawn yet) elsewhere, worth waiting for (%s)" % r))
# Changed on purpose in round 30 (was: SA and JP null, "still null, but settled"): a list whose fetch
# failed says nothing; the lists in hand decide, so Japan and Saudi Arabia (Germany's 4 alone) are false.
for k in ("us_failed", "us_failed_old"):
    r = js.get(k) or {}
    results.append(ok(r.get("BF") is True and r.get("TD") is True and r.get("FO") is True and r.get("SA") is False
                      and r.get("JP") is False and r.get("GG") is False and r.get("settled") is True,
                      "a list whose fetch failed (%s): settled, and the lists in hand decide — false for Japan and "
                      "Saudi Arabia, still true for BF, TD and the Faroes (%s)" % (k, r)))
results.append(ok((js.get("us") or {}).get("settled") is True, "all three in hand: settled"))
r = js.get("us_down") or {}
results.append(ok(r.get("TD") is True and r.get("UG") is True and r.get("BF") is True and r.get("SA") is True
                  and r.get("JP") is False and r.get("settled") is True,
                  "the US list failed, a US reader on Canada's list (fallback_for): true for Chad and Uganda (the US "
                  "snapshot's 4, as the server's page has them), BF and SA; false for Japan (%s)" % r))
r = js.get("none") or {}
results.append(ok(r and all(v is None for v in r.values()), "advisories still loading: null for every country"))

# Who reads it. The insurance line keeps the reader's own level.
ins = js_fn("renderGuideInsurance")
results.append(ok("guideAdvLevel(iso) === 4" in ins and "guideNoBookings(" not in ins,
                  "renderGuideInsurance: the reader's own level, not the any-government flag"))
results.append(ok("guideNoBookings(iso) !== false" in js_fn("renderGuideStay")
                  and "ensureBookingsKnown()" in js_fn("renderGuideStay"),
                  "renderGuideStay: no stays unless guideNoBookings says false"))
act = js_fn("renderActivity")
results.append(ok("const nb = guideNoBookings(iso);" in act and "guideAdvLevel" not in act,
                  "renderActivity: the tours button reads guideNoBookings"))

# The Trip tab's rows under jsc (renderTripBook with its page around it
# stubbed): Stays and Things to do only where guideNoBookings says false, so
# none while a list is pending, and the rows redrawn once the marks land.
TRIP_HEAD = "\n".join([js_const("GUIDE_PARENT"), js_const("ADV_PARENT"), "let advisories = null;",
                       js_fn("advisoryMetaByIso"), js_fn("guideAdvLevel"), js_fn("guideNoBookings"),
                       js_const("dntSettled"), js_fn("renderTripBook")])
TRIP_TAIL = """
const C = %s, out = {};
const host = { innerHTML: "", isConnected: true, querySelectorAll: () => [], querySelector: () => null };
const $ = (id) => (id === "tripBook" ? host : null), esc = (x) => String(x);
const tripMonth = () => ({ flexible: true }), nextMonthKey = () => null, loadWishlist = () => new Set();
let wishlist = new Set(), climate = null, flightsData = null, valueFlightsSettled = true;   // fares known: none
const MONTHS = [], originLabel = () => "the US", countryName = (i) => i, flightSearchURL = () => "f";
const viatorURL = (n) => "https://viator.example/" + n, flagEmoji = () => "", guidePath = (i) => "/guide/" + i;
const advLevelText = () => "", advVia = () => "", insuranceHref = () => "ins", bindTripActions = () => {};
const fareStripOpts = () => ({ cur: "USD", conv: 1 }), ensureFareMonths = async () => null, ensureStayCoords = () => Promise.resolve({});
const fareMoney = (v, cur) => cur + " " + v, MON_ABBR = ["Jan"];
// round 16's route parts (the order switch, handles, legs): drawn and tested in test_trip_order.py
const tripRouteParts = () => ({ sort: "", handle: () => "", leg: () => "", total: "", keep: null }), tripBookAfter = () => {};
const trip = ["BF", "SA", "JP"], loadTrip = () => new Set(trip);
const advisoryByIso = () => { const m = {}; for (const it of advisories.items) if (it.iso) m[it.iso] = Number(it.level) || 0; return m; };
let asked = 0, draws = 0;
const ensureBookingsKnown = () => { asked++; advisories = C.us; return Promise.resolve(C.us); };
const links = () => { const o = {}; for (const iso of trip) {
  const at = host.innerHTML.indexOf('<div class="tbrow" data-iso="' + iso + '"');
  const row = at < 0 ? "" : host.innerHTML.slice(at).split('<div class="tbrow')[1];
  o[iso] = (row.match(/Things to do/g) || []).length + (row.match(/class="tbstay"/g) || []).length;
  if (/triplink tbph/.test(row)) o[iso + "_held"] = true; } return o; };
advisories = C.us; renderTripBook(trip); out.all = links();
advisories = C.us_failed; asked = 0; renderTripBook(trip); out.failed = links(); out.failed_asked = asked;
advisories = C.us_pending; asked = 0; renderTripBook(trip); out.pending = links(); out.pending_asked = asked;
Promise.resolve().then(() => 0).then(() => { out.landed = links(); print(JSON.stringify(out)); });
"""
trip_prog = TRIP_HEAD + TRIP_TAIL % json.dumps({k: cases[k] for k in ("us", "us_pending", "us_failed")})
try:
    tj = json.loads(subprocess.run([JSC, "-e", trip_prog], capture_output=True, text=True, timeout=30).stdout)
except Exception as e:
    tj = {"error": str(e)}
results.append(ok(tj.get("all") == {"BF": 0, "SA": 0, "JP": 2},
                  "renderTripBook, all lists in: Stays and Things to do for Japan only, none for BF or SA (%s)" % tj.get("all")))
results.append(ok(tj.get("pending") == {"BF": 0, "SA": 0, "SA_held": True, "JP": 0, "JP_held": True} and tj.get("pending_asked") == 1,
                  "a list pending: no links for any row yet (the rows still to know held by an invisible pill, not Level 4 BF), and the marks are asked for (%s, asked %s)"
                  % (tj.get("pending"), tj.get("pending_asked"))))
results.append(ok(tj.get("landed") == {"BF": 0, "SA": 0, "JP": 2},
                  "once they land the rows are redrawn: Japan's links, still none for BF or SA (%s)" % tj.get("landed")))
# Changed on purpose in round 30 (was: no links for any row): the lists in hand decide.
results.append(ok(tj.get("failed") == {"BF": 0, "SA": 2, "JP": 2} and tj.get("failed_asked") == 0,
                  "a list failed: Stays and Things to do for Japan and Saudi Arabia, none for Burkina Faso, and "
                  "nothing waited for (%s, asked %s)" % (tj.get("failed"), tj.get("failed_asked"))))

# --- round 31: Venezuela and Saudi Arabia pinned (server.PINNED_DNT) ----------------------------
# From 2026-12-13 Germany's feed answered a bot-check and Canada's hung from Render, and round 30's rule
# (a list not in hand says nothing) let through the two countries only one of them rates Level 4:
# Venezuela (Canada's "Avoid all travel"; US 3, Germany 2) and Saudi Arabia (Germany's Reisewarnung; US
# and Canada 3). Doug: "pin Venezuela and Saudi". While that government's list is not in hand (pending,
# or failed with nothing remembered) the country is its Level 4, through _adv_dnt as the US snapshot
# is; once the list is in hand (fetched, or a remembered copy) it decides.
server.PINNED_DNT = PIN
results.append(ok(PIN == {"VE": "ca", "SA": "de"}, "the pin: Venezuela <- Canada, Saudi Arabia <- Germany (%s)" % PIN))
OTHERS = ("JP", "BF", "TD", "PS", "AF", "GB", "FO")


def no_stays(h):
    return 'data-nostay="1"' in tab(h) and (block(h, "guideStay") or "") == "" and 'class="guidetours"' not in h


def stays(h, iso, globe=True):
    st = block(h, "guideStay") or ""
    return ("data-nostay" not in tab(h) and 'data-for="%s"' % iso in st and 'class="guidetours"' in h
            and (GLOBE_BOX in st) == globe)


def unpinned(fn):
    """fn() with the pin off (and back on after)."""
    server.PINNED_DNT = {}
    try:
        return fn()
    finally:
        server.PINNED_DNT = PIN


def answer(src):
    """/api/advisories?source=src through the real handler: (code, payload, extra headers)."""
    got = {}

    class Rec:
        path = "/api/advisories?source=" + src

        def _send_json(self, data, code=200, extra=None):
            got.update(code=code, data=data, extra=extra)

    server.Handler._handle_advisories(Rec())
    return got.get("code"), got.get("data") or {}, got.get("extra")


def marks(data):
    return {it["iso"]: it.get("dnt") for it in data.get("items") or [] if it.get("iso")}


r31 = {}
# Canada's and Germany's lists failed, nothing remembered: the live state from 2026-12-14 01:16 UTC.
gate["mode"] = "fail"
load(dict(lists(), ca=None, de=None))
failed("ca", "de")
d = server._adv_dnt()
results.append(ok(d["unknown"] == ["ca", "de"] and server._dnt_failed(d) == ["ca", "de"]
                  and d["flags"].get("VE") == ["ca"] and d["flags"].get("SA") == ["de"]
                  and d["flags"].get("BF") == ["us"] and "JP" not in d["flags"]
                  and d["own"].get("ca") == {"VE": 4} and d["own"].get("de") == {"SA": 4},
                  "Canada's and Germany's lists failed: Venezuela held at Canada's Level 4 and Saudi Arabia at "
                  "Germany's, both lists still unknown and failed; Japan not flagged (%s)"
                  % {k: d["flags"].get(k) for k in ("VE", "SA", "BF", "JP")}))
for iso in ("VE", "SA"):
    h = page(iso)
    results.append(ok(no_stays(h) and server._guide_no_bookings(iso) and server._guide_cache(iso) == "public, max-age=300",
                      "%s, its government's list failed: data-nostay, no stays or tours stand-in, cached as usual (%s)"
                      % (iso, tab(h))))
h = page("JP")
results.append(ok(stays(h, "JP") and server._guide_cache("JP") == "public, max-age=300",
                  "Japan keeps its stays stand-in with the globe box and its tours stand-in, cached as usual"))
same = [iso for iso in OTHERS if page(iso) == unpinned(lambda: page(iso))]
results.append(ok(same == list(OTHERS), "every other guide byte-identical with the pin on and off (%s)" % same))
results.append(ok(stays(unpinned(lambda: page("VE")), "VE") and stays(unpinned(lambda: page("SA")), "SA"),
                  "(with the pin off, round 30 alone: Venezuela and Saudi Arabia get stays: the gap it closes)"))
for src in ("us", "ca", "de"):
    code, data, extra = answer(src)
    m = marks(data)
    r31["failed_" + src] = data
    results.append(ok(code == 200 and m.get("VE") == ["ca"] and m.get("SA") == ["de"] and m.get("JP") is None
                      and m.get("BF") == ["us"] and data.get("dnt_failed") == ["ca", "de"] and "dnt_pending" not in data
                      and extra == [("Cache-Control", "no-store")]
                      and (src == "us" or data.get("fallback_for") == src),
                      "/api/advisories?source=%s (Canada and Germany failed): VE marked [ca], SA [de], not JP; "
                      "dnt_failed both, no-store (%s)" % (src, {k: m.get(k) for k in ("VE", "SA", "BF", "JP")})))
# Both lists on their way (a boot's first fetch): already held, the pin rules them out.
gate.update(mode="slow", event=threading.Event())
load(dict(lists(), ca=None, de=None))
server._warm_adv_lists()
for _ in range(200):
    if "ca" in server._adv_asked and "de" in server._adv_asked:
        break
    time.sleep(0.01)
d = server._adv_dnt()
results.append(ok(server._dnt_pending(d) == ["ca", "de"] and d["flags"].get("VE") == ["ca"] and d["flags"].get("SA") == ["de"],
                  "Canada's and Germany's lists on their way: Venezuela and Saudi Arabia pinned (%s)"
                  % {k: d["flags"].get(k) for k in ("VE", "SA")}))
for iso in ("VE", "SA"):
    h = page(iso)
    results.append(ok(no_stays(h) and server._guide_no_bookings(iso) and server._guide_cache(iso) == "public, max-age=300",
                      "%s, its list on its way: data-nostay, no stand-ins, cacheable (ruled out by the pin) (%s)" % (iso, tab(h))))
h = page("JP")
results.append(ok(stays(h, "JP", globe=False) and server._guide_cache("JP") == "no-store",
                  "Japan held as before: its stays stand-in without the globe box, no-store"))
same = [iso for iso in OTHERS if page(iso) == unpinned(lambda: page(iso))]
results.append(ok(same == list(OTHERS), "and every other guide byte-identical with the pin on and off (%s)" % same))
code, data, extra = answer("us")
m = marks(data)
r31["pending_us"] = data
results.append(ok(code == 200 and m.get("VE") == ["ca"] and m.get("SA") == ["de"] and m.get("JP") is None
                  and data.get("dnt_pending") == ["ca", "de"] and "dnt_failed" not in data,
                  "/api/advisories?source=us: VE and SA marked, dnt_pending both (%s)" % {k: m.get(k) for k in ("VE", "SA", "JP")}))
gate["event"].set()
settle()
d = server._adv_dnt()
results.append(ok(not d["unknown"] and d["flags"].get("VE") == ["ca"] and d["flags"].get("SA") == ["de"]
                  and len(d["own"]["ca"]) > 1 and no_stays(page("VE")) and no_stays(page("SA")),
                  "and once they land their own lists say it (Canada's 4 for Venezuela, Germany's for Saudi Arabia)"))
# The list in hand decides: a Canada that no longer rates Venezuela 4, a Germany that lifted its
# Reisewarnung for Saudi Arabia — fetched, or a remembered copy (_adv_recall) whose refresh fails.
gate["mode"] = "fail"


def lifted():
    L = lists()
    for it in L["ca"]["items"]:
        if it["iso"] == "VE":
            it["level"] = 3
    for it in L["de"]["items"]:
        if it["iso"] == "SA":
            it["level"] = 2
    return L


for how in ("fetched", "remembered"):
    load(lifted())
    if how == "remembered":
        for s in ("ca", "de"):
            server._adv_cache[s] = (time.time() - 20 * 86400, server._adv_cache[s][1])
            server._adv_refresh_failing.add(s)
            server._upstream_fail[("advisories", s)] = (time.time() + 600, "offline")
    d = server._adv_dnt()
    hv, hs = page("VE"), page("SA")
    results.append(ok(not d["unknown"] and "VE" not in d["flags"] and "SA" not in d["flags"]
                      and stays(hv, "VE") and stays(hs, "SA") and not server._guide_no_bookings("VE")
                      and server._guide_cache("VE") == "public, max-age=300"
                      and hv == unpinned(lambda: page("VE")) and hs == unpinned(lambda: page("SA")),
                      "Canada's and Germany's lists in hand (%s) and not rating them 4: the pin says nothing, "
                      "Venezuela and Saudi Arabia get their stays, as with no pin (%s / %s)" % (how, tab(hv), tab(hs))))
    if how == "fetched":
        code, data, extra = answer("us")
        r31["lifted_us"] = data
        results.append(ok(marks(data).get("VE") is None and marks(data).get("SA") is None and "VE" in marks(data),
                          "and /api/advisories marks neither (%s)" % {k: marks(data).get(k) for k in ("VE", "SA")}))
# In hand but without a row for the country (Canada's list counts from 150 of its 229): it says nothing of it.
L = lists()
L["ca"]["items"] = [it for it in L["ca"]["items"] if it["iso"] != "VE"] + [item("VE", 3, via="us", via_name="us")]
load(L)
d = server._adv_dnt()
results.append(ok(not d["unknown"] and d["flags"].get("VE") == ["ca"] and no_stays(page("VE")) and stays(page("JP"), "JP")
                  and marks(answer("us")[1]).get("VE") == ["ca"],
                  "Canada's list in hand without Venezuela (a US 3 filled in): still held (%s)" % d["flags"].get("VE")))
# Every list in hand (the fixtures as live on 2026-10-19): nothing changes.
load(lists())
d_on = server._adv_dnt()
d_off = unpinned(server._adv_dnt)
results.append(ok(d_off is not d_on and d_off == d_on and server._adv_dnt() == d_on,
                  "every list in hand: the same flags and levels with the pin on and off (memo keyed on the pin)"))
same = [iso for iso in ("VE", "SA") + OTHERS if page(iso) == unpinned(lambda: page(iso))]
results.append(ok(same == ["VE", "SA"] + list(OTHERS), "and every guide byte-identical (%s)" % same))
code, data, extra = answer("us")
r31["all_us"] = data
results.append(ok(data == unpinned(lambda: answer("us"))[1], "and /api/advisories the same answer"))
# Germany's list alone failed: Saudi Arabia pinned, Venezuela by Canada's own list in hand.
load(dict(lists(), de=None))
failed("de")
d = server._adv_dnt()
results.append(ok(d["flags"].get("SA") == ["de"] and d["flags"].get("VE") == ["ca"] and d["own"]["ca"].get("VE") == 4
                  and no_stays(page("SA")) and no_stays(page("VE")) and stays(page("JP"), "JP"),
                  "Germany's list alone failed: Saudi Arabia pinned, Venezuela by Canada's list in hand, Japan its stays"))

# app.js guideNoBookings under jsc, on the server's own answers.
prog = "\n".join([js_const("GUIDE_PARENT"), js_const("ADV_PARENT"), "let advisories = null;",
                  js_fn("advisoryMetaByIso"), js_fn("guideAdvLevel"), js_fn("guideNoBookings"),
                  js_const("dntSettled")]) + """
const C = %s, out = {};
for (const k in C) {
  advisories = C[k];
  out[k] = {};
  for (const iso of ["VE", "SA", "JP", "BF"]) out[k][iso] = guideNoBookings(iso);
  out[k].settled = dntSettled(advisories);
}
print(JSON.stringify(out));""" % json.dumps(r31)
try:
    js = json.loads(subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30).stdout)
except Exception as e:
    js = {"error": str(e)}
for k in ("failed_us", "failed_ca", "failed_de"):
    r = js.get(k) or {}
    results.append(ok(r.get("VE") is True and r.get("SA") is True and r.get("JP") is False and r.get("BF") is True
                      and r.get("settled") is True,
                      "guideNoBookings, a %s reader with Canada and Germany failed: true for VE and SA (as the server's "
                      "page has them), false for Japan (%s)" % (k[7:], r)))
r = js.get("pending_us") or {}
results.append(ok(r.get("VE") is True and r.get("SA") is True and r.get("JP") is None and r.get("settled") is False,
                  "and with them on their way: true for VE and SA at once, Japan not known yet (%s)" % r))
r = js.get("lifted_us") or {}
results.append(ok(r.get("VE") is False and r.get("SA") is False and r.get("JP") is False and r.get("settled") is True,
                  "lists in hand that don't rate them 4: false for VE and SA (%s)" % r))
r = js.get("all_us") or {}
results.append(ok(r.get("VE") is True and r.get("SA") is True and r.get("JP") is False,
                  "every list in hand (Canada's 4, Germany's 4): true for VE and SA, as before (%s)" % r))
# The Trip tab: no Stays or Things to do for Venezuela or Saudi Arabia while the lists fail or load.
trip_prog = TRIP_HEAD + (TRIP_TAIL % json.dumps({"us": r31["all_us"], "us_pending": r31["pending_us"],
                                                 "us_failed": r31["failed_us"]})
                         ).replace('const trip = ["BF", "SA", "JP"]', 'const trip = ["BF", "SA", "VE", "JP"]')
try:
    tj = json.loads(subprocess.run([JSC, "-e", trip_prog], capture_output=True, text=True, timeout=30).stdout)
except Exception as e:
    tj = {"error": str(e)}
results.append(ok(tj.get("failed") == {"BF": 0, "SA": 0, "VE": 0, "JP": 2} and tj.get("failed_asked") == 0
                  and tj.get("pending") == {"BF": 0, "SA": 0, "VE": 0, "JP": 0, "JP_held": True}
                  and tj.get("landed") == {"BF": 0, "SA": 0, "VE": 0, "JP": 2},
                  "renderTripBook: no Stays or Things to do for VE or SA with Canada and Germany failed or on their "
                  "way (not even held), Japan's as before (failed %s, pending %s, landed %s)"
                  % (tj.get("failed"), tj.get("pending"), tj.get("landed"))))

print("\n%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
