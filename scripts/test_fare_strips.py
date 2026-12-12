"""Every guide's fares-by-month strip for every origin the server has fares
for, in every page, for a guide opened in-app (server.py _fare_strips,
public/app.js fareStripKnown and renderGuide).

    /usr/bin/python3 scripts/test_fare_strips.py

A guide opened from inside the site (Top Picks, search, the map) has no
server stand-ins and no data-fm of its own: its fare column held the
strip's room only once the Flights data for the reader's origin was in.
Where the fares answered after the "Your USD" line had drawn, the strip's
room opened over the line and took it, and all under it, 181px down (Japan
at 1280, fares 4 s late, a reader at the chart: CLS 0.064-0.070 on main;
Thailand at 1000 moved the grid's foot too). Every page now carries what
the server's caches know: per cached origin, the guides whose strip will
draw, and those not known yet. What it holds the code to, on the repo's
recorded US and British fares (scripts/parity), never a fare host:
  * no fares on the server, or none cached: no block (the page is as it was);
  * for every guide (England, Scotland and Wales by the UK's code) and both
    origins, the block's answer, read in Python and by app.js's own
    fareStripKnown under jsc, is _fare_strip_known's: true, false, or not
    known (a route's curve not cached), and an origin not cached is not in
    it (not known: nothing held, as before);
  * it is memoized on the fares and curves it reads, and rebuilt when an
    origin's fares are replaced, a curve is written, or the day moves on;
  * the homepage and every guide carry it right before app.js (and before
    a guide's shell strings), its bytes only [A-Z?] codes in JSON, and the
    page memo renders a page again when it changes, the homepage included
    (it reads no other origin's fares);
  * a server error building it leaves it out (the page is never lost);
  * the strip's held room is the strip's own height: app.js fareStripHold
    lays its heading out unseen (the route line the strip draws), over the
    bars' and link line's fixed boxes (a long route line wrapped and the
    strip came in 20px taller than the fixed 167px hold).
Its size is printed: the price in bytes of every page.
"""
import datetime, gzip, json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["TRAVELPAYOUTS_TOKEN"] = "dummy-never-sent"
for k in ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "RENDER"):
    os.environ.pop(k, None)
import socket  # noqa: E402
# Nothing here may leave this machine (the last check says none was tried).
OUTSIDE = []
_connect = socket.socket.connect


def _local_only(self, addr):
    if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "localhost", "::1"):
        OUTSIDE.append(addr[0])
        raise OSError("test: no outside connections")
    return _connect(self, addr)


socket.socket.connect = _local_only
from fxtracker import flights, flightvalue, render_guide, watchouts  # noqa: E402
flights.API = "http://127.0.0.1:9"   # refused at once: no fare host is ever reached
flights._cities = {}
watchouts.API = "http://127.0.0.1:9/cta-cap-{iso}.json"
import server  # noqa: E402
server._warm_watchouts = lambda iso: None
server._warm_popularity = lambda: None

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
jl = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))
APP = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()
SEED = {"US": (jl("scripts", "parity", "fixture_flights.json"), jl("scripts", "parity", "fixture_flight_value.json")),
        "GB": (jl("scripts", "parity", "fixtures", "GBP", "flights.json"),
               jl("scripts", "parity", "fixtures", "GBP", "flight_value.json"))}
GUIDES = sorted(iso for _s, iso in render_guide.all_slugs())
KEYS = sorted({g[:2] for g in GUIDES})
# The recorded curves moved on to today's window from November 2026's, as
# test_fare_mark_origins.py does, so the guides named below draw as they did.
REC_MONTH = 2026 * 12 + 10
_t0 = datetime.date.today()
SHIFT = _t0.year * 12 + _t0.month - 1 - REC_MONTH


