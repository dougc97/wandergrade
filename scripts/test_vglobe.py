#!/usr/bin/env python3
"""The vector globes' shared module (B1, spec section 8.1): app.js's `vg*`
functions inside the small-globes markers, run under jsc on the vendored d3g
(scripts/vgtest.py, scripts/vg_harness.js). No network, no server.

    /usr/bin/python3 scripts/test_vglobe.py

What it holds the code to (Task 3, the layers):
  * vgLayer("lo") is built from the world.geojson already loaded (no request)
    and holds FR, GB and one "-99" unit; vgLayer("mid") asks once for
    /geo/world-50m.json?v=GEO_DATA_V and holds the UK's four nations, no GB;
  * vgLoMesh(world.geojson): the 'lo' interior borders are exactly the 2666
    segments found in two different features, joined into 320-360 lines (a
    line = a maximal run with the same feature pair), none along |lon| = 180,
    the Pyrenees in, nothing in the open Atlantic, no segment twice;
  * every 'lo' unit has a bounding cap per polygon, and Russia's caps hold
    every one of its vertices;
  * vgColorsFor: GUIDE_PARENT first (the parent's own entry wins); Doug's
    whole-UK rule: GB (or a nation, through its parent) colours all four
    nations on a layer that has them, GB itself on 'lo'; -99 and X-* never;
  * vgReady: a failed script clears the slot and the next call adds a new
    one; nothing is injected before the window's load event.

What it holds the code to (Task 4, the drawing primitives):
  * vgProjection agrees with globeProject to 1e-6 (200 seeded cases) and
    clips to the box only once the sphere is larger than it;
  * vgPaintMap's order is pinned: ocean, land, each colour, the highlight,
    lakes, borders, the shade (vgShade, multiply, at cx - r, cy - r, 2r, 2r
    CSS px), the highlight's glow and white outline, the graticule;
    borders none under r 60, else clamp(r/350, 0.3, 0.6) CSS px; no stroke
    along the 180 degree cut; graticule off on request; at k 8 on 'mid' it
    culls (drawn + culled = every unit, 45-62 drawn);
  * vgPaintTiny "zoom": a dot only while the unit is under 4 CSS px across;
  * vgShade: one 512 px canvas per page, the unit disc's Lambert grey;
  * vgDecor: cached per slot by its key, back at 1x, front at the scale,
    gloss and rimMax honoured; canvasPx counts each canvas once;
  * vgLevel / vgPace: the level-of-detail table and the adaptive locks.

What it holds the code to (Task 6, KEPT): the Wander List globe's zoom never
changes Doug's flat-map code: attachMapZoom, openMapFullscreen, mapWheelHint
and continentZoomBox hash as they did at 3044ba0 (test_globe_math's fn_src).

What it holds the code to (Task 8 Step 1, for later rounds): VG_UNTOUCHED
["wander"], the Wander List's draw digest (vgRecDigest of its three canvases
after wlgPaint(false) at 684x480@2, k 1 and k 4).
VG_UNTOUCHED["stay"] (B1-2 Task 14): Where to stay's base-map digest
(vgRecDigest of _sg.base alone, Egypt's block at 480x300@2 on 'g:EG', from
the frozen scripts/fixtures/stay_untouched_2026-12-06: the code alone moves it).
VG_UNTOUCHED["trip"], ["badge"], ["share"] (B1-3 Task 19): the Trip box's
canvases at 280x280@2 with a route, the postcard badge FR and MC at 72 and
104 @2, and one story globe at 4x from 'mid'; B1-3 leaves "wander" and
"stay" as they were.

What it holds the code to (B1-2 Task 9a, Appendix B 17 and 23): the vg code
that runs only once d3 has loaded is public/vg.js, a plain script the page
asks for beside /vendor/d3geo.js only when a globe draws (vgReady):
  * lazy_moved: none of the moved names is declared in app.js, each is in
    vg.js; no top-level name of vg.js is declared in app.js too (a second
    declaration would throw); vg.js runs on its own (no app.js, no d3g):
    its top level only declares; vgReady asks for /vg.js?v=VG_CODE_V and
    /vendor/d3geo.js?v=GEO_LIB_V together, after load, and resolves with d3g
    only once both have run (vgLazyOk), each asked again only while missing;
  * lazy_no_vg: app.js and d3geo without vg.js: the landing, a guide with
    stays (Egypt), the Wander List's Map view and its Globe view run with no
    throw; the globe takes the d3-failure path (a /vg.js that fails, or
    loads and does not run: the sea disc, no layer, nothing thrown in a
    timer or a frame) and the next draw asks again; a stays box's mount asks
    for /vg.js once and, it failing, nothing more (no canvas, no data-drawn);
  * lazy_digest: VG_UNTOUCHED["wander"] is unchanged with the code in vg.js
    (a pure move).

What it holds the code to (B1-3 Task 18): no_raster: app.js and vg.js name
none of the raster globe's code (globeMask, globeGeo, globeGeoBytes,
globeRaster and their state and constants, nor the names B1-3's earlier tasks
retired), scripts/dev/globe_perf.mjs is gone, and README.md's data section
(## Files) credits Natural Earth v5.1.2 (50m, 10m, "Made with Natural Earth")
and d3-geo, still names world.geojson, and says "no mapping library" only of
the heatmap.
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
read = lambda rel: open(P(rel), encoding="utf-8").read()
APP = read("public/app.js")
GEO_DATA_V = re.search(r'const GEO_DATA_V = "([0-9a-f]{8})";', APP).group(1)
SUBS = {"WORLD": P("public/world.geojson"), "GEO": P("public/geo") + "/"}

sys.path.insert(0, P("scripts"))
from vgtest import jsc_json, ok, finish  # noqa: E402

NATIONS = ["GB-ENG", "GB-NIR", "GB-SCT", "GB-WLS"]

# The prelude every main-run case shares (plan Task 3): the page loaded, the
# world in, /geo/ served from the repo, recording canvases on, both layers
# asked for. app.js's own start-up requests (/api/geo, /world.geojson, ...,
# /slugs.json a microtask later) are settled and cleared first: they are not
# the layers'.
PRELUDE = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/": GEO}); vgRecOn();
drainMicrotasks(); vgFetched.length = 0;
const L = {}; vgLayer("lo").then((l) => L.lo = l); vgLayer("mid").then((l) => L.mid = l); drainMicrotasks();
"""

HELPERS = r"""
const G = [10, 125, 40], O = [249, 115, 22], keys = (m) => [...m.keys()].sort();
const vgv = (p) => { const l = p[0] * Math.PI / 180, f = p[1] * Math.PI / 180; return [Math.cos(f) * Math.cos(l), Math.cos(f) * Math.sin(l), Math.sin(f)]; };
const ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2])));
// {lines, segs, seam (both ends |lon| = 180), pyrenees (a segment at 42-43.5N, 2W-3.5E),
//  atlantic (an end within 2 degrees of 30W 30N), dupes (a segment drawn twice)}
const meshFacts = (lines) => {
  const on180 = (p) => Math.abs(Math.abs(p[0]) - 180) < 1e-9, inPy = (p) => p[1] >= 42 && p[1] <= 43.5 && p[0] >= -2 && p[0] <= 3.5;
  const near = (p) => Math.hypot(p[0] + 30, p[1] - 30) <= 2, seen = new Set();
  let segs = 0, seam = 0, pyrenees = false, atlantic = false, dupes = 0;
  for (const ln of lines) for (let i = 1; i < ln.length; i++) {
    const a = ln[i - 1], b = ln[i], A = a.join(), B = b.join(), k = A < B ? A + "|" + B : B + "|" + A;
    segs++;
    if (seen.has(k)) dupes++; seen.add(k);
    if (on180(a) && on180(b)) seam++;
    if (inPy(a) && inPy(b)) pyrenees = true;
    if (near(a) || near(b)) atlantic = true;
  }
  return { lines: lines.length, segs, seam, pyrenees, atlantic, dupes };
};
const polysOf = (g) => (g.type === "MultiPolygon" ? g.coordinates : [g.coordinates]);
const capsHoldVertices = (u) => {
  const polys = polysOf(u.geo.geometry);
  return polys.length === u.caps.length && polys.every((poly, i) => poly.every((ring) => ring.every((p) => ang(u.caps[i].v, vgv(p)) <= u.caps[i].a + 1e-9)));
};
"""

DRV3 = r"""
T("layers", () => ({ lo: ["FR", "GB", "-99"].map((c) => L.lo.units.has(c)), mid: ["GB-ENG", "GB-NIR", "GB"].map((c) => L.mid.units.has(c)), url: vgFetched }));
T("lo_mesh", () => meshFacts(vgLoMesh(worldGeo)));
T("lo_shape", () => ({ mesh: L.lo.mesh.type, n: L.lo.mesh.coordinates.length, land: L.lo.land.type + ":" + L.lo.land.geometries.length,
  lakes: L.lo.lakes, rivers: L.lo.rivers, wg: L.lo.wg, name: L.lo.name, n99: polysOf(L.lo.units.get("-99").geo.geometry).length,
  fr: L.lo.units.get("FR").c.map((x) => Math.round(x * 100) / 100), frC: countryCentroids().FR.map((x) => Math.round(x * 100) / 100) }));
T("mid_shape", () => ({ mesh: L.mid.mesh.type, lakes: L.mid.lakes && L.mid.lakes.features.length, name: L.mid.name, n: L.mid.units.size,
  caps: [...L.mid.units.values()].every((u) => u.caps.length && u.big > 0 && u.c.length === 2), ru: capsHoldVertices(L.mid.units.get("RU")),
  now: [vgLayerNow("lo") === L.lo, vgLayerNow("mid") === L.mid, vgLayerNow("g:FR")] }));
T("caps", () => [...L.lo.units.values()].every((u) => u.caps.length && u.big > 0) && capsHoldVertices(L.lo.units.get("RU")));
T("uk_colors", () => ({ lo: keys(vgColorsFor(L.lo, new Map([["GB", G]]))), mid: keys(vgColorsFor(L.mid, new Map([["GB", G]]))),
  sct: [...vgColorsFor(L.mid, new Map([["GB-SCT", O]]))].map(([k, c]) => k + ":" + c), x: keys(vgColorsFor(L.mid, new Map([["X-CYN", G], ["-99", G]]))) }));
T("parent_wins", () => [[["GB-SCT", O], ["GB", G]], [["GB", G], ["GB-SCT", O]], [["GB-WLS", O], ["GB-SCT", G]]].map((e) =>
  [...vgColorsFor(L.mid, new Map(e))].map(([k, c]) => k + ":" + c).sort()));
// B1 fixer: a parent's overseas part a detailed layer splits off (French Guiana: VG_FOLD) takes the parent's mark
// unless it has one of its own. Svalbard is its own place at every level, as on the 2D map: world.geojson's Norway
// repeats Svalbard's three polygons and the later feature (Svalbard) wins (vgLoRepeats), so Norway's unit holds no
// polygon north of 74N on 'lo' or 'mid', and a Been Norway never colours it (pass 2)
const markCols = (lay, e, re) => [...vgColorsFor(lay, new Map(e))].map(([k, c]) => k + ":" + c).filter((x) => re.test(x)).sort();
const northOf = (u, lat) => polysOf(u.geo.geometry).filter((p) => { const r = p[0]; let y = 0; for (const q of r) y += q[1]; return y / r.length > lat; }).length;
T("fold", () => [L.lo, L.mid].map((lay) => [["GF", "SJ"].map((c) => lay.units.has(c)),
  markCols(lay, [["FR", G], ["NO", O]], /^(FR|GF|NO|SJ):/), markCols(lay, [["GF", O], ["FR", G]], /^(FR|GF):/),
  markCols(lay, [["NO", O], ["SJ", G]], /^(NO|SJ):/), northOf(lay.units.get("NO"), 74), northOf(lay.units.get("SJ"), 74)]));
// B1-1b (Appendix B 15): France's other overseas regions, Guadeloupe, Martinique, Reunion and Mayotte, fold into a
// Been France on 'mid' as French Guiana does ('lo' draws none of them); a region's own mark wins
const FRO = /^(FR|GF|GP|MQ|RE|YT):/;
T("fold_overseas", () => [L.lo, L.mid].map((lay) => [["GP", "MQ", "RE", "YT"].map((c) => lay.units.has(c)),
  markCols(lay, [["FR", G]], FRO), markCols(lay, [["RE", O], ["FR", G]], FRO), markCols(lay, [["FR", O], ["YT", G]], FRO)]));
T("lo_repeats", () => [...vgLoRepeats(worldGeo)].sort().map((k) => k + ":" + worldGeo.features[+k.split(":")[0]].properties.iso));
T("memo", () => { const a = vgLayer("lo"), b = vgLayer("lo"); drainMicrotasks(); return [a === b, vgFetched.length]; });
"""

