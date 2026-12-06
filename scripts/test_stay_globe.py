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

finish()
