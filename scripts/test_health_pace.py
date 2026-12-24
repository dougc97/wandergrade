#!/usr/bin/env python3
"""How the health refresh asks Canada (fxtracker/health.py refresh and
fxtracker/build_health.py build, through fxtracker/watchouts.py
fetch_background), offline: the upstream fetch is stubbed. A whole refresh
runs on a clock the test moves; where the guides' renders ask at the same
time, on the real one with the waits shortened.

    /usr/bin/python3 scripts/test_health_pace.py

What it holds the code to (round 34, 2026-12-23: Canada's host cuts off an
address that asks fast, and the weekly refresh asked every half second,
three tries a page):
  * a refresh asks for one page at a time, 5 s after the last one's start,
    one try each, and builds what the same pages build from a folder;
  * the renders' notes and the refresh share one line: never two of their
    requests less than the gap apart, the renders' first; a reader's own
    fetch waits for neither, not even while the refresh's page hangs, and the
    refresh leaves the gap after it too;
  * no answer, or a 429, on either side stops both for 10 minutes;
  * four failures in a row end the refresh, more than five in all do too; a
    404 is an answer, not one of the four, a page without data.eng isn't one;
    so does a line it gets no turn on for 2 hours; the old document stays, the
    same object, and the next check, 6 hours on, starts over;
  * a refresh waiting for its page holds nothing else back (busy);
  * the CLI: 5 s from an answer to the next request, one try, and it gives
    up the same way with the file as it was.
"""
import contextlib
import io
import itertools
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import types
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
for k in ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "RENDER", "HEALTH_REFRESH",
          "HEALTH_REFRESH_DELAY", "HEALTH_REFRESH_ISOS"):
    os.environ.pop(k, None)     # never the real store, never a real refresher

