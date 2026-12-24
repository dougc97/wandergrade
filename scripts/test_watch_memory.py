#!/usr/bin/env python3
"""Canada's per-country safety notes through a restart or an outage
(fxtracker/watchouts.py lookup/warm/cached, fxtracker/watchmem.py, the
committed seed and scripts/build_watchouts_seed.py), offline: the upstream
fetch is stubbed, storage is scripts/mock_upstash.py on a free port, and the
waits are shortened, so nothing leaves this machine and nothing sleeps a second.

    /usr/bin/python3 scripts/test_watch_memory.py

What it holds the code to (round 33, 2026-12-23: a deploy emptied the notes
held in memory while Canada's feed hung from Render, and six guides lost their
"Avoid all travel" areas for hours):
  * a fresh answer is byte for byte from_feed's, cacheable, fetched once per TTL;
  * a slow fetch: the copy, dated (as_of), within WAIT; the late answer then
    replaces it. A failed one: the copy, and no second fetch inside FAIL_TTL,
    readers answered at once meanwhile;
  * nothing remembered: the empty stand-in ("failed": true) within GIVE_UP,
    and the late answer still lands;
  * 404/410 (Canada has no page) is an empty answer without "failed", never
    saved; a 200 without data.eng is a failure, not "no notes", and so is a 404
    or a page without a note while a copy under 30 days old has some;
  * the newer of storage and seed is served; neither once it is 30 days old;
  * storage down or slow never holds a reader past WAIT; an unchanged answer
    saved under 24 h ago is not written again, nor is a failed or empty one;
  * one fetch per country however many readers ask; at most FETCHERS upstream
    at once (WARM_FETCHERS of them for renders), a reader's country first, for
    as long as a reader waits for it;
  * the renders' fetches start WARM_GAP apart, and wait WARM_HOLD once Canada
    gave no answer; a reader's never waits for either;
  * a made-up code is answered empty without asking Canada;
  * a thread that can't start leaves nothing stuck, an error after a fetch
    costs no worker, and a reply that never ends is written off;
  * the render path (cached, cache_entry) does no I/O and never waits, and the
    page memo's input is one object while a copy is in hand, another once the
    fresh answer lands;
  * the seed and storage are off unless server.main() turns them on, so no
    other test sees remembered notes;
  * the committed seed is what today's parser writes, and the build script
    never replaces a good file with a partial run, and stops asking when
    Canada stops answering.
"""
import contextlib
import copy
import io
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
for k in ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "RENDER"):
    os.environ.pop(k, None)      # never the real store

import mock_upstash  # noqa: E402

mock = ThreadingHTTPServer(("127.0.0.1", 0), mock_upstash.H)
threading.Thread(target=mock.serve_forever, daemon=True).start()
STORE = {"UPSTASH_REDIS_REST_URL": "http://127.0.0.1:%d" % mock.server_address[1], "UPSTASH_REDIS_REST_TOKEN": "mock"}

from fxtracker import accounts, watchmem as M, watchouts as W  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
DAY = 24 * 3600
TMP = tempfile.mkdtemp(prefix="watchmem-")
REAL = {"fetch": W.rates.fetch_json, "redis": accounts._redis, "wait": W.WAIT, "give_up": W.GIVE_UP, "box": M.READ_BOX,
        "gap": W.WARM_GAP, "hold": W.WARM_HOLD, "fetch_box": W.FETCH_BOX}

# --- the stand-ins ------------------------------------------------------------------------------
ERR = lambda code: urllib.error.HTTPError("https://x", code, "stub", None, None)


def raw(iso, words="Crime"):
    """Canada's reply for a country, as from_feed reads it: one chip, one regional block."""
    return {"data": {"advisory-state": 1, "eng": {
        "name": "Testland", "url-slug": "testland-" + iso.lower(),
        "security": "<h3>%s</h3><p>Petty theft occurs in %s. More.</p>" % (words, iso.upper()),
        "advisories": "<h3>Border with Elsewhere - Avoid all travel</h3><p>Avoid all travel to within 10 km of the "
                      "border with Elsewhere due to landmines.</p>"}}}


class Feed:
    """rates.fetch_json: counts, and answers a country's plan: a reply, an exception, or a gate to wait on first."""

    def __init__(self):
        self.lock, self.plan, self.gates, self.calls = threading.Lock(), {}, {}, []
        self.running = self.peak = 0
        self.at = []             # when each call came

    def __call__(self, url):
        iso = re.search(r"cta-cap-([a-z]{2})\.json", url).group(1).upper()
        with self.lock:
            self.calls.append(iso)
            self.at.append(time.monotonic())
            self.running += 1
            self.peak = max(self.peak, self.running)
        try:
            gate = self.gates.get(iso) or self.gates.get("*")
            if gate:
                gate.wait(8)
            a = self.plan.get(iso, self.plan.get("*"))
            if isinstance(a, BaseException):
                raise a
            return copy.deepcopy(a) if a is not None else raw(iso)
        finally:
            with self.lock:
                self.running -= 1

    def n(self, iso):
        with self.lock:
            return self.calls.count(iso)


clock = [time.time()]
W._now = lambda: clock[0]
redis_calls = []


def counted(*cmd):
    redis_calls.append((str(cmd[0]), str(cmd[1]) if len(cmd) > 1 else ""))
    return REAL["redis"](*cmd)


def until(cond, secs=3.0):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.005)
    return bool(cond())


def idle():
    return until(lambda: not (W._readers or W._warming or W._fetching or W._workers[0]) and not M._writing[0], 5)


