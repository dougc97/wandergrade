"""What the server asks Canada for, and when (fxtracker/canada.py, with its two
keepers, watchouts.py and health.py, and server.py's lists), without the
network and on a clock the test moves.

    /usr/bin/python3 scripts/test_canada_line.py

Canada's two lists (since 2026-12-09):
  * the levels come from its new list, an ordinary feed of server.py's; which
    page files to read, whether a copy is current and what day it speaks for
    from the old one, which only canada.py reads. The new list dates every
    country later than the old one does, and no page is ever read for that;
  * either can fail, or refuse for hours, without the other noticing; the new
    one answering at the old one's address is no list of the page files;
  * a reply that never ends is written off, and with no copy of the levels at
    all nobody waits for them twice;
  * the first boot after the move has only the levels as main 70e6584 stored
    them; when the old files start moving again, everything resumes by itself;
  * the change record sees no change when the source moves (the real files).

The page files:
  * their list decides: a copy whose page it hasn't changed is served as
    current at any age, after a restart too, and only changed pages are read;
  * the safety net reads every page once in 21 days even so;
  * nobody waits for Canada with a copy in hand; without one, GIVE_UP at most,
    and not at all while it is refusing;
  * one gate: a request a minute at most from the line, one try each; a refusal
    shuts it to everything for 30 minutes, doubling to 6 h, and the list goes
    first when it reopens;
  * one page read feeds the notes and /health.json, whose "built" never says
    more than Canada's list;
  * a list Canada stopped rewriting dates everything read under it, and so does
    one it hasn't answered for over a day; the same old text never gets a later day;
  * files moved, emptied, undated or behind their list wipe nothing, vouch for
    nothing and don't take the line from the pages that are ready;
  * the line's thread outlives a bad step, wakes for a reader, and writes off a
    request that never ends;
  * a week of readers and crawlers, a restart in the middle: with the list
    frozen, with 93 countries published in a day, with 60 of those files late,
    with Canada refusing for 12 h.
"""
import contextlib
import copy
import inspect
import io
import json
import os
import sys
import threading
import time as real_time
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.update(UPSTASH_REDIS_REST_URL="http://127.0.0.1:9", UPSTASH_REDIS_REST_TOKEN="x")
for k in ("RENDER", "HEALTH_REFRESH"):
    os.environ.pop(k, None)
import server  # noqa: E402
from fxtracker import accounts, advhistory, advisories, advmemory, build_health, canada, health, rates, watchmem, watchouts  # noqa: E402

results = []


def ok(cond, msg):
    results.append(bool(cond))
    print("  %s  %s" % ("PASS" if cond else "FAIL", msg))


class Clock:
    """The modules' `time`: moved by the test and by what a request takes."""
    def __init__(self, at):
        self.t = at

    def time(self):
        return self.t

    monotonic = time

    def sleep(self, s):
        self.t += max(0, s)

    def gmtime(self, s=None):
        return real_time.gmtime(self.t if s is None else s)

    def strftime(self, fmt, t=None):
        return real_time.strftime(fmt, t or self.gmtime())

    def __getattr__(self, name):
        return getattr(real_time, name)


MIN, HOUR, DAY = 60, 3600, 86400
START = 1798099200                          # 2026-12-24 08:00 UTC
CLOCK = Clock(START)
for m in (server, advisories, advmemory, canada, health, watchmem, watchouts):
    m.time = CLOCK
_wait = threading.Event.wait


# ---- storage, and Canada ---------------------------------------------------------
KV, STORE = {}, {"down": False, "log": [], "ttl": {}}


def redis(*cmd):
    STORE["log"].append(cmd[0] + " " + str(cmd[1]))
    if STORE["down"]:
        raise OSError("storage is down")
    if cmd[0] == "SET":
        KV[cmd[1]], STORE["ttl"][cmd[1]] = cmd[2], cmd[3:]
        return "OK"
    return [KV.get(k) for k in cmd[1:]] if cmd[0] == "MGET" else KV.get(cmd[1])


accounts._redis = redis
advhistory.record_and_annotate = lambda source, payload: payload
server._adv_remember = lambda src, hit: advmemory.save(src, *hit)       # on this thread

MONTHS = {v: k for k, v in canada._MONTHS.items()}
SEED = json.load(open(watchmem.SEED, encoding="utf-8"))["items"]


def friendly(stamp):
    return "%s %d, %s %s EST" % (MONTHS[int(stamp[5:7])], int(stamp[8:10]), stamp[:4], stamp[11:16])


def ottawa(at):
    return real_time.strftime("%Y-%m-%d %H:%M", real_time.gmtime(at - 5 * HOUR))


class Refused(OSError):
    pass


class Status(Exception):
    def __init__(self, code):
        Exception.__init__(self, "HTTP %d" % code)
        self.code = code


class Host:
    """Canada's files: published[ISO], and when its list was written (None: just
    now). It cuts off an address after 12 requests in a minute, for hours
    (Render, 2026-12-23), or while `down`."""
    def __init__(self):
        self.published = {i: e["pub"] for i, e in SEED.items()}
        self.generated = "2026-12-09 12:40"
        self.asked, self.down, self.shut_until, self.special, self.lag = [], (0, 0), 0, {}, {}

    def fetch(self, url, retries=3, **_kw):
        what = "list" if url == canada.LIST else url[-7:-5].upper()
        self.asked.append((CLOCK.t, what, retries))
        if len([1 for at, _w, _r in self.asked if at > CLOCK.t - MIN]) > 12:
            self.shut_until = CLOCK.t + 5 * HOUR
        if self.down[0] <= CLOCK.t < self.down[1] or CLOCK.t < self.shut_until:
            CLOCK.t += 20
            raise Refused("timed out")
        CLOCK.t += 0.5
        got = self.special.get(what)
        if isinstance(got, Exception):
            raise got
        if got is not None:
            return got
        return self.list() if what == "list" else self.page(what)

    def list(self):
        return {"metadata": {"generated": {"date": (self.generated or ottawa(CLOCK.t)) + ":17"}},
                "data": {i: {"country-iso": i, "date-published": {"date": p + ":00"},
                             "advisory-state": LEVEL.get(i, 1),
                             "eng": {"name": i, "friendly-date": friendly(p), "advisory-text": "x"}}
                         for i, p in self.published.items()}}

    def page(self, iso):
        p = self.lag.get(iso) or self.published[iso]
        return {"data": {"advisory-state": 0, "eng": {
            "name": iso, "url-slug": iso.lower(), "friendly-date": friendly(p), "advisories": "",
            "security": "<h3>Crime</h3><p>Petty crime occurs, as of %s.</p>" % p,
            "health": "<h3>Insects and Illness</h3><details><summary>Dengue</summary><p>In %s, dengue is a risk to "
                      "travellers.</p></details>" % iso}}}

    def count(self, since=0, kind=None):
        return len([1 for at, w, _r in self.asked if at >= since and (kind is None or (w == "list") == (kind == "list"))])


LEVEL = {"UA": 3, "HT": 3, "PK": 2}


class Site:
    """Canada's new list, on a host of its own: every page dated later than its
    file is, as on 2026-12-24, and no date of the list itself."""
    def __init__(self):
        self.level, self.dated = dict(LEVEL), {i: "2026-12-18 16:21" for i in SEED}
        self.asked, self.down, self.special = [], (0, 0), None

    def fetch(self, retries):
        self.asked.append((CLOCK.t, retries))
        if self.down[0] <= CLOCK.t < self.down[1]:
            CLOCK.t += advisories.CA_BOX
            raise Refused("timed out")
        CLOCK.t += 0.5
        if isinstance(self.special, threading.Event):
            self.special.wait(30)               # a reply trickling in
        if isinstance(self.special, Exception):
            raise self.special
        return self.list() if self.special is None else None if self.special == "null" else self.special

    def list(self):
        return {"metadata": {"api-version": "2", "date-created": CLOCK.strftime("%Y-%m-%dT%H:%M:%S.0047877-05:00"), "http-status-code": "200",
                             "error-message": None},
                "data": {i: {"country-iso": i, "date-published": {"date": p + ":45", "asp": p.replace(" ", "T") + ":45.36-05:00"},
                             "advisory-state": self.level.get(i, 1),
                             "eng": {"name": i, "url-slug": i.lower(), "friendly-date": friendly(p), "advisory-text": "y"}}
                         for i, p in self.dated.items()}}


