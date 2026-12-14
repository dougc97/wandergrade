#!/usr/bin/env python3
"""Each government's last good advisory list in storage (fxtracker/advmemory.py,
server.py _adv_remember / _adv_recall), against scripts/mock_upstash.py started
in-process on a free port — nothing leaves this machine, and the upstream feeds
are stubbed (advisories.get_advisories).

    /usr/bin/python3 scripts/test_adv_memory.py

What it holds the code to (round 30, 2026-12-13: Germany's feed behind a
bot-check, and a restart wiped the server's good copy of it):
  * a good fetch saves that source's list once (advmem:<source>, a 30-day
    TTL), as cached (its fetch time, its payload); a list already in hand
    writes nothing more until its next refresh, which writes once again;
  * a boot with the feed failing puts the remembered list in hand: served
    marked stale (stale, stale_age) with its own fetch time and day, so a
    German-source reader gets Germany's list, not Canada's fallback, and
    Germany's Level 4 for Saudi Arabia still holds its stays back while
    Japan keeps its stays and globe box; the list pages say the refresh is
    failing; storage is read once per ADV_MEM_RETRY, not per FAIL_RETRY;
  * a remembered copy younger than ADV_TTL is still retried past each
    backoff, and the first good fetch replaces it (and is saved);
  * a feed that hangs (not failing fast): the remembered list is in hand by
    the time it stops being waited for (ADV_PENDING_MAX; the timer reads
    storage READ_BOX before), not only once the fetch gives up, and stays
    in hand when it does; a hung fetch that lands replaces it and is saved;
    with nothing stored storage is asked once and the lists in hand decide;
    the timer is cancelled when the fetch ends, and good fetches never read
    storage;
  * never a fallback: /api/advisories?source=de answered with Canada's list
    (fallback_for) saves nothing under "de", and advmemory refuses a payload
    that isn't the source's own (fallback_for, another source, no items);
  * a copy older than 30 days is not believed (the key's TTL drops it too):
    the lists in hand decide;
  * storage down or slow: a read gives up within advmemory.READ_BOX, a save
    on its own thread, and the guide still gets its stays (the lists in hand
    decide) — never a broken or slow page.
"""
import copy
import json
import os
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
for k in ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "RENDER"):
    os.environ.pop(k, None)      # never the real store

import mock_upstash  # noqa: E402

mock = ThreadingHTTPServer(("127.0.0.1", 0), mock_upstash.H)
threading.Thread(target=mock.serve_forever, daemon=True).start()
MOCK_URL = "http://127.0.0.1:%d" % mock.server_address[1]
os.environ["UPSTASH_REDIS_REST_URL"] = MOCK_URL
os.environ["UPSTASH_REDIS_REST_TOKEN"] = "mock"

from fxtracker import accounts, advisories as A, advmemory as M  # noqa: E402
import server  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
DAY = 24 * 3600

# Every storage command, by (op, key), and the real client underneath.
REDIS = accounts._redis
calls = []


def counted(*cmd):
    calls.append((str(cmd[0]), str(cmd[1]) if len(cmd) > 1 else ""))
    return REDIS(*cmd)


accounts._redis = counted


def n_calls(op, key):
    return sum(1 for c in calls if c == (op, key))


def stored(src):
    raw = REDIS("GET", M.KEY + src)
    return json.loads(raw) if raw else None


def wait_stored(src, at=None, timeout=5.0):
    """The stored envelope once it is there (and, given `at`, is that fetch's)."""
    end = time.time() + timeout
    while time.time() < end:
        env = stored(src)
        if env and (at is None or env.get("at") == at):
            return env
        time.sleep(0.02)
    return stored(src)


# --- fixtures: Saudi Arabia Level 4 to Germany alone, Burkina Faso to the US and Canada -----
def item(iso, level, **kw):
    return dict({"iso": iso, "country": iso, "level": level, "level_text": "", "link": "https://x/" + iso}, **kw)