def restart(seed=None, storage=False, keep=False, wait=0.25, give_up=0.6, box=0.15, gap=0.0, hold=0.0):
    """A server just started: nothing in memory, this seed ({ISO: (at, payload)}), storage on or off (emptied
    unless keep), short waits, the renders' fetches unspaced unless gap or hold says so, a new feed."""
    idle()
    for d in (W._cache, W._retry_at, W._recalled, M._saved, M._pending):
        d.clear()
    for k in STORE:
        os.environ.pop(k, None)
    if storage:
        os.environ.update(STORE)
        if not keep:
            with mock_upstash.LOCK:
                mock_upstash.DB.clear()
    M.ON, M._seed = True, None
    M.SEED = os.path.join(TMP, "seed.json")
    with open(M.SEED, "w", encoding="utf-8") as f:
        json.dump({"v": 1, "items": {i: {"at": a, "payload": p} for i, (a, p) in (seed or {}).items()}}, f)
    W.WAIT, W.GIVE_UP, M.READ_BOX = wait, give_up, box
    W.WARM_GAP, W.WARM_HOLD, W._warm_at[0] = gap, hold, 0.0
    clock[0] = time.time()
    accounts._redis = counted
    del redis_calls[:]
    W.rates.fetch_json = feed = Feed()
    return feed


def timed(fn, *a):
    t0 = time.monotonic()
    r = fn(*a)
    return r, time.monotonic() - t0


def day(at):
    return time.strftime("%Y-%m-%d", time.gmtime(at))


@contextlib.contextmanager
def logged():
    buf, out = io.StringIO(), sys.stdout
    sys.stdout = buf
    try:
        yield buf
    finally:
        sys.stdout = out


def notes(iso, words="Crime"):
    return W.from_feed(iso.lower(), raw(iso, words))


def stored(iso):
    v = REAL["redis"]("GET", M.KEY + iso)
    return json.loads(v) if v else None


def put(iso, at, payload):
    REAL["redis"]("SET", M.KEY + iso, json.dumps({"v": 1, "iso": iso, "at": at, "payload": payload}), "EX", M.KEEP)


# --- 1. the fresh path, as before ----------------------------------------------------------------
results.append(ok(REAL["wait"] == 2.5 and REAL["give_up"] == 10.0 and W.FETCHERS == 4 and W.FAIL_TTL == REAL["hold"] == 600
                  and M.KEEP == 30 * DAY and REAL["box"] == 2.0 and REAL["gap"] == 5.0 and REAL["fetch_box"] == 120,
                  "the waits as designed: %.1f s for a copy, %.0f s in all, %d fetches at once, the renders' %.0f s apart"
                  % (REAL["wait"], REAL["give_up"], W.FETCHERS, REAL["gap"])))
f = restart()
with logged() as log:
    (a, old), took = timed(W.lookup, "jo")
    b = W.lookup("JO")
    idle()
results.append(ok(json.dumps(a) == json.dumps(notes("JO")) == json.dumps(b[0]) and not old and not b[1] and f.n("JO") == 1
                  and W.cached("JO") == a and took < 0.2 and log.getvalue() == "",
                  "a fresh answer is from_feed's byte for byte, once per TTL, with no log line (%.3fs)" % took))
clock[0] += W.TTL + 1
c = W.lookup("JO")
results.append(ok(json.dumps(c[0]) == json.dumps(a) and not c[1] and f.n("JO") == 2, "past TTL it is fetched again"))
results.append(ok(W.lookup("")[0] == {"iso": "", "watchouts": [], "regional": []} and W.lookup("1x")[1] is False
                  and W.cached(None) is None and len(f.calls) == 2, "no country, no fetch"))

# --- 2. a slow fetch: the copy within WAIT, then the late answer ------------------------------------
at = time.time() - 3 * DAY
f = restart({"JO": (at, notes("JO", "Old crime"))})
f.gates["JO"] = threading.Event()
(a, old), took = timed(W.lookup, "JO")
results.append(ok(old and a == dict(notes("JO", "Old crime"), as_of=day(at)) and W.WAIT <= took < W.WAIT + 0.25,
                  "a slow fetch: the seed's copy, dated %s, after %.2fs" % (a.get("as_of"), took)))
results.append(ok(W.cached("JO").get("as_of") == day(at), "cached() dates it too, so the page's stand-in reads as the page will"))
f.gates["JO"].set()
idle()
(a, old), took = timed(W.lookup, "JO")
results.append(ok(not old and json.dumps(a) == json.dumps(notes("JO")) and took < 0.1 and f.n("JO") == 1,
                  "the late answer replaces it: undated, cacheable, no second fetch"))
# However young: right after a deploy storage's copy is minutes old, and it is still not Canada's answer of now.
for name in ("seed", "storage"):
    young = time.time() - 3600
    f = restart({"JO": (young, notes("JO"))} if name == "seed" else {}, storage=True)
    if name == "storage":
        put("JO", young, notes("JO"))
    f.gates["JO"] = threading.Event()
    (a, old), took = timed(W.lookup, "JO")
    f.gates["JO"].set()
    results.append(ok(old and a == dict(notes("JO"), as_of=day(young)) and f.n("JO") == 1,
                      "a copy from %s an hour old isn't fresh: Canada is asked, and late, the copy goes out dated" % name))
f = restart({"JO": (at, notes("JO", "Old crime"))})
W.lookup("JO")
# A copy fetched by this process, past TTL, when Canada is slow: dated by its own fetch.
clock[0] += W.TTL + 60
own_day = day(W._cache["jo"][0])
f.gates["JO"] = threading.Event()
(a, old), took = timed(W.lookup, "JO")
f.gates["JO"].set()
results.append(ok(old and a.get("as_of") == own_day and W.WAIT <= took < W.WAIT + 0.25, "an expired copy in memory is served the same way"))

# --- 3. a failed fetch: the copy, one fetch per FAIL_TTL ----------------------------------------------
f = restart({"PK": (at, notes("PK"))})
f.plan["PK"] = ERR(503)
with logged() as log:
    (a, old), took = timed(W.lookup, "PK")
    more = [timed(W.lookup, "PK") for _ in range(5)]
    W.warm("PK")
    idle()
lines = log.getvalue().splitlines()
results.append(ok(old and a == dict(notes("PK"), as_of=day(at)) and took < 0.2 and f.n("PK") == 1
                  and all(r[0] == (a, True) and r[1] < 0.05 for r in more),
                  "a failure: the dated copy, then readers answered at once and no second fetch inside FAIL_TTL (a render's included)"))
