"""Anonymous daily counts of the Wander List globe (fxtracker/usecount.py,
server.py POST/GET /api/count): two numbers a day, globe opens and globe
share images made, kept in the Upstash the accounts already use.

No network and no real credentials: Upstash is scripts/mock_upstash.py on a
free port in this process, the site is server.Handler on another.

    /usr/bin/python3 scripts/test_use_count.py

What it holds the code to:
  * a ping (POST /api/count, body globe_open | globe_image) is answered 204,
    no-store, noindex, from our own pages only (403 for another site's or a
    bare request), 400 for anything else or a body over 32 bytes; it runs
    before the owner-only checks (works on the public site) and never takes
    a page slot; it answers at once with Upstash down;
  * the counts: a day key uc:<event>:<YYYY-MM-DD> (UTC) that expires (400
    days), a burst flushed as one delta (SET NX EX + INCRBY, not a command
    per ping), a cap of 500 per event per day per process that drops nothing
    under it, unknown events refused;
  * nothing about the visitor anywhere: usecount.record() takes the event
    name and the time, never the request; the server's handler reads no
    cookie, address or header but the same-origin ones; the request log line
    is the request line alone; the report has days and numbers only;
  * the report: GET /api/count is 30 days newest first, no-store, noindex,
    from Upstash (stored true) or, Upstash failing, this process's own
    counts (stored false); memoised, so a flood of reads is one MGET a
    minute; scripts/dev/globe_counts_report.py prints it;
  * mock_upstash's INCRBY keeps a key's TTL, as Upstash does.
"""
import io, json, os, re, subprocess, sys, tempfile, threading, time
import urllib.error, urllib.request
from http.server import HTTPServer, ThreadingHTTPServer

for k in ("RESEND_API_KEY", "BASIC_AUTH_USER", "BASIC_AUTH_PASS", "FX_PUBLIC"):
    os.environ.pop(k, None)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import mock_upstash  # noqa: E402

mock = HTTPServer(("127.0.0.1", 0), mock_upstash.H)
threading.Thread(target=mock.serve_forever, daemon=True).start()
os.environ["UPSTASH_REDIS_REST_URL"] = "http://127.0.0.1:%d" % mock.server_address[1]
os.environ["UPSTASH_REDIS_REST_TOKEN"] = "mock-not-a-secret"

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
try:
    from fxtracker import accounts, usecount  # noqa: E402
except ImportError as e:
    results.append(ok(False, "fxtracker.usecount imports (%s)" % e))
    print("\n0/1 passed")
    sys.exit(1)
import server  # noqa: E402

SAME = {"Sec-Fetch-Site": "same-origin"}
today = time.strftime("%Y-%m-%d", time.gmtime())
SRC = open(os.path.join(ROOT, "fxtracker", "usecount.py"), encoding="utf-8").read()
SERVER_SRC = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()

# Every Upstash command this process sends, by name.
CMDS = []
_real_redis = accounts._redis


def counting_redis(*cmd):
    CMDS.append(str(cmd[0]).upper())
    return _real_redis(*cmd)


accounts._redis = counting_redis
mget = lambda k: mock_upstash._alive(k)
mttl = lambda k: int(mock_upstash.DB[k][1] - time.time()) if k in mock_upstash.DB and mock_upstash.DB[k][1] else None

# The request log: what log_message writes, kept here instead of stderr.
LOG = []
server.Handler.log_message = lambda self, fmt, *a: LOG.append(fmt % a)
httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % httpd.server_address[1]


