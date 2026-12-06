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

And the guide files (B1-2 Task 9, public/geo/g/<KEY>.json, one per key of
public/stay-coords.json, Natural Earth's US point-of-view borders):
  * 188 files, all in the manifest; G7: at most 32 KB gzipped, median 8 KB;
  * each file's wg.spots is spots_hash() of the guide's spots as
    stay-coords.json has them now (so editing it without a rebuild fails);
  * under jsc: no spot inside a unit outside its guide's hl except the
    pinned BORDER_OK spots (the build keeps the outlines round border spots
    unsimplified); one of them no longer over a border (the monthly
    avoid-zone run took its spot out) is a printed note, not a failure
    (B1-2 review 2); every unit and lake winds the
    right way; no seam on 180 (land on both sides of it: two rings' edges
    along it over the same latitudes, or a border along it); RU and FJ keep
    their detail;
  * Doug's Q3 (US point of view): Crimea in UA, Somaliland in SO, North
    Cyprus (Kyrenia at 33.32, 35.33: the plan's 35.34 is 128 m out to sea
    even in the unsimplified 10m coast) and the buffer zone in CY, Western
    Sahara whole (Laayoune and
    Tifariti in EH, not in MA), Gaza and the West Bank in PS; Adjara in GE,
    and Siachen, Abyei, the Ilemi Triangle and the Southern Patagonian Ice
    Field neutral X-* land in each neighbour's file (GAP_FILL: the US-view
    file leaves them in no country); Svalbard SJ, not Norway (NO's unit and
    core south of 74N);
  * the fit core's floor (1% of the largest spot-holding polygon or 1,000
    km2): Rockall, Annobon, Cocos Island and Rotuma out; Tasmania, Tierra del
    Fuego, Hainan, Cabinda, Musandam and Kaliningrad in (B1-2 review 2);
    CORE_SKIP: Mauritius's Rodrigues out (B1-2 review 2);
  * every file's quantization step at most 0.3 CSS px of longitude at its
    565x300 view (NZ's Chatham Islands sit beside the map, past 180: B1-2
    review 2);
  * the home nations, Akrotiri in Cyprus's hl, Kosovo's and Taiwan's units;
  * build_geo.fit_view at the 5 box shapes: every spot 18 px inside, no view
    at the whole-Earth floor, SG at the 40 km ceiling, at most 6 there;
  * gen_stay_spots.py's docs say to rebuild after editing stay-coords.json.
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

# ---- the guide files (B1-2 Task 9) ----
import build_geo as bg  # noqa: E402

SC = json.load(open(P("public/stay-coords.json"), encoding="utf-8"))
missing = [k for k in SC if not os.path.isfile(P("public/geo/g/%s.json" % k))]
if not ok(not missing, "every stay guide has its file in public/geo/g (%d missing%s)" % (len(missing), ", e.g. " + ", ".join(sorted(missing)[:5]) if missing else "")):
    finish()
G = {k: json.load(open(P("public/geo/g/%s.json" % k), encoding="utf-8")) for k in SC}
gzlen = lambda rel: len(gzip.compress(read_bytes(rel), 9))
units = lambda topo: {g.get("id") for g in topo["objects"]["units"]["geometries"]}
gz = sorted(gzlen("public/geo/g/%s.json" % k) for k in SC)
ok(len(G) == 188 and all("public/geo/g/%s.json" % k in M["files"] for k in SC) and gz[-1] <= 32768 and gz[94] <= 8192,
   "188 files in the manifest; G7 max 32 KB, median 8 KB (%d files, max %d, median %d bytes gzipped)" % (len(G), gz[-1], gz[94]))
ok(all(sha(read_bytes(f)) == h for f, h in M["files"].items()) and len(M["files"]) == 189,
   "the manifest pins every file under public/geo (%d listed)" % len(M["files"]))