results.append(ok(len(lines) == 1 and re.search(r"^\[watchouts\] PK: HTTPError 503 after \d+\.\ds.*; serving the copy of %s" % day(at), lines[0]),
                  "one log line: country, error and code, seconds, what is served (%s)" % (lines and lines[0])))
clock[0] += W.FAIL_TTL + 1
f.plan.pop("PK")
(a, old), _t = timed(W.lookup, "PK")
results.append(ok(not old and "as_of" not in a and f.n("PK") == 2, "past FAIL_TTL it is tried again, and the fresh answer lands"))
f = restart({"PK": (at, notes("PK"))})
f.plan["PK"] = urllib.error.URLError(TimeoutError("timed out"))
with logged() as log:
    W.lookup("PK")
results.append(ok("URLError" in log.getvalue() and "timed out" in log.getvalue(), "a timeout's own words are in the line"))

# --- 4. nothing remembered --------------------------------------------------------------------------
EMPTY = {"iso": "GH", "source": "Global Affairs Canada", "link": "", "watchouts": [], "regional": [], "failed": True}
f = restart()
f.gates["GH"] = threading.Event()
(a, old), took = timed(W.lookup, "GH")
results.append(ok(old and a == EMPTY and W.GIVE_UP <= took < W.GIVE_UP + 0.25, "nothing remembered: the empty stand-in, failed, after %.2fs" % took))
f.gates["GH"].set()
idle()
results.append(ok(W.lookup("GH") == (notes("GH"), False) and f.n("GH") == 1, "and the late answer still lands"))
f = restart()
f.plan["GH"] = ERR(429)
with logged() as log:
    (a, old), took = timed(W.lookup, "GH")
    again = timed(W.lookup, "GH")
results.append(ok(old and a == EMPTY and took < 0.3 and again[0] == (EMPTY, True) and again[1] < 0.05 and f.n("GH") == 1
                  and W.cached("GH") is None and "nothing to serve" in log.getvalue(),
                  "a failure with nothing remembered: the same stand-in at once, remembered FAIL_TTL (a 429 included)"))

# --- 5. no page (404/410), and a 200 that isn't one ----------------------------------------------------
for code in (404, 410):
    f = restart(storage=True)
    f.plan["EH"] = ERR(code)
    with logged() as log:
        a, old = W.lookup("EH")
        idle()
    results.append(ok(not old and a == {k: v for k, v in dict(EMPTY, iso="EH").items() if k != "failed"}
                      and stored("EH") is None and redis_calls == [("GET", "wo:EH")] and log.getvalue() == "" and W.lookup("EH")[1] is False
                      and f.n("EH") == 1, "%d: an empty answer without failed, cacheable, never saved" % code))
for body in ({}, {"data": {}}, {"data": {"eng": {}}}, {"data": {"fra": {"name": "x"}}}, {"data": []}, [], None, "x"):
    f = restart({"UZ": (at, notes("UZ"))}, storage=True)
    f.plan["UZ"] = body if body is not None else ValueError("not JSON")
    with logged() as log:
        a, old = W.lookup("UZ")
        idle()
    results.append(ok(old and a.get("as_of") == day(at) and stored("UZ") is None and "[watchouts] UZ" in log.getvalue(),
                      "a 200 without data.eng (%s) is a failure: the copy, nothing saved" % json.dumps(body)))

# ... but no page, or one without a note, for a country whose copy has some is Canada's files gone wrong: 6 hours of
# "no notes" on every guide, and nothing in the log.
BARE = {"data": {"eng": {"name": "Testland", "url-slug": "testland", "advisories": "", "security": ""}}}
for name, reply in (("404", ERR(404)), ("410", ERR(410)), ("a page without a note", BARE)):
    for where in ("seed", "storage", "own fetch"):
        f = restart({"JO": (at, notes("JO"))} if where == "seed" else {}, storage=True)
        if where == "storage":
            put("JO", at, notes("JO"))
        if where == "own fetch":
            W._cache["jo"] = (at, notes("JO"))
        f.plan["JO"] = reply
        with logged() as log:
            (a, old), again = W.lookup("JO"), W.lookup("JO")
            idle()
        lines = log.getvalue().splitlines()
        results.append(ok(old and a == dict(notes("JO"), as_of=day(at)) and again == (a, True) and f.n("JO") == 1
                          and len(lines) == 1 and re.search(r"^\[watchouts\] JO: .*serving the copy of %s" % day(at), lines[0])
                          and ("SET", "wo:JO") not in redis_calls,
                          "%s while the copy (%s) has notes: a failure, the dated copy, one line, nothing saved" % (name, where)))
    f = restart()
    W._cache["jo"] = (time.time() - 31 * DAY, dict(notes("JO"), _copy=True))      # in hand since before it was 30 days old
    f.plan["JO"] = reply
    a, old = W.lookup("JO")
    results.append(ok(not old and not a["watchouts"] and "failed" not in a, "%s once the copy is 30 days old: Canada's word" % name))

# --- 6. storage and seed: the newer one, never past 30 days ----------------------------------------------
now = time.time()
for name, seed_at, store_at, want in (("storage newer", now - 5 * DAY, now - DAY, "Stored"), ("seed newer", now - DAY, now - 5 * DAY, "Seeded"),
                                      ("storage alone", None, now - DAY, "Stored"), ("seed alone", now - DAY, None, "Seeded"),
                                      ("seed past 30 days", now - 31 * DAY, now - 29 * DAY, "Stored"),
                                      ("storage past 30 days", now - 29 * DAY, now - 31 * DAY, "Seeded"),
                                      ("storage dated ahead of now", now - 2 * DAY, now + DAY, "Seeded")):
    f = restart({"UZ": (seed_at, notes("UZ", "Seeded"))} if seed_at else {}, storage=True)
    if store_at:
        put("UZ", store_at, notes("UZ", "Stored"))
    f.plan["UZ"] = ERR(503)
    with logged():
        a, old = W.lookup("UZ")
    results.append(ok(old and a["watchouts"][0]["t"] == want and a["as_of"] == day(store_at if want == "Stored" else seed_at),
                      "%s: %s's copy, its own day" % (name, want)))
    # The same when the fetch hangs: storage is read before WAIT is up.
    f = restart({"UZ": (seed_at, notes("UZ", "Seeded"))} if seed_at else {}, storage=True, keep=True)
    f.gates["UZ"] = threading.Event()
    (a, old), took = timed(W.lookup, "UZ")
    f.gates["UZ"].set()
    results.append(ok(old and a["watchouts"][0]["t"] == want and took < W.WAIT + 0.25, "... and with the fetch hanging, in %.2fs" % took))
