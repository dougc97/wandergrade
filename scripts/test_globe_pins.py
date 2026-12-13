#!/usr/bin/env python3
"""The globe story card's red pushpins (round 29; Doug, 2026-12-13: "can we
add the red markers for the globe as well so the marked countries also stick
out like the map?"). app.js's wlgSharePins / wlgSharePinsDraw run under jsc on
the vendored d3g and public/vg.js (scripts/vgtest.py). No network, no server.

    /usr/bin/python3 scripts/test_globe_pins.py

What it holds the code to:
  * the pin is the map card's: SHARE_PIN_D is the path buildVisitedShareSVG
    writes for each map pin, and wlgSharePinsDraw fills it #ff4d57, strokes it
    #0a0c10 0.8 (SVG's miter limit, 4) and puts the white dot r 2.6 at
    -SHARE_PIN_HEAD (12), the same size in story units (no scale of its own);
  * downloadVisitedImage draws them right after the globes (wlgShareGlobes,
    whose own draw digest test_vglobe pins: no pin in it) and before the
    flags, only for the globe card and only while SHARE_PINS;
  * wlgSharePins, with the card's layers in ('lo' and 'mid', as
    downloadVisitedImage waits for them), on Doug's 34 Been places: two
    globes, 34 pins (England as the UK, once; the map card has 33: it has no
    point for England), none left off, none walked, each on the globe whose
    centre is nearest it, its tip where globeProject puts its centroid on
    that globe (vgProjection is the globes' own; they agree to 1e-6) and on
    the near side, but the Bahamas', which the globe draws as a dot: at the
    dot's own point (vgTinyDots', to 1e-6; 2.7 units from the centroid's);
    its head inside the disc, the farthest 57° from its centre; listed top
    to bottom;
  * tiny places (Singapore, Malta, Liechtenstein, Vatican City, Bahrain,
    Cape Verde, Vanuatu): each pinned at its dot, to 1e-6; with 'mid' out
    (the card's 'lo' fallback) every pin is back at the map card's point;
  * England, Scotland, Wales and the UK together: one UK pin; Want places
    and Antarctica: none;
  * the 120-place list (20 tiny islands, England and Scotland, 98 more),
    and it with Kiribati too (the split turns, Europe high on a globe):
    every place is kept exactly when its pin's point is within WLG_PIN_DEG
    (75°) of its globe's centre and its head (SHARE_PIN_R 6.9 round a point
    12 over the tip) stays inside the rim ring's inner three quarters
    (R + R/104: the ring is vgDecor's, R/26 wide on R); a place whose own
    point fails is walked toward the centre half a degree a step while on
    its own land (vgUnitAt), kept at the first step that passes (the step
    before it failed), left off when its land ends first (checked here
    with globeProject and a slerp of the test's own): the first walks
    South Africa, Botswana, Namibia and Lesotho and leaves some off as
    "far", the second walks France (1.5°) and Mexico, leaves the UK off as
    "rim"; every kept tip inside the ring (0.981 R);
  * Doug's 34 with New Zealand and Turkey: Turkey's head 1.0 past R, on the
    ring's inner half, is kept (the case the rule was set by, seen at 4x);
  * a one-globe Europe list: one globe (R 205), every place pinned on it;
  * wlgSharePinsDraw on a 4320x7680 card at 4x: one fill and one stroke of
    the pin path and one white dot per pin, at the pin's point (the
    transform 4, 0, 0, 4, 4x, 4y), the context's transform back after; with
    no Been place, nothing drawn;
  * the map cards (story and landscape) and the globe card's SVG are
    byte-identical to main 6a28aba's for Doug's 34 and for a mixed list
    (SHARE_SVG_UNTOUCHED, sha256 of buildVisitedShareSVG's svg, recorded
    from 6a28aba's app.js in this harness).
"""
import hashlib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vgtest import jsc_json  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
results = []


def ok(c, m):
    print(("  PASS  " if c else "  FAIL  ") + m)
    results.append(bool(c))
    return c