HELPERS4 = r"""
const W = { lon: 10, lat: 45, r: 206.4, cx: 342, cy: 240, w: 684, h: 480 }, MT = new Map([["MT", [10, 125, 40]]]);
const paint = (v, o, lay = L.lo) => { const c = vgRecCanvas(v.w * 2, v.h * 2); vgPaintMap(c.getContext(), v, lay, o); return c.ops; };
const tiny = (v, o, lay = L.lo) => { const c = vgRecCanvas(v.w * 2, v.h * 2); vgPaintTiny(c.getContext(), v, lay, o); return c.ops; };
let seed = 20261204;
const rnd = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
// the worst |difference| over 200 seeded (view, visible point) cases
const maxDiff200 = (f) => {
  let worst = 0, n = 0;
  while (n < 200) {
    const v = { lon: rnd() * 360 - 180, lat: rnd() * 170 - 85, r: 40 + rnd() * 600, cx: 100 + rnd() * 400, cy: 100 + rnd() * 300, w: 600, h: 500 };
    const p = [rnd() * 360 - 180, rnd() * 180 - 90];
    if (!globeProject(p[0], p[1], v)[2]) continue;
    n++;
    const [a, b] = f(v, p);
    worst = Math.max(worst, Math.abs(a[0] - b[0]), Math.abs(a[1] - b[1]));
  }
  return worst;
};
const ROLE = { "rgba(0,0,0,0.1)": "borders", "rgba(255,255,255,.45)": "glow", "#fff": "outline", "rgba(255,255,255,.14)": "graticule" };
const opSeq = (ops) => {
  const out = [];
  ops.forEach((op, i) => {
    const st = vgStateAt(ops, i);
    if (/^fill\(/.test(op)) out.push("fill:" + st.fillStyle);
    else if (/^stroke\(/.test(op)) out.push(ROLE[st.strokeStyle] || "stroke:" + st.strokeStyle);
    else if (/^drawImage\(/.test(op)) out.push(st.globalCompositeOperation + ":" + op.replace(/#\d+>/g, ">"));
  });
  return out;
};
const css = (st, s) => Math.round(st.lineWidth * st.m[0] / s * 100) / 100;     // a line width in CSS px on a canvas at scale s
const strokesOf = (ops, style) => ops.map((op, i) => [op, vgStateAt(ops, i), i]).filter(([op, st]) => /^stroke\(/.test(op) && st.strokeStyle === style);
const borderWidths = (ops) => [...new Set(strokesOf(ops, "rgba(0,0,0,0.1)").map(([, st]) => css(st, 2)))].sort((a, b) => a - b);
const SV = { ...W, lon: 179, lat: 66 };
// border strokes' segments with both ends on the 180 degree meridian (inverted from the drawn path); pts: points drawn
const seamFacts = (ops) => {
  let seam = 0, pts = 0;
  const idx = new Set(strokesOf(ops, "rgba(0,0,0,0.1)").map(([, , i]) => i));
  for (const p of vgPaths(ops)) {
    if (!idx.has(p.i)) continue;
    let prev = false;
    for (const c of p.cmds) {
      if (c[0] !== "moveTo" && c[0] !== "lineTo") { prev = false; continue; }
      const g = globeInverse(c[1], c[2], SV), on = !!g && Math.abs(Math.abs(g[0]) - 180) < 0.01;
      pts++;
      if (c[0] === "lineTo" && prev && on) seam++;
      prev = on;
    }
  }
  return { seam, pts };
};
const seamStrokes = (ops) => seamFacts(ops).seam;
const hasGrat = (ops) => strokesOf(ops, "rgba(255,255,255,.14)").length > 0;
const dotFills = (ops) => ops.map((op, i) => (/^fill\(/.test(op) ? vgStateAt(ops, i).fillStyle : null)).filter(Boolean);
const hasGloss = (ops) => ops.some((op) => op.startsWith("ellipse("));
const rimWidth = (ops) => { const r = strokesOf(ops, "rgba(195,228,255,.7)"); return r.length ? css(r[r.length - 1][1], 2) : null; };
const newAd = () => ({ ms: [], loMs: [], lockLo: false, fast: false });
"""