f = restart({"MM": (now - 31 * DAY, notes("MM"))}, storage=True)
put("MM", now - 31 * DAY, notes("MM"))
f.plan["MM"] = ERR(503)
with logged():
    a, old = W.lookup("MM")
results.append(ok(old and a == dict(EMPTY, iso="MM") and W.cached("MM") is None, "both past 30 days: neither is believed"))
f = restart({"MM": (now - 29.99 * DAY, notes("MM"))})
f.plan["MM"] = ERR(503)
with logged():
    W.lookup("MM")
    clock[0] += 3 * DAY
    a, old = W.lookup("MM")
results.append(ok(old and a.get("as_of"), "a copy already in hand has no age limit"))
f = restart({}, storage=True)
for bad in ("not json", json.dumps([1]), json.dumps({"v": 2, "iso": "MM", "at": now, "payload": notes("MM")}),
            json.dumps({"v": 1, "iso": "JO", "at": now, "payload": notes("JO")}), json.dumps({"v": 1, "iso": "MM", "at": True, "payload": notes("MM")}),
            json.dumps({"v": 1, "iso": "MM", "at": now, "payload": dict(notes("MM"), failed=True)}),
            json.dumps({"v": 1, "iso": "MM", "at": now, "payload": {"iso": "MM"}})):
    REAL["redis"]("SET", M.KEY + "MM", bad)
    with logged():
        got = M.load("MM", now)
    if got is not None:
        break
results.append(ok(got is None, "an unreadable or foreign stored copy is no copy"))

# --- 7. storage down or slow ------------------------------------------------------------------------
for name, broken in (("down", lambda *c: (_ for _ in ()).throw(OSError("refused"))), ("slow", lambda *c: time.sleep(0.9))):
    f = restart({"JO": (at, notes("JO"))}, storage=True)
    accounts._redis = broken
    f.gates["JO"] = threading.Event()
    with logged() as log:
        (a, old), took = timed(W.lookup, "JO")
    results.append(ok(old and a.get("as_of") == day(at) and took < W.WAIT + 0.25 and "[watch-memory] JO not read" in log.getvalue(),
                      "storage %s, Canada hanging: the seed's copy in %.2fs" % (name, took)))
    f.gates["JO"].set()
    with logged() as log:
        until(lambda: not W._fetching and not M._writing[0], 2)
    (a, old), took = timed(W.lookup, "JO")
    results.append(ok(not old and took < 0.05, "storage %s: the fresh answer is served all the same" % name))
    until(lambda: not M._writing[0], 2)

# --- 8. saves: a good answer once, then only when it changed or a day has passed -----------------------
f = restart(storage=True)
W.lookup("JO")
idle()
env, ttl = stored("JO"), int(REAL["redis"]("TTL", M.KEY + "JO"))
results.append(ok(env == {"v": 1, "iso": "JO", "at": W._cache["jo"][0], "payload": notes("JO")} and M.KEEP - 60 <= ttl <= M.KEEP
                  and [c for c in redis_calls if c[0] == "SET"] == [("SET", "wo:JO")] and ("GET", "wo:JO") not in redis_calls,
                  "a good answer is saved once as wo:JO, 30 days, and storage isn't read while Canada answers"))
sets = lambda: sum(1 for c in redis_calls if c == ("SET", "wo:JO"))
for _ in range(3):
    clock[0] += W.TTL + 1
    W.lookup("JO")
    idle()
same = sets()
f.plan["JO"] = raw("JO", "New crime")
clock[0] += W.TTL - 3600
clock[0] += 3601
W.lookup("JO")
idle()
changed = sets()
clock[0] += 24 * 3600 + 1
W.lookup("JO")
idle()
results.append(ok(f.n("JO") == 6 and same == 1 and changed == 2 and sets() == 3,
                  "unchanged under 24 h: not written again (%d write); changed, or a day later: written (%d, %d)" % (same, changed, sets())))
f = restart(storage=True)
f.plan["CA"] = {"data": {"eng": {"name": "Canada", "url-slug": "canada", "advisories": "", "security": ""}}}
a, old = W.lookup("CA")
idle()
results.append(ok(not old and "failed" not in a and a["link"].endswith("/canada") and stored("CA") is None, "an answer with no notes in it is served, not saved"))
f = restart(storage=True)
accounts._redis = lambda *c: redis_calls.append(c) or (_ for _ in ()).throw(OSError("refused"))
with logged() as log:
    W.lookup("JO")
    idle()
results.append(ok("[watch-memory]" in log.getvalue() and "not saved" in log.getvalue() and not M._pending, "a save that fails is one log line, tried again with the next good fetch"))

# --- 9. one fetch however many readers -------------------------------------------------------------------
f = restart({"IT": (at, notes("IT"))}, storage=True)
f.gates["IT"] = threading.Event()
got = []
ths = [threading.Thread(target=lambda: got.append(timed(W.lookup, "IT"))) for _ in range(10)]
for t in ths:
    t.start()
for t in ths:
    t.join(5)
f.gates["IT"].set()
idle()
results.append(ok(f.n("IT") == 1 and len(got) == 10 and all(g[0][1] and g[0][0].get("as_of") and g[1] < W.WAIT + 0.3 for g in got)
                  and sum(1 for c in redis_calls if c == ("GET", "wo:IT")) == 1,
                  "ten readers at once: one fetch, one storage read, all answered within WAIT"))
