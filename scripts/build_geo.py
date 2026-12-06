#!/usr/bin/env python3
"""Builds the vector globes' map files (B1, spec section 8.6) from Natural Earth
v5.1.2. Run by hand; the outputs under public/geo/ are committed, so Render
needs no Node and nothing here runs on the server.

    /usr/bin/python3 scripts/build_geo.py --mid       # public/geo/world-50m.json, then the manifest
    /usr/bin/python3 scripts/build_geo.py --guides    # public/geo/g/<KEY>.json for every stay guide (5 to 7 minutes), then the manifest
    /usr/bin/python3 scripts/build_geo.py --guides EG JP   # only these guides, then the manifest
    /usr/bin/python3 scripts/build_geo.py --manifest  # no network: manifest + app.js GEO_DATA_V from the committed files
    /usr/bin/python3 scripts/build_geo.py --verify    # no network: the checks below, exit 1 on any miss

After --mid, --guides or --manifest, rebuild app.min.js (scripts/build_min_js.py):
each rewrites GEO_DATA_V in public/app.js. Never hand-merge scripts/geo/manifest.json
or GEO_DATA_V: after a merge run --manifest, then --verify. After any change to
public/stay-coords.json run --guides (scripts/test_geo_data.py checks each
file's spots hash).

Natural Earth is public domain ("Made with Natural Earth"). Its files come from
the v5.1.2 tag on GitHub (NE_URL) into scripts/geo/cache/ne/ (gitignored); each
must match the sha256 pinned in NE_SHA256 (a file not pinned yet fails the build
and prints its hash to pin). mapshaper (MPL-2.0, pinned, through npx) is a build
tool only and never shipped.

'mid' (public/geo/world-50m.json, TopoJSON, quantization 50000):
  * ne_50m_admin_0_map_units, every unit keyed by code_of(): ISO_A2_EH, never
    ISO_A2 (France, Norway and Kosovo are -99 there, Taiwan CN-TW); England,
    Scotland, Wales, Northern Ireland -> GB-ENG/GB-SCT/GB-WLS/GB-NIR; Svalbard ->
    SJ; Caribbean Netherlands -> BQ; Aland folds into FI; anything else unknown
    -> "X-" + ADM0_A3 (X-CYN, X-SOL, X-KAS: drawn as land, never marked);
  * mapshaper -dissolve iso copy-fields=name, -simplify interval=5000
    keep-shapes (metres: on the sphere, so on the unshifted lat/long input:
    mapshaper 0.7.101 goes planar once any longitude passes +-181);
  * then shift_antimeridian moves the negative-longitude parts of RU and FJ by
    +360 (d3 takes longitudes past 180), and a second mapshaper pass (-snap,
    -dissolve iso, no simplifying, no gap filling) merges their pieces, so no
    border runs along the antimeridian;
  * objects "units" (id = code, properties.name) and "lakes" (ne_50m_lakes with
    min_zoom <= 4: 159 lakes, simplified the same way, no properties).

The guide files ("Where to stay", B1-2 Task 9; public/geo/g/<KEY>.json, one per
key of public/stay-coords.json, TopoJSON, quantization 10000):
  * Doug's Q3: each country's shape from ne_10m_admin_0_countries_usa (Natural
    Earth's US point of view: Crimea in UA, Somaliland in SO, North Cyprus and
    the buffer zone in CY, Western Sahara whole, Gaza and the West Bank in PS),
    keyed by code_of (its -99 units X-*, Aland in FI); GB replaced by England,
    Scotland, Wales and Northern Ireland, and Svalbard taken out of NO as SJ
    (the map units' NSV, as 'mid' has it; Jan Mayen stays NO), from
    ne_10m_admin_0_map_units clipped to the US-view GB and NO; the 5 places the
    US-view file leaves in no country (GAP_FILL: Adjara to GE; Abyei, the Ilemi
    Triangle, Siachen, the Southern Patagonian Ice Field and two slivers of
    Bir Tawil and the Paracels neutral X-*) taken from the map units, any
    other unclaimed piece over 1 km2 failing the build (B1-2 review 1); lakes
    and rivers from ne_10m_lakes and ne_10m_rivers_lake_centerlines;
  * per guide: core_of (its own polygons holding a spot, or within 800 km of
    one and at least 1% of the largest spot-holding one's area, thinned to 120
    points), fit_view at the five BOX_SHAPES (the rule app.js's stayFitView
    mirrors), hl_of, spots_hash; the file is cut to the union of those views'
    boxes plus 10% a side (clip_rings);
  * mapshaper on the sphere first (-dissolve iso, -simplify variable
    keep-shapes: the hl units at round(1000 max(0.15, 111.32 / (ppd 2)))
    metres, half a CSS px, ppd = the 480x300 view's CSS px per degree; every
    other unit and the water at nb_k (2) times that, one CSS px, an arc shared
    with the hl keeping the hl's; rivers min_zoom <= min(z + 0.3, 4.7), lakes
    <= min(z + 0.3, 5.5), z = log2(ppd 360 / 256)), the outlines inside small
    squares round border spots, round a spot's island under 12 CSS px across
    (island_zones: holding it or within 2 px of it) and in a 0.2-degree band
    either side of 180 kept as they are; then RU's and FJ's pieces shifted past 180 and merged, then the
    clip (planar, with the region's copies 360 degrees either side);
  * top-level "wg": {key, hl, spots (the hash), core}; spots outside their hl
    in the unsimplified data must be among BORDER_OK (one no longer there is
    printed as a note), and none may move across a border in the built file.

--verify (the section 8.6 step-6 checks for the layers the manifest lists),
with node on the vendored public/vendor/d3geo.js:
  * every feature of every layer winds so that d3g.geoArea < 2 pi;
  * code parity with public/world.geojson: every site code is present, -99
    became X-*, GB became GB-*, no AX;
  * no border-mesh segment with both ends on |lon| = 180, and no two rings of
    RU or FJ running along it over the same latitudes (their pieces merged);
  * 159 lakes; sizes within G7 (world-50m.json <= 120 KB gzip);
  * scripts/geo/manifest.json holds the sha256 of every file under public/geo
    and app.js's GEO_DATA_V is the first 8 hex of its hash;
  * the guide files (verify_guides): one per stay guide and no other, each
    with its own unit, hl, spots hash and core; winding; no seam on 180 (land
    on both sides of it); every spot 18 px inside each BOX_SHAPES view, none at
    the floor; no spot inside a unit outside its hl but BORDER_OK's; G7: at
    most 32 KB gzipped, median 8 KB.
"""
import argparse
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NE_VERSION = "v5.1.2"
NE_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/{name}.geojson"
NE_SHA256 = {
    "ne_50m_admin_0_map_units": "b8d421aca6e9e08e8cdf09cc26af111cc3e0deba4fe915611d58ade71e8a4db0",
    "ne_50m_lakes": "d350b75978b26fe839b797c2c529b2fb8f47fb3983c03f4964e36d5df9378a52",
}
MAPSHAPER = "mapshaper@0.7.101"
CACHE = os.path.join(ROOT, "scripts", "geo", "cache", "ne")
GEO_DIR = os.path.join(ROOT, "public", "geo")
MANIFEST = os.path.join(ROOT, "scripts", "geo", "manifest.json")
APP_JS = os.path.join(ROOT, "public", "app.js")
VENDOR = os.path.join(ROOT, "public", "vendor", "d3geo.js")
WORLD = os.path.join(ROOT, "public", "world.geojson")
MID_OUT = "public/geo/world-50m.json"
MID = {"units": "ne_50m_admin_0_map_units", "lakes": "ne_50m_lakes", "interval": 5000, "quantization": 50000, "lake_zoom": 4,
       "lakes_n": 159, "gzip_max": 120 * 1024}
GB_NATIONS = {"ENG": "GB-ENG", "SCT": "GB-SCT", "WLS": "GB-WLS", "NIR": "GB-NIR"}
# Land the site never marks (no guide, no country of its own on the site).
NOT_SITE = {"AS", "MP", "IO", "SH", "PN", "NU", "NF", "WF", "PM", "MF", "BL", "MS", "HM", "GI", "UM"}
SHIFT = ("RU", "FJ")
GEO_DATA_RE = re.compile(r'const GEO_DATA_V = "[0-9a-f]{8}";')

# ---- guide files (B1-2 Task 9): public/geo/g/<KEY>.json, one per key of public/stay-coords.json ----
GUIDE_NE = {"countries": "ne_10m_admin_0_countries_usa", "map_units": "ne_10m_admin_0_map_units",
            "rivers": "ne_10m_rivers_lake_centerlines", "lakes": "ne_10m_lakes"}
NE_SHA256.update({
    "ne_10m_admin_0_countries_usa": "d3166691d3d86f113c0d8db52506f4b72936513691d1593f47010fed01fc0b93",
    "ne_10m_admin_0_map_units": "57da82be755f4afccd8f3b14251bb2752f5df1395f47d2d86f817470c4a48862",
    "ne_10m_lakes": "2d036f53dedec578001c5c30c2959ee7d4eebc1306900fa4367c49929ec8f2d9",
    "ne_10m_rivers_lake_centerlines": "bb854a900ecbd3b408df46d5e16e3e0f974ba55993f9d8b5c26e855273c0905a",
})
STAY = os.path.join(ROOT, "public", "stay-coords.json")
GUIDE_DIR = os.path.join(GEO_DIR, "g")
# The Where to stay fit (spec 8.3; app.js stayFitView mirrors it, Task 10): 18 px padding, the whole Earth at
# 0.43 min(w, h) as the floor, the box's short side never under 40 km, the core from 800 km round the spots.
FIT = {"pad": 18, "floor": 0.43, "km": 40, "core_km": 800, "R_E": 6371.0}
BOX_SHAPES = [(320, 240), (360, 240), (430, 240), (480, 300), (565, 300)]
GUIDE = {"quantization": 10000, "clip_pad": 0.10, "core_max": 120, "sector_deg": 3, "core_round": 3,
         "ref_shape": (480, 300), "dpr": 2, "interval_floor_km": 0.15, "zoom_slack": 0.3, "river_zoom": 4.7, "lake_zoom": 5.5,
         "densify": 0.004, "protect": 2, "seam_band": 0.2, "gzip_max": 32 * 1024, "gzip_median": 8 * 1024,
         "core_share": 0.01, "core_km2": 1000, "island_px": 12, "island_near_px": 2, "nb_k": 2}