def moved(m):
    n = int(m[:4]) * 12 + int(m[5:7]) - 1 + SHIFT
    y, mo = divmod(n, 12)
    nxt = datetime.date(y + (mo + 1) // 12, (mo + 1) % 12 + 1, 1)
    return "%04d-%02d" % (y, mo + 1), (nxt - datetime.timedelta(days=1)).isoformat()


def seed(origins=("US", "GB")):
    """The origins' fares and every route curve cached, as a warm server
    holds them (empty where the recording has no curve)."""
    now = time.time()
    for o in origins:
        fares, fv = SEED[o]
        hub = flights.ORIGIN_HUBS[o][0]
        per_city = {}
        for c in fv["countries"].values():
            for m, (price, city) in (c.get("curve") or {}).items():
                k, last = moved(m)
                per_city.setdefault(city, {})[k] = {"price": price, "stops": 0, "departure_at": last + "T10:00:00Z"}
        for row in fares["countries"]:
            for city in flights.country_cities(row):
                flights._monthly_cache[(hub, city, "usd")] = (now, now, {
                    "configured": True, "origin": o, "hub": hub, "dest": city, "currency": "usd",
                    "months": dict(per_city.get(city, {}))}, False)
        server._flights_cache[o] = (now, json.loads(json.dumps(fares)))


BLOCK = re.compile(r'<script type="application/json" id="fareStrips">([^<]*)</script>')


def decode(block):
    """The block's JSON, read as app.js reads it: {origin: {key: True/False/None}}."""
    m = BLOCK.search(block)
    if not m:
        return None
    out = {}
    for o, s in json.loads(m.group(1)).items():
        y, _q, u = s.partition("?")
        ys, us = set(re.findall("[A-Z]{2}", y)), set(re.findall("[A-Z]{2}", u))
        out[o] = {k: (None if k in us else k in ys) for k in KEYS}
    return out


# --- nothing to say: no block ----------------------------------------------------------------
server._flights_cache.clear()
flights._monthly_cache.clear()
server._fs_memo[0] = None
results.append(ok(server._fare_strips() == "", "with no fares cached there is no block"))
seed()
_conf = flights.is_configured
flights.is_configured = lambda: False
server._fs_memo[0] = None
results.append(ok(server._fare_strips() == "", "a server with no fares (no token) has no block"))
flights.is_configured = _conf

# --- what it says --------------------------------------------------------------------------
server._fs_memo[0] = None
blk = server._fare_strips()
got = decode(blk)
want = {o: {k: server._fare_strip_known(o, k) for k in KEYS} for o in ("GB", "US")}
results.append(ok(got == want and None not in want["US"].values(),
                  "for every guide and both origins the block says what _fare_strip_known says (%d guide codes; "
                  "%d draw for the US, %d for Britain)" % (len(KEYS), sum(1 for v in want["US"].values() if v),
                                                          sum(1 for v in want["GB"].values() if v))))
results.append(ok(got["US"]["JP"] and not got["US"]["HR"] and got["GB"]["HR"] and not got["GB"]["SE"]
                  and got["US"]["GB"] and not got["GB"]["GB"],
                  "Japan draws for the US, Croatia for Britain and not the US, Sweden for neither, the UK for the "
                  "US and not from Britain itself"))
results.append(ok(all(got[o][g[:2]] == server._fare_strip_known(o, g) for o in ("US", "GB") for g in GUIDES if "-" in g),
                  "England, Scotland and Wales read the UK's line, as /api/flight-months answers them"))
raw = BLOCK.search(blk).group(1)
results.append(ok(re.fullmatch(r'\{("[A-Z]{2}":"[A-Z?]*",?)+\}', raw) is not None and blk.endswith("</script>\n  "),
                  "its bytes are origin codes and [A-Z?] lines in JSON, nothing that can close the script"))
print("        block: %d bytes, %d gzipped (US and Britain on the recorded fares)"
      % (len(blk.strip()), len(gzip.compress(blk.strip().encode(), 9))))

# A route curve not cached: that guide is not known for that origin.
row = next(r for r in server._flights_cache["GB"][1]["countries"] if r["iso"] == "HR")
gone = {}
for city in flights.country_cities(row):
    k = (flights.ORIGIN_HUBS["GB"][0], city, "usd")
    gone[k] = flights._monthly_cache.pop(k)
d2 = decode(server._fare_strips())
results.append(ok(d2["GB"]["HR"] is None and d2["US"]["HR"] is False
                  and '"GB":"' in server._fare_strips() and "?HR" in server._fare_strips(),
                  "a route curve not cached yet: Croatia isn't known for Britain (after the '?'), still known for the US"))
flights._monthly_cache.update(gone)
# An origin not cached: not in the block at all.
gb = server._flights_cache.pop("GB")
d3 = decode(server._fare_strips())
results.append(ok(set(d3) == {"US"}, "an origin whose fares aren't cached isn't in the block (its reader: nothing held)"))
server._flights_cache["GB"] = gb

# --- memoized on what it reads -------------------------------------------------------------------
calls = [0]
_known = server._fare_strip_known


def counted(o, iso):
    calls[0] += 1
    return _known(o, iso)


server._fare_strip_known = counted
server._fs_memo[0] = None
b1 = server._fare_strips()
n1 = calls[0]
b2 = server._fare_strips()
n2 = calls[0]
server._flights_cache["GB"] = (gb[0], json.loads(json.dumps(gb[1])))
server._fare_strips()
n3 = calls[0]
key = next(iter(flights._monthly_cache))
e = flights._monthly_cache[key]
flights._monthly_cache[key] = (e[0], e[1], dict(e[2], months={}), e[3])   # a curve written
server._fare_strips()
n4 = calls[0]
flights._monthly_cache[key] = e
_dt = server.datetime


class _Tomorrow(_dt):
    @classmethod
    def now(cls, tz=None):
        return _dt.now(tz) + datetime.timedelta(days=1)


server.datetime = _Tomorrow
server._fare_strips()
n5 = calls[0]
server.datetime = _dt
server._fare_strip_known = _known
results.append(ok(n1 == 2 * len(KEYS) and n2 == n1 and n3 == 2 * n1 and n4 == 3 * n1 and n5 == 4 * n1 and b1 == b2,
                  "built once per state of its inputs: again only when an origin's fares are replaced, a curve is "
                  "written, or the day changes (%d, %d, %d, %d, %d calls)" % (n1, n2, n3, n4, n5)))

# --- in the pages ----------------------------------------------------------------------------
server._fs_memo[0] = None
blk = server._fare_strips()
home = server._render_index(None).decode("utf-8")
jp = server._render_index("JP").decode("utf-8")
eng = server._render_index("GB-ENG").decode("utf-8")
results.append(ok(all(h.count(blk.strip()) == 1 and (blk + '<script src="/app.js') in h
                      and "{{FARE_STRIPS}}" not in h for h in (home,))
                  and all(h.count(blk.strip()) == 1 and h.index(blk.strip()) < h.index('<script src="/app.js')
                          and "{{FARE_STRIPS}}" not in h for h in (jp, eng)),
                  "the homepage and every guide carry it once, before app.js (a guide's shell strings may sit "
                  "between)"))
server._flights_cache.clear()
server._fs_memo[0] = None
bare = server._render_index(None).decode("utf-8")
results.append(ok("fareStrips" not in bare and "{{FARE_STRIPS}}" not in bare and '\n  <script src="/app.js' in bare,
                  "with nothing cached the page has no block and no token left"))
seed()
o1, v1 = server._page_inputs(None)
server._flights_cache["GB"] = (time.time(), {"configured": True, "origin": "GB", "currency": "usd", "countries": [], "by_country": {}})
o2, v2 = server._page_inputs(None)
results.append(ok(all(a is b for a, b in zip(o1, o2)) and len(o1) == len(o2) and v1 != v2,
                  "the page memo renders the homepage again when the block changes (Britain's fares replaced: "
                  "nothing else the homepage reads changed)"))
_known2 = server._fare_strip_known
server._fare_strip_known = lambda o, iso: 1 / 0
server._fs_memo[0] = None
broken = server._render_index(None).decode("utf-8")
server._fare_strip_known = _known2
results.append(ok("fareStrips" not in broken and "</html>" in broken,
                  "a fault building it leaves it out, and the page goes out"))

# --- app.js fareStripKnown (jsc) -------------------------------------------------------------------
seed()
server._fs_memo[0] = None
blk = server._fare_strips()
fn = re.search(r"\nlet _fareStrips;\nfunction fareStripKnown\(o, iso\) \{.*?\n\}\n", APP, re.S)
CASES = [(o, g) for o in ("US", "GB", "DE") for g in GUIDES]
JS = (fn.group(0) if fn else "") + r"""
var text = TEXT, $ = function (id) { return id === "fareStrips" && text != null ? { textContent: text } : null; };
var res = CASES.map(function (c) { return fareStripKnown(c[0], c[1]); });
_fareStrips = undefined; text = null; var none = fareStripKnown("US", "JP");
_fareStrips = undefined; text = "{oops"; var bad = fareStripKnown("US", "JP");
_fareStrips = undefined; text = JSON.stringify({ US: "JPTH?PA" });
var odd = [fareStripKnown("US", "PA"), fareStripKnown("US", "TH"), fareStripKnown("US", "HT"), fareStripKnown("US", "PTH"),
           fareStripKnown("US", ""), fareStripKnown("US", null), fareStripKnown("US", "GB-ENG")];
print(JSON.stringify({ res: res, none: none, bad: bad, odd: odd }));
"""
with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "f.js")
    open(sp, "w", encoding="utf-8").write(JS.replace("TEXT", json.dumps(BLOCK.search(blk).group(1)))
                                          .replace("CASES", json.dumps(CASES)))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=30)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-400:]}
