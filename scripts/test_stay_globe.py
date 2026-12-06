#!/usr/bin/env python3
"""The guide's "Where to stay" map (B1-2, spec section 8.3): the country zoomed
in, in vector, from its own guide file (public/geo/g/<KEY>.json, Task 9),
under jsc on the vendored d3g (scripts/vgtest.py, scripts/vg_harness.js). No
network, no server.

    /usr/bin/python3 scripts/test_stay_globe.py

What it holds the code to (Task 10, the guide layers and the fit):
  * fit_all: vg.js stayFitView(core, spots, w, h) agrees with
    scripts/build_geo.py fit_view for every guide (its file's wg.core and its
    stay-coords.json spots) at the 5 box shapes: the centre within 1e-4
    degree, r within 1e-6 of itself, cx and cy within 0.01 px (the same
    rule and search order, line for line); every spot on the near side and
    18 px inside the box; r between the whole-Earth floor (0.43 of the short
    side) and the 40 km ceiling; Egypt at 480x300 about 27.8 CSS px a degree
    (within 10%);
  * lru: vgLayer("g:" + KEY) keeps 3 guide layers, the least recently asked
    dropped first (AW, BB, GG, SG asked: AW gone, BB and SG kept);
  * fallback_core: stayCoreLo on 'lo' (a guide file that failed) keeps the
    country's polygons within 800 km of a spot (Portugal without the Azores
    or Madeira); a home nation's is its spots.
"""
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
read = lambda rel: open(P(rel), encoding="utf-8").read()

sys.path.insert(0, P("scripts"))
from vgtest import jsc_json, ok, finish  # noqa: E402
import build_geo as bg  # noqa: E402

SC = json.loads(read("public/stay-coords.json"))
KEYS = sorted(SC)
WG = {k: json.loads(read("public/geo/g/%s.json" % k))["wg"] for k in KEYS}
SHAPES = [list(s) for s in bg.BOX_SHAPES]
SUBS = {"WORLD": P("public/world.geojson"), "GEO": P("public/geo") + "/", "STAY": P("public/stay-coords.json"),
        "CORES": {k: WG[k]["core"] for k in KEYS}, "KEYS": KEYS, "SHAPES": SHAPES}

# The page loaded, the world in, /geo/ served from the repo, recording canvases on.
PRELUDE = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/": GEO}); vgRecOn();
drainMicrotasks(); vgFetched.length = 0;
const SC = JSON.parse(read(STAY)), WG = {};
for (const k of KEYS) WG[k] = { core: CORES[k] };
"""

DRV10 = PRELUDE + r"""
T("fit_all", () => KEYS.flatMap((k) => SHAPES.map(([w, h]) => { const v = stayFitView(WG[k].core, SC[k], w, h); return [k, w, h, v.lon, v.lat, v.r, v.cx, v.cy, v.w, v.h]; })));
T("lru", () => { ["g:AW", "g:BB", "g:GG", "g:SG"].forEach((n) => vgLayer(n)); drainMicrotasks(); return ["g:AW", "g:BB", "g:SG"].map((n) => !!vgLayerNow(n)); });
T("lru_url", () => vgFetched.filter((u) => u.indexOf("/geo/g/") === 0));
T("fallback_core", () => { vgLayer("lo"); drainMicrotasks(); return [stayCoreLo("PT", SC.PT).every((p) => p[0] > -10), stayCoreLo("GB-ENG", SC["GB-ENG"]).length === SC["GB-ENG"].length]; });
T("fallback_core_facts", () => { const pt = stayCoreLo("PT", SC.PT), ru = stayCoreLo("RU", SC.RU), gb = stayCoreLo("GB", SC.GB);
  return { pt: pt.length, ru: ru.length, gb: gb.length, shape: pt.every((p) => Array.isArray(p) && p.length === 2 && isFinite(p[0]) && isFinite(p[1])) }; });
