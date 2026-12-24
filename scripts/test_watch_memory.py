#!/usr/bin/env python3
"""Canada's per-country safety notes through a restart or an outage
(fxtracker/watchouts.py, fxtracker/watchmem.py, the committed seed and
scripts/build_watchouts_seed.py), offline: the upstream fetch is stubbed and
storage is scripts/mock_upstash.py on a free port. What is asked of Canada,
and when: scripts/test_canada_line.py.

    /usr/bin/python3 scripts/test_watch_memory.py

What it holds the code to (2026-12-23: a deploy emptied the notes held in
memory while Canada refused Render, and six guides lost their "Avoid all
travel" areas for hours):
  * the newer of storage's copy and the seed's is in hand; storage down, slow
    or holding something else leaves the seed's;
  * only a good answer with notes in it is saved;
  * a country with no copy at all is read once however many readers ask, each
    waiting GIVE_UP at most, and the late answer still lands;
  * a thread that can't start leaves nothing stuck;
  * the render path (cached, cache_entry) does no I/O and never waits, and the
    page memo's input is one object while a copy is in hand;
  * /api/watchouts: a current answer is cacheable, a dated or failed one isn't,
    and a code Canada can't have a page for is answered empty without asking;
  * the seed and storage are off unless server.main() turns them on, so no
    other test sees remembered notes;
  * the committed seed is what today's parser writes, and the build script
    never replaces a good file with a partial run, and stops asking when
    Canada stops answering.
"""
import builtins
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

from fxtracker import accounts, canada, rates, watchmem as M, watchouts as W  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
DAY = 24 * 3600
TMP = tempfile.mkdtemp(prefix="watchmem-")
REAL = {"fetch": rates.fetch_json, "redis": accounts._redis, "give_up": W.GIVE_UP, "box": M.BOX}
PUB, WROTE = "2026-12-01 06:46", "2026-12-09"
canada.takers = (W,)

# --- the stand-ins ------------------------------------------------------------------------------
ERR = lambda code: urllib.error.HTTPError("https://x", code, "stub", None, None)


def raw(iso, words="Crime"):
    """Canada's reply for a country, as from_feed reads it: one chip, one regional block."""
    return {"data": {"advisory-state": 1, "eng": {
        "name": "Testland", "url-slug": "testland-" + iso.lower(), "friendly-date": "December 1, 2026 06:46 EST",
        "security": "<h3>%s</h3><p>Petty theft occurs in %s. More.</p>" % (words, iso.upper()),
        "advisories": "<h3>Border with Elsewhere - Avoid all travel</h3><p>Avoid all travel to within 10 km of the "
                      "border with Elsewhere due to landmines.</p>"}}}


class Feed:
    """rates.fetch_json: notes who was asked for, and answers a country's plan: a reply, an exception, or a gate to wait on first."""

    def __init__(self):
        self.plan, self.gates, self.calls = {}, {}, []

    def __call__(self, url, **_kw):
        iso = re.search(r"cta-cap-([a-z]{2})\.json", url).group(1).upper()
        self.calls.append(iso)
        gate = self.gates.get(iso)
        if gate:
            gate.wait(8)
        a = self.plan.get(iso, self.plan.get("*"))
        if isinstance(a, BaseException):
            raise a
        return copy.deepcopy(a) if a is not None else raw(iso)


def until(cond, secs=3.0):
    end = time.time() + secs
    while time.time() < end and not cond():
        time.sleep(0.005)
    return bool(cond())


def restart(seed=None, storage=False, keep=False, give_up=0.6, box=0.3):
    """A server just started: nothing in memory, this seed ({ISO: (at, payload)}), storage on or off (emptied
    unless keep), short waits, a new feed."""
    until(lambda: not W._reading, 5)
    for d in (W._cache, W._retry_at, canada._wanted, canada._later):
        d.clear()
    W._recalled[0] = False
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
        json.dump({"v": M.VERSION, "items": {i: {"at": a, "pub": PUB, "wrote": "", "payload": p} for i, (a, p) in (seed or {}).items()}}, f)
    W.GIVE_UP, M.BOX = give_up, box
    accounts._redis = REAL["redis"]
    rates.fetch_json = feed = Feed()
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


def put(iso, env):
    REAL["redis"]("SET", M.KEY + iso, env if isinstance(env, str) else json.dumps(env))


EMPTY = {"iso": "GH", "source": "Global Affairs Canada", "link": "", "watchouts": [], "regional": [], "failed": True}
now = time.time()