def lists():
    us = [item("AF", 4), item("BF", 4), item("SA", 3), item("JP", 1), item("TH", 2), item("GB", 2), item("PT", 1)]
    ca = [item("AF", 4), item("BF", 4), item("SA", 3), item("JP", 1), item("TH", 2), item("GB", 2), item("PT", 1)]
    de = [item("AF", 4), item("BF", 2), item("SA", 4), item("JP", 1), item("TH", 1), item("GB", 1), item("PT", 1)]
    return {s: {"items": rows, "count": len(rows), "source": s, "source_name": A.SOURCES[s],
                "source_url": "https://x/" + s} for s, rows in (("us", us), ("ca", ca), ("de", de))}


FAILING = set()
HANG = {}            # source -> Event: its fetch waits on it (a feed hanging on its timeouts)
fetches = []


def fake_get(src):
    fetches.append(src)
    if src in HANG:
        HANG[src].wait(20)
    if src in FAILING:
        raise RuntimeError("HTTP Error 400: Bad Request (bot-check)")
    return copy.deepcopy(lists()[src])


A.get_advisories = fake_get
server._warm_watchouts = lambda iso: None          # Canada's notes: no fetch
server.flights.is_configured = lambda: False      # no fare warm-up to wait for
server.watchouts.cached = lambda iso: None


def settle():
    for _ in range(300):
        if not server._adv_warming:
            return
        time.sleep(0.02)


def boot():
    """A restart: the server's memory of the lists gone, storage kept."""
    settle()
    for d in (server._adv_cache, server._upstream_fail, server._adv_asked, server._adv_mem_next):
        d.clear()
    server._adv_failed.clear()
    server._adv_refresh_failing.clear()
    fetches.clear()


def page(iso):
    return server._render_index(iso).decode("utf-8")


def unpinned(iso):
    """page(iso) with round 31's pin off (server.PINNED_DNT: Saudi Arabia held at Germany's Level 4
    while Germany's list is not in hand): the lists in hand alone, as round 30 has them."""
    pin, server.PINNED_DNT = server.PINNED_DNT, {}
    try:
        return page(iso)
    finally:
        server.PINNED_DNT = pin


def tab(html_):
    m = re.search(r'<section class="tab" id="tab-guide"[^>]*>', html_)
    return m.group(0) if m else ""


def stay(html_):
    m = re.search(r'<div id="guideStay" class="[^"]*">(.*?)</div>\s*<div id=', html_, re.S)
    return m.group(1) if m else ""


GLOBE = '<div class="stayglobe" aria-hidden="true"></div>'

# --- 1. a good fetch is saved, once ---------------------------------------------------------
boot()
calls.clear()
for s in ("us", "ca", "de"):
    server._advisories_payload(s, background=True)
hit = server._adv_cache["de"]
env = wait_stored("de", hit[0])
for s in ("us", "ca"):
    wait_stored(s, server._adv_cache[s][0])
ttl = REDIS("TTL", M.KEY + "de")
results.append(ok(env and env["v"] == 1 and env["source"] == "de" and env["at"] == hit[0]
                  and env["payload"] == json.loads(json.dumps(hit[1])) and env["payload"]["source"] == "de",
                  "a good fetch saves the source's list as cached: its fetch time and payload (advmem:de)"))
results.append(ok(M.KEEP == 30 * DAY and M.KEEP - 60 <= int(ttl) <= M.KEEP,
                  "kept 30 days (the key's TTL: %ss)" % ttl))
results.append(ok(all(n_calls("SET", M.KEY + s) == 1 for s in ("us", "ca", "de")),
                  "one write per source (%s)" % {s: n_calls("SET", M.KEY + s) for s in ("us", "ca", "de")}))
for _ in range(3):
    for s in ("us", "ca", "de"):
        server._advisories_payload(s)
    server._warm_adv_lists()
settle()
results.append(ok(all(n_calls("SET", M.KEY + s) == 1 for s in ("us", "ca", "de")) and n_calls("GET", M.KEY + "de") == 0,
                  "a list in hand writes nothing more, and storage is never read while the feeds work"))