"""

r = jsc_json(DRV10, SUBS, timeout=300)
ok("error" not in r, "the Task 10 cases ran under jsc %s" % (r.get("error", "")[:600]))
errs = {k: v["error"] for k, v in r.items() if isinstance(v, dict) and "error" in v}
ok(not errs, "every case ran %s" % (json.dumps(errs)[:900] if errs else ""))

# fit_all: parity with build_geo.fit_view, spots 18 px inside, floor <= r <= ceiling
rows = r.get("fit_all") if isinstance(r.get("fit_all"), list) else []
bad_parity, bad_in, bad_rng, bad_shape = [], [], [], []
eg = None
for row in rows:
    k, w, h, lon, lat, rr, cx, cy, vw, vh = row
    py = bg.fit_view(WG[k]["core"], SC[k], w, h)
    dlon = abs(((lon - py["lon"]) + 180) % 360 - 180)
    if not (dlon <= 1e-4 and abs(lat - py["lat"]) <= 1e-4 and abs(rr - py["r"]) <= 1e-6 * py["r"]
            and abs(cx - py["cx"]) <= 0.01 and abs(cy - py["cy"]) <= 0.01):
        bad_parity.append([k, w, h, [lon, lat, rr, cx, cy], [py["lon"], py["lat"], py["r"], py["cx"], py["cy"]]])
    if vw != w or vh != h:
        bad_shape.append([k, w, h, vw, vh])
    for s in SC[k]:
        x, y, z = bg.ortho(lon, lat, s["ll"][1], s["ll"][0])
        X, Y = cx + rr * x, cy + rr * y
        if z <= 0 or X < 18 - 1e-6 or X > w - 18 + 1e-6 or Y < 18 - 1e-6 or Y > h - 18 + 1e-6:
            bad_in.append([k, w, h, s["n"], round(X, 2), round(Y, 2)])
    short = min(w, h)
    if not (bg.FIT["floor"] * short - 1e-9 <= rr <= short * bg.FIT["R_E"] / bg.FIT["km"] + 1e-9):
        bad_rng.append([k, w, h, rr])
    if k == "EG" and (w, h) == (480, 300):
        eg = rr * math.pi / 180
ok(len(rows) == len(KEYS) * 5 == 188 * 5 and not bad_parity,
   "fit_all: stayFitView == build_geo.fit_view for %d guides x 5 box shapes (centre 1e-4 deg, r 1e-6, cx/cy 0.01 px; off: %d %s)"
   % (len(rows) // 5, len(bad_parity), bad_parity[:3]))
ok(rows and not bad_shape, "fit_all: the view carries its box, {lon, lat, r, cx, cy, w, h} (%s)" % bad_shape[:3])
ok(rows and not bad_in, "fit_all: every spot on the near side and 18 px inside the box (%d out: %s)" % (len(bad_in), bad_in[:3]))
ok(rows and not bad_rng, "fit_all: the whole-Earth floor <= r <= the 40 km ceiling (%s)" % bad_rng[:3])
ok(eg is not None and abs(eg - 27.8) <= 0.1 * 27.8, "fit_all: Egypt at 480x300 is %s CSS px a degree (27.8 +- 10%%)" % (eg and round(eg, 2)))

gv = re.search(r'const GEO_DATA_V = "([0-9a-f]{8})";', read("public/app.js")).group(1)
ok(r.get("lru") == [False, True, True],
   "lru: 3 guide layers kept, the least recently asked dropped first (AW, BB, GG, SG asked: AW %s, BB %s, SG %s)"
   % tuple((r.get("lru") or [None] * 3)[:3]))
ok(r.get("lru_url") == ["/geo/g/%s.json?v=%s" % (k, gv) for k in ("AW", "BB", "GG", "SG")],
   "lru: vgLayer(\"g:\" + KEY) asks once for /geo/g/KEY.json?v=GEO_DATA_V (%s)" % r.get("lru_url"))
ok(r.get("fallback_core") == [True, True],
   "fallback_core: stayCoreLo on 'lo': Portugal without the Azores or Madeira (all east of 10W), England's its spots (%s)"
   % r.get("fallback_core"))
fc = r.get("fallback_core_facts") or {}
ok(fc.get("shape") is True and 3 <= fc.get("pt", 0) <= 120 and 3 <= fc.get("ru", 0) <= 120 and 3 <= fc.get("gb", 0) <= 120,
   "fallback_core: [lon, lat] points, thinned to at most 120 (one a 3-degree bearing sector) (%s)" % fc)

# ---- Task 11: Where to stay draws the zoomed country ----------------------------------------------------------
# A stays block's box as the page has it: a div of a set size (resizeBox fires its ResizeObserver), its canvases in
# DOM order, connected while it is in its host (renderGuideStay's #guideStay: querySelector(".stayglobe") is the box
# in it). mount(iso) is a new country's block; chipTap(i) is renderGuideStay drawing the block again for the same
# country (stayGlobeKeep, the block emptied, a new box, stayGlobeMount putting the kept one back), as a chip does.
DOM = r"""
const RO = [];
ResizeObserver = function (cb) { const me = { cb, els: [], on: true }; RO.push(me); this.observe = (el) => { me.els.push(el); }; this.disconnect = () => { me.on = false; me.els = []; }; };
let HOST = null;
function mkBox(w, h) {
  const b = document.createElement("div");
  b.W = w; b.H = h; b.kids = []; b.className = "stayglobe"; b.isConnected = true;
  Object.defineProperty(b, "clientWidth", { configurable: true, get: () => b.W });
  Object.defineProperty(b, "clientHeight", { configurable: true, get: () => b.H });
  b.appendChild = (c) => { b.kids = b.kids.filter((k) => k !== c); b.kids.push(c); c.parentNode = b; return c; };
  b.querySelector = (q) => (q === "canvas" ? b.kids.find((c) => c.tagName === "CANVAS") || null : null);
  b.querySelectorAll = (q) => (q === "canvas" ? b.kids.filter((c) => c.tagName === "CANVAS") : []);
  b.replaceWith = (k) => { if (b.host) { b.host.box = k; k.host = b.host; } b.isConnected = false; k.isConnected = true; };
  return b;
}
function mkHost(box) { const h = { box, querySelector: (q) => (q === ".stayglobe" ? h.box : null) }; box.host = h; return h; }
function mount(iso, w, h, idx) { HOST = mkHost(mkBox(w || 480, h || 300)); stayGlobeMount(HOST, iso, SC[iso], idx || 0); drainMicrotasks(); vgFrames(2); }
function mountSync(iso, w, h, o) {
  o = o || {}; const n0 = vgScripts.length;
  try { mount(iso, w, h); if (o.failScripts) for (let i = n0; i < vgScripts.length; i++) vgScriptFail(i); vgFrames(2); vgRunTimers(200); return true; }
  catch (e) { if (o.throws === false) return false; throw e; }
}
function chipTap(i) {
  const iso = _sg.iso, old = HOST.box;
  stayGlobeKeep(HOST, iso); old.isConnected = false;
  const nb = mkBox(old.W, old.H); HOST.box = nb; nb.host = HOST;
  stayGlobeMount(HOST, iso, _sg.spots, i); drainMicrotasks(); vgFrames(1);
}
function resizeBox(w, h) { const b = HOST.box; b.W = w; b.H = h; for (const o of RO) if (o.on && o.els.indexOf(b) >= 0) o.cb([]); drainMicrotasks(); }
function boxCanvases() { return HOST.box.kids.filter((c) => c.tagName === "CANVAS"); }
function boxOps() { return boxCanvases().reduce((n, c) => n + c.ops.length, 0); }
// guide layers let go, the fetch log cleared: the next mount asks for its file
function fresh() { for (const k of [..._vgLayerP.keys()]) if (k.indexOf("g:") === 0) { _vgLayerP.delete(k); _vgLayerOk.delete(k); } vgFetched.length = 0; }
// what the recorded ops drew
const HLC = "rgb(10,125,40)", OCEAN = "rgb(38,122,202)";
const st = (ops, p) => vgStateAt(ops, p.i) || {};
const highlightFillCodes = (ops) => [...new Set(vgPaths(ops).filter((p) => /^fill\(path\[/.test(p.op) && st(ops, p).fillStyle === HLC).flatMap((p) => p.ids))].sort();
const drawnCountry = (ops) => highlightFillCodes(ops).join(",");
const outlineWidth = (ops) => { const s = vgPaths(ops).filter((p) => /^stroke\(path\[/.test(p.op) && st(ops, p).strokeStyle === "#fff"); return s.length ? st(ops, s[0]).lineWidth / 2 : null; };
const hasGraticule = (ops) => ops.some((o) => /^strokeStyle=rgba\(255,255,255,(\.14|0\.\d+)\)$/.test(o));
const hasGloss = (ops) => (ops || []).some((o) => /^ellipse\(/.test(o));
const rimWidth = (ops) => Math.max(0, ...vgPaths(ops || []).filter((p) => /^stroke\(/.test(p.op) && st(ops, p).strokeStyle === "rgba(195,228,255,.7)").map((p) => st(ops, p).lineWidth));
const lakeFills = (ops) => vgPaths(ops).filter((p) => /^fill\(path\[/.test(p.op) && st(ops, p).fillStyle === OCEAN).length;
const riverStrokes = (ops) => vgPaths(ops).filter((p) => /^stroke\(path\[/.test(p.op) && st(ops, p).strokeStyle === OCEAN).length;
const near = (a, b) => ["lon", "lat", "r", "cx", "cy"].every((k) => Math.abs(a[k] - b[k]) <= 1e-9 * Math.max(1, Math.abs(b[k])));
"""

DRV11 = PRELUDE + DOM + r"""
window.devicePixelRatio = 2; vgLayer("lo"); drainMicrotasks();
T("base_eg", () => { mountSync("EG", 480, 300); const b = _sg.base.ops, d = vgDrawn(b);
  return { hl: highlightFillCodes(b), outline: outlineWidth(b), grat: hasGraticule(b), gloss: d.some((x) => hasGloss(x.ops)), rim: Math.max(...d.map((x) => rimWidth(x.ops))), water: [lakeFills(b) > 0, riverStrokes(b) > 0] }; });
T("base_facts", () => ({ layer: _sg.layer && _sg.layer.name, dom: boxCanvases().map((c) => c === _sg.base ? "base" : c === _sg.ov ? "ov" : "?"), size: boxCanvases().map((c) => [c.width, c.height, c.style.width, c.style.height]),
  drawn: HOST.box.dataset.drawn, iso: HOST.box.dataset.iso, on: boxCanvases().map((c) => c.classList.contains("on")), view: [_sg.view.w, _sg.view.h],
  same: near(_sg.view, stayFitView(_sg.layer.wg.core, SC.EG, 480, 300)), pins: _sg.pins.map((p) => [p.members, p.on]), urls: vgFetched.filter((u) => /\/geo\/g\//.test(u)),
  decor: _vgDecor.has("stay"), ratio: +(canvasPx({ dom: boxCanvases(), slot: "stay" }) / (480 * 300 * 4)).toFixed(3) }));
T("tap_overlay_only", () => { const n = _sg.base.ops.length, m = _sg.ov.ops.length, b0 = _sg.base.ops, o0 = _sg.ov.ops; chipTap(1);
  return [_sg.base.ops.length === n, _sg.ov.ops.length > m, _sg.base.ops === b0 && _sg.ov.ops !== o0, _sg.pins.filter((p) => p.on).map((p) => p.members), HOST.box === _sg.box]; });
T("guide_fail", () => { vgFailFetch("/geo/g/"); fresh(); mountSync("GB-SCT", 480, 300); vgServeFiles({ "/geo/g/": GEO + "g/" });
  return [_sg.layer.name, near(_sg.view, stayFitView(stayCoreLo("GB-SCT", SC["GB-SCT"]), SC["GB-SCT"], 480, 300)), highlightFillCodes(_sg.base.ops)]; });
T("guide_fail_pins", () => [_sg.pins.length, SC["GB-SCT"].length, HOST.box.dataset.drawn]);
T("d3_fail", () => { delete window.d3g; _vgReq = null; _vgLayerP.clear(); _vgLayerOk.clear();
  return [mountSync("EG", 480, 300, { throws: false, failScripts: true }), boxOps()]; });
T("d3_fail_facts", () => ({ drawn: HOST.box.dataset.drawn || null, canvases: boxCanvases().length, errors: vgErrors.slice(), req: _vgReq }));
window.d3g = vgWrapD3(vgD3); vgLayer("lo"); drainMicrotasks();
T("late_file_ignored", () => { fresh(); vgHoldFetch("/geo/g/JP"); mount("JP"); mount("PT"); vgReleaseFetch("/geo/g/JP"); drainMicrotasks(); return [_sg.iso, drawnCountry(_sg.base.ops)]; });
T("lru_keeps_shown", () => { fresh(); mountSync("JP", 480, 300); ["g:AW", "g:BB", "g:GG"].forEach((n) => vgLayer(n)); drainMicrotasks(); chipTap(1); resizeBox(360, 240); vgRunTimers(150);
  return [_sg.layer.name, vgFetched.filter((u) => u.includes("/geo/g/JP")).length]; });
T("resize_quiet", () => { mountSync("PT", 480, 300); let n = 0; const p0 = vgPaintMap; vgPaintMap = function () { n++; return p0.apply(this, arguments); };
  try { const c0 = [_sg.base.width, _sg.base.style.width]; const steps = [];
    for (const w of [460, 440, 420, 400]) { resizeBox(w, 300); vgRunTimers(40); steps.push([n, _sg.base.width, _sg.base.style.width]); }
    vgRunTimers(150); return { c0, steps, after: [n, _sg.base.width, _sg.base.style.width, _sg.ov.width, _sg.view.w], key: _sg.baseKey.split("|").slice(2, 4) }; }
  finally { vgPaintMap = p0; } });
T("dpr_cap", () => { window.devicePixelRatio = 4; mountSync("PT", 360, 240); const r = [_sg.base.width, _sg.base.height, _sg.ov.width]; window.devicePixelRatio = 2; return r; });
T("g10", () => [[360, 240, 3], [480, 300, 2], [565, 300, 2], [565, 300, 1], [320, 240, 1]].map(([w, h, d]) => { window.devicePixelRatio = d; mountSync("RU", w, h);
  return +(canvasPx({ dom: boxCanvases(), slot: "stay" }) / (w * h * d * d)).toFixed(3); }));
window.devicePixelRatio = 2;
T("cy_akrotiri", () => { mountSync("CY", 480, 300); return [_sg.layer.wg.hl, highlightFillCodes(_sg.base.ops)]; });
T("stay_near", () => {
  const mm = window.matchMedia, io0 = IntersectionObserver, seen = [];
  window.matchMedia = (q) => ({ matches: /max-width: 560px/.test(q), addEventListener() {}, addListener() {} });
  IntersectionObserver = function (cb, o) { const me = { cb, o, els: [], on: true }; seen.push(me); this.observe = (el) => me.els.push(el); this.disconnect = () => { me.on = false; }; this.unobserve = () => {}; };
  try {
    const box = mkBox(360, 240); let done = false; stayNear(box).then(() => { done = true; }); drainMicrotasks();
    const before = done; seen[0].cb([{ isIntersecting: false, target: box }]); drainMicrotasks(); const far = done;
    seen[0].cb([{ isIntersecting: true, target: box }]); drainMicrotasks();
    // a phone's mount asks for nothing until the box is near
    fresh(); _vgReq = null; HOST = mkHost(mkBox(360, 240)); const n0 = seen.length; stayGlobeMount(HOST, "PT", SC.PT, 0); drainMicrotasks(); vgFrames(2);
    const asked = vgFetched.filter((u) => /\/geo\/g\//.test(u)).length, drawnEarly = !!HOST.box.dataset.drawn;
    seen[n0].cb([{ isIntersecting: true, target: HOST.box }]); drainMicrotasks(); vgFrames(2);
    // not a phone: at once
    window.matchMedia = mm; let wide = false; stayNear(mkBox(480, 300)).then(() => { wide = true; }); drainMicrotasks();
    return { before, far, near: done, margin: seen[0].o && seen[0].o.rootMargin, disc: !seen[0].on, asked, drawnEarly, drawn: HOST.box.dataset.drawn || null, wide };
  } finally { window.matchMedia = mm; IntersectionObserver = io0; }
});
T("errors", () => vgErrors.slice());
"""

r11 = jsc_json(DRV11, SUBS, timeout=300)
ok("error" not in r11, "the Task 11 cases ran under jsc %s" % (r11.get("error", "")[:600]))
errs = {k: v["error"] for k, v in r11.items() if isinstance(v, dict) and "error" in v}
ok(not errs, "every Task 11 case ran %s" % (json.dumps(errs)[:1200] if errs else ""))
be = r11.get("base_eg") or {}
ok(be.get("hl") == ["EG"] and be.get("outline") == 1.5 and be.get("grat") is False and be.get("gloss") is False
   and isinstance(be.get("rim"), (int, float)) and 1 <= be["rim"] <= 4 and be.get("water") == [True, True],
   "base_eg: EG's base from its guide file: the highlight EG, its outline 1.5 CSS px, no graticule, no gloss, a rim of 1-4 px,"
   " its lakes and rivers (%s)" % be)
bf = r11.get("base_facts") or {}
ok(bf.get("layer") == "g:EG" and bf.get("dom") == ["base", "ov"] and bf.get("size") == [[960, 600, "480px", "300px"]] * 2
   and bf.get("drawn") == "globe" and bf.get("iso") == "EG" and bf.get("on") == [True, True] and bf.get("view") == [480, 300]
   and bf.get("same") is True and bf.get("urls") == ["/geo/g/EG.json?v=%s" % gv] and bf.get("decor") is False,
   "base_eg: the box holds two canvases, the base then the overlay, at 2x and the box's CSS size, faded in; data-drawn globe,"
   " data-iso EG; the view is stayFitView of the file's core; one request; the decoration not kept (%s)" % bf)
ok(bf.get("pins") and len(bf["pins"]) == len(SC["EG"]) and [m for m, on in bf["pins"] if on] == [[0]],
   "base_eg: a pin per spot at its true coordinates, the chosen one (0) holding it (%s)" % bf.get("pins"))
tov = r11.get("tap_overlay_only")
ok(isinstance(tov, list) and tov[:3] == [True, True, True] and tov[3] == [[1]] and tov[4] is True,
   "tap_overlay_only: a chip tap redraws the overlay alone (the base's ops as they were, the overlay drawn again), the kept"
   " box back in, the chosen pin now 1 (%s)" % tov)
ok(r11.get("guide_fail") == ["lo", True, ["GB"]],
   "guide_fail: the guide file failing: 'lo' at stayFitView(stayCoreLo(...)), the whole UK highlighted for Scotland (%s)"
   % r11.get("guide_fail"))
gp = r11.get("guide_fail_pins") or []
ok(gp[:1] == gp[1:2] and len(gp) == 3 and gp[2] == "globe", "guide_fail: the coarse map with every pin (%s)" % gp)
ok(r11.get("d3_fail") == [True, 0], "d3_fail: d3 failing: no throw, nothing drawn in the box (%s)" % r11.get("d3_fail"))
df = r11.get("d3_fail_facts") or {}
ok(df.get("drawn") is None and df.get("errors") == [] and df.get("req") is None,
   "d3_fail: no data-drawn, no error in a timer or frame, the next draw asks again (%s)" % df)
ok(r11.get("late_file_ignored") == ["PT", "PT"],
   "late_file_ignored: Japan's file landing after Portugal's guide drew changes nothing (%s)" % r11.get("late_file_ignored"))
ok(r11.get("lru_keeps_shown") == ["g:JP", 1],
   "lru_keeps_shown: a chip tap and a resize redraw from the held layer after the LRU let it go, no second request (%s)"
   % r11.get("lru_keeps_shown"))
rq = r11.get("resize_quiet") or {}
st_ = rq.get("steps") or []
ok(rq.get("c0") == [960, "480px"] and len(st_) == 4 and all(s == [0, 960, "480px"] for s in st_)
   and rq.get("after") == [1, 800, "400px", 800, 400] and rq.get("key") == ["400", "300"],
   "resize: a box narrowed in 4 steps 40 ms apart keeps its drawing as drawn (never stretched) and redraws once, at the"
   " new size, after 150 ms of quiet (%s)" % rq)
ok(r11.get("dpr_cap") == [1080, 720, 1080], "dpr: at most VG_DPR_MAX (3) device px per CSS px (%s)" % r11.get("dpr_cap"))
g10 = r11.get("g10") or []
ok(len(g10) == 5 and all(isinstance(x, (int, float)) and x <= 3 for x in g10),
   "G10: the stays map's canvases (base, overlay, its decoration slot, the shared light) at most 3 x box x dpr^2 at"
   " 360x240@3, 480x300@2, 565x300@2, 565x300@1, 320x240@1 (%s)" % g10)
cy = r11.get("cy_akrotiri") if isinstance(r11.get("cy_akrotiri"), list) else [[], []]
ok(cy[0] == ["CY", "X-WSB"] and cy[1] == ["CY", "X-WSB"],
   "the guide's hl highlights a unit that is not a site country: Akrotiri (X-WSB) with Cyprus (%s)" % cy)
sn = r11.get("stay_near") or {}
ok(sn.get("before") is False and sn.get("far") is False and sn.get("near") is True and sn.get("margin") == "800px"
   and sn.get("disc") is True and sn.get("asked") == 0 and sn.get("drawnEarly") is False and sn.get("drawn") == "globe"
   and sn.get("wide") is True,
   "stayNear: on a phone (max-width 560px) only once the box is within 800 px (rootMargin), so the file and d3 wait; at"
   " once elsewhere (%s)" % sn)
ok(r11.get("errors") == [], "no error thrown in a timer or a frame (%s)" % r11.get("errors"))

# dead code: the raster stay globe's view, pin fanning and leader lines are gone (app.js and vg.js)
SRC = read("public/app.js") + "\n" + read("public/vg.js")
dead = [n for n in ["SG_R_MAX", "stayGlobeView", "stayGlobePins", "SG_PIN_GAP"] if re.search(r"\b%s\b" % n, SRC)]
ok(dead == [], "dead_code: SG_R_MAX, stayGlobeView, stayGlobePins and SG_PIN_GAP are gone (%s)" % dead)
ok(not re.search(r"_gGeo", read("public/app.js")[read("public/app.js").find("function stayGlobePaint"):read("public/app.js").find("function guidePassport")]),
   "dead_code: Where to stay no longer saves and restores the raster geometry cache (_gGeo)")

finish()