ok(all(set(G[k]["objects"]) == {"units", "lakes", "rivers"} and set(G[k]["wg"]) == {"key", "hl", "spots", "core"} and G[k]["wg"]["key"] == k
       and G[k].get("transform") and 0 < len(G[k]["wg"]["core"]) <= 120 for k in SC),
   "each file: objects units, lakes, rivers; quantized; wg {key, hl, spots, core}, core <= 120 points")
stale = [k for k in SC if G[k]["wg"]["spots"] != bg.spots_hash(SC[k])]
ok(not stale, "spots hash matches stay-coords.json (rebuild after editing it) (stale: %s)" % stale[:8])

DRV_GUIDES = r"""
{
  const SC = JSON.parse(read(SCP)), out = { outside_hl: [], maxArea: 0, worst: null, seam: 0, seams: [], pts: {}, q3: {}, nofile: [] };
  const npts = (g) => { let n = 0; const walk = (c) => { if (typeof c[0] === "number") n++; else c.forEach(walk); }; if (g) walk(g.coordinates); return n; };
  const on180 = (p) => Math.abs(Math.abs(p[0]) - 180) < 0.01;
  const Q3 = [["UA", "Simferopol", 34.10, 44.95], ["SO", "Hargeisa", 44.06, 9.56], ["CY", "Kyrenia", 33.32, 35.33], ["CY", "buffer", 33.36, 35.17],
              ["EH", "Laayoune", -13.20, 27.15], ["EH", "Tifariti", -10.57, 26.16], ["MA", "Laayoune", -13.20, 27.15],
              ["PS", "Gaza", 34.47, 31.50], ["PS", "Ramallah", 35.20, 31.90],
              // the places the US-view file leaves in no country (GAP_FILL, B1-2 review 1): Adjara in GE (the Batumi
              // spot itself is just offshore even in the 10m map units, 2.6 km from the built coast: no fake bay now)
              ["GE", "Adjara", 41.70, 41.60]];
  // ... and the neutral ones held by a unit of their own in each neighbour's file (not drawn as sea)
  const HELD = [["IN", "Siachen", 77.18, 35.39], ["PK", "Siachen", 77.18, 35.39], ["SD", "Abyei", 28.41, 9.77], ["SS", "Abyei", 28.41, 9.77],
                ["KE", "Ilemi", 35.10, 4.75], ["SS", "Ilemi", 35.10, 4.75], ["CL", "Ice Field", -73.41, -49.51], ["AR", "Ice Field", -73.41, -49.51]];
  out.held = {};
  const files = {};
  for (const k of KEYS) {
    const topo = JSON.parse(read(DIR + "/" + k + ".json")), hl = topo.wg.hl;
    const units = d3g.feature(topo, topo.objects.units).features, lakes = d3g.feature(topo, topo.objects.lakes).features;
    files[k] = units;
    for (const f of units.concat(lakes)) { const a = d3g.geoArea(f); if (a > out.maxArea) { out.maxArea = a; out.worst = k + ":" + (f.id || "lake"); } }
    // a seam is land on both sides of 180: edges along it from two rings over the same latitudes (RU's or FJ's
    // pieces left unmerged), or a border between two units along it; a coast or the clip edge near 180 is one-sided
    const E = [];
    units.forEach((u) => { const g = u.geometry; (g.type === "Polygon" ? [g.coordinates] : g.coordinates).forEach((poly, pi) => poly.forEach((ring, ri) => {
      for (let i = 1; i < ring.length; i++) if (on180(ring[i - 1]) && on180(ring[i]) && ring[i - 1][1] !== ring[i][1])
        E.push([u.id + ":" + pi + ":" + ri, Math.min(ring[i - 1][1], ring[i][1]), Math.max(ring[i - 1][1], ring[i][1])]); })); });
    for (let i = 0; i < E.length; i++) for (let j = i + 1; j < E.length; j++)
      if (E[i][0] !== E[j][0] && Math.min(E[i][2], E[j][2]) - Math.max(E[i][1], E[j][1]) > 1e-6) { out.seam++; out.seams.push(k); }
    for (const line of d3g.mesh(topo, topo.objects.units, (a, b) => a !== b).coordinates)
      for (let i = 1; i < line.length; i++) if (on180(line[i - 1]) && on180(line[i])) { out.seam++; out.seams.push(k); }
    const own = units.find((f) => f.id === k);
    if (own) out.pts[k] = npts(own.geometry);
    for (const s of SC[k]) {
      const p = [s.ll[1], s.ll[0]], inside = units.filter((f) => d3g.geoContains(f, p)).map((f) => f.id);
      if (inside.some((c) => hl.indexOf(c) < 0)) out.outside_hl.push([k, s.n]);
    }
  }
  for (const [k, name, lon, lat] of Q3) {
    const f = (files[k] || []).find((u) => u.id === k);
    out.q3[k + ":" + name] = !!f && d3g.geoContains(f, [lon, lat]);
  }
  for (const [k, name, lon, lat] of HELD) out.held[k + ":" + name] = (files[k] || []).filter((u) => d3g.geoContains(u, [lon, lat])).map((u) => u.id);
  // Svalbard is SJ, not Norway (the map units' NSV): NO's own unit in its file stays south of 74N
  const no = (files.NO || []).find((u) => u.id === "NO");
  out.noMaxLat = no ? Math.max(...(no.geometry.type === "Polygon" ? [no.geometry.coordinates] : no.geometry.coordinates).map((p) => Math.max(...p[0].map((q) => q[1])))) : null;
  for (const key of Object.keys(out)) T(key, () => out[key]);
}
"""
r = jsc_json(DRV_GUIDES, {"DIR": P("public/geo/g"), "KEYS": sorted(SC), "SCP": P("public/stay-coords.json")}, timeout=300)
ok("error" not in r, "the guide driver ran under jsc %s" % str(r.get("error", ""))[:600])
extra = [s for s in r.get("outside_hl", []) if tuple(s) not in bg.BORDER_OK]
ok(r.get("outside_hl") is not None and extra == [] and isinstance(r.get("maxArea"), float) and r["maxArea"] < 2 * math.pi and r.get("seam") == 0,
   "no spot inside another unit but the 8 pinned border spots; winding; no seam (other units: %s; worst area %s %s; seams %s)"
   % (extra, r.get("worst"), r.get("maxArea"), r.get("seams", [])[:6]))