# Its next refresh (past ADV_TTL) writes once more.
at0, p0 = server._adv_cache["de"]
server._adv_cache["de"] = (at0 - server.ADV_TTL - 1, p0)
server._advisories_payload("de")            # the copy in hand, a background refresh started
settle()
env2 = wait_stored("de", server._adv_cache["de"][0])
results.append(ok(n_calls("SET", M.KEY + "de") == 2 and env2["at"] == server._adv_cache["de"][0] > at0 - 1,
                  "its refresh past ADV_TTL writes once more (%d writes)" % n_calls("SET", M.KEY + "de")))
size = {s: len(REDIS("GET", M.KEY + s)) for s in ("us", "ca", "de")}
# Fetched two hours before the restart (younger than ADV_TTL, as after a deploy soon after a refresh).
SAVED = stored("de")
SAVED["at"] -= 2 * 3600
REDIS("SET", M.KEY + "de", json.dumps(SAVED), "EX", M.KEEP)

# --- 2. a boot with Germany's feed failing ---------------------------------------------------
boot()
calls.clear()
FAILING.add("de")
for s in ("us", "ca"):
    server._advisories_payload(s, background=True)
t0 = time.time()
got = server._advisories_payload("de")         # a request: nothing in hand, the feed fails
took = time.time() - t0
results.append(ok(got.get("source") == "de" and got.get("stale") is True and got.get("stale_age", -1) >= 0
                  and "fallback_for" not in got and server._adv_cache["de"][0] == SAVED["at"]
                  and got.get("fetched") == SAVED["payload"].get("fetched"),
                  "the remembered list is in hand, marked stale, with its own fetch time and day (%s)"
                  % {k: got.get(k) for k in ("source", "stale", "stale_age", "fetched")}))
results.append(ok("de" in server._adv_refresh_failing and "de" not in server._adv_failed
                  and server._adv_dnt()["unknown"] == [] and "de" not in server._adv_asked and took < 1.5,
                  "it counts as in hand (nothing unknown, nothing failed), in %.2fs" % took))
h = page("SA")
results.append(ok('data-nostay="1"' in tab(h) and stay(h) == "",
                  "Germany's remembered Level 4 for Saudi Arabia still holds its stays back"))
h = page("JP")
results.append(ok("data-nostay" not in tab(h) and GLOBE in stay(h) and server._guide_cache("JP") == "public, max-age=300",
                  "Japan: its stays stand-in with the globe box, cached as usual"))
served = server._with_dnt(server._adv_cache["us"][1], server._adv_dnt())
results.append(ok("dnt_pending" not in served and "dnt_failed" not in served
                  and [it.get("dnt") for it in served["items"] if it["iso"] == "SA"] == [["de"]],
                  "/api/advisories: nothing pending or failed, Saudi Arabia marked by Germany"))
payloads, fetched, stale = server._adv_inputs()
lp = server._list_page("/do-not-travel")
results.append(ok(stale.get("de", 0) > 0 and fetched.get("de") == SAVED["at"] and lp["degraded"]
                  and b"refresh failing, showing the copy from" in lp["bytes"],
                  "the list pages: Germany's copy dated by its fetch, \"refresh failing\", served uncached"))
cp, cf, cs = server._cheap_adv()
results.append(ok(cs.get("de", 0) > 0 and "us" not in cs, "/cheapest pages: Germany's copy marked failing (%s)" % cs))
for _ in range(5):
    server._advisories_payload("de")
    server._warm_adv_lists()
settle()
results.append(ok(n_calls("GET", M.KEY + "de") == 1 and n_calls("SET", M.KEY + "de") == 0,
                  "storage read once, the stale copy never written back (%d reads, %d writes)"
                  % (n_calls("GET", M.KEY + "de"), n_calls("SET", M.KEY + "de"))))
# A remembered copy younger than ADV_TTL (here minutes old) is retried past each backoff ...
age = time.time() - server._adv_cache["de"][0]
fetches.clear()
server._upstream_fail.clear()                  # FAIL_RETRY over
r = server._advisories_payload("de")
settle()
results.append(ok(age < server.ADV_TTL and r.get("stale") is True and fetches == ["de"]
                  and server._upstream_fail.get(("advisories", "de"), (0,))[0] - time.time() > server.FAIL_RETRY,
                  "a remembered copy %ds old is still retried past its backoff, then waits STALE_RETRY" % age))
