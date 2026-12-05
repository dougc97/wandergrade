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
"""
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
T("memo", () => { const a = vgLayer("lo"), b = vgLayer("lo"); drainMicrotasks(); return [a === b, vgFetched.length]; });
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

r = jsc_json("{" + PRELUDE + HELPERS + DRV3 + "}", SUBS)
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
pw = r.get("parent_wins")
ok(pw == [[n + ":10,125,40" for n in NATIONS]] * 2 + [[n + ":249,115,22" for n in NATIONS]],
   "the parent's own entry wins in either order; among nations, the first (%s)" % pw)
ok(r.get("memo") == [True, 1], "vgLayer is memoised: one request for 'mid', none for 'lo' (%s)" % r.get("memo"))

r = jsc_json(DRV_READY, SUBS, vendor=False)
ok(r.get("ready_retry") == {"first": "rejected", "second": "resolved", "scripts": 2},
   "ready_retry: a failed script rejects and clears the slot, the next call adds one that resolves (%s)" % r.get("ready_retry", r.get("error")))
rs = r.get("ready_src") or {}
ok(rs.get("n0") == 1 and rs.get("src") == ["/vendor/d3geo.js?v=" + re.search(r'const GEO_LIB_V = "([0-9a-f]{8})";', APP).group(1)] * 2
   and rs.get("head") == 2, "one same-origin script in document.head per try, ?v=GEO_LIB_V (%s)" % rs)
r = jsc_json(DRV_AFTER, SUBS, vendor=False)
ok(r.get("after_load") == {"beforeLoad": 0, "afterLoad": 1},
   "after_load: no script before the window's load event, one after it (%s)" % r.get("after_load", r.get("error")))

finish()