over = sorted(map(tuple, r.get("outside_hl", [])))
ok(set(over) <= bg.BORDER_OK, "every spot drawn just over a border is in BORDER_OK (%s)" % over)
if set(bg.BORDER_OK) - set(over):
    print("  note: BORDER_OK entries no longer over a border (delete them from build_geo.BORDER_OK): %s" % sorted(set(bg.BORDER_OK) - set(over)))
ok((r.get("pts") or {}).get("RU", 0) >= 1000 and (r.get("pts") or {}).get("FJ", 0) >= 100,
   "RU and FJ keep their detail (simplified on the sphere, shifted after) (RU %s, FJ %s)" % ((r.get("pts") or {}).get("RU"), (r.get("pts") or {}).get("FJ")))
ok(r.get("q3") == {"UA:Simferopol": True, "SO:Hargeisa": True, "CY:Kyrenia": True, "CY:buffer": True, "EH:Laayoune": True,
                   "EH:Tifariti": True, "MA:Laayoune": False, "PS:Gaza": True, "PS:Ramallah": True, "GE:Adjara": True},
   "Q3: US point-of-view borders; Adjara (the US-view file's gap) in GE (%s)" % r.get("q3"))
ok(r.get("held") == {"IN:Siachen": ["X-KAS"], "PK:Siachen": ["X-KAS"], "SD:Abyei": ["X-ABY"], "SS:Abyei": ["X-ABY"],
                     "KE:Ilemi": ["X-ILE"], "SS:Ilemi": ["X-ILE"], "CL:Ice Field": ["X-SPI"], "AR:Ice Field": ["X-SPI"]},
   "GAP_FILL: Siachen, Abyei, the Ilemi Triangle and the Southern Patagonian Ice Field drawn as neutral land in each"
   " neighbour's file, never as sea (%s)" % r.get("held"))