f = restart()
f.gates["IT"] = threading.Event()
got = []
ths = [threading.Thread(target=lambda: got.append(W.lookup("IT"))) for _ in range(10)]
for t in ths:
    t.start()
until(lambda: f.n("IT") == 1 and W._waiting.get("it") == 10)
time.sleep(0.12)                                        # past the moment storage is asked: all of them sleep until GIVE_UP
t0 = time.monotonic()
f.gates["IT"].set()
for t in ths:
    t.join(5)
took = time.monotonic() - t0
results.append(ok(f.n("IT") == 1 and got == [(notes("IT"), False)] * 10 and took < 0.1 and not W._waiting,
                  "ten readers and an answer in time: one fetch, the fresh answer for all as it lands (%.3fs)" % took))

# --- 10. at most FETCHERS upstream, a reader's country ahead of the renders' ---------------------------------
RENDERS = ["JP", "TH", "VN", "MA", "CL", "EG", "PE", "MX", "IN", "KE"]
READERS = ["KE", "FR", "ES", "IT", "PT", "GR"]          # KE is last in the renders' line
f = restart(give_up=8)
f.gates = {i: threading.Event() for i in RENDERS + READERS}
threads0 = threading.active_count()
for iso in RENDERS + RENDERS + ["jp", "", None]:
    W.warm(iso)
until(lambda: len(f.calls) >= W.WARM_FETCHERS)
time.sleep(0.05)
first, waiting = list(f.calls), len(W._warming)
results.append(ok(len(first) == W.WARM_FETCHERS == 2 and set(first) == set(RENDERS[:2]) and waiting == 8,
                  "ten guides rendered: two fetches at once, eight waiting, none asked for twice (%s)" % first))
got = {}
ths = []
for iso in READERS:
    t = threading.Thread(target=lambda iso=iso: got.setdefault(iso, W.lookup(iso)))
    t.start()
    ths.append(t)
    until(lambda: iso.lower() in W._readers or iso in f.calls)
until(lambda: len(f.calls) >= 4)
time.sleep(0.05)
at_once = list(f.calls)
order = list(at_once)                                   # one fetcher freed at a time: what does it take next?
for iso in ("JP", "KE", "TH", "FR", "ES", "IT"):
    f.gates[iso].set()
    until(lambda: len(f.calls) > len(order))
    order = list(f.calls)
for g in f.gates.values():
    g.set()
for t in ths:
    t.join(5)
idle()
results.append(ok(set(at_once[2:]) == set(READERS[:2]) and f.peak == W.FETCHERS and len(f.calls) == 15,
                  "readers take the other two at once, the one from the renders' line first; never more than %d (peak %d)" % (W.FETCHERS, f.peak)))
results.append(ok(order[4:] == READERS[2:] + RENDERS[2:4] and sorted(f.calls) == sorted(set(RENDERS + READERS))
                  and all(got[i] == (notes(i), False) for i in READERS),
                  "then the waiting readers' countries, then the renders' (%s)" % " ".join(order)))
results.append(ok(not W._readers and not W._warming and not W._fetching and W._workers[0] == 0
                  and until(lambda: threading.active_count() <= threads0), "the line drains and the workers exit"))
f = restart({"KE": (at, notes("KE"))}, wait=0.2)
f.gates["*"] = threading.Event()
ths = [threading.Thread(target=W.lookup, args=(i,)) for i in ("FR", "ES", "IT", "PT")]
for t in ths:
    t.start()
until(lambda: len(f.calls) == 4)
(a, old), took = timed(W.lookup, "KE")
results.append(ok(old and a.get("as_of") == day(at) and took < W.WAIT + 0.2 and "KE" not in f.calls, "a reader no fetcher is free for gets the copy, in %.2fs" % took))
f.gates["*"].set()
for t in ths:
    t.join(5)
idle()
results.append(ok(f.n("KE") == 1 and W.lookup("KE") == (notes("KE"), False), "and its turn still comes"))

# A crawl while Canada hangs: its readers have their copies and are gone, so the next reader's country goes first.
GONE = ["FR", "ES", "IT", "PT", "GR", "CH", "AT", "BE"]
f = restart({i: (at, notes(i)) for i in GONE + ["KE"]}, wait=0.1)
f.gates = {i: threading.Event() for i in GONE}
ths = [threading.Thread(target=W.lookup, args=(i,)) for i in GONE]
for t in ths:
    t.start()
for t in ths:
    t.join(5)
W.WAIT = 2.0
left = (list(W._readers), set(W._warming), dict(W._waiting), len(f.calls))
got = []
t = threading.Thread(target=lambda: got.append(timed(W.lookup, "KE")))
t.start()
until(lambda: "ke" in W._readers)
f.gates[f.calls[0]].set()                               # one fetcher is free
t.join(5)
results.append(ok(left == ([], {i.lower() for i in set(GONE) - set(f.calls[:4])}, {}, 4) and got and got[0][0] == (notes("KE"), False)
                  and got[0][1] < 1 and f.calls[4] == "KE",
                  "readers gone with their copies: their countries wait in the renders' line, and the next reader's goes first (%s)" % f.calls))
for g in f.gates.values():
    g.set()
results.append(ok(idle() and sorted(f.calls) == sorted(GONE + ["KE"]), "... and theirs still get their turn, once each"))

# --- 10b. the renders' fetches, spaced ------------------------------------------------------------------------
CRAWL = ["JP", "TH", "VN", "MA", "CL", "EG"]
f = restart(gap=0.12)
for iso in CRAWL:
    W.warm(iso)
until(lambda: len(f.calls) >= 2 and W._pacing[0])
workers = W._workers[0]
(a, old), took = timed(W.lookup, "KE")                  # a reader comes while the line waits for its next turn
idle()
starts = [t for iso, t in zip(f.calls, f.at) if iso != "KE"]
gaps = [b - a for a, b in zip(starts, starts[1:])]
results.append(ok(len(starts) == 6 and min(gaps) >= 0.12 and max(gaps) < 0.4 and workers <= 2,
                  "six guides past TTL: their fetches start at least the gap apart (%s), on %d worker(s)" % (" ".join("%.2f" % g for g in gaps), workers)))