DRV4 = r"""
T("d3_agrees", () => maxDiff200((v, p) => [vgProjection(v)(p), globeProject(p[0], p[1], v)]));
T("clip_extent", () => [vgProjection(W).clipExtent(), vgProjection({ ...W, r: 1651.2 }).clipExtent()]);
T("order", () => opSeq(paint(W, { colors: vgColorsFor(L.lo, new Map([["FR", [249, 115, 22]]])), highlight: new Set(["DE"]) })));
T("outline", () => { const f = (o) => { const ops = paint(W, o); return [strokesOf(ops, "rgba(255,255,255,.45)"), strokesOf(ops, "#fff")].map((x) => x.map(([, st]) => css(st, 2))); };
  return [f({ highlight: new Set(["DE"]) }), f({ highlight: new Set(["DE"]), hlLine: 2 }), f({})]; });
T("borders", () => [40, 100, 175, 300].map((r) => borderWidths(paint({ ...W, r }, {}))));
// B1 fixer: lines "hair" (moving frames): a border or graticule line wider than 1 device px is drawn 1 device px
// wide with its alpha scaled by its width (the same ink, Skia's cheap hairline); thinner ones as before. B1-3 review 2:
// the highlight's edge on a moving frame is one white hairline, unclipped (no glow, no evenodd or disc clip)
T("hair", () => { const f = (r, o) => { const ops = paint({ ...W, r }, o);
    return [...new Set(ops.map((op, i) => [op, i]).filter(([op]) => /^stroke\(/.test(op)).map(([, i]) => { const st = vgStateAt(ops, i); return st.strokeStyle + "@" + css(st, 2); }))].sort(); };
  const clips = (o) => paint({ ...W, r: 206.4 }, o).filter((op) => /^clip\(/.test(op)).length;
  const hl = new Set(["DE"]);
  return { r100: f(100, { lines: "hair" }), r206: f(206.4, { lines: "hair", highlight: hl }), rest: f(206.4, { highlight: hl }),
           clips: [clips({ lines: "hair", highlight: hl }), clips({ highlight: hl }) > 0] }; });
T("no_seam_stroke", () => seamStrokes(paint({ ...W, lon: 179, lat: 66 }, {})));
T("seam_facts", () => [seamFacts(paint(SV, {})), seamFacts(paint(SV, {}, L.mid))]);
T("graticule", () => [hasGrat(paint(W, {})), hasGrat(paint(W, { graticule: false }))]);
T("order_mid", () => opSeq(paint({ ...W, r: 600 }, {}, L.mid)));
// B1 fixer pass 2: the lakes' fill draws the lakes (a non-empty path through d3's clip; an empty path filled nothing
// and left Lake Victoria or Superior land, or a marked country's colour): at k 4 on 'mid', the ocean-coloured path
// fills after the land and its points nearest the lake's own middle (CSS px)
const lakeFill = (v, at) => { const ops = paint(v, { colors: vgColorsFor(L.mid, new Map([["US", G], ["UG", G], ["CA", O]])) }, L.mid);
  const land = ops.findIndex((op, i) => /^fill\(path/.test(op) && vgStateAt(ops, i).fillStyle === "rgb(96,212,138)");
  const q = vgPaths(ops).find((x) => x.i > land && /^fill\(path\[n=/.test(x.op) && vgStateAt(ops, x.i).fillStyle === "rgb(38,122,202)");
  if (!q) return null;
  const c = vgProjection(v)(at); let near = Infinity;
  for (const m of q.cmds) if (m[0] === "moveTo" || m[0] === "lineTo") near = Math.min(near, Math.hypot(m[1] - c[0], m[2] - c[1]));
  return { n: +/n=(\d+)/.exec(q.op)[1], near: Math.round(near) }; };
T("lakes_drawn", () => [lakeFill({ ...W, lon: 33, lat: -1, r: 825.6 }, [33, -1]), lakeFill({ ...W, lon: -84, lat: 45, r: 825.6 }, [-87.5, 47.7])]);
// Svalbard on 'lo' (k 8 over it), Want Norway and Been Svalbard: the orange fill has no point near it, the green does
T("sj_paint", () => { const v = { ...W, lon: 20, lat: 78.6, r: 1651.2 }, ops = paint(v, { colors: vgColorsFor(L.lo, new Map([["NO", O], ["SJ", G]])) });
  const near = (st) => vgPaths(ops).filter((x) => /^fill\(path/.test(x.op) && vgStateAt(ops, x.i).fillStyle === st)
    .reduce((n, x) => n + x.cmds.filter((m) => (m[0] === "moveTo" || m[0] === "lineTo") && Math.hypot(m[1] - 342, m[2] - 240) < 150).length, 0);
  return [near("rgb(249,115,22)"), near("rgb(10,125,40)") > 20]; });
T("opts_off", () => opSeq(paint({ ...W, r: 600 }, { borders: "none", water: false, shade: "none", graticule: false }, L.mid)));
T("cull", () => ({ ...vgPaintMap(vgRecCanvas(1368, 960).getContext(), { ...W, r: 1651.2 }, L.mid, {}), n: L.mid.units.size }));
T("cull_whole", () => ({ ...vgPaintMap(vgRecCanvas(1368, 960).getContext(), W, L.lo, {}), n: L.lo.units.size }));
T("tiny", () => [dotFills(tiny(W, { colors: MT, tiny: "zoom" })), dotFills(tiny({ ...W, lon: 14.4, lat: 35.9, r: 1651 }, { colors: MT, tiny: "zoom" }, L.mid))]);
T("tiny_spans", () => { const ops = tiny(W, { colors: MT, highlight: new Set(["LU"]), tiny: "spans" });
  return [dotFills(ops), strokesOf(ops, "#fff").length, tiny(W, { colors: MT, tiny: "none" }).length]; });
T("shade", () => { const a = vgShade(); paint(W, {}); paint({ ...W, r: 300 }, {}); return [a === vgShade(), a.width, vgShadeBuilds]; });
T("shade_px", () => {
  const img = vgDrawn(vgShade().ops).find((o) => o && o.data), N = 512, h = N / 2, d = img.data;
  const lm = Math.hypot(-0.42, 0.55, 0.72), l = [-0.42 / lm, 0.55 / lm, 0.72 / lm];
  let worst = 0, inside = 0;
  for (let py = 8; py < N; py += 16) for (let px = 8; px < N; px += 16) {
    const x = (px + 0.5 - h) / h, y = (h - py - 0.5) / h, r2 = x * x + y * y, o = (py * N + px) * 4;
    if (r2 > 0.98) { if (r2 > 1.02) worst = Math.max(worst, d[o + 3]); continue; }
    inside++;
    const z = Math.sqrt(1 - r2), L2 = Math.min(1, 0.62 + 0.42 * Math.max(0, l[0] * x + l[1] * y + l[2] * z));
    worst = Math.max(worst, Math.abs(d[o] - 255 * L2), Math.abs(d[o + 1] - d[o]), Math.abs(d[o + 2] - d[o]), 255 - d[o + 3]);
  }
  return { worst, inside };
});
T("decor_cache", () => { const o = { scale: 2, slot: "t" }, a = vgDecor(W, o), b = vgDecor(W, o), c = vgDecor({ ...W, r: 300 }, { ...o, gloss: false, rimMax: 4 }), d = vgDecor(W, o);
  return [a === b, a.key !== c.key, d !== a, a.back.width === Math.round(a.rect.back.w), a.front.width === Math.round(a.rect.front.w * 2), hasGloss(c.front.ops), rimWidth(c.front.ops)]; });
// B1 fixer: opts.glossA fades the gloss (0..1, in the key); 1 is the default look, 0 none
T("decor_fade", () => { const gl = (e) => e.front.ops.map((op, i) => [op, i]).filter(([op]) => /^fill\(/.test(op)).map(([, i]) => vgStateAt(e.front.ops, i).fillStyle).filter((x) => /^rgba\(255,255,255,/.test(x));
  const a = vgDecor(W, { scale: 2, slot: "f", glossA: 0.5 }), ak = a.key, aGl = gl(a), full = vgDecor(W, { scale: 2, slot: "g" }), fk = full.key, fGl = gl(full);
  const one = vgDecor(W, { scale: 2, slot: "h", glossA: 1 }), z = vgDecor(W, { scale: 2, slot: "i", glossA: 0 });
  return [aGl, fGl, ak !== fk, one.key === fk, hasGloss(z.front.ops), z.key === vgDecor(W, { scale: 2, slot: "j", gloss: false }).key]; });
T("decor_look", () => { const a = vgDecor(W, { scale: 2, slot: "u" }), k8 = vgDecor({ ...W, r: 1651.2 }, { scale: 2, slot: "v" });
  return { gloss: hasGloss(a.front.ops), rim: rimWidth(a.front.ops), rect: a.rect, back: a.back.ops.filter((op) => op.startsWith("grad.") || op.startsWith("createRadial")),
           k8back: k8.back, k8front: [k8.front.width, k8.front.height], k8rect: k8.rect.front }; });
// B1-2 gate 1: opts.ring (vgComposite's, Where to stay): the limb filled only outside 0.55 r less 1 CSS px (a moveTo, then
// the hole's arc anticlockwise), the rim and the canvas as without it, "|ring" in the key; with no gloss, a box wholly
// inside that has no front (Egypt's 480x300 view: r 1561.5); a glossy one keeps it; without ring, as before
T("decor_ring", () => { const RUv = { lon: 92, lat: 66, r: 384, cx: 240, cy: 150, w: 480, h: 300 }, EGv = { lon: 31, lat: 27, r: 1561.5, cx: 240, cy: 150, w: 480, h: 300 };
  const o = { scale: 2, gloss: false, rimMax: 4 }, rd = (c) => c.map((v) => (typeof v === "number" ? Math.round(v * 100) / 100 : v));
  const limb = (e) => { const p = vgPaths(e.front.ops)[0]; return p ? p.cmds.map(rd) : null; };
  const ring = vgDecor(RUv, { ...o, slot: "r1", ring: true }), plain = vgDecor(RUv, { ...o, slot: "r2" });
  const eg = vgDecor(EGv, { ...o, slot: "r3", ring: true }), egPlain = vgDecor(EGv, { ...o, slot: "r4" }), egGloss = vgDecor(EGv, { scale: 2, slot: "r5", ring: true });
  return { keys: [ring.key.endsWith("|ring"), plain.key.endsWith("|ring"), ring.key.slice(0, -5) === plain.key], ring: limb(ring), plain: limb(plain),
           rim: [rimWidth(ring.front.ops), rimWidth(plain.front.ops)], size: [ring.front.width, ring.front.height, plain.front.width, plain.front.height],
           eg: [eg.front, eg.rect.front, _vgDecor.get("r3") === eg, !!egPlain.front, !!egGloss.front && hasGloss(egGloss.front.ops)] }; });
// B1-2 gate 1: a guide layer's units work their centroid out when it is first read (d3's geoCentroid, the same value, once);
// building the layer calls it for none of them. 'mid' still works it out for every unit while it builds.
T("lazy_centroid", () => { const g0 = window.d3g.geoCentroid; let n = 0; window.d3g.geoCentroid = function () { n++; return g0.apply(this, arguments); };
  try { const lay = vgBuildTopo(JSON.parse(read(GEO + "g/RU.json")), "g:RU"), built = n, ru = lay.units.get("RU");
    const c1 = ru.c, after1 = n, c2 = ru.c, after2 = n, want = g0(ru.geo);
    const mid = vgBuildTopo(JSON.parse(read(GEO + "world-50m.json")), "mid"), midN = n - after2;
    return { units: lay.units.size, built, after1, after2, same: c1 === c2 && c1[0] === want[0] && c1[1] === want[1], keys: Object.keys(ru).join(","), midN, midUnits: mid.units.size, midC: mid.units.get("FR").c.length };
  } finally { window.d3g.geoCentroid = g0; } });
T("canvas_px", () => { const a = vgRecCanvas(10, 10), b = vgRecCanvas(5, 4), e = vgDecor(W, { scale: 2, slot: "p" });
  const want = 100 + 20 + e.back.width * e.back.height + e.front.width * e.front.height + 512 * 512;
  return [canvasPx({ dom: [a, e.back, e.front], slot: "p", extra: [b, a] }), want]; });
T("lod", () => [[5,false],[10,false],[54,true],[55,true],[12,true]].map(([D, m]) => vgLevel(D, m, newAd(), true)));
T("pace", () => { const a = newAd(), b = newAd(); for (let i = 0; i < 8; i++) { vgPace(a, 30, "lo"); vgPace(b, 4, "lo"); }
  return [a.lockLo, vgLevel(60, true, a, false), b.fast, vgLevel(12, true, b, false), vgLevel(12, true, b, true)]; });
T("pace_whole", () => { const a = newAd(); for (let i = 0; i < 8; i++) vgPace(a, 40, "lo", false); return [a.ms.length, a.loMs.length, a.lockLo]; });
// B1 fixer pass 2: while fast, a moving frame above 'lo' over 16 ms ends fast (its 'lo' record cleared) and counts
// toward nothing; then such frames count as usual; a quick one keeps fast
T("pace_unfast", () => { const b = newAd(); for (let i = 0; i < 8; i++) vgPace(b, 4, "lo");
  const a = [b.fast]; vgPace(b, 30, "mid"); a.push(b.fast, b.loMs.length, b.ms.length, b.ms[7], b.lockLo);
  vgPace(b, 30, "mid"); a.push(b.ms.length, b.ms[7]);
  const c = newAd(); for (let i = 0; i < 8; i++) vgPace(c, 4, "lo"); vgPace(c, 12, "mid"); a.push(c.fast, c.ms[7]); return a; });
T("pace_keeps8", () => { const a = newAd(); for (let i = 0; i < 20; i++) vgPace(a, i, i % 2 ? "lo" : "mid"); return [a.ms.length, a.loMs.length, a.ms[7], a.loMs[7]]; });
T("vgd", () => [vgD(206.4, 2), vgD(1651.2, 2)].map((x) => Math.round(x * 100) / 100));
// B1-1b fixer: the lock is the zoom's it was learned at (ad.D, the first counted frame's D). 8 x 30 ms at D 7.2 (k 1)
// lock 'lo' there and within twice and half that D; at D 57.6 (k 8) the lock is not this zoom's: 'mid', and the first
// frame paced there restarts the window (lock off, D 57.6); cheap frames there stay 'mid'. A device slow at every zoom:
// 'mid' 8 frames at D 57.6, then 'lo' (locked at its D). Paced with no D (the plan's tests), a lock holds everywhere.
T("pace_zoom", () => { const a = newAd(); for (let i = 0; i < 8; i++) vgPace(a, 30, "lo", true, 7.2);
  const out = [a.lockLo, a.D, vgLevel(7.2, true, a, false), vgLevel(14.3, true, a, false), vgLevel(57.6, true, a, false), vgLevel(3.7, true, a, false)];
  vgPace(a, 12, "mid", true, 57.6); out.push(a.lockLo, a.ms.length, a.D);
  for (let i = 0; i < 7; i++) vgPace(a, 12, vgLevel(57.6, true, a, false), true, 57.6); out.push(a.lockLo, vgLevel(57.6, true, a, false));
  const b = newAd(); for (let i = 0; i < 8; i++) vgPace(b, 30, "lo", true, 7.2); const lv = [];
  for (let i = 0; i < 9; i++) { const l = vgLevel(57.6, true, b, false); lv.push(l); vgPace(b, 40, l, true, 57.6); }
  out.push(lv.join(","), b.lockLo, b.D);
  const c = newAd(); for (let i = 0; i < 8; i++) vgPace(c, 30, "lo"); out.push(c.lockLo, vgLevel(57.6, true, c, false));
  return out; });
// B1-1b (code review): vgFar's 2x boundary on both sides: a lock learned at D 7.2 holds for frames at D 14.3 and 3.7
// (inside twice and half) and is cleared by frames at 14.5 and 3.5 (outside), whose window starts again (one frame)
T("pace_far_edge", () => [14.3, 14.5, 3.7, 3.5].map((D) => { const a = newAd(); for (let i = 0; i < 8; i++) vgPace(a, 30, "lo", true, 7.2);
  vgPace(a, 12, "lo", true, D); return [a.lockLo, a.ms.length]; }));
// B1-1b review pass 2 (a mutation gap): the window's D is its FIRST frame's, so a gradual zoom (each frame under 2x
// the last) still leaves the lock's zoom: learned at D 7.2, then 12 ms frames at D 9, 11, 13 (held: 'lo') and 15
// (past 14.4: cleared, the window restarted there)
T("pace_gradual", () => { const a = newAd(); for (let i = 0; i < 8; i++) vgPace(a, 30, "lo", true, 7.2);
  return [9, 11, 13, 15].map((D) => { const l = vgLevel(D, true, a, false); vgPace(a, 12, l, true, D); return [l, a.lockLo, a.D]; }); });
// B1 Task 5: thin lines join bevelled (borders, graticule; the highlight's outline stays round); opts.precision
// reaches d3's projection (resampling, CSS px): at 1 the Natural Earth layers draw the same paths as at d3's
// default 0.71 (their segments are short), only fewer segments are tested for resampling
// the fast path (vgSplit): at k 1 the land fill is the same rings as d3's clipping path of every unit that can show,
// to 0.01 CSS px. Compared without what fills nothing: d3's clip drops a ring's repeated points (world.geojson has
// 53 in a row, the closing point too) and a ring that collapses to under 3 points; the identity path keeps them
const ringsOf = (cmds) => { const out = []; let cur = null;
  for (const c of cmds) { if (c[0] === "moveTo") { cur = [c.slice(1)]; out.push(cur); } else if (c[0] === "lineTo" && cur) cur.push(c.slice(1)); }
  return out.map((r) => { const q = r.map((p) => p.map((x) => (Math.round(x * 100) / 100).toFixed(2)).join(","));
    for (let i = q.length - 1; i > 0; i--) if (q[i] === q[i - 1]) q.splice(i, 1);
    if (q.length > 1 && q[q.length - 1] === q[0]) q.pop(); return q.length >= 3 ? q.join(" ") : null; }).filter(Boolean).sort(); };
const landRings = (ops) => { const i = ops.findIndex((op, j) => /^fill\(path/.test(op) && vgStateAt(ops, j).fillStyle === "rgb(96,212,138)"); return ringsOf(vgPaths(ops).find((q) => q.i === i).cmds); };
const d3Rings = (v, lay) => { const c = vgRecCanvas(v.w * 2, v.h * 2), x = c.getContext(), p = d3g.geoPath(vgProjection(v), x), seen = vgSeen(v);
  x.setTransform(2, 0, 0, 2, 0, 0); x.beginPath(); for (const u of lay.units.values()) { const keep = vgPolys(u.geo.geometry).filter((q, i) => seen(u.caps[i]));
    if (keep.length) p({ type: "MultiPolygon", coordinates: keep }); } x.fill(); return ringsOf(vgPaths(c.ops)[0].cmds); };
T("fast_parity", () => [[W, L.lo], [{ ...W, lon: -100, lat: -30 }, L.lo], [{ ...W, lon: 140, lat: 60 }, L.mid]].map(([v, lay]) => {
  const a = landRings(paint(v, {}, lay)), b = d3Rings(v, lay), r = vgPaintMap(vgRecCanvas(v.w * 2, v.h * 2).getContext(), v, lay, {});
  return [a.length > 100, a.length === b.length && a.every((x, i) => x === b[i]), r.fast === true]; }));
T("joins", () => [paint(W, {}).filter((op) => op.startsWith("lineJoin=")), paint(W, { highlight: new Set(["DE"]) }).filter((op) => op.startsWith("lineJoin="))]);
T("precision", () => { const vp = vgProjection, got = []; vgProjection = (v) => { const p = vp(v), f = p.precision;
    p.precision = function (x) { if (arguments.length) got.push(x); return f.apply(this, arguments); }; return p; };
  const pts = (ops) => vgPaths(ops).map((q) => q.cmds.map((c) => c.map((x) => (typeof x === "number" ? Math.round(x * 100) / 100 : x)).join()).join(";")).join("|");
  try { const a = paint(W, {}), b = paint(W, { precision: 1 }), c = paint({ ...W, r: 1651 }, {}, L.mid), d = paint({ ...W, r: 1651 }, { precision: 1 }, L.mid);
    return [got, pts(a) === pts(b), pts(c) === pts(d)]; } finally { vgProjection = vp; } });
"""

