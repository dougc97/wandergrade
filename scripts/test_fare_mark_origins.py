"""The guide's fares-by-month strip held for the reader's own From, not only
the default origin's (server.py _fare_strip_known / _fare_strip_others /
_FM_PICK, public/app.js servedFareMark).

    /usr/bin/python3 scripts/test_fare_mark_origins.py

The page holds the strip's room (data-fm, styles.css) where the server's
cached US fares say it will come. A British reader's strip comes from
Britain's fares, and on about a fifth of the guides they disagree with the
US ones: Croatia's strip came 2.9 s into a slow load and the stays and
things to do under it dropped 186px (CLS 0.20 at 390 for a reader scrolled
down), Sweden's held room was given back (0.16). The server now lists the
origins its caches know differ (data-fmy / data-fmn) and a script sets the
reader's before the first paint. What it holds the code to, on the repo's
recorded US fares (scripts/parity/fixture_*.json) and British fares
(scripts/parity/fixtures/GBP), never a fare host:
  * the default origin's mark is what it was, guide for guide;
  * an origin's answer is the one /api/flight-months gives its reader
    (3 of the next 12 months, as renderGuideFares counts), on every guide,
    and "not known" while its fares or a route's curve aren't cached;
  * the list names exactly the origins whose known answer differs, under
    data-fmy where the mark holds nothing and data-fmn where it holds; an
    origin with no cached fares, or a curve not cached, isn't listed;
  * the page carries the list and the script only where there is one (the
    page is otherwise what it was), the script sits right before the fare
    column, and the page memo re-renders when another origin's fares change;
  * the script (run under jsc) sets the room for the saved From, a shared
    ?vo= / ?fo= over it where the picker offers that From, and leaves the
    mark for an origin not listed, no saved From, or storage blocked;
  * app.js servedFareMark (run under jsc) reads the lists the same way, and
    renderGuide asks it for its own guide only, and not as that guide first
    draws: a From the geo seed brings after the first paint keeps the served
    room until the column settles, as before this branch (changed in that
    frame, it merged with the FX line's change into one bigger move); any
    other guide holds it as the page's strips block (fareStripKnown,
    test_fare_strips.py) says its reader's origin draws it.
The recorded curves are moved on to today's window from the one the guides
named here were picked in (REC_MONTH): read as recorded, the checks naming
Sweden failed from 2026-12-01 with nothing wrong in the code.
"""
import datetime, json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["TRAVELPAYOUTS_TOKEN"] = "dummy-never-sent"
for k in ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN", "RENDER"):
    os.environ.pop(k, None)
import socket  # noqa: E402
# Nothing here may leave this machine: any connection but to 127.0.0.1 is
# refused and noted (the last check says none was tried).
OUTSIDE = []
_connect = socket.socket.connect


def _local_only(self, addr):
    if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "localhost", "::1"):
        OUTSIDE.append(addr[0])
        raise OSError("test: no outside connections")
    return _connect(self, addr)


socket.socket.connect = _local_only
from fxtracker import flights, flightvalue, watchouts  # noqa: E402
flights.API = "http://127.0.0.1:9"   # refused at once: no fare host is ever reached
flights._cities = {}
watchouts.API = "http://127.0.0.1:9/cta-cap-{iso}.json"   # nor Canada's notes
import server  # noqa: E402
server._warm_watchouts = lambda iso: None   # the renders below would queue them
server._warm_popularity = lambda: None      # and the homepage's, World Bank arrivals

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
jl = lambda *p: json.load(open(os.path.join(ROOT, *p), encoding="utf-8"))
APP = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()
HTML = open(os.path.join(ROOT, "public", "index.html"), encoding="utf-8").read()
SLUGS = jl("public", "slugs.json")
GUIDES = sorted(set(SLUGS.values()))
SEED = {"US": (jl("scripts", "parity", "fixture_flights.json"), jl("scripts", "parity", "fixture_flight_value.json")),
        "GB": (jl("scripts", "parity", "fixtures", "GBP", "flights.json"),
               jl("scripts", "parity", "fixtures", "GBP", "flight_value.json"))}