def post(path, body, headers=None):
    req = urllib.request.Request(BASE + path, data=body, method="POST",
                                 headers=dict({"Content-Type": "text/plain"}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=10) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


# --- the module's contract ------------------------------------------------------------
results.append(ok(usecount.EVENTS == ("globe_open", "globe_image") and usecount.DAILY_CAP == 500
                  and usecount.TTL == 400 * 86400,
                  "two events, a cap of 500 a day each, day keys kept 400 days"))
results.append(ok(usecount.record("login") is False and usecount.record("") is False and usecount.record(None) is False,
                  "record(): an unknown event is refused"))
usecount.drain(2)
results.append(ok(usecount.key("globe_open", 0) == "uc:globe_open:1970-01-01"
                  and usecount.key("globe_image", 86400 * 365) == "uc:globe_image:1971-01-01",
                  "the day key: uc:<event>:<UTC date>"))

# --- one ping ----------------------------------------------------------------------------
LOG.clear()
st, h, body = post("/api/count", b"globe_open", SAME)
usecount.drain(2)
results.append(ok(st == 204 and h.get("Cache-Control") == "no-store" and h.get("X-Robots-Tag") == "noindex"
                  and body == b"" and "Content-Length" not in h and "Set-Cookie" not in h,
                  "a ping: 204 with no body, never cached or indexed, no cookie (%s %s)" % (st, h)))
k_open = "uc:globe_open:%s" % today
results.append(ok(mget(k_open) == "1" and mttl(k_open) is not None and 0 < mttl(k_open) <= 400 * 86400,
                  "one count, in a day key that expires (%r, ttl %r)" % (mget(k_open), mttl(k_open))))
results.append(ok(LOG == ['"POST /api/count HTTP/1.1" 204 -'],
                  "the request log line is the request line and status alone %s" % LOG))
st, _, _ = post("/api/count", b"globe_open", {"Sec-Fetch-Site": "cross-site"})
st2, _, _ = post("/api/count", b"globe_open", {"Origin": "https://evil.example"})
st3, _, _ = post("/api/count", b"globe_open")
st4, _, _ = post("/api/count", b"globe_open", {"Origin": BASE})
usecount.drain(2)
results.append(ok(st == 403 and st2 == 403 and st3 == 403 and st4 == 204 and mget(k_open) == "2",
                  "another site's page can't count, nor a request that says nothing; our own Origin can "
                  "(%s %s %s %s, count %r)" % (st, st2, st3, st4, mget(k_open))))
bad = [post("/api/count", b, SAME)[0] for b in (b"login", b"x" * 33, b"", b"globe_open globe_open globe_open!")]
st5, _, _ = post("/api/count", b"globe_open\n", SAME)
usecount.drain(2)
results.append(ok(bad == [400, 400, 400, 400] and st5 == 204 and mget(k_open) == "3",
                  "only the two events, in a tiny body (a trailing newline is fine) %s %s" % (bad, st5)))
results.append(ok(not server._slot_route("/api/count"), "never takes a page slot"))

# --- a burst is one delta ----------------------------------------------------------------
CMDS.clear()
for _ in range(200):
    usecount.record("globe_image")
usecount.drain(5)
k_img = "uc:globe_image:%s" % today
results.append(ok(mget(k_img) == "200" and 1 <= CMDS.count("INCRBY") <= 3 and len(CMDS) <= 9,
                  "200 pings in a burst: counted, in %d INCRBY (%d Upstash commands), not one per ping"
                  % (CMDS.count("INCRBY"), len(CMDS))))

# --- the cap -----------------------------------------------------------------------------
codes = set()
for _ in range(301):
    codes.add(post("/api/count", b"globe_image", SAME)[0])
usecount.drain(5)
results.append(ok(mget(k_img) == "500" and codes == {204} and usecount.record("globe_image") is False,
                  "the daily cap protects the shared Upstash; nothing under it is dropped; the ping is still 204 "
                  "(%r %s)" % (mget(k_img), codes)))
results.append(ok(usecount.record("globe_open") is True, "the cap is per event"))
usecount.drain(2)

# --- a key that expires between SET NX and INCRBY gets its TTL back -----------------------
mock_upstash.DB.pop(k_open, None)
real_redis2 = accounts._redis


def expiring_redis(*cmd):
    r = real_redis2(*cmd)
    if str(cmd[0]).upper() == "SET":
        mock_upstash.DB.pop(cmd[1], None)            # expired right after the SET
    return r


accounts._redis = expiring_redis
usecount.record("globe_open")
usecount.drain(2)
accounts._redis = real_redis2
results.append(ok(mget(k_open) == "1" and mttl(k_open) is not None and mttl(k_open) > 399 * 86400,
                  "a key gone between SET NX and INCRBY still expires (EXPIRE when the total equals the delta) %r"
                  % mttl(k_open)))

# --- the report, from Upstash --------------------------------------------------------------
usecount._memo_clear()
CMDS.clear()
st, h, raw = get("/api/count")
d = json.loads(raw)
days = d.get("days") or []
results.append(ok(st == 200 and h.get("Cache-Control") == "no-store" and h.get("X-Robots-Tag") == "noindex"
                  and h.get("Content-Type", "").startswith("application/json") and d.get("stored") is True
                  and len(days) == 30 and days[0] == {"d": today, "globe_open": 1, "globe_image": 500}
                  and [x["d"] for x in days] == sorted([x["d"] for x in days], reverse=True)
                  and all(set(x) == {"d", "globe_open", "globe_image"} for x in days),
                  "the report: 30 days newest first, today's two numbers from Upstash, no-store, noindex %s" % days[:1]))
results.append(ok(CMDS == ["MGET"], "one MGET for the whole report %s" % CMDS))
for _ in range(20):
    get("/api/count")
results.append(ok(CMDS == ["MGET"], "read again and again within a minute: still that one MGET %s" % CMDS))
results.append(ok(not any(k in json.dumps(d).lower() for k in ("ip", "ua", "cookie", "addr", "agent")),
                  "no personal data in the report"))
st, h, raw_head = (lambda r: (r.status, dict(r.headers), r.read()))(
    urllib.request.urlopen(urllib.request.Request(BASE + "/api/count", method="HEAD"), timeout=10))
results.append(ok(st == 200 and raw_head == b"" and h.get("Cache-Control") == "no-store", "HEAD: the same, no body"))

# the report script, on a saved copy
fd, saved = tempfile.mkstemp(suffix=".json")
with os.fdopen(fd, "w") as f:
    f.write(raw.decode("utf-8"))
rep = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "dev", "globe_counts_report.py"), saved],
                     capture_output=True, text=True, timeout=30)