# --- 1. storage ------------------------------------------------------------------------------------
results.append(ok(REAL["give_up"] == 10.0 and W.FAIL_TTL == 600 and M.KEEP == 30 * DAY and M.STORE > canada.NET_DAYS * 2 * DAY and REAL["box"] == 10.0,
                  "the waits as designed; a stored copy outlives two rounds of the safety net"))
f = restart(storage=True)
a, old = W.lookup("jo")
until(lambda: stored("JO"))
env, ttl = stored("JO"), REAL["redis"]("TTL", M.KEY + "JO")
results.append(ok(a == notes("JO") and not old and env == {"v": 2, "iso": "JO", "at": W._cache["jo"][0], "pub": PUB, "wrote": "", "payload": notes("JO")}
                  and M.STORE - 60 <= ttl <= M.STORE, "a page read is stored whole, with its own date (TTL %s days)" % (ttl // DAY)))
ISOS = ["%s%s" % (x, y) for x in "JKLMN" for y in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]         # 130: three reads
f = restart({i: (now - 5 * DAY, notes(i, "Seed")) for i in ISOS}, storage=True)
for i in ISOS[:125]:
    M.save(i, now - (DAY if i != "KE" else 9 * DAY), PUB, WROTE, notes(i, "Stored"))
cmds = []
accounts._redis = lambda *c: cmds.append(c[0]) or REAL["redis"](*c)
W.recall()
W.recall()
words = {i: W.cached(i)["watchouts"][0]["t"] for i in ISOS}
results.append(ok(cmds == ["MGET"] * 3 and words["KE"] == "Seed" and {words[i] for i in ISOS[125:]} == {"Seed"}
                  and all(words[i] == "Stored" for i in ISOS[:125] if i != "KE") and not f.calls,
                  "after a restart storage is read once, in 3 commands, and the newer of its copy and the seed's is in hand"))
f = restart({"JO": (now - 5 * DAY, notes("JO", "Seed"))}, storage=True)
bad = []
good = {"v": 2, "iso": "JO", "at": now - DAY, "pub": PUB, "wrote": WROTE, "payload": notes("JO", "Stored")}
for env in ("{", "[]", "null", dict(good, v=1), dict(good, at=now + DAY), dict(good, at="1"), dict(good, pub=None), dict(good, wrote=None),
            dict(good, payload=notes("KE")), dict(good, payload=dict(EMPTY, iso="JO")), dict(good, payload=dict(notes("JO"), as_of="2026-12-01"))):
    put("JO", env)
    W._cache.clear()
    W._recalled[0] = False
    W.recall()
    if W.cached("JO")["watchouts"][0]["t"] != "Seed" or not W._recalled[0]:
        bad.append(env)
results.append(ok(not bad, "an unreadable, older-version, future-dated, foreign, empty or dated stored copy is no copy %s" % bad))
for name, redis in (("down", lambda *c: (_ for _ in ()).throw(OSError("down"))), ("hanging", lambda *c: time.sleep(2))):
    W._cache.clear()
    W._recalled[0] = False
    accounts._redis = redis
    with logged() as log:
        _r, took = timed(W.recall)
        saved = M.save("JO", now, PUB, WROTE, notes("JO"))
    results.append(ok(not W._recalled[0] and took < 0.5 and W.cached("JO")["watchouts"][0]["t"] == "Seed" and not saved
                      and log.getvalue().count("[watch-memory]") == 2, "storage %s: the seed's copy, a line in the log, and it is asked again" % name))
accounts._redis = REAL["redis"]
put("JO", good)
W.recall()
results.append(ok(W._recalled[0] and W.cached("JO")["watchouts"][0]["t"] == "Stored", "... and its copy lands then"))
half = notes("JO")
half["watchouts"][0]["t"] = "\ud83d"
with logged() as log:
    kept = [M.save("JO", now, PUB, WROTE, p) for p in (dict(EMPTY, iso="JO"), dict(notes("JO"), as_of="2026-12-01"), notes("KE"), half)]
results.append(ok(kept == [False] * 4 and stored("JO") == json.loads(json.dumps(good)) and "UnicodeEncodeError" in log.getvalue(),
                  "a failed, dated or foreign answer, or one with half an emoji, is not saved"))

# --- 2. a country with no copy -----------------------------------------------------------------------
f = restart(storage=True)
f.gates["GH"] = threading.Event()
got = []
ts = [threading.Thread(target=lambda: got.append(timed(W.lookup, "GH"))) for _ in range(10)]
for t in ts:
    t.start()
for t in ts:
    t.join()
results.append(ok(f.calls == ["GH"] and all(r == (EMPTY, True) and 0.6 <= took < 0.9 for r, took in got),
                  "ten readers: one request, and the empty stand-in (failed) at GIVE_UP"))
f.gates["GH"].set()
until(lambda: W.cached("GH"))
results.append(ok(W.lookup("GH") == (notes("GH"), False) and f.calls == ["GH"], "... and the late answer still lands"))
f = restart()
f.gates["GH"] = threading.Event()
threading.Timer(0.1, f.gates["GH"].set).start()
(r, took) = timed(W.lookup, "GH")
results.append(ok(r == (notes("GH"), False) and took < 0.4, "an answer in time is served as soon as it is in"))
f = restart()
f.plan["GH"] = ERR(503)
with logged() as log:
    r, again = W.lookup("GH"), W.lookup("GH")
results.append(ok(r == again == (EMPTY, True) and f.calls == ["GH"] and "[watchouts] GH: HTTPError" in log.getvalue(),
                  "an error: the stand-in at once, one line, and no second request inside FAIL_TTL"))
W._retry_at["gh"] = 0
f.plan.clear()
results.append(ok(W.lookup("GH") == (notes("GH"), False), "... past it, it is asked for again"))
f = restart()
real_thread = threading.Thread


class NoThread(real_thread):
    def start(self):
        raise RuntimeError("can't start new thread")


threading.Thread = NoThread
try:
    r = W.lookup("GH")
finally:
    threading.Thread = real_thread
results.append(ok(r == (EMPTY, True) and not W._reading and W.lookup("GH") == (notes("GH"), False), "a thread that can't start: the stand-in, and nothing stuck"))
f = restart(storage=True)
f.plan["CA"] = {"data": {"eng": {"name": "Canada", "url-slug": "canada"}}}
a, old = W.lookup("CA")
results.append(ok(not old and "failed" not in a and a["link"].endswith("/canada") and stored("CA") is None, "a page with no notes in it is served, not saved"))
results.append(ok(W.lookup("")[0] == {"iso": "", "watchouts": [], "regional": []} and W.lookup("1x")[1] is False and f.calls == ["CA"], "no code, no request"))

# --- 3. the render path -------------------------------------------------------------------------------
at = now - 3 * DAY
f = restart({"JO": (at, notes("JO")), "KE": (now - 31 * DAY, notes("KE"))}, storage=True)     # KE: past KEEP
M.seed("JO")                                      # server.main() loads the file before it serves


def refuse(*a, **k):
    raise AssertionError("I/O on the render path")


accounts._redis = rates.fetch_json = refuse
real_open, builtins.open = builtins.open, refuse
try:
    (a, took), entry, none = timed(W.cached, "JO"), W.cache_entry("JO"), (W.cached("KE"), W.cache_entry("KE"), W.cached("PS"))
finally:
    builtins.open = real_open
results.append(ok(a == dict(notes("JO"), as_of=day(at)) and took < 0.02 and entry[0] == at
                  and none == (None, None, {k: v for k, v in dict(EMPTY, iso="PS").items() if k != "failed"}),
                  "cached() puts the seed's copy in hand without I/O, dated as the page's own answer will be; the empty answer for a "
                  "country the seed has no page of, and none for one whose copy is too old"))
results.append(ok(W.cache_entry("JO") is entry, "the same entry until something changes"))

# --- 4. the server: the page memo's input, the headers ----------------------------------------------------
import server  # noqa: E402
canada.takers = (W,)
server.flights.is_configured = lambda: False
server._ppp_cache.update(at=time.time(), data={"JP": {}})       # no PPP refresh thread
ROWS = {s: {"items": [{"iso": i, "country": i, "level": 1, "level_text": "", "link": "https://x"} for i in ("JO", "GH", "JP")], "count": 3,
            "source": s, "source_name": s, "source_url": "https://x"} for s in ("us", "ca", "de")}
server._adv_cache.update({s: (time.time(), ROWS[s]) for s in ROWS})
f = restart({"JO": (at, notes("JO"))})
slot = [i for i, o in enumerate(server._page_inputs("JO")[0]) if o is W.cache_entry("JO")]
memo = lambda: server._page_inputs("JO")[0][slot[0]]
first = memo()
W.lookup("JO")
results.append(ok(len(slot) == 1 and first[0] == at and all(memo() is first for _ in range(5)) and not f.calls,
                  "the page memo's input: one object for as long as the copy is in hand, and no render or reader asks Canada"))
canada.read("JO")
fresh = memo()
results.append(ok(fresh is not first and memo() is fresh and f.calls == ["JO"], "another once the line has read the page, then stable"))
dated = lambda: [i for i, (a, b) in enumerate(zip(before, server._page_inputs("JO")[0])) if a is not b]
before = server._page_inputs("JO")[0]
stable, canada._list = dated(), (now, {"generated": "2026-12-09 12:40", "published": {"JO": PUB}})
lists = dated()
canada._list = None
results.append(ok(stable == [] and len(lists) == 1, "... and the list that dates the notes is one of its inputs: a guide kept with \"as of 9 Dec\" goes when it lands"))
f = restart({"JO": (at, notes("JO"))})
page = server._render_index("JO").decode("utf-8")
results.append(ok("Border with Elsewhere" in page or "within 10 km of the border with Elsewhere" in page, "the served guide's stand-in has the remembered notes"))

httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()


def get(path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (httpd.server_address[1], path), timeout=5) as r:
        return r.headers.get("Cache-Control"), r.read()


f = restart({"JO": (now - 3600, notes("JO"))})
cc, body = get("/api/watchouts?iso=JO")
results.append(ok(cc == "public, max-age=300" and body == json.dumps(notes("JO")).encode("utf-8"), "/api/watchouts: a current answer's bytes and headers as before"))
f = restart({"JO": (at, notes("JO")), "GH": (now - 31 * DAY, notes("GH"))})     # GH: past KEEP, so no copy, but a page
f.plan["*"] = ERR(503)
with logged():
    cc, body = get("/api/watchouts?iso=JO")
    cc2, body2 = get("/api/watchouts?iso=GH")
results.append(ok(cc == cc2 == "no-store" and json.loads(body)["as_of"] == day(at) and "failed" not in json.loads(body)
                  and json.loads(body2) == EMPTY, "/api/watchouts: a dated copy and a failed answer go out no-store"))
# A code Canada can't have a page for costs it nothing: a made-up one, or a guide's it has none for (PS), isn't the
# seed's or on the list of its page files. That its levels have it (a list of another host's, ZZ here) says nothing about a page.
f = restart({"AI": (now - 3600, notes("AI"))})
unlisted = get("/api/watchouts?iso=PS")                    # the first boot: no list yet
ROWS["ca"]["items"].append({"iso": "ZZ", "country": "Nowhere", "level": 1})
canada._list = (now, {"generated": "2026-12-09 12:40", "published": dict.fromkeys(("AI", "BM", "KE", "GB"), PUB)})
made_up, real_ones = [get("/api/watchouts?iso=" + c) for c in ("QQ", "zz", "aa")], [get("/api/watchouts?iso=" + c) for c in ("AI", "BM", "KE", "GB-ENG")]
canada._list = None
results.append(ok([(c, json.loads(b)) for c, b in made_up] == [("public, max-age=300", {k: v for k, v in dict(EMPTY, iso=i).items() if k != "failed"}) for i in ("QQ", "ZZ", "AA")]
                  and unlisted == (made_up[0][0], made_up[0][1].replace(b"QQ", b"PS"))
                  and f.calls == ["BM", "KE", "GB"] and all(json.loads(b)["watchouts"] for _c, b in real_ones),
                  "/api/watchouts: a made-up code is the empty answer, unasked, and so is a guide's Canada has no page for; the listed ones are asked for (%s)" % f.calls))
f = restart()
listed = server._adv_cache.pop("ca")
get("/api/watchouts?iso=QQ")
server._adv_cache["ca"] = listed
results.append(ok(f.calls == ["QQ"], "with neither the seed nor Canada's list in hand, Canada is asked"))
httpd.shutdown()

# --- 5. off unless the server turns it on ------------------------------------------------------------------
import inspect  # noqa: E402
import subprocess  # noqa: E402
off = subprocess.run([sys.executable, "-c", "from fxtracker import watchmem as M, watchouts as W\n"
                      "print(M.ON, M.seed('JO'), W.cached('JO'), M.stored(['JO']), M.save('JO', 1.0, '', '', {}), M._seed)"],
                     cwd=ROOT, env=dict(os.environ, **STORE), capture_output=True, text=True).stdout.strip()
results.append(ok(off == "False None None {} False None" and re.search(r"watchmem\.turn_on\(\)", inspect.getsource(server.main)),
                  "off (no seed, no storage) unless server.main() turns it on (%s)" % off))
restart()
for bad in ("", "{", "[]", '{"v": 9, "items": {}}', '{"v": 2, "items": []}'):
    with open(M.SEED, "w") as fh:
        fh.write(bad)
    M._seed = None
    with logged() as log:
        got = M.seed("JO")
        M.seed("JO")
    if got is not None or log.getvalue().count("no seed") != 1:
        break
else:
    M.SEED, M._seed, bad = os.path.join(TMP, "none.json"), None, None
    with logged() as log:
        got = M.seed("JO")
results.append(ok(bad is None and got is None and "no seed" in log.getvalue(), "an unreadable or missing seed is no seed, said once"))

# --- 6. the committed seed ----------------------------------------------------------------------------------
SEED = os.path.join(ROOT, "fxtracker", "watchouts_seed.json")
with open(SEED, encoding="utf-8") as fh:
    doc = json.load(fh)
items = doc["items"]
shape = ["iso", "source", "link", "watchouts", "regional"]
wrong = [i for i, e in items.items() if list(e["payload"]) != shape or e["payload"]["iso"] != i or not M._usable(i, e)
         or not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d", e["pub"])
         or not e["pub"][:10] <= e["wrote"] <= day(e["at"])
         or any(b.get("fp") != W.fingerprint(b["text"]) for b in e["payload"]["regional"])]
with open(os.path.join(ROOT, "public", "slugs.json"), encoding="utf-8") as fh:
    guides = {c[:2] for c in json.load(fh).values()}
with open(os.path.join(ROOT, "public", "avoid-marks.json"), encoding="utf-8") as fh:
    marked = {i[:2] for i in json.load(fh)["countries"]} & guides
results.append(ok(doc["v"] == M.VERSION and not wrong and list(items) == sorted(items) and len(items) > 180,
                  "the committed seed: %d countries, sorted, in from_feed's own shape, with each page's own date and this parser's fingerprints (wrong: %s)" % (len(items), wrong)))
NO_PAGE = {"CA", "EH", "FO", "GG", "IM", "PS", "TF"}        # Canada's feed has no file for these (404, 2026-12-23)
results.append(ok(guides - set(items) <= NO_PAGE and marked and not marked - set(items),
                  "it has every guide but those Canada has no page for (%s), and every country with avoid-zone marks (%d)"
                  % (" ".join(sorted(guides - set(items))), len(marked))))

# --- 7. scripts/build_watchouts_seed.py --------------------------------------------------------------------------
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
            code = B.build(isos, WROTE, OUT, pace=0)
    finally:
        B.fetch = real_fetch
    return code, asked, log.getvalue()


read = lambda: json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else None
code, asked, _l = build(lambda i: None if i == "AA" else raw(i))          # None: the feed has no such file
one = read()
results.append(ok(code == 0 and len(asked) == 50 and list(one["items"]) == sorted(set(ISOS) - {"AA"}) and one["v"] == M.VERSION
                  and one["items"]["AB"]["payload"] == notes("AB") and time.time() - one["items"]["AB"]["at"] < 60
                  and M._usable("AB", one["items"]["AB"]) and one["items"]["AB"]["pub"] == PUB and one["items"]["AB"]["wrote"] == WROTE,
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
asked = []
rates.fetch_json = lambda url, retries=3: asked.append(url) or {"metadata": {"generated": {"date": "2026-12-09 12:40:17"}}, "data": {
    i: {"country-iso": i, "advisory-state": 1, "date-published": {"date": "2026-12-01 06:46:00"}} for i in ["XX"] + ["%s%s" % (a, b) for a in "ABCDEFGHIJ" for b in "ABCDEFGHIJKLMNOPQ"]}}
isos, wrote = B.countries()
results.append(ok(asked == [canada.LIST] and wrote == "2026-12-09" and {"XX", "JP"} <= set(isos), "the countries and the day come from the list written with the page files, not the levels'"))
code, _a, log = build(lambda i: raw(i), isos=ISOS[:0])
results.append(ok(code != 0 and read() == two, "no countries: refused"))

rates.fetch_json, accounts._redis = REAL["fetch"], REAL["redis"]
print("\n%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