# Stay spots that sit just inside a neighbouring site country even in the unsimplified 10m data (US point of
# view). They are drawn where they are (true coordinates); any other spot outside its guide's hl fails the build.
# An entry whose spot is gone (the monthly avoid-zone run) is only a note: delete it here.
BORDER_OK = {("AR", "Iguazú Falls"), ("BY", "Białowieża"), ("DJ", "Lake Abbe"), ("LS", "Sani Pass"),
             ("LT", "Curonian Spit"), ("LU", "Moselle"), ("NP", "Everest"), ("ZM", "Devil's Pool")}
HOME_NATIONS = ("GB-ENG", "GB-SCT", "GB-WLS")
# Polygons kept out of a guide's fit core though the 800 km and 1% rules keep them (lon0, lat0, lon1, lat1 boxes,
# a polygon wholly inside one drops out): Mauritius's Rodrigues (5.8% of the main island, 560 km east, no spot)
# zoomed Mauritius's map out until all four spots folded into one pin over 99% sea (B1-2 review 2; spec 8.3's
# "remote empty parts drop out"). It is still drawn where the view reaches it. Empty this to put it back.
CORE_SKIP = {"MU": [(62.9, -20.2, 64.0, -19.4)]}
# Land Natural Earth's US-view countries file leaves in no country (B1-2 review pass 1): the 10m map units erased
# by every US-view unit leave these pieces over GAP_MIN_KM2, each claimed by the nearest pin within GAP_KM of its
# vertex mean. Adjara (2,958 km2) is an error in that file: it is Georgian in every point of view ('mid', from the
# default map units, has it in GE; Batumi's pin sat in a sea where it should be). The rest the US view really leaves
# unassigned, so they are neutral X-* land, as Bir Tawil is: Abyei (10,945 km2), the Ilemi Triangle (three pieces,
# 3,441 km2), Siachen (2,093 km2: spec 8.3's "unclaimed land"), the Southern Patagonian Ice Field's unsplit part
# (1,407 km2), a 3.8 km2 sliver on Bir Tawil's south edge, a Paracel islet (1.7 km2).
GAP_FILL = {"GE": (42.09, 41.64), "X-ABY": (28.57, 9.63), "X-ILE": (35.10, 4.75), "X-KAS": (77.22, 35.51),
            "X-SPI": (-73.41, -49.51), "X-BRT": (33.65, 21.72), "X-PFA": (111.20, 15.78)}
GAP_KM, GAP_MIN_KM2 = 150, 1.0
D2R = math.pi / 180.0
R2D = 180.0 / math.pi


def _wrap(lon):
    """Longitude into [-180, 180). Python's float % is fmod plus the divisor when the signs differ;
    stayFitView writes it as `let x = (lon + 180) % 360; if (x < 0) x += 360; return x - 180;`."""
    return (lon + 180) % 360 - 180


def _unit(lon, lat):
    p, l = lat * D2R, lon * D2R
    return (math.cos(p) * math.cos(l), math.cos(p) * math.sin(l), math.sin(p))


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _near(c, P):
    """The cosine of the angle from c to the farthest point of P (smaller = farther)."""
    m = 2.0
    for p in P:
        d = _dot(c, p)
        if d < m:
            m = d
    return m


def ortho(lon0, lat0, lon, lat):
    """(x, y, cosc): the orthographic projection of (lon, lat) about the centre (lon0, lat0) at r = 1, x right,
    y down (d3's geoOrthographic rotated to [-lon0, -lat0]); cosc <= 0 is behind the globe."""
    p0, l0, p, l = lat0 * D2R, lon0 * D2R, lat * D2R, lon * D2R
    cp, sp, cdl = math.cos(p), math.sin(p), math.cos(l - l0)
    return (cp * math.sin(l - l0), -(math.cos(p0) * sp - math.sin(p0) * cp * cdl), math.sin(p0) * sp + math.cos(p0) * cp * cdl)


def fit_view(core, spots, w, h):
    """The Where to stay view of a w x h box: {lon, lat, r, cx, cy}. core: [[lon, lat], ...] (the guide file's
    wg.core); spots: stay-coords.json's [{"ll": [lat, lon], "n": name}, ...]. P = core + spots as unit vectors;
    the centre starts at their normalised mean (P[0] if it is under 1e-9 long) and takes 3-degree steps, halved
    down to 0.05, to the neighbour (lon -1/0/+1 step outer, lat inner, (0, 0) skipped; the first strictly best
    kept; lat clamped to +-80, lon wrapped) whose farthest point of P is nearest, compared as cosines, while one
    beats the centre. Then P projects about it at r = 1 (spans under 1e-9 count as 1e-9) and
    r = min(max(the 18 px padded fit, 0.43 min(w, h)), min(w, h) 6371 / 40); at the floor the globe is centred,
    else the projected P is. app.js stayFitView (Task 10) is the same code, line for line."""
    pts = [(p[0], p[1]) for p in core] + [(s["ll"][1], s["ll"][0]) for s in spots]
    P = [_unit(lon, lat) for lon, lat in pts]
    sx = sy = sz = 0.0
    for v in P:
        sx += v[0]
        sy += v[1]
        sz += v[2]
    n = math.sqrt(sx * sx + sy * sy + sz * sz)
    if n < 1e-9:
        lon, lat = pts[0]
    else:
        lon, lat = math.atan2(sy, sx) * R2D, math.asin(max(-1.0, min(1.0, sz / n))) * R2D
    best = _near(_unit(lon, lat), P)
    step = 3.0
    while step >= 0.05:
        cand = None
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                nl, nt = _wrap(lon + di * step), max(-80.0, min(80.0, lat + dj * step))
                v = _near(_unit(nl, nt), P)
                if cand is None or v > cand[0]:
                    cand = (v, nl, nt)
        if cand[0] > best:
            best, lon, lat = cand
        else:
            step /= 2
    xs, ys = [], []
    for plon, plat in pts:
        x, y, _ = ortho(lon, lat, plon, plat)
        xs.append(x)
        ys.append(y)
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    spx, spy = max(xmax - xmin, 1e-9), max(ymax - ymin, 1e-9)
    pad, short = FIT["pad"], min(w, h)
    floor, ceil = FIT["floor"] * short, short * FIT["R_E"] / FIT["km"]
    r = min(max(min((w - 2 * pad) / spx, (h - 2 * pad) / spy), floor), ceil)
    if r == floor:
        cx, cy = w / 2, h / 2
    else:
        cx, cy = w / 2 - r * (xmax + xmin) / 2, h / 2 - r * (ymax + ymin) / 2
    return {"lon": lon, "lat": lat, "r": r, "cx": cx, "cy": cy}


def _in_ring(lon, lat, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi, xj, yj = ring[i][0], ring[i][1], ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _poly_bbox(poly):
    xs, ys = [p[0] for p in poly[0]], [p[1] for p in poly[0]]
    return (min(xs), min(ys), max(xs), max(ys))


def in_polygon(lon, lat, poly):
    """Planar point in polygon (lon/lat; outer ring minus holes), for the unsimplified 10m units, whose
    longitudes stay within +-180 (Natural Earth cuts every shape at the antimeridian)."""
    return _in_ring(lon, lat, poly[0]) and not any(_in_ring(lon, lat, hole) for hole in poly[1:])


class Units:
    """{code: [polygon, ...]} (polygon = [outer ring, holes...], rings of [lon, lat]) with their bboxes."""
    def __init__(self, polys):
        self.polys = polys
        self.boxes = {c: [_poly_bbox(p) for p in ps] for c, ps in polys.items()}

    def get(self, code):
        return self.polys.get(code, [])

    def holding(self, lon, lat):
        """The codes whose polygons hold the point, sorted."""
        out = set()
        for code, ps in self.polys.items():
            for poly, b in zip(ps, self.boxes[code]):
                if b[0] <= lon <= b[2] and b[1] <= lat <= b[3] and in_polygon(lon, lat, poly):
                    out.add(code)
                    break
        return sorted(out)


def _own(key):
    """The units a guide is about: the GB guide's are the four nations, every other guide's its own code."""
    return sorted(GB_NATIONS.values()) if key == "GB" else [key]


def ring_km2(ring):
    """A lon/lat ring's area in km2: the shoelace on the sinusoidal projection (equal-area) about its first
    vertex's meridian; plenty for comparing an islet with a mainland."""
    lon0, k = ring[0][0], 111.32
    pts = [(_wrap(p[0] - lon0) * math.cos(p[1] * D2R) * k, p[1] * k) for p in ring]
    return abs(sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))) / 2