# The month whose 12-month window the guides named below were picked in
# (2026-11-28): the recorded curves are moved as many months on as today is
# past it, so each guide's months stand where they stood in that window.
# Read as recorded, the window moved on under them: on 2026-12-01 Sweden's
# US curve (2026-11, 2026-12, 2027-08) lost its November, and with it the
# strip, and the checks naming Sweden failed with nothing wrong in the code.
REC_MONTH = 2026 * 12 + 10      # 2026-11, as year * 12 + month - 1
_t0 = datetime.date.today()
SHIFT = _t0.year * 12 + _t0.month - 1 - REC_MONTH


def moved(m):
    """A recorded month key moved SHIFT months on, and its last day (a fare
    departing on it: never flown before today, whatever day of the month)."""
    n = int(m[:4]) * 12 + int(m[5:7]) - 1 + SHIFT
    y, mo = divmod(n, 12)
    nxt = datetime.date(y + (mo + 1) // 12, (mo + 1) % 12 + 1, 1)
    return "%04d-%02d" % (y, mo + 1), (nxt - datetime.timedelta(days=1)).isoformat()


def seed(origins=("US", "GB")):
    """The origins' fares payloads and their route curves in the server's
    caches, as a warm server holds them (every city of every row cached,
    empty where the recording has no curve), the months moved on (moved)."""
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


def old_hint(iso):
    """_fare_strip_hint as it was before other origins (r10/ship 39aca9b)."""
    try:
        if not flights.is_configured():
            return False
        hit = server._flights_cache.get(flightvalue.DEFAULT_ORIGIN)
        rows = (hit[1].get("countries") or []) if hit else []
        row = next((r for r in rows if r.get("iso") == iso), None)
        if not row:
            return False
        m = flights.get_country_monthly(flightvalue.DEFAULT_ORIGIN, row, lookup=flights.monthly_cached)
        win = set(flightvalue.window_months())
        return bool(m) and sum(1 for k in (m.get("months") or {}) if k in win) >= 3
    except Exception:
        return False


def reader_sees(o, iso):
    """Whether renderGuideFares draws the strip for a reader from o: what
    /api/flight-months?origin=o&iso= answers (the handler's own path: the
    cached fares' row, the country's curve), counted as the browser counts
    it — the 12 months from this one, at least 3 with a fare."""
    payload = server._fares(o)
    # by the code's first two letters, as the handler reads ?iso= (England,
    # Scotland and Wales draw the UK's strip)
    row = next((r for r in payload.get("countries", []) if r.get("iso") == iso[:2]), None)
    data = flights.get_country_monthly(o, row) if row else flights.get_monthly(o, "")
    months = data.get("months") or {}
    t = datetime.date.today()
    keys = ["%04d-%02d" % (t.year + (t.month - 1 + i) // 12, (t.month - 1 + i) % 12 + 1) for i in range(12)]
    return sum(1 for k in keys if k in months) >= 3


# --- nothing cached: no mark, no list ---------------------------------------------------------
server._flights_cache.clear()
flights._monthly_cache.clear()
results.append(ok(all(server._fare_strip_known(o, "TH") is None for o in ("US", "GB"))
                  and server._fare_strip_others("TH", False) == "" and not server._fare_strip_hint("TH"),
                  "with no fares cached, no origin is known: no mark, no list"))

# --- the default origin's mark, and each origin's answer ------------------------------------
seed()
# England, Scotland and Wales (GB-ENG, GB-SCT, GB-WLS) draw the UK's strip and
# now hold it as the UK does (r15/guide-columns d592971); every other guide's
# mark is what it was.
NATIONS = [g for g in GUIDES if g.startswith("GB-")]
same = [g for g in GUIDES if g not in NATIONS and server._fare_strip_hint(g) == old_hint(g)]
results.append(ok(len(same) == len(GUIDES) - len(NATIONS) and sum(old_hint(g) for g in GUIDES) > 40,
                  "the default origin's mark (data-fm) is what it was on all %d other guides (%d hold the strip)"
                  % (len(same), sum(old_hint(g) for g in GUIDES))))
results.append(ok(len(NATIONS) == 3 and old_hint("GB") and all(server._fare_strip_hint(g) == old_hint("GB") for g in NATIONS),
                  "England, Scotland and Wales hold the strip as the UK does (%s)" % {g: server._fare_strip_hint(g) for g in NATIONS}))
known = {(o, g): server._fare_strip_known(o, g) for o in ("US", "GB") for g in GUIDES}
seen = {(o, g): reader_sees(o, g) for o in ("US", "GB") for g in GUIDES}
bad = [k for k in known if known[k] != seen[k]]
results.append(ok(not bad and None not in known.values(),
                  "each origin's known answer is the strip its reader gets from /api/flight-months, on every guide "
                  "for the US and Britain %s" % bad[:6]))
mark = {g: server._fare_strip_hint(g) for g in GUIDES}
dy = [g for g in GUIDES if not mark[g] and known[("GB", g)]]
dn = [g for g in GUIDES if mark[g] and not known[("GB", g)]]
results.append(ok(len(dy) >= 10 and len(dn) >= 10 and "HR" in dy and "SE" in dn and "GB" in dn,
                  "the recorded British fares disagree with the US mark on %d guides (%d draw it where the mark "
                  "holds nothing, Croatia among them; %d don't where it holds: Sweden, the UK)" % (len(dy) + len(dn), len(dy), len(dn))))

# --- the list -----------------------------------------------------------------------------
attrs = {g: server._fare_strip_others(g, mark[g]) for g in GUIDES}
want = {g: (' data-fmy=",GB,"' if g in dy else ' data-fmn=",GB,"' if g in dn else "") for g in GUIDES}
results.append(ok(attrs == want,
                  "the list names Britain exactly where its answer differs from the mark, under data-fmy or data-fmn "
                  "%s" % [(g, attrs[g], want[g]) for g in GUIDES if attrs[g] != want[g]][:4]))
# An origin cached with no row for the country (its fares have none): no strip, listed where the mark holds.
server._flights_cache["DE"] = (time.time(), {"configured": True, "origin": "DE", "currency": "usd", "countries": [], "by_country": {}})
de = {g: server._fare_strip_others(g, mark[g]) for g in GUIDES}
results.append(ok(all(de[g] == (' data-fmn=",DE,GB,"' if g in dn else ' data-fmn=",DE,"' if mark[g] else want[g]) for g in GUIDES),
                  "an origin whose cached fares have no row for the country is no strip: listed (in order) wherever "
                  "the mark holds %s" % [(g, de[g]) for g in GUIDES if mark[g]][:3]))
del server._flights_cache["DE"]
# A route curve not cached yet: not known, so not listed (the reader keeps the mark).
row = next(r for r in server._flights_cache["GB"][1]["countries"] if r["iso"] == "HR")
gone = {}
for city in flights.country_cities(row):
    k = (flights.ORIGIN_HUBS["GB"][0], city, "usd")
    gone[k] = flights._monthly_cache.pop(k)
results.append(ok(server._fare_strip_known("GB", "HR") is None and server._fare_strip_others("HR", mark["HR"]) == "",
                  "a route curve not cached yet: Britain's answer for Croatia isn't known, and it isn't listed"))
flights._monthly_cache.update(gone)
# Britain's fares not cached (nobody from there lately): not listed anywhere.
gb = server._flights_cache.pop("GB")
results.append(ok(all(server._fare_strip_others(g, mark[g]) == "" for g in GUIDES),
                  "an origin whose fares aren't cached is listed nowhere: its reader keeps the mark"))

# --- the page -----------------------------------------------------------------------------
plain = {g: server._render_index(g).decode("utf-8") for g in ("HR", "SE", "JP")}
server._flights_cache["GB"] = gb
page = {g: server._render_index(g).decode("utf-8") for g in ("HR", "SE", "JP")}
tag = lambda h: re.search(r'<section class="tab" id="tab-guide"[^>]*>', h).group(0)
script = server._fm_pick()
results.append(ok(all("data-fmy" not in h and "data-fmn" not in h and "{{FM_PICK}}" not in h
                      and "data-fmy\")" not in h for h in plain.values()),
                  "with no other origin known the guide carries no list and no script (the page is what it was)"))
results.append(ok('data-fmy=",GB,"' in tag(page["HR"]) and 'data-fm="1"' not in tag(page["HR"])
                  and 'data-fm="1" data-fmn=",GB,"' in tag(page["SE"]) and "data-fmn" not in tag(page["JP"])
                  and "data-fmy" not in tag(page["JP"]),
                  "Croatia's page lists Britain as drawing it, Sweden's as not, Japan's lists nobody: %s / %s / %s"
                  % (tag(page["HR"])[30:], tag(page["SE"])[30:], tag(page["JP"])[30:])))
# Every page also carries the cached origins' strips (6 at most) for the guides opened
# in-app (server.py _fare_strips, test_fare_strips.py): Britain's joins it.
FS = re.compile(r'<script type="application/json" id="fareStrips">[^<]*</script>')
results.append(ok(page["HR"].count(script) == 1 and (script + '<div class="farecol loading">') in page["HR"]
                  and page["SE"].count(script) == 1 and script not in page["JP"]
                  and FS.sub("", page["JP"]) == FS.sub("", plain["JP"]) and '"GB":' in FS.search(page["JP"]).group(0)
                  and '"GB":' not in FS.search(plain["JP"]).group(0),
                  "the script comes once, right before the fare column, only on a page with a list; Japan's page "
                  "is byte for byte the page with no other origin cached but for Britain's line in the strips block"))
results.append(ok("{{FM_PICK}}<div class=\"farecol loading\">" in HTML and server._HTML_DEFAULTS.get("FM_PICK") == ""
                  and "{{FM_PICK}}" not in server._render_index(None).decode("utf-8"),
                  "index.html has the token right before the fare column; the homepage leaves it empty"))
o1, _v1 = server._page_inputs("HR")
server._flights_cache["GB"] = (gb[0], json.loads(json.dumps(gb[1])))
o2, _v2 = server._page_inputs("HR")
results.append(ok(len(o1) == len(o2) and sum(a is not b for a, b in zip(o1, o2)) == 1,
                  "the page memo re-renders a guide when another origin's fares are replaced (one input changed)"))

# --- the script before the first paint (jsc) ------------------------------------------------
PICK = re.search(r"<script>\(function\(\)\{(.*)\}\)\(\);</script>$", script, re.S).group(1)
PICKER = r"""
var CASES = JSON.parse(read(CASES_PATH)), res = {};
CASES.forEach(function (c) {
  var at = { "data-fmy": c.y, "data-fmn": c.n }; if (c.fm) at["data-fm"] = "1";
  var g = { getAttribute: function (k) { return k in at && at[k] != null ? at[k] : null; },
            setAttribute: function (k, v) { at[k] = String(v); }, removeAttribute: function (k) { delete at[k]; } };
  var document = { getElementById: function (id) { return id === "tab-guide" ? g : null; } };
  var location = { search: c.q };
  var localStorage = { getItem: function (k) { if (c.boom) throw new Error("blocked"); return k === "fx_origin" ? c.o : null; } };
  var URLSearchParams = function (s) { var o = {}; s.replace(/^\?/, "").split("&").forEach(function (kv) {
    var i = kv.indexOf("="); if (i > 0) o[kv.slice(0, i)] = kv.slice(i + 1); }); this.get = function (k) { return k in o ? o[k] : null; }; };
  (function () { BODY })();
  res[c.name] = "data-fm" in at;
});
print(JSON.stringify(res));
"""
CASES = [  # y: data-fmy (the mark holds nothing), n: data-fmn (it holds), fm: the served mark
    {"name": "y-saved", "y": ",GB,IE,", "o": "GB", "q": ""},
    {"name": "y-other", "y": ",GB,IE,", "o": "DE", "q": ""},
    {"name": "y-none", "y": ",GB,", "o": None, "q": ""},
    {"name": "y-us", "y": ",GB,", "o": "US", "q": ""},
    {"name": "n-saved", "n": ",DE,GB,", "fm": 1, "o": "GB", "q": ""},
    {"name": "n-other", "n": ",DE,GB,", "fm": 1, "o": "AU", "q": ""},
    {"name": "n-vo", "n": ",GB,", "fm": 1, "o": "AU", "q": "?vo=GB"},
    {"name": "n-fo", "n": ",GB,", "fm": 1, "o": None, "q": "?tab=guide&fo=GB"},
    {"name": "n-vo-over", "n": ",GB,", "fm": 1, "o": "GB", "q": "?vo=AU"},
    {"name": "n-vozz", "n": ",GB,", "fm": 1, "o": "GB", "q": "?vo=ZZ"},
    {"name": "n-vobad", "n": ",GB,", "fm": 1, "o": "GB", "q": "?vo=GB,DE"},
    {"name": "y-vo", "y": ",GB,", "o": "DE", "q": "?vo=GB"},
    {"name": "n-boom", "n": ",GB,", "fm": 1, "o": "GB", "q": "", "boom": 1},
    {"name": "y-boom", "y": ",GB,", "o": "GB", "q": "", "boom": 1},
    {"name": "y-partial", "y": ",GBX,", "o": "GB", "q": ""},
]
WANT = {"y-saved": True, "y-other": False, "y-none": False, "y-us": False, "n-saved": False, "n-other": True,
        "n-vo": False, "n-fo": False, "n-vo-over": True, "n-vozz": False, "n-vobad": False, "y-vo": True,
        "n-boom": True, "y-boom": False, "y-partial": False}
with tempfile.TemporaryDirectory() as d:
    cp, sp = os.path.join(d, "cases.json"), os.path.join(d, "pick.js")
    json.dump(CASES, open(cp, "w"))
    open(sp, "w", encoding="utf-8").write(PICKER.replace("CASES_PATH", json.dumps(cp)).replace("BODY", PICK))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=30)
try:
    got = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    got = {"error": (r.stderr or r.stdout)[-400:]}
results.append(ok(got == WANT,
                  "before the first paint the room follows the saved From where the page lists it (held for a "
                  "British reader on Croatia, let go on Sweden), a shared ?vo= / ?fo= over it where the picker "
                  "offers it (?vo=ZZ and a malformed one fall back to the saved From), and the mark stays for an "
                  "origin not listed, no saved From, or storage blocked %s"
                  % ("" if got == WANT else {k: v for k, v in got.items() if WANT.get(k) != v} if "error" not in got else got)))
FROMS = re.search(r'"(,[A-Z,]+,)"\.indexOf', PICK)
results.append(ok(FROMS is not None and FROMS.group(1) == "," + ",".join(sorted(flights.ORIGIN_HUBS)) + ",",
                  "the script follows a link's From exactly when the picker offers it (all %d ORIGIN_HUBS), as the "
                  "visa line's does" % len(flights.ORIGIN_HUBS)))

# --- app.js servedFareMark (jsc) and where renderGuide asks it --------------------------------
fn = re.search(r"\nfunction servedFareMark\(gtab, o\) \{.*?\n\}\n", APP, re.S)
JS = (fn.group(0) if fn else "") + r"""
var g = function (a) { return { getAttribute: function (k) { return k in a ? a[k] : null; } }; };
print(JSON.stringify([
  servedFareMark(g({ "data-fmy": ",GB,IE," }), "GB"), servedFareMark(g({ "data-fmy": ",GB,IE," }), "DE"),
  servedFareMark(g({ "data-fmn": ",GB," }), "GB"), servedFareMark(g({ "data-fmn": ",GB," }), "US"),
  servedFareMark(g({ "data-fmn": ",GB," }), "G"), servedFareMark(g({ "data-fm": "1" }), "GB"), servedFareMark(g({}), "GB")]));
"""
with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "m.js")
    open(sp, "w", encoding="utf-8").write(JS)
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=30)
try:
    m = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    m = {"error": (r.stderr or r.stdout)[-300:]}
