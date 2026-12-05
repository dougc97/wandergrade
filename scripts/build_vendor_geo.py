#!/usr/bin/env python3
"""Builds public/vendor/d3geo.js, the self-hosted d3-geo the vector globes draw
with (B1, spec section 8.7). Run by hand, only when a version below changes:

    /usr/bin/python3 scripts/build_vendor_geo.py

then paste the GEO_LIB_V it prints into public/app.js and rebuild app.min.js
(scripts/build_min_js.py). scripts/test_vendor_geo.py fails until both match.

What it does:
  1. downloads the four pinned tarballs from registry.npmjs.org (PKGS: exact
     version and sha512 integrity) into scripts/geo/cache/npm/ (gitignored),
     refusing any whose sha512 differs;
  2. unpacks them under scripts/geo/cache/npm/node_modules/;
  3. bundles the twelve functions the globes use (EXPORTS) with the same pinned
     esbuild as app.min.js (build_min_js.ESBUILD): --bundle --minify
     --format=iife --global-name=d3g --target=es2020, and fails if esbuild's
     metafile shows any byte of internmap in the output (d3-array imports it;
     the globes never reach it, so it must be tree-shaken out);
  4. prepends one /*! */ banner holding each library's licence as shipped in its
     tarball: d3-geo, d3-array and topojson-client are ISC, and d3-geo's
     LICENSE also carries Charles Karney's MIT notice for GeographicLib. These
     notices must travel with the file, which is one reason the library is not
     inlined into app.js (build_min_js.py strips legal comments).

Node only on the machine that builds (npx); the server stays stdlib Python and
serves the committed file. Same origin, so the CSP needs no change.
"""
import base64
import hashlib
import io
import json
import os
import posixpath
import subprocess
import sys
import tarfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_min_js  # noqa: E402

ESBUILD = build_min_js.ESBUILD
PKGS = {
    "d3-geo": ("3.1.1", "sha512-637ln3gXKXOwhalDzinUgY83KzNWZRKbYubaG+fGVuc/dxO64RRljtCTnf5ecMyE1RIdtqpkVcq0IbtU2S8j2Q=="),
    "d3-array": ("3.2.4", "sha512-tdQAmyA18i4J7wprpYq8ClcxZy3SC31QMeByyCFyRt7BVHdREQZ5lpzoe5mFEYZUWe+oq8HBvk9JjpibyEV4Jg=="),
    "topojson-client": ("3.1.0", "sha512-605uxS6bcYxGXw9qi62XyrV6Q3xwbndjachmNxu8HWTtVPxZfEJN9fd/SZS1Q54Sn2y0TMyMxFj/cJINqGHrKw=="),
    "internmap": ("2.0.3", "sha512-5Hh7Y1wQbvY5ooGgPbDaL5iYLAPzMTUrjMulskHLH6wnv/A+1q5rgEaiuqEjB+oxGXIVZs1FF+R/KPN3ZSQYYg=="),
}
# The libraries whose code ships (internmap is bundled out) and so whose notices
# the banner carries, in this order.
SHIPPED = ("d3-geo", "d3-array", "topojson-client")
EXPORTS = {
    "d3-geo": ("geoOrthographic", "geoPath", "geoGraticule", "geoDistance", "geoInterpolate", "geoContains",
               "geoCentroid", "geoBounds", "geoRotation", "geoArea"),
    "topojson-client": ("feature", "mesh"),
}
FLAGS = ["--bundle", "--minify", "--format=iife", "--global-name=d3g", "--target=es2020"]
REGISTRY = "https://registry.npmjs.org/{name}/-/{name}-{version}.tgz"
CACHE = os.path.join(ROOT, "scripts", "geo", "cache", "npm")
OUT = os.path.join(ROOT, "public", "vendor", "d3geo.js")


def integrity(data):
    """npm's integrity string for these bytes ("sha512-" + base64)."""
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")


def tarball(name):
    """The pinned tarball's bytes: the cached copy if its sha512 still matches,
    else downloaded again (and refused unless it matches)."""
    version, want = PKGS[name]
    path = os.path.join(CACHE, "%s-%s.tgz" % (name, version))
    if os.path.isfile(path):
        with open(path, "rb") as f:
            data = f.read()
        if integrity(data) == want:
            return data
    url = REGISTRY.format(name=name, version=version)
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read()
    if integrity(data) != want:
        sys.exit("%s: sha512 mismatch (got %s, pinned %s)" % (url, integrity(data), want))
    os.makedirs(CACHE, exist_ok=True)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)
    return data