def core_of(key, units, spots):
    """The guide's fit core, [[lon, lat], ...]: its own unit's polygons (the GB guide's: the four nations';
    a home nation's: its own unit) that hold a spot, or have a vertex within 800 km of one and are at least
    1% of the largest polygon holding a spot (of the largest such polygon when none holds one) or at least
    1,000 km2 (Tasmania, Tierra del Fuego, Musandam, Cabinda: the 1% alone cut them off their countries' maps,
    B1-2 review 2), thinned to the
    vertex farthest from the spots' mean in each 3-degree bearing sector (so at most 120 points, in sector
    order), rounded to 0.001 degree. Remote empty parts (France's overseas regions, Alaska, Hawaii, the
    Canaries) drop out, and so do the 10m data's far islets with no spot (Rockall off Scotland, Rotuma off
    Fiji, Cocos Island off Costa Rica, Annobon off Equatorial Guinea), which zoomed the map out for nothing
    (B1-2 review pass 1; spec 8.3's simulation ran on 110m data, which has none of them), and so does any
    spotless polygon inside a CORE_SKIP box (Mauritius's Rodrigues, B1-2 review 2)."""
    S = [_unit(s["ll"][1], s["ll"][0]) for s in spots]
    cos_km = math.cos(FIT["core_km"] / FIT["R_E"])
    cand = []                                   # (ring, holds a spot), in the units' order
    for code in _own(key):
        for poly in units.get(code):
            ring = poly[0]
            if any(in_polygon(s["ll"][1], s["ll"][0], poly) for s in spots):
                cand.append((ring, True))
            elif any(all(b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3] for p in ring) for b in CORE_SKIP.get(key, [])):
                continue
            elif any(_dot(_unit(p[0], p[1]), s) >= cos_km for p in ring for s in S):
                cand.append((ring, False))
    big = max([ring_km2(r) for r, h in cand if h] or [ring_km2(r) for r, h in cand] or [0.0])
    keep = [r for r, h in cand if h or ring_km2(r) >= min(GUIDE["core_share"] * big, GUIDE["core_km2"])]
    mx, my, mz = sum(v[0] for v in S), sum(v[1] for v in S), sum(v[2] for v in S)
    n = math.sqrt(mx * mx + my * my + mz * mz) or 1.0
    m = (mx / n, my / n, mz / n)
    mlat, mlon = math.asin(max(-1.0, min(1.0, m[2]))), math.atan2(m[1], m[0])
    best = {}
    for ring in keep:
        for lon, lat in ring:
            v = _unit(lon, lat)
            d = _dot(m, v)
            p, dl = lat * D2R, lon * D2R - mlon
            brg = math.atan2(math.sin(dl) * math.cos(p), math.cos(mlat) * math.sin(p) - math.sin(mlat) * math.cos(p) * math.cos(dl)) * R2D
            sec = int((brg % 360) // GUIDE["sector_deg"]) % (360 // GUIDE["sector_deg"])
            if sec not in best or d < best[sec][0]:
                best[sec] = (d, lon, lat)
    nd = GUIDE["core_round"]
    return [[round(best[s][1], nd), round(best[s][2], nd)] for s in sorted(best)]


def hl_of(key, units, spots):
    """The units the guide highlights: a home nation only itself, GB the four nations, any other guide itself
    plus every unit that is not a site country (X-*, NOT_SITE) and holds one of its spots (Akrotiri, X-WSB,
    holds Cyprus's Kourion); sorted."""
    if key in HOME_NATIONS:
        return [key]
    if key == "GB":
        return sorted(GB_NATIONS.values())
    hl = {key}
    for s in spots:
        hl.update(c for c in units.holding(s["ll"][1], s["ll"][0]) if c.startswith("X-") or c in NOT_SITE)
    return sorted(hl)


def spots_hash(spots):
    """The first 12 hex of the sha256 of the guide's spots as [[lat, lon, name], ...] (compact JSON, UTF-8)."""
    return hashlib.sha256(json.dumps([[s["ll"][0], s["ll"][1], s["n"]] for s in spots], ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()[:12]


def outside_hl(key, units, spots, hl):
    """[(key, spot name)] for each spot inside a unit outside hl (spots in the open sea pass)."""
    return [(key, s["n"]) for s in spots if any(c not in hl for c in units.holding(s["ll"][1], s["ll"][0]))]


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def ne_file(name):
    """The cached Natural Earth file, downloaded from the pinned tag if missing;
    either way it must match NE_SHA256. A download is checked before it is
    cached (a truncated or wrong file is deleted, never kept: the next run
    downloads it again)."""
    path = os.path.join(CACHE, name + ".geojson")
    if not os.path.isfile(path):
        os.makedirs(CACHE, exist_ok=True)
        url = NE_URL.format(name=name)
        with urllib.request.urlopen(url, timeout=120) as r:
            data = r.read()
        got = hashlib.sha256(data).hexdigest()
        if NE_SHA256.get(name) != got:
            sys.exit("%s (downloaded, not cached): sha256 %s %s" % (url, got, "does not match the pin" if name in NE_SHA256
                                                                    else "is not pinned yet: add it to NE_SHA256 once checked"))
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
    got = sha256_file(path)
    if NE_SHA256.get(name) != got:
        sys.exit("%s: sha256 %s %s (delete it to download it again)" % (rel(path), got, "does not match the pin" if name in NE_SHA256
                                                                          else "is not pinned yet: add it to NE_SHA256 once checked"))
    return path


def code_of(props):
    """A Natural Earth unit's code: ISO_A2_EH (never ISO_A2), the home nations
    as GB-ENG/GB-SCT/GB-WLS/GB-NIR, Svalbard SJ, Caribbean Netherlands BQ,
    Aland folded into FI, any other unknown "X-" + ADM0_A3."""
    sub = props.get("SU_A3") or props.get("GU_A3")
    if props.get("ADM0_A3") == "GBR" and sub in GB_NATIONS:
        return GB_NATIONS[sub]
    if props.get("ADM0_A3") == "ALD" or props.get("ISO_A2_EH") == "AX":
        return "FI"
    if sub == "NSV":
        return "SJ"
    if sub == "NLY":
        return "BQ"
    eh = props.get("ISO_A2_EH")
    if eh and eh != "-99":
        return eh
    return "X-" + props["ADM0_A3"]


def unit_names(features):
    """{code: name}: a unit standing alone keeps its NAME; a code gathering
    several units takes its main unit's NAME (its own sovereign unit under that
    code, the most populous if two: Finland not Aland, Australia not Ashmore
    and Cartier), else the country's ADMIN (Belgium's three regions)."""
    groups = {}
    for f in features:
        groups.setdefault(code_of(f["properties"]), []).append(f["properties"])
    out = {}
    for code, ps in groups.items():
        main = [p for p in ps if p.get("SU_A3") == p.get("ADM0_A3") and p.get("ISO_A2_EH") == code]
        out[code] = (ps[0]["NAME"] if len(ps) == 1 else max(main, key=lambda p: p.get("POP_EST") or 0)["NAME"] if main
                     else ps[0]["ADMIN"])
    return out


def _polygons(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"] if geom["type"] == "MultiPolygon" else []


SEAM_SNAP = 1e-4   # degrees (about 11 m): Natural Earth 50m puts some seam vertices at -179.999951


def shift_antimeridian(feature):
    """Moves every polygon of the feature lying west of the prime meridian
    (no vertex east of 0: Russia's Chukotka tip and Wrangel's west half,
    Fiji's eastern islands) by +360 degrees of longitude, so the country runs
    on past 180. Then readies the pieces for merging: vertices within
    SEAM_SNAP of 180 move onto it, and every edge along 180 gains the other
    pieces' seam vertices it passes (Chukotka's west half has 16 there, its
    east half 2), so the shared stretch is one arc that mapshaper's -dissolve
    removes. Returns the feature (changed in place)."""
    polys = _polygons(feature["geometry"])
    for poly in polys:
        west = max(pt[0] for ring in poly for pt in ring) <= 0
        for ring in poly:
            for pt in ring:
                if west:
                    pt[0] += 360
                if abs(pt[0] - 180) < SEAM_SNAP:
                    pt[0] = 180.0
    lats = sorted({pt[1] for poly in polys for ring in poly for pt in ring if pt[0] == 180.0})
    for poly in polys:
        for k, ring in enumerate(poly):
            out = [ring[0]]
            for a, b in zip(ring, ring[1:]):
                if a[0] == 180.0 and b[0] == 180.0:
                    mids = [y for y in lats if min(a[1], b[1]) < y < max(a[1], b[1])]
                    out += [[180.0, y] for y in (mids if b[1] > a[1] else mids[::-1])]
                out.append(b)
            poly[k] = out
    feature["geometry"] = {"type": "MultiPolygon", "coordinates": polys} if len(polys) != 1 else {"type": "Polygon", "coordinates": polys[0]}
    return feature


def _pieces(geom):
    """A geometry's pieces, each a list of point lists: a polygon's rings, a line's points."""
    t = geom["type"]
    return ([geom["coordinates"]] if t == "Polygon" else geom["coordinates"] if t == "MultiPolygon"
            else [[geom["coordinates"]]] if t == "LineString" else [[ln] for ln in geom["coordinates"]] if t == "MultiLineString" else [])


def _lon_span(fcs):
    xs = [pt[0] for fc in fcs for f in fc["features"] for piece in _pieces(f["geometry"]) for part in piece for pt in part]
    return max(xs) - min(xs) if xs else 0.0


def wrap_near(fcs, lon0):
    """Moves each polygon or line lying wholly more than 180 degrees of longitude west of lon0 by +360, and each
    wholly more than 180 east by -360, so it sits beside the rest of the map, when that narrows the whole file's
    span (its quantization grid's): NZ's Chatham Islands at -176.6 beside a view centred on 171 spread the grid
    over 356 degrees, 8 times coarser than the other files', and Canada's carried Russia's Chukotka past 180
    (B1-2 review 2). The feature collections change in place; returns whether they did."""
    moved = json.loads(json.dumps(fcs))
    for fc in moved:
        for f in fc["features"]:
            for piece in _pieces(f["geometry"]):
                xs = [pt[0] for part in piece for pt in part]
                d = 360 if max(xs) < lon0 - 180 else -360 if min(xs) > lon0 + 180 else 0
                for part in piece if d else []:
                    for pt in part:
                        pt[0] += d
    if _lon_span(moved) >= _lon_span(fcs) - 1e-9:
        return False
    for fc, m in zip(fcs, moved):
        fc["features"] = m["features"]
    return True


def mapshaper(args, cwd):
    run = subprocess.run(["npx", "--yes", MAPSHAPER] + args, cwd=cwd, capture_output=True, text=True, timeout=600)
    if run.returncode != 0:
        sys.exit("mapshaper %s failed (exit %d):\n%s" % (" ".join(args), run.returncode, (run.stderr or run.stdout)[-3000:]))
    return run.stderr


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def build_mid():
    """public/geo/world-50m.json from the 50m map units and lakes."""
    units = json.load(open(ne_file(MID["units"]), encoding="utf-8"))
    lakes = json.load(open(ne_file(MID["lakes"]), encoding="utf-8"))
    names = unit_names(units["features"])
    with tempfile.TemporaryDirectory() as d:
        write_json(os.path.join(d, "units.geojson"), {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"iso": code_of(f["properties"]), "name": names[code_of(f["properties"])]}, "geometry": f["geometry"]}
            for f in units["features"]]})
        write_json(os.path.join(d, "lakes.geojson"), {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {}, "geometry": f["geometry"]}
            for f in lakes["features"] if f["properties"].get("min_zoom") is not None and f["properties"]["min_zoom"] <= MID["lake_zoom"]]})
        simplify = ["-simplify", "interval=%d" % MID["interval"], "keep-shapes"]
        # pass 1, on the sphere (every longitude within +-180): dissolve, simplify
        mapshaper(["-i", "units.geojson", "-dissolve", "iso", "copy-fields=name"] + simplify + ["-o", "units1.geojson", "format=geojson"], d)
        mapshaper(["-i", "lakes.geojson"] + simplify + ["-o", "lakes1.geojson", "format=geojson"], d)
        u1 = json.load(open(os.path.join(d, "units1.geojson"), encoding="utf-8"))
        for f in u1["features"]:
            if f["properties"]["iso"] in SHIFT:
                shift_antimeridian(f)
        write_json(os.path.join(d, "units2.geojson"), u1)
        # pass 2, planar now (past 180): merge RU's and FJ's pieces, nothing simplified or filled
        mapshaper(["-i", "units2.geojson", "lakes1.geojson", "combine-files", "-snap",
                   "-dissolve", "iso", "copy-fields=name", "gap-width=0", "target=units2",
                   "-rename-layers", "units,lakes", "target=*",
                   "-o", "world.json", "format=topojson", "quantization=%d" % MID["quantization"], "target=*"], d)
        topo = json.load(open(os.path.join(d, "world.json"), encoding="utf-8"))
    geoms = topo["objects"]["units"]["geometries"]
    for g in geoms:
        p = g.pop("properties", {})
        g["id"] = p["iso"]
        g["properties"] = {"name": p["name"]}
    geoms.sort(key=lambda g: g["id"])
    for g in topo["objects"]["lakes"]["geometries"]:
        g.pop("properties", None)
    out = os.path.join(ROOT, MID_OUT)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_json(out, topo)
    print("wrote %s: %d units, %d lakes, %d bytes, %d gzipped" % (MID_OUT, len(geoms), len(topo["objects"]["lakes"]["geometries"]),
          os.path.getsize(out), len(gzip.compress(open(out, "rb").read(), 9))))