# own runs, vendor=False: the script is injected and settled by hand
DRV_READY = r"""
{
  document.readyState = "complete"; vgRecOn();
  const st = {};
  vgReady().then(() => (st.first = "resolved"), () => (st.first = "rejected")); drainMicrotasks();
  const n0 = vgScripts.length;
  vgScriptFail(0);
  vgReady().then(() => (st.second = "resolved"), () => (st.second = "rejected")); drainMicrotasks();
  vgScriptLoad(1);
  T("ready_retry", () => ({ first: st.first, second: st.second, scripts: vgScripts.length }));
  T("ready_src", () => ({ n0, src: vgScripts.map((s) => s.src), head: document.head.children.filter((c) => c.tagName === "SCRIPT").length }));
}
"""
DRV_AFTER = r"""
{
  document.readyState = "loading"; vgRecOn();
  vgReady(); drainMicrotasks();
  const a = vgScripts.length;
  document.readyState = "complete"; vgFire(window, "load", {}); drainMicrotasks();
  T("after_load", () => ({ beforeLoad: a, afterLoad: vgScripts.length }));
}
"""

r = jsc_json("{" + PRELUDE + HELPERS + DRV3 + HELPERS4 + DRV4 + "}", SUBS)
ok("error" not in r, "the main driver ran under jsc %s" % str(r.get("error", ""))[:800])

lay = r.get("layers")
ok(lay == {"lo": [True, True, True], "mid": [True, True, False], "url": ["/geo/world-50m.json?v=" + GEO_DATA_V]},
   "layers: 'lo' from the loaded world (FR, GB, -99), 'mid' one request, four nations, no GB (%s)" % lay)
m = r.get("lo_mesh") or {}
ok(m.get("segs") == 2666 and 320 <= (m.get("lines") or 0) <= 360 and m.get("seam") == 0 and m.get("pyrenees") is True
   and m.get("atlantic") is False and m.get("dupes") == 0,
   "lo_mesh: 2666 segments in two features, 320-360 lines, no seam, Pyrenees in, no Atlantic, none twice (%s)" % m)
s = r.get("lo_shape") or {}
ok(s.get("mesh") == "MultiLineString" and s.get("n") == m.get("lines") and str(s.get("land", "")).startswith("GeometryCollection:")
   and s.get("lakes") is None and s.get("rivers") is None and s.get("wg") is None and s.get("name") == "lo" and s.get("n99") == 2
   and s.get("fr") == s.get("frC"),
   "'lo' layer: mesh, land, no water, both -99 features in one unit, c = countryCentroids (%s)" % s)
s = r.get("mid_shape") or {}
ok(s.get("mesh") == "MultiLineString" and s.get("lakes") == 159 and s.get("name") == "mid" and s.get("n") == 252
   and s.get("caps") is True and s.get("ru") is True and s.get("now") == [True, True, None],
   "'mid' layer: 252 units with caps, Russia's caps hold its vertices, 159 lakes; vgLayerNow peeks (%s)" % s)
ok(r.get("caps") is True, "every 'lo' unit has caps (big > 0) and Russia's caps hold every vertex (%s)" % r.get("caps"))
u = r.get("uk_colors") or {}
ok(u.get("lo") == ["GB"] and u.get("mid") == NATIONS and sorted(u.get("sct") or []) == [n + ":249,115,22" for n in NATIONS] and u.get("x") == [],
   "uk_colors: GB on 'lo', the four nations on 'mid', Scotland marked colours the whole UK, -99/X-* never (%s)" % u)
fo = r.get("fold")
SJ = ["NO:249,115,22", "SJ:10,125,40"]
ok(isinstance(fo, list) and len(fo) == 2 and all(isinstance(x, list) and len(x) == 6 and x[5] >= 1 for x in fo)
   and [x[:5] for x in fo] == [[[False, True], ["FR:10,125,40", "NO:249,115,22"], ["FR:10,125,40"], SJ, 0],
                               [[True, True], ["FR:10,125,40", "GF:10,125,40", "NO:249,115,22"], ["FR:10,125,40", "GF:249,115,22"], SJ, 0]],
   "B1 fixer: French Guiana (its own on 'mid'; part of France on 'lo') takes France's mark, its own mark wins; Svalbard "
   "is its own place on 'lo' and 'mid' (Norway's unit holds no polygon north of 74N): a Want Norway leaves it alone, "
   "and its own Been colours it at both levels (%s)" % fo)
fov = r.get("fold_overseas")
_g, _o = "10,125,40", "249,115,22"
ok(fov == [[[False] * 4, ["FR:" + _g], ["FR:" + _g], ["FR:" + _o]],
           [[True] * 4, [c + ":" + _g for c in ("FR", "GF", "GP", "MQ", "RE", "YT")],
            ["FR:" + _g, "GF:" + _g, "GP:" + _g, "MQ:" + _g, "RE:" + _o, "YT:" + _g],
            ["FR:" + _o, "GF:" + _o, "GP:" + _o, "MQ:" + _o, "RE:" + _o, "YT:" + _g]]],
   "B1-1b (Appendix B 15): on 'mid' French Guiana, Guadeloupe, Martinique, Reunion and Mayotte take a marked France's "
   "colour ('lo' draws none of the four islands), each one's own mark winning (%s)" % fov)
ok(r.get("lo_repeats") == ["21:0:NO", "21:2:NO", "21:3:NO"],
   "pass 2: world.geojson's only repeated polygons are Norway's three copies of Svalbard's, dropped from 'lo' (the later "
   "feature wins, as on the 2D map) (%s)" % r.get("lo_repeats"))
pw = r.get("parent_wins")
ok(pw == [[n + ":10,125,40" for n in NATIONS]] * 2 + [[n + ":249,115,22" for n in NATIONS]],
   "the parent's own entry wins in either order; among nations, the first (%s)" % pw)
ok(r.get("memo") == [True, 1], "vgLayer is memoised: one request for 'mid', none for 'lo' (%s)" % r.get("memo"))

# ---- Task 4: drawing primitives ----
OCEAN, LAND, HL, ORANGE = "fill:rgb(38,122,202)", "fill:rgb(96,212,138)", "fill:rgb(10,125,40)", "fill:rgb(249,115,22)"
SHADE = "multiply:drawImage(<o:512x512>,135.6,33.6,412.8,412.8)"
d = r.get("d3_agrees")
ok(isinstance(d, (int, float)) and d <= 1e-6, "d3_agrees: vgProjection and globeProject within 1e-6 over 200 cases (%s)" % d)
ok(r.get("clip_extent") == [None, [[0, 0], [684, 480]]], "clipExtent only once the sphere is larger than the box (%s)" % r.get("clip_extent"))
o = r.get("order")
ok(o == [OCEAN, LAND, ORANGE, HL, "borders", SHADE, "glow", "outline", "graticule"],
   "order: ocean, land, colour, highlight, borders, multiply shade at (cx - r, cy - r, 2r, 2r), glow, white outline, graticule (%s)" % o)
