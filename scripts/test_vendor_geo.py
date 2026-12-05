#!/usr/bin/env python3
"""The vendored d3-geo bundle (B1 vector globes, Task 1): public/vendor/d3geo.js,
built by scripts/build_vendor_geo.py, and the vector jsc harness
(scripts/vg_harness.js, scripts/vgtest.py) every vector test runs on.

    /usr/bin/python3 scripts/test_vendor_geo.py

What it holds the code to:
  * app.js's GEO_LIB_V is the first 8 hex of the vendor file's sha256, so its
    /vendor/d3geo.js?v= URL changes whenever the file does;
  * the file opens with one /*! */ licence banner naming d3-geo 3.1.1,
    d3-array 3.2.4 and topojson-client 3.1.0 (ISC) and GeographicLib's MIT
    notice (Charles Karney), then the esbuild IIFE `var d3g=(()=>{`; d3-array's
    internmap dependency is tree-shaken out;
  * G7: the file is at most 16 KB gzipped;
  * under jsc the bundle exports exactly the twelve functions the globes use;
  * the harness: the recording context logs a call with its numbers rounded to
    0.01, and its timers and clock run (vgRunTimers, performance.now);
  * the build script pins its four tarballs (version and sha512 integrity) and
    uses build_min_js's esbuild; its cache folder is gitignored; the page's CSP
    is unchanged (same-origin script, no new host).
"""
import gzip
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda rel: open(os.path.join(ROOT, rel), encoding="utf-8").read()
APP = read("public/app.js")
V = read("public/vendor/d3geo.js"); sha = hashlib.sha256(V.encode()).hexdigest()

sys.path.insert(0, os.path.join(ROOT, "scripts"))
from vgtest import jsc_json, ok, finish  # noqa: E402
import build_vendor_geo as bvg  # noqa: E402
import build_min_js as bmj  # noqa: E402

m = re.search(r'const GEO_LIB_V = "([0-9a-f]{8})";', APP)
ok(bool(m) and m.group(1) == sha[:8], "GEO_LIB_V pins the vendor file (%s, file %s)" % (m and m.group(1), sha[:8]))
ok(all(s in V[:3000] for s in ("d3-geo 3.1.1", "d3-array 3.2.4", "topojson-client 3.1.0", "ISC", "Charles Karney", "MIT")) and "_intern" not in V,
   "banner; internmap tree-shaken")
ok(V.startswith("/*!") and V.count("/*!") == 1 and V[V.find("*/") + 2:].startswith("\nvar d3g=(()=>{"),
   "one /*! */ banner, then the IIFE var d3g=(()=>{")
gz = len(gzip.compress(V.encode(), 9))
ok(gz <= 16 * 1024, "G7 vendor <= 16 KB gzip (%d bytes raw, %d gzipped)" % (len(V), gz))

r = jsc_json('T("k", () => Object.keys(d3g).sort()); T("ops", () => { const c = vgRecCanvas(10, 10); c.getContext().fillRect(0, 0, 1.234, 2); return c.ops; });')
ok("error" not in r, "app.js and the bundle ran under jsc %s" % str(r.get("error", ""))[:600])
ok(r.get("k") == sorted(["geoOrthographic", "geoPath", "geoGraticule", "geoDistance", "geoInterpolate", "geoContains", "geoCentroid",
                         "geoBounds", "geoRotation", "geoArea", "feature", "mesh"]), "export list (%s)" % r.get("k"))
ok(r.get("ops") == ["fillRect(0,0,1.23,2)"], "the recording context rounds to 0.01 (%s)" % r.get("ops"))
t = jsc_json('T("t", () => { let f = 0; setTimeout(() => (f = 1), 150); const a = vgLastTimeout().ms; vgRunTimers(149); const b = f; vgRunTimers(1); return [a, b, f, performance.now()]; });')
ok(t.get("t") == [150, 0, 1, 150], "the harness's timers and clock run (%s)" % t.get("t", t.get("error")))
ok({k: v[0] for k, v in bvg.PKGS.items()} == {"d3-geo": "3.1.1", "d3-array": "3.2.4", "topojson-client": "3.1.0", "internmap": "2.0.3"}
   and all(v[1].startswith("sha512-") for v in bvg.PKGS.values()) and bvg.ESBUILD == bmj.ESBUILD == "esbuild@0.25.12", "pins")
ok("scripts/geo/cache/" in read(".gitignore") and "script-src 'self' 'unsafe-inline' https://static.cloudflareinsights.com;" in read("server.py"),
   "cache ignored; CSP unchanged")
finish()