def unpack(name, data):
    """Unpacks a tarball's package/ folder into node_modules/<name>/: regular
    files and folders only, never a path outside it."""
    dest = os.path.join(CACHE, "node_modules", name)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        for m in tf.getmembers():
            rel = posixpath.normpath(m.name)
            parts = rel.split("/")
            if parts[0] != "package" or len(parts) < 2 or ".." in parts or rel.startswith("/"):
                continue
            target = os.path.join(dest, *parts[1:])
            if m.isdir():
                os.makedirs(target, exist_ok=True)
            elif m.isfile():
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "wb") as f:
                    f.write(tf.extractfile(m).read())
    return dest


def banner():
    """One /*! */ comment: the libraries and their licences, each LICENSE as its
    tarball ships it (d3-geo's includes GeographicLib's MIT notice)."""
    head = ("d3g: d3-geo %s, d3-array %s, topojson-client %s, bundled by scripts/build_vendor_geo.py (esbuild %s).\n"
            "d3-geo, d3-array and topojson-client: ISC License. d3-geo includes GeographicLib-derived code:\n"
            "MIT License, Copyright 2008-2012 Charles Karney. The full notices follow.\n"
            % (PKGS["d3-geo"][0], PKGS["d3-array"][0], PKGS["topojson-client"][0], ESBUILD.split("@")[1]))
    parts = [head]
    for name in SHIPPED:
        with open(os.path.join(CACHE, "node_modules", name, "LICENSE"), encoding="utf-8") as f:
            text = f.read().strip()
        label = "%s %s (ISC License%s):" % (name, PKGS[name][0], "; GeographicLib part: MIT License" if name == "d3-geo" else "")
        parts.append(label + "\n\n" + text + "\n")
    body = "\n".join(parts)
    if "*/" in body:
        sys.exit("a licence text holds */")
    return "/*!\n" + "\n".join((" * " + line).rstrip() for line in body.splitlines()) + "\n */\n"


def bundle():
    """esbuild's minified IIFE of EXPORTS, and its metafile."""
    entry = os.path.join(CACHE, "entry.js")
    with open(entry, "w", encoding="utf-8") as f:
        for pkg, names in EXPORTS.items():
            f.write("export { %s } from %s;\n" % (", ".join(names), json.dumps(pkg)))
    out, meta = os.path.join(CACHE, "d3g.js"), os.path.join(CACHE, "meta.json")
    run = subprocess.run(["npx", "--yes", ESBUILD, "entry.js"] + FLAGS + ["--metafile=meta.json", "--outfile=d3g.js", "--log-level=warning"],
                         cwd=CACHE, capture_output=True, timeout=120)
    if run.returncode != 0 or run.stderr.strip():
        sys.exit("esbuild failed (exit %d):\n%s" % (run.returncode, run.stderr.decode("utf-8", "replace")[-3000:]))
    with open(out, encoding="utf-8") as f:
        js = f.read()
    with open(meta, encoding="utf-8") as f:
        return js, json.load(f)


def internmap_bytes(meta):
    """Bytes of internmap in the output, per esbuild's metafile (must be 0)."""
    return sum(info.get("bytesInOutput", 0) for o in meta.get("outputs", {}).values()
               for path, info in o.get("inputs", {}).items() if "node_modules/internmap/" in path)


def main():
    for name in PKGS:
        unpack(name, tarball(name))
    js, meta = bundle()
    leaked = internmap_bytes(meta)
    if leaked:
        sys.exit("internmap is in the bundle (%d bytes): it must be tree-shaken out" % leaked)
    if not js.startswith("var d3g=(()=>{"):
        sys.exit("unexpected esbuild output: %r" % js[:60])
    data = (banner() + js).encode("utf-8")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT + ".tmp", "wb") as f:
        f.write(data)
    os.replace(OUT + ".tmp", OUT)
    print("wrote %s (%d bytes)" % (os.path.relpath(OUT, ROOT), len(data)))
    print("GEO_LIB_V=%s" % hashlib.sha256(data).hexdigest()[:8])


if __name__ == "__main__":
    main()