# ... and the first good fetch replaces it (and is saved).
FAILING.discard("de")
server._upstream_fail.clear()
server._warm_adv_lists()
settle()
new = server._adv_cache["de"]
env3 = wait_stored("de", new[0])
results.append(ok(new[0] > SAVED["at"] and "stale" not in new[1] and "de" not in server._adv_refresh_failing
                  and n_calls("SET", M.KEY + "de") == 1 and env3["at"] == new[0]
                  and server._advisories_payload("de").get("stale") is None,
                  "the feed back: the fresh list replaces the remembered one, unmarked, and is saved"))

# --- 2b. a feed that hangs: the remembered copy by the time it stops being waited for -------------
# Not only once the fetch gives up (3 x 20 s plus backoff, 64.5 s): from ADV_PENDING_MAX (45 s) on the
# lists in hand decide, and Saudi Arabia's guide went out cacheable with its stays meanwhile while
# storage held Germany's Level 4 (round 30 review). Here the cap is READ_BOX + 0.6 s, so the timer
# (_adv_recall_at_cap: READ_BOX before the cap) fires 0.6 s after the fetch began.
CAP = server.ADV_PENDING_MAX


def hang_boot(stored_copy):
    REDIS("DEL", M.KEY + "de")
    if stored_copy:
        REDIS("SET", M.KEY + "de", json.dumps(SAVED), "EX", M.KEEP)
    boot()
    for s in ("us", "ca"):
        server._advisories_payload(s, background=True)
    settle()
    calls.clear()
    server.ADV_PENDING_MAX = M.READ_BOX + 0.6
    HANG["de"] = threading.Event()
    server._warm_adv_lists()                   # Germany's fetch begins, and hangs
    for _ in range(100):
        if "de" in server._adv_asked:
            break
        time.sleep(0.01)
    t0 = server._adv_asked.get("de", time.time())
    early = server._dnt_pending(server._adv_dnt()) == ["de"] and server._guide_cache("JP") == "no-store"
    for _ in range(200):                       # the timer's storage read begins ...
        if "de" in server._adv_mem_next:
            break
        time.sleep(0.02)
    time.sleep(0.3)                            # ... and ends (the mock answers in ms)
    return t0, early


def recall_timers():
    return [t for t in threading.enumerate() if isinstance(t, threading.Timer) and t.is_alive()
            and getattr(t.function, "__qualname__", "").startswith("_adv_recall_at_cap")]


FAILING.add("de")
t0, early = hang_boot(True)
in_at = time.time() - t0
got = server._advisories_payload("de")
results.append(ok(early and "de" in server._adv_cache and server._adv_cache["de"][0] == SAVED["at"]
                  and in_at < server.ADV_PENDING_MAX and "de" in server._adv_warming
                  and got.get("stale") is True and "de" in server._adv_refresh_failing
                  and server._adv_dnt()["unknown"] == [] and n_calls("GET", M.KEY + "de") == 1,
                  "a hung fetch: held at first, then the remembered list is in hand %.2fs after the fetch began "
                  "(before the %.1fs cap), marked stale and failing, the fetch still running" % (in_at, server.ADV_PENDING_MAX)))
h = page("SA")
results.append(ok('data-nostay="1"' in tab(h) and stay(h) == "" and server._guide_no_bookings("SA"),
                  "so Saudi Arabia's guide keeps Germany's remembered Level 4 (no stays) while the feed hangs"))
HANG["de"].set()                               # the fetch gives up
settle()
results.append(ok("de" not in server._adv_failed and server._adv_cache["de"][0] == SAVED["at"]
                  and server._advisories_payload("de").get("stale") is True and "de" in server._adv_refresh_failing
                  and n_calls("GET", M.KEY + "de") == 1 and n_calls("SET", M.KEY + "de") == 0,
                  "and when it gives up the copy stays in hand, stale, with no second read and nothing written"))
FAILING.discard("de")
t0, early = hang_boot(True)
HANG["de"].set()                               # this time the hung fetch lands
settle()
new = server._adv_cache.get("de") or (0, {})
env4 = wait_stored("de", new[0])
results.append(ok(new[0] > SAVED["at"] and "stale" not in new[1] and "de" not in server._adv_refresh_failing
                  and (env4 or {}).get("at") == new[0] and n_calls("SET", M.KEY + "de") == 1,
                  "a hung fetch that lands after the copy came in replaces it, unmarked, and is saved"))