def ortho_inv(lon0, lat0, x, y):
    """The inverse of ortho() for a point of the unit disc (x right, y down): (lon, lat); the rim maps to the
    horizon. Longitudes come out unwrapped round lon0."""
    yy = -y
    rho = math.hypot(x, yy)
    if rho < 1e-12:
        return lon0, lat0
    c = math.asin(min(1.0, rho))
    sc, cc, p0 = math.sin(c), math.cos(c), lat0 * D2R
    lat = math.asin(max(-1.0, min(1.0, cc * math.sin(p0) + yy * sc * math.cos(p0) / rho)))
    return lon0 + math.atan2(x * sc, rho * math.cos(p0) * cc - yy * math.sin(p0) * sc) * R2D, lat * R2D


def _rect_union(rects):
    """The outline of a union of axis-aligned rectangles (x0, x1, y0, y1) that all hold one point (so it is
    one ring without holes): grid cells, then their outer edges chained, collinear vertices dropped."""
    xs = sorted({r[0] for r in rects} | {r[1] for r in rects})
    ys = sorted({r[2] for r in rects} | {r[3] for r in rects})
    cov = {(i, j) for i in range(len(xs) - 1) for j in range(len(ys) - 1)
           if any(r[0] <= xs[i] and xs[i + 1] <= r[1] and r[2] <= ys[j] and ys[j + 1] <= r[3] for r in rects)}
    nxt = {}
    for i, j in cov:
        for side, a, b in (((i, j - 1), (i, j), (i + 1, j)), ((i + 1, j), (i + 1, j), (i + 1, j + 1)),
                           ((i, j + 1), (i + 1, j + 1), (i, j + 1)), ((i - 1, j), (i, j + 1), (i, j))):
            if side not in cov:
                if a in nxt:
                    raise ValueError("the boxes' union touches itself at a corner")
                nxt[a] = b
    start = min(nxt)
    ring, v = [start], nxt[start]
    while v != start:
        ring.append(v)
        v = nxt[v]
    if len(ring) != len(nxt):
        raise ValueError("the boxes' union is not one ring")
    pts = [(xs[i], ys[j]) for i, j in ring]
    keep = [p for k, p in enumerate(pts) if not (pts[k - 1][0] == p[0] == pts[(k + 1) % len(pts)][0]
                                                  or pts[k - 1][1] == p[1] == pts[(k + 1) % len(pts)][1])]
    return keep


def _clip_half(poly, inside, cross):
    """Sutherland-Hodgman: poly (open ring of (x, y)) cut by one half-plane."""
    out = []
    for k in range(len(poly)):
        cur, prev = poly[k], poly[k - 1]
        if inside(cur):
            if not inside(prev):
                out.append(cross(prev, cur))
            out.append(cur)
        elif inside(prev):
            out.append(cross(prev, cur))
    return out


def _ring_area(ring):
    return sum(ring[k - 1][0] * ring[k][1] - ring[k][0] * ring[k - 1][1] for k in range(len(ring))) / 2


def clip_rings(views):
    """The guide file's clip region: the union of its fit_view boxes (every BOX_SHAPES view shares one centre),
    each grown by 10% of its width and height on every side, cut to the visible disc, densified (vertices at most
    0.004 Earth radii apart, about 25 km), taken back to lon/lat with its longitudes unwrapped (so it may run past
    180) and closed over a pole it holds. Returns that ring and its copies 360 degrees west and east (each an
    open ring of [lon, lat], clockwise in lon/lat): mapshaper's -clip is planar in lon/lat, so the copies catch
    the land across 180 (Tonga's -175 beside Fiji, Alaska beside Chukotka) while RU's and FJ's pieces, shifted
    past 180 first, meet the ring itself. The cut never runs along 180 (the earlier two-halves cut did, and Fiji's
    pieces, cut there by Natural Earth too, would not merge)."""
    lon0, lat0 = views[0][0]["lon"], views[0][0]["lat"]
    p = GUIDE["clip_pad"]
    rects = [((-p * w - v["cx"]) / v["r"], ((1 + p) * w - v["cx"]) / v["r"], (-p * h - v["cy"]) / v["r"], ((1 + p) * h - v["cy"]) / v["r"])
             for v, w, h in views]
    plane = _rect_union(rects)
    if any(x * x + y * y > 1 for x, y in plane):
        disc = [(math.cos(2 * math.pi * k / 720), math.sin(2 * math.pi * k / 720)) for k in range(720)]
        for k in range(720):
            (ax, ay), (bx, by) = disc[k - 1], disc[k]
            nx, ny = by - ay, ax - bx          # the disc polygon runs counter-clockwise in (x, y): inside is to the left
            side = lambda q, ax=ax, ay=ay, nx=nx, ny=ny: (q[0] - ax) * nx + (q[1] - ay) * ny <= 0

            def cross(a, b, ax=ax, ay=ay, nx=nx, ny=ny):
                da, db = (a[0] - ax) * nx + (a[1] - ay) * ny, (b[0] - ax) * nx + (b[1] - ay) * ny
                t = da / (da - db)
                return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            plane = _clip_half(plane, side, cross)
    dense = []
    for k in range(len(plane)):
        (ax, ay), (bx, by) = plane[k], plane[(k + 1) % len(plane)]
        n = max(1, int(math.ceil(math.hypot(bx - ax, by - ay) / GUIDE["densify"])))
        dense += [(ax + (bx - ax) * i / n, ay + (by - ay) * i / n) for i in range(n)]
    ll = [list(ortho_inv(lon0, lat0, x, y)) for x, y in dense]
    ll[0][0] = lon0 + _wrap(ll[0][0] - lon0)
    for k in range(1, len(ll)):
        ll[k][0] = ll[k - 1][0] + _wrap(ll[k][0] - ll[k - 1][0])
    turn = (ll[-1][0] - ll[0][0]) + _wrap(ll[0][0] - ll[-1][0])   # the ring's whole turn in longitude: 0, or +-360 round a pole
    if abs(turn) > 180:                                   # the ring goes round a pole: close it over that pole
        pole = None
        for plat in (90.0, -90.0):
            x, y, cosc = ortho(lon0, lat0, 0.0, plat)
            if cosc > 0 and _in_ring(x, y, plane):
                pole = plat
        if pole is None:
            raise ValueError("the clip region circles a pole it does not hold")
        end = ll[0][0] + turn
        ll += [[end, ll[0][1]], [end, pole], [ll[0][0], pole]]
    if _ring_area(ll) > 0:
        ll = ll[::-1]
    return [[[round(q[0] + shift, 6), round(q[1], 6)] for q in ll] for shift in (0.0, -360.0, 360.0)]


def _bbox_of(rings):
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    return (min(xs), min(ys), max(xs), max(ys))


def _meets(a, boxes):
    return any(a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3] for b in boxes)


def _geom_bbox(geom):
    pts = []
    walk = lambda c: None if not c else pts.append(c) if isinstance(c[0], (int, float)) else [walk(x) for x in c]
    walk(geom["coordinates"])
    return (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) if pts else None


