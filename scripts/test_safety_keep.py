"""The guide's advisory block on the page's own guide served without its
stand-in (public/app.js renderGuideSafety, keepRoomInView), and its fare
column settling (settleFareCol), run under jsc (scripts/appjs_harness.js).

    /usr/bin/python3 scripts/test_safety_keep.py

The server writes the advisory's stand-in only with Canada's notes in hand
(server.py _guide_sizers): the first render after a restart, which the edge
serves for 5 minutes, and a country Canada doesn't write about get none, and
the block is held at its level's usual height (styles.css). From 900px the
advisory heads the left column, which moves on its own (round 15), so a block
that came in shorter took what is under it in that column up under a reader
at the stays (Canada at 1000: 78px, CLS 0.029; main's shared row with the
stays moved nothing). What it holds the code to:
  * on the page's own guide with no stand-in, a block that comes in shorter
    than the room it was held at keeps that room on screen or above it
    (above, Chrome's scroll anchoring can't be counted on from 900px);
  * it takes its own height below the screen, when it comes in
    taller, where the server sent its stand-in (exact), for a guide opened
    in the app, and on the guide's next draw;
  * the crawler block's room waits for a stand-in-less advisory to fill
    (renderGuideSafety's promise, in renderGuide's release): released
    first, its scroll brought the guide's foot back into view and the block
    growing over it moved what was on screen (Ethiopia at 1000, the first
    render after a restart, scrolled 2000: CLS 0.102 against main's 0.003);
  * the fare column likewise: when it settles on the page's own guide's
    first draw, and when the strip and FX marks change as the guide is drawn
    (a Briton on England: the FX line's room), a strip or FX line that
    didn't come keeps its room on screen or above it (a returning German reader on Egypt, the first after a
    restart: the strip's room went from under a reader at the stays, CLS
    0.081 against main's 0.028); below the screen, with everything come, or
    on a later draw, it takes its own height;
  * and on any draw, a strip's room held (data-fm) for a strip that didn't
    come (a guide opened in-app on a stale strips block, server.py
    _fare_strips) stays on screen or above it.
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()

DRIVER = r"""
(async () => {
  advisories = { source: "us", items: [{ iso: "CA", level: 1, link: "https://travel.state.gov/x", summary: "Exercise normal precaution." },
                                       { iso: "JP", level: 1, link: "https://travel.state.gov/y", summary: "Exercise normal precaution." }] };
  renderWatchouts = () => Promise.resolve(); renderGuideHealth = () => Promise.resolve();
  ensureAdvisories = () => Promise.resolve(advisories);
  // A block held at 166px (styles.css, or its stand-in) that draws `drawn` px, its top at `top`.
  const run = (o) => {
    window.__WGGC__ = o.served; ccGuideIso = o.iso;
    let held = true;
    const h = __mkEl("guideSafety"); __els.guideSafety = h;
    if (o.drawnBefore) h.dataset.drawn = o.iso;
    h.querySelector = (q) => (q === ".gsizer" && o.standin && held ? { dataset: { for: o.iso } } : null);
    Object.defineProperty(h, "offsetHeight", { get: () => (held || h.classList.contains("filling") ? 166
      : Math.max(parseFloat(h.style.minHeight) || 0, o.drawn)) });
    h.getBoundingClientRect = () => { const x = h.offsetHeight; return { top: o.top, bottom: o.top + x, height: x }; };
    let html = ""; Object.defineProperty(h, "innerHTML", { get: () => html, set: (v) => { html = v; if (v === "") held = false; } });
    h.firstChild = {};
    renderGuideSafety(o.iso);
    return new Promise((r) => setTimeout(r, 0)).then(() => null).then(() => null).then(() => h.style.minHeight || "");
  };
  const out = {};
  const cases = {
    inView: { served: "CA", iso: "CA", top: 300, drawn: 88 },
    below: { served: "CA", iso: "CA", top: 900, drawn: 88 },
    above: { served: "CA", iso: "CA", top: -400, drawn: 88 },
    taller: { served: "CA", iso: "CA", top: 300, drawn: 230 },
    standin: { served: "CA", iso: "CA", top: 300, drawn: 88, standin: 1 },
    inApp: { served: "JP", iso: "CA", top: 300, drawn: 88 },
    again: { served: "CA", iso: "CA", top: 300, drawn: 88, drawnBefore: 1 },
  };
  for (const k in cases) {
    await run(cases[k]);
    for (let i = 0; i < 400 && __els.guideSafety.classList.contains("filling"); i++) await null;
    out[k] = __els.guideSafety.classList.contains("filling") ? "still filling" : (__els.guideSafety.style.minHeight || "");
  }
  // What renderGuideSafety hands renderGuide for the crawler block's release: pending while a
  // stand-in-less block fills (advisories never answer here), settled at once with the stand-in.
  out.wait = {};
  {
    const ea = ensureAdvisories; ensureAdvisories = () => new Promise(() => {});
    for (const [k, standin] of [["bare", 0], ["standin", 1]]) {
      window.__WGGC__ = "CA"; ccGuideIso = "CA";
      const h = __mkEl("guideSafety"); __els.guideSafety = h; let held = true;
      h.querySelector = (q) => (q === ".gsizer" && standin && held ? { dataset: { for: "CA" } } : null);
      Object.defineProperty(h, "innerHTML", { get: () => "", set: (v) => { if (v === "") held = false; } });
      const p = renderGuideSafety("CA"); let st = "pending";
      p.then(() => { st = "settled"; });
      for (let i = 0; i < 20; i++) await null;
      out.wait[k] = st;
    }
    ensureAdvisories = ea;
  }
  // The fare column settling (settleFareCol): held at 272px (strip + FX), it comes in at `drawn`.
  out.fc = {};
  const fcRun = (first, top, drawn) => {
    let loading = true; const fc = __mkEl();
    fc.classList.contains = (c) => c === "loading" && loading; fc.classList.remove = (c) => { if (c === "loading") loading = false; };
    Object.defineProperty(fc, "offsetHeight", { get: () => (loading ? 272 : Math.max(parseFloat(fc.style.minHeight) || 0, drawn)) });
    fc.getBoundingClientRect = () => ({ top: top, bottom: top + fc.offsetHeight, height: fc.offsetHeight });
    settleFareCol(fc, "EG", first);
    return [fc.style.minHeight || "", loading, fc.dataset.drawn || ""];
  };
  out.fc.inView = fcRun(true, 300, 86); out.fc.above = fcRun(true, -500, 86); out.fc.below = fcRun(true, 900, 86);
  out.fc.full = fcRun(true, 300, 272); out.fc.notFirst = fcRun(false, 300, 86);
  // Any draw: the strip's room held (data-fm) and the strip not come (still hidden).
  const gt = document.getElementById("tab-guide"), gf = document.getElementById("guideFares");
  gt.setAttribute("data-fm", "1"); gf.hidden = true;
  out.fc.owedInView = fcRun(false, 300, 86); out.fc.owedAbove = fcRun(false, -500, 86); out.fc.owedBelow = fcRun(false, 900, 86);
  gf.hidden = false; out.fc.owedCame = fcRun(false, 300, 86);
  gt.removeAttribute("data-fm"); gf.hidden = true; out.fc.notHeld = fcRun(false, 300, 86);
  // A strip that didn't come is emptied once the column is measured, its data-hold with it: the hold's heading
  // (fareStripHold) is its room while the column loads (emptied first, the column was measured without it).
  const stripRun = (fm, hidden) => {
    let loading = true; const fc = __mkEl();
    fc.classList.contains = (c) => c === "loading" && loading; fc.classList.remove = (c) => { if (c === "loading") loading = false; };
    Object.defineProperty(fc, "offsetHeight", { get: () => (loading ? (gf.innerHTML ? 272 : 86) : Math.max(parseFloat(fc.style.minHeight) || 0, 86)) });
    fc.getBoundingClientRect = () => ({ top: 300, bottom: 300 + fc.offsetHeight, height: fc.offsetHeight });
    if (fm) gt.setAttribute("data-fm", "1"); else gt.removeAttribute("data-fm");
    gf.hidden = hidden; setBlockHTML(gf, hidden ? '<span class="fareshead">held</span>' : "<b>strip</b>");
    if (hidden) gf.dataset.hold = "1"; else delete gf.dataset.hold;
    settleFareCol(fc, "EG", false);
    return [fc.style.minHeight || "", gf.innerHTML, "hold" in gf.dataset];
  };
  out.fc.strip = { owed: stripRun(true, true), came: stripRun(true, false), notHeld: stripRun(false, true) };
  print(JSON.stringify(out));
})().catch((e) => print(JSON.stringify({ error: String(e && e.stack || e) })));
"""
with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "run.js")
    # setTimeout(f, 0) only: nothing here waits out renderGuideSafety's SEASON_WAIT (scripts/test_watch_client.py does).
    open(sp, "w", encoding="utf-8").write(HARNESS + "\nvar setTimeout = function (f, ms) { if (!ms) Promise.resolve().then(f); return 0; };\n"
                                         + APP + "\n" + DRIVER)
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-800:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" not in js:
    results.append(ok(js["inView"] == "166px", "the page's own guide without its stand-in: a block that comes in "
                      "shorter keeps the 166px it was held at while on screen (%r)" % js["inView"]))
    results.append(ok(js["above"] == "166px", "and above a scrolled reader's screen (%r)" % js["above"]))
    for k, what in (("below", "below the screen"), ("taller", "coming in taller"),
                    ("standin", "with the server's stand-in"), ("inApp", "a guide opened in the app"),
                    ("again", "the guide's next draw")):
        results.append(ok(js[k] == "", "%s it takes its own height (%r)" % (what, js[k])))

if "error" not in js:
    F = js["fc"]
    results.append(ok(F["inView"] == ["272px", False, "EG"] and F["above"] == ["272px", False, "EG"],
                      "the fare column settling on the page's own guide's first draw: what didn't come keeps its "
                      "room on screen and above it (%s, %s)" % (F["inView"], F["above"])))
    results.append(ok(F["below"] == ["", False, "EG"] and F["full"] == ["", False, "EG"] and F["notFirst"] == ["", False, "EG"],
                      "below the screen, with everything come, and on a later draw it takes its own height "
                      "(%s, %s, %s)" % (F["below"], F["full"], F["notFirst"])))
    results.append(ok(F["owedInView"] == ["272px", False, "EG"] and F["owedAbove"] == ["272px", False, "EG"]
                      and F["owedBelow"] == ["", False, "EG"] and F["owedCame"] == ["", False, "EG"]
                      and F["notHeld"] == ["", False, "EG"],
                      "on any draw, a strip's room held (data-fm: a guide opened in-app on the server's word) for a "
                      "strip that didn't come stays on screen and above it, and goes below the screen; where the "
                      "strip came, or no room was held, the column takes its own height (%s)"
                      % {k: F[k] for k in ("owedInView", "owedAbove", "owedBelow", "owedCame", "notHeld")}))
    results.append(ok(F["strip"] == {"owed": ["272px", "", False], "came": ["", "<b>strip</b>", False],
                                     "notHeld": ["", "", False]},
                      "a strip that didn't come is emptied, its data-hold with it, after the column's room is taken "
                      "(kept on screen at the held heading's 272px); one that came keeps its own (%s)" % F["strip"]))
if "error" not in js:
    results.append(ok(js["wait"] == {"bare": "pending", "standin": "settled"},
                      "renderGuideSafety's promise: pending while a block without its stand-in fills, settled at once "
                      "with the stand-in %s" % js["wait"]))
import re
rg = re.search(r"^function renderGuide\(iso\) \{.*?^\}", APP, re.M | re.S)
rg = rg.group(0) if rg else ""
i0, i1, i2 = rg.find("const fr0 = fc0 && iso === window.__WGGC__ && !fc0.dataset.drawn ? fc0.getBoundingClientRect() : null;"), \
    rg.find('gtab.setAttribute("data-fm", "1")'), rg.find("if (fr0) keepRoomInView(fc0, fr0);")
i3 = rg.find('gtab.setAttribute("data-fx", cur ? "home" : "0")')
results.append(ok("const safetyFilled = renderGuideSafety(iso);" in rg
                  and "Promise.allSettled([acts, ensureAdvisories(), safetyFilled])" in rg,
                  "renderGuide lets the crawler block's room go only once that promise has settled too"))
results.append(ok(0 <= i0 < i1 < i3 < i2 and 'if (fc) { fc.classList.add("loading"); if (!fcFirst) fc.style.minHeight = ""; }' in rg,
                  "renderGuide: on the page's own guide's first draw the fare column's box is taken before the strip "
                  "and FX marks change (data-fm, data-fx) and its room kept after them on screen or above it; the "
                  "column's loading start doesn't drop that room on the first draw"))
print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
