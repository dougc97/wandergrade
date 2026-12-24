"""What the server asks Canada for, and when (fxtracker/canada.py, with its two
keepers, watchouts.py and health.py, and server.py's lists), without the
network and on a clock the test moves.

    /usr/bin/python3 scripts/test_canada_line.py

  * Canada's list decides: a copy whose page it hasn't changed is served as
    current at any age, after a restart too, and only changed pages are read;
  * the safety net reads every page once in 21 days even so;
  * nobody waits for Canada with a copy in hand; without one, GIVE_UP at most,
    and not at all while it is refusing;
  * one gate: a request a minute at most from the line, one try each; a refusal
    shuts it to everything for 30 minutes, doubling to 6 h, and the list goes
    first when it reopens;
  * one page read feeds the notes and /health.json, whose "built" never says
    more than Canada's list;
  * a list Canada stopped rewriting dates everything read under it;
  * a week of readers and crawlers, a restart in the middle: with the list
    frozen, with 93 countries published in a day, with Canada refusing for 12 h.
"""
import contextlib
import copy
import io
import json
import os
import sys
import threading
import time as real_time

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
KV, STORE = {}, {"down": False, "log": []}


def redis(*cmd):
    STORE["log"].append(cmd[0] + " " + str(cmd[1]))
    if STORE["down"]:
        raise OSError("storage is down")
    if cmd[0] == "SET":
        KV[cmd[1]] = cmd[2]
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
HOST = Host()
rates.fetch_json = lambda url, retries=3, **kw: HOST.fetch(url, retries)


def other_list(src, n):
    """The US and German feeds: their own rows, a gap where Canada's fills in."""
    def f():
        items = [{"iso": i, "country": i, "level": 1, "level_text": "", "link": ""} for i in sorted(SEED)[:n]]
        return {"items": items, "count": n, "matched": n, "source": src, "source_name": src, "source_url": ""}
    return f


advisories._us_advisories, advisories._german_advisories = other_list("us", 200), other_list("de", 150)


class NoThread:
    def __init__(self, *a, **k):
        pass

    def start(self):
        pass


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
    canada._known = (None, None)
    if not storage:
        KV.clear()
    watchmem.turn_on()
    thread, canada.threading.Thread = canada.threading.Thread, NoThread
    try:
        canada.start(lambda: server._adv_cache.get("ca"), server._canada_list, sweep=sweep)
    finally:
        canada.threading.Thread = thread
    with contextlib.redirect_stdout(OUT):
        server._recall_canada()


def run(seconds, reader=None, every=10 * MIN):
    """The line for `seconds`, its own pauses kept, a reader between two steps."""
    end, look = CLOCK.t + seconds, CLOCK.t + 10
    visit = CLOCK.t
    with contextlib.redirect_stdout(OUT):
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
    global HOST
    HOST, CLOCK.t = Host(), float(START)
    KV.clear(), STORE["log"].clear()
    boot(**kw)
    said()


def note(iso):
    got, old = watchouts.lookup(iso)
    return got, old