ok(isinstance(r.get("noMaxLat"), (int, float)) and r["noMaxLat"] < 74 and max(p[1] for p in G["NO"]["wg"]["core"]) < 74
   and G["NO"]["wg"]["hl"] == ["NO"],
   "Svalbard is SJ (the map units' NSV), not Norway: NO's unit and core south of 74N (unit to %s, core to %s)"
   % (r.get("noMaxLat"), max(p[1] for p in G["NO"]["wg"]["core"])))
ok(bg._gap_code(41.70, 41.60) == "GE" and bg._gap_code(28.41, 9.77) == "X-ABY" and bg._gap_code(0.0, 0.0) is None
   and bg.GAP_MIN_KM2 == 1.0,
   "GAP_FILL: a piece in no country goes to the pin within %d km (Adjara GE, Abyei X-ABY), none elsewhere" % bg.GAP_KM)
# the fit core's 1% floor: the 10m data's far islets with no spot drop out (B1-2 review 1)
far = {"GB-SCT": ("lon", -13.0, "Rockall"), "GQ": ("lat", 0.0, "Annobon"), "CR": ("lat", 7.0, "Cocos Island")}
bad_far = [(k, n) for k, (ax, lim, n) in far.items()
           if min(p[0 if ax == "lon" else 1] for p in G[k]["wg"]["core"]) < lim]
fj_rot = [p for p in G["FJ"]["wg"]["core"] if p[1] > -15]
ok(not bad_far and not fj_rot, "core floor: Rockall, Annobon, Cocos Island and Rotuma out of their guides' fit cores (%s %s)"
   % (bad_far, fj_rot[:2]))
# B1-2 review 2: the 1% alone dropped land beside the mainland: a spotless polygon of 1,000 km2 or more stays
lo_ = lambda k, i: min(p[i] for p in G[k]["wg"]["core"])
hi_ = lambda k, i: max(p[i] for p in G[k]["wg"]["core"])
kept = {"Tasmania": lo_("AU", 1) < -43.0, "Tierra del Fuego": lo_("AR", 1) < -54.5, "Hainan": lo_("CN", 1) < 18.6,
        "Cabinda": hi_("AO", 1) > -5.0, "Musandam": hi_("OM", 1) > 26.0, "Kaliningrad": lo_("RU", 0) < 21.0}
lost = [n for n, v in kept.items() if not v]
ok(not lost and bg.GUIDE["core_km2"] == 1000, "core floor: Tasmania, Tierra del Fuego, Hainan, Cabinda, Musandam and Kaliningrad"
   " (1,000 km2 or more) stay in their countries' fit cores (lost: %s)" % lost)
ok(max(p[0] for p in G["MU"]["wg"]["core"]) < 60 and bg.CORE_SKIP == {"MU": [(62.9, -20.2, 64.0, -19.4)]},
   "CORE_SKIP: Rodrigues out of Mauritius's fit core (core east to %s)" % max(p[0] for p in G["MU"]["wg"]["core"]))
quant = []
for k in SC:
    v = bg.fit_view(G[k]["wg"]["core"], SC[k], 565, 300)
    q = G[k]["transform"]["scale"][0] * v["r"] * math.pi / 180
    if q > 0.3:
        quant.append((k, round(q, 3)))
ok(not quant, "every file's longitude quantization step <= 0.3 CSS px at its 565x300 view (NZ was 0.73 with the Chatham"
   " Islands across 180; the widest now CA 0.29, Russia's Chukotka past 180 in a polygon reaching into its view, and RU"
   " 0.25, its view the hemisphere) (over: %s)" % quant)
