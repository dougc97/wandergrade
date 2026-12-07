// vg.js: the vector globes' code that runs only once d3 has loaded (B1-2
// Task 9a, Appendix B 17). public/app.js's small-globes section loads it:
// vgReady() asks for /vendor/d3geo.js and /vg.js?v=VG_CODE_V together, after
// the page's load event, only when a globe draws, and resolves with d3g only
// once both have run. A page that draws no globe never asks for this file.
//
// A plain script, like app.js: its top-level names are globals (esbuild with
// no --format keeps them; scripts/test_min_js.py holds vg.min.js to that),
// and its functions read app.js's (G_RAD, GUIDE_PARENT, countryCentroids,
// globeProject, placeSpans, globeColorsOf, vgShade, VG_OCEAN, VG_UK,
// VG_FOLD...) when they run. Its top level only declares: it never runs d3
// or touches the page there, and it declares no name app.js declares (a
// second declaration would throw). Its last line sets vgLazyOk, the sentinel
// vgReady waits for.
//
// It goes out minified: scripts/build_min_js.py writes public/vg.min.js and
// vg.min.js.sha256 (the sha256 of the vg.js it was built from), writes
// VG_CODE_V (the first 8 hex of vg.min.js's sha256) into app.js, then builds
// app.min.js. server.py serves /vg.js as vg.min.js while that hash is vg.js's
// own (_vg_js_file), immutable with ?v=. After editing this file run
// /usr/bin/python3 scripts/build_min_js.py and commit app.js, app.min.js*,
// vg.js and vg.min.js* together.
//
// (Moved from app.js's small-globes section as it was at main 7daf5e9, the
// code unchanged; test_globe_math's guard covers this file too.)

// ---- the vector globes (B1): layers ------------------------------------------
// [lon, lat] (degrees) -> a unit vector
function vgVec(p) {
  const l = p[0] * G_RAD, f = p[1] * G_RAD, cf = Math.cos(f);
  return [cf * Math.cos(l), cf * Math.sin(l), Math.sin(f)];
}
function vgPolys(g) { return !g ? [] : g.type === "MultiPolygon" ? g.coordinates : g.type === "Polygon" ? [g.coordinates] : []; }
// The cap round a list of rings (a polygon, or a line as one ring): v the
// mean of the vertices' directions, a the widest angle from v to a vertex.
// Never culled (a = pi) when the mean is no direction at all.
function vgCap(rings) {
  let sx = 0, sy = 0, sz = 0;
  for (const ring of rings) for (const p of ring) { const q = vgVec(p); sx += q[0]; sy += q[1]; sz += q[2]; }
  const m = Math.hypot(sx, sy, sz);
  if (!(m > 1e-9)) return { v: [1, 0, 0], a: Math.PI };
  const v = [sx / m, sy / m, sz / m];
  let lo = 1;
  for (const ring of rings) for (const p of ring) {
    const q = vgVec(p), d = v[0] * q[0] + v[1] * q[1] + v[2] * q[2];
    if (d < lo) lo = d;
  }
  return { v, a: Math.acos(Math.max(-1, Math.min(1, lo))) + 1e-12 };
}
function vgUnit(code, geo, c) {
  const caps = vgPolys(geo.geometry).map(vgCap);
  let big = 0;
  for (const k of caps) if (k.a > big) big = k.a;
  if (!c) {   // no centroid: the direction of the largest polygon
    const k = caps.find((x) => x.a === big);
    c = k ? [Math.atan2(k.v[1], k.v[0]) / G_RAD, Math.asin(Math.max(-1, Math.min(1, k.v[2]))) / G_RAD] : [0, 0];
  }
  return { code, geo, caps, big, c };
}
// Culling helpers kept beside a layer (its border lines', lakes' and
// rivers' caps), out of the VgLayer shape.
const _vgAux = new WeakMap();
function vgAux(layer) {
  let a = _vgAux.get(layer);
  if (!a) {
    const lines = (g) => (!g ? [] : g.type === "LineString" ? [g.coordinates] : g.type === "MultiLineString" ? g.coordinates : []);
    a = { lines: layer.mesh.coordinates.map((ln) => vgCap([ln])),
          lakes: layer.lakes ? layer.lakes.features.map((f) => vgCap([].concat(...vgPolys(f.geometry)))) : [],
          rivers: layer.rivers ? layer.rivers.features.map((f) => vgCap(lines(f.geometry))) : [] };
    _vgAux.set(layer, a);
  }
  return a;
}
// Where a cap can be drawn in a view (B1-1c, a tap's repaint: vgPaintMap's
// clip, wlgPaintMarks): a function of the cap and a margin m (CSS px) giving
// its box [x0, y0, x1, y1], m wider each way, or null. Orthographic is a
// parallel projection, so it never draws two points further apart than their
// chord: a cap of radius a under a quarter turn lies within 2 r sin(a/2) of
// its centre's point (behind the globe or not); all of it within the disc.
// A wider cap: the disc's box.
function vgCapBoxes(view) {
  const R = view.r, cx = view.cx, cy = view.cy, l0 = view.lon * G_RAD, f0 = view.lat * G_RAD;
  const sl = Math.sin(l0), cl = Math.cos(l0), sf = Math.sin(f0), cf = Math.cos(f0);
  return (k, m) => {
    let x0 = cx - R, x1 = cx + R, y0 = cy - R, y1 = cy + R;
    if (k.a < Math.PI / 2) {
      const v = k.v, e = 2 * R * Math.sin(k.a / 2);
      const x = cx + R * (-sl * v[0] + cl * v[1]), y = cy - R * (-sf * cl * v[0] - sf * sl * v[1] + cf * v[2]);
      x0 = Math.max(x0, x - e); x1 = Math.min(x1, x + e); y0 = Math.max(y0, y - e); y1 = Math.min(y1, y + e);
    }
    return x0 > x1 || y0 > y1 ? null : [x0 - m, y0 - m, x1 + m, y1 + m];
  };
}