import fxtracker  # noqa: E402
from fxtracker import build_health as B, health as HL, rates, watchouts as W  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
TMP = tempfile.mkdtemp(prefix="wg-health-pace-")
GAP, HOLD = W.WARM_GAP, W.WARM_HOLD
ISOS = sorted("%s%s" % p for p in itertools.product("ABCDEFGH", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"))[:170]
HTTP = lambda code: urllib.error.HTTPError("https://x", code, "stub", None, None)
DOWN = lambda: urllib.error.URLError(TimeoutError("timed out"))      # no connection in 20 s


def page(iso, disease="Dengue"):
    return {"data": {"eng": {
        "name": "Land " + iso, "url-slug": "land-" + iso.lower(),
        "health": "<h3>Diseases</h3><details><summary>%s</summary><p>In Land %s, %s is a risk to travellers.</p></details>"
                  % (disease, iso, disease.lower()),
        "security": "<h3>Crime</h3><p>Petty theft occurs.</p>",
        "advisories": '<div class="AdvisoryContainer HighDegree"><h3>LAND %s - EXERCISE A HIGH DEGREE OF CAUTION</h3>'
                      "<p>Exercise a high degree of caution in Land %s due to crime.</p></div>" % (iso, iso)}}}


class Feed:
    """rates.fetch_json: what was asked for, when and with how many tries.
    `plan` maps an ISO ("index" for the index) to an error or a reply, or is
    a function of (iso, how many asked so far, the moment)."""
    def __init__(self, clock, plan=None, took=0.4):
        self.clock, self.plan, self.took, self.asked, self.lock = clock, plan or {}, took, [], threading.Lock()
        self.seen = []

    def __call__(self, url, retries=3):
        m = re.search(r"cta-cap-([a-z]{2})\.json$", url)
        iso = m.group(1).upper() if m else "index"
        assert m or url == B.INDEX
        with self.lock:
            self.asked.append((iso, self.clock.monotonic(), retries))
            n = len(self.asked)
        self.seen.append(HL.busy())
        a = self.plan(iso, n, self.clock.monotonic()) if callable(self.plan) else self.plan.get(iso)
        err = isinstance(a, BaseException)
        self.clock.sleep(20.0 if err and getattr(a, "code", None) is None else self.took)
        if err:
            raise a
        return a if a is not None else {"data": {i: {} for i in ISOS}} if iso == "index" else page(iso)

    def isos(self):
        return [a[0] for a in self.asked]

    def gaps(self):
        t = [a[1] for a in self.asked]
        return [round(b - a, 3) for a, b in zip(t, t[1:])]


class Clock:
    """A clock nobody waits for: sleeping moves it."""
    def __init__(self):
        self.t = 1000.0

    def monotonic(self):
        return self.t

    def sleep(self, s):
        assert s >= 0
        self.t += s


CLOCK = Clock()
FAKE = types.SimpleNamespace(monotonic=CLOCK.monotonic, sleep=CLOCK.sleep, time=time.time, strftime=time.strftime,
                             localtime=time.localtime, gmtime=time.gmtime)


class FakeCond(threading.Condition):
    """watchouts' _cond when nothing else runs: waiting moves the clock."""
    def wait(self, timeout=None):
        CLOCK.sleep(timeout)


REAL = {"time": time, "cond": W._cond, "fetch": rates.fetch_json, "out": B.OUT, "code": HL.CODE}
WEST = types.ModuleType("fxtracker.westnile")
WEST.busy = []
WEST.get = lambda info=None: WEST.busy.append(HL.busy())    # no West Nile this time (None): the old one stays
sys.modules["fxtracker.westnile"] = fxtracker.westnile = WEST

OLD = {"built": "2026-11-30", "source": "s", "url": "u", "c": {i: {"h": ["Malaria"], "s": "old-" + i.lower()} for i in ISOS},
       "w": {"source": "ECDC", "season": "2026", "built": "2026-11-30", "c": {"IT": {"t": "ECDC: 1 case in the 2026 season"}}}}
B.OUT = os.path.join(TMP, "health.json")


def start(plan=None, fake=True, took=0.4):
    """A server just started with the document of Nov 30, nobody in line for Canada."""
    with open(B.OUT, "w", encoding="utf-8") as f:
        json.dump(OLD, f)
    HL._mem.update(doc=None, code=None)
    HL._static.update(doc=None, mtime=None)
    W._cache.clear()
    W._retry_at.clear()
    W._warm_at[0] = B._next[0] = 0.0
    W._reader_at[0] = float("-inf")
    for m in (W, B, HL):
        m.time = FAKE if fake else REAL["time"]
    W._cond = FakeCond() if fake else REAL["cond"]
    W.WARM_GAP, W.WARM_HOLD = GAP, HOLD
    rates.fetch_json = feed = Feed(CLOCK if fake else time, plan, took)
    del WEST.busy[:]
    return feed


def quiet(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = fn(*a, **k)
    return r, buf.getvalue()


# --- a refresh Canada answers ---------------------------------------------------------------------
print("A refresh Canada answers:")
f = start()
before, t0 = HL.get_doc(), CLOCK.t
r, out = quiet(HL.refresh)
doc = HL.get_doc()
results.append(ok(r and f.isos() == ["index"] + ISOS and doc["built"] == time.strftime("%Y-%m-%d") and doc["c"]["AA"]["h"] == ["Dengue"],
                  "due since Dec 7: the index, then each of the %d pages once" % len(ISOS)))
results.append(ok(set(f.gaps()) == {GAP} and GAP == 5.0, "every request %.1f s after the last one's start (%.0f min in all)"
                  % (GAP, (CLOCK.t - t0) / 60)))
results.append(ok({a[2] for a in f.asked} == {1}, "one try each"))
mirror = os.path.join(TMP, "mirror")
os.makedirs(mirror)
for iso in ISOS:
    with open(os.path.join(mirror, "cta-%s.json" % iso.lower()), "w", encoding="utf-8") as fh:
        json.dump(page(iso), fh)
with open(os.path.join(mirror, "index.json"), "w", encoding="utf-8") as fh:
    json.dump({"data": {i: {} for i in ISOS}}, fh)
same, _ = B.build(local_dir=mirror)
results.append(ok(doc == dict(same, w=OLD["w"]), "the same document as from a folder of those pages, West Nile kept"))
results.append(ok(not any(f.seen) and WEST.busy == [True] and not HL.busy(),
                  "busy while it works (West Nile), not while it waits for a page, nor after"))
results.append(ok("refresh started" in out and "built 2026-11-30" in out and "rebuilt in" in out, "the log says when it starts and ends"))
r, out = quiet(HL.refresh)
results.append(ok(r is False and len(f.asked) == len(ISOS) + 1 and not out, "a fresh document: the next check asks for nothing"))
f = start(took=7.0)
quiet(HL.refresh)
results.append(ok(set(f.gaps()) == {7.0}, "answers slower than the gap: one request at a time all the same"))

# --- Canada stops answering -------------------------------------------------------------------------
print("Canada stops answering:")
f = start(lambda iso, n, t: DOWN() if n > 12 else None)
before = HL.get_doc()
r, out = quiet(HL.refresh)
results.append(ok(r is False and len(f.asked) == 12 + 4, "after 4 failures in a row it asks for no more (%d requests)" % len(f.asked)))
results.append(ok(f.gaps()[-3:] == [20 + HOLD] * 3 and HOLD == 600.0, "... which were 10 minutes apart, not a minute's knocking (%s)" % f.gaps()[-4:]))
results.append(ok(HL.get_doc() is before and before == OLD and not HL._running.locked(), "the document of Nov 30 is served on, the same object"))
results.append(ok("4 pages failed, 4 in a row" in out and "timed out" in out and "keeping the copy built 2026-11-30" in out, "the log says so: %s" % out.strip().splitlines()[-1]))
results.append(ok(W._warm_at[0] == CLOCK.t + HOLD, "and the renders' line waits 10 minutes too"))
f.plan = {}
CLOCK.sleep(HL.CHECK_EVERY)
r, out = quiet(HL.refresh)
results.append(ok(r and f.isos()[16:] == ["index"] + ISOS, "the next check starts over, and Canada answering, rebuilds it"))

f = start({"index": DOWN()})
r, out = quiet(HL.refresh)
results.append(ok(r is False and f.isos() == ["index"] and "index didn't load" in out and W._warm_at[0] == CLOCK.t + HOLD,
                  "no answer for the index: one request, and the line waits"))

f = start({i: DOWN() for i in ISOS[3:6] + ISOS[7:9]})
r, out = quiet(HL.refresh)
c = HL.get_doc()["c"]
results.append(ok(r and len(f.asked) == len(ISOS) + 1 and all(c[i] == OLD["c"][i] for i in ISOS[3:6] + ISOS[7:9]) and c[ISOS[6]]["h"] == ["Dengue"],
                  "3 in a row, an answer, 2 more: it goes on, and those 5 keep their old rows"))
f = start({i: DOWN() for i in ISOS[::2]})
r, out = quiet(HL.refresh)
results.append(ok(r is False and len(f.asked) == 1 + 11 and "6 pages failed, stopping" in out, "every other page failing: the 6th ends it"))

f = start({i: HTTP(404) for i in ISOS[:5]})
r, out = quiet(HL.refresh)
results.append(ok(r and set(f.gaps()) == {GAP}, "five 404s in a row are answers: no waiting, no giving up"))
f = start({i: HTTP(404) for i in ISOS[:9]})
r, out = quiet(HL.refresh)
results.append(ok(r is False and len(f.asked) == 1 + 6, "... six are too many failures for one document"))
for what, reply in (("a 404", HTTP(404)), ("a 410", HTTP(410)), ("a page without a Health tab", {"data": {"eng": {"name": "Land AD"}}})):
    f = start(dict({i: DOWN() for i in ISOS[:3] + ISOS[4:5]}, **{ISOS[3]: reply}))
    r, _ = quiet(HL.refresh)
    results.append(ok(r and len(f.asked) == len(ISOS) + 1, "3 failures, %s, 1 more: Canada answered in between, so it goes on" % what))

for hollow in ({}, {"data": {}}, {"data": {"eng": {}}}):
    f = start({ISOS[5]: hollow})
    r, out = quiet(HL.refresh)
    results.append(ok(r and HL.get_doc()["c"].get(ISOS[5]) == OLD["c"][ISOS[5]] and "failed: %s" % ISOS[5] in out,
                      "a 200 holding %s: a failure, logged, and the country keeps its old row" % json.dumps(hollow)))
f = start({i: {} for i in ISOS[20:60]})
r, _ = quiet(HL.refresh)
results.append(ok(r is False and len(f.asked) == 1 + 20 + 4 and HL.get_doc() == OLD, "... and forty of them end it at the 4th, the old document whole"))

for err, held in ((HTTP(429), True), (HTTP(503), False), (ValueError("not JSON"), False), (TimeoutError("slow"), True), (ConnectionResetError("reset"), True)):
    f = start({ISOS[0]: err})
    r, _ = quiet(HL.refresh)
    results.append(ok(r and (f.gaps()[1] >= HOLD) == held, "%s %s on one page: %s" % (
        type(err).__name__, getattr(err, "code", ""), "the next waits 10 minutes" if held else "the next goes at the usual pace")))


class Knocked(FakeCond):
    """The line while readers keep opening pages that hang: whoever waits for
    its turn finds the hold renewed."""
    def wait(self, timeout=None):
        CLOCK.sleep(timeout)
        assert CLOCK.t - f.asked[-1][1] < 86400, "a day in line"
        W._warm_at[0] = max(W._warm_at[0], CLOCK.t + HOLD / 2)


f = start(lambda iso, n, t: setattr(W, "_cond", KNOCKED) if n == 11 else None)
KNOCKED, before = Knocked(), HL.get_doc()
r, out = quiet(HL.refresh)
last = f.asked[-1][1]
results.append(ok(r is False and len(f.asked) == 11 and W.TURN_MAX == 7200 and 0 <= CLOCK.t - last - W.TURN_MAX <= 1,
                  "others' failures renewing the hold for good: it gives up its place after 2 hours (%.0f min)" % ((CLOCK.t - last) / 60)))
results.append(ok("refresh failed after" in out and "no turn" in out and "2 h" in out and HL.get_doc() is before and not HL._running.locked() and not HL.busy(),
                  "... says so, and leaves the document and the lock: %s" % out.strip().splitlines()[-1]))
W._cond = FakeCond()
CLOCK.sleep(HL.CHECK_EVERY)
f.plan = {}
r, _ = quiet(HL.refresh)
results.append(ok(r and f.isos()[11:] == ["index"] + ISOS, "... so the next check can rebuild it"))

# --- the thread: first check, then every 6 hours, whatever a refresh does ------------------------------
print("The checks:")
f = start(lambda iso, n, t: DOWN())
slept, done, me = [], threading.Event(), threading.main_thread()


def nap(s):
    if threading.current_thread() is me or len(slept) >= 4:
        done.set()
        threading.Event().wait()       # parks this daemon thread for the rest of the run
    slept.append(s)
    CLOCK.sleep(s)


checks, refresh = [], HL.refresh


def second_breaks(*a, **k):
    checks.append(1)
    if len(checks) == 2:
        raise RuntimeError("not one of build()'s")
    return refresh(*a, **k)


HL.time, HL.refresh = types.SimpleNamespace(**dict(vars(FAKE), sleep=nap)), second_breaks
os.environ["HEALTH_REFRESH"] = "1"
_, out = quiet(lambda: (HL.start_refresher(), done.wait(10)))
os.environ.pop("HEALTH_REFRESH")
HL.refresh = refresh
results.append(ok(slept == [900] + [6 * 3600] * 3 and len(checks) == 4 and f.isos() == ["index"] * 3 and "check failed: not one" in out,
                  "first 15 minutes after boot, then every 6 hours, one request each while Canada is down, one check breaking or not (%s)" % slept))

# --- the renders and the refresh at once, on the real clock ----------------------------------------------
print("The guides' renders and the refresh at once:")
GONE = lambda: HL._running.locked() or W._workers[0] or W._warming or W._fetching


def until(cond, secs=5.0):
    end = time.time() + secs
    while time.time() < end and not cond():
        time.sleep(0.003)
    return bool(cond())


def both(plan=None, gap=0.15, hold=0.0, only=None):
    f = start(plan, fake=False)
    f.clock = types.SimpleNamespace(monotonic=time.monotonic, sleep=lambda s: None)      # answered, or refused, at once
    W.WARM_GAP, W.WARM_HOLD = gap, hold
    return f, threading.Thread(target=lambda: HL.refresh(force=True, only=only), daemon=True)


def mine(f):
    """What was asked for, the refresh's in capitals and the renders' or a reader's in small letters."""
    return [i if tries == 1 else i.lower() for i, _, tries in f.asked]


PAGES = set(ISOS[:6])
with contextlib.redirect_stdout(io.StringIO()):
    f, th = both(only=PAGES)
    W.warm("JP")
    until(lambda: f.asked)
    for iso in ("TH", "VN", "MA", "CL"):
        W.warm(iso)
    th.start()
    until(lambda: len(f.asked) == 8)            # the refresh has had the index and two pages
    W.warm("KE")
    W.warm("EG")
    t0 = time.monotonic()
    a, old = W.lookup("PE")
    took = time.monotonic() - t0
    until(lambda: not GONE())
order = mine(f)
line = [t for (i, t, _) in f.asked if i != "PE"]
gaps = [b - a for a, b in zip(line, line[1:])]
# Seen from the feed, a thread's start after the turn was taken: on a busy machine two come a little closer than the gap.
results.append(ok(len(line) == 14 and min(gaps) >= 0.05 and line[-1] - line[0] >= 13 * 0.15 - 0.1, "one request at a time from the two of them, 150 ms apart (%s)"
                  % " ".join("%.0f" % (1000 * g) for g in gaps)))
order.remove("pe")
results.append(ok(order[:8] == ["jp", "th", "vn", "ma", "cl", "index"] + ISOS[:2] and order[8:] == ["ke", "eg"] + ISOS[2:6],
                  "the renders first, whenever one asks: %s" % " ".join(order)))
results.append(ok(a["watchouts"] and not old and took < 0.06, "a reader's own fetch waits for neither (%.0f ms)" % (1000 * took)))

gate = threading.Event()
with contextlib.redirect_stdout(io.StringIO()):
    f, th = both(lambda iso, n, t: gate.wait(5) and None if iso in ("JP", "TH") else None, gap=0.03, only=set(ISOS[:2]))
    for iso in ("JP", "TH", "VN"):
        W.warm(iso)
    until(lambda: len(f.asked) == 2)
    th.start()
    time.sleep(0.2)
    stuck = mine(f)
    gate.set()
    until(lambda: not GONE())
results.append(ok(stuck == ["jp", "th"] and mine(f) == ["jp", "th", "vn", "index"] + ISOS[:2],
                  "two renders' fetches hanging and a third in line: the refresh waits behind it too"))

gate = threading.Event()
box, W.FETCH_BOX = W.FETCH_BOX, 0.1
with contextlib.redirect_stdout(io.StringIO()) as log:
    f, th = both(lambda iso, n, t: gate.wait(5) and None if iso == ISOS[0] else None, gap=0.01, hold=0.2, only=set(ISOS[:2]))
    th.start()
    th.join(3)
W.FETCH_BOX = box
gate.set()
results.append(ok(not th.is_alive() and f.isos() == ["index"] + ISOS[:2] and f.asked[2][1] - f.asked[1][1] >= 0.29 and "failed: AA (Canada took over" in log.getvalue(),
                  "a reply that never ends is written off, and is no answer"))

gate = threading.Event()
with contextlib.redirect_stdout(io.StringIO()):
    f, th = both(lambda iso, n, t: gate.wait(3) and None if iso == ISOS[0] else None, gap=0.01, only=set(ISOS[:1]))
    th.start()
    until(lambda: len(f.asked) == 2)
    t0 = time.monotonic()
    a, old = W.lookup("PE")
    took = time.monotonic() - t0
    hung = th.is_alive()
    gate.set()
    until(lambda: not GONE())
results.append(ok(hung and a["watchouts"] and not old and took < 1, "the refresh's page hanging: a reader's notes come at once (%.2f s)" % took))

with contextlib.redirect_stdout(io.StringIO()):
    f, th = both(gap=0.5, only=set(ISOS[:3]))
    th.start()
    until(lambda: len(f.asked) == 2)
    for iso in ("PE", "CL", "AR", "UY", "BO", "EC", "CO", "BR"):        # a guide every 100 ms, past the refresh's next turn
        W.lookup(iso)
        time.sleep(0.1)
    until(lambda: not GONE())
at = {i: t for i, t, _ in f.asked}
readers = [t for i, t, tries in f.asked if tries != 1]
after = [min([t - r for r in readers if r <= t] or [9]) for t in (at[ISOS[1]], at[ISOS[2]])]
results.append(ok(len(readers) == 8 and len(f.asked) == 12 and min(after) >= 0.4, "readers opening one guide after another: the refresh's next page waits the gap after the last (%.2f s)" % after[0]))

for what, err, held in (("no answer", DOWN(), True), ("a 503", HTTP(503), False)):
    with contextlib.redirect_stdout(io.StringIO()):
        f, th = both({ISOS[0]: err}, hold=0.5, only=set(ISOS[:3]))
        th.start()
        until(lambda: len(f.asked) == 2 and (W._warm_at[0] - time.monotonic() > 0.2 or not held))
        W.warm("JP")
        until(lambda: not GONE())
    t = dict((i, t) for i, t, _ in f.asked)
    waited = min(t["JP"], t[ISOS[1]]) - t[ISOS[0]]
    results.append(ok((waited >= 0.45) == held and mine(f)[2] == "jp", "%s for the refresh: the renders' line %s too (%.2f s), and goes first after it"
                      % (what, "waits" if held else "goes on", waited)))
    with contextlib.redirect_stdout(io.StringIO()):
        f, th = both({"JP": err}, hold=0.5, only=set(ISOS[:2]))
        W.lookup("JP")                          # a reader's fetch, or a render's: the same rule
        th.start()
        until(lambda: th.is_alive() is False and not GONE())
    waited = f.asked[1][1] - f.asked[0][1]
    results.append(ok((waited >= 0.45) == held and mine(f) == ["jp", "index"] + ISOS[:2], "%s for a guide's notes: the refresh %s (%.2f s)"
                      % (what, "waits" if held else "goes on", waited)))

# --- the CLI --------------------------------------------------------------------------------------------
print("By hand (python3 -m fxtracker.build_health):")
f = start(took=1.0)
_, out = quiet(B.main, [])
with open(B.OUT, encoding="utf-8") as fh:
    new = json.load(fh)
results.append(ok(set(f.gaps()) == {6.0} and {a[2] for a in f.asked} == {1} and new == dict(doc, built=new["built"]) and "20 minutes" in out,
                  "5 s from an answer to the next request, the index's too, one try each; the same document"))
f = start(lambda iso, n, t: DOWN() if n > 30 else None)
with open(B.OUT, "rb") as fh:
    raw = fh.read()
try:
    quiet(B.main, [])
    code = None
except SystemExit as e:
    code = str(e.code)
with open(B.OUT, "rb") as fh:
    kept = fh.read() == raw
results.append(ok(code and "4 in a row" in code and len(f.asked) == 34 and kept, "Canada gone: 4 more requests, a non-zero exit, the file as it was"))
f = start({"index": DOWN()})
try:
    quiet(B.main, [])
    code = None
except SystemExit as e:
    code = str(e.code)
results.append(ok(code and "index didn't load" in code and len(f.asked) == 1, "no index: the same, after one request"))
f = start()
quiet(B.main, ["AB", "AC"])
with open(B.OUT, encoding="utf-8") as fh:
    new = json.load(fh)
results.append(ok(f.isos() == ["index", "AB", "AC"] and new["built"] == "2026-11-30" and new["c"]["AB"]["h"] == ["Dengue"] and new["c"]["AD"] == OLD["c"]["AD"],
                  "a few countries by name: only their pages, and the file keeps its date"))

for m in (W, B, HL):
    m.time = REAL["time"]
W._cond, rates.fetch_json, B.OUT = REAL["cond"], REAL["fetch"], REAL["out"]
shutil.rmtree(TMP, ignore_errors=True)
print("\n%d/%d passed" % (sum(map(bool, results)), len(results)))
sys.exit(0 if all(results) else 1)