ok(G["GB-ENG"]["wg"]["hl"] == ["GB-ENG"] and G["GB"]["wg"]["hl"] == ["GB-ENG", "GB-NIR", "GB-SCT", "GB-WLS"] and "GB" not in units(G["GB-ENG"])
   and all(G[k]["wg"]["hl"] == [k] for k in ("GB-SCT", "GB-WLS")) and not any("GB" in units(G[k]) for k in SC), "home nations")
ok(any(c.startswith("X-") for c in G["CY"]["wg"]["hl"]) and units(G["XK"]) >= {"XK"} and units(G["TW"]) >= {"TW"},
   "Akrotiri joins CY's hl; XK, TW units (CY hl %s)" % G["CY"]["wg"]["hl"])
ok(all((k in G[k]["wg"]["hl"] or k == "GB") and G[k]["wg"]["hl"] == sorted(G[k]["wg"]["hl"]) for k in SC)
   and all(set(G[k]["wg"]["hl"]) <= units(G[k]) for k in SC),
   "each hl (sorted) names the guide's own unit and only units in its file")


class Fits:
    """bg.fit_view per guide and box shape, from the file's own core."""
    def __init__(self, G, SC, shapes):
        self.bad_spots, self.at_floor, self.at_ceiling, self.behind = [], [], set(), []
        for k in sorted(SC):
            for w, h in shapes:
                v = bg.fit_view(G[k]["wg"]["core"], SC[k], w, h)
                lam0, phi0 = math.radians(v["lon"]), math.radians(v["lat"])
                for s in SC[k]:
                    phi, lam = math.radians(s["ll"][0]), math.radians(s["ll"][1])
                    x = math.cos(phi) * math.sin(lam - lam0)
                    y = -(math.cos(phi0) * math.sin(phi) - math.sin(phi0) * math.cos(phi) * math.cos(lam - lam0))
                    cosc = math.sin(phi0) * math.sin(phi) + math.cos(phi0) * math.cos(phi) * math.cos(lam - lam0)
                    X, Y = v["cx"] + v["r"] * x, v["cy"] + v["r"] * y
                    if cosc <= 0:
                        self.behind.append((k, s["n"]))
                    if not (18 - 1e-6 <= X <= w - 18 + 1e-6 and 18 - 1e-6 <= Y <= h - 18 + 1e-6):
                        self.bad_spots.append((k, w, h, s["n"], round(X, 2), round(Y, 2)))
                if v["r"] <= bg.FIT["floor"] * min(w, h) + 1e-9:
                    self.at_floor.append((k, w, h))
                if v["r"] >= min(w, h) * bg.FIT["R_E"] / bg.FIT["km"] - 1e-9:
                    self.at_ceiling.add(k)
        self.at_ceiling = sorted(self.at_ceiling)


F = Fits(G, SC, bg.BOX_SHAPES)
ok(F.bad_spots == [] and F.behind == [] and F.at_floor == [] and "SG" in F.at_ceiling and len(F.at_ceiling) <= 6,
   "spots >= 18 px inside; no floor; SG at the 40 km ceiling (bad %s, floor %s, ceiling %s)" % (F.bad_spots[:4], F.at_floor[:4], F.at_ceiling))
ok(bg.FIT == {"pad": 18, "floor": 0.43, "km": 40, "core_km": 800, "R_E": 6371.0}
   and bg.BOX_SHAPES == [(320, 240), (360, 240), (430, 240), (480, 300), (565, 300)], "the fit constants (Task 10's STAY_FIT mirrors them)")
ok(bg.spots_hash([{"ll": [29.987, 31.2118], "n": "Giza"}]) == sha(json.dumps([[29.987, 31.2118, "Giza"]], ensure_ascii=False, separators=(",", ":")).encode("utf-8"))[:12],
   "spots_hash: sha256 of [[lat, lon, name], ...], 12 hex")
ok("build_geo.py --guides" in read("scripts/gen_stay_spots.py"), "the generator's docs say to rebuild")
finish()