try:
    print("What the list says:")
    ok(canada.stamp("December 1, 2026 06:46 EST") == "2026-12-01 06:46" and canada.stamp("July 14, 2026 15:09 EDT") == "2026-07-14 15:09"
       and canada.stamp("") == canada.stamp(None) == canada.stamp("Dec 1") == "", "a page's own date reads as the list's")
    fresh()
    before = CLOCK.t
    a, old = note("JO")
    ok(HOST.count() == 0 and old and a["as_of"] == "2026-12-23" and a["regional"] and CLOCK.t == before,
       "with no list yet, the seed's copy is served at once, dated the day it was read (%s)" % a.get("as_of"))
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
    log = [x for x in OUT.getvalue().split("\n") if x.startswith("[canada] list of ")]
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
    net = {i for i in SEED if canada._slot(i, CLOCK.t) > SEED[i]["at"]}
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

    print("A page that is late or broken:")
    fresh()
    run(MIN)
    HOST.generated = None
    HOST.published["JO"], HOST.lag["JO"] = "2026-12-24 02:00", SEED["JO"]["pub"]
    server._canada_list()
    CLOCK.t += MIN
    n = len(HOST.asked)
    a, old = note("JO")
    ok(old and a["as_of"] == "2026-12-23" and len(HOST.asked) == n, "a page the list says is newer: the copy at once, dated and not cacheable")
    run(50 * MIN)
    k = [w for _a, w, _r in HOST.asked].count("JO")
    HOST.lag.clear()
    run(25 * MIN)
    ok(k == 1 and [w for _a, w, _r in HOST.asked].count("JO") == 2 and not note("JO")[1],
       "a file older than its list is asked for again after an hour, not every minute")
    HOST.published["PK"], HOST.special["PK"] = "2026-12-24 05:00", Refused("timed out")
    HOST.published["LB"] = "2026-12-24 05:00"
    server._canada_list()
    run(5 * MIN)
    ok(canada.refusing() and [w for _a, w, _r in HOST.asked][-1] == "PK", "a page that hangs shuts the gate")
    run(40 * MIN)
    tail = [w for _a, w, _r in HOST.asked][-3:]
    ok(tail[-2:] == ["list", "LB"], "... and doesn't come first again when it reopens (%s)" % tail)
    HOST.special["GH"], HOST.published["GH"] = {"data": {"eng": {"name": "GH", "friendly-date": friendly("2026-12-24 06:00")}}}, "2026-12-24 06:00"
    server._canada_list()
    run(5 * MIN)
    a, old = note("GH")
    ok(a["watchouts"] and old and health.have("GH")[1] == "2026-12-24 06:00", "an emptied page doesn't wipe the notes, nor keep it from the other keeper")
    hit = server._adv_cache["ca"]
    HOST.special["list"] = {"metadata": {}, "data": {}}
    with contextlib.redirect_stdout(OUT):
        server._canada_list()
    ok(server._adv_cache["ca"] is hit and not note("JO")[1], "a list with no country in it is no list: the last one stays")
    said()

    print("Keeping a copy:")
    fresh()
    run(MIN)
    entry = watchouts._cache["jo"]
    watchouts._cache["jo"] = (CLOCK.t - 200 * DAY, entry[1], entry[2])
    a, old = note("JO")
    ok(a["regional"] and not old, "a copy the list confirms is served 200 days on, past KEEP")
    HOST.published["JO"] = "2026-12-24 05:00"
    server._canada_list()
    ok(watchouts.cached("JO") is None, "one it doesn't is not")
    watchouts._cache["jo"] = (CLOCK.t - 29 * DAY, entry[1], entry[2])
    ok(watchouts.cached("JO")["as_of"] == ottawa(CLOCK.t - 29 * DAY + 5 * HOUR)[:10], "... under 30 days old it is, dated")
    server._adv_cache.clear()
    watchouts._cache["jo"] = (CLOCK.t - 31 * DAY, entry[1], entry[2])
    ok(watchouts.cached("JO") is None, "and with no list, nothing over 30 days old")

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
    server._canada_list()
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
    server._upstream_fail[("advisories", "ca")] = (CLOCK.t + 1, "just failed")
    n = len(HOST.asked)
    server._canada_list()
    ok(len(HOST.asked) == n + 1, "the line's ask is not put off by the server's own wait after a failure")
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
    server._canada_list()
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
    server._canada_list()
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
    boot()
    ok(STORE["log"] and server._adv_cache.get("ca") and not note("JO")[1], "the list and the notes are in hand before the first request")
    n = len(HOST.asked)
    run(MIN)
    ok([w for _a, w, _r in HOST.asked[n:]][:1] == ["list"], "the list is asked for again after a boot, whatever its age")
    STORE["down"] = True
    boot()
    ok(watchouts.lookup("JO")[0]["regional"] and health.get_doc(), "storage down: the committed copies")
    STORE["down"] = False
    with contextlib.redirect_stdout(OUT):
        canada.step()
    ok(watchouts._recalled[0] and health._now["recalled"], "... and the line asks storage again")
    said()

    print("The US and German lists:")
    fresh()
    run(MIN)
    n = len(HOST.asked)
    HOST.down = (0, CLOCK.t + 100 * DAY)
    us, de = advisories.get_advisories("us"), advisories.get_advisories("de")
    fill = [i for i in us["items"] if i.get("via") == "ca"]
    ok(len(HOST.asked) == n and len(fill) == 29 and len(de["items"]) == 229 and set(fill[0]) <= {"iso", "country", "level", "level_text", "link",
                                                                                                "updated", "via", "via_name"},
       "their gaps are filled from Canada's list in hand, without asking it")
    before = CLOCK.t
    pages = server._adv_inputs()
    ok(CLOCK.t - before < 1 and all(pages[0].values()), "a list page while Canada refuses waits for nothing")
    out = server._with_dnt(server._adv_cache["ca"][1], server._adv_dnt())
    ok("published" not in out and "generated" not in out and "published" in server._adv_cache["ca"][1], "/api/advisories leaves the dates out")
    CLOCK.t += 7 * HOUR
    n = len(HOST.asked)
    server._warm_adv_lists(), server._adv_read("ca")
    real_time.sleep(0.2)
    ok("list" not in [w for _a, w, _r in HOST.asked[n:]], "a list past its time is the line's to fetch, no reader's")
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
    canada._in_hand = None
    n = len(HOST.asked)
    got = advisories._canadian_advisories()
    ok(HOST.asked[n:][0][2] == 3 and len(got["items"]) == 229 and canada.listed() is None, "asked as before, three tries")
    said()

    # ---- a week ----------------------------------------------------------------------
    print("A week of readers and crawlers, a restart in the middle:")
    ISOS = sorted(SEED)

    def week(label, change=None, pages=(0, 0), lists=(27, 31)):
        fresh()
        run(MIN)
        HOST.asked.clear()
        boot()
        seen = {"n": 0, "waited": 0.0, "old": 0, "failed": 0}

        def crowd():
            for i in range(12):                 # a crawl: every guide several times a day
                iso, before = ISOS[(seen["n"] * 12 + i) % len(ISOS)], CLOCK.t
                got, old = watchouts.lookup(iso)
                server._adv_read("us"), server._adv_read("ca"), server._adv_read("de")
                seen["waited"] = max(seen["waited"], CLOCK.t - before)
                seen["old"] += old
                seen["failed"] += bool(got.get("failed"))
            seen["n"] += 1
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

    def cut():
        HOST.down = (CLOCK.t + 3.4 * DAY, CLOCK.t + 3.9 * DAY)        # over the restart
        HOST.generated = "2026-12-24 02:00"
    s = week("Canada refusing for 12 h", cut, pages=(due[0] - 15, due[0] + 1), lists=(29, 38))
    ok(s["old"] == 0 and not canada.refusing(), "... the copies stay current by the list storage remembers, and it is asked again after")
finally:
    print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
