"""The small globes (round 16; vector since B1-3): public/app.js globeProject /
globeInverse / gcPoints / globeViewFor / globeDraw / globeBadge and public/vg.js
vgGlobe, run under jsc (scripts/vgtest.py: the recording canvases, d3-geo,
app.js then vg.js) on public/world.geojson and public/geo/.

    /usr/bin/python3 scripts/test_globe_math.py

What it holds the code to:
  * the orthographic projection and its inverse agree (50 random visible
    points, any centre), a point on the far side is not visible, and a
    screen point off the disc has no inverse;
  * gcPoints walks the great circle (the midpoint of 0,0 -> 90,0 is 45,0;
    every point on the sphere, the ends exact);
  * globeViewFor centres on countryCentroids(), a guide-only place (Scotland)
    on its parent's (GB) via GUIDE_PARENT; a microstate gets a finite view;
  * 'lo' (the layer the small globes draw) has Japan at Tokyo, France at
    Paris, the UK at London, Brazil at Brasilia, Spain at Madrid and the sea
    mid-Atlantic (vgUnitAt);
  * globeBadge (B1-3 Task 15, vector): 144 px for 72 at 2x, the sea, the land
    and the highlight green filled in that order, no borders, the gloss in
    its front decoration and the graticule; null until 'lo' is in, which it
    asks for (badge_kicks_lo, a run of its own);
  * globeDraw: before 'lo' is in, the sea disc in the decoration, false;
    opts.scale draws over the canvas (no clearRect) under setTransform(scale);
    the ring round a tiny highlighted place (Monaco, Singapore): a quarter of
    the radius on the 72px badge, never over 9px on a big globe, none for
    France; an open-sea view fills the sea first and no highlight; a -99
    highlight draws nothing more, England highlights the UK; gloss false
    drops the gloss, rimMax caps the rim;
  * per-country colours (opts.colors): a coloured country is one fill of
    its colour and nothing else changes (no outline, no glow: a Been green
    one either), the highlight wins over a colour, England colours the UK,
    -99 never, an empty Map draws as none, and a coloured place too small to
    see gets one dot in its colour (r <= 4) on the near side;
  * the byte goldens of the raster globes (round 18) are retired: the
    Trip globe and the badge are vector now, and their structure is held
    above;
  * Doug's spin globe is untouched: drawMap, startGlobe, drawGlobe,
    sphereCache and landMask hash as on main, and the new code calls none
    of them: neither the small-globes section nor public/vg.js (B1-2, the
    vector globes' code that loads only when a globe draws), and every vg
    name app.js declares lives in that section.
"""
import hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from vgtest import jsc_json  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
SUBS = {"WORLD": P("public", "world.geojson"), "GEO": P("public", "geo") + "/"}

# What the recorded ops drew (scripts/vg_harness.js): the fill style at each fill, the borders' strokes, the
# graticule, the gloss and the rim (in a decoration canvas), a colour's fill and the ops without it.
HELPERS = r"""
const HLC = "rgb(10,125,40)", OCEAN = "rgb(38,122,202)", LAND = "rgb(96,212,138)";
const st = (ops, i) => vgStateAt(ops, i) || {};
const at = (ops, re) => ops.map((o, i) => [o, i]).filter(([o]) => re.test(o)).map(([, i]) => i);
const fillStyles = (ops) => at(ops, /^fill\(/).map((i) => st(ops, i).fillStyle);
const borderStrokes = (ops) => at(ops, /^stroke\(/).filter((i) => st(ops, i).strokeStyle === "rgba(0,0,0,0.1)").length;
const hasGraticule = (ops) => at(ops, /^stroke\(/).some((i) => st(ops, i).strokeStyle === "rgba(255,255,255,.14)");
const hasGloss = (ops) => (ops || []).some((o) => /^ellipse\(/.test(o));
const rimWidth = (ops) => Math.max(0, ...at(ops || [], /^stroke\(/).filter((i) => st(ops, i).strokeStyle === "rgba(195,228,255,.7)").map((i) => st(ops, i).lineWidth));
const draw = (view, opts, w, h) => { const c = vgRecCanvas(w || view.w * 2, h || view.h * 2); globeDraw(c, view, opts); return c; };
const flat = (ops) => ops.join(";").replace(/#\d+>/g, ">");
const fillIds = (ops, style) => [...new Set(vgPaths(ops).filter((p) => /^fill\(/.test(p.op) && st(ops, p.i).fillStyle === style).flatMap((p) => p.ids))].sort();
// the ops less the one fill of a colour's countries (its fillStyle, beginPath and fill)
const without = (ops, style) => { const i = at(ops, /^fill\(path\[/).find((k) => st(ops, k).fillStyle === style);
  return i >= 2 && ops[i - 1] === "beginPath()" && ops[i - 2] === "fillStyle=" + style ? ops.slice(0, i - 2).concat(ops.slice(i + 1)) : ["(no such fill)"]; };
"""

