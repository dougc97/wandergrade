"""Great Britain on the Wander List map (fix/uk-wander-map, 2026-11-29).

    /usr/bin/python3 scripts/test_uk_wander_map.py

drawMap (sha-pinned, never edited) leaves the UK feature off #visitedMap
whenever world.geojson has any `sub` feature, and since 8fc997a (2026-07-30)
the only one left was Northern Ireland (feature 177, iso GB, sub GB): the
Wander List map, and its share image (buildVisitedShareSVG's own copy of the
rule), drew Northern Ireland alone for the UK. Feature 143 ("United
Kingdom") already covers Northern Ireland, so the fix is in the data, plus
markedIn() in the callers' colour code so a mark on England, Scotland or
Wales (which have no shape) paints the UK, as Doug approved.

What it holds the code to:
  * world.geojson has no feature with properties.sub; exactly one GB
    feature, and it covers Belfast, Omagh, London, Edinburgh and Cardiff
    but not Dublin; the UK's centroid (fares, guides, the email's distances)
    is where it was;
  * markedIn(set, iso, par): a feature's own code, its parent's for a sub
    feature, and England / Scotland / Wales for the UK feature only;
  * under jsc on app.js, against main's file rebuilt in memory (this one
    plus feature 177 at index 177): the five other drawMap hosts (map,
    advMap, affMap, valueMap, flightMap) draw byte-identical markup; the
    Wander List map has the same number of paths, its GB path now carries
    Great Britain's ring as well as Northern Ireland's; globeMask has the
    same iso under every pixel, Northern Ireland's pixels (Omagh, Armagh,
    the land next to Belfast, whose own pixel is Belfast Lough's sea on
    main too) now the UK feature's, and globeRaster's bytes for UK views
    are unchanged (the round 16 globes still paint Northern Ireland);
  * renderVisited paints the UK in the Been colour for Been {GB-ENG, FR}
    and in the Want colour for Want {GB-SCT}, Ireland untouched;
    buildVisitedShareSVG (story and landscape) gives the UK the same fill
    as a country marked the same way;
  * a tap on the UK on the Wander List map (toggleMapMark) takes every mark
    that paints it off the active list ("click to remove"), and otherwise
    marks the whole UK; any other country toggles as before;
  * ensureWorld asks for world.geojson?v=9 (the service worker keeps a
    ?v= copy cache-first, so a new stamp is how returning visitors get the
    new file).
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fxtracker import geo  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()
WORLD = json.load(open(P("public", "world.geojson"), encoding="utf-8"))

# --- the data ------------------------------------------------------------------
subs = [f["properties"] for f in WORLD["features"] if "sub" in f["properties"]]
results.append(ok(not subs, "world.geojson has no feature with properties.sub (%s)" % subs))
uk = [f for f in WORLD["features"] if f["properties"].get("iso") == "GB"]
results.append(ok(len(uk) == 1 and uk[0]["properties"].get("name") == "United Kingdom",
                  "exactly one GB feature, the United Kingdom (%s)" % [f["properties"] for f in uk]))
PTS = {"Belfast": (-5.93, 54.60), "Omagh": (-7.30, 54.60), "London": (-0.13, 51.51),
       "Edinburgh": (-3.19, 55.95), "Cardiff": (-3.18, 51.48), "Dublin": (-6.26, 53.35)}
inside = {n: bool(uk) and geo.in_geometry(p, uk[0]["geometry"]) for n, p in PTS.items()}
results.append(ok(all(inside[n] for n in PTS if n != "Dublin") and not inside["Dublin"],
                  "the UK feature covers Belfast, Omagh, London, Edinburgh and Cardiff, not Dublin (%s)" % inside))
cent = geo.country_centroids(WORLD)
results.append(ok(abs(cent["GB"][0] + 2.658806107140793) < 1e-9 and abs(cent["GB"][1] - 53.88241980779577) < 1e-9,
                  "the UK's centroid is where it was (%s)" % cent.get("GB")))
results.append(ok('fetch("/world.geojson?v=9")' in APP, "ensureWorld asks for world.geojson?v=9"))

# main's file before this fix: this one plus feature 177, Northern Ireland, a
# copy of the UK's first polygon, at index 177
OLD = json.loads(json.dumps(WORLD))
if uk:
    OLD["features"].insert(177, {"type": "Feature", "properties": {"name": "Northern Ireland", "iso": "GB", "sub": "GB"},
                                 "geometry": {"type": "MultiPolygon", "coordinates": [uk[0]["geometry"]["coordinates"][0]]}})

DRIVER = r"""
const NEW = JSON.parse(read(WORLD_PATH)), OLD = JSON.parse(read(OLD_PATH));
const out = {};
const T = (name, f) => { try { out[name] = f(); } catch (e) { out[name] = { error: String(e && e.stack || e) }; } };
const swap = (g) => { worldGeo = g; _centroids = null; _placeSpans = null; _gMask = null; };
const fnv = (d) => { let h = 0x811c9dc5; for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 0x01000193) >>> 0; } return h.toString(16); };
const plain = (f) => ({ fill: "#123456", title: f.properties.name });
const drawn = (host) => { drawMap(host, plain, "x"); return $(host).innerHTML; };
const nPaths = (s) => (s.match(/<path /g) || []).length;
swap(NEW);
const ukF = NEW.features.find((f) => f.properties.iso === "GB");
T("marked", () => {
  const m = (a, iso, par) => markedIn(new Set(a), iso, par);
  return { eng: m(["GB-ENG"], "GB"), wls: m(["GB-WLS"], "GB"), sct: m(["GB-SCT"], "GB"),
           engSub: m(["GB-ENG"], "GB", "GB"), gbSub: m(["GB"], "GB", "GB"), ie: m(["IE"], "GB"),
           gb: m(["GB"], "GB"), fr: m(["FR"], "FR"), none: m([], "GB"), engIe: m(["GB-ENG"], "IE"),
           type: typeof m(["FR"], "DE", undefined) };
});
T("hosts", () => {
  const o = {};
  for (const h of ["map", "advMap", "affMap", "valueMap", "flightMap"]) {
    swap(OLD); const a = drawn(h); swap(NEW); const b = drawn(h);
    o[h] = { same: a === b, n: nPaths(b), nOld: nPaths(a) };
  }
  return o;
});
T("visited_paths", () => {
  swap(OLD); const a = drawn("visitedMap"); swap(NEW); const b = drawn("visitedMap");
  const gb = (s) => (s.match(/<path d="[^"]*" fill="[^"]*"(?: class="[^"]*")? data-iso="GB">/g) || [])
    .map((p) => (p.match(/Z/g) || []).length);
  const H = Math.round((1000 * (83 + 56)) / 360);
  return { n: nPaths(b), nOld: nPaths(a), gbOld: gb(a), gbNew: gb(b),
           island: b.includes(projectRing(ukF.geometry.coordinates[1][0], 1000, H, 83, -56)) };
});
const fillOf = (html, iso) => { const m = html.match(new RegExp('<path d="[^"]*" fill="([^"]*)"(?: class="([^"]*)")? data-iso="' + iso + '">'));
  return m ? [m[1], m[2] || ""] : null; };
const paint = (v, w) => { swap(NEW); visited = new Set(v); wishlist = new Set(w); try { renderVisited(); } catch (e) {} return $("visitedMap").innerHTML; };
T("colours", () => [VISITED_COLOR, WISH_COLOR]);
T("been_eng", () => { const h = paint(["GB-ENG", "FR"], []); return { GB: fillOf(h, "GB"), FR: fillOf(h, "FR"), IE: fillOf(h, "IE") }; });
T("want_sct", () => { const h = paint([], ["GB-SCT", "PE"]); return { GB: fillOf(h, "GB"), PE: fillOf(h, "PE"), IE: fillOf(h, "IE") }; });
T("both", () => fillOf(paint(["GB-WLS"], ["GB"]), "GB"));
T("none", () => fillOf(paint([], []), "GB"));
const shareFill = (svg, iso, story) => {
  const f = worldGeo.features.find((x) => x.properties.iso === iso && !x.properties.sub);
  const mapW = story ? 1040 : 960, mapH = Math.round((mapW * (80 + 56)) / 360);
  const polys = f.geometry.type === "MultiPolygon" ? f.geometry.coordinates : [f.geometry.coordinates];
  let d = "";
  for (const poly of polys) for (const ring of poly) if (ring.length >= 3) d += projectRing(ring, mapW, mapH, 80, -56);
  const mk = '<path d="' + d + '" fill="', i = svg.indexOf(mk);
  return i < 0 ? null : svg.slice(i + mk.length).split('"')[0];
};
T("share", () => {
  const o = {};
  for (const story of [true, false]) {
    swap(NEW);
    const kind = story ? "story" : "landscape";
    visited = new Set(["GB-ENG", "FR"]); wishlist = new Set();
    let s = buildVisitedShareSVG(kind, true).svg;
    const been = { GB: shareFill(s, "GB", story), FR: shareFill(s, "FR", story), IE: shareFill(s, "IE", story) };
    visited = new Set(); wishlist = new Set(["GB-SCT", "PE"]);
    s = buildVisitedShareSVG(kind, false).svg;
    const want = { GB: shareFill(s, "GB", story), PE: shareFill(s, "PE", story), IE: shareFill(s, "IE", story) };
    o[kind] = { been, want };
  }
  return o;
});
T("tap", () => {
  const st = (s) => [...s].sort().join(","), o = [];
  visitMode = "visited"; visited = new Set(["GB-ENG", "FR"]); wishlist = new Set();
  toggleMapMark("GB"); o.push(st(visited));
  toggleMapMark("GB"); o.push(st(visited));
  toggleMapMark("GB"); o.push(st(visited));
  visited = new Set(["GB", "GB-SCT", "GB-WLS", "IE"]); toggleMapMark("GB"); o.push(st(visited));
  visitMode = "want"; visited = new Set(["GB-ENG"]); wishlist = new Set();
  toggleMapMark("GB"); o.push(st(visited) + "|" + st(wishlist));
  toggleMapMark("GB"); o.push(st(visited) + "|" + st(wishlist));
  visitMode = "visited"; visited = new Set(["FR"]);
  toggleMapMark("FR"); o.push(st(visited));
  toggleMapMark("IE"); o.push(st(visited));
  return o;
});
T("mask", () => {
  const nameAt = (g, id) => (id ? g.features[id - 1].properties.name : "");
  swap(OLD); const a = globeMask(), aIds = a.ids.slice(), aIso = a.isoAt.slice();
  swap(NEW); const b = globeMask();
  let diff = 0, ni = 0, niUk = 0;
  for (let p = 0; p < b.ids.length; p++) {
    if (b.isoAt[b.ids[p]] !== aIso[aIds[p]]) diff++;
    if (nameAt(OLD, aIds[p]) === "Northern Ireland") { ni++; if (nameAt(NEW, b.ids[p]) === "United Kingdom") niUk++; }
  }
  const at = (m, g, lon, lat) => { const x = Math.floor((lon + 180) / 360 * m.w) & (m.w - 1), y = Math.min(m.h - 1, Math.floor((90 - lat) / 180 * m.h));
    const id = m.ids[y * m.w + x]; return [m.isoAt[id], nameAt(g, id)]; };
  const pts = { omagh: [-7.30, 54.60], armagh: [-6.65, 54.35], belfast: [-5.93, 54.60],
                belfastW: [-6.15, 54.60], london: [-0.13, 51.51], dublin: [-6.26, 53.35] }, o = { diff, ni, niUk };
  for (const k in pts) o[k] = at(b, NEW, pts[k][0], pts[k][1]);
  swap(OLD); const a2 = globeMask(); o.belfastMain = at(a2, OLD, -5.93, 54.60); swap(NEW);
  return o;
});
T("raster", () => {
  const o = {};
  for (const [iso, hl, px] of [["GB", "GB", 104], ["GB-ENG", "GB-ENG", 72], ["GB", "GB-SCT", 104], ["IE", "IE", 104], ["IE", "GB", 72], ["FR", "GB", 104]]) {
    swap(OLD); const va = globeViewFor(iso, px), a = fnv(globeRaster(va, px * 2, px * 2, { highlight: new Set([hl]) }));
    swap(NEW); const vb = globeViewFor(iso, px), b = fnv(globeRaster(vb, px * 2, px * 2, { highlight: new Set([hl]) }));
    o[iso + ">" + hl + "@" + px] = a === b && JSON.stringify(va) === JSON.stringify(vb);
  }
  return o;
});
print(JSON.stringify(out));
"""

with tempfile.TemporaryDirectory() as d:
    op = os.path.join(d, "old.geojson")
    json.dump(OLD, open(op, "w", encoding="utf-8"), separators=(",", ":"))
    sp = os.path.join(d, "run.js")
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n" + DRIVER.replace("WORLD_PATH", json.dumps(P("public", "world.geojson")))
                                          .replace("OLD_PATH", json.dumps(op)))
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
G = lambda k: js.get(k) if not (isinstance(js.get(k), dict) and "error" in js.get(k)) else None

# --- uk_home_nations -------------------------------------------------------------
mk = G("marked") or {}
results.append(ok(mk.get("eng") is True, "England colours the UK feature"))
results.append(ok(mk.get("wls") is True and mk.get("sct") is True, "Wales and Scotland too"))
results.append(ok(mk.get("engSub") is False, "England alone does not colour a sub feature of the UK (Northern Ireland's, feature 177, sub GB)"))
results.append(ok(mk.get("gbSub") is True, "the whole UK still colours a sub feature of it"))
results.append(ok(mk.get("ie") is False and mk.get("engIe") is False, "Ireland is not the UK, and England doesn't colour Ireland"))
results.append(ok(mk.get("gb") is True and mk.get("fr") is True and mk.get("none") is False and mk.get("type") == "boolean",
                  "a feature's own mark counts; nothing marked, nothing painted; always a boolean (%s)" % mk))

# --- the other maps draw what they drew ----------------------------------------------
hosts = G("hosts") or {}
results.append(ok(len(hosts) == 5 and all(v["same"] for v in hosts.values()),
                  "map, advMap, affMap, valueMap and flightMap draw byte-identical markup with and without feature 177 (%s)"
                  % {h: (v["nOld"], v["n"]) for h, v in hosts.items()}))
vp = G("visited_paths") or {}
results.append(ok(vp.get("n") == vp.get("nOld") and vp.get("n", 0) > 200,
                  "the Wander List map has as many paths as before (%s -> %s)" % (vp.get("nOld"), vp.get("n"))))
results.append(ok(vp.get("gbOld") == [1] and vp.get("gbNew") == [2] and vp.get("island") is True,
                  "its one GB path was Northern Ireland alone and is now Northern Ireland + Great Britain (%s -> %s)"
                  % (vp.get("gbOld"), vp.get("gbNew"))))

# --- colours on the map ------------------------------------------------------------------
cols = G("colours") or ["?", "?"]
be, ws = G("been_eng") or {}, G("want_sct") or {}
results.append(ok(be.get("GB") == [cols[0], "been"] and be.get("FR") == [cols[0], "been"] and be.get("IE") == ["#e0e4e8", ""],
                  "Been {GB-ENG, FR}: the UK and France in the Been colour, Ireland unmarked (%s)" % be))
results.append(ok(ws.get("GB") == [cols[1], "want"] and ws.get("PE") == [cols[1], "want"] and ws.get("IE") == ["#e0e4e8", ""],
                  "Want {GB-SCT, PE}: the UK and Peru in the Want colour, Ireland unmarked (%s)" % ws))
results.append(ok(G("both") == [cols[0], "been both"], "Been Wales + Want the UK: been and want again (%s)" % G("both")))
results.append(ok(G("none") == ["#e0e4e8", ""], "nothing marked: the UK unmarked (%s)" % G("none")))

# --- the share image ---------------------------------------------------------------------
sh = G("share") or {}
for kind in ("story", "landscape"):
    b, w = (sh.get(kind) or {}).get("been") or {}, (sh.get(kind) or {}).get("want") or {}
    results.append(ok(b.get("GB") and b.get("GB") == b.get("FR") and b.get("IE") and b.get("GB") != b.get("IE"),
                      "%s image, Been {GB-ENG, FR}: the UK filled like France, not like Ireland (%s)" % (kind, b)))
    results.append(ok(w.get("GB") and w.get("GB") == w.get("PE") and w.get("IE") and w.get("GB") != w.get("IE"),
                      "%s image, Want {GB-SCT, PE}: the UK filled like Peru, not like Ireland (%s)" % (kind, w)))

# --- a tap on the UK -------------------------------------------------------------------
tap = G("tap") or []
results.append(ok(tap == ["FR", "FR,GB", "FR", "IE", "GB-ENG|GB", "GB-ENG|", "", "IE"],
                  "a tap on the UK takes off every mark that paints it, else marks the UK; others toggle (%s)" % tap))
m = re.search(r'\$\("visitedMap"\)\.addEventListener\("click", \(e\) => \{(.*?)\n  \}\);', APP, re.S)
body = m.group(1) if m else ""
# (B1-1c: through wlTapMark, the helper the globe's tap shares: toggleMapMark, renderVisited, the scroll)
helper = (re.search(r"^function wlTapMark\(iso\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok("wlTapMark(iso)" in body and "toggleMark(" not in body + helper and "toggleMapMark(iso)" in helper,
                  "the Wander List map's click listener taps through toggleMapMark (wlTapMark)"))

# --- the globes still paint Northern Ireland -------------------------------------------------
mask = G("mask") or {}
UKF = ["GB", "United Kingdom"]
results.append(ok(mask.get("diff") == 0 and mask.get("ni", 0) >= 10 and mask.get("niUk") == mask.get("ni"),
                  "globeMask: the same iso under every pixel; all %s of Northern Ireland's feature's pixels (1024x512) are now the UK feature's (%s)"
                  % (mask.get("ni"), {k: mask.get(k) for k in ("diff", "ni", "niUk")})))
results.append(ok(all(mask.get(k) == UKF for k in ("omagh", "armagh", "belfastW", "london"))
                  and (mask.get("dublin") or [None])[0] == "IE",
                  "globeMask: Omagh, Armagh, the land pixel west of Belfast and London are the UK feature, Dublin Ireland (%s)"
                  % {k: mask.get(k) for k in ("omagh", "armagh", "belfastW", "london", "dublin")}))
# Belfast's own pixel centre (-5.80, 54.67 at 1024x512) lies just past the
# coarse coastline, in Belfast Lough: sea on main as well
results.append(ok(mask.get("belfast") == mask.get("belfastMain") == ["", ""],
                  "globeMask: Belfast's own pixel is the sea of Belfast Lough, as on main (%s, main %s)"
                  % (mask.get("belfast"), mask.get("belfastMain"))))
ras = G("raster") or {}
results.append(ok(len(ras) == 6 and all(ras.values()), "globeRaster bytes and views for UK/Ireland views unchanged (%s)" % ras))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