FAILING.add("de")
t0, early = hang_boot(False)
in_hand = "de" in server._adv_cache
HANG["de"].set()
settle()
results.append(ok(not in_hand and "de" in server._adv_failed and "de" not in server._adv_cache
                  and n_calls("GET", M.KEY + "de") == 1 and "data-nostay" not in tab(unpinned("SA"))
                  and 'data-nostay="1"' in tab(page("SA")),
                  "nothing stored: storage asked once at the cap, and when the fetch gives up the lists in hand decide "
                  "(Saudi Arabia's stays, but for round 31's pin, which holds them)"))
del HANG["de"]
server.ADV_PENDING_MAX = CAP
boot()
calls.clear()
for s in ("us", "ca", "de"):                   # two good fetches, Germany's failing at once
    try:
        server._advisories_payload(s, background=True)
    except Exception:
        pass
time.sleep(0.2)
results.append(ok(not recall_timers() and n_calls("GET", M.KEY + "de") == 1
                  and n_calls("GET", M.KEY + "us") == 0 and n_calls("GET", M.KEY + "ca") == 0,
                  "each first fetch's timer (due %ds after it began) is cancelled when it ends: none left "
                  "running; a fetch that fails at once reads storage itself, the good ones never" % (CAP - M.READ_BOX)))
FAILING.discard("de")

# --- 3. never a fallback ----------------------------------------------------------------------
httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % httpd.server_address[1]


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=15) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


REDIS("DEL", M.KEY + "de")
boot()
server._advisories_payload("us", background=True)
calls.clear()
FAILING.add("de")
st, hd, body = get("/api/advisories?source=de")
d = json.loads(body)
settle()
time.sleep(0.3)                                # any save thread
results.append(ok(st == 200 and d.get("fallback_for") == "de" and d.get("source") == "ca"
                  and d.get("dnt_failed") == ["de"] and "dnt_pending" not in d and hd.get("Cache-Control") == "no-store",
                  "nothing remembered: source=de is answered by Canada's list (fallback_for), dnt_failed, no-store (%s, %s)"
                  % ({k: d.get(k) for k in ("fallback_for", "source", "dnt_failed", "dnt_pending")}, hd.get("Cache-Control"))))
results.append(ok(n_calls("SET", M.KEY + "de") == 0 and stored("de") is None
                  and (stored("ca") or {}).get("payload", {}).get("source") == "ca",
                  "and nothing is saved as Germany's (Canada's own fetch is saved as Canada's)"))
h = get("/guide/japan")
results.append(ok(h[0] == 200 and b"data-nostay" not in h[2].split(b'id="tab-guide"', 1)[1][:300]
                  and GLOBE.encode() in h[2] and h[1].get("Cache-Control") == "public, max-age=300",
                  "and /guide/japan still has its stays and globe box, cached as usual (the lists in hand decide)"))
good = lists()["de"]
refused = [M.save("de", time.time(), dict(lists()["ca"])), M.save("de", time.time(), dict(good, fallback_for="de")),
           M.save("de", time.time(), dict(good, items=[])), M.save("xx", time.time(), dict(good, source="xx")),
           M.save("de", "yesterday", good)]
results.append(ok(refused == [False] * 5 and stored("de") is None,
                  "advmemory.save refuses another source's list, a fallback, no items, an unknown source, a bad time"))
now = time.time()
for env, why in ((dict(v=1, source="de", at=now, payload=lists()["ca"]), "Canada's list"),
                 (dict(v=1, source="ca", at=now, payload=good), "another key's"),
                 (dict(v=2, source="de", at=now, payload=good), "another version"),
                 (dict(v=1, source="de", at=now + 3600, payload=good), "dated ahead")):
    REDIS("SET", M.KEY + "de", json.dumps(env))
    results.append(ok(M.load("de") is None, "advmemory.load refuses %s" % why))