PROJ = r"""
T("roundtrip", () => {
  const bad = []; let n = 0, tries = 0;
  while (n < 50 && tries < 5000) {
    tries++;
    const view = { lon: rnd() * 360 - 180, lat: rnd() * 160 - 80, r: 20 + rnd() * 200, cx: 50 + rnd() * 100, cy: 50 + rnd() * 100 };
    const p = [rnd() * 358 - 179, rnd() * 170 - 85];
    const q = globeProject(p[0], p[1], view);
    if (!q[2]) continue;
    // keep away from the very limb, where screen distance stops resolving latitude
    const dx = (q[0] - view.cx) / view.r, dy = (q[1] - view.cy) / view.r;
    if (dx * dx + dy * dy > 0.995) continue;
    n++;
    const b = globeInverse(q[0], q[1], view);
    const dlon = b ? Math.abs(((b[0] - p[0]) % 360 + 540) % 360 - 180) : 1e9;
    if (!b || dlon > 1e-6 || Math.abs(b[1] - p[1]) > 1e-6) bad.push([p, b, view]);
  }
  return { n, bad: bad.slice(0, 3) };
});
T("farside", () => {
  const v = { lon: 0, lat: 0, r: 100, cx: 100, cy: 100 };
  return [globeProject(0, 0, v), globeProject(180, 0, v), globeProject(100, 10, v), globeProject(30, 89, { lon: 0, lat: -60, r: 100, cx: 100, cy: 100 })];
});
T("offdisc", () => globeInverse(250, 100, { lon: 0, lat: 0, r: 100, cx: 100, cy: 100 }));
T("centre", () => globeProject(12, 34, { lon: 12, lat: 34, r: 50, cx: 60, cy: 70 }));
T("north", () => globeProject(12, 44, { lon: 12, lat: 34, r: 50, cx: 60, cy: 70 }));
T("gc", () => gcPoints([0, 0], [90, 0], 3));
T("gc2", () => {
  const pts = gcPoints([-74, 40.7], [139.7, 35.7], 17);
  return { n: pts.length, first: pts[0], last: pts[pts.length - 1],
           finite: pts.every((p) => isFinite(p[0]) && isFinite(p[1]) && Math.abs(p[1]) <= 90 && Math.abs(p[0]) <= 180),
           maxLat: Math.max(...pts.map((p) => p[1])) };
});
T("gcsame", () => gcPoints([10, 10], [10, 10], 4));
"""
VIEWS = r"""
T("view_sct", () => [globeViewFor("GB-SCT", 72), countryCentroids().GB]);
T("view_fr", () => [globeViewFor("FR", 72), countryCentroids().FR]);
T("view_mc", () => globeViewFor("MC", 72));
T("view_none", () => globeViewFor("ZZ", 72));
"""

DRIVER = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/": GEO}); vgRecOn();
window.devicePixelRatio = 2; drainMicrotasks();
let seed = 7;
const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
@@PROJ@@
@@VIEWS@@
vgLayer("lo"); vgLayer("mid"); drainMicrotasks();
const LO = vgLayerNow("lo");
T("lo_units", () => { const u = (lon, lat) => { const x = vgUnitAt(LO, [lon, lat]); return x ? x.code : 0; };
  return { tokyo: u(139.7, 35.7), paris: u(2.35, 48.86), atl: u(-30, 30), london: u(-0.13, 51.5), brazil: u(-47.9, -15.8), madrid: u(-3.7, 40.4),
           mid: !!vgLayerNow("mid") }; });
