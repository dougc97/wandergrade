#!/usr/bin/env python3
"""Builds the vector globes' map files (B1, spec section 8.6) from Natural Earth
v5.1.2. Run by hand; the outputs under public/geo/ are committed, so Render
needs no Node and nothing here runs on the server.

    /usr/bin/python3 scripts/build_geo.py --mid       # public/geo/world-50m.json, then the manifest
    /usr/bin/python3 scripts/build_geo.py --manifest  # no network: manifest + app.js GEO_DATA_V from the committed files
    /usr/bin/python3 scripts/build_geo.py --verify    # no network: the checks below, exit 1 on any miss

After --mid or --manifest, rebuild app.min.js (scripts/build_min_js.py): both
rewrite GEO_DATA_V in public/app.js. Never hand-merge scripts/geo/manifest.json
or GEO_DATA_V: after a merge run --manifest, then --verify.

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

--verify (the section 8.6 step-6 checks for the layers the manifest lists),
with node on the vendored public/vendor/d3geo.js:
  * every feature of every layer winds so that d3g.geoArea < 2 pi;
  * code parity with public/world.geojson: every site code is present, -99
    became X-*, GB became GB-*, no AX;
  * no border-mesh segment with both ends on |lon| = 180, and no two rings of
    RU or FJ running along it over the same latitudes (their pieces merged);
  * 159 lakes; sizes within G7 (world-50m.json <= 120 KB gzip);
  * scripts/geo/manifest.json holds the sha256 of every file under public/geo
    and app.js's GEO_DATA_V is the first 8 hex of its hash.
"""
import argparse
import gzip
import hashlib
import json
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


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def ne_file(name):
    """The cached Natural Earth file, downloaded from the pinned tag if missing;
    either way it must match NE_SHA256."""
    path = os.path.join(CACHE, name + ".geojson")
    if not os.path.isfile(path):
        os.makedirs(CACHE, exist_ok=True)
        url = NE_URL.format(name=name)
        with urllib.request.urlopen(url, timeout=120) as r:
            data = r.read()
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
    got = sha256_file(path)
    if NE_SHA256.get(name) != got:
        sys.exit("%s: sha256 %s %s" % (rel(path), got, "does not match the pin" if name in NE_SHA256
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
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mid", action="store_true", help="build public/geo/world-50m.json, then the manifest")
    ap.add_argument("--manifest", action="store_true", help="rewrite the manifest and GEO_DATA_V from the committed files")
    ap.add_argument("--verify", action="store_true", help="check the committed files, exit 1 on any miss")
    a = ap.parse_args()
    if not (a.mid or a.manifest or a.verify):
        ap.error("give --mid, --manifest or --verify")
    if a.mid:
        if not shutil.which("npx"):
            sys.exit("--mid needs node/npx (mapshaper)")
        build_mid()
    if a.mid or a.manifest:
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