py = [None if o == "DE" else server._fare_strip_known(o, g) for o, g in CASES]
results.append(ok(js.get("res") == py,
                  "app.js fareStripKnown reads the server's block as the server knows it, on all %d guides for "
                  "the US and Britain, and null for an origin not in it (Germany) %s"
                  % (len(GUIDES), "" if js.get("res") == py else [(c, a, b) for c, a, b in zip(CASES, js.get("res") or [], py) if a != b][:5] or js)))
results.append(ok(js.get("none") is None and js.get("bad") is None
                  and js.get("odd") == [None, True, False, False, None, None, False],
                  "no block or a malformed one is null (nothing held); a code after the '?' is null; codes are read "
                  "two letters at a time (HT is not in 'JPTH'); a blank or missing code is null %s" % {k: js.get(k) for k in ("none", "bad", "odd")}))

# --- the held room is the strip's own height (fareStripHold) ------------------------------------
# Held at a fixed 167px (186 on a phone), a strip whose route line wraps (the
# United Kingdom from the US in the half-width column at 1000) came in 20px
# taller under the drawn "Your USD" line. Its room now holds its heading laid
# out unseen: the same route line the strip draws (fareStripRoute), over the
# bars' and link line's fixed boxes; the fixed height stays the floor of the
# server's empty hidden strip only.
CSS = open(os.path.join(ROOT, "public", "styles.css"), encoding="utf-8").read()
fr = re.search(r"\nfunction fareStripRoute\(originName, iso, approx, cur\) \{.*?\n\}\n", APP, re.S)
fh = re.search(r"\nfunction fareStripHold\(iso\) \{.*?\n\}\n", APP, re.S)
JS = (fr.group(0) if fr else "") + (fh.group(0) if fh else "") + r"""
var esc = function (t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;"); };
var NAMES = { US: "United States", GB: "United Kingdom", "GB-ENG": "England", JP: "Japan" }, from = "US", rate = null;
var countryName = function (i) { return NAMES[i] || i; }, originIso = function () { return from; };
var flightFmt = function () { return rate ? { approx: "≈", cur: rate } : { approx: "", cur: "USD" }; };
var out = [fareStripHold("GB")]; from = "GB"; rate = "GBP"; out.push(fareStripHold("JP"), fareStripRoute("United Kingdom", "JP", "≈", "GBP"));
print(JSON.stringify(out));
"""
with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "h.js")
    open(sp, "w", encoding="utf-8").write(JS)
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=30)
try:
    hold = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    hold = [(r.stderr or r.stdout)[-300:]]