ol = r.get("outline")
ok(ol == [[[4], [2]], [[8], [4]], [[], []]], "the outline: white 2 x hlLine and the glow 4 x hlLine, centred on the edge and clipped outside it (%s)" % ol)
b = r.get("borders")
ok(b == [[], [0.3], [0.5], [0.6]], "borders: none under r 60, else clamp(r/350, 0.3, 0.6) CSS px (%s)" % b)
hr = r.get("hair") or {}
ok(hr == {"r100": ["rgba(0,0,0,0.1)@0.3", "rgba(255,255,255,0.28)@0.5"],
          "r206": ["#fff@0.5", "rgba(0,0,0,0.118)@0.5", "rgba(255,255,255,0.28)@0.5"],
          "rest": ["#fff@2", "rgba(0,0,0,0.1)@0.59", "rgba(255,255,255,.14)@1", "rgba(255,255,255,.45)@4"], "clips": [0, True]},
   "B1 fixer: lines 'hair' draws a border/graticule line over 1 device px at 1 device px, alpha x its device width "
   "(0.1 x 0.59 x 2, 0.14 x 1 x 2); a thinner border (r 100: 0.6 device px) unchanged; the highlight's edge one white "
   "hairline with no glow and no clip (B1-3 review 2); at rest as before (%s)" % hr)
ok(r.get("no_seam_stroke") == 0, "no_seam_stroke: no border drawn along the 180 degree cut (%s)" % r.get("no_seam_stroke"))
sf = r.get("seam_facts")
sf = sf if isinstance(sf, list) and all(isinstance(x, dict) for x in sf) else [{}, {}]
ok(all(x.get("seam") == 0 and (x.get("pts") or 0) > 50 for x in sf), "the seam view draws borders on 'lo' and 'mid', none along the cut (%s)" % sf)
ok(r.get("graticule") == [True, False], "graticule on by default, off on request (%s)" % r.get("graticule"))
SHADE600 = "multiply:drawImage(<o:512x512>,-258,-360,1200,1200)"
o = r.get("order_mid")
ok(o == [OCEAN, LAND, OCEAN, "borders", SHADE600, "graticule"], "'mid': lakes in the ocean colour after the land, before the borders (%s)" % o)
ld = r.get("lakes_drawn")
ok(isinstance(ld, list) and len(ld) == 2 and all(isinstance(x, dict) and x.get("n", 0) > 20 and x.get("near", 99) <= 25 for x in ld),
   "pass 2: the lakes' fill is a real path: Lake Victoria and Lake Superior (k 4, 'mid', US and Uganda marked) filled "
   "in the ocean colour after the land and the marks, with points by their middles (%s)" % ld)
ok(r.get("sj_paint") == [0, True], "pass 2: Svalbard on 'lo' at k 8 under a Want Norway and a Been Svalbard: no orange "
   "near it, green over it (%s)" % r.get("sj_paint"))
o = r.get("opts_off")
ok(o == [OCEAN, LAND], "borders none, water false, shade none, graticule false each leave their step out (%s)" % o)
c = r.get("cull") or {}
ok(c.get("drawn", 0) + c.get("culled", -1) == c.get("n") and ((c.get("culled", 0) >= 180 and 45 <= c.get("drawn", 0) <= 62) or c.get("fast") is True),
   "cull at k 8 on 'mid': drawn + culled = every unit, culled >= 180, 45-62 drawn (%s)" % c)
c = r.get("cull_whole") or {}
ok(c.get("drawn", 0) + c.get("culled", -1) == c.get("n") and 0 < c.get("culled", 0) < c.get("n", 0) / 2,
   "the whole globe culls the far side only (%s)" % c)
ok(r.get("tiny") == [["rgb(10,125,40)"], []], "tiny 'zoom': Malta a dot at k 1 on 'lo', its shape at k 8 on 'mid' (%s)" % r.get("tiny"))
ts = r.get("tiny_spans")
ok(ts == [["rgb(10,125,40)", "rgb(10,125,40)"], 2, 0], "tiny 'spans': today's ring + dot for Luxembourg, a dot for Malta; 'none' draws nothing (%s)" % ts)
ok(r.get("shade") == [True, 512, 1], "shade: one 512 px canvas, built once per page (%s)" % r.get("shade"))
sp = r.get("shade_px") or {}
ok(sp.get("worst") is not None and sp["worst"] <= 1 and (sp.get("inside") or 0) > 700,
   "the shade is the unit disc's grey min(1, 0.62 + 0.42 max(0, n.l)), alpha 0 outside (%s)" % sp)
dc = r.get("decor_cache")
ok(dc == [True, True, True, True, True, False, 4], "decor_cache: same key same entry, a new key replaces the slot, back 1x, front at scale, gloss off, rimMax 4 (%s)" % dc)
df = r.get("decor_fade")
ok(df == [["rgba(255,255,255,0.075)"], ["rgba(255,255,255,.15)"], True, True, False, True],
   "B1 fixer: glossA 0.5 draws the gloss at half alpha under its own key; glossA 1 is the default look and key, glossA 0 is gloss false (%s)" % df)
dl = r.get("decor_look") or {}
ok(dl.get("gloss") is True and dl.get("rim") == round(206.4 / 26, 2) and dl.get("k8back") is None
   and dl.get("k8front") == [1368, 960] and dl.get("k8rect") == {"x": 0, "y": 0, "w": 684, "h": 480}
   and (dl.get("rect") or {}).get("back") == {"x": 94, "y": 0, "w": 496, "h": 480}
   and dl.get("back") == ["createRadialGradient(342,240,185.76,342,240,247.68)", "grad.addColorStop(0,rgba(120,190,255,.33))", "grad.addColorStop(1,rgba(120,190,255,0))"],
   "decor: halo R 0.9-1.2 at 1x, rim R/26, gloss on; at k 8 no back and a box-sized front (%s)" % dl)
dr = r.get("decor_ring") or {}
ok(dr.get("keys") == [True, False, True] and dr.get("ring") == [["arc", 240, 150, 384, 0, 6.28], ["moveTo", 450.2, 150], ["arc", 240, 150, 210.2, 0, 6.28, True]]
   and dr.get("plain") == [["arc", 240, 150, 384, 0, 6.28]] and dr.get("rim", [0])[0] == dr.get("rim", [0, 1])[1] and dr.get("rim", [None])[0]
   and dr.get("size") == [960, 600, 960, 600] and dr.get("eg") == [None, None, True, True, True],
   "decor_ring: the limb only outside 0.55 r less 1 px (the hole a moveTo and an anticlockwise arc), the same rim and canvas, '|ring' "
   "in the key; Egypt's view (inside the hole, no gloss) has no front, a glossy one keeps it, no ring as before (%s)" % dr)
lc = r.get("lazy_centroid") or {}
ok(lc.get("built") == 0 and lc.get("after1") == 1 and lc.get("after2") == 1 and lc.get("same") is True and lc.get("units", 0) > 50
   and lc.get("keys") == "code,geo,caps,big,c" and lc.get("midN") == lc.get("midUnits") and lc.get("midC") == 2,
   "lazy_centroid: building 'g:RU' calls geoCentroid for none of its units; reading a unit's c calls it once, d3's own value, "
   "kept; the unit's keys as before; 'mid' works out every unit's while it builds (%s)" % lc)
cp = r.get("canvas_px")
ok(isinstance(cp, list) and cp[0] == cp[1], "canvasPx counts the DOM, the slot's decor, the shade and extras once each (%s)" % cp)
ok(r.get("lod") == ["lo", "mid", "lo", "mid", "lo"], "lod table (%s)" % r.get("lod"))
ok(r.get("pace_unfast") == [True, False, 0, 8, 4, False, 8, 30, True, 12],
   "pass 2: while fast, a 30 ms moving frame above 'lo' ends fast and counts toward nothing (the lock never latches on a "
   "wrong guess); then slow frames count as usual; a 12 ms one keeps fast (%s)" % r.get("pace_unfast"))
ok(r.get("pace") == [True, "lo", True, "mid", "lo"], "pace: lockLo after a slow median, fast after quick 'lo' frames, never 'mid' moving whole (%s)" % r.get("pace"))
ok(r.get("pace_keeps8") == [8, 8, 19, 19], "vgPace keeps the last 8 frames, 'lo' ones apart (%s)" % r.get("pace_keeps8"))
ok(r.get("pace_whole") == [0, 8, False],
   "B1 fixer: frames of the whole globe (lock false) never lock 'lo' for a zoom-in (they still count as 'lo' frames) (%s)" % r.get("pace_whole"))
ok(r.get("vgd") == [7.2, 57.64], "vgD = r pi/180 dpr (%s)" % r.get("vgd"))
ok(r.get("pace_zoom") == [True, 7.2, "lo", "lo", "mid", "lo", False, 1, 57.6, False, "mid",
                          ",".join(["mid"] * 8 + ["lo"]), True, 57.6, True, "lo"],
   "B1-1b: the 'lo' lock belongs to the zoom it was learned at (D 7.2: 'lo' there and within 2x; at D 57.6 'mid', its "
   "first frame restarting the window); a device slow at every zoom locks again after 8 frames there; with no D a lock "
   "holds at every zoom (%s)" % r.get("pace_zoom"))
ok(r.get("pace_gradual") == [["lo", True, 7.2], ["lo", True, 7.2], ["lo", True, 7.2], ["lo", False, 15]],
   "B1-1b review pass 2: a gradual zoom leaves the lock's zoom (its D is the window's first frame's): from D 7.2, 'lo' "
   "held at 9, 11, 13; at 15 cleared, the window restarted at 15 (%s)" % r.get("pace_gradual"))
ok(r.get("pace_far_edge") == [[True, 8], [False, 1], [True, 8], [False, 1]],
   "B1-1b: vgFar's boundary pinned on both sides: a lock from D 7.2 holds at 14.3 and 3.7, clears at 14.5 and 3.5 (%s)" % r.get("pace_far_edge"))
fp = r.get("fast_parity")
ok(fp == [[True, True, True]] * 3, "the fast path: at k 1 the land fill is d3's clipping path ring for ring ('lo' twice, 'mid'), fast: true (%s)" % fp)
ok(r.get("joins") == [["lineJoin=bevel", "lineJoin=bevel"], ["lineJoin=bevel", "lineJoin=bevel", "lineJoin=bevel"]],
   "borders, graticule and the highlight's outline join bevelled (cheap raster; the outline's round joins cost 1-4 ms of"
   " Where to stay's first draw at 4x CPU for no visible change, B1-2 review 2) (%s)" % r.get("joins"))
pr = r.get("precision")
ok(pr == [[1, 1], True, True], "opts.precision reaches the projection; at 1 CSS px 'lo' (k 1) and 'mid' (k 8) draw the same paths as at d3's default (%s)" % pr)

r = jsc_json(DRV_READY, SUBS, vendor=False)
ok(r.get("ready_retry") == {"first": "rejected", "second": "resolved", "scripts": 2},
   "ready_retry: a failed script rejects and clears the slot, the next call adds one that resolves (%s)" % r.get("ready_retry", r.get("error")))
rs = r.get("ready_src") or {}
ok(rs.get("n0") == 1 and rs.get("src") == ["/vendor/d3geo.js?v=" + re.search(r'const GEO_LIB_V = "([0-9a-f]{8})";', APP).group(1)] * 2
   and rs.get("head") == 2, "one same-origin script in document.head per try, ?v=GEO_LIB_V (%s)" % rs)
r = jsc_json(DRV_AFTER, SUBS, vendor=False)
ok(r.get("after_load") == {"beforeLoad": 0, "afterLoad": 1},
   "after_load: no script before the window's load event, one after it (%s)" % r.get("after_load", r.get("error")))