HOST, SITE = Host(), Site()
rates.fetch_json = lambda url, retries=3, **kw: SITE.fetch(retries) if url == advisories.CA_FEED else HOST.fetch(url, retries)


def other_list(src, n):
    """The US and German feeds: their own rows, a gap where Canada's fills in."""
    def f():
        items = [{"iso": i, "country": i, "level": 1, "level_text": "", "link": ""} for i in sorted(SEED)[:n] + [src.upper() + "x"]]
        return {"items": items, "count": n, "matched": n, "source": src, "source_name": src, "source_url": ""}
    return f


advisories._us_advisories, advisories._german_advisories = other_list("us", 200), other_list("de", 150)


class NoThread:
    def __init__(self, *a, **k):
        pass

    def start(self):
        pass


class Inline:
    """A thread of server.py's (_adv_refresh, _recall_canada), run where it is
    started (the clock is the test's), or once `later` has its readers served."""
    later = None

    def __init__(self, target=None, args=(), daemon=None):
        self.run = lambda: target(*args)

    def start(self):
        self.run() if Inline.later is None else Inline.later.append(self.run)

    def join(self, timeout=None):
        pass


THREADS = types.SimpleNamespace(**{k: getattr(threading, k) for k in ("Event", "Lock", "RLock", "Timer", "BoundedSemaphore")}, Thread=Inline)
server.threading = THREADS


OUT = io.StringIO()
LINE0, GATE0 = dict(canada._line), dict(canada._gate)


def boot(sweep=True, storage=True):
    """A fresh process: nothing in hand, main()'s steps for Canada, and the line
    in the test's hands (canada.step)."""
    server._adv_cache.clear(), server._upstream_fail.clear(), server._adv_refresh_failing.clear()
    server._adv_mem_next.clear(), server._adv_asked.clear(), advisories._feed_memo.clear()
    watchouts._cache.clear(), watchouts._retry_at.clear()
    watchouts._recalled[0] = False
    health._now.update(doc=None, pub={}, read={}, west=0.0, recalled=False)
    canada._gate.update(GATE0)
    canada._sent.clear(), canada._sent.append(float("-inf")), canada._wanted.clear(), canada._later.clear()
    canada._line.update(LINE0)
    canada._list, canada._recalled[0], BOOTED[0] = None, False, True
    if not storage:
        KV.clear()
    watchmem.turn_on()
    thread, canada.threading.Thread = canada.threading.Thread, NoThread
    try:
        canada.start(sweep=sweep)
    finally:
        canada.threading.Thread = thread
    advisories.ca_in_hand = lambda: server._adv_cached("ca")
    with contextlib.redirect_stdout(OUT):
        server._recall_canada()


BOOTED = [False]


def run(seconds, reader=None, every=10 * MIN):
    """The line for `seconds`, its own pauses kept, a reader between two steps;
    after a boot, main()'s one request for the levels first."""
    end, look = CLOCK.t + seconds, CLOCK.t + 10
    visit = CLOCK.t
    with contextlib.redirect_stdout(OUT):
        if BOOTED[0]:
            BOOTED[0] = False
            server._adv_refresh("ca", force=True)
        while CLOCK.t < end:
            if reader and CLOCK.t >= visit:
                reader()
                visit = CLOCK.t + every
            if CLOCK.t >= look or canada._wanted:
                look = CLOCK.t + max(1.0, canada.step())
            CLOCK.t = max(CLOCK.t + 1, min(look, visit if reader else look, end))


def said():
    s = OUT.getvalue()
    OUT.seek(0), OUT.truncate()
    return s


def fresh(**kw):
    """Canada as it was on Dec 24, nothing stored, a boot."""
    global HOST, SITE
    HOST, SITE, CLOCK.t = Host(), Site(), float(START)
    KV.clear(), STORE["log"].clear()
    boot(**kw)
    said()


def note(iso):
    got, old = watchouts.lookup(iso)
    return got, old


def net_due():
    """The countries whose turn in the safety net has come since the seed was read."""
    return {i for i in SEED if canada._slot(i, CLOCK.t) > SEED[i]["at"]}


def land():
    """The page files' list as Canada has it now, read out of the line's turn."""
    with contextlib.redirect_stdout(OUT), contextlib.suppress(Exception):
        canada._read_list()