want_hold = ['<span class="fareshead">✈️ Fares by month<span class="legendinfo">ⓘ</span> <span class="muted">United States → '
             'United Kingdom · round-trip, USD</span></span><div class="bars farebars"></div><div class="faresearch"></div>',
             '<span class="fareshead">✈️ Fares by month<span class="legendinfo">ⓘ</span> <span class="muted">United Kingdom → '
             'Japan · round-trip, ≈GBP</span></span><div class="bars farebars"></div><div class="faresearch"></div>',
             "United Kingdom → Japan · round-trip, ≈GBP"]
results.append(ok(hold == want_hold,
                  "the held strip is its heading as the strip draws it (the reader's From, the display currency) over "
                  "empty bars and an empty link line %s" % ("" if hold == want_hold else hold)))
results.append(ok("' <span class=\"muted\">' + esc(fareStripRoute(originName, iso, approx, cur))" in APP
                  and APP.count("fareStripRoute(") == 3 and APP.count("fareStripHold(") == 2,
                  "the drawn strip's route line is the same function's (fareStripRoute), and renderGuideFares alone "
                  "writes the hold"))
hide = re.search(r"  if \(!keep\) \{\n    host\.hidden = true;\n.*?\n  \}\n  const fm = await ensureFareMonths\(iso\);", APP, re.S)
results.append(ok(hide is not None and 'fc.classList.contains("loading")' in hide.group(0)
                  and "setBlockHTML(host, fareStripHold(iso))" in hide.group(0) and 'host.dataset.hold = "1"' in hide.group(0)
                  and ".farecol.loading > #guideFares[hidden][data-hold] { min-height: 0; }" in CSS
                  and CSS.index("#guideFares[hidden][data-hold]") > CSS.index(".farecol.loading > #guideFares[hidden] { min-height: 186px; }"),
                  "a strip hidden while the fare column loads holds this guide's heading (data-hold), and its fixed "
                  "167/186px floor gives way to it"))

results.append(ok(not OUTSIDE, "nothing tried to reach another host %s" % sorted(set(OUTSIDE))))
print("%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