// B1-3 Task 15: the badge and the small globes in vector
T("badge_fr", () => { const c = globeBadge("FR", 72); return [c.width, fillStyles(c.ops).slice(0, 3), borderStrokes(c.ops), vgDrawn(c.ops).some((x) => hasGloss(x.ops)), hasGraticule(c.ops)]; });
const ringRadii = (iso, size) => { const v = globeViewFor(iso, size), c = draw(v, { highlight: new Set([iso]) });
  return c.ops.map((o) => /^arc\(([^,]+),([^,]+),([^,]+),/.exec(o)).filter(Boolean).map((m) => +m[3]).filter((r) => r > 2.5 && Math.abs(r - v.r) > 0.01); };
T("ring", () => ({ badge: ringRadii("MC", 72), big: ringRadii("MC", 380), sg: ringRadii("SG", 300), fr: ringRadii("FR", 300) }));
const colorRules = () => {
  const A = [249, 115, 22], B = [10, 125, 40], As = "rgb(249,115,22)", fr = globeViewFor("FR", 200), gb = globeViewFor("GB", 200);
  const D = (o, v) => draw(v || fr, o).ops;
  const none = D({}), frde = D({ colors: new Map([["FR", A], ["DE", A]]) }), es = D({ colors: new Map([["ES", B]]) });
  const both = D({ highlight: new Set(["FR"]), colors: new Map([["FR", A], ["ES", A]]) });
  const sp = placeSpans(), tinyIsos = Object.keys(sp).filter((i) => sp[i] < 1.5 && i !== "-99");
  const tv = { lon: -60, lat: 15, r: 200, cx: 240, cy: 240, w: 480, h: 480 };
  const tiny = D({ colors: new Map(tinyIsos.concat(["GB-ENG", "GB-SCT", "-99"]).map((i) => [i, A])) }, tv);
  const dots = vgPaths(tiny).filter((p) => p.op === "fill()" && p.cmds.length === 1 && p.cmds[0][0] === "arc" && p.cmds[0][3] < tv.r)
    .map((p) => [p.cmds[0][3], st(tiny, p.i).fillStyle]);
  const C = countryCentroids(), near = tinyIsos.filter((i) => C[i] && globeProject(C[i][0], C[i][1], tv)[2]).length;
  return {
    inside_only: fillIds(frde, As).join() === "DE,FR" && flat(without(frde, As)) === flat(none),
    highlight_wins: fillIds(both, As).join() === "ES" && fillIds(both, HLC).join() === "FR",
    parent: flat(D({ colors: new Map([["GB-ENG", A]]) }, gb)) === flat(D({ colors: new Map([["GB", A]]) }, gb)),
    n99: flat(D({ colors: new Map([["-99", A]]) })) === flat(none),
    empty_map: flat(D({ highlight: new Set(["FR"]), colors: new Map() })) === flat(D({ highlight: new Set(["FR"]) })),
    green_no_outline: fillIds(es, HLC).join() === "ES" && flat(without(es, HLC)) === flat(none),
    tiny_dots: near > 0 && dots.length === near && dots.every(([r, f]) => r <= 4 && f === As),
  };
};
T("colors_rules", () => colorRules());
T("colors_counts", () => { const sp = placeSpans(); return Object.keys(sp).filter((i) => sp[i] < 1.5 && i !== "-99").length; });
T("scale_opt", () => { const c = vgRecCanvas(4320, 7680); globeDraw(c, { lon: 0, lat: 20, r: 205, cx: 540, cy: 1080, w: 1080, h: 1920 }, { scale: 4, level: "mid" }); return [c.ops.some((o) => o.startsWith("clearRect")), c.ops.includes("setTransform(4,0,0,4,0,0)")]; });
T("not_ready", () => { const k = vgLayerNow; vgLayerNow = () => null; const r = globeDraw(vgRecCanvas(144, 144), globeViewFor("FR", 72), {}); vgLayerNow = k; return r; });
T("sea", () => { const c = draw({ lon: -30, lat: 30, r: 28.8, cx: 36, cy: 36, w: 72, h: 72 }, { highlight: new Set() }); return [fillStyles(c.ops)[0], fillStyles(c.ops).filter((f) => f === HLC).length]; });
T("n99", () => { const v = { lon: 33.6, lat: 35.3, r: 200, cx: 100, cy: 100, w: 200, h: 200 };
  return flat(draw(v, { highlight: new Set(["-99"]) }).ops) === flat(draw(v, { highlight: new Set() }).ops); });
T("eng", () => { const v = globeViewFor("GB-ENG", 72); return flat(draw(v, { highlight: new Set(["GB-ENG"]) }).ops) === flat(draw(v, { highlight: new Set(["GB"]) }).ops); });
// opts.gloss false / opts.rimMax (a zoomed-in globe): no gloss ellipse, the rim capped (the front decoration's canvas)
T("gloss_rim", () => { const v = { lon: -8, lat: 39.5, r: 260, cx: 282.5, cy: 150, w: 565, h: 300 }, hl = new Set(["PT"]);
  const front = (o) => vgDrawn(draw(v, Object.assign({ highlight: hl }, o)).ops).filter((x) => rimWidth(x.ops) > 0)[0] || null;
  const a = front({}), b = front({ gloss: false, rimMax: 4 }), c = front({ rimMax: 40 });
  return { aEll: hasGloss(a && a.ops), bEll: hasGloss(b && b.ops), aRim: rimWidth(a && a.ops), bRim: rimWidth(b && b.ops), cRim: rimWidth(c && c.ops) }; });
// B1-3 review 1: the badge's DPR cap (a 3x screen's badge is size x 2) and its 24-entry LRU; a badge drawn after a
// larger light keeps it (vgGlobe grows the shared light, never makes it smaller)
T("badge_cap", () => { _gBadges.clear(); window.devicePixelRatio = 3; vgShade(512); const c = globeBadge("JP", 72), light = _vgShadeCv.width;
  for (const i of ["FR", "DE", "IT", "ES", "PT", "GB", "IE", "NL", "BE", "CH", "AT", "PL", "CZ", "HU", "GR", "TR", "EG", "MA", "KE", "ZA", "BR", "AR", "CL", "PE", "MX"]) globeBadge(i, 72);
  window.devicePixelRatio = 2; return [c.width, light, _gBadges.size, _gBadges.has("JP|2|72"), _gBadges.has("FR|2|72"), _gBadges.has("DE|2|72"), _gBadges.has("MX|2|72")]; });
// opts.arcs, home and dots (round 16's route marks): a pass of their own after the decoration's front and the tiny
// places; an arc 3.6 rgba(6,26,52,.35) under 1.8 #fff, dashed [3,4] when estimated, its near-side points only; home
// white r 4.5 in a 2 px edge; a labelled stop r 7, the site green, its label; a plain one r 4; a far-side stop none
T("route_marks", () => { const C = countryCentroids(), v = { lon: 100, lat: 15, r: 100, cx: 120, cy: 120, w: 240, h: 240 }, far = [-100, 40];
  const c = draw(v, { highlight: new Set(["TH"]), arcs: [{ a: C.TH, b: C.VN, dashed: false }, { a: C.VN, b: far, dashed: true }], home: C.TH, dots: [{ ll: C.VN, label: "2" }, C.KH, far] });
  const ops = c.ops, front = ops.reduce((a, o, i) => (/^drawImage\(/.test(o) ? i : a), -1);
  const dashAt = (i) => { let d = "[]"; for (let k = front; k < i; k++) { const m = /^setLineDash\((.*)\)$/.exec(ops[k]); if (m) d = m[1]; } return d; };
  const marks = vgPaths(ops).filter((p) => p.i > front).map((p) => { const s = st(ops, p.i), a = p.cmds.find((q) => q[0] === "arc"), k = /^stroke/.test(p.op);
    return [k ? "stroke" : "fill", k ? s.strokeStyle : s.fillStyle, k ? s.lineWidth : null, a ? a[3] : dashAt(p.i), a ? null : p.cmds.filter((q) => /^(moveTo|lineTo)$/.test(q[0])).length]; });
  const n = Math.max(8, Math.ceil(distKm(C.VN, far) / 111.2 / 2)), all = gcPoints(C.VN, far, n), near = all.filter((q) => globeProject(q[0], q[1], v)[2]).length;
  return { front: front > 0, marks, near: [near, all.length], labels: ops.filter((o, i) => i > front && /^fillText\(/.test(o)).map((o) => o.split(",")[0]) }; });
// G10 for the badges, Task 19's "badge LRU" read as the LRU (B1-3 review 2, Appendix B 30): the 24 badges it keeps, one
// postcard's canvas, the "gd" slot and the light, over 24 badge boxes x dpr^2 (the dpr as drawn: capped at 2)
T("badge_g10", () => { const out = [], isos = Object.keys(countryCentroids()).filter((i) => i !== "-99").slice(0, 24);
  for (const d of [1, 1.5, 2, 3]) for (const px of [72, 104]) { window.devicePixelRatio = d; _gBadges.clear(); _vgDecor.delete("gd"); _vgShadeCv = null;
    let b = null; for (const i of isos) b = globeBadge(i, px);
    const dd = Math.min(d, 2), pc = vgRecCanvas(b.width, b.height);
    out.push([px + "@" + d, _gBadges.size, Math.round(canvasPx({ dom: [pc, ..._gBadges.values()], slot: "gd" }) / (24 * px * px * dd * dd) * 1000) / 1000]); }
  window.devicePixelRatio = 2; return out; });
T("errors", () => vgErrors.slice());
"""

# 'lo' not built yet: the badge is null and asks for it; globeDraw draws the sea disc in its decoration, false.
DRIVER_OWN = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgRecOn(); window.devicePixelRatio = 2; drainMicrotasks();
T("disc_first", () => { const c = vgRecCanvas(144, 144), r = globeDraw(c, globeViewFor("FR", 72), { highlight: new Set(["FR"]) });
  return [r, fillStyles(c.ops), vgDrawn(c.ops).length, !!vgLayerNow("lo"), _vgLayerP.has("lo")]; });
// B1-3 review 2: before 'lo' too, a canvas drawn over (opts.scale given) is not cleared; one without a scale is
T("disc_first_scale", () => { const v = globeViewFor("FR", 72), a = vgRecCanvas(144, 144), b = vgRecCanvas(144, 144);
  globeDraw(a, v, { highlight: new Set(["FR"]) }); globeDraw(b, v, { highlight: new Set(["FR"]), scale: 2 });
  const cl = (c) => c.ops.some((o) => o.startsWith("clearRect")); return [cl(a), cl(b), b.ops.includes("setTransform(2,0,0,2,0,0)"), !!vgLayerNow("lo")]; });
// each its own ask: globeDraw's above is dropped first (B1-3 review 1: one test hid the other's)
T("badge_kicks_lo", () => { _vgLayerP.clear(); _vgLayerOk.clear(); const a = globeBadge("JP", 72), n = vgLayerNow("lo") ? 1 : 0, asked = _vgLayerP.has("lo");
  drainMicrotasks(); return [a, n, asked, !!globeBadge("JP", 72)]; });
"""

js = jsc_json(HELPERS + DRIVER.replace("@@PROJ@@", PROJ).replace("@@VIEWS@@", VIEWS), SUBS, timeout=300)
own = jsc_json(HELPERS + DRIVER_OWN, SUBS, timeout=120)
results.append(ok("error" not in js and "error" not in own, "app.js and vg.js ran under jsc %s %s" % (js.get("error", ""), own.get("error", ""))))
if "error" in js or "error" in own:
    print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
    sys.exit(1)
errs = {k: v["error"] for d_ in (js, own) for k, v in d_.items() if isinstance(v, dict) and "error" in v}
results.append(ok(not errs, "every case ran %s" % (json.dumps(errs)[:900] if errs else "")))
G = lambda k: (js if k in js else own).get(k) if not (isinstance((js if k in js else own).get(k), dict) and "error" in (js if k in js else own).get(k)) else None
near = lambda a, b, e=1e-6: a is not None and b is not None and abs(a - b) <= e

rt = G("roundtrip") or {}
results.append(ok(rt.get("n") == 50 and not rt.get("bad"), "inverse(project(p)) = p within 1e-6 for 50 random visible points (%s)" % rt))
fs_ = G("farside") or [[0, 0, None]] * 4
results.append(ok(fs_[0][2] is True and fs_[1][2] is False and fs_[2][2] is False and fs_[3][2] is False,
                  "the centre is visible; the antipode, a point past the limb and the north pole seen from 60S are not (%s)" % [f[2] for f in fs_]))
results.append(ok(js.get("offdisc", 0) is None and "offdisc" in js, "a screen point off the disc has no inverse (%s)" % js.get("offdisc")))
c = G("centre") or [0, 0, 0]
results.append(ok(near(c[0], 60) and near(c[1], 70) and c[2] is True, "the view's centre projects to (cx, cy) (%s)" % c))
nn = G("north") or [0, 999, 0]
results.append(ok(near(nn[0], 60) and nn[1] < 70, "north is up: 10 degrees north of the centre is above it (%s)" % nn))
gc = G("gc") or []
results.append(ok(len(gc) == 3 and near(gc[1][0], 45) and near(gc[1][1], 0) and near(gc[0][0], 0) and near(gc[2][0], 90),
                  "gcPoints([0,0],[90,0],3) = [0,0],[45,0],[90,0] (%s)" % gc))
g2 = G("gc2") or {}
results.append(ok(g2.get("n") == 17 and g2.get("finite") and near(g2["first"][0], -74) and near(g2["last"][0], 139.7)
                  and near(g2["last"][1], 35.7) and g2.get("maxLat", 0) > 60,
                  "New York -> Tokyo: 17 points, ends exact, bows over the Arctic (max lat %s)" % g2.get("maxLat")))
gs = G("gcsame") or []
results.append(ok(len(gs) == 4 and all(near(p[0], 10) and near(p[1], 10) for p in gs), "a zero-length arc stays put (%s)" % gs))

vs = G("view_sct") or [{}, [0, 0]]
results.append(ok(near(vs[0].get("lon"), vs[1][0]) and near(vs[0].get("lat"), vs[1][1]) and vs[0].get("cx") == 36 and vs[0].get("cy") == 36
                  and 0 < vs[0].get("r", 0) <= 36, "globeViewFor('GB-SCT', 72) centres on GB's centroid (%s)" % vs))
vf = G("view_fr") or [{}, [0, 0]]
results.append(ok(near(vf[0].get("lon"), vf[1][0]) and near(vf[0].get("lat"), vf[1][1]), "globeViewFor('FR') centres on France (%s)" % vf))
vm = G("view_mc") or {}
results.append(ok(all(isinstance(vm.get(k), (int, float)) for k in ("lon", "lat", "r", "cx", "cy")) and 43 < vm.get("lat", 0) < 44.5,
                  "a microstate (Monaco) gets a finite view on itself (%s)" % vm))
vz = G("view_none") or {}
results.append(ok(all(isinstance(vz.get(k), (int, float)) for k in ("lon", "lat", "r", "cx", "cy")), "an unknown place still gets a finite view (%s)" % vz))

lu = G("lo_units") or {}
results.append(ok(lu.get("tokyo") == "JP" and lu.get("paris") == "FR" and lu.get("london") == "GB" and lu.get("brazil") == "BR"
                  and lu.get("madrid") == "ES" and lu.get("atl") == 0 and lu.get("mid") is True,
                  "'lo': JP at Tokyo, FR at Paris, GB at London, BR at Brasilia, ES at Madrid, the sea mid-Atlantic (%s)" % lu))

# B1-3 Task 15: the badge and the small globes in vector
bf = G("badge_fr")
results.append(ok(bf == [144, ["rgb(38,122,202)", "rgb(96,212,138)", "rgb(10,125,40)"], 0, True, True],
                  "badge_fr: 144 px for 72 at 2x; the sea, the land, then France in the site green; no borders; the gloss in its"
                  " front decoration; the graticule (%s)" % bf))
rg = G("ring") or {}
results.append(ok(len(rg.get("badge") or []) == 1 and 7 < rg["badge"][0] < 8 and rg.get("fr") == []
                  and all(len(rg.get(k) or []) == 1 and rg[k][0] <= 9 for k in ("big", "sg")),
                  "the tiny-place ring: %.2fpx on the 72px badge (as before), at most 9px on a big globe (Monaco %s, Singapore %s), none for France"
                  % ((rg.get("badge") or [0])[0], rg.get("big"), rg.get("sg"))))
cr = G("colors_rules") or {}
results.append(ok(cr and all(v is True for v in cr.values()) and len(cr) == 7,
                  "colours: one fill of a country's colour and nothing else changes (no outline, no glow; the Been green too), the"
                  " highlight wins, England colours the UK, -99 never, an empty Map = none, one dot (r <= 4, its colour) for each of"
                  " the %s tiny places' near-side ones (%s)" % (G("colors_counts"), cr)))
results.append(ok(G("scale_opt") == [False, True], "scale_opt: opts.scale draws over the canvas (no clearRect) under setTransform(4,0,0,4,0,0) (%s)" % G("scale_opt")))
results.append(ok(js.get("not_ready") is False and "not_ready" in js, "not_ready: 'lo' not in, globeDraw returns false (%r)" % js.get("not_ready")))
sea = G("sea") or []
results.append(ok(sea == ["rgb(38,122,202)", 0], "an open-sea view: the sea filled first, no highlight fill (%s)" % sea))
results.append(ok(G("n99") is True, "a -99 feature (N. Cyprus) is never highlighted: the same ops as no highlight (%s)" % G("n99")))
results.append(ok(G("eng") is True, "England highlights the UK (GUIDE_PARENT): the same ops (%s)" % G("eng")))
gl = G("gloss_rim") or {}
results.append(ok(gl == {"aEll": True, "bEll": False, "aRim": 10, "bRim": 4, "cRim": 10},
                  "globeDraw opts: gloss false drops the gloss ellipse, rimMax caps the rim (R 260: 10px -> 4; a cap above R/26"
                  " changes nothing) (%s)" % gl))
results.append(ok(G("errors") == [], "no error thrown in a timer or a frame (%s)" % G("errors")))
df = G("disc_first") or []
results.append(ok(df == [False, ["rgb(38,122,202)"], 2, False, True],
                  "before 'lo' is in: globeDraw draws the sea disc between its decoration's halo and front (two canvases), returns"
                  " false and asks for 'lo' (not in yet, asked for) (%s)" % df))
dfs = G("disc_first_scale")
results.append(ok(dfs == [True, False, True, False],
                  "  ... and a canvas drawn over (opts.scale 2) is not cleared, under setTransform(2...); one without a scale is (%s)" % dfs))
bg = G("badge_g10") or []
results.append(ok(len(bg) == 8 and all(r[1] == 24 and r[2] <= 3 for r in bg),
                  "G10, the badge LRU: its 24 badges, a postcard's canvas, the \"gd\" slot and the light within 3 x 24 badge boxes x dpr^2"
                  " at 72 and 104 px, 1x-3x (%s)" % bg))
bk = G("badge_kicks_lo")
results.append(ok(bk == [None, 0, True, True], "badge_kicks_lo: null until 'lo' is in, which it asks for itself; a badge once it lands (%s)" % bk))
bc = G("badge_cap")
results.append(ok(bc == [144, 512, 24, False, False, True, True],
                  "globeBadge: a 3x screen's 72 px badge is 144 px (DPR capped at 2); a larger light (512) is kept, not rebuilt for it;"
                  " the 24 most recent kept, the oldest let go (%s)" % bc))
rm = G("route_marks") or {}
A_, W_, G_ = "rgba(6,26,52,.35)", "#fff", "rgb(10,125,40)"
mk = rm.get("marks") or []
want_mk = [["stroke", A_, 3.6, "[]"], ["stroke", W_, 1.8, "[]"], ["stroke", A_, 3.6, "[3,4]"], ["stroke", W_, 1.8, "[3,4]"],
           ["fill", "#fff", None, 4.5], ["stroke", "rgba(6,26,52,.75)", 2, 4.5],
           ["fill", G_, None, 7], ["stroke", W_, 1.5, 7], ["fill", G_, None, 4], ["stroke", W_, 1.5, 4]]
near_ = rm.get("near") or [None, None]
results.append(ok(rm.get("front") is True and [m[:4] for m in mk] == want_mk and mk[2][4] == near_[0] and 0 < mk[2][4] < near_[1]
                  and rm.get("labels") == ["fillText(2"],
                  "globeDraw's route marks (arcs, home, dots), after the front and the tiny places: arcs 3.6 dark under 1.8 white,"
                  " dashed when estimated, near-side points only (%s of %s); home r 4.5; stops r 7 labelled and r 4; a far-side"
                  " stop none (%s)" % (mk[2][4] if len(mk) > 2 else None, near_[1], [m[:4] for m in mk])))
# the round 18 byte goldens are gone with the raster
results.append(ok(("GOLD" + "EN") not in open(os.path.abspath(__file__), encoding="utf-8").read(), "no byte goldens left in this test"))

# Doug's spin globe and the flat maps: byte for byte as on main (186e43e).
def fn_src(name):
    i = APP.find("\nfunction " + name + "(")
    if i < 0:
        return None
    j = APP.find("{", i)
    depth, k = 0, j
    while k < len(APP):
        ch = APP[k]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return APP[i + 1:k + 1]
        k += 1
    return None
PINNED = {
    "drawMap": "aa0698b20d771605",
    "startGlobe": "999b6d8f6094c4d1",
    "drawGlobe": "13e6957e226beeb5",
    "sphereCache": "c609927f61bf6e1d",
    "landMask": "c9235941abeac622",
}
for name, want in PINNED.items():
    s = fn_src(name)
    h = hashlib.sha256(s.encode("utf-8")).hexdigest()[:16] if s else None
    results.append(ok(h == want, "%s unchanged (sha256 %s)" % (name, h)))
a0, a1 = APP.find("// ---- small globes"), APP.find("// ---- end of small globes")
sec = APP[a0:a1] if 0 < a0 < a1 else ""
# its own comments may name them (to say it doesn't use them); the code never does
code = re.sub(r"^\s*//.*$", "", sec, flags=re.M)
results.append(ok(sec and not re.search(r"\b(drawGlobe|startGlobe|sphereCache|landMask|WORLD_LAND_ENC|_landMask|_sph)\b", code),
                  "the small-globe section calls none of the spin globe's code"))
# B1-2 Task 9a: the vector globes' code that runs only once d3 has loaded is public/vg.js. The guard covers it too: it
# names none of the spin globe's code, and every vg name (vg*, VG_*, _vg*) app.js declares at the top level is inside
# the small-globes section, so this guard sees each of them, wherever its code runs.
VGP = P("public", "vg.js")
VG = open(VGP, encoding="utf-8").read() if os.path.isfile(VGP) else ""
vcode = re.sub(r"^\s*//.*$", "", VG, flags=re.M)
results.append(ok(VG and not re.search(r"\b(drawGlobe|startGlobe|sphereCache|landMask|WORLD_LAND_ENC|_landMask|_sph)\b", vcode),
                  "public/vg.js calls none of the spin globe's code"))
vg_out = [m.group(1) for m in re.finditer(r"^(?:async\s+)?(?:function\*?\s+|(?:const|let|var)\s+)((?:vg|VG_|_vg)\w*)", APP, re.M)
          if not (a0 <= m.start() < a1)]
results.append(ok(0 < a0 < a1 and not vg_out,
                  "every vg name app.js declares lives in the small-globes section (outside it: %s)" % vg_out))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