_fn = lambda n: (re.search(r"^(?:async )?function %s\(.*?^\}" % n, APP, re.M | re.S) or [""])[0]
DOUG = ["AR", "AT", "BS", "BO", "BA", "BR", "CA", "CL", "CN", "CO", "CZ", "DO", "GB-ENG", "FR", "DE", "GR", "GT", "HU", "IS", "IT",
        "JP", "MX", "MA", "PE", "PL", "PT", "PR", "SK", "ES", "SE", "CH", "TH", "US", "VN"]
MIXED = (DOUG + ["AQ", "SG", "MT", "GB-SCT"], ["NZ", "KE", "FR"])
TINY = ["SG", "MT", "LI", "VA", "BH", "CV", "VU", "FR", "JP", "US"]
# sha256 (16 hex) of buildVisitedShareSVG(...).svg under this harness, recorded from main 6a28aba's app.js (round 29)
SHARE_SVG_UNTOUCHED = {
    "doug:story": "9bcc0984e13ecd41", "doug:landscape": "bad8c09e2169b0c1", "doug:story-globe": "3c5a05619c857fb8",
    "mixed:story": "7ef6be2878848114", "mixed:landscape": "2a4a2a47c080d837", "mixed:story-globe": "3b2b0531323f7c9c",
}

# ---- the code as written ----------------------------------------------------------------
m = re.search(r'^const SHARE_PIN_D = "([^"]+)";$', APP, re.M)
pin_d = m.group(1) if m else None
svg_fn, draw_fn, dl_fn, globes_fn = _fn("buildVisitedShareSVG"), _fn("wlgSharePinsDraw"), _fn("downloadVisitedImage"), _fn("wlgShareGlobes")
ok(pin_d and ('`<path d="%s" fill="#ff4d57" stroke="#0a0c10" stroke-width="0.8"/>`' % pin_d) in svg_fn
   and '`<circle cy="-12" r="2.6" fill="#fff"/></g>`' in svg_fn,
   "SHARE_PIN_D is the map card's pin path, written with its #ff4d57 fill, #0a0c10 0.8 stroke and white r 2.6 dot at y -12")
ok(re.search(r"^const SHARE_PIN_HEAD = 12, SHARE_PIN_R = 6\.5 \+ 0\.4;", APP, re.M) and re.search(r"^const WLG_PIN_DEG = 75;$", APP, re.M)
   and "new Path2D(SHARE_PIN_D)" in draw_fn and 'ctx.fillStyle = "#ff4d57"; ctx.fill(body);' in draw_fn
   and 'ctx.lineWidth = 0.8; ctx.miterLimit = 4; ctx.strokeStyle = "#0a0c10"; ctx.stroke(body);' in draw_fn
   and "ctx.arc(0, -SHARE_PIN_HEAD, 2.6, 0, Math.PI * 2);" in draw_fn and 'ctx.fillStyle = "#fff"; ctx.fill();' in draw_fn
   and "scale(" not in draw_fn,
   "wlgSharePinsDraw draws that pin as the map card does (fill, stroke at SVG's miter limit 4, the white dot), at the "
   "story's own units (no scale of its own); the head 12 over the tip, 6.9 round; WLG_PIN_DEG 75")
i_g = dl_fn.find("if (globe) { wlgShareGlobes(ctx); if (SHARE_PINS) wlgSharePinsDraw(ctx); }")
ok(i_g > 0 and dl_fn.count("wlgSharePinsDraw") == 1 and i_g < dl_fn.find("const flags = [...visited]")
   and "Pin" not in globes_fn and APP.count("wlgSharePinsDraw(") == 2,
   "downloadVisitedImage draws the pins right after the globes and before the flags, for the globe card while "
   "SHARE_PINS; wlgShareGlobes itself draws none")

# ---- the pins -----------------------------------------------------------------------------
DRV = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/": GEO});
drainMicrotasks(); vgFetched.length = 0; vgLayer("lo"); vgLayer("mid"); drainMicrotasks();
const near = (p, lay) => { const v = tgVec(countryCentroids()[p.iso]), d = lay.map((g) => { const c = tgVec([g.lon, g.lat]); return c[0] * v[0] + c[1] * v[1] + c[2] * v[2]; });
  return d.indexOf(Math.max(...d)); };
