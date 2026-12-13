"""A reader's own navigation while the page is still booting (public/app.js
init(), postApplyShared, bootMoved / bootDm / readerMoved), with app.js
itself run under jsc (scripts/appjs_harness.js), its data and drawing
stubbed so only the boot's own steps run, and /api/rates answering when the
test says.

    /usr/bin/python3 scripts/test_boot_nav.py

init() waits for the rates, PPP, climate and the map before it opens the
landing's tab, and the page answers clicks long before that: on "/" with the
rates 8 s late, a guide opened from a Top Picks postcard was torn down again
by init's activateTab("value"), and the address bar, gated until appReady,
was then replaced, so Back left the site (round 28). What it holds the code
to, each landing with and without a reader's move before the rates land:
  * no move: every landing opens what it opened before, in the same order,
    and the address bar is replaced once at appReady (no history entry);
  * "/", a guide opened (the postcard's Full guide ->, openGuideFor(iso,
    true)): the boot opens no Top Picks, the guide stays, its place is
    pushed once at appReady, and what was drawn before the rates is drawn
    again (ratesLanded); any open not made through bootOpen counts, a dev
    script's openGuideFor(iso) (late_cls.mjs) as well;
  * /guide/<slug>, the Top Picks tab: the boot doesn't open the guide, the
    page's title stays Top Picks', /?tab=value is pushed; the Travel Guide tab
    opened bare later builds the page's own guide, not Japan;
  * the boot's own open of a /guide/ page still on its way when the reader
    leaves: the guide's title doesn't land over the tab they went to;
  * ?tab=guide&gc=XX&ai=1, the Top Picks tab: neither the link's guide nor
    its AI panel opens, and no guide holds the panel's room;
  * ?tab=data&dm=advisory, a Data sub-view picked: the tab is still the
    boot's to show, on the reader's sub-view, and the address bar is
    replaced (a sub-view never pushes); left and back to Data, the link's
    sub-view (dataMode is the link's from the start);
  * a click on the tab already on show is no move: the boot runs as with none
    (on a /guide/ page it builds that page's guide, where it drew Japan);
  * the month a link names is state, not navigation: applied wherever the
    reader went.
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()

# Before app.js's top level runs (its function declarations already exist, so
# these assignments replace them): the landing's URL, the head script's
# html[data-tab]/[data-dm], data that answers at once (the rates when the test
# says), drawing that only records itself, and a history that moves location.
PRELUDE = r"""
var __calls = [], __hist = [], __ratesIn = null, __acts = [];
// The month select and the guide's country box as the page has them filled.
(function () {
  var vm = document.getElementById("valueMonth"), bc = document.getElementById("bestCountry");
  for (var m = 0; m <= 12; m++) vm.options.push({ value: String(m) });
  vm.value = "0";
  ["JP", "TH", "VN"].forEach(function (c) { bc.options.push({ value: c }); });
})();
(function () {
  var u = @@LANDING@@, i = u.indexOf("?");
  location.pathname = i < 0 ? u : u.slice(0, i); location.search = i < 0 ? "" : u.slice(i);
  location.href = location.origin + u;
  var t = /^\/guide\//.test(location.pathname) ? "guide" : (new URLSearchParams(location.search).get("tab") || "value");
  document.documentElement.setAttribute("data-tab", t);
  if (t === "data") document.documentElement.setAttribute("data-dm", new URLSearchParams(location.search).get("dm") || "currency");
  if (@@GC@@) window.__WGGC__ = @@GC@@;
})();
var __setLoc = function (kind, url) {
  __hist.push([kind, String(url).replace(location.origin, "")]);
  var m = String(url).replace(location.origin, ""), i = m.indexOf("?");
  location.pathname = i < 0 ? m : m.slice(0, i); location.search = i < 0 ? "" : m.slice(i);
};
history.pushState = function (s, t, u) { __setLoc("push", u); };
history.replaceState = function (s, t, u) { __setLoc("replace", u); };
// The tab bar is a stub here: html[data-tab] is what the active button says.
currentTab = function () { return document.documentElement.getAttribute("data-tab") || "value"; };
var __done = function () { return Promise.resolve(); };
ensurePPP = ensureClimate = ensureWorld = ensureSlugs = ensureAdvisories = ensureVisa = ensureAvoidMarks = __done;
ensureActivities = function () { return @@SLOW@@ ? new Promise(function (r) { __acts.push(r); }) : Promise.resolve(); };
loadRates = function () { return new Promise(function (r) { __ratesIn = function () { lastRates = { rows: [] }; r(); }; }); };
buildValueTab = function () { __calls.push("buildValueTab"); };
buildBestPickers = function (iso) { __calls.push("buildBestPickers:" + iso); };
buildVisited = function () { __calls.push("buildVisited"); };
renderGuide = function (iso) { __calls.push("renderGuide:" + iso); };
setGuideMeta = function (iso) { __calls.push("guideMeta:" + iso); };
setDocMeta = function () { __calls.push("defaultMeta"); };
ratesLanded = function () { __calls.push("ratesLanded"); };
openGuideAI = function (iso) { __calls.push("openGuideAI:" + iso); };
renderValue = renderMapSafe = renderTripBar = pcPinOwed = fillGuideCountries = resyncCombos = loadIndex
  = promoteShellHeadings = closeMapFullscreen = function () {};