def _gap_code(lon, lat):
    """The GAP_FILL code for a gap piece whose vertex mean is (lon, lat): the nearest pin within GAP_KM, else None."""
    best = None
    for code, (plon, plat) in GAP_FILL.items():
        d = math.acos(max(-1.0, min(1.0, _dot(_unit(lon, lat), _unit(plon, plat))))) * FIT["R_E"]
        if d <= GAP_KM and (best is None or d < best[0]):
            best = (d, code)
    return best and best[1]


def guide_sources(tmp):
    """The unsimplified 10m layers every guide file is cut from: (Units, lakes, rivers). Units: the US
    point-of-view countries keyed by code_of (its -99 units X-*, Aland in FI), with GB replaced by England,
    Scotland, Wales and Northern Ireland from the map units, clipped to the US-view GB so the pieces meet
    exactly; Svalbard (the map units' NSV) cut out of the US-view NO as SJ, as 'lo', 'mid' and the rest of
    the site have it (Jan Mayen stays NO, as in 'mid'); and the land the US-view file leaves in no country
    (the map units erased by every US-view unit, pieces over GAP_MIN_KM2) given its GAP_FILL code: Adjara
    to GE, the rest neutral X-* land (drawn as land, never highlighted). A piece no GAP_FILL pin claims,
    or a pin no piece meets, fails the build. Lakes and rivers: [(min_zoom, bbox, geometry)]."""
    countries = json.load(open(ne_file(GUIDE_NE["countries"]), encoding="utf-8"))["features"]
    mu = json.load(open(ne_file(GUIDE_NE["map_units"]), encoding="utf-8"))["features"]
    nations = [f for f in mu if code_of(f["properties"]) in GB_NATIONS.values()]
    if sorted(code_of(f["properties"]) for f in nations) != sorted(GB_NATIONS.values()):
        sys.exit("the 10m map units should hold the four home nations once each")
    sval = [f for f in mu if code_of(f["properties"]) == "SJ"]
    if len(sval) != 1:
        sys.exit("the 10m map units should hold Svalbard (SJ) once")
    write_json(os.path.join(tmp, "nations.geojson"), {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"iso": code_of(f["properties"])}, "geometry": f["geometry"]} for f in nations + sval]})
    write_json(os.path.join(tmp, "gb.geojson"), {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": f["geometry"]} for f in countries if code_of(f["properties"]) in ("GB", "NO")]})
    write_json(os.path.join(tmp, "no.geojson"), {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"iso": "NO"}, "geometry": f["geometry"]} for f in countries if code_of(f["properties"]) == "NO"]})
    write_json(os.path.join(tmp, "sj.geojson"), {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": f["geometry"]} for f in sval]})
    write_json(os.path.join(tmp, "mu.geojson"), {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"src": code_of(f["properties"])}, "geometry": f["geometry"]} for f in mu]})
    write_json(os.path.join(tmp, "usa.geojson"), {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": f["geometry"]} for f in countries]})
    # the four nations and Svalbard, each clipped to its US-view country; Norway without Svalbard
    mapshaper(["-i", "nations.geojson", "-clip", "gb.geojson", "-o", "nations_gb.geojson", "format=geojson"], tmp)
    mapshaper(["-i", "no.geojson", "-erase", "sj.geojson", "-o", "no_main.geojson", "format=geojson"], tmp)
    # the land the US-view file leaves in no country, one piece a feature, with its area in km2
    mapshaper(["-i", "mu.geojson", "-erase", "usa.geojson", "-explode", "-each", "km2 = this.area / 1e6",
               "-filter", "km2 > %g" % GAP_MIN_KM2, "-o", "gaps.geojson", "format=geojson"], tmp)
    polys = {}
    for f in countries:
        code = code_of(f["properties"])
        if code not in ("GB", "NO"):
            polys.setdefault(code, []).extend(_polygons(f["geometry"]))
    for name in ("nations_gb", "no_main"):
        for f in json.load(open(os.path.join(tmp, name + ".geojson"), encoding="utf-8"))["features"]:
            polys.setdefault(f["properties"]["iso"], []).extend(_polygons(f["geometry"]))
    gaps = _fc(os.path.join(tmp, "gaps.geojson"))
    used, lost = set(), []
    for f in (gaps["features"] if gaps else []):
        pts = [pt for poly in _polygons(f["geometry"]) for pt in poly[0]]
        lon, lat = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        code = _gap_code(lon, lat)
        if not code:
            lost.append((f["properties"].get("src"), round(lon, 2), round(lat, 2), round(f["properties"]["km2"], 1)))
            continue
        used.add(code)
        polys.setdefault(code, []).extend(_polygons(f["geometry"]))
    if lost or used != set(GAP_FILL):
        sys.exit("land in no US-view country: pieces no GAP_FILL pin claims %s; pins that met no piece %s"
                 % (lost, sorted(set(GAP_FILL) - used)))
    water = {}
    for kind in ("lakes", "rivers"):
        feats = json.load(open(ne_file(GUIDE_NE[kind]), encoding="utf-8"))["features"]
        water[kind] = [(f["properties"]["min_zoom"], _geom_bbox(f["geometry"]), f["geometry"])   # (10m's empty Loire line left out)
                       for f in feats if f.get("geometry") and f["properties"].get("min_zoom") is not None and _geom_bbox(f["geometry"])]
    return Units(polys), water["lakes"], water["rivers"]


def _edge_km(lon, lat, a, b):
    """km from (lon, lat) to the segment a-b, on a local equirectangular plane (fine for a few km)."""
    k = math.cos(lat * D2R)
    ax, ay, bx, by = (a[0] - lon) * k, a[1] - lat, (b[0] - lon) * k, b[1] - lat
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / L))
    return math.hypot(ax + t * dx, ay + t * dy) * 111.32


def protect_zones(units, spots, hl, km):
    """Squares (lon0, lat0, lon1, lat1) round the guide's spots that lie within km of a unit outside its hl (a
    border, or the coast across a strait): the units' outlines inside them are kept unsimplified, so a spot
    stays on the side of the border the 10m data puts it (Bosnia's Tara is 64 m from Montenegro, Brazil's
    Iguazu Falls 151 m from Argentina; a 7.9 km interval moved the border across it). Overlapping squares
    merge into their bounding square."""
    zones = []
    dlat = km / 111.32
    for s in spots:
        lon, lat = s["ll"][1], s["ll"][0]
        dlon = dlat / max(math.cos(lat * D2R), 0.05)
        near = False
        for code, ps in units.polys.items():
            if code in hl or near:
                continue
            for poly, bb in zip(ps, units.boxes[code]):
                if bb[0] - dlon <= lon <= bb[2] + dlon and bb[1] - dlat <= lat <= bb[3] + dlat:
                    ring = poly[0]
                    if any(_edge_km(lon, lat, ring[i - 1], ring[i]) <= km for i in range(1, len(ring))):
                        near = True
                        break
        if near:
            zones.append((lon - dlon, lat - dlat, lon + dlon, lat + dlat))
    return merge_boxes(zones)


def island_zones(units, spots, hl, ppd):
    """The bounding boxes (grown by 0.01 degree) of the guide's own polygons (its hl units') under
    GUIDE["island_px"] CSS px across at the 480 x 300 view (ppd px per degree) that hold a spot or whose box
    comes within GUIDE["island_near_px"] of one (an offshore spot on its islets: Los Roques): kept unsimplified
    like the border squares, so a spot's island (Easter Island, Fiji's Yasawa, Mozambique's long thin Bazaruto)
    is still drawn under its pin (keep-shapes guards one ring a country, and these vanished; B1-2 review
    pass 1)."""
    zones = []
    for s in spots:
        lon, lat = s["ll"][1], s["ll"][0]
        g = GUIDE["island_near_px"] / ppd
        gx = g / max(0.05, math.cos(lat * D2R))
        for code in hl:
            for poly, bb in zip(units.get(code), units.boxes.get(code, [])):
                if bb[0] - gx <= lon <= bb[2] + gx and bb[1] - g <= lat <= bb[3] + g:
                    if max((bb[2] - bb[0]) * math.cos(lat * D2R), bb[3] - bb[1]) * ppd < GUIDE["island_px"]:
                        zones.append((bb[0] - 0.01, bb[1] - 0.01, bb[2] + 0.01, bb[3] + 0.01))
    return merge_boxes(zones)


def merge_boxes(zones):
    """Boxes (lon0, lat0, lon1, lat1): overlapping ones merged into their bounding box, sorted."""
    zones = list(zones)
    merged = True
    while merged:
        merged = False
        for i in range(len(zones)):
            for j in range(i + 1, len(zones)):
                a, b = zones[i], zones[j]
                if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
                    zones[i] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                    del zones[j]
                    merged = True
                    break
            if merged:
                break
    return sorted(zones)


def guide_plan(key, units, spots):
    """Everything about one guide file but its geometry: core, hl, the views, clip rings, the intervals, zooms,
    the protected squares (GUIDE["protect"] neighbour intervals round a border spot) and the spots' small
    islands (island_zones). interval: the hl units' (half a CSS px at 480 x 300, 150 m at least); nb: every other
    unit's and the water's, GUIDE["nb_k"] times as coarse (one CSS px, 150 m at least: the neighbours, lakes and
    rivers are drawn in the land and sea colours, and they held most of the vertices; RU's file drew in 62 ms at
    4x against G4's 60, B1-2 review pass 1)."""
    core = core_of(key, units, spots)
    views = [(fit_view(core, spots, w, h), w, h) for w, h in BOX_SHAPES]
    ref = views[BOX_SHAPES.index(GUIDE["ref_shape"])][0]
    ppd = ref["r"] * math.pi / 180            # CSS px per degree at 480 x 300
    z = math.log2(ppd * 360 / 256)
    half_px = 111.32 / (ppd * GUIDE["dpr"])   # km
    interval = int(round(1000 * max(GUIDE["interval_floor_km"], half_px)))
    nb = int(round(1000 * max(GUIDE["interval_floor_km"], GUIDE["nb_k"] * half_px)))
    hl = hl_of(key, units, spots)
    return {"key": key, "core": core, "hl": hl, "views": views, "rings": clip_rings(views), "interval": interval, "nb": nb,
            "zones": protect_zones(units, spots, hl, GUIDE["protect"] * nb / 1000), "islands": island_zones(units, spots, hl, ppd),
            "river_zoom": min(z + GUIDE["zoom_slack"], GUIDE["river_zoom"]), "lake_zoom": min(z + GUIDE["zoom_slack"], GUIDE["lake_zoom"]),
            "spots": spots_hash(spots), "ppd": ppd}


