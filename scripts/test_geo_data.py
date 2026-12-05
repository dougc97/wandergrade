#!/usr/bin/env python3
"""The vector globes' map files (B1, spec section 8.6), as committed: built by
scripts/build_geo.py from Natural Earth v5.1.2, pinned by
scripts/geo/manifest.json and app.js's GEO_DATA_V.

    /usr/bin/python3 scripts/test_geo_data.py

What it holds the files to ('mid', public/geo/world-50m.json):
  * the manifest holds each file's sha256 and the hash of that list, and
    GEO_DATA_V is its first 8 hex (so /geo/...?v= changes with any file);
  * G7: at most 120 KB gzipped;
  * code parity with public/world.geojson: every site code is a unit, the UK
    is its four nations, Svalbard SJ, Caribbean Netherlands BQ, the -99 units
    X-CYN/X-SOL/X-KAS; no GB, -99 or AX unit;
  * 159 lakes (min_zoom <= 4);
  * under jsc on the vendored d3g: every unit and lake winds the right way
    (geoArea < 2 pi), no border runs along |lon| = 180, Russia is one unit
    running past 180;
  * it keeps its detail (simplified on the sphere, then shifted): Russia at
    least 1000 vertices, 40k-150k in the file's units and lakes, Germany's
    area within 3% of world.geojson's;
  * world.geojson itself is untouched and still requested as ?v=9 (spec 3).
"""
import gzip
import hashlib
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
read = lambda rel: open(P(rel), encoding="utf-8").read()
read_bytes = lambda rel: open(P(rel), "rb").read()
sha = lambda b: hashlib.sha256(b).hexdigest()
canon = lambda files: json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
APP = read("public/app.js")
WORLD = json.loads(read("public/world.geojson"))

M = json.load(open(P("scripts/geo/manifest.json"))); W50 = read_bytes("public/geo/world-50m.json"); T = json.loads(W50)

sys.path.insert(0, P("scripts"))
from vgtest import jsc_json, ok, finish  # noqa: E402

DRV_MID = r"""
{
  const topo = JSON.parse(read(MID)), lo = JSON.parse(read(WORLD));
  const units = d3g.feature(topo, topo.objects.units).features, lakes = d3g.feature(topo, topo.objects.lakes).features;
  const pts = (g) => { let n = 0; const walk = (c) => { if (typeof c[0] === "number") n++; else c.forEach(walk); }; walk(g.coordinates); return n; };
  const on180 = (p) => Math.abs(Math.abs(p[0]) - 180) < 0.01;
  const ru = units.filter((f) => f.id === "RU");
  T("maxArea", () => Math.max(...units.concat(lakes).map((f) => d3g.geoArea(f))));
  T("seam", () => { let n = 0; for (const line of d3g.mesh(topo, topo.objects.units, (a, b) => a !== b).coordinates)
    for (let i = 1; i < line.length; i++) if (on180(line[i - 1]) && on180(line[i])) n++; return n; });
  T("ruOne", () => ru.length === 1);
  T("ruEast", () => { let e = -1e9; const walk = (c) => { if (typeof c[0] === "number") e = Math.max(e, c[0]); else c.forEach(walk); };
    walk(ru[0].geometry.coordinates); return e; });
  T("ruPts", () => pts(ru[0].geometry));
  // every vertex of the file's features, units and lakes (the recon's 50m build at 5 km: 38k + 3k = 41k)
  T("allPts", () => units.concat(lakes).reduce((s, f) => s + pts(f.geometry), 0));
  T("unitPts", () => units.reduce((s, f) => s + pts(f.geometry), 0));
  T("deArea", () => d3g.geoArea(units.find((f) => f.id === "DE")));
  T("deLo", () => d3g.geoArea(lo.features.find((f) => f.properties.iso === "DE")));
}
"""

ok(sha(W50) == M["files"]["public/geo/world-50m.json"] and M["hash"] == sha(canon(M["files"]))
   and re.search(r'const GEO_DATA_V = "([0-9a-f]{8})";', APP).group(1) == M["hash"][:8], "manifest pins the files; GEO_DATA_V")
ok(M.get("ne") == "v5.1.2" and M.get("mapshaper") == "0.7.101", "manifest names Natural Earth v5.1.2 and mapshaper 0.7.101 (%s, %s)" % (M.get("ne"), M.get("mapshaper")))
gz = len(gzip.compress(W50, 9))
ok(gz <= 120 * 1024, "G7 mid <= 120 KB gzip (%d bytes raw, %d gzipped)" % (len(W50), gz))
codes = {g["id"] for g in T["objects"]["units"]["geometries"]}; site = {f["properties"]["iso"] for f in WORLD["features"]} - {"-99", "GB"}
ok(site <= codes and {"GB-ENG", "GB-SCT", "GB-WLS", "GB-NIR", "SJ", "BQ", "X-CYN", "X-SOL", "X-KAS"} <= codes and not codes & {"GB", "-99", "AX"},
   "code parity (missing %s, unexpected %s)" % (sorted(site - codes), sorted(codes & {"GB", "-99", "AX"})))
ok(len(T["objects"]["lakes"]["geometries"]) == 159, "mid lakes: min_zoom <= 4 (%d)" % len(T["objects"]["lakes"]["geometries"]))
r = jsc_json(DRV_MID, {"MID": P("public/geo/world-50m.json"), "WORLD": P("public/world.geojson")})
ok("error" not in r, "the driver ran under jsc %s" % str(r.get("error", ""))[:600])
facts = {k: r.get(k) for k in ("maxArea", "seam", "ruOne", "ruEast")}
ok(isinstance(r.get("maxArea"), float) and r["maxArea"] < 2 * math.pi and r.get("seam") == 0 and r.get("ruOne") is True and (r.get("ruEast") or 0) > 180,
   "winding; no border on |lon| = 180; Russia one feature past 180 (%s)" % facts)
# the plan's floor of 40,000 is the recon's count of units AND lakes (41,250 today); the units alone hold 38,336, so
# the bound is on allPts, not unitPts (review A9)
ok((r.get("ruPts") or 0) >= 1000 and 40000 <= (r.get("allPts") or 0) <= 150000 and r.get("deLo") and abs(r["deArea"] / r["deLo"] - 1) < 0.03,
   "mid keeps its detail (simplified on the sphere): RU %s vertices, %s in all (%s in units), DE area %.4f of world.geojson's"
   % (r.get("ruPts"), r.get("allPts"), r.get("unitPts"), (r.get("deArea") or 0) / (r.get("deLo") or 1)))
ok(sha(read_bytes("public/world.geojson")) == "52c994ca579610a783926ddc7fadd9dbdea1c0bb7294fad7ef2261abaf4284f6"
   and APP.count('fetch("/world.geojson?v=9")') == 1, "world.geojson untouched and still requested as ?v=9 (§3)")
finish()