results.append(ok(m == [True, False, False, True, True, None, None],
                  "servedFareMark: a listed origin draws it under data-fmy and doesn't under data-fmn, any other "
                  "reads the mark's way, and with no list it answers null (the mark stands) %s" % m))
results.append(ok(re.search(r"iso === window\.__WGGC__ \? \(ssr \? null : servedFareMark\(gtab, o\) \?\? fareStripKnown\(o, iso\)\)\n"
                            r"\s+: fareStripKnown\(o, iso\) === true;", APP) is not None
                  and APP.count("servedFareMark(") == 2,
                  "renderGuide asks servedFareMark for its own guide only (another guide holds what the server's "
                  "strips block says its reader's origin draws: fareStripKnown), and nowhere else"))

# --- renderGuide's mark, run under jsc: not as the page's guide first draws ---------------------
blk = re.search(r"\n(    const o = originIso\(\);\n    const fvC = flightValue .*?\n)(?=    // The FX line likewise)", APP, re.S)
fsk = re.search(r"\nlet _fareStrips;\nfunction fareStripKnown\(o, iso\) \{.*?\n\}\n", APP, re.S)
JS2 = (fn.group(0) if fn else "") + (fsk.group(0) if fsk else "") + r"""
var window = { __WGGC__: "GB" }, flightValue = null, origin = "GB", strips = null;
var $ = function (id) { return id === "fareStrips" && strips != null ? { textContent: strips } : null; };
var originIso = function () { return origin; };
var mk = function (a) { return { getAttribute: function (k) { return k in a ? a[k] : null; },
  hasAttribute: function (k) { return k in a; }, setAttribute: function (k, v) { a[k] = String(v); },
  removeAttribute: function (k) { delete a[k]; } }; };
var run = function (iso, attrs, opt) {
  opt = opt || {}; var gtab = mk(attrs), ssr = opt.later ? null : {};
  flightValue = opt.fv || null; origin = opt.o || "GB"; strips = opt.fs || null; _fareStrips = undefined;
  (function () { BLOCK })();
  return gtab.hasAttribute("data-fm");
};
// The strips block (server.py _fare_strips): Britain draws Croatia's and
// Japan's strip, not Sweden's, Panama's (its curve not cached yet: no hold)
// or its own; Germany isn't in it (not known).
var FS = JSON.stringify({ GB: "HRJP", US: "GBJP" });
print(JSON.stringify({
  firstLate: run("GB", { "data-fm": "1", "data-fmn": ",GB," }),
  firstSaved: run("GB", { "data-fmn": ",GB," }),
  firstFs: run("GB", { "data-fm": "1" }, { fs: FS }),
  laterGone: run("GB", { "data-fm": "1", "data-fmn": ",GB," }, { later: 1 }),
  laterCome: run("GB", { "data-fmy": ",GB," }, { later: 1 }),
  laterUS: run("GB", { "data-fm": "1", "data-fmn": ",GB," }, { later: 1, o: "US" }),
  laterNoList: run("GB", { "data-fm": "1" }, { later: 1 }),
  laterNoListFsNo: run("GB", { "data-fm": "1" }, { later: 1, fs: FS }),
  laterNoListFsYes: run("GB", {}, { later: 1, o: "US", fs: FS }),
  laterNoListFsUnknown: run("GB", { "data-fm": "1" }, { later: 1, o: "DE", fs: FS }),
  other: run("SE", { "data-fm": "1", "data-fmn": ",GB," }),
  otherFsYes: run("HR", {}, { fs: FS }),
  otherFsNo: run("SE", { "data-fm": "1" }, { fs: FS }),
  otherFsUnknown: run("PA", { "data-fm": "1" }, { fs: FS }),
  otherFsOrigin: run("HR", { "data-fm": "1" }, { o: "US", fs: FS }),
  otherFsNoOrigin: run("JP", { "data-fm": "1" }, { o: "DE", fs: FS }),
  otherFsBad: run("JP", { "data-fm": "1" }, { fs: "{" }),
  fvIn: run("GB", { "data-fmn": ",GB," }, { fv: { origin: "GB", countries: { GB: { n_curve: 5 } } } }),
  fvOverFs: run("HR", {}, { fs: FS, fv: { origin: "GB", countries: { HR: { n_curve: 2 } } } }),
  fvPendingFs: run("HR", {}, { fs: FS, fv: { origin: "GB", countries: { HR: { pending: true } } } })
}));
"""
with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "r.js")
    open(sp, "w", encoding="utf-8").write(JS2.replace("BLOCK", blk.group(1) if blk else "throw new Error('no block')"))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=30)