def _fc(path):
    """A mapshaper GeoJSON output as a FeatureCollection (it writes a layer without attributes as a
    GeometryCollection), without null geometries; None if the file is missing."""
    if not os.path.isfile(path):
        return None
    fc = json.load(open(path, encoding="utf-8"))
    if fc.get("type") == "GeometryCollection":
        fc = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {}, "geometry": g} for g in fc["geometries"]]}
    fc["features"] = [f for f in fc.get("features", []) if f.get("geometry")]
    return fc


def topo_clean(topo):
    """Drops what quantization broke or emptied: geometries with no shape (a unit or a lake the clip or the
    simplification removed), polygons whose outer ring no longer winds clockwise in lon/lat (a tiny lake
    collapsed to a line reads as the whole sphere to d3: geoArea 4 pi), holes that no longer wind the other way;
    then the arcs no geometry uses, renumbered. Returns the number of shapes dropped."""
    tr = topo.get("transform")
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for q in arc:
            if tr:
                x, y = x + q[0], y + q[1]
            else:
                x, y = q[0], q[1]
            pts.append((x, y))
        arcs.append(pts)

    def ring_pts(ring):
        out = []
        for i in ring:
            pts = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += pts if not out else pts[1:]
        return out

    def area(ring):
        pts = ring_pts(ring)
        return sum(pts[k - 1][0] * pts[k][1] - pts[k][0] * pts[k - 1][1] for k in range(len(pts)))

    dropped = 0
    for obj in topo["objects"].values():
        keep = []
        for g in obj.get("geometries", []):
            t = g.get("type")
            if t in ("Polygon", "MultiPolygon"):
                polys = [g["arcs"]] if t == "Polygon" else g["arcs"]
                good = []
                for poly in polys:
                    if not poly or area(poly[0]) >= 0:
                        dropped += 1
                        continue
                    holes = [h for h in poly[1:] if area(h) > 0]
                    dropped += len(poly) - 1 - len(holes)
                    good.append([poly[0]] + holes)
                if not good:
                    continue
                g["type"], g["arcs"] = ("Polygon", good[0]) if len(good) == 1 else ("MultiPolygon", good)
            elif not t:
                dropped += 1
                continue
            keep.append(g)
        obj["geometries"] = keep
    used = sorted({i if i >= 0 else ~i for obj in topo["objects"].values() for g in obj["geometries"]
                   for i in _arc_ids(g)})
    renum = {old: new for new, old in enumerate(used)}
    topo["arcs"] = [topo["arcs"][i] for i in used]
    for obj in topo["objects"].values():
        for g in obj["geometries"]:
            g["arcs"] = _map_arcs(g["arcs"], lambda i: renum[i] if i >= 0 else ~renum[~i])
    return dropped


def _arc_ids(g):
    out = []
    walk = lambda a: out.append(a) if isinstance(a, int) else [walk(x) for x in a]
    walk(g.get("arcs", []))
    return out


def _map_arcs(a, f):
    return f(a) if isinstance(a, int) else [_map_arcs(x, f) for x in a]


def build_guide(key, plan, units, lakes, rivers, tmp):
    """Writes public/geo/g/<key>.json from its plan. Pass 1, on the sphere (longitudes within +-180): the 10m
    units meeting the clip region, dissolved by code and simplified (keep-shapes, the interval in metres; inside
    the protected squares the outline stays as it is: mapshaper's variable interval, 1 m there, an arc taking the
    smaller of its two sides'), then dissolved again; the lakes and rivers alike. Then RU's and FJ's pieces west
    of 0 move past 180 (shift_antimeridian), and pass 2 (planar) merges them, clips everything to the region and
    writes TopoJSON (quantization 10000); topo_clean drops what quantization broke; "wg" goes on top."""
    d = os.path.join(tmp, key)
    os.makedirs(os.path.join(d, "p1"), exist_ok=True)
    boxes = [_bbox_of([r]) for r in plan["rings"]]
    write_json(os.path.join(d, "clip.geojson"), {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {},
               "geometry": {"type": "MultiPolygon", "coordinates": [[r + [r[0]]] for r in plan["rings"]]}}]})
    feats = [{"type": "Feature", "properties": {"iso": code}, "geometry": {"type": "MultiPolygon", "coordinates": ps}}
             for code in sorted(units.polys) for ps in [[p for p, b in zip(units.polys[code], units.boxes[code]) if _meets(b, boxes)]] if ps]
    if not feats:
        sys.exit("%s: no land meets the clip region" % key)
    write_json(os.path.join(d, "units.geojson"), {"type": "FeatureCollection", "features": feats})
    simplify = ["-simplify", "interval=%d" % plan["nb"], "keep-shapes"]
    zones, band = list(plan["zones"]), None
    if any(abs(abs(pt[0]) - 180) < SEAM_SNAP for f in feats if f["properties"]["iso"] in SHIFT
           for poly in f["geometry"]["coordinates"] for pt in poly[0]):
        # RU's or FJ's pieces meet at 180 here: keep them whole (keep-shapes guards a feature, not each of its
        # parts, and Fiji's slivers by 180 vanished, leaving their partners an edge along it), so they merge
        if any(z[2] > 179.8 or z[0] < -179.8 for z in zones):
            sys.exit("%s: a border spot's square reaches the antimeridian band" % key)
        band = [(-180.5, -90.0, -180 + GUIDE["seam_band"], 90.0), (180 - GUIDE["seam_band"], -90.0, 180.5, 90.0)]
    # a spot's small island inside the band is kept whole by the band already
    zones = merge_boxes(zones + [z for z in plan["islands"] if not band or -179.8 <= z[0] and z[2] <= 179.8]) + (band or [])
    # the hl units at plan["interval"], every other unit at plan["nb"] (a border between the two takes the finer:
    # mapshaper's variable interval gives an arc the smaller of its two sides'), the protected squares at 1 m
    hl_js = "h = %s.indexOf(iso) >= 0 ? 1 : 0" % json.dumps(plan["hl"])
    iv = "h == 1 ? %d : %d" % (plan["interval"], plan["nb"])
    if zones:
        write_json(os.path.join(d, "zones.geojson"), {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {},
                   "geometry": {"type": "Polygon", "coordinates": [[[z[0], z[1]], [z[0], z[3]], [z[2], z[3]], [z[2], z[1]], [z[0], z[1]]]]}}
                   for z in zones]})
        mapshaper(["-i", "units.geojson", "-dissolve", "iso", "-each", hl_js,
                   "-clip", "zones.geojson", "+", "name=uz", "target=units",
                   "-erase", "zones.geojson", "target=units",
                   "-each", "z=0", "target=units", "-each", "z=1", "target=uz",
                   "-merge-layers", "target=units,uz", "force", "name=units",
                   "-simplify", "variable", "interval=z == 1 ? 1 : (%s)" % iv, "keep-shapes", "target=units",
                   "-dissolve", "iso", "target=units",
                   "-o", "p1/units.geojson", "format=geojson", "target=units"], d)
    else:
        mapshaper(["-i", "units.geojson", "-dissolve", "iso", "-each", hl_js, "-simplify", "variable", "interval=" + iv, "keep-shapes",
                   "-dissolve", "iso", "-o", "p1/units.geojson", "format=geojson"], d)
    water = {"lakes": [g for z, b, g in lakes if z <= plan["lake_zoom"] and _meets(b, boxes)],
             "rivers": [g for z, b, g in rivers if z <= plan["river_zoom"] and _meets(b, boxes)]}
    wnames = [n for n in ("lakes", "rivers") if water[n]]
    for n in wnames:
        write_json(os.path.join(d, n + ".geojson"), {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {}, "geometry": g} for g in water[n]]})
    if wnames:
        mapshaper(["-i"] + [n + ".geojson" for n in wnames] + ["combine-files"] + simplify + ["target=" + ",".join(wnames),
                  "-o", "p1/", "format=geojson", "extension=geojson", "target=" + ",".join(wnames)], d)
    got = {n: _fc(os.path.join(d, "p1", n + ".geojson")) for n in ("units", "lakes", "rivers")}
    got = {n: fc for n, fc in got.items() if fc and fc["features"]}
    shifted = False
    for f in got["units"]["features"]:
        if f["properties"]["iso"] in SHIFT:
            ps = _polygons(f["geometry"])
            if any(max(pt[0] for ring in poly for pt in ring) <= 0 for poly in ps) and any(max(pt[0] for pt in poly[0]) > 0 for poly in ps):
                shift_antimeridian(f)
                shifted = True
    # pieces more than 180 degrees from the view's centre wrap round to it, when that narrows the file (wrap_near;
    # RU's and FJ's pieces were readied to merge across 180 above and move together)
    lon0 = plan["views"][BOX_SHAPES.index(GUIDE["ref_shape"])][0]["lon"]
    wrap_near([got[n] for n in ("units", "lakes", "rivers") if n in got], lon0)
    names2 = [n for n in ("units", "lakes", "rivers") if n in got]
    for n in names2:
        write_json(os.path.join(d, n + "2.geojson"), got[n])
    tgt2 = "target=" + ",".join(n + "2" for n in names2)
    merge = ["-snap", "-dissolve", "iso", "gap-width=0", "target=units2"] if shifted else []
    mapshaper(["-i"] + [n + "2.geojson" for n in names2] + ["combine-files"] + merge +
              ["-clip", "clip.geojson", tgt2, "-rename-layers", ",".join(names2), tgt2,
               "-o", "g.json", "format=topojson", "quantization=%d" % GUIDE["quantization"], "target=" + ",".join(names2)], d)
    topo = json.load(open(os.path.join(d, "g.json"), encoding="utf-8"))
    objs = {}
    for n in ("units", "lakes", "rivers"):
        o = topo["objects"].get(n) or {"type": "GeometryCollection", "geometries": []}
        for g in o.get("geometries", []):
            p = g.pop("properties", None) or {}
            g.pop("id", None)
            if n == "units":
                g["id"] = p.get("iso")
        objs[n] = o
    topo["objects"] = objs
    dropped = topo_clean(topo)
    objs["units"]["geometries"] = [{"id": g["id"], **{k: v for k, v in g.items() if k != "id"}}
                                   for g in sorted(objs["units"]["geometries"], key=lambda g: g["id"])]
    topo.pop("bbox", None)
    topo["wg"] = {"key": key, "hl": plan["hl"], "spots": plan["spots"], "core": plan["core"]}
    out = os.path.join(GUIDE_DIR, key + ".json")
    write_json(out, topo)
    return {"key": key, "bytes": os.path.getsize(out), "gz": len(gzip.compress(open(out, "rb").read(), 9)), "shifted": shifted,
            "interval": plan["interval"], "nb": plan["nb"], "zones": len(zones), "dropped": dropped, "units": len(objs["units"]["geometries"]),
            "lakes": len(objs["lakes"]["geometries"]), "rivers": len(objs["rivers"]["geometries"])}