// [lon, lat] t degrees from a toward b on the great circle (the test's own slerp)
const toward = (a, b, t) => { const A = tgVec(a), B = tgVec(b), w = Math.acos(Math.max(-1, Math.min(1, A[0] * B[0] + A[1] * B[1] + A[2] * B[2]))), x = t * G_RAD;
  const k0 = Math.sin(w - x) / Math.sin(w), k1 = Math.sin(x) / Math.sin(w), v = [0, 1, 2].map((i) => k0 * A[i] + k1 * B[i]);
  return [Math.atan2(v[1], v[0]) / G_RAD, Math.asin(Math.max(-1, Math.min(1, v[2]))) / G_RAD]; };
function run(been, want) { visited = new Set(been); wishlist = new Set(want || []);
  let cs = wlgShareSplit(); if (!cs.length) cs = [wlgCentre([], travelOrigin())];
  const lay = wlgShareLayout(cs), ps = wlgSharePins(lay), C = countryCentroids(), layer = vgLayerNow("mid") || vgLayerNow("lo");
  const rows = ps.map((p) => { const L = lay[p.g], view = { lon: L.lon, lat: L.lat, r: L.R, cx: L.cx, cy: L.cy, w: STORY_W, h: STORY_H };
    const own = (ll) => { const u = vgUnitAt(layer, ll); return !!u && wlgFlatCode(u.code) === p.iso; };
    const proj = (ll) => globeProject(ll[0], ll[1], view), centre = [L.lon, L.lat];
    const ang = (ll) => { const a = tgVec(ll), b = tgVec(centre); return Math.acos(Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]))) / G_RAD; };
    const head = (q) => Math.hypot(q[0] - L.cx, q[1] - SHARE_PIN_HEAD - L.cy) + SHARE_PIN_R - L.R - Math.max(1, L.R / 26) / 4;
    const fails = (ll) => ang(ll) > WLG_PIN_DEG || head(proj(ll)) > 0;
    const dot = vgTinyDots(view, layer, vgColorsFor(layer, wlgMarks())).find((d) => d.code === p.iso);
    const u = layer.units.get(p.iso), start = dot && u ? u.c : C[p.iso], at = p.walk ? toward(start, centre, p.walk) : start, q = proj(at);
    // a walked pin: on its own land, the step before it failed; a dropped one: every step on its own land fails
    let walkOk = true;
    if (p.walk) walkOk = own(at) && !fails(at) && fails(toward(start, centre, p.walk - 0.5)) && own(toward(start, centre, p.walk - 0.5)) === (p.walk > 0.5 || own(start));
    if (p.drop === "far" || p.drop === "rim") for (let t = 0.5; t < ang(start) && !p.dot; t += 0.5) { const s = toward(start, centre, t); if (!own(s)) break; if (!fails(s)) { walkOk = false; break; } }
    return { iso: p.iso, g: p.g, near: near(p, lay), deg: p.deg, drop: p.drop, dot: p.dot, walk: p.walk, x: p.x, y: p.y,
             err: Math.max(Math.abs(q[0] - p.x), Math.abs(q[1] - p.y)), vis: q[2], degErr: Math.abs(ang(at) - p.deg), walkOk,
             dotErr: dot ? Math.hypot(dot.x - p.x, dot.y - p.y) : null, isDot: !!dot, fromC: Math.hypot(proj(C[p.iso])[0] - p.x, proj(C[p.iso])[1] - p.y),
             headR: Math.hypot(p.x - L.cx, p.y - SHARE_PIN_HEAD - L.cy) + SHARE_PIN_R - L.R,
             head: Math.hypot(p.x - L.cx, p.y - SHARE_PIN_HEAD - L.cy) + SHARE_PIN_R - L.R - Math.max(1, L.R / 26) / 4, tip: Math.hypot(p.x - L.cx, p.y - L.cy) / L.R }; });
  return { n: lay.length, R: lay.map((g) => g.R), rows, marks: wlgMarkIsos([...visited]).length, layer: layer.name }; }