try:
    rg = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    rg = {"error": (r.stderr or r.stdout)[-300:]}
RG = {"firstLate": True, "firstSaved": False, "firstFs": True, "laterGone": False, "laterCome": True, "laterUS": True,
      "laterNoList": True, "laterNoListFsNo": False, "laterNoListFsYes": True, "laterNoListFsUnknown": True,
      "other": False, "otherFsYes": True, "otherFsNo": False, "otherFsUnknown": False, "otherFsOrigin": False,
      "otherFsNoOrigin": False, "otherFsBad": False, "fvIn": True, "fvOverFs": False, "fvPendingFs": True}
results.append(ok(rg == RG,
                  "renderGuide: as the page's guide first draws, a From the geo seed brought after the first paint "
                  "keeps the served room (the column settles it, as before), and a saved From keeps what the "
                  "first-paint script set, the strips block or not; drawn again later, the listed origins get theirs "
                  "(gone for a Briton under data-fmn, there under data-fmy), a US reader keeps the mark, and with no "
                  "list the strips block decides where it knows the origin's answer (the mark stands where it "
                  "doesn't); another guide holds the room exactly where the block says the reader's origin draws "
                  "it (none where it doesn't, isn't known, the origin isn't in it, or there is no block); the "
                  "Flights data, once in, decides, pending countries aside %s" % ("" if rg == RG else rg)))