// 'lo' from world.geojson: a unit per site code (both -99 features in one
// "-99" unit, never coloured), its interior borders found here. A polygon a
// later feature repeats is the later one's alone (vgLoRepeats: Norway's
// copies of Svalbard are Svalbard's), as on the 2D map and the raster mask,
// where the later feature wins: a Been Norway leaves Svalbard to its own mark.
function vgBuildLo(geo) {
  const C = countryCentroids(), byCode = new Map(), rep = vgLoRepeats(geo);
  geo.features.forEach((f, fi) => {
    const code = String((f.properties && f.properties.iso) || "");
    if (!code || !f.geometry) return;
    const all = vgPolys(f.geometry), polys = all.filter((p, pi) => !rep.has(fi + ":" + pi));
    const e = byCode.get(code);
    if (e) { e.polys.push(...polys); e.cut = e.cut || polys.length !== all.length; }
    else byCode.set(code, { f, polys, cut: polys.length !== all.length });
  });
  const units = new Map();
  for (const [code, e] of byCode) {
    const one = !e.cut && e.polys.length === vgPolys(e.f.geometry).length;
    const geometry = one ? e.f.geometry : { type: "MultiPolygon", coordinates: e.polys };
    const feat = { type: "Feature", id: code, properties: { name: e.f.properties.name }, geometry };
    units.set(code, vgUnit(code, feat, code === "-99" ? null : C[code]));
  }
  const layer = { name: "lo", units, land: { type: "GeometryCollection", geometries: [...units.values()].map((u) => u.geo.geometry) },
                  mesh: { type: "MultiLineString", coordinates: vgLoMesh(geo) }, lakes: null, rivers: null, wg: null };
  vgAux(layer);
  return layer;
}
// The polygons of world.geojson that a later feature with another code
// repeats ("<feature>:<polygon>" indexes): the outer rings' vertex counts
// within a tenth (at least 1), shoelace areas within 2% and vertex means
// within 0.1 degree. Strict on purpose: an enclave or a crescent (Israel's
// and Croatia's middles lie in Palestine and Bosnia) is never a repeat. In
// world.geojson only Norway's three Svalbard polygons are.
function vgLoRepeats(geo) {
  const P = [], out = new Set();
  geo.features.forEach((f, fi) => {
    if (!f.geometry) return;
    const code = String((f.properties && f.properties.iso) || "");
    vgPolys(f.geometry).forEach((p, pi) => {
      const r = p[0] || [], n = Math.max(1, r.length - 1);
      let a = 0, x = 0, y = 0;
      for (let i = 0; i < n; i++) { const q = r[i], s = r[i + 1] || r[0]; x += q[0]; y += q[1]; a += q[0] * s[1] - s[0] * q[1]; }
      P.push({ fi, pi, code, n, a: Math.abs(a / 2), x: x / n, y: y / n });
    });
  });
  for (const A of P) {
    for (const B of P) {
      if (B.fi <= A.fi || B.code === A.code || Math.abs(A.x - B.x) > 0.1 || Math.abs(A.y - B.y) > 0.1) continue;
      if (Math.abs(A.n - B.n) <= Math.max(1, A.n / 10) && Math.abs(A.a - B.a) <= 0.02 * Math.max(A.a, B.a)) { out.add(A.fi + ":" + A.pi); break; }
    }
  }
  return out;
}
// world.geojson's interior borders: the segments found in exactly two
// different features (a segment = its two ends, either way round), each
// once, joined into maximal runs along a ring with the same feature pair
// (a run through the ring's start joined up). A segment seen in one feature
// only is coast and left out (the land's edge is crisp on its own), and so
// is one with both ends on |lon| = 180 (the cut, not a border).
function vgLoMesh(geo) {
  const rings = [];
  geo.features.forEach((f, fi) => { for (const poly of vgPolys(f.geometry)) for (const ring of poly) rings.push([fi, ring]); });
  const key = (a, b) => (a[0] < b[0] || (a[0] === b[0] && a[1] <= b[1]) ? a[0] + "," + a[1] + "|" + b[0] + "," + b[1] : b[0] + "," + b[1] + "|" + a[0] + "," + a[1]);
  const owners = new Map();
  for (const [fi, ring] of rings) {
    for (let i = 0; i + 1 < ring.length; i++) {
      const k = key(ring[i], ring[i + 1]), o = owners.get(k);
      if (!o) owners.set(k, [fi]); else if (o.indexOf(fi) < 0) o.push(fi);
    }
  }
  const cut = (p) => Math.abs(Math.abs(p[0]) - 180) < 1e-9, done = new Set(), out = [];
  for (const [, ring] of rings) {
    const runs = [];
    let cur = null;
    for (let i = 0; i + 1 < ring.length; i++) {
      const a = ring[i], b = ring[i + 1], k = key(a, b), o = owners.get(k);
      if (o.length !== 2 || done.has(k) || (cut(a) && cut(b))) { cur = null; continue; }
      done.add(k);
      const pair = Math.min(o[0], o[1]) + "|" + Math.max(o[0], o[1]);
      if (cur && cur.pair === pair) cur.pts.push(b);
      else { cur = { pts: [a, b], pair, i0: i }; runs.push(cur); }
      cur.i1 = i;
    }
    if (runs.length > 1) {
      const f0 = runs[0], fl = runs[runs.length - 1];
      if (f0.i0 === 0 && fl.i1 === ring.length - 2 && f0.pair === fl.pair) { fl.pts.push(...f0.pts.slice(1)); runs.shift(); }
    }
    for (const r of runs) out.push(r.pts);
  }
  return out;
}
// A TopoJSON layer ('mid', a guide's 'g:XX'): units from the object
// "units" (id = code), the borders d3 finds between two different units,
// lakes and rivers when the file has them. A guide layer's unit works its
// centroid (c, d3's geoCentroid) out when first read, and keeps it: Where to
// stay never reads it, and it was half of vgBuildTopo, 3-5 ms of a big
// guide's first draw at 4x CPU (RU 4.6, CA 3.0, ID 2.8; B1-2 gate 1). 'mid'
// works it out here, as before.
function vgBuildTopo(topo, name) {
  const d3 = window.d3g, units = new Map(), lazy = String(name).startsWith("g:");
  for (const f of d3.feature(topo, topo.objects.units).features) {
    if (!f.geometry || f.id == null) continue;
    const code = String(f.id);
    if (!lazy) { units.set(code, vgUnit(code, f, d3.geoCentroid(f))); continue; }
    const u = vgUnit(code, f, [0, 0]);
    let c = null;
    Object.defineProperty(u, "c", { configurable: true, enumerable: true,
      get: () => c || (c = d3.geoCentroid(f)), set: (v) => { c = v; } });
    units.set(code, u);
  }
  const o = topo.objects;
  const layer = { name, units, land: { type: "GeometryCollection", geometries: [...units.values()].map((u) => u.geo.geometry) },
                  mesh: d3.mesh(topo, o.units, (a, b) => a !== b),
                  lakes: o.lakes ? d3.feature(topo, o.lakes) : null, rivers: o.rivers ? d3.feature(topo, o.rivers) : null, wg: topo.wg || null };
  vgAux(layer);
  return layer;
}
// The colours as a layer draws them: through GUIDE_PARENT (the parent's own
// entry wins; among its places, the first), and on a layer that has the UK's
// four nations, GB's colour on all four (Doug's whole-UK rule: Been or Want
// to go anywhere in the UK colours the UK, at every level of detail, so no
// colour changes when detail loads). -99, X-* and codes the layer lacks are
// dropped, but for 'lo''s dot-only places (vgLoDot: BQ, its dot alone). The
// places a detailed layer splits off from a site country that
// world.geojson draws as part of it, or not at all (VG_FOLD: France's
// overseas regions, French Guiana, Guadeloupe, Martinique, Reunion and
// Mayotte; Appendix B 15), take that country's colour unless they have
// their own, so a Been France keeps them coloured when 'mid' loads.
// (Svalbard is its own place on every level: world.geojson's own feature
// wins over Norway's copy, vgBuildLo. X-KAS, Siachen, stays unclaimed.)
// (VG_UK and VG_FOLD are app.js's: its Wander List tap, wlgFlatCode, reads them too.)
function vgColorsFor(layer, colors) {
  const by = new Map();
  for (const [iso0, c] of colors || []) {
    const iso = GUIDE_PARENT[iso0] || iso0;
    if (!c || (iso0 !== iso && by.has(iso))) continue;
    by.set(iso, c);
  }
  const out = new Map(), uk = layer.units.has("GB-ENG") && by.get("GB");
  for (const [iso, c] of by) {
    if (iso === "-99" || iso.startsWith("X-") || !(layer.units.has(iso) || vgLoDot(layer, iso)) || (uk && VG_UK.includes(iso))) continue;
    out.set(iso, c);
  }
  if (uk) for (const n of VG_UK) if (layer.units.has(n)) out.set(n, uk);
  for (const p in VG_FOLD) {
    const c = out.get(p);
    if (c) for (const s of VG_FOLD[p]) if (layer.units.has(s) && !out.has(s)) out.set(s, c);
  }
  return out;
}
// Highlighted places as a layer has them: the code itself, else its
// GUIDE_PARENT; GB on a layer with the four nations is all four. -99
// never; an X-* unit (land that is no site country) only as named itself,
// by a guide's hl (B1-2, spec 8.3: Akrotiri, X-WSB, which holds Cyprus's
// Kourion, in Cyprus's).
function vgCodesFor(layer, codes) {
  const out = new Set();
  for (const c0 of codes || []) {
    const c = layer.units.has(c0) ? c0 : GUIDE_PARENT[c0] || c0;
    if (c === "-99" || (c.startsWith("X-") && c !== c0)) continue;
    if (c === "GB" && layer.units.has("GB-ENG")) { for (const n of VG_UK) if (layer.units.has(n)) out.add(n); }
    else if (layer.units.has(c) || vgLoDot(layer, c)) out.add(c);
  }
  return out;
}
// A place 'lo' has no shape for but the flat map dots once it is marked
// (drawMap's geometry-less place: Caribbean Netherlands, BQ; B1-2 Task 13b,
// flat-map parity for the globe's tap). On 'lo' a mark or a highlight keeps
// it (vgColorsFor, vgCodesFor: a code with no unit, which vgPaintMap never
// fills) and vgTinyDots dots it at countryCentroids' point, drawMap's own;
// a layer with its unit ('mid') draws that, as before.
const VG_LO_DOTS = ["BQ"];
function vgLoDot(layer, code) { return layer.name === "lo" && VG_LO_DOTS.includes(code) && !layer.units.has(code); }

