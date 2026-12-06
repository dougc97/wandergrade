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
    dropped first (AW, BB, GG, AW, SG asked: BB gone, AW, GG and SG kept, AW
    fetched once);
  * fallback_core: stayCoreLo on 'lo' (a guide file that failed) keeps the
    country's polygons within 800 km of a spot (Portugal without the Azores
    or Madeira); a home nation's is its spots;
  * fallback_rules (B1-2 review 2): the 800 km rule held where 'lo' can show
    it: France without French Guiana, the US without Alaska or Hawaii; the
    1,000 km2 floor: Australia with Tasmania (0.9% of the mainland); and no
    'lo' core the 1%-or-1,000-km2 filter changes (110m has no such islet:
    the build's test_geo_data holds the filter).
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
T("lru", () => { ["g:AW", "g:BB", "g:GG", "g:AW", "g:SG"].forEach((n) => vgLayer(n)); drainMicrotasks(); return ["g:AW", "g:BB", "g:GG", "g:SG"].map((n) => !!vgLayerNow(n)); });
T("lru_url", () => vgFetched.filter((u) => u.indexOf("/geo/g/") === 0));
T("fallback_core", () => { vgLayer("lo"); drainMicrotasks(); return [stayCoreLo("PT", SC.PT).every((p) => p[0] > -10), stayCoreLo("GB-ENG", SC["GB-ENG"]).length === SC["GB-ENG"].length]; });
// B1-2 review 2: the 800 km rule on 'lo' (France's French Guiana, the US's Alaska and Hawaii out), the 1,000 km2
// floor (Tasmania in), and every guide whose 'lo' core the 1%-or-1,000-km2 filter changes (coreShare 0: none drop)
T("fallback_rules", () => { vgLayer("lo"); drainMicrotasks();
  const fr = stayCoreLo("FR", SC.FR), us = stayCoreLo("US", SC.US), au = stayCoreLo("AU", SC.AU), share = STAY_FIT.coreShare, kept = {};
  for (const k of KEYS) kept[k] = JSON.stringify(stayCoreLo(k, SC[k]));
  STAY_FIT.coreShare = 0;
  let byShare;
  try { byShare = KEYS.filter((k) => JSON.stringify(stayCoreLo(k, SC[k])) !== kept[k]); } finally { STAY_FIT.coreShare = share; }
  return { fr: [fr.length > 2, fr.every((p) => p[1] > 40)], us: [us.length > 2, us.every((p) => p[0] > -130 && p[1] > 24)],
    au: Math.min(...au.map((p) => p[1])) < -42, byShare, share, km2: STAY_FIT.coreKm2 }; });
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
ok(r.get("lru") == [True, False, True, True],
   "lru: 3 guide layers kept, the least recently asked dropped first (AW, BB, GG, AW, SG asked: AW %s, BB %s, GG %s, SG %s)"
   % tuple(((r.get("lru") or []) + [None] * 4)[:4]))
ok(r.get("lru_url") == ["/geo/g/%s.json?v=%s" % (k, gv) for k in ("AW", "BB", "GG", "SG")],
   "lru: vgLayer(\"g:\" + KEY) asks once for /geo/g/KEY.json?v=GEO_DATA_V (%s)" % r.get("lru_url"))
ok(r.get("fallback_core") == [True, True],
   "fallback_core: stayCoreLo on 'lo': Portugal without the Azores or Madeira (all east of 10W), England's its spots (%s)"
   % r.get("fallback_core"))
fr_ = r.get("fallback_rules") or {}
ok(fr_.get("fr") == [True, True] and fr_.get("us") == [True, True] and fr_.get("au") is True,
   "fallback_rules: the 800 km rule on 'lo': France's core north of 40N (no French Guiana), the US's east of 130W and north"
   " of 24N (no Alaska, no Hawaii); the 1,000 km2 floor: Australia's reaches Tasmania (%s)" % {k: fr_.get(k) for k in ("fr", "us", "au")})
ok(fr_.get("share") == bg.GUIDE["core_share"] and fr_.get("km2") == bg.GUIDE["core_km2"] and fr_.get("byShare") == [],
   "fallback_rules: STAY_FIT's coreShare and coreKm2 are build_geo's (%s, %s); no 'lo' core changes without the filter (110m"
   " has no islet under 1%% and 1,000 km2 within 800 km of a spot: the build's test_geo_data holds it) (%s)"
   % (fr_.get("share"), fr_.get("km2"), fr_.get("byShare")))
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
// (B1-2 gate 1: Egypt's 480x300 box lies inside the limb's clear middle, so its base draws no decoration front: the rim
// and the limb are checked on a view whose box reaches the limb, Canada's shape on 'lo', through vgComposite as the base is)
T("base_eg", () => { mountSync("EG", 480, 300); const b = _sg.base.ops, d = vgDrawn(b);
  const rc = vgRecCanvas(960, 600); vgComposite(rc, { lon: -95, lat: 60, r: 384, cx: 240, cy: 150, w: 480, h: 300 }, vgLayerNow("lo"), { highlight: new Set(["CA"]), hlLine: 1.5, graticule: false, gloss: false, rimMax: 4, tiny: "none", slot: "t-rim", scale: 2 });
  const rd = vgDrawn(rc.ops); _vgDecor.delete("t-rim");
  return { hl: highlightFillCodes(b), outline: outlineWidth(b), grat: hasGraticule(b), gloss: d.some((x) => hasGloss(x.ops)), front: d.filter((x) => rimWidth(x.ops) > 0).length,
           rim: Math.max(...rd.map((x) => rimWidth(x.ops))), rimGloss: rd.some((x) => hasGloss(x.ops)), water: [lakeFills(b) > 0, riverStrokes(b) > 0] }; });
T("base_facts", () => ({ layer: _sg.layer && _sg.layer.name, dom: boxCanvases().map((c) => c === _sg.base ? "base" : c === _sg.ov ? "ov" : "?"), size: boxCanvases().map((c) => [c.width, c.height, c.style.width, c.style.height]),
  drawn: HOST.box.dataset.drawn, iso: HOST.box.dataset.iso, on: boxCanvases().map((c) => c.classList.contains("on")), view: [_sg.view.w, _sg.view.h],
  same: near(_sg.view, stayFitView(_sg.layer.wg.core, SC.EG, 480, 300)), pins: _sg.pins.map((p) => [p.members, p.on]), urls: vgFetched.filter((u) => /\/geo\/g\//.test(u)),
  decor: _vgDecor.has("stay"), ratio: +(canvasPx({ dom: boxCanvases(), slot: "stay" }) / (480 * 300 * 4)).toFixed(3) }));
T("tap_overlay_only", () => { const n = _sg.base.ops.length, m = _sg.ov.ops.length, b0 = _sg.base.ops, o0 = _sg.ov.ops; chipTap(1);
  return [_sg.base.ops.length === n, _sg.ov.ops.length > m, _sg.base.ops === b0 && _sg.ov.ops !== o0, _sg.pins.filter((p) => p.on).map((p) => p.members), HOST.box === _sg.box]; });
T("guide_fail", () => { vgFailFetch("/geo/g/"); fresh(); mountSync("GB-SCT", 480, 300); vgServeFiles({ "/geo/g/": GEO + "g/" });
  return [_sg.layer.name, near(_sg.view, stayFitView(stayCoreLo("GB-SCT", SC["GB-SCT"]), SC["GB-SCT"], 480, 300)), highlightFillCodes(_sg.base.ops)]; });
T("guide_fail_pins", () => [_sg.pins.length, SC["GB-SCT"].length, HOST.box.dataset.drawn]);
// (each failed file asked for once by the mount: B1-2 review 1; 'lo' for a failed guide file only once d3 is in)
const srcs = (n0) => vgScripts.slice(n0).map((x) => String(x.src).split("?")[0]);
T("d3_fail", () => { delete window.d3g; _vgReq = null; _vgLayerP.clear(); _vgLayerOk.clear(); const n0 = vgScripts.length;
  const r = [mountSync("EG", 480, 300, { throws: false, failScripts: true }), boxOps()]; window.__d3s = srcs(n0); return r; });
T("d3_fail_facts", () => ({ drawn: HOST.box.dataset.drawn || null, canvases: boxCanvases().length, errors: vgErrors.slice(), req: _vgReq, scripts: window.__d3s }));
window.d3g = vgWrapD3(vgD3);
T("vg_fail", () => { _vgReq = null; _vgLayerP.clear(); _vgLayerOk.clear(); window.vgLazyOk = false; const n0 = vgScripts.length;
  try { const r = mountSync("EG", 480, 300, { throws: false, failScripts: true });
    return { ran: r, scripts: srcs(n0), ops: boxOps(), canvases: boxCanvases().length, drawn: HOST.box.dataset.drawn || null, errors: vgErrors.slice(), req: _vgReq }; }
  finally { window.vgLazyOk = true; } });
vgLayer("lo"); drainMicrotasks();
T("late_file_ignored", () => { fresh(); vgHoldFetch("/geo/g/JP"); mount("JP"); mount("PT"); vgReleaseFetch("/geo/g/JP"); drainMicrotasks(); return [_sg.iso, drawnCountry(_sg.base.ops)]; });
T("lru_keeps_shown", () => { fresh(); mountSync("JP", 480, 300); ["g:AW", "g:BB", "g:GG"].forEach((n) => vgLayer(n)); drainMicrotasks(); chipTap(1); resizeBox(360, 240); vgRunTimers(150);
  return [_sg.layer.name, vgFetched.filter((u) => u.includes("/geo/g/JP")).length]; });
T("resize_quiet", () => { mountSync("PT", 480, 300); let n = 0; const p0 = vgPaintMap; vgPaintMap = function () { n++; return p0.apply(this, arguments); };
  const fit = () => [_sg.base, _sg.ov].map((c) => c.classList.contains("fit"));
  try { const c0 = [_sg.base.width, _sg.base.style.width], f0 = fit(); const steps = [];
    for (const w of [460, 440, 420, 400]) { resizeBox(w, 300); vgRunTimers(40); steps.push([n, _sg.base.width, _sg.base.style.width]); }
    const fw = fit(); vgRunTimers(150);
    return { c0, steps, after: [n, _sg.base.width, _sg.base.style.width, _sg.ov.width, _sg.view.w], key: _sg.baseKey.split("|").slice(2, 4), fit: [f0, fw, fit()] }; }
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
    const drawnNear = HOST.box.dataset.drawn || null;
    // a box let go before it came near (another country's box mounted): its observer disconnected, the new box its own
    fresh(); HOST = mkHost(mkBox(360, 240)); const n1 = seen.length; stayGlobeMount(HOST, "CL", SC.CL, 0); drainMicrotasks();
    const gone = HOST.box; gone.isConnected = false; HOST = mkHost(mkBox(360, 240)); stayGlobeMount(HOST, "JP", SC.JP, 0); drainMicrotasks();
    const drop = { first: seen[n1] && seen[n1].on, second: seen[n1 + 1] && seen[n1 + 1].on, n: seen.length - n1 };
    seen[n1 + 1].cb([{ isIntersecting: true, target: HOST.box }]); drainMicrotasks(); vgFrames(2); drop.jp = HOST.box.dataset.drawn || null; drop.iso = _sg.iso;
    // not a phone: at once
    window.matchMedia = mm; let wide = false; stayNear(mkBox(480, 300)).then(() => { wide = true; }); drainMicrotasks();
    return { before, far, near: done, margin: seen[0].o && seen[0].o.rootMargin, disc: !seen[0].on, asked, drawnEarly, drawn: drawnNear, wide, drop };
  } finally { window.matchMedia = mm; IntersectionObserver = io0; }
});
T("errors", () => vgErrors.slice());
"""

r11 = jsc_json(DRV11, SUBS, timeout=300)
ok("error" not in r11, "the Task 11 cases ran under jsc %s" % (r11.get("error", "")[:600]))
errs = {k: v["error"] for k, v in r11.items() if isinstance(v, dict) and "error" in v}
ok(not errs, "every Task 11 case ran %s" % (json.dumps(errs)[:1200] if errs else ""))
be = r11.get("base_eg") or {}
ok(be.get("hl") == ["EG"] and be.get("outline") == 1.5 and be.get("grat") is False and be.get("gloss") is False and be.get("front") == 0
   and isinstance(be.get("rim"), (int, float)) and 1 <= be["rim"] <= 4 and be.get("rimGloss") is False and be.get("water") == [True, True],
   "base_eg: EG's base from its guide file: the highlight EG, its outline 1.5 CSS px, no graticule, no gloss, no decoration front "
   "(its box inside the limb's clear middle), its lakes and rivers; a box that reaches the limb gets a rim of 1-4 px, no gloss (%s)" % be)
bf = r11.get("base_facts") or {}
ok(bf.get("layer") == "g:EG" and bf.get("dom") == ["base", "ov"] and bf.get("size") == [[960, 600, "480px", "300px"]] * 2
   and bf.get("drawn") == "globe" and bf.get("iso") == "EG" and bf.get("on") == [True, True] and bf.get("view") == [480, 300]
   and bf.get("same") is True and bf.get("urls") == ["/geo/g/EG.json?v=%s" % gv] and bf.get("decor") is False,
   "base_eg: the box holds two canvases, the base then the overlay, at 2x and the box's CSS size, faded in; data-drawn globe,"
   " data-iso EG; the view is stayFitView of the file's core; one request; the decoration not kept (%s)" % bf)
ok(bf.get("pins") and sorted(i for m, on in bf["pins"] for i in m) == list(range(len(SC["EG"]))) and [m for m, on in bf["pins"] if on] == [[0, 4]],
   "base_eg: every spot in one pin (Task 12: Giza and Cairo share one), the chosen one (0) in the green pin (%s)" % bf.get("pins"))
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
ok(df.get("drawn") is None and df.get("errors") == [] and df.get("req") is None and df.get("scripts") == ["/vendor/d3geo.js"],
   "d3_fail: no data-drawn, no error in a timer or frame, the next draw asks again; the mount asked for the failed"
   " d3geo.js once (%s)" % df)
vf = r11.get("vg_fail") or {}
ok(vf.get("ran") is True and vf.get("scripts") == ["/vg.js"] and vf.get("ops") == 0 and vf.get("canvases") == 0
   and vf.get("drawn") is None and vf.get("errors") == [] and vf.get("req") is None,
   "vg_fail: /vg.js failing (d3 in): asked for once by the mount, no throw, no canvas, no data-drawn (%s)" % vf)
ok(r11.get("late_file_ignored") == ["PT", "PT"],
   "late_file_ignored: Japan's file landing after Portugal's guide drew changes nothing (%s)" % r11.get("late_file_ignored"))
ok(r11.get("lru_keeps_shown") == ["g:JP", 1],
   "lru_keeps_shown: a chip tap and a resize redraw from the held layer after the LRU let it go, no second request (%s)"
   % r11.get("lru_keeps_shown"))
rq = r11.get("resize_quiet") or {}
st_ = rq.get("steps") or []
ok(rq.get("c0") == [960, "480px"] and len(st_) == 4 and all(s == [0, 960, "480px"] for s in st_)
   and rq.get("after") == [1, 800, "400px", 800, 400] and rq.get("key") == ["400", "300"]
   and rq.get("fit") == [[True, True], [False, False], [True, True]],
   "resize: a box narrowed in 4 steps 40 ms apart keeps its drawing as drawn (never stretched) and redraws once, at the"
   " new size, after 150 ms of quiet; the canvases at the box's top left (fit) when drawn at its size, centred while"
   " the new size waits (%s)" % rq)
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
   and sn.get("wide") is True and sn.get("drop") == {"first": False, "second": True, "n": 2, "jp": "globe", "iso": "JP"},
   "stayNear: on a phone (max-width 560px) only once the box is within 800 px (rootMargin), so the file and d3 wait; at"
   " once elsewhere; a box let go before it came near has its observer disconnected (%s)" % sn)
ok(r11.get("errors") == [], "no error thrown in a timer or a frame (%s)" % r11.get("errors"))

# dead code: the raster stay globe's view, pin fanning and leader lines are gone (app.js and vg.js)
SRC = read("public/app.js") + "\n" + read("public/vg.js")
dead = [n for n in ["SG_R_MAX", "stayGlobeView", "stayGlobePins", "SG_PIN_GAP"] if re.search(r"\b%s\b" % n, SRC)]
ok(dead == [], "dead_code: SG_R_MAX, stayGlobeView, stayGlobePins and SG_PIN_GAP are gone (%s)" % dead)
ok(not re.search(r"_gGeo", read("public/app.js")[read("public/app.js").find("function stayGlobePaint"):read("public/app.js").find("function guidePassport")]),
   "dead_code: Where to stay no longer saves and restores the raster geometry cache (_gGeo)")

# ---- Task 12: pins, shared pins, labels and the corner locator -----------------------------------------------
# measure(s, px): Plus Jakarta Sans 800's advances (scripts/geo/pjs800_widths.json, written once by
# scripts/dev/pjs_widths.mjs in headless Chrome: each character's advance at 100 px), summed and scaled to px.
WPATH = P("scripts", "geo", "pjs800_widths.json")
PJW = json.loads(read("scripts/geo/pjs800_widths.json")) if os.path.isfile(WPATH) else None
names_chars = sorted({c for k in KEYS for s in SC[k] for c in s["n"]} | set(" ·+…0123456789"))
ok(PJW is not None and PJW.get("px") == 100 and isinstance(PJW.get("w"), dict)
   and [c for c in names_chars if not isinstance(PJW["w"].get(c), (int, float)) or PJW["w"][c] <= 0] == []
   and "Plus Jakarta Sans" in PJW.get("font", "") and "800" in PJW.get("font", ""),
   "pjs800_widths.json: the 100 px advance of every character in the stay names plus \" ·+…0123456789\" (%d), in"
   " Plus Jakarta Sans 800 (%s)" % (len(names_chars), (PJW or {}).get("font")))
# XX_LONG: five made-up spots in Portugal with 30-character accented names
# (only characters the stay names use, so pjs800_widths.json measures them)
XX_NAMES = ["São Joãozinho da Ríbeira Lóngé", "Vila Növa de Îlçãö Ölmaütéñáüs", "Praia Dourada dos Pescadörés Î",
            "Serra da Estréla Cëntrål Ölto", "Ribeira Grandé de São Míguelü"]
XX_NAMES = [(n + "ãããããããããããããããããããããããããããããã")[:30] for n in XX_NAMES]
XX_LL = [[41.15, -8.61], [38.72, -9.14], [37.02, -7.93], [40.21, -8.43], [39.10, -7.60]]
XXLONG = {"spots": [{"ll": ll, "n": n} for ll, n in zip(XX_LL, XX_NAMES)], "core": []}
SUBS12 = dict(SUBS, WIDTHS=PJW, XXLONG=XXLONG)

DRV12 = PRELUDE + DOM + r"""
const PJW = WIDTHS, MISS = new Set();
const M = (s, px) => { let w = 0; for (const c of String(s)) { const a = PJW && PJW.w[c]; if (a == null) { MISS.add(c); w += 60; } else w += a; } return w * px / 100; };
const guideOf = (k) => (k === "XX_LONG" ? XXLONG : { spots: SC[k], core: WG[k].core });
function labelsFor(k, w, h, px, meas) { const g = guideOf(k), v = stayFitView(g.core, g.spots, w, h), pins = stayPins(g.spots, v, 0);
  const r = stayLabels(pins, g.spots, 0, w, h, px, meas || M); return { labels: r.labels, dropped: r.dropped, pins, w, h }; }
// the drawn dots' outer radii (the ring's outer edge): unchosen 4.5 + 1.5 / 2, chosen 6.5 + 2.5 / 2
const DOT = (p) => (p.on ? 7.75 : 5.25);
function rectProblems(r, w, h, k) {
  const out = [], L = r.labels;
  L.forEach((a, i) => {
    if (!(a.w > 0 && a.h > 0) || a.x < 6 - 1e-9 || a.y < 6 - 1e-9 || a.x + a.w > w - 6 + 1e-9 || a.y + a.h > h - 6 + 1e-9) out.push([k, w, "out", a.text, +a.x.toFixed(1), +a.y.toFixed(1), +a.w.toFixed(1), +a.h.toFixed(1)]);
    for (let j = i + 1; j < L.length; j++) { const b = L[j]; if (a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h) out.push([k, w, "overlap", a.text, b.text]); }
    for (const p of r.pins) { const nx = Math.max(a.x, Math.min(p.x, a.x + a.w)), ny = Math.max(a.y, Math.min(p.y, a.y + a.h)); if (Math.hypot(nx - p.x, ny - p.y) < DOT(p)) out.push([k, w, "dot", a.text, p.members]); }
  });
  return out;
}
const names = (k, w, h) => stayPins(SC[k], stayFitView(WG[k].core, SC[k], w, h), 0).map((p) => p.members.map((i) => SC[k][i].n));
T("eg_shared", () => names("EG", 480, 300)); T("jp_shared", () => names("JP", 480, 300));
T("pin_shape", () => { const v = stayFitView(WG.EG.core, SC.EG, 480, 300), pins = stayPins(SC.EG, v, 4), g = pins.find((p) => p.members.length === 2);
  const q = [0, 4].map((i) => globeProject(SC.EG[i].ll[1], SC.EG[i].ll[0], v));
  return { keys: Object.keys(pins[0]).sort(), on: pins.filter((p) => p.on).map((p) => p.members), mean: g ? [Math.abs(g.x - (q[0][0] + q[1][0]) / 2) < 1e-9, Math.abs(g.y - (q[0][1] + q[1][1]) / 2) < 1e-9] : null,
    order: pins.map((p) => p.members[0]) }; });
// single-link: three spots 20 px apart in a row (A-B, B-C under 24, A-C 40) make one pin; a fourth 24 px from C its own
T("single_link", () => { const v = { lon: 0, lat: 0, r: 1000, cx: 240, cy: 150, w: 480, h: 300 };
  const at = (px) => ({ ll: [0, Math.asin(px / 1000) * 180 / Math.PI], n: "p" + px }); const sp = [at(0), at(20), at(40), at(64.2)];
  return stayPins(sp, v, 3).map((p) => [p.members, p.on]); });
T("label_text", () => { const p = { members: [0, 4] }; return [stayLabelText(p, SC.EG, 0, 999, 13, M), stayLabelText(p, SC.EG, 4, 999, 13, M),
  stayLabelText(p, SC.EG, 0, 60, 13, M), stayLabelText({ members: [0, 1, 2] }, SC.JP, 9, 999, 13, M)]; });
T("label_cut", () => { const sp = XXLONG.spots, t1 = stayLabelText({ members: [0] }, sp, 0, 120, 13, M), t2 = stayLabelText({ members: [1, 2] }, sp, 2, 120, 13, M);
  return [t1, M(t1, 13) <= 120, /…$/.test(t1), t2, M(t2, 13) <= 120, /… \+1$/.test(t2), t2.indexOf(sp[2].n.slice(0, 4)) === 0]; });
T("budget", () => [[480, 300, 13], [565, 300, 13], [360, 240, 12]].map(([w, h, px]) => KEYS.filter((k) => labelsFor(k, w, h, px).dropped > 0)));
T("in_box", () => KEYS.flatMap((k) => SHAPES.map(([w, h]) => rectProblems(labelsFor(k, w, h, w <= 360 ? 12 : 13), w, h, k))).flat().slice(0, 5));
T("max_w", () => KEYS.flatMap((k) => SHAPES.flatMap(([w, h]) => labelsFor(k, w, h, w <= 360 ? 12 : 13).labels.filter((l) => l.w > 0.46 * w + 1e-9).map((l) => [k, w, l.text, +l.w.toFixed(1)]))).slice(0, 5));
T("chosen_first", () => { const out = []; for (const k of ["EG", "JP", "PT", "SG", "MX", "ID"]) for (let i = 0; i < SC[k].length; i++) {
  const v = stayFitView(WG[k].core, SC[k], 480, 300), pins = stayPins(SC[k], v, i), r = stayLabels(pins, SC[k], i, 480, 300, 13, M), on = r.labels.filter((l) => l.pin.on);
  if (on.length !== 1 || on[0].text.indexOf(SC[k][i].n.slice(0, 6)) !== 0) out.push([k, i, on.map((l) => l.text)]); } return out; });
// the chosen pin's label is placed before the others (B1-2 review 1): two pins 15 px apart, the unchosen first in chip
// order; chosen first, its pill takes its right side and the other label its left (chip order would swap them)
T("chosen_placed_first", () => { const sp = [{ n: "Alpha", ll: [0, 0] }, { n: "Beta", ll: [0, 0] }];
  const pins = [{ x: 200, y: 135, members: [0], on: false }, { x: 200, y: 150, members: [1], on: true }];
  return stayLabels(pins, sp, 1, 480, 300, 13, M).labels.map((l) => [l.text, l.pin.on, +l.x.toFixed(2), +(l.x + l.w).toFixed(2)]); });
// every label 3 px clear of its own pin's dot (stayDotR + STAY_PIN.gap from its centre: the chosen pill touched its
// 7.75 px ring at 8 px), every guide at the 5 shapes: the smallest clearance and where
T("label_gap", () => { let min = Infinity, at = null;
  for (const k of KEYS) for (const [w, h] of SHAPES) for (const l of labelsFor(k, w, h, w <= 360 ? 12 : 13).labels) {
    const p = l.pin, nx = Math.max(l.x, Math.min(p.x, l.x + l.w)), ny = Math.max(l.y, Math.min(p.y, l.y + l.h)), c = Math.hypot(nx - p.x, ny - p.y) - DOT(p);
    if (c < min) { min = c; at = [k, w, l.text, p.on]; } }
  return [+min.toFixed(3), at]; });
// the labels' own face: three FontFaces "PJS Map" (latin, latin-ext, vietnamese), weight 800, display swap, added once
T("faces", () => { const f0 = document.fonts, F0 = typeof FontFace === "function" ? FontFace : undefined, added = [];
  FontFace = function (fam, src, d) { this.family = fam; this.src = src; this.d = d || {}; };
  document.fonts = { add: (f) => added.push(f), check: () => true, load: () => Promise.resolve([]) };
  try { _sgFaces = false; fresh(); mountSync("JP", 480, 300); stayFaces();   // a paint adds them (stayFontWait), once
    return added.map((f) => [f.family, f.src, f.d.weight, f.d.display, f.d.unicodeRange]); }
  finally { document.fonts = f0; FontFace = F0; _sgFaces = false; _sgFontAsked.clear(); } });
function locWith(spec) {
  const w = 480, h = 300, S = 76, pins = [], labels = [], C = { bl: [30, 270], br: [450, 270], tr: [450, 30], tl: [30, 30] };
  for (const s of spec) {
    if (C[s]) pins.push({ x: C[s][0], y: C[s][1], members: [0], on: false });
    if (s === "all-full") for (const [x, y] of [[93, 208], [387, 208], [387, 92], [93, 92]]) pins.push({ x, y, members: [0], on: false });
    if (s === "all") for (const [x, y] of [[6, 240], [420, 240], [420, 6], [6, 6]]) labels.push({ x, y, w: 54, h: 54, text: "x" });
  }
  const l = stayLocator(pins, labels, w, h, S);
  return l ? (l.y > h / 2 ? "b" : "t") + (l.x < w / 2 ? "l" : "r") + (l.size !== S ? "@" + l.size : "") : null;
}
T("locator_order", () => [locWith([]), locWith(["bl"]), locWith(["bl", "br"]), locWith(["bl", "br", "tr"]), locWith(["all-full"]), locWith(["all"])]);
T("locator_rect", () => { const a = stayLocator([], [], 480, 300, 76), b = stayLocator([], [], 360, 240, 64), c = stayLocator([{ x: 30, y: 270, members: [0], on: false }], [], 480, 300, 76);
  return [a, b, c]; });
T("locator_clear_all", () => { const out = []; for (const k of KEYS) for (const [w, h] of SHAPES) { const r = labelsFor(k, w, h, w <= 360 ? 12 : 13), S = w <= 360 ? 64 : 76, l = stayLocator(r.pins, r.labels, w, h, S);
  if (!l) { out.push([k, w, "none"]); continue; }
  const X0 = l.x - 6, Y0 = l.y - 6, X1 = l.x + l.size + 6, Y1 = l.y + l.size + 6;
  if (l.x < 6 - 1e-9 || l.y < 6 - 1e-9 || l.x + l.size > w - 6 + 1e-9 || l.y + l.size > h - 6 + 1e-9) out.push([k, w, "out"]);
  if (r.pins.some((p) => p.x - 12 < X1 && X0 < p.x + 12 && p.y - 12 < Y1 && Y0 < p.y + 12)) out.push([k, w, "pin"]);
  if (r.labels.some((b) => b.x < X1 && X0 < b.x + b.w && b.y < Y1 && Y0 < b.y + b.h)) out.push([k, w, "label"]); }
  return { bad: out.filter((x) => x[2] !== "none").slice(0, 5), none: out.filter((x) => x[2] === "none").map((x) => x[0] + "@" + x[1]) }; });
T("labels_long_names", () => rectProblems(labelsFor("XX_LONG", 360, 240, 12, (s, px) => 0.62 * px * s.length * 1.1), 360, 240, "XX_LONG"));
T("labels_long_facts", () => { const r = labelsFor("XX_LONG", 360, 240, 12, (s, px) => 0.62 * px * s.length * 1.1); return { n: r.labels.length, dropped: r.dropped, texts: r.labels.map((l) => l.text), on: r.labels.filter((l) => l.pin.on).length }; });
T("missing_chars", () => [...MISS]);

// the overlay as drawn (EG at 480x300@2): pins, labels in Plus Jakarta Sans 800, the chosen label a white pill with
// green text drawn last, the others white with a dark halo; no leader lines; the corner globe (globeBadge) at _sg.loc
window.devicePixelRatio = 2; vgLayer("lo"); drainMicrotasks();
const opsOf = (cv) => cv.ops.map((o, i) => [o, vgStateAt(cv.ops, i) || {}]);
T("overlay_eg", () => { mountSync("EG", 480, 300); const ops = opsOf(_sg.ov), txt = ops.filter(([o]) => /^fillText\(/.test(o)), halo = ops.filter(([o]) => /^strokeText\(/.test(o));
  const on = _sg.labels.find((l) => l.pin.on), lastText = txt.length ? txt[txt.length - 1] : null;
  return { labels: _sg.labels.map((l) => [l.text, l.pin.on]), fonts: [...new Set(txt.map(([, s]) => s.font))], fill: [...new Set(txt.map(([, s]) => s.fillStyle))],
    last: lastText && [lastText[0].indexOf(on ? on.text : "\u0000") >= 0, lastText[1].fillStyle], halo: [...new Set(halo.map(([, s]) => s.strokeStyle + "/" + s.lineWidth))],
    haloN: halo.length, textN: txt.length, lines: _sg.ov.ops.filter((o) => /^lineTo\(/.test(o)).length,
    loc: _sg.loc, img: _sg.ov.ops.filter((o) => /^drawImage\(/.test(o)), dropped: _sg.pins.length - _sg.labels.length,
    // the pins' dots: [radius, the ring's width, fill] (B1-2 review 2: nothing pinned the radii)
    dots: ops.map(([o], i) => [o, i]).filter(([o]) => /^arc\([^,]+,[^,]+,[^,]+,0,6\.28\)$/.test(o))
      .map(([o, i]) => { const st = ops.slice(i).find(([q]) => /^stroke\(/.test(q)); const fl = ops.slice(i).find(([q]) => /^fill\(/.test(q));
        return [+o.split(",")[2], st ? st[1].lineWidth : null, fl ? fl[1].fillStyle : null]; }), pinN: _sg.pins.length }; });
T("overlay_px13", () => { const F = (_sg.ov.ops.find((o) => /^font=/.test(o)) || ""); return F; });
// the light and the corner globe built at mount, each in a timer task of its own while the guide file loads; the
// first draw builds neither (B1-2 review 2: about 15 and 14 ms of the first draw at 4x CPU)
T("prebuilt", () => { fresh(); _sg.iso = ""; _gBadges.clear(); _vgShadeCv = null; const s0 = vgShadeBuilds; vgHoldFetch("/geo/g/EG");
  HOST = mkHost(mkBox(480, 300)); stayGlobeMount(HOST, "EG", SC.EG, 0); drainMicrotasks();   // mount(), without its frames (they run timers)
  const sync = { shade: vgShadeBuilds - s0, badge: _gBadges.size }; vgRunTimers(0);
  const mid = { shade: vgShadeBuilds - s0, shadePx: _vgShadeCv && _vgShadeCv.width, want: wlgShadePx(480, 300, 2), badge: [..._gBadges.keys()], drawn: HOST.box.dataset.drawn || null };
  const s1 = vgShadeBuilds, b1 = _gBadges.size; vgReleaseFetch("/geo/g/EG"); drainMicrotasks(); vgFrames(2); vgRunTimers(200);
  return { sync, mid, paint: { shade: vgShadeBuilds - s1, badge: _gBadges.size - b1, drawn: HOST.box.dataset.drawn || null } }; });
// before 'lo' (world.geojson) is in, globeBadge is null: no corner globe; 'lo' landing redraws the overlay alone with it
T("locator_world_late", () => { const w0 = worldGeo; worldGeo = null; _worldReq = null; _gBadges.clear(); fresh(); _vgLayerP.delete("lo"); _vgLayerOk.delete("lo");
  vgServeFiles({ "/world.geojson": WORLD }); vgHoldFetch("/world.geojson");
  mountSync("PT", 480, 300); const before = { loc: _sg.loc, img: _sg.ov.ops.filter((o) => /^drawImage\(/.test(o)).length, drawn: HOST.box.dataset.drawn };
  const b0 = _sg.base.ops; vgReleaseFetch("/world.geojson"); drainMicrotasks(); vgFrames(2);
  return { before, after: { loc: !!_sg.loc, img: _sg.ov.ops.filter((o) => /^drawImage\(/.test(o)).length, baseSame: _sg.base.ops === b0, world: !!worldGeo }, w0: !!w0 }; });
// a late font: fallback labels first, one overlay redraw when it lands (document.fonts faked)
T("font_late", () => {
  let res = null, loads = [], checks = 0; const f0 = document.fonts;
  document.fonts = { check: (f, t) => { checks++; return false; }, load: (f, t) => { loads.push([f, t.length > 0]); return new Promise((r) => { res = r; }); } };
  try {
    fresh(); let n = 0; const o0 = stayOverlay; stayOverlay = function () { n++; return o0.apply(this, arguments); };
    try { mountSync("JP", 480, 300); const first = n, late = _sg.fontLate; chipTap(1); const afterTap = n; res([]); drainMicrotasks(); vgFrames(2); const afterLoad = n;
      chipTap(2); vgFrames(2); return { first, late, afterTap, afterLoad, end: n, loads, lateAfter: _sg.fontLate }; }
    finally { stayOverlay = o0; }
  } finally { document.fonts = f0; }
});
T("errors12", () => vgErrors.slice());
"""

r12 = jsc_json(DRV12, SUBS12, timeout=400)
ok("error" not in r12, "the Task 12 cases ran under jsc %s" % (r12.get("error", "")[:600]))
errs = {k: v["error"] for k, v in r12.items() if isinstance(v, dict) and "error" in v}
ok(not errs, "every Task 12 case ran %s" % (json.dumps(errs)[:1500] if errs else ""))
egs = r12.get("eg_shared") if isinstance(r12.get("eg_shared"), list) else []
ok(["Giza", "Cairo"] in egs and all([n] in egs for n in ("Luxor", "Aswan", "Hurghada")),
   "eg_shared: Giza and Cairo share a pin (chip order), Luxor, Aswan and Hurghada each their own at 480x300 (%s)" % egs)
jps = r12.get("jp_shared") if isinstance(r12.get("jp_shared"), list) else []
ok(["Kyoto", "Osaka"] in jps and ["Tokyo", "Hakone"] in jps and ["Hokkaido"] in jps,
   "jp_shared: {Kyoto, Osaka} and {Tokyo, Hakone} share pins, Hokkaido its own (%s)" % jps)
ps = r12.get("pin_shape") or {}
ok(ps.get("keys") == ["members", "on", "x", "y"] and ps.get("on") == [[0, 4]] and ps.get("mean") == [True, True]
   and ps.get("order") == sorted(ps.get("order") or []),
   "stayPins: {x, y, members, on}, the shared pin at its members' mean, on = holds the chosen spot (Cairo, 4), pins in"
   " chip order (%s)" % ps)
ok(r12.get("single_link") == [[[0, 1, 2], False], [[3], True]],
   "stayPins: single-link groups under 24 CSS px (0-20-40 one pin, a spot 24.2 px on its own) (%s)" % r12.get("single_link"))
ok(r12.get("label_text") == ["Giza · Cairo", "Cairo · Giza", "Giza +1", SC["JP"][0]["n"] + " +2"],
   "label_text: the chosen member first; two names joined by \" · \" when they fit, else \"Giza +1\"; three or more"
   " \"Kyoto +2\" (%s)" % r12.get("label_text"))
lc = r12.get("label_cut") or []
ok(len(lc) == 7 and lc[1] is True and lc[2] is True and lc[4] is True and lc[5] is True and lc[6] is True,
   "label_text: over maxW the name is cut with \"…\" (a shared pin keeps its \" +1\"), within maxW (%s)" % lc)
bud = r12.get("budget") if isinstance(r12.get("budget"), list) else [None, None, None]
ok(len(bud) == 3 and bud[0] == [] and bud[1] == [] and isinstance(bud[2], list) and len(bud[2]) <= 5,
   "budget: no dropped label at 480x300 or 565x300 (13px), at most 5 guides with one at 360x240 (12px) (%s)" % bud)
ok(r12.get("in_box") == [], "in_box: every label 6 px inside the box, none on another, none over a dot, every guide x 5 box"
   " shapes (%s)" % r12.get("in_box"))
ok(r12.get("max_w") == [], "labels at most 46%% of the box wide (%s)" % r12.get("max_w"))
ok(r12.get("chosen_first") == [], "the chosen spot's label is always placed, naming it first (EG, JP, PT, SG, MX, ID, every"
   " chip) (%s)" % r12.get("chosen_first"))
cpf = r12.get("chosen_placed_first") if isinstance(r12.get("chosen_placed_first"), list) else []
ok(len(cpf) == 2 and cpf[0][:2] == ["Beta", True] and cpf[0][2] >= 200 + 7.75 + 3 - 1e-6 and cpf[1][:2] == ["Alpha", False]
   and cpf[1][3] <= 200 - 5.25 - 3 + 1e-6,
   "chosen_placed_first: the chosen pin's label placed first (its right side), the unchosen one's then on its left (%s)" % cpf)
lg = r12.get("label_gap") or [None, None]
ok(isinstance(lg[0], (int, float)) and lg[0] >= 3 - 1e-6,
   "label_gap: every label at least 3 px clear of its own pin's dot, every guide at the 5 shapes (smallest %s at %s)" % tuple(lg))
JK = read("public/fonts/jakarta.css")
jk800 = {m.group(1): (m.group(2), m.group(3).strip()) for m in re.finditer(
    r"/\* ([a-z-]+) \*/\s*@font-face \{[^}]*font-weight: 800;[^}]*src: url\(/fonts/([^)]+)\.woff2\)[^}]*unicode-range: ([^;]+);", JK)}
want_faces = [["PJS Map", "url(/fonts/%s.woff2) format('woff2')" % jk800[n][0], "800", "swap", jk800[n][1]]
              for n in ("latin", "latin-ext", "vietnamese") if n in jk800]
fc_ = r12.get("faces") if isinstance(r12.get("faces"), list) else []
ok(len(want_faces) == 3 and sorted(fc_) == sorted(want_faces)
   and all(os.path.isfile(P("public", "fonts", jk800[n][0] + ".woff2")) for n in ("latin", "latin-ext", "vietnamese")),
   "faces: the labels' own face \"PJS Map\": jakarta.css's 800 latin, latin-ext and vietnamese files and ranges, weight 800,"
   " display swap, added once (%s)" % fc_)
lo_ = r12.get("locator_order") if isinstance(r12.get("locator_order"), list) else []
ok(len(lo_) == 6 and lo_[:4] == ["bl", "br", "tr", "tl"] and lo_[4] in ("bl@67", "bl@59") and lo_[5] is None,
   "locator_order: bottom-left, bottom-right, top-right, top-left; every corner blocked: x0.88 (at most twice); else"
   " none (%s)" % lo_)
lr = r12.get("locator_rect") or []
ok(lr == [{"x": 6, "y": 218, "size": 76}, {"x": 6, "y": 170, "size": 64}, {"x": 398, "y": 218, "size": 76}],
   "stayLocator: {x, y, size}, 6 px inset (480x300: 6,218 at 76; 360x240: 6,170 at 64; bottom-left taken: 398,218) (%s)" % lr)
lca = r12.get("locator_clear_all") or {}
ok(lca.get("bad") == [] and isinstance(lca.get("none"), list),
   "locator: wherever it goes (every guide x 5 shapes) it stays 6 px inside, its square + 6 px clear of every pin's 24 px"
   " target and every label (%s; left out: %d %s)" % (lca.get("bad"), len(lca.get("none") or []), (lca.get("none") or [])[:8]))
ok(r12.get("labels_long_names") == [], "labels_long_names: 30-character accented names at 360x240 (12px, wide glyphs) cut"
   " with \"…\", 6 px inside, no overlaps, none over a dot (%s)" % r12.get("labels_long_names"))
lf = r12.get("labels_long_facts") or {}
ok(lf.get("on") == 1 and all(t.endswith("…") or "+" in t for t in lf.get("texts", [])),
   "labels_long_names: the chosen one drawn, every text cut (%s)" % lf)
ok(r12.get("missing_chars") == [], "every character measured from pjs800_widths.json (missing: %s)" % r12.get("missing_chars"))
ov = r12.get("overlay_eg") or {}
F13 = '800 13px "PJS Map", "Plus Jakarta Sans", system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif'
ok(ov.get("labels") and ["Giza · Cairo", True] in ov["labels"] and len(ov["labels"]) == 4 and ov.get("dropped") == 0,
   "overlay_eg: four labels, the chosen pin's \"Giza · Cairo\" (%s)" % ov.get("labels"))
ok(ov.get("fonts") == [F13] and set(ov.get("fill") or []) == {"#fff", "#0a7d28"} and ov.get("last") == [True, "#0a7d28"]
   and ov.get("halo") == ["rgba(6,26,52,.8)/3"] and ov.get("haloN") == ov.get("textN", 0) - 1 and ov.get("lines") == 0,
   "overlay_eg: labels in Plus Jakarta Sans 800 13px, the unchosen white with a 3 px rgba(6,26,52,.8) halo, the chosen"
   " last in green (#0a7d28) on its white pill; no leader lines (%s)" % {k: ov.get(k) for k in ("fonts", "fill", "last", "halo", "haloN", "textN", "lines")})
loc = ov.get("loc") or {}
img = ov.get("img") or []
ok(loc and len(img) == 1 and re.search(r"^drawImage\(<o:152x152#\d+>,%s,%s,76,76\)$" % (loc.get("x"), loc.get("y")), img[0] or ""),
   "overlay_eg: the corner globe (globeBadge(EG, 76) at 2x) drawn once at _sg.loc (%s, %s)" % (loc, img))
dots = ov.get("dots") or []
ok(len(dots) == ov.get("pinN") and dots[-1:] == [[6.5, 2.5, "#0a7d28"]] and dots[:-1] == [[4.5, 1.5, "#fff"]] * (len(dots) - 1),
   "overlay_eg: the pins' dots: unchosen 9 px white in a 1.5 px ring, the chosen (drawn last) 13 px green in a 2.5 px"
   " ring (%s)" % dots)
pb = r12.get("prebuilt") or {}
ok(pb.get("sync") == {"shade": 0, "badge": 0} and pb.get("mid", {}).get("shade") == 1 and pb.get("mid", {}).get("shadePx") == pb.get("mid", {}).get("want")
   and pb.get("mid", {}).get("badge") == ["EG|2|76"] and pb.get("mid", {}).get("drawn") is None
   and pb.get("paint") == {"shade": 0, "badge": 0, "drawn": "globe"},
   "prebuilt: the light (at the box's wlgShadePx) and the corner globe (EG, 76 px at 2x) built in the mount's own timer"
   " tasks while the guide file is held, none in the mount's task; the first draw builds neither (%s)" % pb)
la = r12.get("locator_world_late") or {}
ok(la.get("before") == {"loc": None, "img": 0, "drawn": "globe"} and la.get("after") == {"loc": True, "img": 1, "baseSame": True, "world": True},
   "locator: while world.geojson is out (globeBadge null) the map and pins draw without it; 'lo' landing redraws the"
   " overlay alone with it (%s)" % la)
fl = r12.get("font_late") or {}
ok(fl.get("first") == 1 and fl.get("late") is True and fl.get("afterTap") == 2 and fl.get("afterLoad") == 3 and fl.get("end") == 4
   and len(fl.get("loads") or []) == 1 and (fl.get("loads") or [[None]])[0][0] == '800 13px "PJS Map"' and fl.get("lateAfter") is False,
   "font_late: the font not in yet: labels drawn in the fallback, document.fonts.load asked once, one overlay redraw when"
   " it lands (%s)" % fl)
ok(r12.get("errors12") == [], "no error thrown in a timer or a frame (%s)" % r12.get("errors12"))

# B1-3 Task 15: the corner globe is globeBadge's vector badge, drawn from 'lo' (built here from the world.geojson
# already in: no request). locator_after_lo, a run of its own ('lo' not built yet; only /geo/g/ served): Egypt's block
# mounts, its guide file and 'lo' land in whatever order, and the overlay ends with the corner globe drawn at _sg.loc:
# a 152 px badge (76 at 2x) whose own ops fill Egypt in the site green (vector, not the raster's pixels).
DRV12B = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/g/": GEO + "g/"}); vgRecOn();
drainMicrotasks(); vgFetched.length = 0; window.devicePixelRatio = 2;
const SC = JSON.parse(read(STAY));
""" + DOM + r"""
const badgeDrawn = (ops) => { const imgs = ops.filter((o) => /^drawImage\(/.test(o)), b = vgDrawn(ops).filter((c) => c.width === 152 && c.height === 152);
  return imgs.length === 1 && b.length === 1 && highlightFillCodes(b[0].ops).join() === "EG"; };
T("locator_after_lo", () => { mountSync("EG", 480, 300); drainMicrotasks(); return [!!_sg.loc, badgeDrawn(_sg.ov.ops)]; });
T("lo_asked", () => [!!vgLayerNow("lo"), vgFetched.filter((u) => u.indexOf("/geo/g/") !== 0)]);
T("errors12b", () => vgErrors.slice());
"""
r12b = jsc_json(DRV12B, SUBS12, timeout=200)
ok(r12b.get("locator_after_lo") == [True, True] and r12b.get("lo_asked") == [True, []] and r12b.get("errors12b") == [],
   "locator_after_lo: 'lo' not built when Egypt's block mounts: once it and the guide file are in, the overlay holds the"
   " corner globe at _sg.loc, the vector badge (Egypt one green fill, 152 px); 'lo' built from the world already in, no"
   " other request (%s, %s, %s)" % (r12b.get("locator_after_lo") or r12b.get("error"), r12b.get("lo_asked"), r12b.get("errors12b")))

# ---- Task 13: tapping a pin chooses its place (Doug's Q2) ------------------------------------------------------
# renderGuideStay under jsc as test_hostelworld_link runs it (its host the harness's #guideStay stub, the files in
# hand, every government clear); the pins' click and cursor on a mounted box (DOM above).
SUBS13 = dict(SUBS, HWCP=P("public/hw-cities.json"))
DRV13 = PRELUDE + DOM + r"""
const HWCJ = JSON.parse(read(HWCP)), stayHost = () => document.getElementById("guideStay");
function renderEG() { _stayCoords = SC; _hwCities = HWCJ; _hwFailed = false; guideNoBookings = () => false; ensureBookingsKnown = () => Promise.resolve(null);
  ccGuideIso = "EG"; _staySpotIso = null; _staySpotIdx = 0; renderGuideStay("EG"); drainMicrotasks(); }
const bookingHref = () => { const m = /href="(https:\/\/www\.stay22\.com\/allez\/booking\?[^"]*)"/.exec(stayHost().innerHTML); return m ? m[1] : null; };
const hostelworldHref = () => { const m = /href="(https:\/\/hostelworld\.prf\.hn\/[^"]*)"/.exec(stayHost().innerHTML); return m ? decodeURIComponent(m[1]) : null; };
const pressedChip = () => [...stayHost().innerHTML.matchAll(/<button[^>]*aria-pressed="true"[^>]*data-si="(\d+)"/g)].map((m) => m[1]);
const chipHandlerSrc = () => { const s = renderGuideStay.toString(), a = s.indexOf('querySelectorAll(".staychip")'); return a < 0 ? "" : s.slice(a, s.indexOf("}));", a)); };
T("q2_cycle", () => { let i = 1; const seq = []; for (let n = 0; n < 3; n++) { i = stayTapNext([0, 4], i); seq.push(i); } return [seq, stayTapNext([2], 0), stayTapNext([2], 2)]; });
T("hit", () => { const P = [{ x: 100, y: 100 }, { x: 130, y: 100 }]; return [stayHit(P, 112, 100), stayHit(P, 118.5, 100), stayHit(P, 100, 118.5), stayHit(P, 100, 117.9)]; });
// exactly 18 px is a hit (<=), on either pin (B1-2 review 2)
T("hit_edge", () => { const P = [{ x: 100, y: 100 }, { x: 130, y: 100 }]; return [stayHit(P, 100, 118), stayHit(P, 148, 100), stayHit(P, 130, 82.0001), stayHit(P, 82, 100)]; });
T("links_follow", () => { renderEG(); stayPick("EG", 1, false); drainMicrotasks(); return [bookingHref(), hostelworldHref(), pressedChip(), _staySpotIdx]; });
T("chip_path", () => /stayPick\(iso,/.test(chipHandlerSrc()) && !/_staySpotIdx\s*=/.test(chipHandlerSrc()));
// the box's click: the pin under it (the overlay's own rect: the canvases sit centred in the box), its next place
window.devicePixelRatio = 2; vgLayer("lo"); drainMicrotasks();
T("pin_click", () => {
  const p0 = stayPick, calls = []; stayPick = function (iso, i, rf) { calls.push([iso, i, rf]); };
  try {
    mountSync("EG", 480, 300); _staySpotIdx = 0; const box = HOST.box, at = (n) => _sg.pins.find((p) => p.members.indexOf(SC.EG.findIndex((s) => s.n === n)) >= 0);
    _sg.ov.getBoundingClientRect = () => ({ left: 100, top: 50, right: 580, bottom: 350, width: 480, height: 300 });
    const fire = (x, y) => vgFire(box, "click", { clientX: 100 + x, clientY: 50 + y, target: _sg.ov });
    const g = at("Giza"), l = at("Luxor"), evs = [];
    evs.push(fire(g.x + 3, g.y - 2)); evs.push(fire(l.x, l.y + 10)); evs.push(fire(5, 5));
    _staySpotIdx = 4; evs.push(fire(g.x, g.y));
    _staySpotIdx = 1; evs.push(fire(l.x, l.y));
    const old = box; mountSync("JP", 480, 300); evs.push(vgFire(old, "click", { clientX: 100 + g.x, clientY: 50 + g.y, target: old }));
    return { calls, prevented: evs.map((e) => !!e.defaultPrevented), listeners: ["touchstart", "touchmove", "pointerdown", "wheel"].map((t) => vgListeners(HOST.box, t).length),
      touchAction: HOST.box.style.touchAction || "" };
  } finally { stayPick = p0; }
});
// the cursor over a pin, with a mouse (hover: hover and pointer: fine) only
T("pin_cursor", () => {
  const mm = window.matchMedia, out = {};
  try {
    for (const fine of [true, false]) {
      window.matchMedia = (q) => ({ matches: fine && /\(hover: hover\) and \(pointer: fine\)/.test(q), addEventListener() {}, addListener() {} });
      mountSync("EG", 480, 300); const box = HOST.box, g = _sg.pins[0], seq = [];
      _sg.ov.getBoundingClientRect = () => ({ left: 0, top: 0, right: 480, bottom: 300, width: 480, height: 300 });
      vgFire(box, "pointermove", { clientX: g.x + 4, clientY: g.y, pointerType: "mouse" }); seq.push(box.style.cursor || "");
      vgFire(box, "pointermove", { clientX: 5, clientY: 5, pointerType: "mouse" }); seq.push(box.style.cursor || "");
      out[fine ? "mouse" : "touch"] = seq;
    }
  } finally { window.matchMedia = mm; }
  return out;
});
T("errors13", () => vgErrors.slice());
"""

r13 = jsc_json(DRV13, SUBS13, timeout=300)
ok("error" not in r13, "the Task 13 cases ran under jsc %s" % (r13.get("error", "")[:600]))
errs = {k: v["error"] for k, v in r13.items() if isinstance(v, dict) and "error" in v}
ok(not errs, "every Task 13 case ran %s" % (json.dumps(errs)[:1500] if errs else ""))
ok(r13.get("q2_cycle") == [[0, 4, 0], 2, 2],
   "q2_cycle: a shared pin's taps cycle its places in chip order, wrapping (Giza -> Cairo -> Giza); a single place stays"
   " (%s)" % r13.get("q2_cycle"))
ok(r13.get("hit") == [0, 1, -1, 0], "stayHit: the nearest pin within 18 px, else -1 (%s)" % r13.get("hit"))
ok(r13.get("hit_edge") == [0, 1, 1, 0], "stayHit: a tap exactly 18 px from a pin is that pin's (%s)" % r13.get("hit_edge"))
lf13 = r13.get("links_follow") if isinstance(r13.get("links_follow"), list) else [None] * 4
ok(isinstance(lf13[0], str) and "lat=25.69667&lng=32.64444" in lf13[0],
   "links_follow: stayPick(EG, 1) points Booking.com at Luxor (lat=25.69667&lng=32.64444) (%s)" % lf13[0])
ok(isinstance(lf13[1], str) and "/destination:https://www.hostelworld.com/hostels/africa/egypt/luxor/" in lf13[1],
   "links_follow: Hostelworld opens Luxor's city page (hw-cities.json) (%s)" % lf13[1])
ok(lf13[2] == ["1"] and lf13[3] == 1, "links_follow: chip data-si=\"1\" the one aria-pressed=\"true\" (%s, idx %s)" % (lf13[2], lf13[3]))
ok(r13.get("chip_path") is True, "chip_path: a chip tap goes through stayPick, the one place that sets _staySpotIdx (%s)" % r13.get("chip_path"))
pc = r13.get("pin_click") or {}
ok(pc.get("calls") == [["EG", 4, False], ["EG", 1, False], ["EG", 0, False]],
   "pin_click: a tap on Giza·Cairo (Giza chosen) picks Cairo, on Luxor picks Luxor; off every pin nothing; with Cairo"
   " chosen, Giza; the chosen single pin again changes nothing; a box no longer shown does nothing (%s)" % pc.get("calls"))
ok(pc.get("prevented") == [False] * 6 and pc.get("listeners") == [0, 0, 0, 0] and pc.get("touchAction") == "",
   "pin_click: nothing prevented, no touch, pointerdown or wheel listener, touch-action left auto (a swipe on the box"
   " scrolls the page) (%s)" % {k: pc.get(k) for k in ("prevented", "listeners", "touchAction")})
cu = r13.get("pin_cursor") or {}
ok(cu.get("mouse") == ["pointer", ""] and cu.get("touch") == ["", ""],
   "pin_cursor: with a mouse the box's cursor is pointer over a pin and back off it; never on touch (%s)" % cu)
CSS = read("public/styles.css")
ta = re.findall(r"\.stayglobe[^{]*\{[^}]*touch-action\s*:\s*([^;}]+)", CSS)
sg_rule = re.search(r"(?m)^\.stayglobe \{([^}]*)\}", CSS)
ok(sg_rule is not None and all(v.strip() == "auto" for v in ta),
   "styles.css: the .stayglobe rule is there, and no .stayglobe rule sets touch-action other than auto (%s)" % ta)
ok(sg_rule is not None and re.search(r"-webkit-tap-highlight-color:\s*transparent", sg_rule.group(1)),
   "styles.css: .stayglobe has no iOS tap flash (-webkit-tap-highlight-color: transparent; its click picks pins)")
ok(r13.get("errors13") == [], "no error thrown in a timer or a frame (%s)" % r13.get("errors13"))

finish()