var __at = activateTab, __og = openGuideFor, __dm = setDataMode;
activateTab = function (n, p) { __calls.push("tab:" + n + ":" + p); return __at(n, p); };
openGuideFor = function (iso, p) { __calls.push("guide:" + iso + ":" + p); return __og(iso, p); };
setDataMode = function (m) { __calls.push("dm:" + m); return __dm(m); };
// The Data tab's sub-view buttons, so the reader's click runs their listener.
var __dmBtns = ["currency", "afford", "advisory", "flights"].map(function (m) {
  var b = __mkEl(); b.dataset.dm = m; b.addEventListener = function (ev, f) { if (ev === "click") b.__click = f; }; return b; });
var __qsa = document.querySelectorAll;
document.querySelectorAll = function (q) { return q === "#dataMode button" ? __dmBtns : __qsa.call(document, q); };
"""

# After app.js (init is waiting on the rates): the reader's move, then the
# rates, then the boot to its end.
DRIVER = r"""
(async function () {
  var tick = async function (n) { for (var i = 0; i < (n || 60); i++) await Promise.resolve(); };
  await tick();
  var mark = __calls.length;
  @@READER@@
  await tick();
  var afterMove = __calls.length;
  __ratesIn();
  await tick(400);
  while (__acts.length) { __acts.shift()(); await tick(200); }
  var out = { boot: __calls.slice(0, mark), reader: __calls.slice(mark, afterMove), after: __calls.slice(afterMove),
              tab: document.documentElement.getAttribute("data-tab"), dm: dataMode, ready: appReady, hist: __hist,
              aiFor: _aiOpenFor, moved: bootMoved, travelMonth: $("valueMonth").value };
  @@AFTER@@
  print(JSON.stringify(out));
})();
"""


def run(landing, reader="", gc=None, slow_acts=False, after=""):
    pre = (PRELUDE.replace("@@LANDING@@", json.dumps(landing)).replace("@@GC@@", json.dumps(gc))
           .replace("@@SLOW@@", "true" if slow_acts else "false"))
    drv = DRIVER.replace("@@READER@@", reader).replace("@@AFTER@@", after)
    with tempfile.TemporaryDirectory() as d:
        sp = os.path.join(d, "boot.js")
        open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + pre + "\n" + APP + "\n" + drv)
        r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        print(r.stdout[-500:], r.stderr[-1500:])
        return None


results = []
if not os.path.exists(JSC):
    print("  SKIP  no jsc (macOS JavaScriptCore) on this machine")
    sys.exit(0)

# --- "/" ---------------------------------------------------------------------
o = run("/")
results.append(ok(o and o["tab"] == "value" and "tab:value:undefined" in o["after"] and "buildValueTab" in o["after"]
                  and o["hist"] == [["replace", "/?tab=value"]] and "ratesLanded" not in o["after"] and o["ready"],
                  "/: no move: the boot opens Top Picks after the rates, one replace at appReady (%s)" % (o and o["hist"])))
o = run("/", 'openGuideFor("VN", true);')
results.append(ok(o and o["tab"] == "guide" and o["moved"] and not any(c.startswith("tab:value") for c in o["after"])
                  and o["hist"] == [["push", "/?tab=guide&gc=VN"]] and o["ready"],
                  "/: a guide opened before the rates stays; its place is pushed once at appReady (%s)" % (o and o["hist"])))
results.append(ok(o and o["after"].count("ratesLanded") == 1,
                  "/: what the guide drew before the rates is drawn again once they are in (ratesLanded)"))
o = run("/", 'openGuideFor("VN");')
results.append(ok(o and o["tab"] == "guide" and o["moved"] and o["hist"] == [["push", "/?tab=guide&gc=VN"]],
                  "/: any open that isn't the boot's (bootOpen) is the reader's: a dev script's openGuideFor(iso) too (%s)"
                  % (o and o["hist"])))
o = run("/", 'activateTab("data", true);')
results.append(ok(o and o["tab"] == "data" and not any(c.startswith("tab:value") for c in o["after"])
                  and o["hist"] == [["push", "/?tab=data"]],
                  "/: the Data tab clicked before the rates stays, pushed at appReady (%s)" % (o and o["hist"])))
o = run("/", 'activateTab("value", true);')
results.append(ok(o and not o["moved"] and o["tab"] == "value" and "tab:value:undefined" in o["after"]
                  and o["hist"] == [["replace", "/?tab=value"]] and "ratesLanded" not in o["after"],
                  "/: a click on the tab on show is no move: the boot runs as with none (%s)" % (o and o["hist"])))

# --- /guide/<slug> -----------------------------------------------------------
o = run("/guide/japan", gc="JP")
results.append(ok(o and o["tab"] == "guide" and "guide:JP:undefined" in o["after"] and "buildBestPickers:JP" in o["after"]
                  and "guideMeta:JP" in o["after"] and len(o["hist"]) == 1 and o["hist"][0][0] == "replace",
                  "/guide/japan: no move: the boot opens Japan's guide, one replace (%s)" % (o and o["hist"])))
o = run("/guide/japan", 'activateTab("value", true);', gc="JP",
        after='activateTab("guide", true); await tick(200); out.later = __calls.slice(-6);')
results.append(ok(o and o["tab"] == "value" and not any(c.startswith("guide:JP") for c in o["after"])
                  and "guideMeta:JP" not in o["after"] and o["hist"][0] == ["push", "/?tab=value"],
                  "/guide/japan: Top Picks clicked before the rates stays; the guide isn't opened over it (%s)" % (o and o["hist"])))
results.append(ok(o and "tab:guide:true" in o["later"] and "buildBestPickers:JP" in o["later"][o["later"].index("tab:guide:true"):],
                  "/guide/japan: the Travel Guide tab opened bare afterwards builds the page's own guide (%s)" % (o and o["later"])))
o = run("/guide/thailand", 'activateTab("guide", true);', gc="TH")
results.append(ok(o and not o["moved"] and "buildBestPickers:TH" in o["reader"] + o["after"]
                  and "buildBestPickers:JP" not in o["reader"] + o["after"] and "guide:TH:undefined" in o["after"],
                  "/guide/thailand: the tab on show clicked first is no move, and builds Thailand, not Japan, under the boot's open"))
o = run("/guide/japan", gc="JP", slow_acts=True)
results.append(ok(o and "guideMeta:JP" in o["after"] and o["tab"] == "guide",
                  "/guide/japan, the guide's build slow, no move: its title still lands"))
# The reader leaves while the boot's own open is on its way: the move comes
# after the rates, inside the build's wait.
o = run("/guide/japan", gc="JP", slow_acts=True,
        reader="__ratesIn(); await tick(200); activateTab(\"value\", true); __ratesIn = function () {};")
results.append(ok(o and o["tab"] == "value" and "renderGuide:JP" in o["after"] and "guideMeta:JP" not in o["after"]
                  and o["hist"] and o["hist"][0] == ["push", "/?tab=value"],
                  "/guide/japan: left while the boot's open is on its way: no guide title over Top Picks (%s)" % (o and o["hist"])))

# --- ?tab=guide&gc=XX&ai=1 ---------------------------------------------------
o = run("/?tab=guide&gc=TH&ai=1")
results.append(ok(o and "guide:TH:undefined" in o["after"] and "openGuideAI:TH" in o["after"],
                  "?tab=guide&gc=TH&ai=1: no move: the link's guide and its AI panel open"))
o = run("/?tab=guide&gc=TH&ai=1", 'activateTab("value", true);')
results.append(ok(o and o["tab"] == "value" and not any(c.startswith("guide:TH") for c in o["after"])
                  and "openGuideAI:TH" not in o["after"] and o["aiFor"] is None
                  and o["hist"] == [["push", "/?tab=value"]],
                  "?tab=guide&gc=TH&ai=1: Top Picks clicked first: no guide, no AI panel, no room held (%s)" % (o and o["hist"])))

o = run("/?tab=guide&gc=TH&ai=1", slow_acts=True,
        reader="__ratesIn(); await tick(200); activateTab(\"guide\", true); __ratesIn = function () {};")
results.append(ok(o and not o["moved"] and o["tab"] == "guide" and "openGuideAI:TH" in o["after"],
                  "?tab=guide&gc=TH&ai=1: the guide tab on show clicked while the link's guide builds: no move, its AI panel opens"))

# --- ?tab=data&dm= -----------------------------------------------------------
o = run("/?tab=data&dm=advisory")
results.append(ok(o and o["tab"] == "data" and o["dm"] == "advisory" and o["hist"] == [["replace", "/?tab=data&dm=advisory"]],
                  "?tab=data&dm=advisory: no move: Safety, one replace (%s)" % (o and o["hist"])))
o = run("/?tab=data&dm=advisory", '__dmBtns[0].__click();')
results.append(ok(o and o["tab"] == "data" and o["dm"] == "currency" and not o["moved"] and "tab:data:undefined" in o["after"]
                  and o["hist"] == [["replace", "/?tab=data"]],
                  "?tab=data&dm=advisory: Currency picked first stays; the tab is still the boot's; replaced (%s)" % (o and o["hist"])))
o = run("/?tab=data&dm=advisory", 'activateTab("value", true); await tick(); activateTab("data", true);')
results.append(ok(o and o["moved"] and o["tab"] == "data" and o["dm"] == "advisory" and o["hist"] == [["replace", "/?tab=data&dm=advisory"]],
                  "?tab=data&dm=advisory: left and back to Data before the rates: the link's sub-view, as after the boot,"
                  " and no second entry for the same place (%s)"
                  % (o and o["hist"])))
o = run("/?tab=data&dm=advisory", '__dmBtns[2].__click();')
results.append(ok(o and o["dm"] == "advisory" and o["hist"] == [["replace", "/?tab=data&dm=advisory"]],
                  "?tab=data&dm=advisory: a click on the sub-view on show changes nothing"))

# --- state, not navigation ---------------------------------------------------
o = run("/guide/japan?vmn=7", 'activateTab("value", true);', gc="JP")
results.append(ok(o and o["tab"] == "value" and o["travelMonth"] == "7" and o["hist"] == [["push", "/?tab=value&vmn=7"]],
                  "/guide/japan?vmn=7: Top Picks clicked first: the link's month still applies (%s)" % (o and o["hist"])))

print("%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