// ---- the vector globes (B1): drawing -----------------------------------------
// A view is today's {lon, lat, r, cx, cy, w, h} (CSS px). d3's orthographic
// with the same centre agrees with globeProject (test_vglobe: 1e-6); it
// clips to the hemisphere, and to the box once the sphere is larger.
function vgProjection(view) {
  const W = view.w || view.cx * 2, H = view.h || view.cy * 2;
  const p = window.d3g.geoOrthographic().rotate([-view.lon, -view.lat]).scale(view.r).translate([view.cx, view.cy]).clipAngle(90);
  if (view.cx - view.r < 0 || view.cy - view.r < 0 || view.cx + view.r > W || view.cy + view.r > H) p.clipExtent([[0, 0], [W, H]]);
  return p;
}
// The site's globe look (round 16's colours and light, unchanged)
const VG_LAND = "rgb(96,212,138)", VG_HLC = "rgb(10,125,40)";   // VG_OCEAN is app.js's (its sea disc before a layer)
const VG_BORDER = "rgba(0,0,0,0.1)", VG_GRAT_C = "rgba(255,255,255,.14)";
let _vgGrat = null;
function vgGrat() {   // 30 degrees, as round 16's: meridians to 85, parallels 60S-60N
  if (_vgGrat) return _vgGrat;
  const lines = [];
  for (let lo = -180; lo < 180; lo += 30) { const l = []; for (let la = -85; la <= 85; la += 5) l.push([lo, la]); lines.push(l); }
  for (let la = -60; la <= 60; la += 30) { const l = []; for (let lo = -180; lo <= 180; lo += 5) l.push([lo, la]); lines.push(l); }
  return (_vgGrat = { type: "MultiLineString", coordinates: lines });
}
// cap (v, a) can show in the view: within a of the visible angle round the
// centre (asin of the farthest box corner over r; the hemisphere when the
// whole disc fits)
function vgSeen(view) {
  const W = view.w || view.cx * 2, H = view.h || view.cy * 2, cx = view.cx, cy = view.cy;
  const far = Math.max(Math.hypot(cx, cy), Math.hypot(W - cx, cy), Math.hypot(cx, H - cy), Math.hypot(W - cx, H - cy));
  const vis = Math.asin(Math.min(1, far / view.r)), c = vgVec([view.lon, view.lat]);
  return (k) => { const t = vis + k.a; return t >= Math.PI || c[0] * k.v[0] + c[1] * k.v[1] + c[2] * k.v[2] > Math.cos(t); };
}
// Recon D's fast path. A polygon wholly on the near side (its cap inside the
// hemisphere: no clipping at the horizon) is projected directly from its
// vertices' unit vectors, kept per layer, by the view's rotation (no trig a
// vertex) into planar rings reused frame to frame, and drawn by d3's
// identity geoPath; only polygons crossing the horizon go through the
// clipping projection. d3 resamples none of these short Natural Earth edges
// (test_vglobe: the same paths at precision 0.71 and 1), so the drawing is
// d3's. At k 1 280 of 290 visible 'lo' polygons take it: a 4x-CPU frame's JS
// fell from 20 ms to about 8.
const _vgFast = new WeakMap();
function vgFastOf(layer) {
  let f = _vgFast.get(layer);
  if (!f) {
    f = new Map();
    for (const u of layer.units.values()) {
      f.set(u.code, vgPolys(u.geo.geometry).map((poly) => {
        const rings = poly.map((ring) => {
          const v = new Float64Array(ring.length * 3), xy = [];
          ring.forEach((p, i) => { const q = vgVec(p); v[3 * i] = q[0]; v[3 * i + 1] = q[1]; v[3 * i + 2] = q[2]; xy.push([0, 0]); });
          return { v, xy };
        });
        return { rings, coords: rings.map((r) => r.xy) };
      }));
    }
    _vgFast.set(layer, f);
  }
  return f;
}
// A unit as the frame draws it: [] (culled: no cap can show), or up to two
// items {flat, f}: its near-side polygons as one planar Feature (flat: the
// identity path) and the rest that can show as one spherical Feature (d3's
// clipping path; the unit's own Feature when that is all of it). id = code.
function vgSplit(u, seen, fast, rot) {
  const fp = fast.get(u.code), c = rot.c;
  let flat = null, sph = null;
  for (let i = 0; i < u.caps.length; i++) {
    const k = u.caps[i];
    if (!seen(k)) continue;
    if (k.a < Math.PI / 2 && c[0] * k.v[0] + c[1] * k.v[1] + c[2] * k.v[2] > Math.sin(k.a) + 1e-9) {
      for (const r of fp[i].rings) {
        const v = r.v, xy = r.xy;
        for (let j = 0, o = 0; j < xy.length; j++, o += 3) {
          const p = xy[j];
          p[0] = rot.cx + rot.r * (rot.ex * v[o] + rot.ey * v[o + 1]);
          p[1] = rot.cy - rot.r * (rot.nx * v[o] + rot.ny * v[o + 1] + rot.nz * v[o + 2]);
        }
      }
      (flat || (flat = [])).push(fp[i].coords);
    } else (sph || (sph = [])).push(i);
  }
  const out = [];
  if (flat) out.push({ flat: true, f: { type: "Feature", id: u.code, properties: null, geometry: { type: "MultiPolygon", coordinates: flat } } });
  if (sph) {
    const polys = vgPolys(u.geo.geometry);
    out.push({ flat: false, f: sph.length === polys.length ? u.geo
      : { type: "Feature", id: u.code, properties: null, geometry: { type: "MultiPolygon", coordinates: sph.map((i) => polys[i]) } } });
  }
  return out;
}
// The map layer of one globe into ctx (CSS px scaled by opts.scale, by
// default the canvas's width over view.w); the caller clears and draws the
// decoration (vgDecor) round it. Order (pinned by test_vglobe): the ocean
// disc, all land, each colour, the highlight (it wins over a colour), lakes,
// rivers (1 CSS px), interior borders, then the light: vgShade drawn over
// the disc under "multiply" (fills and borders are lit, as the raster's
// pixels were); then, unlit, the highlight's white outline (hlLine CSS px,
// default 1) with a 45% white glow as wide again outside it (one path for its
// clip and both strokes, joins bevelled, the disc's clip only where the disc
// leaves part of the box: 2-5 ms off Where to stay's first draw at 4x CPU,
// B1-2 review 2), and the 30
// degree graticule. Borders: none when r < 60 or opts.borders "none", else
// clamp(r/350, 0.3, 0.6) CSS px of a 10% darkening (never black). Units
// whose every cap is outside the view are skipped (culled); a unit partly
// in view draws only its polygons that can show, those wholly on the near
// side by the fast path (vgSplit). opts: {colors (Map code ->
// [r, g, b], vgColorsFor's), highlight (Set), hlLine, borders: "auto" |
// "none", graticule (true), water (true), shade: "draw" | "none" (the
// surface shades with a multiply canvas of its own), scale, precision (d3's
// resampling, CSS px: a moving frame's coarser 1 against the default 0.71
// took 4 ms off a 4x-CPU frame), lines: "hair" (a moving frame: the borders
// and the graticule at most one device px wide, their alpha scaled by the
// width they lost, so they keep their weight; a canvas draws a line of one
// device px or less as a hairline, without stroking its outline: 8-9 ms off
// a 4x-CPU frame at k 1-1.6, where moving frames sat at the 33 ms limit;
// and the highlight's edge one white hairline on its outline, unclipped: the
// clip and the two wide strokes were 9-10 ms of a 4x-CPU Trip frame for a
// route through Canada and the US, the disc's clip alone 2.5 ms; B1-3
// review 2)}.
// Thin lines (borders, rivers, graticule)
// join bevelled: round joins on thousands of short segments cost 3-7 ms of
// raster a frame for nothing visible at 1 px. Returns {drawn, culled} (units),
// fast: true when the fast path drew any polygon.
// opts.clip (B1-1c, a tap's repaint: wlgPaintMarks): [[x0, y0, x1, y1], ...]
// CSS px, the rects the caller has clipped the context to: only what can
// reach them (vgCapBoxes, with the widest line's half and a px of
// antialiasing) is projected and drawn, in the full frame's order (a colour
// keeps its place when none of its units reach them: an enclave stays over
// its surround), the graticule whole; inside them it draws the shapes a full
// paint draws there, in its order and styles (a browser may antialias an
// edge pixel a few levels apart, as it does when a colour's path has one
// country more).
function vgPaintMap(ctx, view, layer, opts) {
  opts = opts || {};
  const W = view.w || view.cx * 2, H = view.h || view.cy * 2, cx = view.cx, cy = view.cy, R = view.r, TAU = Math.PI * 2;
  const proj = vgProjection(view);
  if (opts.precision) proj.precision(opts.precision);
  const s = opts.scale || ctx.canvas.width / W, path = window.d3g.geoPath(proj, ctx), seen = vgSeen(view);
  const flatPath = window.d3g.geoPath(null, ctx), fast = vgFastOf(layer);
  const l0 = view.lon * G_RAD, f0 = view.lat * G_RAD, sl = Math.sin(l0), cl = Math.cos(l0), sf = Math.sin(f0), cf = Math.cos(f0);
  const rot = { c: vgVec([view.lon, view.lat]), cx, cy, r: R, ex: -sl, ey: cl, nx: -sf * cl, ny: -sf * sl, nz: cf };
  const cols = opts.colors, hl = opts.highlight ? vgCodesFor(layer, opts.highlight) : null;
  const clip = opts.clip || null, box = clip && vgCapBoxes(view), edge = 1 + 2 * (opts.hlLine || 1);
  const meets = clip ? (k) => { const b = box(k, edge); return !!b && clip.some((c) => b[0] <= c[2] && b[2] >= c[0] && b[1] <= c[3] && b[3] >= c[1]); } : null;
  const shown = meets ? (k) => seen(k) && meets(k) : seen;
  const land = [], byCol = new Map(), hlGeo = [];
  let drawn = 0, culled = 0, flats = 0;
  for (const u of layer.units.values()) {
    const g = vgSplit(u, shown, fast, rot);
    if (!g.length && !(meets && u.caps.some(seen))) { culled++; continue; }
    drawn++;
    if (g.length && g[0].flat) flats++;
    land.push(...g);
    if (hl && hl.has(u.code)) { hlGeo.push(...g); continue; }
    const c = cols && cols.get(u.code);
    if (!c) continue;
    const k = "rgb(" + c[0] + "," + c[1] + "," + c[2] + ")";
    const list = byCol.get(k);
    if (list) list.push(...g); else byCol.set(k, g.slice());
  }
  const draw = (g) => (g.flat ? flatPath : path)(g.f);
  const fill = (style, geos) => { if (clip && !geos.length) return; ctx.fillStyle = style; ctx.beginPath(); for (const g of geos) draw(g); ctx.fill(); };
  // a line w CSS px wide in rgba(rgb, a) (plain: that colour's constant), or a hairline (opts.lines)
  const pen = (rgb, a, w, plain) => {
    if (opts.lines === "hair" && w * s > 1) { ctx.lineWidth = 1 / s; ctx.strokeStyle = "rgba(" + rgb + "," + +Math.min(1, a * w * s).toFixed(3) + ")"; }
    else { ctx.lineWidth = w; ctx.strokeStyle = plain; }
  };
  ctx.save();
  ctx.setTransform(s, 0, 0, s, 0, 0);
  ctx.fillStyle = VG_OCEAN;
  ctx.beginPath(); ctx.arc(cx, cy, R, 0, TAU); ctx.fill();
  fill(VG_LAND, land);
  for (const [k, geos] of byCol) fill(k, geos);
  if (hlGeo.length) fill(VG_HLC, hlGeo);
  const aux = vgAux(layer);
  if (opts.water !== false) {
    if (layer.lakes) {
      // through d3's clipping path (fill() draws {flat, f} pieces: a bare Feature would draw nothing)
      const lakes = layer.lakes.features.filter((f, i) => shown(aux.lakes[i])).map((f) => ({ flat: false, f }));
      if (lakes.length) fill(VG_OCEAN, lakes);
    }
    const rv = layer.rivers && meets ? layer.rivers.features.filter((f, i) => meets(aux.rivers[i])) : null;
    if (layer.rivers && layer.rivers.features.length && (!rv || rv.length)) {
      ctx.strokeStyle = VG_OCEAN; ctx.lineWidth = 1; ctx.lineJoin = "bevel";
      ctx.beginPath(); path(rv ? { type: "FeatureCollection", features: rv } : layer.rivers); ctx.stroke();
    }
  }
  if (opts.borders !== "none" && R >= 60) {
    const all = layer.mesh.coordinates, lines = all.filter((ln, i) => shown(aux.lines[i]));
    if (lines.length) {
      pen("0,0,0", 0.1, Math.min(0.6, Math.max(0.3, R / 350)), VG_BORDER); ctx.lineJoin = "bevel";
      ctx.beginPath(); path(lines.length === all.length ? layer.mesh : { type: "MultiLineString", coordinates: lines }); ctx.stroke();
    }
  }
  if (opts.shade !== "none") {
    ctx.globalCompositeOperation = "multiply";
    ctx.drawImage(vgShade(), cx - R, cy - R, 2 * R, 2 * R);
    ctx.globalCompositeOperation = "source-over";
  }
  if (hlGeo.length && opts.lines === "hair") {   // a moving frame: one white hairline on the edge, no clip
    ctx.lineJoin = "bevel"; ctx.lineWidth = 1 / s; ctx.strokeStyle = "#fff";
    ctx.beginPath(); for (const g of hlGeo) draw(g); ctx.stroke();
  } else if (hlGeo.length) {   // outside the highlight only, and only on the disc
    const lw = opts.hlLine || 1, o = 4 * lw + 4, out = (x, y) => (x - cx) ** 2 + (y - cy) ** 2 > (R - 2) ** 2;
    ctx.save();
    if (out(0, 0) || out(W, 0) || out(0, H) || out(W, H)) { ctx.beginPath(); ctx.arc(cx, cy, R, 0, TAU); ctx.clip(); }
    // one path: the clip's frame (far enough out that its own stroke never shows) and the highlight
    ctx.beginPath(); ctx.rect(-o, -o, W + 2 * o, H + 2 * o); for (const g of hlGeo) draw(g); ctx.clip("evenodd");
    ctx.lineJoin = "bevel";
    ctx.strokeStyle = "rgba(255,255,255,.45)"; ctx.lineWidth = 4 * lw; ctx.stroke();
    ctx.strokeStyle = "#fff"; ctx.lineWidth = 2 * lw; ctx.stroke();
    ctx.restore();
  }
  if (opts.graticule !== false) {
    pen("255,255,255", 0.14, 1, VG_GRAT_C); ctx.lineJoin = "bevel";
    ctx.beginPath(); path(vgGrat()); ctx.stroke();
  }
  ctx.restore();
  return flats ? { drawn, culled, fast: true } : { drawn, culled };
}
// The "zoom" dots (vgPaintTiny) a view shows, in drawing order (the last on
// top): {code, x, y (CSS px), rad, c}. The Wander List globe's tap reads
// them here too (wlgHit), so it hits what is drawn. A place 'lo' has no
// shape for (vgLoDot: BQ) is always a dot there, at countryCentroids' point.
function vgTinyDots(view, layer, colors, highlight) {
  const R = view.r, rad = Math.min(4, Math.max(2.5, R * 0.04)), cols = new Map(colors || []), out = [];
  for (const code of vgCodesFor(layer, highlight)) cols.set(code, G_HL);
  for (const [code, c] of cols) {
    const u = layer.units.get(code), p = u ? u.c : vgLoDot(layer, code) && countryCentroids()[code];
    if (!p || (u && 2 * u.big * R >= 4)) continue;
    const q = globeProject(p[0], p[1], view);
    if (q[2]) out.push({ code, x: q[0], y: q[1], rad, c });
  }
  return out;
}
// The unit a layer draws at p ([lon, lat]), or null over the sea: d3's
// geoContains on the polygons whose caps can hold p (vgCap's v and a; a cap
// of a quarter turn or more is always tried), smallest cap first, the first
// that holds it winning: an enclave a layer draws over its surround with no
// hole for it (San Marino, Vatican City, Monaco on 'lo') is the enclave's,
// as on the 2D map, which lists them later, on top. A lake inside a country
// is that country's (the 2D map has no lakes). The Wander List globe's tap
// (wlgHit) asks it of the layer its frame drew.
function vgUnitAt(layer, p) {
  const d3 = window.d3g, q = vgVec(p), H = Math.PI / 2, cand = [];
  if (!d3 || !layer) return null;
  for (const u of layer.units.values()) {
    for (let i = 0; i < u.caps.length; i++) {
      const k = u.caps[i];
      if (k.a < H && q[0] * k.v[0] + q[1] * k.v[1] + q[2] * k.v[2] < Math.cos(k.a) - 1e-9) continue;
      cand.push({ a: k.a, u, i });
    }
  }
  cand.sort((x, y) => x.a - y.a);
  for (const c of cand) if (d3.geoContains({ type: "Polygon", coordinates: vgPolys(c.u.geo.geometry)[c.i] }, p)) return c.u;
  return null;
}
// Places too small to see, drawn after the front decoration (or last on a
// map canvas). "zoom" (the zoomable Wander List): a coloured unit whose
// largest polygon is under 4 CSS px across (2 big r < 4) gets a dot in its
// colour at c, radius min(4, max(2.5, r 0.04)), a 1.2 px white edge; as
// you zoom in, the dot gives way to the shape. "spans" (badge, Trip,
// locator): round 16's rule, unchanged: a highlighted place spanning under
// 1.5 degrees gets a ring min(9, max(5, r 0.26)) and a 1.8 px green dot, a
// coloured one a dot. "none": nothing.
function vgPaintTiny(ctx, view, layer, opts) {
  opts = opts || {};
  const mode = opts.tiny || "none";
  if (mode !== "zoom" && mode !== "spans") return;
  const W = view.w || view.cx * 2, s = opts.scale || ctx.canvas.width / W, R = view.r, TAU = Math.PI * 2;
  const dot = (q, rad, c) => {
    ctx.beginPath(); ctx.arc(q[0], q[1], rad, 0, TAU);
    ctx.fillStyle = "rgb(" + c[0] + "," + c[1] + "," + c[2] + ")"; ctx.fill();
    ctx.lineWidth = 1.2; ctx.strokeStyle = "#fff"; ctx.stroke();
  };
  ctx.save();
  ctx.setTransform(s, 0, 0, s, 0, 0);
  if (mode === "zoom") {
    for (const d of vgTinyDots(view, layer, opts.colors, opts.highlight)) dot([d.x, d.y], d.rad, d.c);
  } else {
    const spans = placeSpans(), C = countryCentroids();
    for (const iso0 of opts.highlight || []) {
      const iso = GUIDE_PARENT[iso0] || iso0, c = C[iso];
      if (iso === "-99" || !c || (spans[iso] != null && spans[iso] >= 1.5)) continue;
      const q = globeProject(c[0], c[1], view);
      if (!q[2]) continue;
      ctx.beginPath(); ctx.arc(q[0], q[1], Math.min(9, Math.max(5, R * 0.26)), 0, TAU);
      ctx.lineWidth = 3.4; ctx.strokeStyle = "rgba(6,26,52,.4)"; ctx.stroke();
      ctx.lineWidth = 1.8; ctx.strokeStyle = "#fff"; ctx.stroke();
      ctx.beginPath(); ctx.arc(q[0], q[1], 1.8, 0, TAU); ctx.fillStyle = VG_HLC; ctx.fill();
    }
    const cols = globeColorsOf({ colors: opts.colors });
    if (cols.size) {
      const hlP = new Set([...(opts.highlight || [])].map((i) => GUIDE_PARENT[i] || i)), rad = Math.min(4, Math.max(2.5, R * 0.04));
      for (const [iso, c] of cols) {
        const p = C[iso];
        if (hlP.has(iso) || !p || (spans[iso] != null && spans[iso] >= 1.5)) continue;
        const q = globeProject(p[0], p[1], view);
        if (q[2]) dot(q, rad, c);
      }
    }
  }
  ctx.restore();
}