try:
    print("What the list says:")
    ok(canada.stamp("December 1, 2026 06:46 EST") == "2026-12-01 06:46" and canada.stamp("July 14, 2026 15:09 EDT") == "2026-07-14 15:09"
       and canada.stamp("") == canada.stamp(None) == canada.stamp("Dec 1") == "", "a page's own date reads as the list's")
    fresh()
    before = CLOCK.t
    a, old = note("JO")
    ok(HOST.count() == 0 and old and a["as_of"] == "2026-12-09" and a["regional"] and CLOCK.t == before,
       "with no list yet, the seed's copy is served at once, dated the day Canada had written its files when it was read (%s)" % a.get("as_of"))
    run(2 * MIN)
    a, old = note("JO")
    ok(HOST.asked[0][1] == "list", "the line asks for the list first")
    ok(not old and a["as_of"] == "2026-12-09", "with it in hand the same copy is Canada's current page (cacheable), dated by the "
       "list Canada wrote 15 days ago")
    canada.FROZEN_DAYS, keep = None, canada.FROZEN_DAYS
    ok("as_of" not in note("JO")[0], "FROZEN_DAYS None drops that date, and nothing else")
    canada.FROZEN_DAYS = keep
    HOST.generated = None
    run(6 * HOUR)
    a, old = note("JO")
    ok(not old and "as_of" not in a and HOST.count(kind="list") == 2, "a list written today: the date goes away by itself, with the next list")
    log = [x for x in OUT.getvalue().split("\n") if x.startswith("[canada] page files' list of ")]
    ok(len(log) == 2 and "Canada generated it 2026-12-09 12:40 (Ottawa), 15 days ago; 0 of 229 countries have changed since our copies" in log[0]
       and "generated it 2026-12-24" in log[1], "each list that lands is one log line")
    said()

    print("Only what changed:")
    fresh()
    run(MIN)
    t0, HOST.published["JO"], HOST.published["HT"], HOST.published["AD"] = CLOCK.t, "2026-12-15 09:00", "2026-12-15 09:20", "2026-12-15 09:40"
    HOST.generated = None
    run(6 * HOUR - 2 * MIN)
    a, old = note("JO")
    got = {w for at, w, _r in HOST.asked if at >= t0}
    net = net_due()
    ok(not old and got - net <= {"list"}, "until the list says so, no changed page is read (%s)" % sorted(got - net))
    run(15 * MIN)
    later = [w for at, w, _r in HOST.asked if at >= t0 + 5 * HOUR and w not in net]
    ok(later == ["list", "HT", "AD", "JO"],
       "the three that changed are read, the highest level first (%s)" % later)
    ok("as of 2026-12-15 09:00" in note("JO")[0]["watchouts"][0]["d"] and not note("JO")[1],
       "a copy read on Dec 23 is not current for a page dated Dec 15: Canada's file stood still from the 9th")
    ok("3 of 229 countries have changed since our copies (HT AD JO)" in OUT.getvalue(), "the log names them")
    ok(all(r == 1 for _a, _w, r in HOST.asked), "one try each")
    said()

    print("The day a copy speaks for:")
    fresh()
    run(MIN)
    HOST.published.update(JO="2026-12-20 10:00", PK="2026-12-23 23:50", FR="2026-12-24 02:00")
    HOST.generated = "2026-12-24 02:20"
    land()
    ok([note(i)[0].get("as_of") for i in ("JO", "PK", "FR", "IT")] == ["2026-12-09"] * 3 + [None] and note("JO")[1],
       "the list is written again: the old text keeps the day it had, Dec 9, until its new page is read; an unchanged one loses it")
    run(6 * MIN)
    ok("as_of" not in note("JO")[0] and json.loads(KV["wo:JO"])["wrote"] == "2026-12-24", "... and the new page has none, its list's day stored with it")
    HOST.published["PK"], HOST.generated = "2026-12-24 23:50", None
    CLOCK.t = START + DAY
    land()
    CLOCK.t += MIN
    watchouts._cache["pk"] = (CLOCK.t,) + watchouts._cache["pk"][1:3] + ("2026-12-25",)
    ok(note("PK")[0]["as_of"] == "2026-12-24", "a page read late in the day, its new file not up yet: the day it changed, not the day it was read")
    del HOST.published["VE"]
    land()
    n = len(HOST.asked)
    a, old = note("VE")
    ok(old and a["as_of"] == "2026-12-09" and a["watchouts"] and not canada.current("VE", CLOCK.t, "2026-12-25 01:00"),
       "a country the list has dropped: nothing says its copy is current, so it is dated")
    run(3 * MIN)
    ok("VE" not in [w for _a, w, _r in HOST.asked[n:]], "... and has no page to ask for")
    HOST.published["IT"] = "2026-12-26 10:00"
    HOST.special["list"] = {"metadata": {"generated": {"date": "2026-12-09 12:40:17"}}, "data": HOST.list()["data"]}
    HOST.special["list"]["data"].update({i: v for i, v in Host().list()["data"].items() if i == "IT"})
    CLOCK.t = START + 3 * DAY
    land()
    with contextlib.redirect_stdout(OUT):
        canada.read("IT")
    a, old = note("IT")
    ok(a["as_of"] == "2026-12-26" and not old, "a page ahead of a list that stands still: its own day, not the list's")
    for frozen_days, days, want in ((7, 0.9, None), (7, 2, "2026-12-24"), (None, 2, "2026-12-24"), (None, 28, "2026-12-24"), (7, 28, "2026-12-24")):
        fresh()
        canada.FROZEN_DAYS, keep = frozen_days, canada.FROZEN_DAYS
        HOST.generated = None
        run(MIN)
        HOST.published["JO"] = "2026-12-24 04:00"           # which nobody hears of
        HOST.down = (CLOCK.t, CLOCK.t + 100 * DAY)
        run(days * DAY)
        a, b = note("JO")[0].get("as_of"), None
        boot()
        b = note("JO")[0].get("as_of")
        canada.FROZEN_DAYS = keep
        ok(a == b == want, "no word from Canada for %s days%s: dated %s, after a restart too (%s, %s)" % (
            days, "" if frozen_days else ", FROZEN_DAYS None", want, a, b))
    fresh()
    HOST.generated = None
    run(MIN)
    HOST.special["list"] = Status(503)
    CLOCK.t += 3 * DAY
    with contextlib.redirect_stdout(OUT):
        canada.read("JO")
    ok("as_of" not in note("JO")[0] and note("IT")[0]["as_of"] == "2026-12-24", "... but not a page read today")
    said()

    print("What the list's dates mean:")
    fresh()
    HOST.published["JO"] = "2026-12-20 10:00"
    HOST.generated = "2026-12-20 10:20"
    run(3 * MIN)
    HOST.published["JO"], HOST.generated = "2026-12-18 09:00", "2026-12-20 09:40"
    land()
    was = note("JO")[1]
    HOST.generated = "2026-12-24 02:20"
    land()
    a, old = note("JO")
    health.recall()
    built = health.get_doc()["built"]
    ok(not was and old and a["as_of"] == built == "2026-12-20", "Canada goes back to an earlier page: the copy of the later one, its health row too, is not current "
       "once a list written after it says so (%s)" % built)
    run(5 * MIN)
    ok(note("JO")[0]["watchouts"][0]["d"].endswith("2026-12-18 09:00.") and not note("JO")[1] and health.get_doc()["built"] == "2026-12-24", "... and the earlier page is read")
    said()

    print("A page that is late or broken:")
    fresh()
    run(MIN)
    HOST.generated = None
    HOST.published["JO"], HOST.lag["JO"] = "2026-12-24 02:00", SEED["JO"]["pub"]
    land()
    CLOCK.t += MIN
    n = len(HOST.asked)
    a, old = note("JO")
    ok(old and a["as_of"] == "2026-12-09" and len(HOST.asked) == n, "a page the list says is newer: the copy at once, dated and not cacheable")
    run(50 * MIN)
    k = [w for _a, w, _r in HOST.asked].count("JO")
    HOST.lag.clear()
    run(25 * MIN)
    ok(k == 1 and [w for _a, w, _r in HOST.asked].count("JO") == 2 and not note("JO")[1],
       "a file older than its list is asked for again after an hour, not every minute")
    fresh()
    run(MIN)
    HOST.generated, HOST.published["JO"], HOST.lag["JO"] = None, "2026-12-24 02:00", SEED["JO"]["pub"]
    land()
    t0 = CLOCK.t
    run(4 * DAY)
    at = [round((a - t0) / HOUR) for a, w, _r in HOST.asked if w == "JO"]
    ok(at == [0, 1, 3, 7, 15, 31, 55, 79], "... then after 2, 4, 8, 16 and 24, at most once a day from there (hours: %s)" % at)
    HOST.published["JO"] = ottawa(CLOCK.t)
    del HOST.lag["JO"]
    land()
    run(5 * MIN)
    ok(not note("JO")[1] and not canada._put_off("JO")[1], "a new date for it starts afresh: read at once")
    fresh()
    run(MIN)
    HOST.generated = None
    HOST.published["PK"], HOST.special["PK"] = "2026-12-24 05:00", Refused("timed out")
    HOST.published["LB"] = "2026-12-24 05:00"
    land()
    run(5 * MIN)
    ok(canada.refusing() and [w for _a, w, _r in HOST.asked][-1] == "PK", "a page that hangs shuts the gate")
    run(40 * MIN)
    tail = [w for _a, w, _r in HOST.asked]
    tail = tail[tail.index("PK"):]
    ok(tail[:3] == ["PK", "list", "LB"], "... and doesn't come first again when it reopens (%s)" % tail)
    fresh()
    run(MIN)
    HOST.generated = None
    HOST.published.update(UA="2026-12-24 02:00", AD="2026-12-24 02:00", FR="2026-12-24 02:00")
    land()
    HOST.down, t0 = (CLOCK.t, CLOCK.t + 20 * MIN), CLOCK.t
    run(3 * HOUR, lambda: note("UA"))
    at = {i: [round((a - t0) / MIN) for a, w, _r in HOST.asked if w == i and a >= t0] for i in ("UA", "AD", "FR")}
    ok(max(at["AD"] + at["FR"]) < 40 and at["UA"][0] <= 2 and 60 <= at["UA"][1] <= 75 and len(at["UA"]) == 2 and not note("UA")[1],
       "Canada down for 20 minutes: the page then being asked for comes after the rest, within the hour, not 6 (minutes: %s)" % at)
    HOST.special["GH"] = HOST.page("GH")
    HOST.published["GH"] = "2026-12-24 06:00"
    HOST.special["GH"]["data"]["eng"].update({"friendly-date": friendly("2026-12-24 06:00"), "security": ""})
    HOST.special["IL"] = HOST.page("IL")
    HOST.published["IL"] = "2026-12-24 06:00"
    HOST.special["IL"]["data"]["eng"].update({"friendly-date": friendly("2026-12-24 06:00"), "health": ""})
    built = health.get_doc()["built"]
    land()
    said()
    run(5 * MIN)
    a, old = note("GH")
    log = OUT.getvalue()
    ok(a["watchouts"] and old and health.have("GH")[1] == "2026-12-24 06:00" and "GH: ValueError (a page without notes)" in log,
       "a page without notes doesn't wipe those in hand, nor keep it from the other keeper")
    rows = health.get_doc()["c"]
    ok(rows["IL"]["h"] and rows["PS"]["v"] and health.have("IL")[1] < "2026-12-24" and not note("IL")[1] and health.get_doc()["built"] == built
       and "IL: ValueError (a page without health advice)" in log,
       "one without health advice keeps the row (and Palestine's), which stays of its own day")
    said()

    print("Files moved, renamed or emptied:")
    count = lambda: (len(health.get_doc()["c"]), sum(bool((watchouts.cached(i) or {"watchouts": 0})["watchouts"]) for i in SEED))
    for code in (404, 410):
        for whose in ("the seed", "storage", "an own reading"):
            fresh()
            run(MIN)
            if whose != "the seed":
                with contextlib.redirect_stdout(OUT):
                    canada.read("IL")
            if whose == "storage":
                boot()
                run(MIN)
            was, row = dict(note("IL")[0]), health.get_doc()["c"]["IL"]
            HOST.special["IL"], HOST.published["IL"], HOST.generated = Status(code), "2026-12-24 02:00", "2026-12-24 02:20"
            land()
            said()
            run(40 * MIN)
            a, old = note("IL")
            ok(old and a["watchouts"] == was["watchouts"] and a["regional"] == was["regional"] and health.get_doc()["c"]["IL"] == row
               and OUT.getvalue().count("IL: ValueError (no page)") == 1 and [w for _a, w, _r in HOST.asked if w == "IL"][1:] in ([], ["IL"]),
               "a %d for a country with notes from %s: they stay, dated, one line in the log" % (code, whose))
    fresh()
    run(MIN)
    HOST.generated = None
    HOST.special.update({i: Status(404) for i in SEED})
    was = count()
    run(40 * DAY)
    boot()
    run(8 * HOUR)
    ok(count() == was == (231, 229), "every page gone for 40 days, the list as it was: every row and every note is still there (%s)" % (count(),))
    HOST.published["IL"] = ottawa(CLOCK.t)
    land()
    with contextlib.redirect_stdout(OUT):
        a, old = note("IL")
    ok(watchouts.cached("IL") is None and a.get("failed") and old and not a["watchouts"],
       "... once one of them changes, its copy, past 30 days, is no longer believed: \"failed\", which the guide says, never \"no notes\"")
    fresh()
    run(MIN)
    HOST.published, HOST.generated = {i: "2026-12-24 02:00" for i in SEED}, None
    page, HOST.page = HOST.page, lambda iso: (lambda p: p["data"]["eng"].update(health="") or p)(page(iso))
    land()
    run(6 * HOUR)
    ok(len(health.get_doc()["c"]) == 231 and health.get_doc()["built"] == "2026-12-09" and not any(note(i)[1] for i in SEED),
       "every page without its health section: the document keeps its rows and its day, and the notes are read all the same")
    said()

    print("A page without a date:")
    for name, gen, want in (("an old file", "2026-12-01 07:00:48", True), ("no file date either", None, True), ("written since", "2026-12-24 02:12:00", False)):
        fresh()
        run(MIN)
        HOST.published["JO"], HOST.generated = "2026-12-24 02:00", "2026-12-24 02:20"
        p = HOST.page("JO")
        del p["data"]["eng"]["friendly-date"]
        HOST.special["JO"] = dict(p, metadata={"generated": {"date": gen}}) if gen else p
        land()
        said()
        run(4 * MIN)
        a, old = note("JO")
        ok(old == want and ("as_of" in a) == want and OUT.getvalue().count("JO: a page without a date") == 1,
           "%s: %s, one line in the log" % (name, "not taken for the page the list dates" if want else "it is the page the list dates"))
        HOST.special.clear()
        run(70 * MIN)
        ok(not note("JO")[1] and [w for _a, w, _r in HOST.asked].count("JO") == (2 if want else 1), "... and %s" % ("asked for again within the hour" if want else "not asked for again"))
    said()

    print("The list itself:")
    fresh()
    run(MIN)
    hit = canada.in_hand()
    whole = dict(HOST.published)
    for left in (0, 3, 149):
        HOST.published = dict(list(whole.items())[:left])
        with contextlib.redirect_stdout(OUT):
            land()
        ok(canada.in_hand() is hit and not note("JO")[1], "a list with %d countries in it is no list: the last one stays" % left)
    said()

    print("Keeping a copy:")
    fresh()
    run(MIN)
    entry = watchouts._cache["jo"]
    watchouts._cache["jo"] = (CLOCK.t - 200 * DAY, entry[1], entry[2])
    a, old = note("JO")
    ok(a["regional"] and not old, "a copy the list confirms is served 200 days on, past KEEP")
    HOST.published["JO"] = "2026-12-24 05:00"
    land()
    ok(watchouts.cached("JO") is None, "one it doesn't is not")
    watchouts._cache["jo"] = (CLOCK.t - 29 * DAY, entry[1], "2026-11-20 10:00")
    ok(watchouts.cached("JO")["as_of"] == ottawa(CLOCK.t - 29 * DAY + 5 * HOUR)[:10], "... under 30 days old it is, dated")
    canada._list = None
    watchouts._cache["jo"] = (CLOCK.t - 31 * DAY, entry[1], entry[2])
    ok(watchouts.cached("JO") is None, "and with no list, nothing over 30 days old")

    print("Two lists:")
    ok(canada.written(SITE.list()) == "" and canada.written(Host().list()) == "2026-12-09 12:40",
       "the new list says when it was asked for, which is no date of its data")
    fresh()
    run(MIN)
    hit = canada.in_hand()
    HOST.special["list"] = SITE.list()
    run(DAY)
    n = HOST.count(kind="list")
    ok(canada.in_hand() is hit and json.loads(KV["ca:pages"])["generated"] == "2026-12-09 12:40" and "list: ValueError (Canada's list doesn't say when it was written)" in OUT.getvalue(),
       "the old address answering with the new one, which says nothing of when it was written: the page files' list in hand and in storage stays")
    ok({w for _a, w, _r in HOST.asked} - net_due() == {"list"} and not note("JO")[1] and note("JO")[0]["as_of"] == "2026-12-09" and n <= 145,
       "... no page is read for its dates, the notes are as they were, and it is tried again every 10 minutes at most (%d in a day)" % n)
    said()
    fresh()
    run(DAY)
    lv = server._adv_cache["ca"][1]
    own = {i["iso"]: i for i in lv["items"] if not i.get("via")}
    net = net_due()
    ok(len(own) == 229 and {i["updated"] for i in own.values()} == {"2026-12-18"} and set(lv) == {
        "items", "count", "matched", "filled", "source", "source_name", "source_url", "fetched"},
       "the levels are the new list's, with its dates, and nothing in them is for the page files")
    ok({w for _a, w, _r in HOST.asked} - net == {"list"} and not any(note(i)[1] for i in SEED) and {note(i)[0]["as_of"] for i in SEED if i not in net} == {"2026-12-09"}
       and health.get_doc()["built"] == "2026-12-09",
       "every country is dated later in it than its file: no page is read for that, every copy is current, as of Dec 9, and so is /health.json")
    ok([r for _a, r in SITE.asked] == [3] * len(SITE.asked) and len(SITE.asked) == 1, "asked like the German one, three tries; and by nobody while its copy is under 6 hours old")
    server._warm_adv_lists()
    said()
    ok(len(SITE.asked) == 2, "... then once")
    n = len(HOST.asked)
    SITE.level.update(IT=3, UA=2)
    SITE.dated["IT"] = "2026-12-25 09:00"
    CLOCK.t += 6 * HOUR
    with contextlib.redirect_stdout(OUT):
        server._warm_adv_lists()
    by = server._adv_dnt()["flags"]
    ok("ca" in by.get("IT", ()) and "UA" not in by and len(HOST.asked) == n and not note("IT")[1],
       "a level that changes in it moves the marks, and no notes page is asked for")
    log = said()
    ok("[canada] levels: 229 countries, the newest page dated 2026-12-25" in log, "each landing is one log line")

    whole, bad = SITE.list(), ValueError("Expecting value: line 1 column 1 (char 0)")
    few = dict(whole, data=dict(list(whole["data"].items())[:149]))
    fails = {"no answer": Refused("timed out"), "a 403": Status(403), "a 503": Status(503), "HTML": bad, "149 countries": few,
             "an error body with a 200": {"metadata": {"http-status-code": "500", "error-message": "Object reference not set"}, "data": None},
             "an empty answer": {}, "a list where the object was": {"data": []}, "null": "null"}
    for name, what in fails.items():
        fresh()
        run(MIN)
        hit, notes, n = server._adv_cache["ca"], note("JO"), len(HOST.asked)
        SITE.special = what
        CLOCK.t += 6 * HOUR
        with contextlib.redirect_stdout(OUT):
            server._adv_read("ca")
            marks, after = server._adv_dnt(), server._adv_read("ca")
            us = advisories.get_advisories("us")
        good = (server._adv_cache["ca"] is hit and after.get("stale") and after["items"] == hit[1]["items"] and "ca" in marks["flags"]["HT"] and "ca" not in marks["unknown"]
                and len([i for i in us["items"] if i.get("via") == "ca"]) == 29)
        ok(good and note("JO") == notes and not canada.refusing() and len(HOST.asked) == n,
           "%s: the levels in hand serve on, marked, for the marks and the US list's gaps too; the notes and the gate don't notice" % name)
    asked = len(SITE.asked)
    for _ in range(12):
        CLOCK.t += 5 * MIN
        with contextlib.redirect_stdout(OUT):
            server._adv_read("ca")
    ok(len(SITE.asked) - asked in (5, 6), "... it is asked again every 10 minutes (%d in an hour)" % (len(SITE.asked) - asked))
    SITE.special = None
    CLOCK.t += 11 * MIN
    with contextlib.redirect_stdout(OUT):
        server._adv_read("ca")
    ok(server._adv_cache["ca"] is not hit and "stale" not in server._adv_read("ca"), "... until it answers")
    said()

    ok(rates.TIMEOUT < advisories.CA_BOX < server.ADV_PENDING_MAX - advmemory.READ_BOX, "a whole fetch of it has one hang's time")
    fresh()
    run(MIN)
    hit, SITE.special, advisories.CA_BOX, keep = server._adv_cache["ca"], threading.Event(), 0.3, advisories.CA_BOX
    CLOCK.t += 6 * HOUR
    t0 = real_time.monotonic()
    with contextlib.redirect_stdout(OUT):
        server._adv_read("ca")
        after = server._adv_read("ca")
    ok(real_time.monotonic() - t0 < 5 and after.get("stale") and server._adv_cache["ca"] is hit and not server._adv_warming and "Canada's list took over 0.3s" in OUT.getvalue(),
       "a reply that never ends is written off: the levels in hand marked, a line in the log")
    SITE.special.set()
    SITE.special, advisories.CA_BOX = None, keep
    CLOCK.t += 11 * MIN
    with contextlib.redirect_stdout(OUT):
        server._adv_read("ca")
    ok(server._adv_cache["ca"] is not hit and "stale" not in server._adv_read("ca"), "... and they are asked for again")
    said()

    fresh()
    HOST.down = SITE.down = (0, CLOCK.t + 100 * DAY)
    waits = []
    with contextlib.redirect_stdout(OUT):
        for _ in range(8):
            Inline.later, t0 = [], CLOCK.t      # what a reader starts in the background, it doesn't wait for
            got = server._adv_inputs()[0]
            waits.append(CLOCK.t - t0)
            jobs, Inline.later = Inline.later, None
            for job in jobs:
                job()
            CLOCK.t += MIN
    ok(got["ca"] is None and got["us"] and got["de"] and 0 < waits[0] <= 3 * advisories.CA_BOX and not any(waits[1:]) and len(SITE.asked) > 8,
       "no copy of the levels anywhere and their host hanging: a list page waits once, later ones not at all, and it is still tried (%s s)" % waits)
    SITE.down = (0, 0)
    CLOCK.t += MIN
    with contextlib.redirect_stdout(OUT):
        server._adv_inputs()
        got = server._adv_inputs()[0]
    ok(got["ca"] and "ca" not in server._adv_failed, "... until it answers")
    said()

    fresh()
    run(MIN)
    HOST.down = (CLOCK.t, CLOCK.t + 100 * DAY)
    asked = len(SITE.asked)

    def reader():
        server._adv_read("ca")
    CLOCK.t += 6 * HOUR
    run(3 * DAY, reader)
    ok(canada.refusing() and len(SITE.asked) - asked in (12, 13) and CLOCK.t - server._adv_cache["ca"][0] <= 6 * HOUR + 11 * MIN and "ca" not in server._adv_refresh_failing,
       "the page files' host refusing for three days: the levels go on, every 6 hours (%d)" % (len(SITE.asked) - asked))
    ok(note("JO")[0]["as_of"] == "2026-12-09" and HOST.count(kind="page") == 0 and canada._gate["hold"] == canada.SHUT_MAX, "... and their answers don't open its gate")
    said()

    print("The first boot after the move:")
    OLD = [{"iso": i, "country": i, "level": LEVEL.get(i, 1) + 1, "level_text": "x", "link": "https://travel.gc.ca/destinations/" + i.lower(), "updated": e["pub"][:10]}
           for i, e in SEED.items()]
    for host, site in ((True, True), (False, True), (True, False), (False, False)):
        fresh()
        never = (0, CLOCK.t + 100 * DAY)
        HOST.down, SITE.down = never if not host else (0, 0), never if not site else (0, 0)
        # storage as main 70e6584 leaves it: the old list's rows, notes and rows of older code
        KV["advmem:ca"] = json.dumps({"v": 1, "source": "ca", "at": CLOCK.t - 2 * HOUR, "payload": {
            "items": OLD, "count": 229, "matched": 229, "filled": 0, "source": "ca", "source_name": "Global Affairs Canada", "source_url": "", "fetched": "2026-12-24"}})
        KV["wo:JO"] = json.dumps({"v": 1, "iso": "JO", "at": CLOCK.t - HOUR, "payload": {"iso": "JO", "watchouts": [], "regional": [{"a": "older code"}]}})
        KV["health:doc"] = json.dumps({"code": "older", "doc": {"c": {}}})
        boot()
        before = CLOCK.t
        lists, marks = server._adv_inputs()[0], server._adv_dnt()
        a, old = note("JO")
        none = {i: watchouts.lookup(i) for i in ("CA", "PS", "EH", "FO", "GG", "IM", "TF")}
        ok(none == {i: (watchouts._empty(i.lower()), False) for i in none} == {i: (watchouts.cached(i), False) for i in none} and not HOST.asked,
           "the seven guides Canada has no page for are drawn for no notes, say nothing and ask for nothing, with no list of its files yet")
        ok(CLOCK.t - before < 1 and all(lists.values()) and {i["iso"]: i["updated"] for i in lists["ca"]["items"]} == {i["iso"]: i["updated"] for i in OLD}
           and "ca" in marks["flags"]["HT"] and not marks["unknown"] and old and a["as_of"] == "2026-12-09" and a["regional"] and not HOST.asked,
           "the page files' host %s, the new list %s: the first reader waits for nothing: the stored levels, the notes of Dec 9" % (
               "answering" if host else "refusing", "answering" if site else "not"))
        run(30 * MIN, lambda: note("JO"))
        lv = server._adv_cache["ca"][1]
        ok(({i["updated"] for i in lv["items"] if not i.get("via")} == {"2026-12-18"}) == site and bool(canada.listed()) == host and note("JO") == (dict(a), not host)
           and {w for _a, w, _r in HOST.asked} - net_due() == {"list"} and (host or not HOST.count(kind="page")) and ("ca:pages" in KV) == host, "... half an hour on: %s, %s, and no page read for either" % (
               "the new levels" if site else "the stored levels still", "every copy current" if host else "the notes as they were"))
        HOST.down = SITE.down = never
        boot()
        a, old = note("JO")
        ok(a["as_of"] == "2026-12-09" and old == (not host) and server._adv_read("ca")["items"], "... and a restart with both silent has all that back")
        said()

    print("The old files start moving again:")
    fresh()
    run(5 * DAY, lambda: server._adv_read("ca"), HOUR)
    HOST.asked.clear()
    moved = sorted(SEED)[::5]
    HOST.published.update(dict.fromkeys(moved, ottawa(CLOCK.t)))
    HOST.generated = None
    run(6 * HOUR + 60 * MIN)
    ok(all(not note(i)[1] and "as of %s" % HOST.published[i] in note(i)[0]["watchouts"][0]["d"] for i in moved) and not any("as_of" in note(i)[0] for i in SEED)
       and health.get_doc()["built"] == ottawa(CLOCK.t)[:10], "within the next list and an hour the %d changed pages are read, \"as of 9 Dec\" is gone everywhere" % len(moved))
    said()

    print("The safety net:")
    day = {i: canada._slot(i, START) for i in SEED}
    per = [sum(1 for v in day.values() if v == d) for d in sorted(set(day.values()))]
    ok(len(per) == 21 and 5 <= min(per) and max(per) <= 16 and max(day.values()) <= START < min(day.values()) + 21 * DAY + DAY,
       "every country has a day of its own in 21 (%d to %d a day)" % (min(per), max(per)))

    print("The gate:")
    fresh()
    run(MIN)
    HOST.down = (CLOCK.t, CLOCK.t + 100 * DAY)
    HOST.published["JO"] = "2026-12-24 05:00"
    n = len(HOST.asked)
    run(3 * DAY)
    gaps = [round((b[0] - a[0]) / MIN) for a, b in zip(HOST.asked[n:], HOST.asked[n + 1:])]
    ok(gaps[:4] == [30, 60, 120, 240] and set(gaps[4:]) == {360}, "refused: 30 minutes, doubling to 6 h (%s min)" % gaps)
    ok({w for _a, w, _r in HOST.asked[n + 1:]} == {"list"}, "... and only the list is asked for")
    before = CLOCK.t
    n = len(HOST.asked)
    a, old = note("IT")
    ok(a["watchouts"] and CLOCK.t == before and len(HOST.asked) == n, "a reader meanwhile: the copy, at once, nothing asked")
    watchouts._cache["it"] = (0, watchouts._empty("it"), "")
    a, old = note("IT")
    ok(a == dict(watchouts._empty("it"), failed=True) and old and CLOCK.t == before and len(HOST.asked) == n,
       "... and one of a country with no copy: \"failed\" at once")
    HOST.down = (0, 0)
    CLOCK.t = canada._gate["until"] + 1
    shut, n = watchouts.lookup("IT")[0].get("failed"), len(HOST.asked)
    ok(shut and len(HOST.asked) == n, "past its time it still takes the list to open it")
    run(10 * MIN)
    after = [w for at, w, _r in HOST.asked[n:]]
    ok(not canada.refusing() and after[0] == "list" and canada._gate["hold"] == canada.SHUT and "Canada answers again" in OUT.getvalue(),
       "an answer opens it, and the next refusal is 30 minutes again")
    ok(watchouts.lookup("IT")[0]["watchouts"], "... and the country a reader wanted is read")
    said()

    canada._gate.update(until=None, bad=0)
    for code, shuts in ((429, True), (404, False), (503, False)):
        canada._gate.update(until=None, bad=0)
        HOST.special["FR"] = Status(code)
        with contextlib.suppress(Exception), contextlib.redirect_stdout(OUT):
            canada.ask(canada.PAGE.format(iso="fr"))
        ok(canada.refusing() == shuts, "a %d %s" % (code, "shuts it" if shuts else "doesn't"))
        CLOCK.t += HOUR
    for _ in range(3):
        with contextlib.suppress(Exception), contextlib.redirect_stdout(OUT):
            canada.ask(canada.PAGE.format(iso="fr"))
        CLOCK.t += HOUR
    ok(canada.refusing(), "four 503s in a row do")
    canada._gate.update(until=None, bad=0, at=CLOCK.t)
    canada._heard(canada.LIST, CLOCK.t - 5, Refused("late"))
    ok(not canada.refusing(), "a request sent before it last shut says nothing new")
    HOST.special.clear()

    fresh()
    run(MIN)
    HOST.generated = None
    HOST.published["JO"] = HOST.published["PK"] = "2026-12-24 02:00"
    land()
    CLOCK.t += MIN
    with contextlib.redirect_stdout(OUT):
        canada.step()
        n = len(HOST.asked)
        canada.want("IT"), canada.want("PK")
        left = canada.step()
    ok(HOST.asked[-1][1] in ("JO", "PK") and len(HOST.asked) == n and 50 < left <= MIN, "a reader's visit wakes the line but not its pace (%d s left)" % left)
    fresh()
    run(MIN)
    for i in ("ZA", "ZM", "ZW", "YE", "WS", "VN"):
        watchouts._cache[i.lower()] = (0, watchouts._empty(i), "")
    CLOCK.t += HOUR
    n = len(HOST.asked)
    got = [watchouts.lookup(i)[0].get("failed", False) for i in ("ZA", "ZM", "ZW", "YE", "WS", "VN")]
    ok(got == [False] * 4 + [True] * 2 and len(HOST.asked) == n + 4, "readers of countries with no copy: 4 requests a minute, the rest wait their turn (%s)" % got)
    run(3 * MIN)
    ok(watchouts.cached("WS") and watchouts.cached("VN"), "... which comes in the next minutes")
    fresh()
    run(MIN)
    a, old = watchouts.lookup("EH")
    ok(a == watchouts._empty("eh") and not old and not HOST.count(kind="page"), "a country Canada's list doesn't have is answered, unasked")
    watchouts._cache["ws"] = (0, watchouts._empty("ws"), "")
    ok(watchouts.cached("EH") == a and watchouts.cached("WS") is None,
       "... and its guide is drawn for no notes, where one whose notes aren't in hand yet is not")
    said()

    fresh()
    run(MIN)
    HOST.special["list"] = Status(503)
    CLOCK.t += canada.LIST_TTL
    n = len(HOST.asked)
    run(HOUR)
    tries = [at for at, w, _r in HOST.asked[n:] if w == "list"]
    gaps = [round((b - a) / MIN) for a, b in zip(tries, tries[1:])]
    ok(len(gaps) >= 4 and all(10 <= g <= 12 for g in gaps) and not note("JO")[1],
       "a list that answers an error is tried about every 10 minutes, the one in hand serving on (%s min apart)" % gaps)
    fresh()
    run(MIN)
    fresh()
    run(MIN)
    boot()
    HOST.special["list"] = Status(503)
    n = len(HOST.asked)
    run(25 * MIN)
    ok([w for _a, w, _r in HOST.asked[n:]].count("list") == 3, "a boot whose first try fails, a list of minutes ago in hand: it is owed, not due in 6 hours")
    HOST.special.clear()
    said()

    print("With no list anywhere:")
    fresh()
    HOST.down = (0, CLOCK.t + 100 * DAY)
    n, t0 = len(HOST.asked), CLOCK.t
    run(2 * HOUR)
    ok({w for _a, w, _r in HOST.asked} == {"list"} and 10 <= len(HOST.asked) <= 13, "it is tried every 10 minutes, shut or not (%d in 2 h)" % len(HOST.asked))
    HOST.down = (0, 0)
    run(11 * MIN)
    ok(canada.listed() and not canada.refusing(), "... and opens the gate")
    said()

    print("One page, two keepers:")
    fresh()
    run(MIN)
    ok(health.get_doc()["built"] == "2026-12-09", "/health.json is dated by the list its rows are current under")
    HOST.published["FR"], HOST.generated = "2026-12-24 03:00", "2026-12-24 03:20"
    HOST.special["FR"] = Status(500)
    land()
    run(4 * MIN)
    ok([w for _a, w, _r in HOST.asked].count("FR") == 1 and health.get_doc()["built"] == "2026-12-09", "... still by the last one while a changed page is to be read")
    HOST.special.clear()
    run(7 * HOUR)
    doc = health.get_doc()
    ok(doc["built"] == "2026-12-24" and doc["c"]["FR"]["h"] == ["Dengue"] and [w for _a, w, _r in HOST.asked].count("FR") == 2,
       "one reading brings its row and its notes, and the date moves on")
    ok(set(doc) == {"built", "source", "url", "c", "w"} and b"pages" not in health.get_json_bytes()[:400], "the document's shape is unchanged")
    HOST.published["IL"], HOST.generated = "2026-12-24 08:00", "2026-12-24 08:20"
    pal = HOST.page("IL")
    pal["data"]["eng"]["advisories"] = "<h3>Israel - Avoid non-essential travel</h3><p>Avoid non-essential travel to Israel due to the security situation.</p>"
    HOST.special["IL"] = pal
    land()
    run(5 * MIN)
    ok(health.get_doc()["c"]["PS"]["v"] == "Israel and Palestine" and health.get_doc()["c"]["PS"]["h"] == ["Dengue"], "Palestine's row follows Israel's page")
    fetched = len(HOST.asked)
    boot()
    ok(health.get_doc()["c"]["FR"]["h"] == ["Dengue"] and health.get_doc()["built"] == "2026-12-24" and len(HOST.asked) == fetched
       and watchouts.lookup("FR")[1] is False, "a restart has all of it back from storage, unasked")
    KV["health:doc"] = json.dumps(dict(json.loads(KV["health:doc"]), code="older"))
    boot()
    ok(health.get_doc()["c"]["FR"]["h"] != ["Dengue"] and health.get_doc()["built"] == "2026-12-09", "a copy older code built is ignored")
    said()

    print("Restarts and storage:")
    fresh()
    run(10 * MIN)
    del STORE["log"][:]
    boot()
    ok(STORE["log"][:3] == ["GET advmem:ca", "GET ca:pages", "MGET wo:AD"] and server._adv_cache.get("ca") and canada.in_hand() and not note("JO")[1],
       "both lists and the notes are in hand before the first request, the levels first")
    ok(STORE["ttl"]["ca:pages"] == ("EX", canada.KEEP) and canada.KEEP == 30 * DAY, "the page files' list is stored for 30 days")
    n = len(HOST.asked)
    run(MIN)
    ok([w for _a, w, _r in HOST.asked[n:]][:1] == ["list"], "the list is asked for again after a boot, whatever its age")
    STORE["down"] = True
    boot()
    ok(watchouts.lookup("JO")[0]["regional"] and health.get_doc(), "storage down: the committed copies")
    STORE["down"] = False
    with contextlib.redirect_stdout(OUT):
        canada.step()
    ok(watchouts._recalled[0] and health._now["recalled"] and canada._recalled[0], "... and the line asks storage again")
    fresh()
    run(MIN)
    STORE["down"] = True
    boot()
    HOST.published["JO"], HOST.generated = "2026-12-24 05:00", "2026-12-24 05:20"
    land()
    STORE["down"] = False
    n = len([x for x in STORE["log"] if x == "GET ca:pages"])
    with contextlib.redirect_stdout(OUT):
        canada.recall(), canada.recall()
    ok(canada.listed()["generated"] == "2026-12-24 05:20" and len([x for x in STORE["log"] if x == "GET ca:pages"]) == n + 1,
       "... once, and its older list doesn't replace one read meanwhile")
    for name, kv, want in (("29 days old", dict(json.loads(KV["ca:pages"]), at=CLOCK.t - 29 * DAY), True), ("31 days old", dict(json.loads(KV["ca:pages"]), at=CLOCK.t - 31 * DAY), False),
                           ("dated ahead", dict(json.loads(KV["ca:pages"]), at=CLOCK.t + HOUR), False), ("cut short", dict(json.loads(KV["ca:pages"]), published={"JO": ""}), False),
                           ("not ours", ["x"], False)):
        KV["ca:pages"], keep = json.dumps(kv), KV["ca:pages"]
        boot()
        ok(bool(canada.in_hand()) == want and watchouts.cached("JO")["regional"], "a stored list %s is %s" % (name, "taken" if want else "not, and nothing breaks"))
        KV["ca:pages"] = keep
    src = inspect.getsource(server.main)
    ok(src.index("canada.start(") < src.index("ca_in_hand = lambda: _adv_cached(\"ca\")") < src.index("    _recall_canada()") < src.index("httpd = _Server(")
       and 'threading.Timer(10, lambda: (_adv_refresh("ca", force=True), _warm_adv_lists()))' in src, "main() does these steps before it serves, and asks for the levels 10 s later")
    joined, threads = [], server.threading
    server.threading = types.SimpleNamespace(Thread=lambda **k: types.SimpleNamespace(start=lambda: None, join=lambda t=None: joined.append(t)))
    try:
        server._recall_canada()
    finally:
        server.threading = threads
    ok(joined and joined[0] and joined[0] <= 10, "a slow storage holds the boot %s s at most" % joined)
    said()

    print("The US and German lists:")
    fresh()
    run(MIN)
    HOST.down = SITE.down = (0, CLOCK.t + 100 * DAY)
    n, asked = len(HOST.asked), len(SITE.asked)
    us, de = advisories.get_advisories("us"), advisories.get_advisories("de")
    fill = [i for i in us["items"] if i.get("via") == "ca"]
    ok(len(HOST.asked) == n and len(SITE.asked) == asked and len(fill) == 29 and len(de["items"]) == 231 and set(fill[0]) <= {"iso", "country", "level", "level_text", "link",
                                                                                                "updated", "via", "via_name"},
       "their gaps are filled from Canada's list in hand, without asking it")
    via = {i["iso"]: i.get("via") for i in server._adv_cache["ca"][1]["items"] if i.get("via")}
    ok(via == {"USx": "us", "DEx": "de"} and {i["iso"]: i["via"] for i in de["items"] if i["iso"] == "USx"} == {"USx": "us"},
       "a row the US filled into Canada's list stays the US's, never credited to Canada")
    before = CLOCK.t
    pages = server._adv_inputs()
    ok(CLOCK.t - before < 1 and all(pages[0].values()), "a list page while Canada refuses waits for nothing")
    SITE.down = (0, 0)
    CLOCK.t += 7 * HOUR
    n = len(HOST.asked)
    with contextlib.redirect_stdout(OUT):
        for _ in range(5):
            server._warm_adv_lists(), server._adv_read("ca")
    ok(len(SITE.asked) == asked + 1 and len(HOST.asked) == n, "past 6 hours a reader's visit starts one request for the levels, and none for the page files' list")
    said()

    print("A laptop (no sweep):")
    fresh(sweep=False)
    HOST.published.update(FR="2026-12-24 02:00", IT="2026-12-24 02:00")
    run(HOUR)
    ok(HOST.count(kind="page") == 0, "nothing is read by itself")
    note("IT")
    run(3 * MIN)
    ok([w for _a, w, _r in HOST.asked if w != "list"] == ["IT"], "only what a reader opened")

    print("Off (the tools, the newsletter):")
    canada._line["on"] = False
    canada._list = advisories.ca_in_hand = None
    n, asked = len(HOST.asked), len(SITE.asked)
    with contextlib.redirect_stdout(OUT):
        us = advisories.get_advisories("us")
    ok(len(HOST.asked) == n and [r for _a, r in SITE.asked[asked:]] == [3] and len([i for i in us["items"] if i.get("via") == "ca"]) == 29,
       "the newsletter's list fills its gaps from the new one, three tries, and leaves the page files' host alone")
    got = canada.fetch_list()
    ok(HOST.asked[n:][0][1:] == ("list", 3) and len(got["published"]) == 229 and canada.listed() is None, "the seed builder reads the page files' list")
    said()

    # ---- a week ----------------------------------------------------------------------
    print("A week of readers and crawlers, a restart in the middle:")
    ISOS = sorted(SEED)

    def week(label, change=None, pages=(0, 0), lists=(27, 31), levels=(27, 31)):
        fresh()
        run(MIN)
        HOST.asked.clear(), SITE.asked.clear()
        boot()
        seen = {"n": 0, "waited": 0.0, "old": 0, "failed": 0}

        def crowd():
            Inline.later = []                   # what readers start in the background, they don't wait for
            for i in range(12):                 # a crawl: every guide several times a day
                iso, before = ISOS[(seen["n"] * 12 + i) % len(ISOS)], CLOCK.t
                got, old = watchouts.lookup(iso)
                server._adv_read("us"), server._adv_read("ca"), server._adv_read("de")
                seen["waited"] = max(seen["waited"], CLOCK.t - before)
                seen["old"] += old
                seen["failed"] += bool(got.get("failed"))
            seen["n"] += 1
            jobs, Inline.later = Inline.later, None
            for job in jobs:
                job()
        if change:
            change()
        run(3.5 * DAY, crowd)
        boot()
        run(3.5 * DAY, crowd)
        n_list, n_page = HOST.count(kind="list"), HOST.count(kind="page")
        fastest = max(len([1 for b, _w, _r in HOST.asked if a <= b < a + MIN]) for a, _w, _r in HOST.asked)
        ok(lists[0] <= n_list <= lists[1] and pages[0] <= n_page <= pages[1] and fastest <= 2 and not HOST.shut_until,
           "%s: %d list requests, %d pages, at most %d in a minute" % (label, n_list, n_page, fastest))
        ok(seen["waited"] == 0 and not seen["failed"], "... no reader waited or went without (%d answers, %d of an outdated copy, dated)"
           % (seen["n"] * 12, seen["old"]))
        ok(levels[0] <= len(SITE.asked) <= levels[1] and (seen["n"] and server._adv_cache["ca"][1]["items"]),
           "... the levels: %d tries at their own host, of up to three requests each" % len(SITE.asked))
        return seen

    said()
    due = [sum(1 for i in SEED if canada._slot(i, START + 7 * DAY) > SEED[i]["at"])]
    s = week("the list frozen", pages=(due[0] - 15, due[0] + 1))
    ok(s["old"] == 0, "... every copy is current all week")
    ok(watchouts.lookup("JO")[0]["as_of"] == "2026-12-09", "... dated by the frozen list")

    def many():
        HOST.generated = "2026-12-25 12:00"
        for i in ISOS[:93]:
            HOST.published[i] = "2026-12-25 11:00"
    s = week("93 countries published in a day", many, pages=(due[0] + 93 - 60, due[0] + 93))
    ok(all(not watchouts.lookup(i)[1] for i in ISOS) and health.get_doc()["built"] == "2026-12-25", "... all read, and /health.json dated by it")

    def late():
        many()
        HOST.lag.update({i: SEED[i]["pub"] for i in list(canada.listed()["published"])[:60]})
        for i in list(canada.listed()["published"])[60:93]:
            HOST.published[i] = "2026-12-25 11:00"
    # each late page: 0, 1, 3, 7, 15 and 31 h in, then once a day, and afresh after the restart
    s = week("... and 60 of the highest levels' files stay behind", late, pages=(due[0] + 300, due[0] + 1000))
    ready = [i for i in ISOS if HOST.published[i] > SEED[i]["pub"] and i not in HOST.lag]
    read_at = {i: min([at for at, w, _r in HOST.asked if w == i], default=0) for i in ready}
    net = [i for i in ISOS if i not in HOST.lag and canada._slot(i, CLOCK.t - DAY) > SEED[i]["at"]]
    ok(ready and all(not watchouts.lookup(i)[1] for i in ready) and all(watchouts.have(i)[0] > SEED[i]["at"] for i in net),
       "... the %d that are ready are read, and so are the safety net's %d" % (len(ready), len(net)))
    by_day = [len([1 for at, w, _r in HOST.asked if d * DAY <= at - START < (d + 1) * DAY]) for d in range(7)]
    ok(max(by_day) < 400 and health.get_doc()["built"] == "2026-12-09", "... at most %d requests in a day, where every minute has one (%s), and /health.json keeps its day" % (max(by_day), by_day))

    def cut():
        HOST.down = (CLOCK.t + 3.4 * DAY, CLOCK.t + 3.9 * DAY)        # over the restart
        HOST.generated = "2026-12-24 02:00"
    s = week("Canada refusing for 12 h", cut, pages=(due[0] - 15, due[0] + 1), lists=(29, 38))
    ok(s["old"] == 0 and not canada.refusing(), "... the copies stay current by the list storage remembers, and it is asked again after")

    def cut_new():
        SITE.down = (CLOCK.t + 3.4 * DAY, CLOCK.t + 3.9 * DAY)
    s = week("The new list failing for 12 h", cut_new, pages=(due[0] - 15, due[0] + 1), levels=(60, 110))
    ok(s["old"] == 0 and "ca" not in server._adv_refresh_failing, "... nothing the page files' host was asked for changed, and the levels are fresh again")
    said()

    # ---- the thread, on the real clock ----------------------------------------------------
    print("The line's own thread:")

    def soon(cond, secs=6):
        end = real_time.monotonic() + secs
        while not cond() and real_time.monotonic() < end:
            real_time.sleep(0.02)
        return bool(cond())

    class Keeper:
        def __init__(self):
            self.copies = {}

        def have(self, iso):
            return self.copies.get(iso, (float("-inf"), ""))

        def take(self, iso, raw, at, pub):
            self.copies[iso] = (at, pub)

        def recall(self):
            pass

    never, keeper, got = threading.Event(), Keeper(), []

    def feed(url, retries=3, **_kw):
        got.append(url[-7:-5].upper())
        if got[-1] == "ZZ":
            never.wait(60)                          # a reply trickling in for ever
        return {"data": {"eng": {"friendly-date": friendly("2026-12-24 01:00")}}}
    canada.time, rates.fetch_json, canada.takers = real_time, feed, (keeper,)
    canada.GAP, canada.SOONER, canada.BOX = 0.05, 30.0, 0.5
    canada._sent.clear(), canada._sent.append(float("-inf")), canada._wanted.clear(), canada._later.clear()
    canada._gate.update(GATE0), canada._line.update(LINE0)
    lst = (real_time.time(), {"generated": "2026-12-24 01:20", "published": dict.fromkeys(("JO", "PK", "ZZ"), "2026-12-24 01:00")})
    looks, look, bad = [], canada._next_page, [True]

    def next_page(now):
        looks.append(real_time.monotonic())
        if bad.pop() if bad else False:
            raise RuntimeError("one bad step")
        iso = look(now)
        if iso is None and "PK" not in keeper.copies and "JO" in keeper.copies:
            canada.want("PK")                       # a reader, between the look and the wait
        return iso
    canada._next_page = next_page
    out, sys.stdout = sys.stdout, OUT
    try:
        canada._list, canada._line["owe"] = lst, False
        canada.start(sweep=False, delay=0.0)
        survived = soon(lambda: len(looks) >= 2)
        soon(lambda: canada._lock.acquire(False) and (canada._lock.release() or True))
        real_time.sleep(0.1)
        canada.want("JO")
        woken = soon(lambda: "JO" in keeper.copies)
        between = soon(lambda: "PK" in keeper.copies)
        t0 = real_time.monotonic()
        canada.want("ZZ")
        written_off = soon(canada.refusing)
        took = real_time.monotonic() - t0
    finally:
        sys.stdout = out
        canada.step = lambda: 1e6                   # the thread can't be ended: it sleeps from here
        never.set()
    log = said()
    ok(survived and "[canada] RuntimeError: one bad step" in log, "a step that raises is one line in the log, and the line goes on")
    ok(woken, "a reader's visit wakes it, SOONER being 30 s")
    ok(between, "... one that comes between its look and its wait too")
    ok(written_off and took < 3 and "Canada took over 0.5s" in log and got[-1] == "ZZ", "a request that never ends is written off after BOX (%.1f s), and shuts the gate" % took)
finally:
    print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