def build_guides(only=None, jobs=6):
    """public/geo/g/<KEY>.json for every key of public/stay-coords.json (or only these), then checks that the
    spots outside their guide's hl in the unsimplified data are all in BORDER_OK. Keys no longer in
    stay-coords.json lose their file."""
    from concurrent.futures import ThreadPoolExecutor
    stay = json.load(open(STAY, encoding="utf-8"))
    keys = sorted(stay) if not only else sorted(only)
    unknown = [k for k in keys if k not in stay]
    if unknown:
        sys.exit("not stay guides: %s" % ", ".join(unknown))
    os.makedirs(GUIDE_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        units, lakes, rivers = guide_sources(tmp)
        over = sorted(o for k in sorted(stay) for o in outside_hl(k, units, stay[k], hl_of(k, units, stay[k])))
        # a new spot over a border fails; one no longer there (the monthly avoid-zone run took the spot out) is a
        # note to delete it from BORDER_OK, not a data error (B1-2 review 2)
        if set(over) - BORDER_OK:
            sys.exit("stay spots inside a unit outside their guide's hl (unsimplified 10m data), not in BORDER_OK: %s"
                     % sorted(set(over) - BORDER_OK))
        if BORDER_OK - set(over):
            print("note: BORDER_OK entries no longer over a border (delete them from build_geo.BORDER_OK): %s" % sorted(BORDER_OK - set(over)))
        plans = {k: guide_plan(k, units, stay[k]) for k in keys}
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            rows = list(ex.map(lambda k: build_guide(k, plans[k], units, lakes, rivers, tmp), keys))
        # every spot sits in the same units outside its hl as in the unsimplified data (the protected squares)
        facts = guide_facts(keys)
        moved = [(k, s["n"], sorted(c for c in units.holding(s["ll"][1], s["ll"][0]) if c not in plans[k]["hl"]),
                  [c for c in facts[k]["inside"][s["n"]] if c not in plans[k]["hl"]])
                 for k in keys for s in stay[k]]
        moved = [m for m in moved if m[2] != m[3]]
        if moved:
            sys.exit("spots that simplification moved across a border (key, spot, 10m, file): %s" % moved)
    if not only:
        for f in os.listdir(GUIDE_DIR):
            if f.endswith(".json") and f[:-5] not in stay:
                os.remove(os.path.join(GUIDE_DIR, f))
    gz = sorted(r["gz"] for r in rows)
    print("wrote %d guide files under public/geo/g: %d bytes, %d gzipped; gzipped max %d (%s), median %d; shifted %s" % (
        len(rows), sum(r["bytes"] for r in rows), sum(gz), gz[-1], max(rows, key=lambda r: r["gz"])["key"], gz[len(gz) // 2],
        [r["key"] for r in rows if r["shifted"]]))
    return rows


def geo_files():
    """Every committed output under public/geo, repo-relative, sorted."""
    out = []
    for base, _, files in os.walk(GEO_DIR):
        out += [rel(os.path.join(base, f)) for f in files if f.endswith(".json")]
    return sorted(out)


def manifest_hash(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def write_manifest(files):
    """Writes scripts/geo/manifest.json for these repo-relative files (their
    sha256) and app.js's GEO_DATA_V (the first 8 hex of the manifest hash);
    returns the hash. Rebuild app.min.js afterwards."""
    shas = {f: sha256_file(os.path.join(ROOT, f)) for f in sorted(files)}
    h = manifest_hash(shas)
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump({"ne": NE_VERSION, "mapshaper": MAPSHAPER.split("@")[1], "files": shas, "hash": h}, f, indent=1, sort_keys=True)
        f.write("\n")
    with open(APP_JS, encoding="utf-8") as f:
        app = f.read()
    if len(GEO_DATA_RE.findall(app)) != 1:
        sys.exit("public/app.js must hold exactly one const GEO_DATA_V line")
    new = GEO_DATA_RE.sub('const GEO_DATA_V = "%s";' % h[:8], app)
    if new != app:
        with open(APP_JS, "w", encoding="utf-8") as f:
            f.write(new)
    print("manifest: %d files, hash %s; GEO_DATA_V=%s (rebuild app.min.js)" % (len(shas), h, h[:8]))
    return h


NODE_CHECK = r"""
const fs = require("fs"), vm = require("vm");
const [vendor, ...files] = process.argv.slice(1);
vm.runInThisContext(fs.readFileSync(vendor, "utf8"));
const out = {};
const pts = (g) => { let n = 0; const walk = (c) => { if (typeof c[0] === "number") n++; else c.forEach(walk); }; if (g) walk(g.coordinates); return n; };
const on180 = (p) => Math.abs(Math.abs(p[0]) - 180) < 0.01;
for (const file of files) {
  const topo = JSON.parse(fs.readFileSync(file, "utf8")), o = { maxArea: 0, worst: null, codes: [], lakes: 0, seam: 0, ruEast: null, seamEdges: {} };
  for (const [name, obj] of Object.entries(topo.objects)) {
    for (const f of d3g.feature(topo, obj).features) {
      const a = d3g.geoArea(f);
      if (a > o.maxArea) { o.maxArea = a; o.worst = name + ":" + (f.id || "?"); }
      if (name === "units") {
        o.codes.push(f.id);
        if (f.id === "RU" || f.id === "FJ") {
          // an unmerged seam: two rings of the unit both running along 180 over the same latitudes
          let east = -1e9, spans = [];
          (f.geometry.type === "Polygon" ? [f.geometry.coordinates] : f.geometry.coordinates).forEach((poly) => poly.forEach((ring) => {
            const k = spans.length;
            for (let i = 1; i < ring.length; i++) {
              east = Math.max(east, ring[i][0]);
              if (on180(ring[i - 1]) && on180(ring[i])) spans.push([k, Math.min(ring[i - 1][1], ring[i][1]), Math.max(ring[i - 1][1], ring[i][1])]);
            }
            spans.slice(k).forEach((s) => { s[0] = k; });
          }));
          let shared = 0;
          for (const a of spans) for (const b of spans) if (a[0] < b[0] && Math.min(a[2], b[2]) - Math.max(a[1], b[1]) > 1e-6) shared++;
          o.seamEdges[f.id] = shared;
          if (f.id === "RU") o.ruEast = east;
        }
      }
    }
    if (name === "lakes") o.lakes = obj.geometries.length;
  }
  if (topo.objects.units) for (const line of d3g.mesh(topo, topo.objects.units, (a, b) => a !== b).coordinates)
    for (let i = 1; i < line.length; i++) if (on180(line[i - 1]) && on180(line[i])) o.seam++;
  out[file] = o;
}
process.stdout.write(JSON.stringify(out));
"""


NODE_GUIDES = r"""
const fs = require("fs"), vm = require("vm");
const [vendor, stayPath, dir, ...keys] = process.argv.slice(1);
vm.runInThisContext(fs.readFileSync(vendor, "utf8"));
const stay = JSON.parse(fs.readFileSync(stayPath, "utf8")), out = {};
const pts = (g) => { let n = 0; const walk = (c) => { if (typeof c[0] === "number") n++; else c.forEach(walk); }; if (g) walk(g.coordinates); return n; };
const on180 = (p) => Math.abs(Math.abs(p[0]) - 180) < 0.01;
for (const k of keys) {
  const topo = JSON.parse(fs.readFileSync(dir + "/" + k + ".json", "utf8")), o = { maxArea: 0, worst: null, seam: 0, units: [], pts: {}, inside: {} };
  const units = d3g.feature(topo, topo.objects.units).features, lakes = d3g.feature(topo, topo.objects.lakes).features;
  for (const f of units.concat(lakes)) { const a = d3g.geoArea(f); if (a > o.maxArea) { o.maxArea = a; o.worst = (f.id || "lake"); } }
  // a seam is land on both sides of 180: edges along it from two rings over the same latitudes (RU's or FJ's
  // pieces unmerged), or a border between two units along it; a coast or the clip edge near 180 is one-sided
  const E = [];
  units.forEach((u) => { const g = u.geometry; (g.type === "Polygon" ? [g.coordinates] : g.coordinates).forEach((poly, pi) => poly.forEach((ring, ri) => {
    for (let i = 1; i < ring.length; i++) if (on180(ring[i - 1]) && on180(ring[i]) && ring[i - 1][1] !== ring[i][1])
      E.push([u.id + ":" + pi + ":" + ri, Math.min(ring[i - 1][1], ring[i][1]), Math.max(ring[i - 1][1], ring[i][1])]); })); });
  for (let i = 0; i < E.length; i++) for (let j = i + 1; j < E.length; j++)
    if (E[i][0] !== E[j][0] && Math.min(E[i][2], E[j][2]) - Math.max(E[i][1], E[j][1]) > 1e-6) o.seam++;
  for (const line of d3g.mesh(topo, topo.objects.units, (a, b) => a !== b).coordinates)
    for (let i = 1; i < line.length; i++) if (on180(line[i - 1]) && on180(line[i])) o.seam++;
  o.units = units.map((u) => u.id);
  for (const u of units) o.pts[u.id] = pts(u.geometry);
  for (const s of stay[k]) o.inside[s.n] = units.filter((u) => d3g.geoContains(u, [s.ll[1], s.ll[0]])).map((u) => u.id).sort();
  out[k] = o;
}
process.stdout.write(JSON.stringify(out));
"""


def guide_facts(keys):
    """{key: facts} for the committed guide files, from node on the vendored d3g (see NODE_GUIDES)."""
    run = subprocess.run(["node", "-e", NODE_GUIDES, VENDOR, STAY, GUIDE_DIR] + sorted(keys), capture_output=True, text=True, timeout=600)
    if run.returncode != 0:
        sys.exit("node guide check failed:\n" + run.stderr[-3000:])
    return json.loads(run.stdout)


def verify_guides(files):
    """The guide checks of --verify (no network), as problems: a file per key of stay-coords.json and no other,
    all in the manifest; each holds its own unit (the GB guide the four nations, no GB unit anywhere), hl, its
    spots' hash and core; every unit and lake winds the right way; no seam on 180; every spot 18 px inside each
    BOX_SHAPES view of its core (so inside the region the file was clipped to: those views plus 10%), none at the
    floor; no spot inside a unit outside its hl but BORDER_OK's; G7 sizes."""
    bad = []
    stay = json.load(open(STAY, encoding="utf-8"))
    have = sorted(f[:-5] for f in os.listdir(GUIDE_DIR) if f.endswith(".json")) if os.path.isdir(GUIDE_DIR) else []
    if have != sorted(stay):
        return ["public/geo/g holds %d files, stay-coords.json %d guides (missing %s, extra %s)" % (
            len(have), len(stay), sorted(set(stay) - set(have))[:8], sorted(set(have) - set(stay))[:8])]
    missing = [k for k in stay if "public/geo/g/%s.json" % k not in files]
    if missing:
        bad.append("guide files not in the manifest: %s" % missing[:8])
    facts = guide_facts(stay)
    gz = []
    for k in sorted(stay):
        path = os.path.join(GUIDE_DIR, k + ".json")
        raw = open(path, "rb").read()
        gz.append(len(gzip.compress(raw, 9)))
        topo, f = json.loads(raw), facts[k]
        wg = topo.get("wg") or {}
        if wg.get("key") != k or wg.get("spots") != spots_hash(stay[k]):
            bad.append("%s: wg.key/spots %s/%s (stay-coords.json changed? run --guides)" % (k, wg.get("key"), wg.get("spots")))
        hl = wg.get("hl") or []
        own = _own(k)
        if not set(own) <= set(f["units"]) or "GB" in f["units"] or not set(own) <= set(hl) or not set(hl) <= set(f["units"]):
            bad.append("%s: own units %s, hl %s, units in the file %s" % (k, own, hl, f["units"][:12]))
        if not (0 < len(wg.get("core") or []) <= GUIDE["core_max"]):
            bad.append("%s: core of %d points" % (k, len(wg.get("core") or [])))
        if not f["maxArea"] < 2 * math.pi:
            bad.append("%s: %s winds the wrong way (geoArea %.3f)" % (k, f["worst"], f["maxArea"]))
        if f["seam"]:
            bad.append("%s: %d seam segments on 180 (RU's or FJ's pieces unmerged)" % (k, f["seam"]))
        for s in stay[k]:
            if any(c not in hl for c in f["inside"][s["n"]]) and (k, s["n"]) not in BORDER_OK:
                bad.append("%s: %s falls inside %s, outside the guide's hl %s" % (k, s["n"], f["inside"][s["n"]], hl))
        for w, h in BOX_SHAPES:
            v = fit_view(wg.get("core") or [], stay[k], w, h)
            if v["r"] <= FIT["floor"] * min(w, h) + 1e-9:
                bad.append("%s: %dx%d fits at the whole-Earth floor" % (k, w, h))
            for s in stay[k]:
                x, y, cosc = ortho(v["lon"], v["lat"], s["ll"][1], s["ll"][0])
                X, Y = v["cx"] + v["r"] * x, v["cy"] + v["r"] * y
                if cosc <= 0 or not (FIT["pad"] - 1e-6 <= X <= w - FIT["pad"] + 1e-6 and FIT["pad"] - 1e-6 <= Y <= h - FIT["pad"] + 1e-6):
                    bad.append("%s: %s at %.1f, %.1f in %dx%d (18 px inside?)" % (k, s["n"], X, Y, w, h))
    gz.sort()
    if gz[-1] > GUIDE["gzip_max"] or gz[len(gz) // 2] > GUIDE["gzip_median"]:
        bad.append("guide files: gzipped max %d (G7 %d), median %d (G7 %d)" % (gz[-1], GUIDE["gzip_max"], gz[len(gz) // 2], GUIDE["gzip_median"]))
    return bad


def node_facts(paths):
    run = subprocess.run(["node", "-e", NODE_CHECK, VENDOR] + paths, capture_output=True, text=True, timeout=300)
    if run.returncode != 0:
        sys.exit("node check failed:\n" + run.stderr[-3000:])
    return json.loads(run.stdout)


def verify():
    """Returns the list of problems (empty: all good)."""
    bad = []
    try:
        man = json.load(open(MANIFEST, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return ["no readable scripts/geo/manifest.json (%s)" % e]
    files = man.get("files", {})
    if sorted(files) != geo_files():
        bad.append("the manifest lists %s, public/geo holds %s" % (sorted(files), geo_files()))
    for f, want in sorted(files.items()):
        p = os.path.join(ROOT, f)
        if not os.path.isfile(p) or sha256_file(p) != want:
            bad.append("%s: sha256 differs from the manifest (run --manifest after a rebuild)" % f)
    if man.get("hash") != manifest_hash(files):
        bad.append("the manifest hash is not the hash of its files")
    m = re.search(r'const GEO_DATA_V = "([0-9a-f]{8})";', open(APP_JS, encoding="utf-8").read())
    if not m or m.group(1) != (man.get("hash") or "")[:8]:
        bad.append("app.js GEO_DATA_V %s is not the manifest hash's first 8 hex %s" % (m and m.group(1), (man.get("hash") or "")[:8]))
    if MID_OUT in files:
        p = os.path.join(ROOT, MID_OUT)
        facts = node_facts([p])[p]
        if not facts["maxArea"] < 2 * 3.141592653589793:
            bad.append("%s: %s winds the wrong way (geoArea %.3f >= 2 pi)" % (MID_OUT, facts["worst"], facts["maxArea"]))
        codes = set(facts["codes"])
        site = {f["properties"]["iso"] for f in json.load(open(WORLD, encoding="utf-8"))["features"]} - {"-99", "GB"}
        if not site <= codes or not set(GB_NATIONS.values()) <= codes or codes & {"GB", "-99", "AX"} or len(codes) != len(facts["codes"]):
            bad.append("%s: code parity (missing %s, unexpected %s, duplicates %d)" % (
                MID_OUT, sorted(site - codes), sorted(codes & {"GB", "-99", "AX"}), len(facts["codes"]) - len(codes)))
        if facts["seam"] or any(facts["seamEdges"].values()) or not (facts["ruEast"] or 0) > 180:
            bad.append("%s: antimeridian (%d mesh segments on |lon| = 180, unmerged RU/FJ seams %s, RU east %s)" % (
                MID_OUT, facts["seam"], facts["seamEdges"], facts["ruEast"]))
        if facts["lakes"] != MID["lakes_n"]:
            bad.append("%s: %d lakes, want %d (min_zoom <= %s)" % (MID_OUT, facts["lakes"], MID["lakes_n"], MID["lake_zoom"]))
        gz = len(gzip.compress(open(p, "rb").read(), 9))
        if gz > MID["gzip_max"]:
            bad.append("%s: %d bytes gzipped, G7 allows %d" % (MID_OUT, gz, MID["gzip_max"]))
    if any(f.startswith("public/geo/g/") for f in files) or os.path.isdir(GUIDE_DIR):
        bad += verify_guides(files)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mid", action="store_true", help="build public/geo/world-50m.json, then the manifest")
    ap.add_argument("--guides", nargs="*", metavar="KEY", help="build public/geo/g/<KEY>.json for every stay guide (or only these), then the manifest")
    ap.add_argument("--jobs", type=int, default=6, help="guide files built at once (default 6)")
    ap.add_argument("--manifest", action="store_true", help="rewrite the manifest and GEO_DATA_V from the committed files")
    ap.add_argument("--verify", action="store_true", help="check the committed files, exit 1 on any miss")
    a = ap.parse_args()
    if not (a.mid or a.guides is not None or a.manifest or a.verify):
        ap.error("give --mid, --guides, --manifest or --verify")
    if (a.mid or a.guides is not None) and not shutil.which("npx"):
        sys.exit("--mid and --guides need node/npx (mapshaper)")
    if a.mid:
        build_mid()
    if a.guides is not None:
        build_guides(a.guides, a.jobs)
    if a.mid or a.guides is not None or a.manifest:
        write_manifest(geo_files())
    if a.verify:
        bad = verify()
        for b in bad:
            print("  FAIL  " + b)
        print("verify: %s" % ("OK" if not bad else "%d problem(s)" % len(bad)))
        if bad:
            sys.exit(1)


if __name__ == "__main__":
    main()