// ---- the Wander List globe's tap repaint (B1-1c; runs only after a tap found a place on a loaded layer) ----
// wlgShow calls it only while _wlg.tapping, which wlgMarkAt sets only when wlgHit found a place on a layer
// vgLayerNow has, and a layer is in only once vgReady resolved. _wlg, wlgPaced and the rest are app.js's.
// A tap's mark repainted where it changed (B1-1c, review pass 1: spec 8's
// full-screen speed): on the frame on screen as wlgPaint drew it (its
// canvas, view, layer and lines; a moving frame's too, under any zoom
// gesture's CSS transform, which it leaves to its own rest redraw), the
// boxes of the places whose colour changed (each of their polygons that can
// show, vgCapBoxes; a tiny place's dot, before or after; device-px aligned)
// cleared and drawn again, clipped to them (vgPaintMap's clip: only what can
// reach them, in the frame's own order; the dots on top), so inside them it
// draws what a full paint draws there and outside them nothing changes. The
// view, level, projection time and pending redraws are left as they were.
// false (nothing drawn: wlgShow paints the whole frame): no frame (the sea
// disc), or its canvas since swapped or resized.
function wlgPaintMarks() {
  const f = _wlg.frame, box = _wlg.box, cv = f && f.cv;
  if (!f || cv !== _wlg.cv || cv.width !== f.cw || cv.height !== f.ch || !box || !box.isConnected) return false;
  const x = cv.getContext("2d");
  if (!x) return false;
  if (_wlg.pm) wlgPaced(performance.now());  // a moving frame's cost ends here, at the latest
  const v = f.view, layer = f.layer, s = f.cw / v.w, colors = vgColorsFor(layer, _wlg.marks || new Map());
  const was = f.colors, codes = new Set(), key = (c) => (c ? c.join() : "");
  for (const [c, col] of was) if (key(colors.get(c)) !== key(col)) codes.add(c);
  for (const c of colors.keys()) if (!was.has(c)) codes.add(c);
  f.colors = colors;
  // the changed boxes in device px, 2 CSS px wider (antialiasing, a border's half), on the canvas; one touching or
  // overlapping another joins it, and the grown box joins any other it now touches (no box left inside or across
  // another); past 24, one box round them all
  let rs = [];
  const add = (b) => {
    if (!b) return;
    const r = [Math.max(0, Math.floor((b[0] - 2) * s)), Math.max(0, Math.floor((b[1] - 2) * s)), Math.min(f.cw, Math.ceil((b[2] + 2) * s)), Math.min(f.ch, Math.ceil((b[3] + 2) * s))];
    if (r[2] <= r[0] || r[3] <= r[1]) return;
    for (let i = rs.length - 1; i >= 0; i--) {
      const q = rs[i];
      if (r[0] > q[2] || r[2] < q[0] || r[1] > q[3] || r[3] < q[1]) continue;
      r[0] = Math.min(r[0], q[0]); r[1] = Math.min(r[1], q[1]); r[2] = Math.max(r[2], q[2]); r[3] = Math.max(r[3], q[3]);
      rs.splice(i, 1); i = rs.length;       // grown: look again at every box left
    }
    rs.push(r);
  };
  const capBox = vgCapBoxes(v), seen = vgSeen(v);
  for (const c of codes) { const u = layer.units.get(c); if (u) for (const k of u.caps) if (seen(k)) add(capBox(k, 0)); }
  for (const d of vgTinyDots(v, layer, was).concat(vgTinyDots(v, layer, colors))) if (codes.has(d.code)) add([d.x - d.rad - 1, d.y - d.rad - 1, d.x + d.rad + 1, d.y + d.rad + 1]);
  if (!rs.length) return true;              // nothing on show changed (the far side, a place this level never draws)
  if (rs.length > 24) rs = [rs.reduce((a, q) => [Math.min(a[0], q[0]), Math.min(a[1], q[1]), Math.max(a[2], q[2]), Math.max(a[3], q[3])])];
  x.save();
  x.setTransform(1, 0, 0, 1, 0, 0);
  for (const r of rs) x.clearRect(r[0], r[1], r[2] - r[0], r[3] - r[1]);
  x.beginPath();
  for (const r of rs) x.rect(r[0], r[1], r[2] - r[0], r[3] - r[1]);
  x.clip();
  vgPaintMap(x, v, layer, Object.assign({ colors, shade: "none", clip: rs.map((r) => r.map((n) => n / s)) }, f.how));
  vgPaintTiny(x, v, layer, { tiny: "zoom", colors });
  x.restore();
  return true;
}

