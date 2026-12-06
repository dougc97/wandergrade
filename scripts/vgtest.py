"""The vector globes' jsc test runner (B1). A test hands it a driver (JavaScript
that calls app.js's functions and stores results with T(name, f)); it runs

    scripts/appjs_harness.js + scripts/vg_harness.js
    + (function(){<public/vendor/d3geo.js>;window.d3g=d3g;})();   (vendor=True)
    + public/app.js + public/vg.js (vg=True) + driver + print(JSON.stringify(vgOut))

as one script under macOS's jsc and returns vgOut as a dict. public/vg.js
(B1-2 Task 9a) is the vg code that runs only once d3 has loaded: the page
injects it beside /vendor/d3geo.js (app.js vgReady); here it follows app.js,
as it does in the page, and its top-level names are globals. vg=False leaves
it out (the page's state while /vg.js has not loaded, or failed). See
scripts/vg_harness.js for the fakes (recording canvases, local fetch, timers,
frames, events).

    from vgtest import jsc_json, ok, finish
    r = jsc_json('T("k", () => Object.keys(d3g));')
    ok(r.get("k") == [...], "what it checks")
    finish()

jsc_json(driver, subs=None, vendor=True, timeout=120, vg=True) -> dict
    subs: {"NAME": value}: each whole-word NAME in the driver becomes
    json.dumps(value) (paths, key lists). On any failure (jsc error, timeout,
    no JSON on stdout's last line) the result is {"error": "..."}.
ok(cond, msg) -> bool: prints PASS/FAIL and appends to RESULTS.
finish(): prints "n/m passed" and exits 1 on any failure.

Existing test files import only jsc_json and keep their own ok/results.
Tests never run git.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
RESULTS = []


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def _substitute(driver, subs):
    # longest names first, whole words only, so NAME never rewrites NAME_2 or MYNAME
    for k in sorted(subs or {}, key=len, reverse=True):
        lit = json.dumps(subs[k])
        driver = re.sub(r"(?<![A-Za-z0-9_$])%s(?![A-Za-z0-9_$])" % re.escape(k), lambda m, lit=lit: lit, driver)
    return driver


def jsc_json(driver, subs=None, vendor=True, timeout=120, vg=True):
    parts = [_read("scripts", "appjs_harness.js"), _read("scripts", "vg_harness.js")]
    if vendor:
        parts.append("(function(){" + _read("public", "vendor", "d3geo.js") + ";window.d3g=d3g;})();")
    parts.append(_read("public", "app.js"))
    if vg and os.path.isfile(os.path.join(ROOT, "public", "vg.js")):
        parts.append(_read("public", "vg.js"))
    parts += [_substitute(driver, subs), "print(JSON.stringify(vgOut));"]
    with tempfile.TemporaryDirectory() as d:
        sp = os.path.join(d, "run.js")
        with open(sp, "w", encoding="utf-8") as f:
            f.write("\n".join(parts) + "\n")
        try:
            r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"error": "jsc timed out after %d s" % timeout}
    lines = r.stdout.strip().splitlines()
    try:
        out = json.loads(lines[-1])
    except (IndexError, ValueError):
        return {"error": ((r.stderr or "") + (r.stdout or ""))[-1500:] or "no output (exit %d)" % r.returncode}
    return out if isinstance(out, dict) else {"error": "vgOut is not an object: %r" % (out,)}


def ok(cond, msg):
    cond = bool(cond)
    print(("  PASS  " if cond else "  FAIL  ") + msg)
    RESULTS.append(cond)
    return cond


def finish():
    print("\n%d/%d passed" % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)