T("doug", () => run(DOUG));
T("tiny", () => run(TINY));
T("tiny_lo", () => { const m = _vgLayerOk.get("mid"); _vgLayerOk.delete("mid"); try { return run(TINY.concat(["BS"])); } finally { _vgLayerOk.set("mid", m); } });
T("uk", () => run(["GB-ENG", "GB-SCT", "GB-WLS", "GB", "FR"]));
T("want", () => run(["FR", "DE"], ["NZ", "KE", "FR"]));
T("aq", () => run(["FR", "AQ", "JP"]));
T("europe", () => run(["FR", "DE", "IT", "ES", "PT", "GB-ENG", "GR"]));
T("turkey", () => run(DOUG.concat(["NZ", "TR"])));
function heavyList() { const sp = placeSpans(), C = countryCentroids(), all = Object.keys(C).filter((i) => i !== "-99" && i !== "AQ" && i !== "GB");
  const tiny = all.filter((i) => sp[i] < 1.5).slice(0, 20), rest = all.filter((i) => !(sp[i] < 1.5)).slice(0, 98);
  return tiny.concat(["GB-ENG", "GB-SCT"], rest); }
T("heavy", () => run(heavyList()));
T("heavy_ki", () => run(heavyList().concat(["KI"])));
T("draw", () => { visited = new Set(DOUG); wishlist = new Set();
  const cv = vgRecCanvas(4320, 7680), x = cv.getContext("2d"); x.scale(4, 4); const k0 = cv.ops.length;
  const n = wlgSharePinsDraw(x), ops = cv.ops.slice(k0), paths = vgPaths(cv.ops).filter((p) => p.i >= k0);
  let cs = wlgShareSplit(); const ps = wlgSharePins(wlgShareLayout(cs)).filter((p) => !p.drop);
  const fills = paths.filter((p) => /^fill\(path/.test(p.op) && p.cmds.length === 1 && p.cmds[0][0] === "svg");
  const strokes = paths.filter((p) => /^stroke\(path/.test(p.op));
  const dots = paths.filter((p) => p.op === "fill()" && p.cmds.length === 1 && p.cmds[0][0] === "arc");
  const at = (p, k) => { const s = vgStateAt(cv.ops, p.i), q = ps[k]; return s && Math.abs(s.m[0] - 4) < 1e-9 && Math.abs(s.m[3] - 4) < 1e-9 && !s.m[1] && !s.m[2]
    && Math.abs(s.m[4] - 4 * q.x) < 1e-6 && Math.abs(s.m[5] - 4 * q.y) < 1e-6; };
  return { n, pins: ps.length, fills: fills.length, strokes: strokes.length, dots: dots.length,
    svg: fills.every((p) => p.cmds[0][1] === SHARE_PIN_D), fillAt: fills.every(at), strokeAt: strokes.every(at), dotAt: dots.every(at),
    fillC: fills.every((p) => vgStateAt(cv.ops, p.i).fillStyle === "#ff4d57"), strokeC: strokes.every((p) => { const s = vgStateAt(cv.ops, p.i); return s.strokeStyle === "#0a0c10" && s.lineWidth === 0.8; }),
    dotC: dots.every((p) => vgStateAt(cv.ops, p.i).fillStyle === "#fff" && p.cmds[0].slice(1, 5).join() === [0, -12, 2.6, 0].join()),
    after: x.getTransform() }; });
T("draw_none", () => { visited = new Set(); wishlist = new Set(["NZ"]); const cv = vgRecCanvas(4320, 7680), x = cv.getContext("2d"); x.scale(4, 4);
  const k0 = cv.ops.length; return { n: wlgSharePinsDraw(x), ops: cv.ops.length - k0 }; });
T("svg", () => { const out = {};
  for (const [k, v, w] of [["doug", DOUG, []], ["mixed", MIXED_V, MIXED_W]]) { visited = new Set(v); wishlist = new Set(w);
    out[k + ":story"] = buildVisitedShareSVG("story", SHARE_PINS).svg; out[k + ":story-globe"] = buildVisitedShareSVG("story", SHARE_PINS, true).svg;
    out[k + ":landscape"] = buildVisitedShareSVG("landscape", SHARE_PINS).svg; }
  return out; });
T("errors", () => vgErrors.slice());
"""
R = jsc_json(DRV, {"WORLD": P("public", "world.geojson"), "GEO": P("public", "geo") + "/", "DOUG": DOUG, "TINY": TINY,
                  "MIXED_V": MIXED[0], "MIXED_W": MIXED[1]}, timeout=300)
errs = {k: v["ERR"] for k, v in R.items() if isinstance(v, dict) and "ERR" in v}
ok(not R.get("error") and not errs and R.get("errors") == [], "jsc ran every case %s" % (R.get("error") or errs or R.get("errors") or ""))
G = lambda k: R.get(k) if isinstance(R.get(k), dict) else {}


def kept(c):
    return [r for r in c.get("rows", []) if not r["drop"]]


d = G("doug")
rows = d.get("rows", [])
ok(d.get("n") == 2 and d.get("layer") == "mid" and len(rows) == 34 and d.get("marks") == 34 and len(kept(d)) == 34
   and not any(r["walk"] for r in rows) and sorted(r["iso"] for r in rows) == sorted(set(DOUG) - {"GB-ENG"} | {"GB"}),
   "Doug's 34 on 'mid': two globes, 34 pins (England as the UK; the map card has 33: no point for England), none left off, "
   "none walked (%s)" % [(r["iso"], r["drop"], r["walk"]) for r in rows if r["drop"] or r["walk"]])
bs = next((r for r in rows if r["iso"] == "BS"), {})
ok(rows and all(r["g"] == r["near"] for r in rows) and all(r["err"] < 1e-6 and r["degErr"] < 1e-6 and r["vis"] for r in rows)
   and [r["iso"] for r in rows if r["dot"]] == ["BS"] and bs.get("isDot") and bs.get("dotErr", 1) < 1e-6 and 2.5 < bs.get("fromC", 0) < 2.9
   and all(r["fromC"] < 1e-6 for r in rows if r["iso"] != "BS")
   and all(r["headR"] <= 0 for r in rows) and max(r["deg"] for r in rows) < 57.5
   and [r["y"] for r in rows] == sorted(r["y"] for r in rows),
   "each pin on the globe facing it most, its tip at globeProject's point of the map card's (to 1e-6, near side), but the "
   "Bahamas', drawn as a dot: at the dot's point (%.1f units from the centroid's); its head inside the disc (the closest "
   "%.1f units in), the farthest %.1f° from its centre (Japan, Europe's globe); listed top to bottom"
   % (bs.get("fromC", 0), -max(r["headR"] for r in rows) if rows else 0, max(r["deg"] for r in rows) if rows else 0))
ti, tl = G("tiny").get("rows", []), G("tiny_lo").get("rows", [])
small = ["BH", "CV", "LI", "MT", "SG", "VA", "VU"]
ok(len(ti) == 10 and not any(r["drop"] for r in ti) and sorted(r["iso"] for r in ti if r["dot"]) == small
   and all(r["isDot"] and r["dotErr"] < 1e-6 and r["err"] < 1e-6 for r in ti if r["dot"]) and all(not r["isDot"] for r in ti if not r["dot"])
   and G("tiny_lo").get("layer") == "lo" and len(tl) == 11 and not any(r["drop"] for r in tl) and all(r["fromC"] < 1e-6 for r in tl),
   "tiny places: each pinned in its dot's middle (to 1e-6; Cape Verde %.1f, Vanuatu %.1f units from the map card's point); "
   "on 'lo' (the card's fallback) all at the map card's point %s"
   % (next((r["fromC"] for r in ti if r["iso"] == "CV"), 0), next((r["fromC"] for r in ti if r["iso"] == "VU"), 0),
      [(r["iso"], r["drop"], round(r["fromC"], 2)) for r in ti + tl if r["drop"] or (r["dot"] and r["dotErr"] > 1e-6)]))
tk = {r["iso"]: r for r in G("turkey").get("rows", [])}
tr = tk.get("TR") or {}
ok(G("turkey").get("n") == 2 and len(tk) == 36 and not any(r["drop"] for r in tk.values()) and tr.get("g") == 0
   and 0 < tr.get("headR", 0) < 1.875 and tr.get("head", 1) <= 0 and 68 < tr.get("deg", 0) < 70,
   "Doug's 34 + New Zealand + Turkey: Turkey's head %.1f past R (on the rim ring's inner half, its outer quarter showing: "
   "kept), %.1f° from its centre; all 36 pinned" % (tr.get("headR", 0), tr.get("deg", 0)))
uk = G("uk").get("rows", [])
ok(sorted(r["iso"] for r in uk) == ["FR", "GB"] and all(not r["drop"] for r in uk),
   "England, Scotland, Wales and the UK: one UK pin %s" % [r["iso"] for r in uk])
ok(sorted(r["iso"] for r in G("want").get("rows", [])) == ["DE", "FR"],
   "Want places get no pin (Been FR DE, Want NZ KE FR: FR and DE) %s" % [r["iso"] for r in G("want").get("rows", [])])
ok(sorted(r["iso"] for r in G("aq").get("rows", [])) == ["FR", "JP"], "Antarctica marked: no pin (its medallion) %s" % [r["iso"] for r in G("aq").get("rows", [])])
eu = G("europe")
ok(eu.get("n") == 1 and eu.get("R") == [205] and len(eu.get("rows", [])) == 7 and len(kept(eu)) == 7 and all(r["g"] == 0 for r in eu["rows"]),
   "a one-globe Europe list: one globe (R 205), every place pinned on it %s" % [(r["iso"], round(r["deg"], 1), r["drop"]) for r in eu.get("rows", [])])
rule = lambda rows: all((r["drop"] is None) == (r["deg"] <= 75 and r["head"] <= 0) and (r["drop"] != "far" or r["deg"] > 75)
                        and (r["drop"] != "rim" or (r["deg"] <= 75 and r["head"] > 0)) and r["walkOk"] and r["err"] < 1e-6 for r in rows)
for key, n, label, kind, walks, stay in (
        ("heavy", 119, "120 places (England and Scotland one UK)", "far", {"ZA", "BW", "NA", "LS"}, "FK"),
        ("heavy_ki", 120, "the same + Kiribati (the split turns: Europe high on a globe)", "rim", {"FR", "MX"}, "GB")):
    hv = G(key)
    hr = hv.get("rows", [])
    wk = {r["iso"]: r["walk"] for r in hr if r["walk"]}
    ok(len(hr) == n and hv.get("n") == 2 and rule(hr) and any(r["drop"] == kind for r in hr) and walks <= set(wk)
       and any(r["iso"] == stay and r["drop"] for r in hr)
       and all(r["g"] == r["near"] for r in hr) and all(r["tip"] <= 1 - 1 / 52 for r in kept(hv)) and len(set(r["iso"] for r in hr)) == n,
       "%s: each once, on its nearer globe; kept exactly when its pin's point is within 75° and the head inside the rim ring's "
       "inner three quarters (R + R/104); a failing place walked half a degree a step on its own land to the first point "
       "that passes (walked: %s), left off when its land ends first; %d kept, left off (\"%s\" among them): %s; every kept "
       "tip inside the ring (the farthest %.3f R)"
       % (label, wk, len(kept(hv)), kind, [(r["iso"], r["drop"], round(r["deg"], 1)) for r in hr if r["drop"]],
          max([r["tip"] for r in kept(hv)] or [0])))
dr = G("draw")
ok(dr.get("n") == dr.get("pins") == 34 and dr.get("fills") == dr.get("strokes") == dr.get("dots") == 34 and dr.get("svg")
   and dr.get("fillAt") and dr.get("strokeAt") and dr.get("dotAt") and dr.get("fillC") and dr.get("strokeC") and dr.get("dotC")
   and dr.get("after") == {"a": 4, "b": 0, "c": 0, "d": 4, "e": 0, "f": 0},
   "wlgSharePinsDraw on the 4x card: 34 pins, each the SHARE_PIN_D path filled #ff4d57 and stroked #0a0c10 0.8 plus its "
   "white dot, at the pin's point (transform 4, 0, 0, 4, 4x, 4y); the transform back to 4x after %s"
   % {k: v for k, v in dr.items() if k not in ("svg",)})
ok(G("draw_none") == {"n": 0, "ops": 0}, "no Been place: no pin, nothing drawn %s" % G("draw_none"))
sv = R.get("svg") if isinstance(R.get("svg"), dict) else {}
got = {k: hashlib.sha256(v.encode("utf-8")).hexdigest()[:16] for k, v in sv.items()}
ok(got == SHARE_SVG_UNTOUCHED, "the map cards (story, landscape) and the globe card's SVG are main 6a28aba's, byte for byte "
   "(Doug's 34; a mixed list with Antarctica, Singapore, Malta, Scotland and Wants) %s"
   % {k: v for k, v in got.items() if SHARE_SVG_UNTOUCHED.get(k) != v})

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