// ---- one globe into one canvas (B1-2) -----------------------------------------
// The decoration's back (the halo: vgDecor, opts' scale, gloss, rimMax and
// slot), the map layer (vgPaintMap with opts, shaded), the decoration's front
// (limb, gloss, rim), then the tiny places (vgPaintTiny, opts.tiny, default
// "none"), each at its rect, at opts.scale device px per CSS px (default the
// canvas's width over the view's). opts.clear (default true): the canvas
// cleared first. A null layer: the sea disc inside the decoration, false.
// Where to stay's base (B1-2); B1-3's badge and story globes (vgGlobe).
function vgComposite(canvas, view, layer, opts) {
  opts = opts || {};
  const W = view.w || view.cx * 2, s = opts.scale || canvas.width / W, x = canvas.getContext("2d");
  if (!x) return false;
  const d = vgDecor(view, { scale: s, gloss: opts.gloss, rimMax: opts.rimMax, slot: opts.slot, ring: true });
  const put = (c, rc) => { if (c && rc) x.drawImage(c, rc.x, rc.y, rc.w, rc.h); };
  x.save();
  x.setTransform(1, 0, 0, 1, 0, 0);
  if (opts.clear !== false) x.clearRect(0, 0, canvas.width, canvas.height);
  x.setTransform(s, 0, 0, s, 0, 0);
  put(d.back, d.rect.back);
  if (!layer) { x.fillStyle = VG_OCEAN; x.beginPath(); x.arc(view.cx, view.cy, view.r, 0, Math.PI * 2); x.fill(); }
  x.restore();
  if (layer) vgPaintMap(x, view, layer, Object.assign({}, opts, { scale: s }));
  x.save();
  x.setTransform(s, 0, 0, s, 0, 0);
  put(d.front, d.rect.front);
  x.restore();
  if (layer) vgPaintTiny(x, view, layer, { tiny: opts.tiny || "none", colors: opts.colors, highlight: opts.highlight, scale: s });
  return !!layer;
}