REDIS("SET", M.KEY + "de", "{not json")
results.append(ok(M.load("de") is None, "advmemory.load refuses a value that isn't JSON"))

# --- 4. older than 30 days -----------------------------------------------------------------------
REDIS("SET", M.KEY + "de", json.dumps(dict(v=1, source="de", at=time.time() - M.KEEP - 60, payload=good)))
boot()
for s in ("us", "ca"):
    server._advisories_payload(s, background=True)
try:
    server._advisories_payload("de")
    raised = False
except Exception:
    raised = True
results.append(ok(raised and "de" in server._adv_failed and "de" not in server._adv_cache
                  and "data-nostay" not in tab(unpinned("SA")) and 'data-nostay="1"' in tab(page("SA"))
                  and 'data-nostay="1"' in tab(page("BF")),
                  "a copy older than 30 days isn't believed: Germany's list stays missing and the US's and "
                  "Canada's decide (Saudi Arabia's stays, but for round 31's pin, which holds them; still none for "
                  "Burkina Faso)"))

# --- 5. storage down, storage slow ---------------------------------------------------------------
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
closed = sock.getsockname()[1]
sock.close()
os.environ["UPSTASH_REDIS_REST_URL"] = "http://127.0.0.1:%d" % closed
t0 = time.time()
down = (M.load("de"), M.save("de", time.time(), good))
results.append(ok(down == (None, False) and time.time() - t0 < M.READ_BOX + 1,
                  "storage down: a read gives None and a save False, at once (%.2fs)" % (time.time() - t0)))


class Slow(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        time.sleep(6)
        body = b'{"result": null}'
        try:
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass


slow = ThreadingHTTPServer(("127.0.0.1", 0), Slow)
slow.daemon_threads = True
threading.Thread(target=slow.serve_forever, daemon=True).start()
os.environ["UPSTASH_REDIS_REST_URL"] = "http://127.0.0.1:%d" % slow.server_address[1]
t0 = time.time()
r = M.load("de")
took = time.time() - t0
results.append(ok(r is None and M.READ_BOX - 0.1 <= took < M.READ_BOX + 0.8,
                  "storage slow (6 s): a read gives up after the time box (%.2fs, box %.1fs)" % (took, M.READ_BOX)))
boot()
for s in ("us", "ca"):
    server._advisories_payload(s, background=True)
t0 = time.time()
st, hd, body = get("/guide/japan")            # the first after the boot: Germany's fetch starts
took = time.time() - t0
settle()                                       # its fetch fails, storage times out
took2 = time.time() - t0
st2, hd2, body2 = get("/guide/japan")
results.append(ok(st == 200 and took < 1 and b"staytitle" in body and M.READ_BOX - 0.1 <= took2 < M.READ_BOX + 1
                  and "de" in server._adv_failed and st2 == 200 and GLOBE.encode() in body2
                  and hd2.get("Cache-Control") == "public, max-age=300",
                  "storage slow: the first guide after the boot isn't held up (%.2fs: its stays held while Germany's "
                  "fetch runs), the fetch and the storage read give up within %.2fs, and the next has its stays and "
                  "globe, cached as usual" % (took, took2)))
t0 = time.time()
server._adv_remember("de", (time.time(), good))
results.append(ok(time.time() - t0 < 0.2, "a save never holds its caller (its own thread)"))
os.environ["UPSTASH_REDIS_REST_URL"] = MOCK_URL

# --- 6. no storage configured: no memory, the rule still holds -----------------------------------
os.environ.pop("UPSTASH_REDIS_REST_URL")
calls.clear()
boot()
for s in ("us", "ca"):
    server._advisories_payload(s, background=True)
try:
    server._advisories_payload("de")
except Exception:
    pass
results.append(ok(not calls and M.load("de") is None and M.save("de", time.time(), good) is False
                  and "data-nostay" not in tab(page("JP")),
                  "no storage configured: nothing asked of it, and Japan keeps its stays"))
os.environ["UPSTASH_REDIS_REST_URL"] = MOCK_URL

print("\nsizes stored: %s bytes (fixtures; stored 2026-12-13 by the review server: US 94 KB, Canada 42 KB, Germany 41 KB)" % size)
print("%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