results.append(ok(not old and took < 0.08 and W._workers[0] == 0 and not W._pacing[0], "a reader's own is not spaced (%.3fs), and the line drains" % took))
f = restart(gap=30)                                     # ... nor when the one worker free is the one pacing the line
f.gates = {i: threading.Event() for i in ("FR", "ES", "IT")}
W.warm("JP")
until(lambda: f.n("JP") == 1)
W.warm("TH")
until(lambda: W._pacing[0])
ths = [threading.Thread(target=W.lookup, args=(i,)) for i in f.gates]
for t in ths:
    t.start()
until(lambda: len(f.calls) == 4)
(a, old), took = timed(W.lookup, "KE")
results.append(ok(not old and took < 0.1 and W._warming == ["th"] and f.n("TH") == 0, "three fetches hanging and one worker pacing: it takes the reader's (%.3fs)" % took))
W._warm_at[0] = 0.0
for g in f.gates.values():
    g.set()
for t in ths:
    t.join(5)
idle()
for err, held in ((urllib.error.URLError(TimeoutError("timed out")), True), (TimeoutError("slow"), True), (ERR(429), True), (ERR(503), False),
                  (ERR(404), False), (ValueError("not JSON"), False)):
    f = restart({"PK": (at, notes("PK"))}, hold=0.3)
    f.plan["PK"] = err
    with logged():
        W.lookup("PK")                                  # a reader's fetch fails
        t0 = time.monotonic()
        W.warm("JP")
        (a, old), took = timed(W.lookup, "KE")          # another reader's isn't held
        idle()
    gap = f.at[f.calls.index("JP")] - t0
    results.append(ok((gap >= 0.25) == held and not old and took < 0.1, "after %s %s: the renders' line %s (%.2fs), a reader's fetch goes at once"
                      % (type(err).__name__, getattr(err, "code", ""), "waits" if held else "goes on", gap)))

# --- 11. a thread that can't start -----------------------------------------------------------------------
class NoThread(threading.Thread):
    def start(self):
        raise RuntimeError("can't start new thread")


f = restart({"JO": (at, notes("JO"))})
W.threading.Thread, real_thread = NoThread, threading.Thread
try:
    (a, old), took = timed(W.lookup, "JO")
    (b, bold), btook = timed(W.lookup, "GH")
    W.warm("TH")
    stuck = (list(W._readers), list(W._warming), dict(W._fetching), W._workers[0], dict(W._retry_at))
finally:
    W.threading.Thread = real_thread
results.append(ok(old and a.get("as_of") == day(at) and took < 0.1 and bold and b == EMPTY and btook < 0.1 and stuck == ([], [], {}, 0, {}),
                  "no thread to be had: the copy (or the failed stand-in) at once, nothing left in line"))
W.warm("TH")
results.append(ok(W.lookup("JO") == (notes("JO"), False) and W.lookup("GH") == (notes("GH"), False)
                  and idle() and f.n("TH") == 1, "and the next ask fetches as usual"))
f = restart(storage=True)
real_boxed, M._start = M._start, lambda fn: (_ for _ in ()).throw(RuntimeError("can't start new thread"))
try:
    with logged() as log:
        W.lookup("JO")
        until(lambda: not W._fetching)
finally:
    M._start = real_boxed
results.append(ok(not M._writing[0] and not M._pending and M.save("JO", time.time(), notes("JO")) and until(lambda: stored("JO")),
                  "a save whose thread can't start is dropped, and the next one is written"))

# --- 11b. an error after the fetch, and a reply that never ends -------------------------------------------------
real_save, real_recall = M.save, W._recall
for name, what in (("the save", "save"), ("storage's read", "recall")):
    f = restart(wait=0.1, give_up=0.3)
    if what == "save":
        M.save = lambda *a: (_ for _ in ()).throw(MemoryError("no memory"))
    else:
        f.plan["*"] = ERR(503)
    with logged() as log:
        for iso in ("JO", "PK", "IT", "GH", "UZ"):
            if what == "recall":                        # the worker's own; the reader's is another thread's
                W._recall = lambda k: (_ for _ in ()).throw(MemoryError("no memory")) if threading.current_thread() is not threading.main_thread() else None
            W.lookup(iso)
            until(lambda: not W._workers[0])
        state = (W._workers[0], dict(W._fetching), sum("MemoryError in the worker" in ln for ln in log.getvalue().splitlines()))
    M.save, W._recall = real_save, real_recall
    f.plan.clear()
    results.append(ok(state == (0, {}, 5) and W.lookup("FR") == (notes("FR"), False), "%s raising five times costs no worker, one line each, and the next country is fetched" % name))
    if what == "recall":
        results.append(ok(W.lookup("JO")[0].get("failed") and f.n("JO") == 1, "... and its country isn't asked for again inside FAIL_TTL"))
f = restart(storage=True)
f.plan["JO"] = json.loads(json.dumps(raw("JO")).replace("Crime", "Crime \\ud83d"))     # half an emoji: json.loads lets it in, UTF-8 doesn't
with logged() as log:
    a, old = W.lookup("JO")
    idle()
results.append(ok(not old and "\ud83d" in a["watchouts"][0]["t"] and stored("JO") is None and "JO not saved: UnicodeEncodeError" in log.getvalue()
                  and "in the worker" not in log.getvalue() and M.save("JO", time.time(), a) is False,
                  "notes that can't be written as UTF-8 are served and not saved; save() doesn't raise"))
f = restart({i: (at, notes(i)) for i in ("JO", "PK", "IT", "GH")}, wait=0.05)
f.gates["*"] = threading.Event()
W.FETCH_BOX = 0.3
try:
    with logged() as log:
        for iso in ("JO", "PK", "IT", "GH"):
            W.lookup(iso)
        held = W._workers[0]
        freed = until(lambda: not W._workers[0] and not W._fetching, 2)
finally:
    W.FETCH_BOX = REAL["fetch_box"]