// ---- the small globes (B1-3, Task 15): app.js globeDraw once 'lo' is in ------
// The postcard's badge (globeBadge) and the story image's globes
// (wlgShareGlobes; the Trip route draws its own, B1-3 Task 16): vgComposite
// (slot opts.slot, default "gd") with globeDraw's opts: the colours as the
// layer has them (vgColorsFor: a guide-only place as its
// parent, -99 never), borders ("auto": vgPaintMap's, from r 60), the
// graticule (default on), tiny ("spans", default: round 16's ring and dots),
// over the canvas uncleared when opts.scale is given; the shared light at
// least wlgShadePx of the canvas (never made smaller for it: a badge drawn
// first builds a 128 px one, not the 512; G5). Then, in a pass of their
// own over the decoration and the tiny places, round 16's route marks:
// arcs (great circles a -> b, the near side only, dashed [3, 4] when
// estimated: 3.6 CSS px rgba(6,26,52,.35) under 1.8 px white, round caps),
// home (a white dot r 4.5 in a 2 px rgba(6,26,52,.75) edge) and dots (stop
// markers: r 7 with a label, else 4, the site green in a 1.5 px white edge,
// the label 800 10px white, centred): globeDraw's options (Task 15), with
// no caller passing them since Trip draws its route itself (tgOverlay). true.
function vgGlobe(canvas, view, layer, opts) {
  opts = opts || {};
  const W = view.w || view.cx * 2, H = view.h || view.cy * 2, s = opts.scale || canvas.width / W;
  const sh = _vgShadeCv, want = wlgShadePx(W, H, s);
  if (!sh || sh.width < want) vgShade(want);
  const o = Object.assign({}, opts, { colors: opts.colors && vgColorsFor(layer, opts.colors), slot: opts.slot || "gd", scale: s,
                                      clear: !opts.scale, tiny: opts.tiny || "spans" });
  if (!vgComposite(canvas, view, layer, o)) return false;
  const arcs = opts.arcs || [], dots = opts.dots || [];
  if (!arcs.length && !opts.home && !dots.length) return true;
  const x = canvas.getContext("2d"), TAU = Math.PI * 2;
  const line = (pts) => {
    let pen = false;
    for (const p of pts) {
      const q = globeProject(p[0], p[1], view);
      if (!q[2]) { pen = false; continue; }
      if (pen) x.lineTo(q[0], q[1]); else x.moveTo(q[0], q[1]);
      pen = true;
    }
  };
  x.save();
  x.setTransform(s, 0, 0, s, 0, 0);
  for (const a of arcs) {
    const pts = gcPoints(a.a, a.b, Math.max(8, Math.ceil(distKm(a.a, a.b) / 111.2 / 2)));
    x.save();
    x.lineCap = "round"; x.lineJoin = "round";
    x.setLineDash(a.dashed ? [3, 4] : []);
    x.beginPath(); line(pts);
    x.lineWidth = 3.6; x.strokeStyle = "rgba(6,26,52,.35)"; x.stroke();
    x.lineWidth = 1.8; x.strokeStyle = "#fff"; x.stroke();
    x.restore();
  }
  if (opts.home) {
    const q = globeProject(opts.home[0], opts.home[1], view);
    if (q[2]) {
      x.beginPath(); x.arc(q[0], q[1], 4.5, 0, TAU);
      x.fillStyle = "#fff"; x.fill();
      x.lineWidth = 2; x.strokeStyle = "rgba(6,26,52,.75)"; x.stroke();
    }
  }
  for (const dt of dots) {
    const ll = Array.isArray(dt) ? dt : dt.ll, t = Array.isArray(dt) ? null : dt.label;
    if (!ll) continue;
    const q = globeProject(ll[0], ll[1], view);
    if (!q[2]) continue;
    x.beginPath(); x.arc(q[0], q[1], t != null ? 7 : 4, 0, TAU);
    x.fillStyle = VG_HLC; x.fill();
    x.lineWidth = 1.5; x.strokeStyle = "#fff"; x.stroke();
    if (t != null) {
      x.font = "800 10px system-ui, sans-serif";
      x.textAlign = "center"; x.textBaseline = "middle"; x.fillStyle = "#fff";
      x.fillText(String(t), q[0], q[1] + 0.5);
    }
  }
  x.restore();
  return true;
}

// ---- Where to stay (B1-2): the view that fits the country --------------------
// The rule (spec 8.3; scripts/build_geo.py fit_view is the same code, line for
// line, and test_stay_globe holds the two to 1e-4 degree for every guide at
// the 5 box shapes): P = the core ([lon, lat]: the guide file's wg.core, or
// stayCoreLo's on 'lo') and the spots (stay-coords.json's {ll: [lat, lon],
// n}) as unit vectors. The centre starts at their normalised mean (P[0] if
// that is under 1e-9 long) and takes 3-degree steps, halved down to 0.05, to
// the neighbour (longitude -1/0/+1 step outer, latitude inner, the centre
// itself skipped; the first strictly best kept; latitude held within 80,
// longitude wrapped) whose farthest point of P is nearest, compared as
// cosines, while one beats the centre. Then P projects about it at r = 1 (x
// right, y down; spans under 1e-9 count as 1e-9) and r is the largest that
// keeps it 18 px inside the box, no smaller than the whole Earth (0.43 of the
// short side) and no larger than 40 km on the short side; at the floor the
// globe is centred, else the projected P is. -> {lon, lat, r, cx, cy, w, h}.
// Degrees from radians multiply by 180 / pi, as the build's do (a divide
// rounds differently).
const STAY_FIT = { pad: 18, floor: 0.43, km: 40, coreKm: 800, coreShare: 0.01, coreKm2: 1000 }, STAY_RE = 6371, STAY_R2D = 180 / Math.PI;
function stayFitView(core, spots, w, h) {
  const pts = core.map((p) => [p[0], p[1]]).concat(spots.map((s) => [s.ll[1], s.ll[0]])), P = pts.map(vgVec);
  const near = (c) => {   // the cosine of the angle from c to P's farthest point (smaller: farther)
    let m = 2;
    for (const p of P) { const d = c[0] * p[0] + c[1] * p[1] + c[2] * p[2]; if (d < m) m = d; }
    return m;
  };
  const wrap = (lon) => { let x = (lon + 180) % 360; if (x < 0) x += 360; return x - 180; };
  let sx = 0, sy = 0, sz = 0;
  for (const v of P) { sx += v[0]; sy += v[1]; sz += v[2]; }
  const n = Math.sqrt(sx * sx + sy * sy + sz * sz);
  let lon, lat;
  if (n < 1e-9) { lon = pts[0][0]; lat = pts[0][1]; }
  else { lon = Math.atan2(sy, sx) * STAY_R2D; lat = Math.asin(Math.max(-1, Math.min(1, sz / n))) * STAY_R2D; }
  let best = near(vgVec([lon, lat])), step = 3;
  while (step >= 0.05) {
    let cv = null, cl = 0, ct = 0;
    for (const di of [-1, 0, 1]) {
      for (const dj of [-1, 0, 1]) {
        if (!di && !dj) continue;
        const nl = wrap(lon + di * step), nt = Math.max(-80, Math.min(80, lat + dj * step)), v = near(vgVec([nl, nt]));
        if (cv === null || v > cv) { cv = v; cl = nl; ct = nt; }
      }
    }
    if (cv > best) { best = cv; lon = cl; lat = ct; } else step /= 2;
  }
  const p0 = lat * G_RAD, l0 = lon * G_RAD, cp0 = Math.cos(p0), sp0 = Math.sin(p0);
  let xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity;
  for (const q of pts) {
    const p = q[1] * G_RAD, l = q[0] * G_RAD, cp = Math.cos(p), sp = Math.sin(p), cdl = Math.cos(l - l0);
    const x = cp * Math.sin(l - l0), y = -(cp0 * sp - sp0 * cp * cdl);
    if (x < xmin) xmin = x; if (x > xmax) xmax = x; if (y < ymin) ymin = y; if (y > ymax) ymax = y;
  }
  const spx = Math.max(xmax - xmin, 1e-9), spy = Math.max(ymax - ymin, 1e-9), pad = STAY_FIT.pad, short = Math.min(w, h);
  const floor = STAY_FIT.floor * short, ceil = short * STAY_RE / STAY_FIT.km;
  const r = Math.min(Math.max(Math.min((w - 2 * pad) / spx, (h - 2 * pad) / spy), floor), ceil);
  const at = r === floor;
  return { lon, lat, r, cx: at ? w / 2 : w / 2 - r * (xmax + xmin) / 2, cy: at ? h / 2 : h / 2 - r * (ymax + ymin) / 2, w, h };
}
// The fit core when the guide file failed (spec 8.3: 'lo' at the fitted
// view): build_geo.py core_of's rule on 'lo' (world.geojson). The country's
// polygons that hold a spot, or have a vertex within 800 km of one and are at
// least 1% of the largest spot-holding one's area or 1,000 km2 (ring_km2's
// sinusoidal shoelace; B1-2 review 1: a far islet zoomed the map out; review
// 2: the 1% alone dropped Tasmania) (Portugal without the Azores or Madeira,
// France without French Guiana, the US without Alaska or Hawaii; at 110m no
// polygon this filter drops: the build's test_geo_data holds it), thinned to
// the vertex farthest from the spots' mean in each 3-degree bearing sector (at
// most 120), rounded to 0.001 degree; a home nation (no unit of its own on
// 'lo'), a country 'lo' lacks, or one with nothing near: its spots.
function stayCoreLo(iso, spots) {
  const own = () => spots.map((s) => [s.ll[1], s.ll[0]]), lo = vgLayerNow("lo"), u = !GUIDE_PARENT[iso] && lo && lo.units.get(iso);
  if (!u || !spots.length) return own();
  const S = spots.map((s) => vgVec([s.ll[1], s.ll[0]])), cosKm = Math.cos(STAY_FIT.coreKm / STAY_RE);
  const inRing = (x, y, ring) => {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const a = ring[i], b = ring[j];
      if ((a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) inside = !inside;
    }
    return inside;
  };
  const holds = (poly, s) => inRing(s.ll[1], s.ll[0], poly[0]) && !poly.slice(1).some((hole) => inRing(s.ll[1], s.ll[0], hole));
  const km2 = (ring) => {   // build_geo.py ring_km2
    const l0 = ring[0][0], k = 111.32, w = (d) => { let x = (d + 180) % 360; if (x < 0) x += 360; return x - 180; };
    const P = ring.map((p) => [w(p[0] - l0) * Math.cos(p[1] * G_RAD) * k, p[1] * k]);
    let a = 0;
    for (let i = 0; i < P.length; i++) { const q = P[(i + P.length - 1) % P.length]; a += q[0] * P[i][1] - P[i][0] * q[1]; }
    return Math.abs(a) / 2;
  };
  const cand = [];   // [poly, holds a spot], in the unit's order
  for (const poly of vgPolys(u.geo.geometry)) {
    if (spots.some((s) => holds(poly, s))) cand.push([poly, true]);
    else if (poly[0].some((p) => { const v = vgVec(p); return S.some((q) => v[0] * q[0] + v[1] * q[1] + v[2] * q[2] >= cosKm); })) cand.push([poly, false]);
  }
  const held = cand.filter((c) => c[1]), big = Math.max(0, ...(held.length ? held : cand).map((c) => km2(c[0][0])));
  const keep = cand.filter((c) => c[1] || km2(c[0][0]) >= Math.min(STAY_FIT.coreShare * big, STAY_FIT.coreKm2)).map((c) => c[0]);
  if (!keep.length) return own();
  let mx = 0, my = 0, mz = 0;
  for (const v of S) { mx += v[0]; my += v[1]; mz += v[2]; }
  const n = Math.hypot(mx, my, mz) || 1, m = [mx / n, my / n, mz / n];
  const mlat = Math.asin(Math.max(-1, Math.min(1, m[2]))), mlon = Math.atan2(m[1], m[0]), best = new Map();
  for (const poly of keep) {
    for (const q of poly[0]) {
      const v = vgVec(q), d = m[0] * v[0] + m[1] * v[1] + m[2] * v[2], p = q[1] * G_RAD, dl = q[0] * G_RAD - mlon;
      const brg = Math.atan2(Math.sin(dl) * Math.cos(p), Math.cos(mlat) * Math.sin(p) - Math.sin(mlat) * Math.cos(p) * Math.cos(dl)) * STAY_R2D;
      const sec = Math.floor((((brg % 360) + 360) % 360) / 3) % 120, b = best.get(sec);
      if (!b || d < b[0]) best.set(sec, [d, q[0], q[1]]);
    }
  }
  const r3 = (x) => Math.round(x * 1000) / 1000;
  return [...best.keys()].sort((a, b) => a - b).map((k) => [r3(best.get(k)[1]), r3(best.get(k)[2])]);
}