# ---- Task 6: Doug's flat-map code, byte for byte (sha256[:16] of test_globe_math's fn_src, computed at 3044ba0) ----
KEPT = {"attachMapZoom": "c8c53d455f616228", "openMapFullscreen": "d5f231160e37a80e", "mapWheelHint": "515e821aedccaf7f",
        "continentZoomBox": "e4a2746f54fe1450"}


def fn_src(name):
    i = APP.find("\nfunction " + name + "(")
    if i < 0:
        return None
    depth, k = 0, APP.find("{", i)
    while k < len(APP):
        if APP[k] == "{":
            depth += 1
        elif APP[k] == "}":
            depth -= 1
            if depth == 0:
                return APP[i + 1:k + 1]
        k += 1
    return None


got = {n: (hashlib.sha256(fn_src(n).encode("utf-8")).hexdigest()[:16] if fn_src(n) else None) for n in KEPT}
ok(got == KEPT, "KEPT: attachMapZoom, openMapFullscreen, mapWheelHint, continentZoomBox unchanged (%s)" % got)

# ---- Task 8 Step 1: the Wander List's draw digest, for later rounds (B1-2 and B1-3 must leave it as it is) ----
# vgRecDigest of the three Wander List canvases (the halo behind, the map, the limb/gloss/rim in front; the halo is
# none at k 4) after wlgPaint(false) at 684x480@2, Been FR, DE, JP, GB-SCT, Want PE, centred on (10, 45): the k 1
# frame's canvases then the k 4 frame's, one digest (k1 and k4 alone are printed for cross-checks). Recorded at
# B1-1b (k1 fe6f91b5, k4 60723abe, as the B1-1 gate measured at ec122d5).
VG_UNTOUCHED = {"wander": "e296d6e1"}
DRV_UNTOUCHED = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/": GEO}); vgRecOn();
drainMicrotasks(); vgFetched.length = 0;
const BOX = { w: 684, h: 480 };
const __dom = (e) => {
  e.insertBefore = function (c, ref) { if (c.parentNode && c.parentNode !== this) c.parentNode.removeChild(c);
    const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1);
    const j = ref ? this.children.indexOf(ref) : -1; if (j < 0) this.children.push(c); else this.children.splice(j, 0, c); c.parentNode = this; return c; };
  e.appendChild = function (c) { return this.insertBefore(c, null); };
  e.removeChild = function (c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); c.parentNode = null; return c; };
  Object.defineProperty(e, "firstChild", { configurable: true, get() { return this.children[0] || null; } });
  Object.defineProperty(e, "nextElementSibling", { configurable: true, get() { const p = this.parentNode; return p ? p.children[p.children.indexOf(this) + 1] || null : null; } });
  return e; };
const __ce = document.createElement;
document.createElement = function (t) { const e = __dom(__ce.apply(this, arguments));
  if (String(t).toLowerCase() === "div") { Object.defineProperty(e, "clientWidth", { configurable: true, get: () => BOX.w });
    Object.defineProperty(e, "clientHeight", { configurable: true, get: () => BOX.h }); }
  return e; };
__dom(document.getElementById("visitedMap")); document.documentElement.setAttribute("data-wlv", "globe"); window.devicePixelRatio = 2;
visited = new Set(["FR", "DE", "JP", "GB-SCT"]); wishlist = new Set(["PE"]);
wlgShow();
const L = {}; vgLayer("lo").then((l) => (L.lo = l)); vgLayer("mid").then((l) => (L.mid = l)); drainMicrotasks();
T("untouched_wander", () => {
  const frame = (k) => { clearTimeout(_wlg.settle); Object.assign(_wlg, { k, ctr: { lon: 10, lat: 45 }, spin: false, settle: 0 }); _wlg.marks = wlgMarks();
    wlgPaint(false); return { lvl: _wlg.lvl, cvs: [_wlg.back, _wlg.cv, _wlg.front].filter(Boolean).map((c) => c.ops.slice()) }; };
  const a = frame(1), b = frame(4);
  return { k1: vgRecDigest(a.cvs), k4: vgRecDigest(b.cvs), n: [a.cvs.length, b.cvs.length], lvl: [a.lvl, b.lvl],
           each: [a.cvs.map((o) => vgRecDigest(o)), b.cvs.map((o) => vgRecDigest(o))], wander: vgRecDigest(a.cvs.concat(b.cvs)) }; });
"""
uw = jsc_json(DRV_UNTOUCHED, SUBS).get("untouched_wander") or {}
ok(uw.get("wander") == VG_UNTOUCHED["wander"] and uw.get("lvl") == ["lo", "mid"] and uw.get("n") == [3, 2],
   "VG_UNTOUCHED: the Wander List's draw digest at 684x480@2 (Been FR DE JP GB-SCT, Want PE, (10, 45), k 1 'lo' and k 4 "
   "'mid') is %s (k1 %s, k4 %s; per canvas %s)" % (uw.get("wander"), uw.get("k1"), uw.get("k4"), uw.get("each")))

# ---- B1-2 Task 14 Step 1: Where to stay's base-map digest, for B1-3 (which must leave it as it is) ----
# vgRecDigest of _sg.base alone (the base map: the decoration's back, the guide layer 'g:EG' with its highlight, lakes
# and rivers, the decoration's front; not the overlay, whose corner locator turns vector in B1-3) after Egypt's stays
# block mounts at 480x300@2 with its first place chosen, its guide file and 'lo' in. Recorded at B1-2 Task 14.
VG_UNTOUCHED["stay"] = "b2803252"   # B1-2 gate 1 fix: the decoration's front only where its limb shows (Egypt's 480x300
                                    # box lies inside its clear middle: no front at all); every guide's base canvas measured
                                    # pixel for pixel the same in Chrome at 390@3, 768@2 and 1280@2 (70d272dc before; 7866909c
                                    # before review 2's one-path outline; 0ebf336e before review 1 rebuilt EG.json)
# Drawn from a frozen copy of Egypt's guide file and spots (scripts/fixtures/stay_untouched_2026-12-06: EG.json as
# built 2026-12-06, spots.json its stay-coords), so a rebuilt guide file or a moved spot leaves the digest as it is
# and only a change to the drawing code moves it (B1-2 review 1).
STAY_FIX = P("scripts", "fixtures", "stay_untouched_2026-12-06")
DRV_UNTOUCHED_STAY = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/g/": FIX}); vgRecOn();
drainMicrotasks(); vgFetched.length = 0; window.devicePixelRatio = 2;
const SC = JSON.parse(read(STAY));
ResizeObserver = function () { this.observe = () => {}; this.disconnect = () => {}; };
const b = document.createElement("div"); b.kids = []; b.className = "stayglobe"; b.isConnected = true;
Object.defineProperty(b, "clientWidth", { configurable: true, get: () => 480 });
Object.defineProperty(b, "clientHeight", { configurable: true, get: () => 300 });
b.appendChild = (c) => { b.kids = b.kids.filter((k) => k !== c); b.kids.push(c); c.parentNode = b; return c; };
b.querySelector = (q) => (q === "canvas" ? b.kids.find((c) => c.tagName === "CANVAS") || null : null);
b.querySelectorAll = (q) => (q === "canvas" ? b.kids.filter((c) => c.tagName === "CANVAS") : []);
const host = { box: b, querySelector: (q) => (q === ".stayglobe" ? b : null) };
vgLayer("lo"); drainMicrotasks();
T("untouched_stay", () => { stayGlobeMount(host, "EG", SC.EG, 0); drainMicrotasks(); vgFrames(2); vgRunTimers(200); drainMicrotasks(); vgFrames(2);
  return { stay: vgRecDigest([_sg.base]), layer: _sg.layer && _sg.layer.name, size: [_sg.base.width, _sg.base.height], iso: _sg.iso, idx: _sg.idx,
           drawn: b.dataset ? b.dataset.drawn : null, n: _sg.base.ops.length, ov: !!_sg.ov && _sg.ov !== _sg.base }; });
"""
us = jsc_json(DRV_UNTOUCHED_STAY, dict(SUBS, FIX=STAY_FIX + "/", STAY=os.path.join(STAY_FIX, "spots.json"))).get("untouched_stay") or {}
ok(us.get("stay") == VG_UNTOUCHED["stay"] and us.get("layer") == "g:EG" and us.get("size") == [960, 600] and us.get("iso") == "EG"
   and us.get("idx") == 0 and us.get("n", 0) > 0 and us.get("ov") is True,
   "VG_UNTOUCHED: Where to stay's base-map digest, Egypt at 480x300@2 ('g:EG', its first place chosen; _sg.base alone) is %s "
   "(%s)" % (us.get("stay"), us))


# ---- B1-3 Task 19 Step 1: the Trip globe's, the postcard badge's and the story globe's draw digests, for later rounds ----
# Each in a run of its own (the shared light, the decoration slots and the badge LRU start empty), 'lo' (and for the
# story 'mid') built from the repo's files, devicePixelRatio 2; a canvas's digest takes the canvases it drew in
# (vgDrawn: the decoration and the light) as their ops were right after it drew.
#   trip:  the Trip box (.tripglobe) at 280x280@2 on view 0 of round 18's old GOLDEN set (centre 103.5, 13.5, z 1.45:
#          r 174.6), Cambodia, Thailand and Vietnam its countries, its route drawn in full (Thailand -> Cambodia ->
#          Vietnam, then a dashed way back to Thailand; stops 1-3): the box's canvases in DOM order (the halo, the
#          map with the decoration's front, the overlay with the tiny places and the route) after tgPaint(false);
#   badge: globeBadge FR and MC at 72 and 104 CSS px (the postcard's phone and desktop sizes), each with what it drew in;
#   share: wlgShareGlobes on a 4320x7680 story card (scaled 4, as downloadVisitedImage's) for a one-globe list (Been
#          France, Germany, Italy, Spain, Portugal; Want Greece), drawn from 'mid' at 4x with tiny "zoom".
VG_UNTOUCHED["trip"] = "73b235a1"    # recorded at B1-3 Task 19 (halo 93b3fe25, map 2660b174, overlay 0b3445e8)
VG_UNTOUCHED["badge"] = "9629f663"   # FR|72 e933e18c, FR|104 2460e11f, MC|72 b1b65e62, MC|104 89b76e24
VG_UNTOUCHED["share"] = "8e3c92ca"
B13_PRE = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/": GEO}); vgRecOn(); window.devicePixelRatio = 2;
drainMicrotasks(); vgFetched.length = 0;
const snap = (c) => [c.ops.slice()].concat(vgDrawn(c.ops).map((d) => d.ops.slice()));
"""
DRV_UNTOUCHED_TRIP = B13_PRE + r"""
vgLayer("lo"); drainMicrotasks();
function tgBox(w, h) { const kids = [], attrs = {}, cls = {};
  const box = __vgEvTarget({ clientWidth: w, clientHeight: h, isConnected: true, children: kids,
    querySelector: (q) => { const cs = kids.filter((c) => c.tagName === "CANVAS"); return q === "canvas" ? cs[0] || null : q === "canvas:last-of-type" ? cs[cs.length - 1] || null : null; },
    insertBefore(c, ref) { const i = kids.indexOf(c); if (i >= 0) kids.splice(i, 1); const j = ref ? kids.indexOf(ref) : -1; if (j >= 0) kids.splice(j, 0, c); else kids.push(c); c.parentNode = box; return c; },
    appendChild(c) { return box.insertBefore(c, null); },
    removeChild(c) { const i = kids.indexOf(c); if (i >= 0) kids.splice(i, 1); c.parentNode = null; return c; },
    setAttribute: (k, v) => { attrs[k] = String(v); }, getAttribute: (k) => (k in attrs ? attrs[k] : null),
    classList: { add(c) { cls[c] = 1; }, remove(c) { delete cls[c]; }, contains: (c) => !!cls[c] },
    getBoundingClientRect: () => ({ left: 0, top: 0, right: w, bottom: h, width: w, height: h }),
    setPointerCapture() {}, releasePointerCapture() {}, hasPointerCapture: () => false });
  box.appendChild(vgRecCanvas(10, 10));
  return box; }
