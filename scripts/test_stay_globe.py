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
  * the pins as drawn (stayGlobePins): spots a few km apart (Lisbon and Pena
    Palace, the Netherlands' five, Singapore's four) are fanned out, so on
    every country at every size the pins are at least SG_PIN_GAP apart (each
    shows, each chip tap moves the chosen one), 8px inside the box, in the
    same places whichever is chosen, each within 40px of its spot.
The drawing itself (the base cached per country and size, a chip tap moving
only the pin) is checked in a browser: scripts/dev/stay_globe_check.mjs.
"""
import json, math, os, subprocess, sys, tempfile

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
// The pins as drawn (stayGlobePins): every pair at least SG_PIN_GAP apart, so every pin shows and every chip
// tap moves the chosen one; 8px inside the box; the same places whichever is chosen; a fanned pin near its spot.
T("pins", () => { const o = { ctry: 0, pairs: 0, close: [], taps: 0, small: 0, edge: [], idxDiff: [], far: 0, fanned: 0, raw: 0, min: 1e9 };
  for (const iso in cc) { const sp = cc[iso].filter((x) => x.ll && x.n); if (sp.length < 2) continue; o.ctry++;
    for (const [w, h] of sizes) { const v = stayGlobeView(sp, w, h), P = stayGlobePins(sp, v, 0, w, h);
      for (let i = 0; i < P.length; i++) {
        const p = P[i];
        if (p.x < 8 || p.y < 8 || p.x > w - 8 || p.y > h - 8) o.edge.push([iso, w, p.n]);
        if (p.x !== p.ax || p.y !== p.ay) { o.fanned++; if (Math.hypot(p.x - p.ax, p.y - p.ay) > 40) o.far++; }
        for (let j = 0; j < P.length; j++) { if (i === j) continue; const d = Math.hypot(P[i].x - P[j].x, P[i].y - P[j].y);
          o.taps++; if (d < 8) o.small++; if (Math.hypot(P[i].ax - P[j].ax, P[i].ay - P[j].ay) < 8) o.raw++;
          if (j > i) { o.pairs++; o.min = Math.min(o.min, d); if (d < SG_PIN_GAP - 1e-9) o.close.push([iso, w, P[i].n, P[j].n, +d.toFixed(2)]); } } }
      for (let k = 1; k < sp.length; k++) { const Q = stayGlobePins(sp, v, k, w, h);
        if (Q.some((q, i) => q.x !== P[i].x || q.y !== P[i].y || q.on !== (i === k))) o.idxDiff.push([iso, w, k]); } } }
  o.close = o.close.slice(0, 5); o.edge = o.edge.slice(0, 5); o.idxDiff = o.idxDiff.slice(0, 5); o.min = +o.min.toFixed(2); o.gap = SG_PIN_GAP;
  return o; });
T("pins_nl", () => { const sp = cc.NL.filter((x) => x.ll && x.n), v = stayGlobeView(sp, 360, 240);
  return stayGlobePins(sp, v, 0, 360, 240).map((p) => [p.n, +p.x.toFixed(1), +p.y.toFixed(1), +p.ax.toFixed(1), +p.ay.toFixed(1)]); });
T("pins_et", () => { const sp = cc.ET, v = stayGlobeView(sp, 480, 300), P = stayGlobePins(sp, v, 0, 480, 300);
  return P.length === 1 && P[0].x === P[0].ax && P[0].on === true; });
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

pn = js.get("pins") or {}
results.append(ok(pn.get("ctry", 0) > 180 and not pn.get("close") and pn.get("min", 0) >= pn.get("gap", 99) - 1e-9 and pn.get("small") == 0
                  and not pn.get("edge"),
                  "every multi-spot country (%s) at every box size: the drawn pins at least %s px apart (closest %s; the"
                  " spots themselves: %s of %s chip taps under 8px), so every pin shows and every chip tap moves the chosen"
                  " one (under 8px now: %s), all 8px inside the box (%s)"
                  % (pn.get("ctry"), pn.get("gap"), pn.get("min"), pn.get("raw"), pn.get("taps"), pn.get("small"), pn.get("close") or pn.get("edge"))))
results.append(ok(not pn.get("idxDiff") and pn.get("fanned", 0) > 0 and pn.get("far") == 0,
                  "the pins' places are the same whichever chip is chosen (only the green moves); a fanned pin (%s) is"
                  " within 40px of its spot (%s over)" % (pn.get("fanned"), pn.get("far"))))
nl = js.get("pins_nl") or []
results.append(ok(len(nl) == 5 and all(math.hypot(a[3] - b[3], a[4] - b[4]) <= 5 for a in nl for b in nl)
                  and all(math.hypot(a[1] - b[1], a[2] - b[2]) >= 13 for a in nl for b in nl if a is not b),
                  "the Netherlands at 360x240: five spots within a few px, five pins fanned out (%s)" % nl))
results.append(ok(js.get("pins_et") is True, "one spot (Ethiopia): its pin on it, chosen"))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