os.unlink(saved)
out = rep.stdout
rep_ok = bool(rep.returncode == 0 and today in out and re.search(r"Last 7 days:\s+1 globe opens?, 500 globe images?", out)
              and re.search(r"Last 30 days:\s+1 globe opens?, 500 globe images?", out) and "stored in Upstash" in out)
results.append(ok(rep_ok, "globe_counts_report.py prints the days and the 7- and 30-day totals"
                  + ("" if rep_ok else "\n%s%s" % (out[-600:], rep.stderr[-300:]))))

results.append(ok(d.get("cap") == 500 and "reached the daily cap of 500" in out and re.search(r"\b500\+", out),
                  "the report says the cap, and the report script marks a day that reached it"
                  + ("" if "reached the daily cap" in out else "\n%s" % out[-400:])))

# a burst of pings after a report was read: the flush puts them into the kept
# report in place, so the next read is up to date and costs no new MGET
CMDS.clear()
for _ in range(2):
    post("/api/count", b"globe_open", SAME)
usecount.drain(5)
st, h, raw2 = get("/api/count")
d3 = json.loads(raw2)
results.append(ok(st == 200 and (d3.get("days") or [{}])[0].get("globe_open") == 3 and mget(k_open) == "3"
                  and CMDS.count("MGET") == 0 and 1 <= CMDS.count("INCRBY") <= 2,
                  "pings flushed after a report: the kept report has them (3 opens), no new MGET %s %s"
                  % (CMDS, (d3.get("days") or [None])[0])))