T("untouched_trip", () => { const C = countryCentroids(), box = tgBox(280, 280); tgBind(box);
  _tg.ctr = { lon: 103.5, lat: 13.5, z: 1.45 }; _tg.hl = ["KH", "TH", "VN"]; _tg.home = null;
  _tg.route = { legs: [{ a: C.TH, b: C.KH, dashed: false }, { a: C.KH, b: C.VN, dashed: false }, { a: C.VN, b: C.TH, dashed: true }],
                stops: [{ ll: C.TH, label: "1" }, { ll: C.KH, label: "2" }, { ll: C.VN, label: "3" }] };
  _tg.drawn = true; tgPaint(false);
  const cvs = box.children.filter((c) => c.tagName === "CANVAS"), v = tgView(280, 280);
  return { trip: vgRecDigest(cvs.map((c) => c.ops)), r: Math.round(v.r * 10) / 10, n: cvs.length, order: [cvs[0] === _tg.back, cvs[1] === _tg.map, cvs[2] === _tg.ov],
           sizes: cvs.map((c) => [c.width, c.height]), drawn: box.getAttribute("data-drawn"), marks: _tg.marks.length, each: cvs.map((c) => vgRecDigest(c)) }; });
T("errors", () => vgErrors.slice());
"""
DRV_UNTOUCHED_BADGE = B13_PRE + r"""
vgLayer("lo"); drainMicrotasks();
T("untouched_badge", () => { const all = [], each = {}, sizes = {};
  for (const iso of ["FR", "MC"]) for (const px of [72, 104]) { const c = globeBadge(iso, px), s = snap(c);
    each[iso + "|" + px] = vgRecDigest(s); sizes[iso + "|" + px] = [c.width, c.height, s.length]; all.push(...s); }
  return { badge: vgRecDigest(all), each, sizes }; });
T("errors", () => vgErrors.slice());
"""
DRV_UNTOUCHED_SHARE = B13_PRE + r"""
vgLayer("lo"); vgLayer("mid"); drainMicrotasks();
T("untouched_share", () => { visited = new Set(["FR", "DE", "IT", "ES", "PT"]); wishlist = new Set(["GR"]);
  const cv = vgRecCanvas(4320, 7680), x = cv.getContext("2d"); x.scale(4, 4);
  const n = wlgShareGlobes(x), s = snap(cv);
  return { share: vgRecDigest(s), n, mid: !!vgLayerNow("mid"), canvases: s.length, ops: cv.ops.length,
           ids: [...new Set(vgPaths(cv.ops).flatMap((p) => p.ids))].filter((i) => /^(FR|DE|IT|ES|PT|GR)$/.test(i)).sort() }; });
T("errors", () => vgErrors.slice());
"""
ut = jsc_json(DRV_UNTOUCHED_TRIP, SUBS)
utr = ut.get("untouched_trip") or {}
ok(utr.get("trip") == VG_UNTOUCHED["trip"] and utr.get("r") == 174.6 and utr.get("n") == 3 and utr.get("order") == [True, True, True]
   and utr.get("sizes", [[0]])[1:] == [[560, 560], [560, 560]] and utr.get("drawn") == "route" and utr.get("marks") == 3 and ut.get("errors") == [],
   "VG_UNTOUCHED: the Trip globe's draw digest at 280x280@2 (round 18's view 0: KH TH VN, r 174.6, its route in full; the halo, "
   "map and overlay) is %s (%s)" % (utr.get("trip"), utr or ut.get("error")))
ub = jsc_json(DRV_UNTOUCHED_BADGE, SUBS)
ubg = ub.get("untouched_badge") or {}
ok(ubg.get("badge") == VG_UNTOUCHED["badge"] and [v[:2] for v in (ubg.get("sizes") or {}).values()] == [[144, 144], [208, 208]] * 2
   and ub.get("errors") == [],
   "VG_UNTOUCHED: the postcard badge's draw digest (FR and MC at 72 and 104 @2, each with what it drew in) is %s (%s)"
   % (ubg.get("badge"), ubg or ub.get("error")))
us3 = jsc_json(DRV_UNTOUCHED_SHARE, SUBS, timeout=240)
ush = us3.get("untouched_share") or {}
ok(ush.get("share") == VG_UNTOUCHED["share"] and ush.get("n") == 1 and ush.get("mid") is True
   and ush.get("ids") == ["DE", "ES", "FR", "GR", "IT", "PT"] and us3.get("errors") == [],
   "VG_UNTOUCHED: the story globe's draw digest (one globe, Been FR DE IT ES PT, Want GR, 'mid' at 4x on a 4320x7680 card) is %s (%s)"
   % (ush.get("share"), {k: v for k, v in ush.items() if k != "share"} or us3.get("error")))
ok(uw.get("wander") == "e296d6e1" and us.get("stay") == "b2803252" and VG_UNTOUCHED["wander"] == "e296d6e1" and VG_UNTOUCHED["stay"] == "b2803252",
   "VG_UNTOUCHED: B1-3 leaves the Wander List's (e296d6e1) and Where to stay's (b2803252) digests as they were (%s, %s)"
   % (uw.get("wander"), us.get("stay")))


# ---- B1-2 Task 9a: the code that runs only once d3 has loaded is public/vg.js (Appendix B 17 and 23) ----
VGJS = read("public/vg.js") if os.path.isfile(P("public/vg.js")) else ""
MOVED = ["vgVec", "vgPolys", "vgCap", "vgUnit", "vgAux", "vgCapBoxes", "vgBuildLo", "vgLoRepeats", "vgLoMesh", "vgBuildTopo",
         "vgColorsFor", "vgCodesFor", "vgProjection", "vgGrat", "vgSeen", "vgFastOf", "vgSplit", "vgPaintMap", "vgTinyDots",
         "vgUnitAt", "vgPaintTiny", "VG_LAND", "VG_HLC", "VG_BORDER", "VG_GRAT_C", "_vgAux", "_vgGrat", "_vgFast",
         # the Wander List globe's tap repaint: wlgShow calls it only while _wlg.tapping, which wlgMarkAt sets only when
         # wlgHit found a place on a layer vgLayerNow has, and a layer is in only once vgReady resolved (Appendix B 17)
         "wlgPaintMarks"]
TOP = re.compile(r"^(?:async\s+)?(?:function\*?\s+([A-Za-z_$][\w$]*)|(?:const|let|var)\s+([A-Za-z_$][\w$]*(?:\s*=[^;]*?)?(?:,\s*[A-Za-z_$][\w$]*\s*=[^,;]*?)*))", re.M)


def top_names(src):
    """Every top-level name a source declares at the start of a line (a const/let/var list: each of its names)."""
    out = []
    for m in TOP.finditer(src):
        if m.group(1):
            out.append(m.group(1))
        else:
            line = src[m.start():src.find("\n", m.start())]
            out += re.findall(r"(?:^(?:const|let|var)\s+|,\s*)([A-Za-z_$][\w$]*)\s*=", line)
    return out


APP_TOP, VG_TOP = set(top_names(APP)), top_names(VGJS)
in_app = [n for n in MOVED if n in APP_TOP]
in_vg = [n for n in MOVED if n in VG_TOP]
both = sorted(set(VG_TOP) & APP_TOP)
ok(VGJS and not in_app and in_vg == MOVED and not both and VG_TOP.count("vgLazyOk") == 1,
   "lazy_moved: the %d moved names are declared in vg.js and not in app.js (in app.js: %s; missing from vg.js: %s); "
   "no top-level name in both (%s); vg.js declares its sentinel vgLazyOk" % (len(MOVED), in_app, [n for n in MOVED if n not in in_vg], both))
DRV_LAZY_ALONE = r"""
T("alone", () => { return { lazy: window.vgLazyOk === true, d3: !!window.d3g, fn: typeof vgPaintMap }; });
"""
# vg.js after the harness alone (no app.js, no d3g): its top level only declares (it reads app.js's names only when its
# functions run, never d3 or the DOM at its top level)
if VGJS:
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        sp = os.path.join(d, "alone.js")
        open(sp, "w", encoding="utf-8").write("\n".join([read("scripts/appjs_harness.js"), read("scripts/vg_harness.js"), VGJS,
                                                          DRV_LAZY_ALONE, "print(JSON.stringify(vgOut));"]))
        ra = subprocess.run(["/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc", sp], capture_output=True, text=True, timeout=60)
    try:
        alone = __import__("json").loads(ra.stdout.strip().splitlines()[-1]).get("alone")
    except Exception:
        alone = (ra.stderr or ra.stdout)[-400:]
else:
    alone = None
ok(alone == {"lazy": True, "d3": False, "fn": "function"},
   "lazy_moved: vg.js runs on its own (no app.js, no d3g) with no throw: its top level only declares (%s)" % (alone,))

GEO_LIB = re.search(r'const GEO_LIB_V = "([0-9a-f]{8})";', APP).group(1)
mv = re.search(r'const VG_CODE_V = "([0-9a-f]{8})";', APP)
DRV_LAZY_READY = r"""
{
  document.readyState = "loading"; vgRecOn(); delete window.vgLazyOk; delete window.d3g;
  const st = [];
  const ask = (tag) => vgReady().then((d) => st.push([tag, "resolved", !!d && d === window.d3g]), () => st.push([tag, "rejected"]));
  ask("a"); drainMicrotasks();
  const before = vgScripts.length;
  document.readyState = "complete"; vgFire(window, "load", {}); drainMicrotasks();
  const src1 = vgScripts.map((s) => s.src);
  // d3geo runs (vgScriptLoad sets d3g), /vg.js fails: nothing yet, then rejected
  const i3 = src1.findIndex((s) => s.indexOf("/vendor/d3geo.js") === 0), iv = src1.findIndex((s) => s.indexOf("/vg.js") === 0);
  vgScriptLoad(i3); const afterD3 = st.length; vgScriptFail(iv);
  // the next ask: only /vg.js again (d3g is in); it loads and runs (vgLazyOk), so it resolves with d3g
  ask("b"); drainMicrotasks();
  const src2 = vgScripts.slice(src1.length).map((s) => s.src);
  window.vgLazyOk = true; vgScriptLoad(src1.length);
  // a third ask: both in, at once (no script)
  ask("c"); drainMicrotasks();
  T("lazy_ready", () => ({ before, src1, afterD3, src2, after: vgScripts.length, st }));
}
"""
rl = jsc_json(DRV_LAZY_READY, SUBS, vendor=False, vg=False).get("lazy_ready") or {}
want_src = ["/vendor/d3geo.js?v=" + GEO_LIB, "/vg.js?v=" + (mv.group(1) if mv else "?")]
ok(mv and rl.get("before") == 0 and sorted(rl.get("src1") or []) == sorted(want_src) and rl.get("afterD3") == 0
   and rl.get("src2") == want_src[1:] and rl.get("after") == 3
   and rl.get("st") == [["a", "rejected"], ["b", "resolved", True], ["c", "resolved", True]],
   "lazy_moved: vgReady asks for /vg.js?v=VG_CODE_V (%s) beside /vendor/d3geo.js?v=GEO_LIB_V after load, resolves with d3g "
   "only once both ran, asks again only for the one that failed (%s)" % (mv and mv.group(1), rl or "no result"))

DRV_LAZY_NO_VG = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD));
vgServeFiles({"/geo/": GEO, "/stay-coords.json": SC, "/hw-cities.json": HW, "/api/advisories": ADV}); vgRecOn();
drainMicrotasks();
const out = { lazy: typeof vgLazyOk, paint: typeof vgPaintMap, d3: !!window.d3g };
const run = (f) => { try { f(); return null; } catch (e) { return String(e) + " @ " + String(e.stack || "").split("\n")[0]; } };
// the landing (app.js's own start-up has run): no globe, nothing asked for
out.landing = { asked: _vgReq !== null, scripts: vgScripts.length, globeReq: vgFetched.filter((u) => /\/(vendor|geo)\/|\/vg\.js/.test(u)) };
// a guide with stays (Egypt): its block and its (raster) globe, frames run
out.guide = { err: run(() => { ccGuideIso = "EG"; renderGuideStay("EG"); drainMicrotasks(); vgFrames(3); }),
              stays: /staychip/.test($("guideStay").innerHTML), scripts: vgScripts.length };
// the Wander List, Map view
visited = new Set(["FR", "DE", "JP", "GB-SCT"]); wishlist = new Set(["PE"]);
out.map = { err: run(() => { document.documentElement.setAttribute("data-wlv", "map"); renderVisited(); wlgShow(); drainMicrotasks(); vgFrames(2); }),
            scripts: vgScripts.length };
// the Wander List, Globe view: the box (DRV_UNTOUCHED's DOM), 'lo' asked for, /vg.js injected
const BOX = { w: 684, h: 480 };
const __dom = (e) => {
  e.insertBefore = function (c, ref) { if (c.parentNode && c.parentNode !== this) c.parentNode.removeChild(c);
    const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1);
    const j = ref ? this.children.indexOf(ref) : -1; if (j < 0) this.children.push(c); else this.children.splice(j, 0, c); c.parentNode = this; return c; };
  e.appendChild = function (c) { return this.insertBefore(c, null); };
  e.removeChild = function (c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); c.parentNode = null; return c; };
  Object.defineProperty(e, "firstChild", { configurable: true, get() { return this.children[0] || null; } });
  Object.defineProperty(e, "nextElementSibling", { configurable: true, get() { const p = this.parentNode; return p ? p.children[p.children.indexOf(this) + 1] || null : null; } });
  return e; };
const __ce = document.createElement;
document.createElement = function (t) { const e = __dom(__ce.apply(this, arguments));
  if (String(t).toLowerCase() === "div") { Object.defineProperty(e, "clientWidth", { configurable: true, get: () => BOX.w });
    Object.defineProperty(e, "clientHeight", { configurable: true, get: () => BOX.h }); }
  return e; };
__dom(document.getElementById("visitedMap")); window.devicePixelRatio = 2;
const g = {};
g.err = run(() => { document.documentElement.setAttribute("data-wlv", "globe"); wlgShow(); drainMicrotasks(); });
g.src = vgScripts.map((s) => s.src);
g.err2 = run(() => { vgScriptFail(vgScripts.length - 1); wlgPaint(false); vgFrames(3); });
g.drawn = _wlg.box && _wlg.box.getAttribute("data-drawn"); g.layer = !!vgLayerNow("lo"); g.loWait = _wlg.loWait; g.frame = !!_wlg.frame;
// the next draw asks again; this /vg.js loads but does not run (a page that answered something else): the same path
g.err3 = run(() => { wlgShow(); drainMicrotasks(); });
g.src2 = vgScripts.map((s) => s.src).slice(g.src.length);
g.err4 = run(() => { vgScriptLoad(vgScripts.length - 1); wlgPaint(false); vgFrames(3); });
g.drawn2 = _wlg.box && _wlg.box.getAttribute("data-drawn"); g.layer2 = !!vgLayerNow("lo"); g.asked = _vgReq !== null;
out.globe = g;
// a guide's stays box (B1-2 review 1): its mount asks for /vg.js once (d3g in); /vg.js failing: not asked again by the
// mount (the guide file's 'lo' fallback waits for d3), nothing thrown, no canvas, no data-drawn
const sb = document.createElement("div"); sb.className = "stayglobe"; sb.isConnected = true;
const st = { n0: vgScripts.length, host: { querySelector: (q) => (q === ".stayglobe" ? sb : null) } };
st.err = run(() => { stayGlobeMount(st.host, "EG", JSON.parse(read(SC)).EG, 0); drainMicrotasks(); vgFrames(2); });
st.src = vgScripts.slice(st.n0).map((s) => s.src);
st.err2 = run(() => { vgScriptFail(vgScripts.length - 1); vgFrames(3); vgRunTimers(300); drainMicrotasks(); vgFrames(2); });
st.src2 = vgScripts.slice(st.n0).map((s) => s.src);
st.canvases = (sb.children || []).filter((c) => String(c.tagName).toUpperCase() === "CANVAS").length; st.drawn = (sb.dataset && sb.dataset.drawn) || null;
delete st.host; delete st.n0;
out.stays = st;
out.errors = vgErrors.slice();
T("lazy_no_vg", () => out);
"""
SUBS_NV = dict(SUBS, SC=P("public/stay-coords.json"), HW=P("public/hw-cities.json"), ADV=P("scripts/parity/fixture_advisories.json"))
rn = jsc_json(DRV_LAZY_NO_VG, SUBS_NV, vg=False)
nv = rn.get("lazy_no_vg") or {}
gl = nv.get("globe") or {}
vsrc = "/vg.js?v=" + (mv.group(1) if mv else "?")
ok(nv.get("lazy") == "undefined" and nv.get("paint") == "undefined" and nv.get("d3") is True
   and nv.get("landing") == {"asked": False, "scripts": 0, "globeReq": []}
   and (nv.get("guide") or {}).get("err") is None and (nv.get("guide") or {}).get("stays") is True and (nv.get("guide") or {}).get("scripts") == 0
   and (nv.get("map") or {}).get("err") is None and (nv.get("map") or {}).get("scripts") == 0,
   "lazy_no_vg: without vg.js (d3g in) the landing asks for nothing, a guide with stays (EG) and the Wander List's Map view run "
   "with no throw and no script (%s)" % ({k: nv.get(k) for k in ("lazy", "paint", "landing", "guide", "map")} if nv else rn.get("error")))
