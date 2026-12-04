"""A guide the page wasn't served for, painted before app.js draws it: the
homepage's guide tab (a ?tab=guide&gc= link, "Plan with AI"'s ai=1). app.js
runs under jsc (scripts/appjs_harness.js) with the link's query.

    /usr/bin/python3 scripts/test_guide_entry_hold.py

Since round 15 "Things to do in X" sits right under the photos. The homepage
has no stand-ins, so the block is empty there until renderGuide fills its
600-700px at once, and everything under it rode down (CLS 0.54 at 390 and
0.22 at 1280 on /?tab=guide&gc=JP&ai=1, against main's 0.05 and 0.06, where
the list sat at the card's foot); then the AI panel the link opens came 0.6 s
later under the heading line and took the list down its 309px (0.07 at 1280).
What it holds the code to:
  * styles.css keeps everything under the photos unseen in its place while
    the things to do are empty (the block, the jump buttons, the grid and the
    rule after it); index.html's block is empty on the homepage (no
    whitespace in it, so :empty holds) and has the stand-in on a guide page;
  * a "Plan with AI" link names its guide (_aiOpenFor, from the query, a
    guide code only); renderGuideAI draws that guide's panel shown but
    unseen ([data-wait], styles.css) in the panel's own shape (renderAIPanel's
    tags and classes: the copy button, a link per AI site, the nine-row box,
    the hint), and every other guide's panel hidden as before;
  * renderAIPanel shows it (drops data-wait), and openGuideAI lets the link
    go once its wait is over (drawn, or the reader switched away), so a guide
    drawn later holds nothing;
  * on a served guide the rule never applies while the crawler block is
    there, and a stand-in that fails on the server (the advisory's) leaves
    the things to do and What's in season served: they are computed first,
    each on its own.
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
CSS = open(P("public", "styles.css"), encoding="utf-8").read()
HTML = open(P("public", "index.html"), encoding="utf-8").read()
SRV = open(P("server.py"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()

# --- the page ---------------------------------------------------------------------------------
results.append(ok("#tab-guide:has(#actDetail:empty):not(:has(#ssrGuide:not(:empty))) :is(.actwrap, .guidejump, "
                  ".guidegrid, .guidegrid + hr) { visibility: hidden; }" in CSS,
                  "styles.css: while the things to do are empty, the block, the jump buttons, the grid and the "
                  "rule after it stay unseen in their places — never while the crawler block is there with its "
                  "words (a served guide whose stand-in failed keeps its month table in view without JS)"))
results.append(ok(".aipanel[data-wait] { visibility: hidden; }" in CSS,
                  "styles.css: the AI panel waiting for its prompt holds its room unseen"))
results.append(ok('<div id="actDetail" class="bestdetail">{{GUIDE_ACTS}}</div>' in HTML
                  and re.search(r'"GUIDE_ACTS": "",', SRV) is not None,
                  "index.html: the things to do block is the token alone (empty on the homepage, so :empty "
                  "matches; a guide page gets its stand-in)"))

# --- app.js under jsc, landed on /?tab=guide&gc=JP&ai=1 -----------------------------------------
DRIVER = r"""
(() => {
  const out = {};
  out.init = _aiOpenFor;
  const tags = (h) => (h.match(/<(\/?)([a-z]+)([^>]*)>/g) || []).map((t) => {
    const m = /^<(\/?)([a-z]+)([^>]*)>$/.exec(t), cls = /class="([^"]*)"/.exec(m[3]), rows = /rows="([^"]*)"/.exec(m[3]);
    return m[1] + m[2] + (cls ? "." + cls[1] : "") + (rows ? "[rows=" + rows[1] + "]" : ""); }).join(" ");
  const host = $("guideAI");
  ccGuideIso = "JP"; renderGuideAI("JP");
  const pm = /<div id="guideAIPanel" class="aipanel"([^>]*)>([\s\S]*)<\/div>$/.exec(host.innerHTML);
  out.attrs = pm ? pm[1] : null;
  out.shape = pm ? tags(pm[2]) : null;
  const panel = $("guideAIPanel");
  panel.setAttribute("data-wait", "");
  panel.querySelector = (q) => (q === "textarea.aitext" ? null : __mkEl()); panel.querySelectorAll = () => [];
  renderAIPanel(panel, "a prompt");
  out.drawn = tags(panel.innerHTML);
  out.waitAfter = panel.hasAttribute("data-wait");
  out.hiddenAfter = panel.hidden;
  // another guide while the link waits: its panel hidden as before
  ccGuideIso = "FR"; renderGuideAI("FR");
  out.other = (/<div id="guideAIPanel" class="aipanel"([^>]*)>/.exec(host.innerHTML) || [])[1];
  print(JSON.stringify(out));
})();
"""
with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "run.js")
    open(sp, "w", encoding="utf-8").write(HARNESS + '\nlocation.search = "?tab=guide&gc=JP&ai=1";\n' + APP + "\n" + DRIVER)
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-600:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" not in js:
    results.append(ok(js["init"] == "JP", "the link names its guide (_aiOpenFor %r)" % js["init"]))
    results.append(ok(js["attrs"] == " data-wait", "its panel is drawn shown, waiting, unseen (%r)" % js["attrs"]))
    results.append(ok(js["shape"] and js["shape"] == js["drawn"],
                      "the waiting panel is renderAIPanel's shape, tag for tag and class for class:\n        %s\n"
                      "        drawn: %s" % (js["shape"], js["drawn"])))
    results.append(ok(js["shape"] and "textarea.aitext[rows=9]" in js["shape"] and js["shape"].count("a.aiact") >= 4,
                      "with the nine-row box and a link per AI site"))
    results.append(ok(js["waitAfter"] is False and js["hiddenAfter"] is False,
                      "renderAIPanel shows it (data-wait dropped, not hidden)"))
    results.append(ok(js["other"] == " hidden", "another guide's panel is hidden as before (%r)" % js["other"]))
fn = re.search(r"^async function openGuideAI\(iso\) \{.*?^\}", APP, re.M | re.S)
results.append(ok(fn and re.search(r"await capWait\(all, 3000\);\s*(//[^\n]*\n\s*)*if \(_aiOpenFor === iso\) _aiOpenFor = null;\s*"
                                  r"if \(ccGuideIso !== iso\) return;\s*renderAIPanel", fn.group(0)),
                  "openGuideAI lets the link go once its wait is over, drawn or switched away from"))
results.append(ok(re.search(r'let _aiOpenFor = sharedQ\.get\("ai"\) && GC_RE\.test\(sharedQ\.get\("gc"\) \|\| ""\)', APP),
                  "_aiOpenFor comes from the link's query, a guide code only (GC_RE)"))

# --- a served guide whose other stand-ins fail ----------------------------------------------------
# The things to do and What's in season are computed on their own (server.py
# _guide_sizers): an exception in a stand-in after them (the advisory's, here)
# emptied #actDetail, and the rule above then hid the whole guide under the
# photos, the served month table with it, from readers and crawlers without
# JS. Rendered by server.py as it serves /guide/japan, from the data files
# only (Canada's notes stubbed, no fetch); the advisory's stand-in raises.
import time  # noqa: E402
sys.path.insert(0, ROOT)
os.environ.pop("RENDER", None)
import server  # noqa: E402
server._warm_watchouts = lambda iso: None
server.flights.is_configured = lambda: False
server.watchouts.cached = lambda iso: {"iso": iso, "source": "Global Affairs Canada", "watchouts": [], "regional": []}
server._adv_cache["us"] = (time.time(), {"source_name": "U.S. State Department", "items": [{"iso": "JP", "level": 1}]})
_safety = server.guide_sizers.safety
def _boom(*a, **k):
    raise RuntimeError("simulated stand-in failure")
server.guide_sizers.safety = _boom
_err = sys.stderr
try:
    sys.stderr = open(os.devnull, "w")
    jp = server._render_index("JP").decode("utf-8")
finally:
    sys.stderr.close(); sys.stderr = _err
    server.guide_sizers.safety = _safety
results.append(ok('<div id="actDetail" class="bestdetail"><div class="gsizer"' in jp
                  and '<div id="guideSeason" class="guideseason"><div class="gsizer"' in jp
                  and server._ACTS_VISITED in jp and 'id="when-to-go"' in jp
                  and '<div id="guideSafety" class="guidevisa"></div>' in jp,
                  "a guide whose advisory stand-in raises still serves the things to do and What's in season "
                  "stand-ins (so the guide under the photos is never hidden), the month table with them"))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
