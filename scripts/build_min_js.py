#!/usr/bin/env python3
"""Builds public/app.min.js, the copy of public/app.js that /app.js serves
(review #34: 301 KB of app.js gzipped -> about 143 KB minified), and
public/vg.min.js, the copy of public/vg.js that /vg.js serves (B1-2 Task 9a:
the vector globes' code that runs only once d3 has loaded, which the page
asks for only when a globe draws).

    /usr/bin/python3 scripts/build_min_js.py           # after every app.js or vg.js edit
    /usr/bin/python3 scripts/build_min_js.py --check   # exit 1 while anything is stale

vg.js first: writes public/vg.min.js and public/vg.min.js.sha256 (the sha256
of the vg.js it was built from), then app.js's VG_CODE_V, the first 8 hex of
vg.min.js's sha256 (the ?v= its URL carries: immutable), then public/app.min.js
and public/app.min.js.sha256, the sha256 of the app.js it was built from
(shasum's format: `cd public && shasum -a 256 -c app.min.js.sha256` checks
it). One command keeps all of it current; commit app.js, app.min.js*,
vg.js and vg.min.js* together. --check exits 1 when either copy is stale or
VG_CODE_V doesn't name vg.min.js.
server.py (_app_js_file, _vg_js_file) serves each minified copy only while
its hash is its source's own. An app.js edited without a rebuild goes out as
written, with one [min-js] line in the log, so a forgotten rebuild ships the
bigger file, never stale code; scripts/test_min_js.py fails until it is
rebuilt. FX_MIN_JS=0 (Render -> Environment) serves app.js as written.

esbuild is pinned (ESBUILD below) and run through npx, which fetches it from
npm on first use. Node only on the machine that builds: the server stays
stdlib Python. The flags:
  --minify          whitespace, syntax and local names. Top-level names stay
                    as written: with no --format, esbuild reads a plain
                    script, whose top-level names are globals (the inline
                    scripts in index.html, the jsc tests and the CDP checks
                    use them by name, and app.js calls vg.js's). Both files
                    get the same flags. scripts/test_min_js.py holds them to that.
  --target=es2020   app.js already needs ES2020 (??). A later target would let
                    esbuild write syntax app.js never uses (||=, class fields).
  --charset=utf8    ⓘ, — and the emoji as written, not as \\u escapes.
  --legal-comments=none
"""
import hashlib
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "public")
SRC = os.path.join(PUBLIC, "app.js")
OUT = os.path.join(PUBLIC, "app.min.js")
SHA = OUT + ".sha256"
VG_SRC = os.path.join(PUBLIC, "vg.js")
VG_OUT = os.path.join(PUBLIC, "vg.min.js")
VG_SHA = VG_OUT + ".sha256"
# app.js's line naming vg.min.js: the first 8 hex of its sha256
VG_CODE_RE = re.compile(rb'^const VG_CODE_V = "([0-9a-f]{8})";', re.M)
ESBUILD = "esbuild@0.25.12"
FLAGS = ["--minify", "--target=es2020", "--charset=utf8", "--legal-comments=none", "--loader=js"]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def stored_hash(path=SHA):
    """The source sha256 a .min.js.sha256 file names, or None."""
    try:
        with open(path, encoding="utf-8") as f:
            word = (f.read().split() or [""])[0].lower()
    except OSError:
        return None
    return word if len(word) == 64 and all(c in "0123456789abcdef" for c in word) else None


def minify(src):
    """A source minified by the pinned esbuild, as bytes. Exits on any warning."""
    run = subprocess.run(["npx", "--yes", ESBUILD] + FLAGS, input=src, capture_output=True, timeout=55)
    if run.returncode != 0 or run.stderr.strip():
        sys.exit("esbuild failed (exit %d):\n%s" % (run.returncode, run.stderr.decode("utf-8", "replace")[-3000:]))
    return run.stdout


def write_atomic(path, data):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def build(src, out_path, sha_path, name):
    """Minify src (the bytes of public/<name>), check it parses, write the copy, then its hash file."""
    out = minify(src)
    # The output must parse as a script before anything is replaced.
    check = subprocess.run(["node", "--check", "-"], input=out, capture_output=True, timeout=55)
    if check.returncode != 0:
        sys.exit("node --check refused esbuild's output for %s:\n%s" % (name, check.stderr.decode("utf-8", "replace")[-3000:]))
    # The minified file first, then the hash that vouches for it: stopped in
    # between, the old hash names the old source and the server falls back.
    digest = sha256(src)
    write_atomic(out_path, out)
    write_atomic(sha_path, ("%s  %s\n" % (digest, name)).encode("ascii"))
    print("public/%s: %d -> %d bytes (%s, %s sha256 %s)" % (os.path.basename(out_path), len(src), len(out), ESBUILD, name, digest[:12]))
    return out


def main():
    app, vg = read(SRC), read(VG_SRC)
    m = VG_CODE_RE.search(app)
    if "--check" in sys.argv[1:]:
        vg_ok = stored_hash(VG_SHA) == sha256(vg) and os.path.isfile(VG_OUT)
        code = sha256(read(VG_OUT))[:8] if os.path.isfile(VG_OUT) else None
        code_ok = bool(m) and m.group(1).decode("ascii") == code
        app_ok = stored_hash(SHA) == sha256(app) and os.path.isfile(OUT)
        stale = "STALE: run /usr/bin/python3 scripts/build_min_js.py"
        print("vg.min.js is %s" % ("current" if vg_ok else stale))
        print("app.js's VG_CODE_V %s" % ("names it" if code_ok else "does not name vg.min.js (%s, want %s): %s"
                                         % (m.group(1).decode("ascii") if m else "no VG_CODE_V line", code, stale)))
        print("app.min.js is %s" % ("current" if app_ok else stale))
        sys.exit(0 if vg_ok and code_ok and app_ok else 1)
    if not m:
        sys.exit('public/app.js has no line `const VG_CODE_V = "<8 hex>";` for vg.min.js\'s hash')
    vg_out = build(vg, VG_OUT, VG_SHA, "vg.js")
    code = sha256(vg_out)[:8].encode("ascii")
    if m.group(1) != code:
        app = app[:m.start(1)] + code + app[m.end(1):]
        write_atomic(SRC, app)
        print("public/app.js: VG_CODE_V %s -> %s" % (m.group(1).decode("ascii"), code.decode("ascii")))
    build(app, OUT, SHA, "app.js")


if __name__ == "__main__":
    main()