results.append(ok(held == 4 and freed and log.getvalue().count("TimeoutError after 0.3s (Canada took over 0.3s)") == 4 and "jo" in W._retry_at,
                  "four replies that never end are written off after FETCH_BOX, logged, and their workers freed"))
f.gates["*"].set()

# --- 12. the render path: no I/O, no wait ------------------------------------------------------------------
f = restart({"JO": (at, notes("JO"))}, storage=True)
M.seed("JO", time.time())                         # server.main() loads the file before it serves


def refuse(*a, **k):
    raise AssertionError("I/O on the render path")


import builtins  # noqa: E402
accounts._redis = W.rates.fetch_json = refuse
real_open, builtins.open = builtins.open, refuse
try:
    (a, took), entry, none = timed(W.cached, "JO"), W.cache_entry("JO"), (W.cached("GH"), W.cache_entry("GH"))
finally:
    builtins.open = real_open
results.append(ok(a == notes("JO") and took < 0.02 and entry[0] == at and none == (None, None),
                  "cached() puts the seed's copy in hand without I/O: undated, since Canada most likely answers the page in time"))
results.append(ok(W.cache_entry("JO") is entry and W.cached("GB-ENG") is None, "the same entry until something changes"))

# --- 13. the server: the page memo's input, the headers, the warm-up ------------------------------------------
import server  # noqa: E402
server.flights.is_configured = lambda: False
server._ppp_cache.update(at=time.time(), data={"JP": {}})       # no PPP refresh thread
ROWS = {s: {"items": [{"iso": i, "country": i, "level": 1, "level_text": "", "link": "https://x"} for i in ("JO", "GH", "JP")], "count": 3,
            "source": s, "source_name": s, "source_url": "https://x"} for s in ("us", "ca", "de")}
server._adv_cache.update({s: (time.time(), ROWS[s]) for s in ROWS})
f = restart({"JO": (at, notes("JO"))})
f.gates["JO"] = threading.Event()
slot = [i for i, o in enumerate(server._page_inputs("JO")[0]) if o is W.cache_entry("JO")]
memo = lambda: server._page_inputs("JO")[0][slot[0]]
first = memo()
results.append(ok(len(slot) == 1 and first[0] == at and until(lambda: f.n("JO") == 1) and memo() is first,
                  "the first guide after a restart has the seed's copy, and its fetch has begun"))
W.lookup("JO")                                    # a reader, answered late: the copy is now dated
dated = memo()
results.append(ok(dated[1].get("as_of") == day(at) and all(memo() is dated for _ in range(5)) and W.lookup("JO")[1] and memo() is dated,
                  "once dated, one object for as long as it is in hand, another reader or not"))
f.gates["JO"].set()
idle()
fresh = memo()
results.append(ok(fresh is not dated and "as_of" not in fresh[1] and memo() is fresh and f.n("JO") == 1, "another once the fresh answer lands, then stable"))
clock[0] += W.TTL + 1
memo()
idle()
results.append(ok(f.n("JO") == 2, "a render past TTL fetches again in the background"))
f = restart({"JO": (at, notes("JO"))})
f.plan["JO"] = ERR(503)
with logged():
    memo()
    idle()
    held = memo()
    for _ in range(5):
        server._page_inputs("JO")
    idle()
results.append(ok(f.n("JO") == 1 and memo() is held and held[1].get("as_of") == day(at), "renders inside FAIL_TTL fetch nothing, and the entry stays one object"))
f = restart({"JO": (at, notes("JO"))})
page = server._render_index("JO").decode("utf-8")
idle()
results.append(ok("Border with Elsewhere" in page or "within 10 km of the border with Elsewhere" in page, "the served guide's stand-in has the remembered notes"))

httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()


def get(path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (httpd.server_address[1], path), timeout=5) as r:
        return r.headers.get("Cache-Control"), r.read()


f = restart({"JO": (at, notes("JO"))})
cc, body = get("/api/watchouts?iso=JO")
results.append(ok(cc == "public, max-age=300" and body == json.dumps(notes("JO")).encode("utf-8"), "/api/watchouts: a fresh answer's bytes and headers as before"))
f = restart({"JO": (at, notes("JO"))})
f.plan["*"] = ERR(503)
with logged():
    cc, body = get("/api/watchouts?iso=JO")
    cc2, body2 = get("/api/watchouts?iso=GH")
results.append(ok(cc == cc2 == "no-store" and json.loads(body)["as_of"] == day(at) and "failed" not in json.loads(body)
                  and json.loads(body2) == EMPTY, "/api/watchouts: a dated copy and a failed answer go out no-store"))
f.plan.clear()
# A made-up code costs Canada nothing: it isn't a guide's, the seed's or on Canada's list.
f = restart({"AI": (at, notes("AI"))})
ROWS["ca"]["items"].append({"iso": "BM", "country": "Bermuda", "level": 1})
made_up, real_ones = [get("/api/watchouts?iso=" + c) for c in ("QQ", "zz", "aa")], [get("/api/watchouts?iso=" + c) for c in ("AI", "BM", "KE", "GB-ENG")]
results.append(ok([(c, json.loads(b)) for c, b in made_up] == [("public, max-age=300", {k: v for k, v in dict(EMPTY, iso=i).items() if k != "failed"}) for i in ("QQ", "ZZ", "AA")]
                  and f.calls == ["AI", "BM", "KE", "GB"] and all(json.loads(b)["watchouts"] for _c, b in real_ones),
                  "/api/watchouts: a made-up code is the empty answer, unasked; a guide's, the seed's and a listed one are asked for (%s)" % f.calls))
f = restart()
listed = server._adv_cache.pop("ca")
get("/api/watchouts?iso=QQ")
server._adv_cache["ca"] = listed
results.append(ok(f.calls == ["QQ"], "with neither the seed nor Canada's list in hand, Canada is asked"))
httpd.shutdown()