sv = nv.get("stays") or {}
ok(sv == {"err": None, "src": [vsrc], "err2": None, "src2": [vsrc], "canvases": 0, "drawn": None},
   "lazy_no_vg: a guide's stays box (EG) asks for /vg.js once (d3g in); it failing, the mount asks for nothing more, throws"
   " nothing, adds no canvas and no data-drawn (%s)" % sv)
ok(gl.get("err") is None and gl.get("src") == [vsrc] and gl.get("err2") is None and gl.get("drawn") == "disc" and gl.get("layer") is False
   and gl.get("loWait") is False and gl.get("frame") is False and gl.get("err3") is None and gl.get("src2") == [vsrc]
   and gl.get("err4") is None and gl.get("drawn2") == "disc" and gl.get("layer2") is False and gl.get("asked") is False
   and nv.get("errors") == [],
   "lazy_no_vg: Globe view asks for /vg.js only (d3g in); it fails: the d3-failure path (the sea disc, no layer, nothing thrown, "
   "no error in a timer or a frame); the next draw asks again, and a /vg.js that loads but does not run takes the same path (%s)"
   % (gl or rn.get("error")))
ok(uw.get("wander") == VG_UNTOUCHED["wander"] and "vgPaintMap" in VG_TOP and "vgPaintMap" not in APP_TOP,
   "lazy_digest: VG_UNTOUCHED[\"wander\"] %s with vgPaintMap and the rest drawing from vg.js (a pure move)" % uw.get("wander"))

# ---- B1-3 Task 18: the raster code is gone; Natural Earth (and d3-geo) credited in README's data section ----
# The plan's list, plus the rest of the raster module's own state and constants (globeGeoBytes, _gMask, _gGeo, GM_H,
# G_GEO_*, and the raster-only colour triples G_LAND and G_OCEAN; G_HL stays: wlgMarks colours Been with it).
RASTER = ["globeMask", "globeGeo", "globeRaster", "_gScratch", "_gImg", "_gIdb", "_gGeoM", "GM_W", "SG_R_MAX", "SHARE_GLOBE_SCALE",
          "wlgSpecks", "wlgDots", "globeTurn", "globeRebase", "WLG_SPIN_STEP",
          "globeGeoBytes", "_gMask", "_gGeo", "GM_H", r"G_GEO_\w+", "G_LAND", "G_OCEAN"]
raster_left = {f: [n for n in RASTER if re.search(r"\b%s\b" % n, src)] for f, src in (("app.js", APP), ("vg.js", VGJS))}
ok(raster_left == {"app.js": [], "vg.js": []} and not os.path.exists(P("scripts", "dev", "globe_perf.mjs"))
   and "function globeColorsOf(" in APP and "const G_HL = " in APP,
   "no_raster: app.js and vg.js name none of %s (left: %s); scripts/dev/globe_perf.mjs is deleted (vglobe_perf.mjs replaces it); "
   "globeColorsOf and G_HL stay (vg.js and wlgMarks read them)" % (", ".join(RASTER[:15]) + " ...", raster_left))
README = read("README.md")
rm_i = README.find("\n## Files")
rm_data = README[rm_i:README.find("\n## ", rm_i + 1)] if rm_i >= 0 else ""
rm_flat = re.sub(r"\s+", " ", rm_data)
rm_need = [s for s in ("Made with Natural Earth", "v5.1.2", "50m", "10m", "d3-geo", "world.geojson") if s not in rm_flat]
# "no mapping library" is either gone or in the same sentence as "heatmap" (the flat map's own claim)
rm_nml = [s for s in re.split(r"(?<=[.!?])\s+", rm_flat) if "no mapping library" in s]
ok(rm_data and not rm_need and all("heatmap" in s for s in rm_nml),
   "no_raster: README's data section (## Files) credits Natural Earth v5.1.2 50m/10m (\"Made with Natural Earth\") and d3-geo, "
   "still names world.geojson (missing: %s); \"no mapping library\" only in the heatmap's own sentence (%s)" % (rm_need, rm_nml))

finish()
