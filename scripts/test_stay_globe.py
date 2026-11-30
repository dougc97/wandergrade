#!/usr/bin/env python3
"""The guide's "Where to stay" globe (round 17): the view it draws the
country and its stay spots in, without the network or a server process.

    /usr/bin/python3 scripts/test_stay_globe.py

app.js stayGlobeView(spots, w, h) runs under jsc (scripts/appjs_harness.js +
the whole of public/app.js) on public/stay-coords.json, at the box's sizes
(360x240 on a phone, 480x300 from 561px, 415 and 565 wide in the right
column from 900px):

  * every stay spot of every country is on the near side and at least 8px
    inside the box, at every size;
  * a country with one spot (Ethiopia, Chad) is drawn at the closest zoom
    (R 260: world.geojson's 1024x512 mask stays clean, about 3 device px a
    mask pixel at 2x), centred on that spot within 0.13 degrees;
  * the centre is the spots' own minimax centre, not tgFit's 3-degree grid
    capped at 60 degrees: Iceland's (63.6-64.9 N) sits among them;
  * a country spread over a continent or an ocean (Russia, the US, Chile
    with Easter Island, Fiji across the antimeridian, Canada, Brazil,
    Ecuador with the Galapagos) gets a finite view, R from 0.43 of the box's
    short side to 260;
  * the view needs no world.geojson (a guide lands before it): the same with
    worldGeo null.
The drawing itself (the base cached per country and size, the pins, a chip
tap moving only the pin) is checked in a browser: scripts/dev/stay_globe_check.mjs.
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
worldGeo = JSON.parse(read(WORLD_PATH));
const out = {};
const T = (name, f) => { try { out[name] = f(); } catch (e) { out[name] = { error: String(e) + " @ " + String(e && e.stack || "").split("\n")[0] }; } };
const cc = JSON.parse(read(STAY_PATH)), sizes = [[360, 240], [480, 300], [415, 300], [565, 300]];
T("all_in_box", () => { const bad = []; for (const iso in cc) { const sp = cc[iso].filter((x) => x.ll && x.n);
  for (const [w, h] of sizes) { const v = stayGlobeView(sp, w, h);
    for (const s of sp) { const q = globeProject(s.ll[1], s.ll[0], v); if (!q[2] || q[0] < 8 || q[0] > w - 8 || q[1] < 8 || q[1] > h - 8) bad.push([iso, w, s.n]); } } }
  return bad.slice(0, 5); });
T("one_spot_zoom", () => ["ET", "TD"].map((i) => stayGlobeView(cc[i], 480, 300).r));
T("one_spot_centre", () => ["ET", "TD"].map((i) => { const v = stayGlobeView(cc[i], 480, 300), s = cc[i][0].ll;
  return Math.max(Math.abs(v.lon - s[1]), Math.abs(v.lat - s[0])); }));
T("north_centre", () => stayGlobeView(cc.IS, 480, 300).lat);     // Iceland's spots are 63.6-64.9 N, past tgFit's +-60 grid
T("wide", () => ["RU", "US", "CL", "FJ", "CA", "BR", "EC"].map((i) => { const v = stayGlobeView(cc[i], 360, 240);
  return [i, isFinite(v.lon) && isFinite(v.lat), v.r]; }));
T("no_world_needed", () => { const a = stayGlobeView(cc.JP, 480, 300); const g = worldGeo; worldGeo = null;
  const b = stayGlobeView(cc.JP, 480, 300); worldGeo = g; return JSON.stringify(a) === JSON.stringify(b); });
T("shape", () => { const v = stayGlobeView(cc.PT, 565, 300); return Object.keys(v).sort().join(",") + "|" + v.cx + "|" + v.cy; });
print(JSON.stringify(out));
"""

with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "run.js")
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n" + DRIVER
                                          .replace("WORLD_PATH", json.dumps(P("public", "world.geojson")))
                                          .replace("STAY_PATH", json.dumps(P("public", "stay-coords.json"))))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-800:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" in js:
    print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
    sys.exit(1)
errs = {k: v["error"] for k, v in js.items() if isinstance(v, dict) and "error" in v}
results.append(ok(not errs, "every case ran %s" % (json.dumps(errs)[:900] if errs else "")))

results.append(ok(js.get("all_in_box") == [], "every country's spots on the near side, 8px inside the box at 360x240,"
                  " 480x300, 415x300 and 565x300 (outside: %s)" % js.get("all_in_box")))
results.append(ok(js.get("one_spot_zoom") == [260, 260], "one spot (Ethiopia, Chad): the closest zoom, R 260 (%s)"
                  % js.get("one_spot_zoom")))
oc = js.get("one_spot_centre")
results.append(ok(isinstance(oc, list) and len(oc) == 2 and all(isinstance(x, (int, float)) and x <= 0.13 for x in oc),
                  "one spot: centred on it within 0.13 degrees (%s)" % oc))
nc = js.get("north_centre")
results.append(ok(isinstance(nc, (int, float)) and 63.6 <= nc <= 64.9,
                  "Iceland: the centre among its spots (63.6-64.9 N), past tgFit's 60-degree grid (%s)" % nc))
wide = js.get("wide") or []
results.append(ok(len(wide) == 7 and all(row[1] is True and 0.43 * 240 - 1e-9 <= row[2] <= 260 for row in wide),
                  "spread countries (Russia, the US, Chile, Fiji, Canada, Brazil, Ecuador): a finite view, R between"
                  " 0.43 of the short side and 260 (%s)" % wide))
results.append(ok(js.get("no_world_needed") is True, "the view needs no world.geojson (the same with worldGeo null)"))
results.append(ok(js.get("shape") == "cx,cy,h,lat,lon,r,w|282.5|150", "the view: {lon, lat, r, cx, cy, w, h}, centred in"
                  " the box (%s)" % js.get("shape")))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