# --- 14. off unless the server turns it on ------------------------------------------------------------------
import inspect  # noqa: E402
import subprocess  # noqa: E402
off = subprocess.run([sys.executable, "-c", "from fxtracker import watchmem as M, watchouts as W\n"
                      "print(M.ON, M.seed('JO'), W.cached('JO'), M.load('JO'), M.save('JO', 1.0, {}), M._seed)"],
                     cwd=ROOT, env=dict(os.environ, **STORE), capture_output=True, text=True).stdout.strip()
results.append(ok(off == "False None None None False None" and re.search(r"watchmem\.turn_on\(\)", inspect.getsource(server.main)),
                  "off (no seed, no storage) unless server.main() turns it on (%s)" % off))
restart()
for bad in ("", "{", "[]", '{"v": 9, "items": {}}', '{"v": 1, "items": []}'):
    with open(M.SEED, "w") as fh:
        fh.write(bad)
    M._seed = None
    with logged() as log:
        got = M.seed("JO", time.time())
        M.seed("JO", time.time())
    if got is not None or log.getvalue().count("no seed") != 1:
        break
else:
    M.SEED, M._seed, bad = os.path.join(TMP, "none.json"), None, None
    with logged() as log:
        got = M.seed("JO", time.time())
results.append(ok(bad is None and got is None and "no seed" in log.getvalue(), "an unreadable or missing seed is no seed, said once"))

# --- 15. the committed seed ----------------------------------------------------------------------------------
SEED = os.path.join(ROOT, "fxtracker", "watchouts_seed.json")
with open(SEED, encoding="utf-8") as fh:
    doc = json.load(fh)
items = doc["items"]
shape = ["iso", "source", "link", "watchouts", "regional"]
wrong = [i for i, e in items.items() if list(e["payload"]) != shape or e["payload"]["iso"] != i or not M._usable(i, e, e["at"])
         or any(b.get("fp") != W.fingerprint(b["text"]) for b in e["payload"]["regional"])]
with open(os.path.join(ROOT, "public", "slugs.json"), encoding="utf-8") as fh:
    guides = {c[:2] for c in json.load(fh).values()}
with open(os.path.join(ROOT, "public", "avoid-marks.json"), encoding="utf-8") as fh:
    marked = {i[:2] for i in json.load(fh)["countries"]} & guides
results.append(ok(doc["v"] == M.VERSION and not wrong and list(items) == sorted(items) and len(items) > 180,
                  "the committed seed: %d countries, sorted, in from_feed's own shape and with this parser's fingerprints (wrong: %s)" % (len(items), wrong)))
NO_PAGE = {"CA", "EH", "FO", "GG", "IM", "PS", "TF"}        # Canada's feed has no file for these (404, 2026-12-23)
results.append(ok(guides - set(items) <= NO_PAGE and marked and not marked - set(items),
                  "it has every guide but those Canada has no page for (%s), and every country with avoid-zone marks (%d)"
                  % (" ".join(sorted(guides - set(items))), len(marked))))

# --- 16. scripts/build_watchouts_seed.py --------------------------------------------------------------------------
import build_watchouts_seed as B  # noqa: E402
OUT = os.path.join(TMP, "built.json")
ISOS = ["%s%s" % (a, b) for a in "ABCDE" for b in "ABCDEFGHIJ"]         # 50 countries


def build(answer, isos=ISOS):
    asked = []

    def fetch(iso):
        asked.append(iso)
        a = answer(iso.upper())
        if isinstance(a, BaseException):
            raise a
        return a
    B.fetch, real_fetch = fetch, B.fetch
    try:
        with logged() as log:
            code = B.build(isos, OUT, pace=0)
    finally:
        B.fetch = real_fetch
    return code, asked, log.getvalue()


read = lambda: json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else None
code, asked, _l = build(lambda i: None if i == "AA" else raw(i))          # None: the feed has no such file
one = read()
results.append(ok(code == 0 and len(asked) == 50 and list(one["items"]) == sorted(set(ISOS) - {"AA"}) and one["v"] == M.VERSION
                  and one["items"]["AB"]["payload"] == notes("AB") and time.time() - one["items"]["AB"]["at"] < 60
                  and M._usable("AB", one["items"]["AB"], time.time()),
                  "the build: one request a country, a 404 left out, the payload from_feed's, dated"))
before = open(OUT, "rb").read()
code, _a, log = build(lambda i: TimeoutError("slow") if i in ISOS[:3] else raw(i))
results.append(ok(code != 0 and open(OUT, "rb").read() == before and "refused: too many" in log and _a.count("aa") == 2 and not [n for n in os.listdir(TMP) if ".tmp" in n],
                  "3 of 50 failed (over 5%): refused, the good file untouched"))
code, _a, log = build(lambda i: TimeoutError("slow") if i in ISOS[5:] else raw(i))
results.append(ok(code != 0 and open(OUT, "rb").read() == before and "in a row failed" in log and len(_a) == 5 + B.GIVE_UP,
                  "%d failures in a row: the run stops asking, the good file untouched" % B.GIVE_UP))
code, _a, log = build(lambda i: raw(i) if i in ISOS[:40] else None)
results.append(ok(code != 0 and open(OUT, "rb").read() == before and "refused" in log, "ten countries fewer than the file has: refused"))
at0 = one["items"]["AB"]["at"]
code, _a, log = build(lambda i: {"data": {}} if i == "AB" else None if i == "AA" else raw(i, "Newer"))
two = read()
results.append(ok(code == 0 and two["items"]["AB"] == one["items"]["AB"] and two["items"]["AC"]["payload"] == notes("AC", "Newer") and "AB" in log,
                  "one of 50 failed (a 200 without data.eng): the rest are new, that one keeps the last file's copy and day"))
results.append(ok(open(OUT, encoding="utf-8").read().count("\n") == len(two["items"]) + 2, "one country a line, so a rebuild's diff reads by country"))
code, _a, log = build(lambda i: raw(i), isos=ISOS[:0])
results.append(ok(code != 0 and read() == two, "no countries: refused"))

W.rates.fetch_json, accounts._redis = REAL["fetch"], REAL["redis"]
print("\n%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