# --- Upstash down --------------------------------------------------------------------------
mock.shutdown()
mock.server_close()
t = time.time()
st, _, _ = post("/api/count", b"globe_open", SAME)
dt = time.time() - t
results.append(ok(st == 204 and dt < 0.2, "Upstash down: the ping still answers at once (%.3fs)" % dt))
usecount.drain(15)
server.PUBLIC_MODE = True     # as FX_PUBLIC=1
st, _, _ = post("/api/count", b"globe_open", SAME)
usecount.drain(15)
results.append(ok(st == 204, "works on the public site, before the owner-only checks"))
usecount._memo_clear()
st, h, raw = get("/api/count")
d2 = json.loads(raw)
mine = usecount._mine()
results.append(ok(st == 200 and d2.get("stored") is False and len(d2.get("days") or []) == 30
                  and d2["days"][0]["d"] == today and d2["days"][0]["globe_image"] == 500
                  and d2["days"][0]["globe_open"] == mine.get(("globe_open", today)) >= 7,
                  "Upstash failing: the report is this process's own counts, stored false %s" % d2.get("days", [None])[0]))
server.PUBLIC_MODE = False

# --- nothing about the visitor ------------------------------------------------------------------
code = re.sub(r'""".*?"""|#[^\n]*', "", SRC, flags=re.S)
results.append(ok(not re.search(r"headers|client_address|cookie|Cookie|CF-Connecting|X-Forwarded|remote|user.agent|ip\b",
                                code, re.I)
                  and re.search(r"^def record\(event, now=None\):", SRC, re.M),
                  "usecount.py never sees the request: record(event, now) and nothing else"))
hc = re.search(r"    def _handle_count_post\(self\):.*?(?=\n    def )", SERVER_SRC, re.S)
hcs = hc.group(0) if hc else ""
results.append(ok(hcs and "usecount.record(" in hcs and not re.search(r"client_address|Cookie|_cookie|User-Agent|CF-|X-Forwarded", hcs),
                  "the handler reads no cookie, address or identifying header"))
dp = re.search(r"    def do_POST\(self\):.*?(?=\n    def )", SERVER_SRC, re.S)
dps = dp.group(0) if dp else ""
results.append(ok(dps and dps.index('"/api/count"') < dps.index("/api/auth/") < dps.index("self._authed()"),
                  "POST /api/count is routed first, before the account routes and the owner-only checks"))
results.append(ok(re.search(r"^  POST /api/count\s+\S", SERVER_SRC, re.M) and re.search(r"^  GET  /api/count\s+\S", SERVER_SRC, re.M),
                  "server.py's docstring lists both routes"))

# --- mock_upstash's INCRBY -----------------------------------------------------------------------
mock_upstash.DB.clear()
mock_upstash.DB["k"] = ("4", time.time() + 100)
h_ = mock_upstash.H.__new__(mock_upstash.H)
captured = {}


def run_cmd(cmd):
    raw_ = json.dumps(cmd).encode()
    h_.headers = {"Content-Length": str(len(raw_))}
    h_.rfile = io.BytesIO(raw_)
    h_.wfile = io.BytesIO()
    h_.send_response = lambda *a: None
    h_.send_header = lambda *a: None
    h_.end_headers = lambda: None
    h_.do_POST()
    return json.loads(h_.wfile.getvalue().decode())["result"]


r1 = run_cmd(["INCRBY", "k", "3"])
r2 = run_cmd(["INCRBY", "new", "5"])
results.append(ok(r1 == 7 and mock_upstash.DB["k"][0] == "7" and mock_upstash.DB["k"][1] is not None
                  and r2 == 5 and mock_upstash.DB["new"] == ("5", None),
                  "mock_upstash INCRBY adds, keeps a key's TTL, makes a missing key without one"))

httpd.shutdown()
passed = sum(1 for r_ in results if r_)
print("\n%d/%d passed" % (passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