# --- England, Scotland and Wales are served the UK's strip ----------------------------------------
# Their room is held by the UK's row (_fare_strip_known, by the code's first two
# letters, as /api/flight-months answers them); the strip itself is served from
# that row too (_guide_lines), as the UK's is. Served empty into a held room, a
# reader with no curve of their own (a first visit located in Britain) had the
# room given back as the fare column settled, where a served strip stays on
# screen for them (renderGuideFares): England at 390, scrolled to the stays,
# CLS 0.154 against main's 0.060, the stays 200px up.
seed()
_fx, _hw, _adv = server._fx_inputs, server.flightvalue.has_warmed, server._adv_cache.get("us")
server._fx_inputs = lambda: (jl("scripts", "parity", "fixture_rates.json"), jl("public", "ppp.json"))
server.flightvalue.has_warmed = lambda o: True
server._adv_cache["us"] = (time.time(), jl("scripts", "parity", "fixture_advisories.json"))
try:
    GL = ("GB", "GB-ENG", "GB-SCT", "GB-WLS", "HR", "SE", "JP")
    lines = {g: server._guide_lines(g) for g in GL}
    hints = {g: server._fare_strip_hint(g) for g in GL}
finally:
    server._fx_inputs, server.flightvalue.has_warmed = _fx, _hw
    if _adv is None:
        server._adv_cache.pop("us", None)
    else:
        server._adv_cache["us"] = _adv
served = {g: bool(v.get("GUIDE_FARES")) and v.get("FARES_HIDDEN") == "" for g, v in lines.items()}
# The UK's fares month by month (the bars' colours and heights are the curve's
# own for them: the Flights tab's typical range is the UK's, keyed "GB", and
# app.js reads it by the guide's code as the server does).
fares_of = lambda h: re.findall(r'<span class="mfull">([^<]*)</span>', h or "")
results.append(ok(served == hints and hints["GB-ENG"] is True and len(fares_of(lines["GB"].get("GUIDE_FARES"))) >= 3
                  and all(fares_of(lines[g].get("GUIDE_FARES")) == fares_of(lines["GB"].get("GUIDE_FARES")) for g in GL[1:4])
                  and "United States → England · round-trip" in lines["GB-ENG"].get("GUIDE_FARES", ""),
                  "a guide whose strip's room is held is served the strip: England, Scotland and Wales the UK's fares "
                  "under their own name, as /api/flight-months draws them (%s; held %s)" % (served, hints)))

results.append(ok(not OUTSIDE, "nothing tried to reach another host %s" % sorted(set(OUTSIDE))))

print("%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
