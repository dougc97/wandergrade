"""The guide's "What's in season" block (When to go), held from the
first paint (public/index.html #guideSeason, public/app.js renderGuideSeason,
fxtracker/guide_sizers.season, server.py {{GUIDE_SEASON}}, public/styles.css).
app.js runs under jsc (scripts/appjs_harness.js) on public/activities.json and
avoid-marks.json.

    /usr/bin/python3 scripts/test_season_standin.py

It was the second half of "Things to do in X"; it is about timing, so it sits
in When to go now (round 15, Doug's call he can overrule): under the weather
chart and the month table on a phone, at the foot of the right column, under
the stays (no stays: the fares), from 900px. What it holds the code to:
  * the served stand-in (guide_sizers.season) is the block renderGuideSeason
    draws, word for word and tag for tag, on all 190 guides, for every one
    of the 12 travel months (the server writes the month a first visit's
    page plans for, guide_lines.guide_month; a reader's ?vmn=, a month-bar
    click or a local date in another month draws another), less what can't
    change its size (the avoid-zone ⓘ's words; a div for its h3);
  * the block is as tall for any month (season_height_month_independent,
    the static half: a month changes only the tags' words, "in season" /
    "not in Mar", and the tags keep one width, nowrap, in every media
    range; the headless half measures it);
  * no seasonal list, no block: both empty (styles.css takes its room away);
  * renderGuide draws it with the things to do, a travel-month change
    (redrawGuideMonth) draws it again, and Canada's late answer
    (syncZoneMarks) reaches its markers too;
  * index.html: #guideSeason first in the right column's wrapper, after the
    fare column, and a phone still reads chart, month table, What's in
    season, fares (styles.css .gtail puts it first there); the homepage
    leaves it empty; a guide's page carries its stand-in for the server's
    month.
"""
import datetime, json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.pop("RENDER", None)
import socket  # noqa: E402
OUTSIDE = []
_connect = socket.socket.connect


def _local_only(self, addr):
    if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "localhost", "::1"):
        OUTSIDE.append(addr[0])
        raise OSError("test: no outside connections")
    return _connect(self, addr)