// ---- Where to stay (B1-2): pins, shared pins, labels, the corner globe ------
// Spec 8.3 (my calls there and in plan Task 12). The pins sit at the spots'
// true coordinates (never snapped to land: 72 spots are offshore on purpose);
// spots closer than 24 CSS px on screen share a pin (single-link: a chain of
// near ones is one pin), at its members' mean, its members in chip order. A
// pin is a 24 px tap target (Task 13). Each pin's label is placed greedily,
// the chosen pin's first, then the others in chip order: right, left, above,
// below, 3 px clear of the pin's dot, 6 px inside the box, off every other
// label and every dot; failing that, a shorter text (the name's first 12
// characters and "…", a shared pin's "+n" kept) the same way; failing that,
// an unchosen label is dropped and the chosen one goes to its pin's right,
// pushed 6 px inside. Labels are at most 46% of the box wide, never with a
// leader line. Then the corner globe goes where it covers no pin's tap target
// and no label: bottom-left, bottom-right, top-right, top-left, 6 px in; all
// four blocked, 12% smaller, at most twice; else left out (Appendix B 6).
// share: px under which spots share a pin; gap: a label's clearance from its
// pin's dot (its outer edge, stayDotR: B1-2 review 1, the old 8 px from the
// centre touched the chosen dot's 7.75 px ring); inset: labels' and the corner globe's margin; maxW: a label's
// share of the box's width; tap: a pin's tap target (square); cut: the short
// text's characters; shrink: the corner globe's step down; search: the most
// places stayLabels tries before it settles for dropping a label.
const STAY_PIN = { share: 24, gap: 3, inset: 6, maxW: 0.46, tap: 24, cut: 12, shrink: 0.88, search: 4000 };
// A dot's outer radius as drawn (the ring's outer edge): a 9 px white dot in a
// 1.5 px ring, the chosen one 13 px in a 2.5 px ring.
const stayDotR = (p) => (p.on ? 6.5 + 1.25 : 4.5 + 0.75);
// spots ({ll: [lat, lon], n}) on the view -> [{x, y, members, on}] in chip
// order (by first member); a spot on the far side has no pin (the fit keeps
// every spot in view).
function stayPins(spots, view, idx) {
  const P = [];
  spots.forEach((s, i) => { const q = globeProject(s.ll[1], s.ll[0], view); if (q[2]) P.push([q[0], q[1], i]); });
  const up = P.map((p, i) => i), top = (i) => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
  for (let a = 0; a < P.length; a++) {
    for (let b = a + 1; b < P.length; b++) if (Math.hypot(P[a][0] - P[b][0], P[a][1] - P[b][1]) < STAY_PIN.share) up[top(a)] = top(b);
  }
  const g = new Map();
  P.forEach((p, i) => { const k = top(i); if (!g.has(k)) g.set(k, []); g.get(k).push(p); });
  return [...g.values()].map((ps) => {
    let x = 0, y = 0;
    for (const p of ps) { x += p[0]; y += p[1]; }
    return { x: x / ps.length, y: y / ps.length, members: ps.map((p) => p[2]), on: ps.some((p) => p[2] === idx) };
  }).sort((a, b) => a.members[0] - b.members[0]);
}
// The longest start of name that fits maxW with "…" and tail after it.
function stayCut(name, tail, maxW, px, measure) {
  let n = name.length;
  while (n > 1 && measure(name.slice(0, n).trimEnd() + "…" + tail, px) > maxW) n--;
  return name.slice(0, n).trimEnd() + "…" + tail;
}
// A pin's label: the chosen member first if it holds it, else its first;
// two members "Giza · Cairo" if that fits maxW, else "Giza +1"; three or
// more "Kyoto +2"; still too wide, the name cut with "…" (the "+n" kept).
// measure(s, px) -> CSS px.
function stayLabelText(pin, spots, idx, maxW, px, measure) {
  const m = pin.members, first = m.indexOf(idx) >= 0 ? idx : m[0], name = spots[first].n, more = m.length - 1;
  if (more === 1) { const t = name + " · " + spots[m[0] === first ? m[1] : m[0]].n; if (measure(t, px) <= maxW) return t; }
  const tail = more ? " +" + more : "";
  return measure(name + tail, px) <= maxW ? name + tail : stayCut(name, tail, maxW, px, measure);
}
// A label's box for text: the chosen one a pill (7 px either side, px + 8
// high), the others the text and its halo (2 px either side, px + 4 high).
function stayLabelBox(text, on, px, measure) {
  const tw = measure(text, px);
  return on ? [tw + 14, px + 8] : [tw + 4, px + 4];
}
// -> {labels: [{pin, text, x, y, w, h}] (placed, the chosen pin's first),
// dropped: the unchosen pins left without one}; w, h: the box; px: the
// labels' font size. Each pin's places, in order: its text on the right,
// left, above, below; its short text the same; then both at the four
// corners (along the diagonal; every place's nearest point is STAY_PIN.gap
// clear of the pin's dot, stayDotR + 3 from its centre: the plan's four sides
// alone dropped labels in 6 guides at 480x300, my call). Only the places 6 px
// inside the box and off every dot count. Placed greedily, the chosen pin
// first, then the others in chip order, each taking its first place clear
// of the labels before it; where that would drop a label, the earlier
// labels' other places are tried (a bounded search, STAY_PIN.search steps,
// in the same order of preference, keeping the first layout with the fewest
// labels dropped), so a layout the greedy pass completes is the greedy one.
// The chosen label is always placed: with no place at all, on its pin's
// right (else its left) at the height nearest its pin's that is off every
// dot and 6 px inside (Algeria, Algiers on the box's top edge between two
// pins, my call), else on its right pushed 6 px inside (the plan's rule).
function stayLabels(pins, spots, idx, w, h, px, measure) {
  const I = STAY_PIN.inset;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ok = (r) => r.x >= I && r.y >= I && r.x + r.w <= w - I && r.y + r.h <= h - I
    && !pins.some((p) => Math.hypot(clamp(p.x, r.x, r.x + r.w) - p.x, clamp(p.y, r.y, r.y + r.h) - p.y) < stayDotR(p));
  const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  const order = pins.filter((p) => p.on).concat(pins.filter((p) => !p.on));
  const places = order.map((pin) => {
    const G = stayDotR(pin) + STAY_PIN.gap, D = G / Math.SQRT2;
    const maxW = STAY_PIN.maxW * w - (pin.on ? 14 : 4), m = pin.members, more = m.length - 1;
    const name = spots[m.indexOf(idx) >= 0 ? idx : m[0]].n, tail = more ? " +" + more : "";
    const t1 = stayLabelText(pin, spots, idx, maxW, px, measure);
    let t2 = (name.length > STAY_PIN.cut ? name.slice(0, STAY_PIN.cut).trimEnd() + "…" : name) + tail;
    if (measure(t2, px) > maxW) t2 = stayCut(name, tail, maxW, px, measure);
    const out = [], texts = (t2 === t1 ? [t1] : [t1, t2]).map((t) => [t].concat(stayLabelBox(t, pin.on, px, measure)));
    for (const corner of [false, true]) {
      for (const [t, bw, bh] of texts) {
        const at = corner ? [[pin.x + D, pin.y - D - bh], [pin.x + D, pin.y + D], [pin.x - D - bw, pin.y - D - bh], [pin.x - D - bw, pin.y + D]]
          : [[pin.x + G, pin.y - bh / 2], [pin.x - G - bw, pin.y - bh / 2], [pin.x - bw / 2, pin.y - G - bh], [pin.x - bw / 2, pin.y + G]];
        for (const [x, y] of at) { const r = { pin, text: t, x, y, w: bw, h: bh }; if (ok(r)) out.push(r); }
      }
    }
    if (pin.on && !out.length) {   // its right side (else its left), slid up or down off the dots; else pushed inside
      const [, bw, bh] = texts[0];
      for (const x of [pin.x + G, pin.x - G - bw]) {
        for (let dy = 0; dy <= h && !out.length; dy += 0.5) {
          for (const y of [pin.y - bh / 2 - dy, pin.y - bh / 2 + dy]) { const r = { pin, text: t1, x, y, w: bw, h: bh }; if (ok(r)) { out.push(r); break; } }
        }
      }
      if (!out.length) out.push({ pin, text: t1, x: clamp(pin.x + G, I, w - I - bw), y: clamp(pin.y - bh / 2, I, h - I - bh), w: bw, h: bh });
    }
    return out;
  });
  const cur = [];
  let best = [], fewest = Infinity, steps = 0;
  const go = (i, dropped) => {
    if (dropped >= fewest || steps > STAY_PIN.search) return;
    if (i === order.length) { best = cur.slice(); fewest = dropped; return; }
    for (const r of places[i]) {
      steps++;
      if (cur.some((b) => b && meets(r, b))) continue;
      cur.push(r); go(i + 1, dropped); cur.pop();
      if (dropped >= fewest) return;
    }
    if (!order[i].on) { cur.push(null); go(i + 1, dropped + 1); cur.pop(); }
  };
  go(0, 0);
  return { labels: best.filter(Boolean), dropped: fewest };
}
// The corner globe's square: {x, y, size} or null (see above); size: its
// full size (CSS px), each step down rounded to a whole px.
function stayLocator(pins, labels, w, h, size) {
  const I = STAY_PIN.inset, T = STAY_PIN.tap / 2;
  for (const s of [size, Math.round(size * STAY_PIN.shrink), Math.round(size * STAY_PIN.shrink * STAY_PIN.shrink)]) {
    for (const [x, y] of [[I, h - I - s], [w - I - s, h - I - s], [w - I - s, I], [I, I]]) {
      const X0 = x - I, Y0 = y - I, X1 = x + s + I, Y1 = y + s + I;
      if (pins.some((p) => p.x - T < X1 && X0 < p.x + T && p.y - T < Y1 && Y0 < p.y + T)) continue;
      if (labels.some((b) => b.x < X1 && X0 < b.x + b.w && b.y < Y1 && Y0 < b.y + b.h)) continue;
      return { x, y, size: s };
    }
  }
  return null;
}
// The labels' font: Plus Jakarta Sans 800 as the labels' own face, "PJS Map"
// (display swap: app.js stayFaces, and stayFontWait waits for it), then the
// page's Plus Jakarta Sans and its fallbacks.
const stayFont = (px) => "800 " + px + 'px "PJS Map", "Plus Jakarta Sans", system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif';
// Where to stay's overlay (app.js stayGlobePaint), cleared and drawn whole,
// at dpr device px per CSS px, over the base: the corner globe (o.badge(size):
// a canvas, or null while it can't be drawn, then left out), the pins (the
// unchosen ones, then the chosen one: a green #0a7d28 dot in a white ring
// with a soft shadow), the unchosen labels (white, in a 3 px dark halo), then
// the chosen label (green on a white pill) on top. o.px: the labels' size
// (12 on a phone, else 13); o.loc: the corner globe's full size (64, 76).
// -> {pins, labels, loc} as drawn. The context's state is left as drawn
// (each step sets what it uses).
function stayOverlay(cv, view, spots, idx, dpr, o) {
  o = o || {};
  const px = o.px || 13, w = view.w, h = view.h, pins = stayPins(spots, view, idx), x = cv.getContext("2d");
  if (!x) return { pins, labels: [], loc: null };
  x.setTransform(1, 0, 0, 1, 0, 0);
  x.clearRect(0, 0, cv.width, cv.height);
  x.setTransform(dpr, 0, 0, dpr, 0, 0);
  x.font = stayFont(px);
  const labels = stayLabels(pins, spots, idx, w, h, px, (s) => x.measureText(s).width).labels;
  let loc = o.loc && o.badge ? stayLocator(pins, labels, w, h, o.loc) : null;
  const b = loc && o.badge(loc.size);
  if (b) x.drawImage(b, loc.x, loc.y, loc.size, loc.size); else loc = null;
  const TAU = Math.PI * 2;
  for (const p of pins.filter((q) => !q.on).concat(pins.filter((q) => q.on))) {
    x.beginPath(); x.arc(p.x, p.y, p.on ? 6.5 : 4.5, 0, TAU);
    if (p.on) {
      x.shadowColor = "rgba(6,26,52,.45)"; x.shadowBlur = 4 * dpr; x.shadowOffsetY = dpr;
      x.fillStyle = "#0a7d28"; x.fill();
      x.shadowColor = "rgba(0,0,0,0)"; x.shadowBlur = 0; x.shadowOffsetY = 0;
      x.lineWidth = 2.5; x.strokeStyle = "#fff"; x.stroke();
    } else {
      x.fillStyle = "#fff"; x.fill();
      x.lineWidth = 1.5; x.strokeStyle = "rgba(6,26,52,.7)"; x.stroke();
    }
  }
  x.textBaseline = "middle"; x.textAlign = "left"; x.lineJoin = "round";
  for (const L of labels) {
    if (L.pin.on) continue;
    x.lineWidth = 3; x.strokeStyle = "rgba(6,26,52,.8)"; x.strokeText(L.text, L.x + 2, L.y + L.h / 2);
    x.fillStyle = "#fff"; x.fillText(L.text, L.x + 2, L.y + L.h / 2);
  }
  const L = labels.find((l) => l.pin.on);
  if (L) {
    const r = L.h / 2;
    x.beginPath(); x.arc(L.x + r, L.y + r, r, Math.PI / 2, Math.PI * 1.5); x.arc(L.x + L.w - r, L.y + r, r, -Math.PI / 2, Math.PI / 2); x.closePath();
    x.shadowColor = "rgba(6,26,52,.35)"; x.shadowBlur = 3 * dpr; x.shadowOffsetY = dpr * 0.5;
    x.fillStyle = "#fff"; x.fill();
    x.shadowColor = "rgba(0,0,0,0)"; x.shadowBlur = 0; x.shadowOffsetY = 0;
    x.fillStyle = "#0a7d28"; x.fillText(L.text, L.x + 7, L.y + r);
  }
  return { pins, labels, loc };
}
// A tap on the map (Doug's Q2, B1-2 Task 13): the pin nearest (x, y), CSS px
// on the overlay, within 18 px (a 36 px target; pins are 24 px apart or
// more), else -1.
function stayHit(pins, x, y) {
  let best = -1, bd = 18;
  pins.forEach((p, i) => { const d = Math.hypot(p.x - x, p.y - y); if (d <= bd) { best = i; bd = d; } });
  return best;
}
// The place a tap on a pin chooses: the chosen place's pin cycles its places
// in chip order (Giza, Cairo, Giza...); any other pin starts at its first.
function stayTapNext(members, idx) {
  const k = members.indexOf(idx);
  return k < 0 ? members[0] : members[(k + 1) % members.length];
}

// Everything above has run: vgReady may resolve.
var vgLazyOk = true;