socket.socket.connect = _local_only
from fxtracker import guide_lines, guide_sizers  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
load = lambda *a: json.load(open(P(*a), encoding="utf-8"))
APP = open(P("public", "app.js"), encoding="utf-8").read()
CSS = open(P("public", "styles.css"), encoding="utf-8").read()
HTML = open(P("public", "index.html"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()
GUIDES = sorted(set(load("public", "slugs.json").values()))
ACTS = load("public", "activities.json")
TODAY = datetime.date.today()

# --- renderGuideSeason under jsc, every guide, every month -------------------------------
DRIVER = r"""
(() => {
  const F = JSON.parse(readFile(FIX_PATH));
  activities = F.acts; avoidMarks = F.marks;
  const out = { drawn: {}, now: null, none: null };
  let M = 1;
  travelMonth = () => M;
  for (const iso of F.guides) {
    out.drawn[iso] = [];
    for (M = 1; M <= 12; M++) { ccGuideIso = iso; renderGuideSeason(iso); out.drawn[iso].push($("guideSeason").innerHTML); }
  }
  out.now = curMonth();
  // a guide without a seasonal list (none has one today): nothing drawn
  activities.XX = { profile: ["Nature"], activities: ["A walk"] }; ccGuideIso = "XX";
  $("guideSeason").innerHTML = "<p>the last guide's</p>"; M = 3; renderGuideSeason("XX"); out.none = $("guideSeason").innerHTML;
  print(JSON.stringify(out));
})();
"""
with tempfile.TemporaryDirectory() as d:
    fp, sp = os.path.join(d, "fix.json"), os.path.join(d, "run.js")
    json.dump({"acts": ACTS, "marks": load("public", "avoid-marks.json"), "guides": GUIDES}, open(fp, "w"))
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n" + DRIVER.replace("FIX_PATH", json.dumps(fp)))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-500:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" in js:
    js = {"drawn": {}, "now": None}
results.append(ok(js.get("now") == TODAY.month, "jsc and this test agree on this month (%s, %s)" % (js.get("now"), TODAY.month)))


def layout(h):
    """Markup as far as its size goes: whitespace collapsed (none at a block's
    edges), the ⓘ's words and index dropped, an ⓘ live or stale alike, the h3
    as the stand-in's div."""
    h = re.sub(r"\s+", " ", h).strip()
    h = re.sub(r"\s*(</?(?:div|p|h3)\b[^>]*>)\s*", r"\1", h)
    h = re.sub(r"\s*(<span class=\"(?:what|months|inseason|offseason|seasdesc)\">)", r"\1", h)
    h = re.sub(r"(</span>)\s+(?=<span class=\"(?:months|inseason|offseason|seasdesc)\">)", r"\1", h)
    h = re.sub(r' (?:data-zm|data-tip|title|aria-hidden)="[^"]*"', "", h)
    h = h.replace('class="muted zonemark stale"', 'class="muted zonemark"')
    h = re.sub(r'<h3 class="acth3">(.*?)</h3>', r'<div class="acth3">\1</div>', h)
    return h


def unwrap(h):
    m = re.match(r'^<div class="gsizer" aria-hidden="true" data-nosnippet data-for="([^"]*)">(.*)</div>$', h, re.S)
    return (m.group(1), m.group(2)) if m else (None, "")


SZ = {iso: [guide_sizers.season(iso, m, TODAY) for m in range(1, 13)] for iso in GUIDES}
seasonal = [iso for iso in GUIDES if (ACTS.get(iso) or {}).get("seasonal")]
bad = []
for iso in GUIDES:
    for m in range(1, 13):
        s, d = SZ[iso][m - 1], (js["drawn"].get(iso) or [""] * 12)[m - 1]
        if iso in seasonal:
            if unwrap(s)[0] != iso or layout(unwrap(s)[1]) != layout(d):
                bad.append((iso, m, layout(unwrap(s)[1])[:200], layout(d)[:200]))
        elif s != "" or d.strip() != "":
            bad.append((iso, m, s[:80], d[:80]))
results.append(ok(len(js["drawn"]) == len(GUIDES) and not bad,
                  "the stand-in is the drawn block on all %d guides (%d with a seasonal list) for every travel month, "
                  "less what sizes nothing %s" % (len(GUIDES), len(seasonal), bad[:1])))
guide_sizers._json("activities.json")["XX"] = {"profile": ["Nature"], "activities": ["A walk"]}
results.append(ok(all(SZ[i][m] == "" and not (js["drawn"].get(i) or ["x"])[m].strip() for i in GUIDES if i not in seasonal for m in range(12))
                  and guide_sizers.season("XX", 3, TODAY) == "" and js.get("none") == "",
                  "no seasonal list: no stand-in and an empty block (%d of the guides; a made-up one) %r"
                  % (len(GUIDES) - len(seasonal), js.get("none"))))
del guide_sizers._json("activities.json")["XX"]
jp = js["drawn"].get("JP") or [""] * 12
m_now = TODAY.month
other = m_now % 12 + 1
results.append(ok(("What's in season now" in jp[m_now - 1] and "What's in season in %s" % guide_sizers.MON_FULL[other - 1] in jp[other - 1]
                   and "What's in season now" in SZ["JP"][m_now - 1] and "<h3" not in "".join(SZ["JP"]) and '<h3 class="acth3">' in jp[0]),
                  "the heading says \"now\" for this month and names another; the stand-in has a div for it, no h3 in "
                  "the served outline"))
tags = lambda h: re.findall(r'<span class="(inseason|offseason)">([^<]*)</span>', h)
results.append(ok(all(len(tags(jp[m])) == len(ACTS["JP"]["seasonal"]) for m in range(12))
                  and any(t == ("offseason", "not in Mar") for t in tags(jp[2]))
                  and any(t[1] == "in season" for m in range(12) for t in tags(jp[m])),
                  "every row has its tag every month: \"in season\" or \"not in <month>\" (never \"off season\")"))
et = layout(unwrap(SZ["ET"][0])[1])
n_et = sum(1 for e in load("public", "avoid-marks.json")["countries"]["ET"] if e["s"] == "seasonal")
results.append(ok(n_et >= 1 and et.count('<span class="muted zonemark">&nbsp;ⓘ</span>') == n_et
                  and layout(js["drawn"]["ET"][0]).count('<span class="muted zonemark">&nbsp;ⓘ</span>') == n_et,
                  "Ethiopia's marked season row keeps its ⓘ, drawn and as the stand-in's unseen room (%d)" % n_et))

# --- one height for every month: the tags' width ------------------------------------------
CSS_NC = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
tag = re.findall(r"(?:^|\n)\s*\.seasrow :is\(\.inseason, \.offseason\) \{([^}]*)\}", CSS_NC)
props = dict(re.findall(r"([\w-]+)\s*:\s*([^;]+);", tag[0])) if len(tag) == 1 else {}
other_rules = re.findall(r"\.seasrow[^{]*\.(?:inseason|offseason)[^{]*\{[^}]*\b(?:width|padding|font-size)\b", CSS_NC)
results.append(ok(re.fullmatch(r"\d+px", props.get("width", "")) and props.get("white-space") == "nowrap"
                  and props.get("flex") == "none" and props.get("box-sizing") == "border-box"
                  and props.get("text-align") == "center" and len(other_rules) == 1,
                  "season_height_month_independent (static): the tag is one fixed width, nowrap, centred, in every "
                  "media range (%s)" % props))

# --- where it is drawn ------------------------------------------------------------------------
rg = re.search(r"^function renderGuide\(iso\) \{.*?^\}", APP, re.M | re.S)
rg = rg.group(0) if rg else ""
rgm = re.search(r"^function redrawGuideMonth\(iso\) \{.*?^\}", APP, re.M | re.S)
szm = re.search(r"^function syncZoneMarks\(iso\) \{.*?^\}", APP, re.M | re.S)
ra = re.search(r"^function renderActivity\(iso\) \{.*?^\}", APP, re.M | re.S)
results.append(ok("renderGuideSeason(iso);" in rg and rg.index("renderGuideSeason(iso);") > rg.index("renderActivity(iso)")
                  and rgm and "renderGuideSeason(iso)" in rgm.group(0)
                  and szm and "#guideSeason" in szm.group(0)
                  and ra and "seasonal" not in ra.group(0) and "seasrow" not in ra.group(0),
                  "renderGuide draws it with the things to do, a month change draws it again, Canada's late answer "
                  "reaches its markers; renderActivity draws none of it"))
results.append(ok(".actgrid" not in CSS and "actgrid" not in APP,
                  "the things-to-do / in-season two-up layout (.actgrid) is gone with it"))

# --- index.html and the server ------------------------------------------------------------------
# A phone reads it after the month table and before the fares; from 900px it
# ends the right column, under the stays (Doug, 2026-11-28; round 25 took the
# fares to the left column): it is the first child of the right column's
# wrapper (.gcol, no box below 900px), which follows the fare column in .gtail,
# a flex column below 900px that puts it first (order: -1).
results.append(ok(re.search(r"\{\{GUIDE_MONTHS\}\}\n\s*<div class=\"gtail\">\n.*?</div>\n\s*<div class=\"gcol\">\n(?:\s*<!--.*?-->\n)?"
                            r"\s*<div id=\"guideSeason\" class=\"guideseason\">\{\{GUIDE_SEASON\}\}</div>\n", HTML, re.S)
                  is not None and HTML.count("{{GUIDE_SEASON}}") == 1
                  and "  .gtail #guideSeason { order: -1; }" in "".join(re.findall(r"@media \(max-width: 899\.98px\) \{\n((?:  [^\n]*\n)+)\}", CSS)),
                  "index.html: #guideSeason first in the right column's wrapper, after the fare column, holding its own; "
                  "below 900px it comes first in .gtail"))
import server  # noqa: E402
server._warm_watchouts = lambda iso: None
server._warm_popularity = lambda: None
server.flights.is_configured = lambda: False
server.watchouts.cached = lambda iso: {"iso": iso, "source": "Global Affairs Canada", "watchouts": [], "regional": []}
server._adv_cache["us"] = (time.time(), {"source_name": "U.S. State Department", "items": [
    {"iso": "TH", "level": "1", "summary": "Exercise normal precautions."}]})
gm = guide_lines.guide_month(datetime.datetime(*time.gmtime()[:3]).date())
sz_th = server._guide_sizers("TH", 1, False).get("GUIDE_SEASON")
results.append(ok(server._HTML_DEFAULTS.get("GUIDE_SEASON") == "" and sz_th == guide_sizers.season("TH", gm),
                  "the server writes Thailand's stand-in for the month a first visit plans for (%d); the token is "
                  "empty by default" % gm))
home = server._render_index(None).decode("utf-8")
page = server._render_index("TH").decode("utf-8")
mm = re.search(r'<div id="guideSeason" class="guideseason">(.*?)</div>\n', page, re.S)
results.append(ok('<div id="guideSeason" class="guideseason"></div>' in home and "{{GUIDE_SEASON}}" not in home + page
                  and mm is not None and mm.group(1) == sz_th
                  and page.index('id="guideSeason"') > page.index('id="when-to-go"') > page.index('id="bestDetail"')
                  and page.index('class="farecol') < page.index('id="guideSeason"') < page.index('class="staycol'),
                  "Thailand's page carries it after the chart, the month table and the fares, before the stays; the "
                  "homepage's is empty"))
# From 900px: at the foot of the right column, under the stays (styles.css
# .gcol order), its rows one column there as they were in the left column, which
# is as wide.
m900 = "".join(b for b in re.findall(r"@media \(min-width: 900px\) \{(.*?)\n\}", CSS, re.S) if ".guidegrid" in b)
results.append(ok(".gcol > .staycol { order: -1; }" in m900 and "#guideSeason { order" not in m900
                  and not re.search(r"#guideSeason\s*\{[^}]*grid-(?:row|column)", CSS)
                  and not re.search(r"\.seasrow[^{]*\{[^}]*grid", CSS),
                  "from 900px it ends the right column (the stays, then What's in season), placed by order, not on "
                  "the grid; its rows stay one column"))
results.append(ok(not OUTSIDE, "nothing tried to reach another host %s" % OUTSIDE))

print("%d/%d passed" % (sum(bool(r) for r in results), len(results)))
raise SystemExit(0 if all(results) else 1)
