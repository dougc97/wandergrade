"""The Wander List's Map | 🌍 Globe view (round 20). No network, no server
process: styles.css, index.html and app.js read as text, and app.js's own
functions run under jsc (scripts/appjs_harness.js).

    /usr/bin/python3 scripts/test_wander_globe.py

What it holds the code to (Task 6, the switch and the box):
  * index.html's head script reads localStorage "wg_wlview" in its own
    try/catch and sets html[data-wlv="globe"] before first paint only for the
    exact string "globe" (anything else, nothing stored, or storage throwing:
    Map, the default);
  * styles.css: in Globe view #visitedMap is a near-square box, as tall as
    the map is wide up to 480px (100cqw of .vmapwrap, which is the existing
    first outside-media .vmapwrap rule made an inline-size container), 360px
    where container units are missing; full screen sizes it by the stage;
    the flat svg is hidden (B1 Task 6: ＋/－ show at every width, zooming
    the globe);
  * app.js: wlView/setWlView keep html[data-wlv] (the one source of truth)
    and wg_wlview in step, and survive a throwing localStorage; the switch
    (_wlg.ui) is a radiogroup "View" with two radio buttons "Map" and
    "🌍 Globe" (the emoji aria-hidden), aria-checked + roving tabindex, any
    arrow key selects and focuses the other one; a click selects; wlgPress
    (capture pointerdown on #visitedMap) stops a press on the switch before
    attachMapZoom sees it and clears its click guard, and wlgRelease does the
    same for that press's pointerup, so a pan left over from earlier can't
    swallow the switch's click; wlgAttach puts the switch back after every
    drawMap and draws the globe when Globe is on; renderVisited calls it
    right after drawMap;
  * no class name of this round starts ad/adv/sponsor/banner/promo
    (EasyList).
Tasks 7-8 (the globe, its story image) are listed at their sections below.
Task 9, the counts: wlCount posts the event's name alone (no credentials,
no referrer, never awaited, a failure swallowed); globe_open once per page
view at the globe's first visible paint, globe_image after a globe story
image's toBlob; the two pings are the only ones in app.js.
Task 10, accessibility: wlgLabel names the globe box (role img) from
visited.size / wishlist.size, set when the box is made, each time it's
shown and on every renderVisited (wlgAttach); renderVisited notes the
focused switch button before drawMap rewrites the map and wlgAttach gives
it focus back (preventScroll); the fixed interim label is gone.
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
APP = open(P("public", "app.js"), encoding="utf-8").read()
HTML = open(P("public", "index.html"), encoding="utf-8").read()
CSS = open(P("public", "styles.css"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
HEAD = HTML[HTML.index("<head>"):HTML.index("</head>")]


def jsc_run(prog, timeout=120):
    fd, sp = tempfile.mkstemp(suffix=".js")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(prog)
    try:
        r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=timeout)
    finally:
        os.unlink(sp)
    return r


# --- styles.css --------------------------------------------------------------------
def css_rules(text):
    """(at-rule preludes joined, or "", normalised selector list, body) for every
    style rule, through any nesting of @media / @container / @supports."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out, stack, buf, i = [], [], "", 0
    while i < len(text):
        c = text[i]
        if c == "{":
            pre = " ".join(buf.split())
            buf = ""
            if pre.startswith("@") and not pre.startswith(("@font-face", "@page")):
                stack.append(pre)
            else:
                j = text.index("}", i)
                out.append((" ".join(stack), re.sub(r"\s*,\s*", ", ", pre), text[i + 1:j]))
                i = j
        elif c == "}":
            buf = ""
            if stack:
                stack.pop()
        else:
            buf += c
        i += 1
    return out


RULES = css_rules(CSS)


def decls(sel, prop):
    """Every value of `prop`, in order, in the rules whose selector list is exactly `sel` (any media)."""
    vals = []
    for m, s, b in RULES:
        if s == sel:
            vals += [v.strip() for v in re.findall(r"(?:^|;)\s*%s\s*:\s*([^;]+)" % re.escape(prop), b)]
    return vals


def first_rule(sel):
    for m, s, b in RULES:
        if s == sel and m == "":
            return b
    return ""


def spec(sel):
    """CSS specificity (ids, classes + attributes + pseudo-classes, types) of one selector."""
    s = re.sub(r"\[[^\]]*\]", lambda m: " .ATTR ", sel)       # attributes count as classes
    ids = len(re.findall(r"#[\w-]+", s))
    cls = len(re.findall(r"\.[\w-]+", s)) + len(re.findall(r"(?<!:):[\w-]+", s))
    types = len(re.findall(r"(?:^|[\s>+~])([a-zA-Z][\w-]*)", s))
    return (ids, cls, types)


snip = re.search(r'try\{[^}]*wg_wlview[^}]*\}catch\(e\)\{\}', HEAD)        # its own try/catch in the head script
results.append(ok(snip, "head script reads wg_wlview in its own try/catch"))


def run_head_all(vals):
    prog = """var cases = %s, res = [];
cases.forEach(function (val) {
  var attrs = {};
  var doc = { documentElement: { setAttribute: function (k, v) { attrs[k] = String(v); } } };
  var ls = { getItem: function (k) { if (val === "THROW") throw new Error("denied"); return k === "wg_wlview" ? val : null; } };
  (function (document, localStorage) { %s })(doc, ls);
  res.push("data-wlv" in attrs ? attrs["data-wlv"] : null);
});
print(JSON.stringify(res));""" % (json.dumps(vals), snip.group(0) if snip else "")
    r = jsc_run(prog, 30)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return [("ERR", r.stdout[-300:], r.stderr[-300:])] * len(vals)


CASES = (("globe", "globe"), ("Globe", None), ("3d", None), ("", None), (None, None), ("THROW", None))
got = run_head_all([v for v, _ in CASES]) if snip else [None] * len(CASES)
for (val, want), g in zip(CASES, got):
    results.append(ok(snip and g == want, f"pre-paint for wg_wlview={val!r} -> {g!r}"))

results.append(ok(decls('html[data-wlv="globe"] #visitedMap', "height") == ["360px", "min(100cqw, 480px, calc(100svh - 40px))"]
                  and decls('html[data-wlv="globe"] #visitedMap', "aspect-ratio") == ["auto"]
                  and re.search(r"position:\s*relative", first_rule(".vmapwrap"))
                  and re.search(r"container-type:\s*inline-size", first_rule(".vmapwrap")),
                  "Globe box: near-square, at most 480px, 360px without container units; the container is the "
                  "existing .vmapwrap rule %r" % decls('html[data-wlv="globe"] #visitedMap', "height")))
results.append(ok(decls('html[data-wlv="globe"] #visitedMap', "background") == ["var(--mapbg)"]
                  and decls('html[data-wlv="globe"] #visitedMap', "border-radius") == ["8px"],
                  "the Globe box wears the flat map's background and corners (the hidden svg had them)"))
results.append(ok(decls('html[data-wlv="globe"] .mapfs #visitedMap', "height") == ["auto"],
                  "full screen sizes the globe by the stage"))
results.append(ok(decls('html[data-wlv="globe"] #visitedMap > svg', "display") == ["none"],
                  "Globe view hides the flat map's svg (the zoom buttons' own svgs are not direct children)"))
# B1 Task 6: ＋/－ zoom the globe, shown in Globe view at every width: no rule hides them under html[data-wlv="globe"],
# and a top-level override after the <=760px block (which hides them on every phone map) outranks that rule
zsel = 'html[data-wlv="globe"] #visitedMap .mapzoom [data-z="in"], html[data-wlv="globe"] #visitedMap .mapzoom [data-z="out"]'
hide_g = [s for m, s, b in RULES if 'data-wlv="globe"' in s and re.search(r'data-z="(in|out)"', s) and re.search(r"display:\s*none", b)]
z_at = [i for i, (m, s, b) in enumerate(RULES) if s == zsel and m == ""]
z760 = [i for i, (m, s, b) in enumerate(RULES) if s == '.map .mapzoom [data-z="in"], .map .mapzoom [data-z="out"]' and "max-width: 760px" in m]
results.append(ok(not hide_g and decls(zsel, "display") == ["block"] and len(z_at) == 1 and z760 and z_at[0] > z760[0]
                  and spec('html[data-wlv="globe"] #visitedMap .mapzoom [data-z="in"]') > spec('.map .mapzoom [data-z="in"]')
                  and spec('html[data-wlv="globe"] #visitedMap .mapzoom [data-z="in"]') > spec('.mapfs .map .mapzoom [data-z="in"]'),
                  "B1: ＋/－ shown in Globe view at every width (nothing hides them there %s; the override comes after the "
                  "phone rule and outranks it %r > %r)" % (hide_g, spec('html[data-wlv="globe"] #visitedMap .mapzoom [data-z="in"]'),
                                                           spec('.map .mapzoom [data-z="in"]'))))
# B1-1b: up to 760px, inline in Globe view, ⛶ and ⌂ keep origin/main's place (top right, ⌂ under ⛶) and － ＋ sit in a
# row in the bottom-right corner (6px up, 4px apart), the column spanning the box but only its buttons taking touches;
# full screen (html.mapfs-open), Map view and desktop keep the column (wander_globe_check switch/zoom_buttons measure it)
pz = 'html[data-wlv="globe"]:not(.mapfs-open) #visitedMap .mapzoom'
pzr = {s: (m, b) for m, s, b in RULES if s.startswith(pz)}
pzd = lambda s, prop: re.findall(r"(?:^|;)\s*%s:\s*([^;]+?)\s*(?=;|$)" % re.escape(prop), (pzr.get(s) or ("", ""))[1])
results.append(ok(all("max-width: 760px" in m for m, b in pzr.values()) and len(pzr) == 8
                  and pzd(pz, "display") == ["grid"] and pzd(pz, "bottom") == ["6px"] and pzd(pz, "gap") == ["6px 4px"]
                  and pzd(pz, "grid-template-columns") == ["32px 32px"] and pzd(pz, "grid-template-rows") == ["32px 32px 1fr 32px"]
                  and pzd(pz, "pointer-events") == ["none"] and pzd(pz + " button", "pointer-events") == ["auto"]
                  and [pzd(pz + ' [data-z="%s"]' % z, "grid-area") for z in ("fs", "reset", "out", "in")] == [["1 / 2"], ["2 / 2"], ["4 / 1"], ["4 / 2"]],
                  "B1-1b: phones, inline Globe view: ⛶ ⌂ top right as origin/main, － ＋ a row in the bottom-right corner, only the "
                  "buttons take touches; not in full screen %s" % sorted(pzr)))
# B1-1b review pass 2: － and ＋ keep their 32px look but take touches 40 x 44: an empty ::after 6px past each outer side
# and 2px into the 4px gap (the two areas meet in its middle, never overlap); its insets count from the padding box, 1px
# inside the button's border (7px, 3px: measured in the browser, elementFromPoint 5px past each edge and either side of
# the gap's middle)
_hz = lambda z: (pzd(pz + ' [data-z="%s"]::after' % z, "content"), pzd(pz + ' [data-z="%s"]::after' % z, "position"),
                 pzd(pz + ' [data-z="%s"]::after' % z, "inset"), pzd(pz + ' [data-z="%s"]' % z, "position"))
results.append(ok(_hz("out") == (['""'], ["absolute"], ["-7px -3px -7px -7px"], ["relative"])
                  and _hz("in") == (['""'], ["absolute"], ["-7px -7px -7px -3px"], ["relative"])
                  and not [s for m, s, b in RULES if "::after" in s and "mapzoom" in s and s not in (pz + ' [data-z="out"]::after', pz + ' [data-z="in"]::after')],
                  "B1-1b review pass 2: on phones (inline Globe view) － and ＋ take touches 40 x 44 (::after 6px past the outer "
                  "sides, 2px into the gap), 32px to the eye; nothing else gets a hit area %s" % [_hz("out"), _hz("in")]))
tsel = 'html[data-wlv="globe"] #visitedMap.wlgzoom, html[data-wlv="globe"] .mapfs #visitedMap'
results.append(ok(decls(tsel, "touch-action") == ["none !important"]
                  and spec('html[data-wlv="globe"] #visitedMap.wlgzoom') > spec('html[data-wlv="globe"] #visitedMap')
                  and spec('html[data-wlv="globe"] .mapfs #visitedMap') > spec('html[data-wlv="globe"] #visitedMap'),
                  "B1: zoomed in (.wlgzoom) or in full screen the host is touch-action none !important, more specific than "
                  "the Globe view host rule %r" % decls(tsel, "touch-action")))

# the switch's place: top left at every width and in both views (anchored to the box's top, which stays put
# when Globe view makes the box taller: bottom-anchored it jumped 200-285px from under the pointer; top right on
# phones it hid Europe on the flat map); phones get its two icons, the words visually hidden (still its names).
# Replaces Doug's approval 1 (top right on phones, bottom from 561px): for his OK at the checkpoint.
base_r = first_rule(".wlview")
placed = [(m, s) for m, s, b in RULES if s == ".wlview" and re.search(r"\b(top|right|bottom|left|transform):", b)]
phone_t = [b for m, s, b in RULES if s == ".wlview .wlvt" and "max-width: 560px" in m]
phone_i = [b for m, s, b in RULES if s == ".wlview .wlvi, .wlview [data-v=\"map\"] .wlvi" and "max-width: 560px" in m]
fc = [b for m, s, b in RULES if s == '.wlview button[aria-checked="true"]' and "forced-colors: active" in m]
results.append(ok(re.search(r"position:\s*absolute", base_r) and re.search(r"z-index:\s*5\b", base_r)
                  and re.search(r"height:\s*32px", base_r) and re.search(r"background:\s*var\(--card\)", base_r)
                  and "inset 0 0 0 1px var(--line)" in base_r,
                  ".wlview: absolute, z-index 5, a 32px card pill with the zoom buttons' 1px line"))
results.append(ok(re.search(r"top:\s*10px", base_r) and re.search(r"left:\s*10px", base_r) and placed == [("", ".wlview")],
                  "top 10px, left 10px at every width, in both views (no other rule moves it) %s" % placed))
results.append(ok(phone_t and re.search(r"clip-path:\s*inset\(50%\)", phone_t[0]) and re.search(r"width:\s*1px", phone_t[0])
                  and "display" not in phone_t[0] and phone_i and re.search(r"display:\s*inline", phone_i[0]),
                  "≤560px: the icons only, the words visually hidden (not display none: still the buttons' names)"))
results.append(ok(fc and re.search(r"background:\s*Highlight", fc[0]) and re.search(r"color:\s*HighlightText", fc[0])
                  and re.search(r"forced-color-adjust:\s*none", fc[0]),
                  "forced colours: the checked option in the system's selected colours (the green fill is dropped there)"))
btn = decls(".wlview button", "height")
chk = [b for m, s, b in RULES if s == '.wlview button[aria-checked="true"]' and m == ""]
results.append(ok(btn == ["32px"] and chk and re.search(r"background:\s*var\(--green-fill\)", chk[0])
                  and re.search(r"color:\s*#fff\b", chk[0]),
                  "32px-tall buttons; the checked one in the site green with white text"))

# this round's class names (not a diff: app.js already has 21 adv* classes, so the scan is of our own code)
fn_bodies = re.findall(r"^function (?:wl\w*|setWlView|stayGlobe\w*)\(.*?^\}", APP, re.M | re.S)
OURS = set(re.findall(r"(?<![\w-])\.((?:wl|stay)[\w-]*)", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)))
for body in fn_bodies:
    for grp in re.findall(r'class="([^"]+)"', body) + re.findall(r'className\s*=\s*"([^"]+)"', body):
        OURS.update(grp.split())
results.append(ok(OURS and "wlview" in OURS and not [c for c in OURS if re.match(r"(ad|adv|sponsor|banner|promo)", c)],
                  "this round's class names %s" % sorted(OURS)))

# app.js wiring: the switch is put back right after every drawMap; one capture-phase press listener
rv = re.search(r"^function renderVisited\(\).*?^\}", APP, re.M | re.S)
results.append(ok(rv and re.search(r'(\}|wlMapLook), "Your travel map"\);\s*wlgAttach\(\$\("visitedMap"\)(, wlFocus)?\);', rv.group(0)),
                  "renderVisited calls wlgAttach($(\"visitedMap\")) right after drawMap"))
bv = re.search(r"^function buildVisited\(\).*?^\}", APP, re.M | re.S)
bvs = bv.group(0) if bv else ""
results.append(ok(bvs.count('addEventListener("pointerdown", wlgPress, true)') == 1
                  and bvs.count('addEventListener("pointerup", wlgRelease, true)') == 1
                  and bvs.count('addEventListener("pointercancel", wlgRelease, true)') == 1
                  and "wlgUI()" in bvs and bvs.index("wlgUI()") < bvs.rindex("renderVisited();"),
                  "buildVisited makes the switch before its first render and adds the capture-phase press listeners once"))
results.append(ok(not re.search(r"\b(wlg\w*|setWlView|wlView|_wlg)\b", (re.search(r"^function drawMap\(.*?^\}", APP, re.M | re.S) or [""])[0])
                  and not re.search(r"\b(wlg\w*|setWlView|wlView|_wlg)\b", (re.search(r"^function attachMapZoom\(.*?^\}", APP, re.M | re.S) or [""])[0]),
                  "drawMap and attachMapZoom don't know about the globe view"))

# --- app.js under jsc ----------------------------------------------------------------
DRIVER = r"""
// the harness's stub elements have no insertBefore and never set parentNode: give them the DOM's answer
const __mk0 = document.createElement, __ins = function (c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1);
  this.children.unshift(c); c.parentNode = this; return c; }, __app = function (c) { const i = this.children.indexOf(c);
  if (i >= 0) this.children.splice(i, 1); this.children.push(c); c.parentNode = this; return c; };
const __dom = (e) => { e.insertBefore = __ins; e.appendChild = __app; return e; };
document.createElement = function () { return __dom(__mk0.apply(this, arguments)); };
__dom(document.getElementById("visitedMap"));
var R = {};
function T(n, f) { try { R[n] = f(); } catch (e) { R[n] = { ERR: String(e) + " " + (e.stack || "").split("\n").slice(0, 3).join(" | ") }; } }
const de = document.documentElement, host = document.getElementById("visitedMap");
const st = (b) => [b.getAttribute("aria-checked"), b.getAttribute("tabindex")];
const LS = globalThis.localStorage;
T("ui", () => { const ui = wlgUI(), again = wlgUI(); const [m, g] = [_wlg.btns.map, _wlg.btns.globe];
  return { same: ui === again && ui === _wlg.ui, cls: ui.className, role: ui.getAttribute("role"), label: ui.getAttribute("aria-label"),
           kids: ui.children.length, first: ui.children[0] === m, second: ui.children[1] === g,
           m: [m.getAttribute("type"), m.getAttribute("role"), m.innerHTML, m.dataset.v],
           g: [g.getAttribute("type"), g.getAttribute("role"), g.innerHTML, g.dataset.v] }; });
T("default", () => { de.removeAttribute("data-wlv"); LS.clear(); wlgSync(); return { view: wlView(), m: st(_wlg.btns.map), g: st(_wlg.btns.globe) }; });
T("set_globe", () => { setWlView("globe"); return { attr: de.getAttribute("data-wlv"), key: LS.getItem("wg_wlview"), view: wlView(),
                                                    m: st(_wlg.btns.map), g: st(_wlg.btns.globe) }; });
T("set_map", () => { setWlView("map"); return { attr: de.getAttribute("data-wlv"), key: LS.getItem("wg_wlview"), view: wlView(),
                                                m: st(_wlg.btns.map), g: st(_wlg.btns.globe) }; });
T("throwing_storage", () => { const boom = () => { throw new Error("denied"); };
  globalThis.localStorage = { getItem: boom, setItem: boom, removeItem: boom, clear: boom };
  const out = {}; try { setWlView("globe"); out.g = [de.getAttribute("data-wlv"), wlView(), st(_wlg.btns.globe)];
                        setWlView("map"); out.m = [de.getAttribute("data-wlv"), wlView(), st(_wlg.btns.map)]; }
  catch (e) { out.threw = String(e); }
  globalThis.localStorage = LS; return out; });
T("keys", () => { setWlView("map"); let focused = null; const pd = { n: 0 };
  _wlg.btns.map.focus = () => { focused = "map"; }; _wlg.btns.globe.focus = () => { focused = "globe"; };
  const key = (k, t) => { focused = null; const e = { key: k, target: t, preventDefault() { pd.n++; } }; _wlg.ui.onkeydown(e); return [wlView(), focused]; };
  return { right: key("ArrowRight", _wlg.btns.map), left: key("ArrowLeft", _wlg.btns.globe), down: key("ArrowDown", _wlg.btns.map),
           up: key("ArrowUp", _wlg.btns.globe), tab: key("Tab", _wlg.btns.map), enter: key("Enter", _wlg.btns.map), pd: pd.n }; });
T("click", () => { setWlView("map"); _wlg.ui.onclick({ target: _wlg.btns.globe, stopPropagation() {} }); const a = wlView();
  _wlg.ui.onclick({ target: _wlg.btns.globe, stopPropagation() {} }); const b = wlView();
  _wlg.ui.onclick({ target: _wlg.btns.map, stopPropagation() {} }); const c = wlView();
  _wlg.ui.onclick({ target: _wlg.ui, stopPropagation() {} }); return [a, b, c, wlView()]; });
T("press", () => {
  // the harness's contains() is always false: give the switch the DOM's answer
  _wlg.ui.contains = (t) => t === _wlg.ui || t === _wlg.btns.map || t === _wlg.btns.globe;
  const ev = (t, id) => ({ target: t, currentTarget: host, pointerId: id, sp: 0, stopPropagation() { this.sp++; } });
  const out = {};
  for (const v of ["map", "globe"]) { setWlView(v);
    host._dragJustHappened = true; const a = ev(_wlg.btns.globe, 7); wlgPress(a);
    const flagAfterDown = host._dragJustHappened;
    host._dragJustHappened = true; const u = ev(_wlg.btns.globe, 7); wlgRelease(u); const flagAfterUp = host._dragJustHappened;
    const u2 = ev(_wlg.btns.globe, 7); host._dragJustHappened = true; wlgRelease(u2);        // only that press's first release
    host._dragJustHappened = true; const o = ev(host, 8); wlgPress(o); const ou = ev(host, 8); wlgRelease(ou);
    out[v] = { down: [a.sp, flagAfterDown], up: [u.sp, flagAfterUp], again: u2.sp, other: [o.sp, ou.sp] }; }
  return out; });
T("attach", () => { let shown = 0; const real = wlgShow; wlgShow = () => { shown++; };
  const h = document.createElement("div"); setWlView("map"); shown = 0; wlgAttach(h);
  const map = { has: h.children.indexOf(_wlg.ui) >= 0, shown };
  de.setAttribute("data-wlv", "globe"); shown = 0; const h2 = document.createElement("div"); wlgAttach(h2);
  const globe = { has: h2.children.indexOf(_wlg.ui) >= 0, shown };
  de.removeAttribute("data-wlv"); shown = 0; setWlView("globe"); const viaSet = shown; setWlView("map");
  wlgShow = real; return { map, globe, viaSet }; });
print(JSON.stringify(R));
"""
r = jsc_run(HARNESS + "\n" + APP + "\n" + DRIVER)
try:
    J = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    J = {}
    print("jsc output:", r.stdout[-1500:], r.stderr[-1500:])
G = lambda k: J.get(k) or {}
errs = {k: v["ERR"] for k, v in J.items() if isinstance(v, dict) and "ERR" in v}
results.append(ok(J and not errs, "jsc ran every case %s" % (errs or "")))
u = G("ui")
results.append(ok(u.get("same") and u.get("cls") == "wlview" and u.get("role") == "radiogroup" and u.get("label") == "View"
                  and u.get("kids") == 2 and u.get("first") and u.get("second")
                  and u.get("m") == ["button", "radio", '<span class="wlvi" aria-hidden="true">🗺️</span><span class="wlvt">Map</span>', "map"]
                  and u.get("g") == ["button", "radio", '<span class="wlvi" aria-hidden="true">🌍</span><span class="wlvt">Globe</span>', "globe"],
                  "the switch: one radiogroup \"View\" with radio buttons named Map and Globe by their words (icons aria-hidden) %s" % u))
results.append(ok(G("default") == {"view": "map", "m": ["true", "0"], "g": ["false", "-1"]},
                  "Map by default: Map checked and the one Tab stop %s" % G("default")))
results.append(ok(G("set_globe") == {"attr": "globe", "key": "globe", "view": "globe", "m": ["false", "-1"], "g": ["true", "0"]},
                  "setWlView(\"globe\"): html[data-wlv], wg_wlview, Globe checked and the Tab stop %s" % G("set_globe")))
results.append(ok(G("set_map") == {"attr": None, "key": None, "view": "map", "m": ["true", "0"], "g": ["false", "-1"]},
                  "setWlView(\"map\"): attribute and key removed, Map checked %s" % G("set_map")))
results.append(ok(G("throwing_storage") == {"g": ["globe", "globe", ["true", "0"]], "m": [None, "map", ["true", "0"]]},
                  "a throwing localStorage: the view still switches %s" % G("throwing_storage")))
k = G("keys")
results.append(ok(k.get("right") == ["globe", "globe"] and k.get("left") == ["map", "map"] and k.get("down") == ["globe", "globe"]
                  and k.get("up") == ["map", "map"] and k.get("tab") == ["map", None] and k.get("enter") == ["map", None]
                  and k.get("pd") == 4,
                  "arrows select and focus the other option (ArrowRight on Map -> Globe); Tab/Enter left alone %s" % k))
results.append(ok(G("click") == ["globe", "globe", "map", "map"], "a click selects that option %s" % G("click")))
pr = G("press")
want_press = {"down": [1, False], "up": [1, False], "again": 0, "other": [0, 0]}
results.append(ok(pr.get("map") == want_press and pr.get("globe") == dict(want_press, other=[1, 1]),
                  "a press on the switch never reaches attachMapZoom (down and its release stopped, click guard "
                  "cleared), in both views; a press elsewhere passes in Map view, and is stopped (with its release) "
                  "in Globe view %s" % pr))
a = G("attach")
results.append(ok(a == {"map": {"has": True, "shown": 0}, "globe": {"has": True, "shown": 1}, "viaSet": 1},
                  "wlgAttach puts the switch in the host and draws the globe only in Globe view; setWlView(\"globe\") draws it %s" % a))

# --- Task 7: the globe view ------------------------------------------------------------
# B1 Task 7 (Doug's Q1): at k 1 inline the host is pan-y !important (a swipe that starts up or down scrolls the
# page; two fingers pinch the globe, not the page), beating attachMapZoom's inline none; zoomed in (.wlgzoom) or in
# full screen the more specific touch-action none !important rule (Task 6) takes over
results.append(ok(decls('html[data-wlv="globe"] #visitedMap', "touch-action") == ["pan-y !important"]
                  and spec('html[data-wlv="globe"] #visitedMap.wlgzoom') > spec('html[data-wlv="globe"] #visitedMap')
                  and spec('html[data-wlv="globe"] .mapfs #visitedMap') > spec('html[data-wlv="globe"] #visitedMap'),
                  "Globe view: touch-action pan-y !important on the host (beats attachMapZoom's inline none; a child can't "
                  "loosen it; no page pinch over the globe), the .wlgzoom/.mapfs none rule more specific %r"
                  % decls('html[data-wlv="globe"] #visitedMap', "touch-action")))
wl_rules = [(m, s, b) for m, s, b in RULES if ".wlglobe" in s]
results.append(ok(wl_rules and not [s for m, s, b in wl_rules if "touch-action" in b],
                  "no touch-action in any .wlglobe rule %s" % [s for m, s, b in wl_rules]))
results.append(ok(decls(".wlglobe", "display") == ["none"] and decls(".wlglobe", "position") == ["absolute"]
                  and decls(".wlglobe", "inset") == ["0"] and decls(".wlglobe", "overflow") == ["hidden"]
                  and decls('html[data-wlv="globe"] .wlglobe', "display") == ["block"]
                  and not [s for m, s, b in RULES if re.search(r"\.wlglobe canvas\b", s)],
                  ".wlglobe: absolute over the whole box, its content clipped to it, shown only in Globe view; no rule "
                  "sizes every canvas in it (the decoration canvases sit at their own rects)"))
# B1 Task 5: the vector stack. back (halo), map, the light (the page's shade canvas, multiplied by the compositor),
# front (limb, gloss, rim) canvases in one isolated .wlgstack, the map canvas absolute over the whole box, the
# others absolute at the inline rects wlgPaint gives them; the stack is what a zoom gesture's CSS transform scales
# (about its top left corner).
results.append(ok(decls(".wlgstack", "position") == ["absolute"] and decls(".wlgstack", "inset") == ["0"]
                  and decls(".wlgstack", "transform-origin") == ["0 0"] and decls(".wlgstack", "isolation") == ["isolate"]
                  and decls(".wlgstack > .wlgshade", "mix-blend-mode") == ["multiply"]
                  and decls(".wlgstack > canvas", "position") == ["absolute"] and decls(".wlgstack > canvas", "display") == ["block"]
                  and decls(".wlgstack > .wlgmap", "inset") == ["0"] and decls(".wlgstack > .wlgmap", "width") == ["100%"]
                  and decls(".wlgstack > .wlgmap", "height") == ["100%"],
                  ".wlgstack: absolute over the box, transform-origin 0 0, isolated; its canvases absolute; the map canvas "
                  "(.wlgmap) inset 0, 100% x 100%; the light (.wlgshade) mix-blend-mode multiply"))
WLS = APP[APP.find("// ---- Wander List: Map | 🌍 Globe (round 20)"):APP.find("function renderVisited()")]
SG = APP[APP.find("// ---- small globes"):APP.find("// ---- end of small globes")]
gone = [n for n in ("WLG_MOVE_SCALE", "WLG_SPIN_SHARP", "WLG_SHARP_PX", "WLG_DRAG_MS", "WLG_DRAG_K", "WLG_DRAG_LAT_Q",
                    "wlgSharp", "function wlgPace(", "_wlg.scale", "_wlg.sharp", "_wlg.base", "dragKFor") if n in APP]
results.append(ok(WLS and re.search(r"^const WLG_K_MAX = 8;", WLS, re.M) and re.search(r"^const VG_SETTLE_MS = 150, VG_DPR_MAX = 3\b", SG, re.M)
                  and re.search(r"^const WLG_SPIN_DEG_PER_S = 6, WLG_SPIN_FPS = 30;", WLS, re.M) and not gone,
                  "B1: WLG_K_MAX 8 and the spin's WLG_SPIN_FPS 30 (Wander List), VG_SETTLE_MS 150 and VG_DPR_MAX 3 (small "
                  "globes); the raster move scale, sharp cap, drag steps and their pacing gone %s" % gone))
# B1 Task 7: the Wander List's drag is the vector one (vgDragStep, vgDirLock, VG_DEAD_PX 3, VG_LOCK_PX 8 in the
# small-globes section): its section names none of round 23's raster turn or the retired raster constants
gone7 = [n for n in ("globeTurn", "globeRebase", "globeAt", "globeSettle", "WLG_DRAG_", "WLG_SHARP_PX", "WLG_MOVE_SCALE", "WLG_SPIN_STEP")
         if re.search(r"\b%s" % n, WLS)]
results.append(ok(WLS and not gone7 and re.search(r"^const VG_DEAD_PX = 3, VG_LOCK_PX = 8, VG_SLOP_PX = 16;", SG, re.M)
                  and re.search(r"^function vgDragStep\(c, dx, dy, r, latMax\) \{", SG, re.M) and re.search(r"^function vgDirLock\(dx, dy\) \{", SG, re.M),
                  "B1 Task 7: vgDragStep, vgDirLock, VG_DEAD_PX 3, VG_LOCK_PX 8 and VG_SLOP_PX 16 in the small-globes section; the Wander List "
                  "section names none of globeTurn, globeRebase, globeAt, globeSettle, WLG_DRAG_, WLG_SHARP_PX, WLG_MOVE_SCALE, "
                  "WLG_SPIN_STEP %s" % gone7))
# B1 Task 6: the zoom buttons' clicks, the wheel (non-passive: ⌘/Ctrl, and a plain wheel in full screen, zoom the
# globe) and Safari's pinch, all capture phase on #visitedMap, before attachMapZoom's own (B1-1c: no double-click
# or double-tap zoom: a tap marks, so a double-tap would mark then unmark, and rapid taps on neighbours would zoom)
results.append(ok(bvs.count('addEventListener("click", wlgZoomBtn, true)') == 1
                  and bvs.count('addEventListener("wheel", wlgWheel, { capture: true, passive: false })') == 1
                  and bvs.count('addEventListener("gesturestart", wlgGesture, true)') == 1
                  and bvs.count('addEventListener("gesturechange", wlgGesture, true)') == 1
                  and "dblclick" not in bvs
                  and not re.search(r"\b(wlgHome|wlgStopInGlobe|wlgDbl|wlgDblClick|VG_DBL_MS|VG_DBL_PX|lastTap)\b", APP),
                  "buildVisited: capture-phase zoom buttons, a non-passive wheel and Safari's gesture events (added once), no "
                  "dblclick listener; wlgHome, wlgStopInGlobe and (B1-1c) wlgDbl, wlgDblClick, VG_DBL_MS, VG_DBL_PX, lastTap gone"))
for fn in ("drawMap", "startGlobe", "drawGlobe", "attachMapZoom", "globeRaster", "globeDraw", "globeGeo", "globeMask"):
    body = (re.search(r"^function %s\(.*?^\}" % fn, APP, re.M | re.S) or [""])[0]
    results.append(ok(body and not re.search(r"\b(wlg\w*|_wlg|WLG_\w+)\b", body), "%s knows nothing of the Wander List globe" % fn))

DRIVER7 = r"""
// the harness's stub elements have no insertBefore and never set parentNode: give them the DOM's answer
const __mk0 = document.createElement, __ins = function (c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1);
  this.children.unshift(c); c.parentNode = this; return c; }, __app = function (c) { const i = this.children.indexOf(c);
  if (i >= 0) this.children.splice(i, 1); this.children.push(c); c.parentNode = this; return c; };
const __dom = (e) => { e.insertBefore = __ins; e.appendChild = __app; return e; };
document.createElement = function () { return __dom(__mk0.apply(this, arguments)); };
__dom(document.getElementById("visitedMap"));
worldGeo = JSON.parse(read(WORLD_PATH));
wlgUI();
var R = {};
function T(n, f) { try { R[n] = f(); } catch (e) { R[n] = { ERR: String(e) + " " + (e.stack || "").split("\n").slice(0, 3).join(" | ") }; } }
const de = document.documentElement, host = document.getElementById("visitedMap");
const r2 = (v) => Math.round(v * 100) / 100;
const mkCv = () => { const c = document.createElement("canvas"); c.width = 0; c.height = 0; c.draws = 0;
  c.getContext = () => ({ setTransform() {}, clearRect() {}, drawImage() { c.draws++; } }); return c; };
const mkBox = (w, h) => { const b = document.createElement("div"); b.clientWidth = w; b.clientHeight = h; b.isConnected = true;
  b.cap = {}; b.setPointerCapture = (id) => { b.cap[id] = 1; }; b.hasPointerCapture = (id) => !!b.cap[id];
  b.releasePointerCapture = (id) => { delete b.cap[id]; }; return b; };
// (no stack: this harness's canvases draw nothing, so the real wlgPaint leaves such a box alone; the vector
// drawing is the B1 driver's, under scripts/vg_harness.js)
const fresh = (w, h) => { if (_wlg.raf) cancelAnimationFrame(_wlg.raf); Object.assign(_wlg, { box: mkBox(w, h), cv: mkCv(), stack: null,
  back: null, front: null, k: 1, lastProj: null, ctr: { lon: 0, lat: 20 }, marks: new Map(), marksSig: "", drag: null, dragRaf: 0, spin: true,
  raf: 0, spinT: null, vis: true, lastLon: null }); };
T("marks", () => { visited = new Set(["FR", "GB-ENG", "JP"]); wishlist = new Set(["JP", "PE", "GB", "-99"]);
  const m = wlgMarks(); return { FR: m.get("FR"), GB: m.get("GB"), JP: m.get("JP"), PE: m.get("PE"), n99: m.has("-99"), eng: m.has("GB-ENG"), n: m.size }; });
T("marks_want_parent", () => { visited = new Set(["GB"]); wishlist = new Set(["GB-SCT", "IS"]); const m = wlgMarks();
  return { GB: m.get("GB"), IS: m.get("IS"), sct: m.has("GB-SCT") }; });
T("gb_paints", () => { visited = new Set(["GB-SCT"]); wishlist = new Set(); const v = globeViewFor("GB", 400), d = globeRaster(v, 400, 400, { colors: wlgMarks() });
  const at = (lon, lat) => { const q = globeProject(lon, lat, v), i = (Math.round(q[1]) * 400 + Math.round(q[0])) * 4; return [d[i], d[i + 1], d[i + 2]]; };
  return { birmingham: at(-1.90, 52.49), omagh: at(-7.30, 54.60) }; });
T("centre_europe", () => wlgCentre(["FR", "DE", "IT", "ES", "PT"], "US"));
T("centre_from", () => { const c = wlgCentre([], "AU"), a = countryCentroids().AU; return { c, a }; });
T("centre_none", () => wlgCentre([], "ZZ"));
T("centre_antipodes", () => wlgCentre(["EC", "ID"], "US"));
T("centre_clamp", () => [wlgCentre(["IS", "NO", "FI"], "US").lat, wlgCentre(["AQ"], "US").lat]);
T("centre_parent", () => { const a = wlgCentre(["GB-SCT", "GB-ENG"], "US"), c = countryCentroids().GB; return [r2(a.lon - c[0]), r2(a.lat - Math.min(45, c[1]))]; });
T("view", () => { _wlg.ctr = { lon: 12, lat: 30 }; return wlgView(726, 480); });
T("show", () => { const out = {}; visited = new Set(["FR", "DE", "IT"]); wishlist = new Set(["PE"]);
  de.setAttribute("data-wlv", "globe"); window.devicePixelRatio = 2;
  Object.assign(_wlg, { box: null, stack: null, cv: null, back: null, front: null, startCtr: null, ctr: null, marks: null, marksSig: null,
                        opened: false, lastProj: null, spin: true, drag: null });
  host.children.length = 0;
  const paints = [], realPaint = wlgPaint; wlgPaint = (m) => { paints.push(m); _wlg.lastProj = 0; };
  wlgShow();
  const b = _wlg.box;
  out.first = { ctr: _wlg.ctr && [r2(_wlg.ctr.lon), r2(_wlg.ctr.lat)], start: _wlg.startCtr && [r2(_wlg.startCtr.lon), r2(_wlg.startCtr.lat)],
    want: (() => { const c = wlgCentre(["FR", "DE", "IT"], "US"); return [r2(c.lon), r2(c.lat)]; })(),
    cls: b && b.className, role: b && b.getAttribute("role"), label: b && b.getAttribute("aria-label"),
    canvas: b && b.children.length === 1 && b.children[0] === _wlg.stack && _wlg.stack.className === "wlgstack"
      && _wlg.stack.children.length === 1 && _wlg.stack.children[0] === _wlg.cv && _wlg.cv.className === "wlgmap" && _wlg.cv.getAttribute("aria-hidden"),
    first: host.children[0] === b, paints: paints.slice(), opened: _wlg.opened, sig: _wlg.marksSig };
  visited.add("JP"); visited.add("AU"); paints.length = 0; wlgShow();
  out.second = { ctr: [r2(_wlg.ctr.lon), r2(_wlg.ctr.lat)], paints: paints.slice(), sameBox: _wlg.box === b };
  paints.length = 0; wlgShow(); out.third = paints.slice();
  _wlg.drag = { id: 1 }; visited.delete("AU"); paints.length = 0; wlgShow(); out.dragging = paints.slice(); _wlg.drag = null;
  de.removeAttribute("data-wlv"); paints.length = 0; visited.add("NZ"); wlgShow(); out.mapView = paints.slice();
  wlgPaint = realPaint; return out; });
T("attach7", () => { const h = document.createElement("div");
  const realShow = wlgShow; let shown = 0; wlgShow = () => { shown++; };
  de.removeAttribute("data-wlv"); wlgAttach(h); const map = [h.children[0] === _wlg.box, h.children[h.children.length - 1] === _wlg.ui, shown];
  de.setAttribute("data-wlv", "globe"); wlgAttach(h); const globe = [h.children[0] === _wlg.box, h.children[h.children.length - 1] === _wlg.ui, shown, h.children.length];
  wlgShow = realShow; de.removeAttribute("data-wlv"); return { map, globe }; });
T("press7", () => { de.setAttribute("data-wlv", "globe"); fresh(726, 480);
  const cv = _wlg.cv; _wlg.box.contains = (t) => t === _wlg.box || t === cv;
  _wlg.ui.contains = (t) => t === _wlg.ui || t === _wlg.btns.map || t === _wlg.btns.globe;
  let started = 0; const realStart = wlgDragStart; wlgDragStart = () => { started++; };
  const zoomBtn = { closest: (s) => (s === ".mapzoom" ? {} : null) }, other = { closest: () => null };
  const ev = (t, id) => ({ target: t, currentTarget: host, pointerId: id, sp: 0, stopPropagation() { this.sp++; } });
  const a = ev(cv, 3); wlgPress(a); const onGlobe = [started, a.sp];
  const z = ev(zoomBtn, 4); wlgPress(z); const onZoom = [started, z.sp];
  const o = ev(other, 5); wlgPress(o); const ou = ev(other, 5); host._dragJustHappened = true; wlgRelease(ou); const onOther = [started, o.sp, ou.sp, host._dragJustHappened];
  de.removeAttribute("data-wlv"); const m = ev(cv, 6); wlgPress(m); const inMap = [started, m.sp];
  wlgDragStart = realStart; return { onGlobe, onZoom, onOther, inMap }; });
T("marks_order", () => { visited = new Set(["FR", "JP"]); wishlist = new Set(["PE", "FR", "KE"]);
  return [...wlgMarks()].map(([k, c]) => k + (c === G_HL ? "+" : "*")); });
T("attach_order", () => { const h = document.createElement("div"), zoom = { cls: "mapzoom" };
  h.children.length = 0; h.children.push(zoom);
  h.querySelector = (q) => (q === ".mapzoom" ? zoom : null);
  Object.defineProperty(h, "firstChild", { get() { return this.children[0] || null; }, configurable: true });
  h.insertBefore = function (c, ref) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1);
    const j = ref ? this.children.indexOf(ref) : -1; if (j < 0) this.children.push(c); else this.children.splice(j, 0, c); c.parentNode = this; return c; };
  const realShow = wlgShow; wlgShow = () => {}; de.removeAttribute("data-wlv"); wlgAttach(h); wlgShow = realShow;
  return h.children.map((c) => (c === _wlg.ui ? "switch" : c === _wlg.box ? "globe" : c === zoom ? "zoom" : "?")); });
print(JSON.stringify(R));
"""
r7 = jsc_run(HARNESS + "\n" + APP + "\n" + DRIVER7.replace("WORLD_PATH", json.dumps(P("public", "world.geojson"))), 180)
try:
    J7 = json.loads(r7.stdout.strip().splitlines()[-1])
except Exception:
    J7 = {}
    print("jsc output (Task 7):", r7.stdout[-1500:], r7.stderr[-1500:])
G7 = lambda k: J7.get(k) if J7.get(k) is not None else {}
errs7 = {k: v["ERR"] for k, v in J7.items() if isinstance(v, dict) and "ERR" in v}
results.append(ok(J7 and not errs7, "jsc ran every Task 7 case %s" % (errs7 or "")))
mk = G7("marks")
results.append(ok(mk.get("FR") == [10, 125, 40] and mk.get("GB") == [10, 125, 40] and mk.get("JP") == [10, 125, 40]
                  and mk.get("PE") == [249, 115, 22] and mk.get("n99") is False and mk.get("eng") is False and mk.get("n") == 4,
                  "wlgMarks: Been (and Been + Want) in G_HL, Want only warm, England as the UK and Been over its Want, no -99 %s" % mk))
mp = G7("marks_want_parent")
results.append(ok(mp == {"GB": [10, 125, 40], "IS": [249, 115, 22], "sct": False},
                  "a Want on Scotland is the UK's, and the UK's Been wins %s" % mp))
gp = G7("gb_paints")
gpo = lambda c: isinstance(c, list) and len(c) == 3 and c[1] > c[0] and c[1] > c[2]
results.append(ok(gpo(gp.get("birmingham")) and gpo(gp.get("omagh")) and gp.get("birmingham")[1] < 140,
                  "a Scotland mark paints the whole UK on the globe, England and Northern Ireland in the Been green %s" % gp))
ce = G7("centre_europe")
results.append(ok(isinstance(ce, dict) and -10 <= ce.get("lon", 99) <= 20 and 38 <= ce.get("lat", 99) <= 46,
                  "wlgCentre: the middle of five European countries %s" % ce))
cf = G7("centre_from")
results.append(ok(isinstance(cf, dict) and cf.get("c") and abs(cf["c"]["lon"] - cf["a"][0]) <= 2 and abs(cf["c"]["lat"] - cf["a"][1]) <= 2,
                  "wlgCentre: no Been, the From country's centroid %s" % cf))
results.append(ok(G7("centre_none") == {"lon": 0, "lat": 20}, "wlgCentre: neither, lon 0 lat 20 %s" % G7("centre_none")))
ca = G7("centre_antipodes")
import math
results.append(ok(isinstance(ca, dict) and all(isinstance(ca.get(k), (int, float)) and math.isfinite(ca[k]) for k in ("lon", "lat")),
                  "wlgCentre: opposite sides of the Earth still give a finite centre %s" % ca))
cc = G7("centre_clamp")
results.append(ok(isinstance(cc, list) and len(cc) == 2 and cc[0] == 45 and cc[1] == -45,
                  "the start centre's latitude is held within ±45° (Nordics, Antarctica) %s" % cc))
results.append(ok(G7("centre_parent") == [0, 0], "England and Scotland centre on the UK %s" % G7("centre_parent")))
vw = G7("view")
results.append(ok(vw == {"lon": 12, "lat": 30, "r": 206.4, "cx": 363, "cy": 240, "w": 726, "h": 480},
                  "wlgView: r 0.43 x the short side, centred %s" % vw))
sh = G7("show")
f1 = sh.get("first") or {}
results.append(ok(f1.get("ctr") == f1.get("want") and f1.get("start") == f1.get("want") and f1.get("cls") == "wlglobe"
                  and f1.get("role") == "img" and f1.get("canvas") == "true" and f1.get("first") is True
                  and f1.get("paints") == [False] and f1.get("opened") is False,
                  "wlgShow: the box (role img, canvas aria-hidden) first in the map, centred on the Been countries, "
                  "painted sharp once (opened is the first visible paint's to set, Task 9) %s" % f1))
s2 = sh.get("second") or {}
results.append(ok(s2.get("ctr") == f1.get("want") and s2.get("paints") == [False] and s2.get("sameBox") is True
                  and sh.get("third") == [] and sh.get("dragging") == [True] and sh.get("mapView") == [],
                  "new marks repaint (sharp; at the move scale mid-drag) but never move the start centre; no change, "
                  "no paint; nothing in Map view %s" % {k: sh.get(k) for k in ("second", "third", "dragging", "mapView")}))
a7 = G7("attach7")
results.append(ok(a7 == {"map": [True, True, 0], "globe": [True, True, 1, 2]},
                  "wlgAttach: the globe box back first and the switch last after every drawMap, in both views %s" % a7))
p7 = G7("press7")
results.append(ok(p7 == {"onGlobe": [1, 1], "onZoom": [1, 0], "onOther": [1, 1, 1, False], "inMap": [1, 0]},
                  "Globe view: a press on the globe starts a drag and stops there; ⌂/⛶ pass; anything else stopped "
                  "with its release; Map view never drags %s" % p7))
results.append(ok(G7("marks_order") == ["PE*", "KE*", "FR+", "JP+"],
                  "wlgMarks: Want first, Been last, so a Been dot is drawn over a neighbour's Want dot %s" % G7("marks_order")))
results.append(ok(G7("attach_order") == ["globe", "switch", "zoom"],
                  "wlgAttach: the globe first, the switch just before the zoom buttons (top left, so first in the Tab "
                  "order too) %s" % G7("attach_order")))

# --- B1 Task 5: the Wander List draws vector ------------------------------------------------------------
# Under scripts/vgtest.py (scripts/vg_harness.js: recording canvases, local fetch, timers; the vendored d3g), a
# 684x480 box stub (every div is BOX), devicePixelRatio 2, both layers loaded unless a run says otherwise:
#   * Doug's whole-UK rule at every level: a mark on Scotland (Been) or England (Want) fills GB on 'lo' (k 1) and
#     the four nations on 'mid' (k 4), in the same colour: nothing changes colour when detail loads;
#   * the level drawn: at rest 'lo' under D 10, 'mid' from it; moving 'lo' unless D >= 55; the adaptive lock
#     (slow moving frames) keeps 'lo'; a moving frame's rest redraw comes VG_SETTLE_MS (150) after it;
#   * the decoration (vgDecor slot "wlg": back = halo, front = limb, gloss, rim) is built at rest only: 30
#     moving frames build none, one shade per page; a moving frame with a bigger r shows the decor it has,
#     CSS-scaled; a smaller r (or a new box size) rebuilds it, so the halo and rim never go missing;
#   * a zoom gesture's frame only scales the stack by CSS (no projection) unless 200 ms have passed since the
#     last projection; the rest redraw clears the transform;
#   * no archipelago specks (wlgDots) on the live globe; a tiny marked place is a dot until its shape is 4 px;
#   * canvas memory (canvasPx, G10) <= 3 x box x dpr^2 at k 1, 4, 8, a phone and full screen;
#   * density: box x min(dpr, 3), a moving full-screen frame over 2 MP at 1.25x; no paint with no width or
#     out of the page; data-drawn "disc" before 'lo' is built, "globe" after; globe_open once a page view;
#   * marks changed while zoomed in repaint at 'mid' (no flash to 'lo'); 'mid' asked once at a time (a failure
#     lets the next ask retry); full screen asks for it once its globe reaches D 10, inline waits.
sys.path.insert(0, P("scripts"))
from vgtest import jsc_json  # noqa: E402
NATIONS = ["GB-ENG", "GB-NIR", "GB-SCT", "GB-WLS"]
SUBS5 = {"WORLD": P("public", "world.geojson"), "GEO": P("public", "geo") + "/"}
PRE5 = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgServeFiles({"/geo/": GEO}); vgRecOn();
drainMicrotasks(); vgFetched.length = 0;
// the stub DOM: children and parentNode kept; every div is the box (BOX), so the globe's box is BOX.w x BOX.h
const BOX = { w: 684, h: 480 };
const __dom = (e) => {
  e.insertBefore = function (c, ref) { if (c.parentNode && c.parentNode !== this) c.parentNode.removeChild(c);
    const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1);
    const j = ref ? this.children.indexOf(ref) : -1; if (j < 0) this.children.push(c); else this.children.splice(j, 0, c); c.parentNode = this; return c; };
  e.appendChild = function (c) { return this.insertBefore(c, null); };
  e.removeChild = function (c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); c.parentNode = null; return c; };
  Object.defineProperty(e, "firstChild", { configurable: true, get() { return this.children[0] || null; } });
  Object.defineProperty(e, "nextElementSibling", { configurable: true, get() { const p = this.parentNode; return p ? p.children[p.children.indexOf(this) + 1] || null : null; } });
  return e; };
const __ce = document.createElement;
document.createElement = function (t) { const e = __dom(__ce.apply(this, arguments));
  if (String(t).toLowerCase() === "div") { Object.defineProperty(e, "clientWidth", { configurable: true, get: () => BOX.w });
    Object.defineProperty(e, "clientHeight", { configurable: true, get: () => BOX.h }); }
  return e; };
const host = __dom(document.getElementById("visitedMap")), de = document.documentElement;
de.setAttribute("data-wlv", "globe"); window.devicePixelRatio = 2;
const pings = [], __f0 = fetch;
fetch = function (u, o) { if (String(u) === "/api/count") pings.push(o && o.body); return __f0.apply(this, arguments); };
const newAd = () => ({ ms: [], loMs: [], lockLo: false, fast: false });
const fresh = () => { BOX.w = 684; BOX.h = 480; window.devicePixelRatio = 2; mapFs = null; clearTimeout(_wlg.settle); wlgAfterCancel("ahead"); wlgLowDrop();
  Object.assign(_wlg, { k: 1, ad: newAd(), ctr: { lon: 10, lat: 45 }, settle: 0, gest: { s: 1, tx: 0, ty: 0 }, drag: null, spin: false, zg: null });
  if (_wlg.stack) _wlg.stack.style.transform = ""; };
// B1-1b: work done after a frame (wlgAfterFrame: an animation frame, then a timer) runs
const afterFrame = () => { vgFrames(1, 0); vgRunTimers(0); };
const geoAsks = () => vgFetched.filter((u) => u.startsWith("/geo/world-50m")).length;
visited = new Set(["FR", "DE", "JP"]); wishlist = new Set(["PE"]);
"""
LAYERS5 = r"""
wlgShow();
const L = {}; vgLayer("lo").then((l) => (L.lo = l)); vgLayer("mid").then((l) => (L.mid = l)); drainMicrotasks();
"""
HELP5 = r"""
const G_STYLES = ["rgb(10,125,40)", "rgb(249,115,22)"], STY = [];
// the codes filled in the Been green or the Want orange, and their colours
const fillsBy = (ops) => { const out = {}; ops.forEach((op, i) => { const m = /^fill\(path\[ids=([^\]]*)\]/.exec(op); if (!m) return;
  const s = vgStateAt(ops, i).fillStyle; if (G_STYLES.includes(s)) m[1].split(",").forEach((c) => { out[c] = s; }); }); return out; };
const colourFills = (lvl) => { _wlg.marks = wlgMarks(); _wlg.k = lvl === "mid" ? 4 : 1; _wlg.ctr = { lon: -3, lat: 54 }; wlgPaint(false);
  const f = fillsBy(_wlg.cv.ops); STY.push([_wlg.lvl, [...new Set(Object.values(f))]]); return Object.keys(f).sort(); };
const spyCount = (name, f) => { const real = globalThis[name]; let n = 0; globalThis[name] = function () { n++; return real.apply(this, arguments); };
  try { f(); } finally { globalThis[name] = real; } return n; };
// Tonga's dots (plain arc fills in the Want orange) on the map canvas at zoom k, centred on it
const tongaDot = (k) => { _wlg.marks = wlgMarks(); const c = countryCentroids().TO; _wlg.ctr = { lon: c[0], lat: c[1] }; _wlg.k = k; wlgPaint(false);
  const ops = _wlg.cv.ops; return ops.filter((op, i) => op === "fill()" && vgStateAt(ops, i).fillStyle === "rgb(249,115,22)").length; };
const wlgSurface = (w, h, d, k) => { BOX.w = w; BOX.h = h; window.devicePixelRatio = d; _wlg.k = k; wlgPaint(false);
  return { dom: [..._wlg.stack.children], slot: "wlg" }; };
const sty = (c) => c && [c.style.left, c.style.top, c.style.width, c.style.height];
"""
DRV5 = r"""
fresh(); T("uk_whole_every_lod", () => { visited = new Set(["GB-SCT"]); wishlist = new Set(); const a = [colourFills("lo"), colourFills("mid")];
  visited = new Set(); wishlist = new Set(["GB-ENG"]); return a.concat([colourFills("lo"), colourFills("mid")]); });
T("uk_whole_styles", () => STY.slice(0, 4));
fresh(); T("lod_rest_moving", () => [[1,false],[1.6,false],[4,true],[8,true]].map(([k, m]) => { _wlg.k = k; wlgPaint(m); return _wlg.lvl; }));
fresh(); T("lock_lo", () => { for (let i = 0; i < 8; i++) vgPace(_wlg.ad, 30, "lo"); _wlg.k = 8; wlgPaint(true); return _wlg.lvl; });
fresh(); T("decor_once", () => { _wlg.k = 1; wlgPaint(false); const d0 = vgDecorBuilds; for (let i = 0; i < 30; i++) { _wlg.ctr.lon += 2; wlgPaint(true); } return [vgDecorBuilds - d0, vgShadeBuilds]; });
// B1 fixer pass 2: a moving frame is paced by what it costs the main thread: its paint (js ms of clock inside
// vgPaintMap) plus the work after it until the first task (raster ms on the clock before the timers run), never the
// time waiting for the next input (gap ms between frames)
const paintCost = (js, f) => { const real = vgPaintMap; vgPaintMap = function () { vgClock.t += js; return real.apply(this, arguments); };
  try { return f(); } finally { vgPaintMap = real; } };
const paceRun = (n, gap, js, raster) => { for (let i = 0; i < n; i++) { paintCost(js, () => wlgPaint(true)); vgClock.t += raster; vgRunTimers(gap); } };
fresh(); T("pace_gap", () => { const out = {}, ad = () => _wlg.ad;
  _wlg.spin = true; _wlg.k = 4; paceRun(8, 50, 0, 0); out.spin = [ad().ms.length, ad().lockLo];
  _wlg.spin = false; paceRun(8, 50, 0, 0); out.idle = [ad().lockLo, ad().ms.length, Math.max(...ad().ms), _wlg.lvl];
  _wlg.ad = newAd(); paceRun(8, 100, 0, 0); out.idle100 = [ad().lockLo, ad().ms.length, Math.max(...ad().ms)];
  _wlg.ad = newAd(); paceRun(8, 50, 30, 0); out.slowJs = [ad().lockLo, ad().ms[7], _wlg.lvl];
  _wlg.ad = newAd(); paceRun(8, 50, 5, 15); out.raster = [ad().fast, ad().lockLo, ad().ms[7]];
  _wlg.ad = newAd(); paceRun(8, 50, 5, 25); out.rasterSlow = [ad().lockLo, ad().ms[7]];
  _wlg.ad = newAd(); paceRun(8, 16, 4, 1); out.quick = [ad().fast, ad().ms[7]];
  _wlg.ad = newAd(); paintCost(3, () => wlgPaint(true)); vgClock.t += 7; wlgPaint(true); out.nextFirst = ad().ms.slice();
  const was = ad(); _wlg.ad = newAd(); vgRunTimers(50); out.reset = [was.ms.length, ad().ms.length];
  _wlg.k = 1; _wlg.ad = newAd(); paceRun(8, 50, 30, 0); out.whole = [ad().lockLo, ad().ms.length, ad().loMs.length];
  return out; });
// ＋ ＋ － － at 60 Hz (a frame every 16 ms) where a 'lo' frame costs 14 ms (5 of JS, 9 after it: a software raster,
// the browser review's 4x case), then a k 8 moving frame: never "fast" (the raster counts), so no zoom-out frame is
// 'mid' and the lock never latches; k 8's moving frame draws 'mid'
fresh(); T("tween_pacing", () => { _wlg.k = 1; wlgPaint(false); const lv = [];
  const real = vgPaintMap; vgPaintMap = function () { vgClock.t += 5; return real.apply(this, arguments); };
  try { for (const f of [1.6, 1.6, 1 / 1.6, 1 / 1.6]) { wlgZoomBy(f, 342, 240, true);
      for (let i = 0; i < 80 && _wlg.tw; i++) { vgFrames(1, 2); vgClock.t += 9; if (_wlg.tw) lv.push(_wlg.lvl); } vgRunTimers(200); } }
  finally { vgPaintMap = real; }
  const ad = _wlg.ad, a = [ad.fast, ad.lockLo, [...new Set(lv)]]; _wlg.k = 8; wlgPaint(true); return a.concat(_wlg.lvl); });
fresh(); T("settle", () => { _wlg.k = 1.6; wlgPaint(true); const a = [_wlg.lvl, vgLastTimeout().ms]; vgRunTimers(150); return a.concat(_wlg.lvl); });
fresh(); T("gesture_no_project", () => { wlgPaint(false); const n = spyCount("vgPaintMap", () => { wlgGestureFrame(1.25, 100, 100); wlgGestureFrame(1.25, 300, 200); }); return [n, _wlg.stack.style.transform]; });
fresh(); T("gesture_settle", () => { wlgPaint(false); wlgGestureFrame(1.25, 100, 100); const a = [_wlg.stack.style.transform !== "", vgLastTimeout().ms];
  const n = spyCount("vgPaintMap", () => vgRunTimers(150)); return a.concat([n, _wlg.stack.style.transform, _wlg.gest.s]); });
fresh(); T("gesture_reproject", () => { wlgPaint(false); wlgGestureFrame(1.25, 100, 100); _wlg.lastProj -= 200; _wlg.zg.t0 -= 200; _wlg.k = 1.25;
  const n = spyCount("vgPaintMap", () => wlgGestureFrame(1.25, 100, 100)); return [n, _wlg.stack.style.transform, _wlg.gest.s, vgLastTimeout().ms]; });
// B1-1b (G2; review pass 1): a rest frame at k > 1 has the low canvas made after it (inline 684x480@2: 855x600, hidden;
// wlgLowWant). A zoom-out's first frame on a zoomed-in globe re-projects at once (the browser review: scaled, it left
// empty margins), on that canvas, building no decoration (the one it had, CSS-scaled); its work ahead waits for the
// frame (wlgAfterFrame: not on a timer alone), then builds the decoration ahead (1x, for a globe 1.3 times smaller,
// placed for the view on screen); the next re-projection comes 200 ms on (wheel frames 16 ms apart, /1.015 each), on
// the low canvas, building nothing; another ahead follows it; the rest frame draws on the main canvas at 2x, the low
// one kept hidden. At k 4 (review pass 2: from k 2 a notch out's first frame builds the decoration itself, notch_cut)
fresh(); T("gesture_first", () => { const out = {}, r2 = (x) => Math.round(x * 100) / 100; _wlg.k = 4; wlgPaint(false);
  const lo0 = _wlg.cvLow, pend = !!_wlg.lowT; afterFrame(); vgRunTimers(1000); const low = _wlg.cvLow;
  out.rest0 = [lo0, pend, low && [low.width, low.height], low && low.className, !!low && low.parentNode === _wlg.stack];
  const b0 = vgDecorBuilds, n0 = spyCount("vgPaintMap", () => { _wlg.k = 4 / 1.015; wlgGestureFrame(1 / 1.015, 342, 240); });
  out.first = [n0, !!_wlg.zg, _wlg.stack.style.transform, _wlg.cv === low, _wlg.cv.width, vgDecorBuilds - b0, !!_wlg.ahead];
  vgRunTimers(0); out.notYet = [vgDecorBuilds - b0, !!_wlg.ahead];
  afterFrame(); out.ahead = [vgDecorBuilds - b0, r2(_wlg.decV.r), r2(_wlg.lastView.r / 1.3), _wlg.cvLow === low, !!_wlg.ahead];
  const b1 = vgDecorBuilds; let n = 0, t = 0;
  while (!n && t < 400) { vgClock.t += 16; t += 16; _wlg.k /= 1.015; n = spyCount("vgPaintMap", () => wlgGestureFrame(1 / 1.015, 342, 240)); }
  out.reproj = [t, _wlg.cv === low, _wlg.cv.width, vgDecorBuilds - b1, _wlg.stack.style.transform, !!_wlg.zg, !!_wlg.ahead];
  afterFrame(); out.ahead2 = [vgDecorBuilds - b1, r2(_wlg.decV.r), r2(_wlg.lastView.r / 1.3)];
  vgRunTimers(150); out.rest = [_wlg.cv === _wlg.cvMain, _wlg.cvMain.width, low.className, _wlg.cvLow === low, _wlg.zg];
  return out; });
// ... at k 1 no low canvas; a zoom-in's first frame only scales (the scaled frame fills the box), and its ahead,
// after the frame, makes the low canvas only (no decoration: the one it has is CSS-scaled up); Map view drops it
fresh(); T("gesture_first_in", () => { wlgPaint(false); afterFrame(); vgRunTimers(1000); const a = [_wlg.cvLow];
  const b0 = vgDecorBuilds, n0 = spyCount("vgPaintMap", () => { _wlg.k = 1.02; wlgGestureFrame(1.02, 342, 240); });
  vgRunTimers(0); a.push(n0, _wlg.stack.style.transform !== "", !!_wlg.cvLow);
  afterFrame(); a.push(vgDecorBuilds - b0, _wlg.cvLow && [_wlg.cvLow.width, _wlg.cvLow.height]);
  vgRunTimers(300); setWlView("map"); const b = [_wlg.cvLow, _wlg.cv === _wlg.cvMain, _wlg.cvMain.className]; setWlView("globe");
  return a.concat([b]); });
// B1-1b (browser review): one ⌘-wheel notch out (x0.8) at k 4, 300 ms after a rest frame, projects once, on the low
// canvas the rest frame had made, and leaves no transform (no shrunken map with empty margins), building no
// decoration in its frame; a whole globe's (k 1.1) only scales; a 2x phone's box (384x384: no low canvas, G10)
// re-projects on the map canvas at 2x
const notch = () => { const b0 = vgDecorBuilds, n = spyCount("vgPaintMap", () => wlgZoomBy(0.8, BOX.w / 2, BOX.h / 2, false));
  return [n, _wlg.stack.style.transform !== "", _wlg.cv === _wlg.cvLow && !!_wlg.cvLow, _wlg.cv.width, vgDecorBuilds - b0, Math.round(_wlg.k * 100) / 100]; };
fresh(); T("notch_out", () => { const out = {};
  _wlg.k = 4; wlgPaint(false); afterFrame(); vgRunTimers(300); out.k4 = notch(); vgRunTimers(300);
  fresh(); _wlg.k = 1.1; wlgPaint(false); afterFrame(); vgRunTimers(300); out.whole = notch(); vgRunTimers(300);
  fresh(); BOX.w = 384; BOX.h = 384; _wlg.k = 4; wlgPaint(false); afterFrame(); vgRunTimers(300); out.phone2x = notch().concat([_wlg.cvLow]); vgRunTimers(300);
  return out; });
// B1-1b review pass 2: a notch out (x0.8) on a globe whose decoration the box cut (684x480@2 k 2, 390x360@3 k 1.4,
// full screen 1248x732@2 k 2.5: CSS-scaled, the rim would run outside it) re-projects at once and builds, in that frame,
// the decoration a drag's shrinking builds (1x, for r / 1.3, its halo at 0.5x): no transform, every rim point and the
// halo's ring (1.1 r) in the box inside the placed front and back (before, 179 of 187 degrees of the rim outside the
// front at 684x480); its work ahead builds nothing more, the rest frame builds it whole. At k 6 (rim and limb off the
// box) nothing is built in the frame and the ahead builds as before; a whole globe's notch only scales, building the
// ahead's decoration in its frame when the box cut it (its halo; before, its cut edge showed for a frame). At k 3 the
// halo is off the box and only the limb's corners would be cut: built as well
const cutRun = (w, h, d, k, fs) => { fresh(); BOX.w = w; BOX.h = h; window.devicePixelRatio = d; mapFs = fs ? { host } : null;
  _wlg.k = k; wlgPaint(false); afterFrame(); vgRunTimers(300);
  const q = (x) => Math.round(x * 100) / 100, b0 = vgDecorBuilds, f0 = _wlg.front, k0 = _wlg.k;
  // the degrees of a circle (radius m r) inside the box but outside the placed canvas c (all of them if there is none)
  const miss = (c, m) => { const v = _wlg.lastView, sv = c && c.style, L = c ? parseFloat(sv.left) : 0, T = c ? parseFloat(sv.top) : 0;
    const W = c ? parseFloat(sv.width) : 0, H = c ? parseFloat(sv.height) : 0; let vis = 0, out = 0;
    for (let i = 0; i < 720; i++) { const a = i / 360 * Math.PI, x = v.cx + m * v.r * Math.cos(a), y = v.cy + m * v.r * Math.sin(a);
      if (x < 0 || y < 0 || x > v.w || y > v.h) continue; vis++; if (!c || x < L - 0.5 || x > L + W + 0.5 || y < T - 0.5 || y > T + H + 0.5) out++; }
    return [out / 2, vis / 2]; };
  wlgZoomBy(0.8, w / 2, h / 2, false);
  const v = _wlg.lastView, dv = _wlg.decV, out = { k: q(k0) };
  out.frame = [_wlg.stack.style.transform, vgDecorBuilds - b0, _wlg.front !== f0, q(dv.r) === q(Math.max(v.r / 1.3, 0.43 * Math.min(w, h))),
    _wlg.front.width === Math.round(dv.rect.front.w), !_wlg.back || _wlg.back.width === Math.round(dv.rect.back.w * 0.5)];
  out.rim = miss(_wlg.front, 1); out.halo = miss(_wlg.back, 1.1);
  const f1 = _wlg.front; afterFrame(); out.ahead = [vgDecorBuilds - b0, _wlg.front === f1, !!_wlg.cvLow === wlgLowFits(w, h, d)];
  vgRunTimers(300); out.rest = [vgDecorBuilds - b0, _wlg.front !== f1, _wlg.front.width === Math.round(_wlg.decV.rect.front.w * d)];
  mapFs = null; return out; };
// wlgDecorCut on its own (684x480, the globe at r 300 from a decoration built for 375, x0.8): a rect that still covers
// is no cut; a front cut with the back covering, a back cut with the front covering, and no back where the halo shows
// are; zooming in never is; nor a front cut where the box reaches only inside 0.7 r (r 700, the limb under 3% there)
fresh(); T("decor_cut", () => { const v = { r: 300, cx: 342, cy: 240, w: 684, h: 480 }, box = { x: 0, y: 0, w: 684, h: 480 }, big = { x: -100, y: -100, w: 884, h: 680 };
  const cut = (dr, front, back, vr) => { _wlg.decV = { r: dr, cx: 342, cy: 240, w: 684, h: 480, rect: { front, back }, rimW: 4 };
    return wlgDecorCut(vr ? Object.assign({}, v, { r: vr }) : v); };
  return [cut(375, big, big), cut(375, box, big), cut(375, big, box), cut(375, big, null), cut(250, box, box), cut(875, box, null, 700)]; });
fresh(); T("notch_cut", () => ({ a: cutRun(684, 480, 2, 2), b: cutRun(390, 360, 3, 1.4), c: cutRun(1248, 732, 2, 2.5, 1), limb: cutRun(684, 480, 2, 3), far: cutRun(684, 480, 2, 6),
  whole: [1.1, 1.15].map((k) => { fresh(); _wlg.k = k; wlgPaint(false); afterFrame(); vgRunTimers(300); const pv = _wlg.lastView, b0 = vgDecorBuilds;
    const n = spyCount("vgPaintMap", () => wlgZoomBy(0.8, 342, 240, false)), g = _wlg.gest, f1 = _wlg.front;
    // the circle m r' (r' the scaled globe's) in the box but outside canvas c as the stack's transform places it
    const miss = (c, m) => { const sv = c.style, L = g.tx + g.s * parseFloat(sv.left), T = g.ty + g.s * parseFloat(sv.top);
      const W = g.s * parseFloat(sv.width), H = g.s * parseFloat(sv.height), r = pv.r * g.s, cx = g.tx + g.s * pv.cx, cy = g.ty + g.s * pv.cy; let out = 0, vis = 0;
      for (let i = 0; i < 720; i++) { const a = i / 360 * Math.PI, x = cx + m * r * Math.cos(a), y = cy + m * r * Math.sin(a);
        if (x < 0 || y < 0 || x > pv.w || y > pv.h) continue; vis++; if (x < L - 0.5 || x > L + W + 0.5 || y < T - 0.5 || y > T + H + 0.5) out++; }
      return [out / 2, vis / 2]; };
    const r = [n, vgDecorBuilds - b0, _wlg.stack.style.transform !== "", _wlg.back.width === Math.round(_wlg.decV.rect.back.w * 0.5), miss(_wlg.front, 1), miss(_wlg.back, 1.1)];
    vgClock.t += 16; wlgZoomBy(0.95, 342, 240, false); r.push(vgDecorBuilds - b0, _wlg.front === f1); vgRunTimers(300); return r; }) }));
// B1-1b review pass 2 (the code review's mutation gaps): full screen 1280x800@1.5 (over 2 MP, but a second canvas
// would not fit G10 there) draws its moving frames and zoom re-projections at 1.5x on the main canvas and makes no
// second one; a second canvas that stops fitting (684x480@2 at k 2, then the page zoomed to 1.5x) goes at the next zoom
// frame; a zoom-out's work ahead does nothing once the box changed size (no decoration built for the old box); the
// low canvas's making (wlgLowWarm) never resizes the canvas on screen
fresh(); T("low_edges", () => { const out = {}, lowIn = () => !!_wlg.cvLow && _wlg.stack.children.includes(_wlg.cvLow);
  BOX.w = 1280; BOX.h = 800; window.devicePixelRatio = 1.5; mapFs = { host }; _wlg.k = 1; wlgPaint(false); afterFrame();
  wlgPaint(true); const a = [_wlg.cv === _wlg.cvMain, _wlg.cv.width, lowIn()]; wlgPaint(true, true);
  out.fs15 = [a, [_wlg.cv === _wlg.cvMain, _wlg.cv.width, lowIn()]]; vgRunTimers(300); mapFs = null;
  fresh(); _wlg.k = 2; wlgPaint(false); afterFrame(); vgRunTimers(300); const had = lowIn();
  window.devicePixelRatio = 1.5; wlgPaint(true, true); out.fitDrop = [had, _wlg.cvLow, lowIn(), _wlg.cv === _wlg.cvMain]; vgRunTimers(300);
  fresh(); _wlg.k = 6; wlgPaint(false); afterFrame(); vgRunTimers(300); const b0 = vgDecorBuilds, low = _wlg.cvLow;
  wlgZoomBy(0.8, 342, 240, false); const onLow = _wlg.cv === low; BOX.w = 600; afterFrame();
  out.aheadBox = [onLow, vgDecorBuilds - b0, low.width, _wlg.decV.w];
  wlgLowWarm(); out.warmShown = [_wlg.cv === low, low.width, low.height];
  vgRunTimers(300); return out; });
// B1-1b review pass 2 (G10 at every density): the shade's size for the box (wlgShadePx: 512 px square halved until it
// holds at most half the box's device px), the page's one shade canvas rebuilt at a new size and the old one gone from
// the stack; under 1.5x the halo at 0.5x
fresh(); T("shade_px", () => { const out = {};
  out.px = [[684,480,2],[360,360,3],[1280,800,2],[684,480,1.5],[684,480,1.3],[684,480,1.25],[684,480,1],[290,290,2],[290,290,1.5],[290,290,1],[1280,800,1]]
    .map(([w, h, d]) => wlgShadePx(w, h, d));
  const shades = () => _wlg.stack.children.filter((c) => c.className === "wlgshade").map((c) => c.width), halo = () => _wlg.back && [_wlg.back.width, _wlg.decV.rect.back.w];
  _wlg.k = 1.563; wlgPaint(false); const s2 = vgShade(); out.dpr2 = [shades(), halo()];
  window.devicePixelRatio = 1; wlgPaint(false); out.dpr1 = [shades(), s2.parentNode == null, s2.width, halo()];
  window.devicePixelRatio = 1.25; wlgPaint(false); out.dpr125 = [shades(), halo()];
  window.devicePixelRatio = 2; wlgPaint(false); out.back2 = [shades(), halo(), vgShade() !== s2];
  return out; });
// B1-1b: G10 (3 x box x dpr^2) with the low canvas where it is made (wlgLowFits) and none where it would not fit, at
// rest, mid-gesture and after: a rest frame at k / 1.1 (the low canvas made after it), a zoom-in's first frame and its
// ahead, a re-projection 200 ms on, its rest frame (and what follows it), a zoom-out's first frame (re-projected at
// once) and its ahead (the 1x decoration), its rest frame. Boxes: 684x480@2 k 1.25/4/8, 360x360@3, full screen
// 1280x800@2, a 2x phone's 384x384 and 345x345 (k 1.2), 684x480@1.5 and @1.3 at k 1.25/1.5/4, full screen 1280x800
// at 1.3 and 1.5; then full screen 1280x800@2 zoomed (k 2.04) left for 684x480@2: the full screen's low canvas goes
// at the first frame on the page and the page's is made after it
const memRun = (w, h, d, k, fs) => { fresh(); BOX.w = w; BOX.h = h; window.devicePixelRatio = d; mapFs = fs ? { host } : null;
  const px = () => +(canvasPx({ dom: [..._wlg.stack.children], slot: "wlg" }) / (w * h * d * d)).toFixed(3), v = [];
  _wlg.k = k / 1.1; wlgPaint(false); afterFrame(); vgRunTimers(300); v.push(px());
  _wlg.k = k; wlgGestureFrame(1.1, w / 2, h / 2); afterFrame(); v.push(px());
  vgClock.t += 200; _wlg.k = k * 1.02; wlgGestureFrame(1.02, w / 2, h / 2); v.push(px()); vgRunTimers(300); afterFrame(); v.push(px());
  _wlg.k = k; wlgGestureFrame(1 / 1.02, w / 2, h / 2); v.push(px()); afterFrame(); v.push(px()); vgRunTimers(300); afterFrame(); v.push(px());
  const r = [Math.max(...v), !!_wlg.cvLow]; mapFs = null; return r; };
const memLeave = () => { fresh(); BOX.w = 1280; BOX.h = 800; mapFs = { host }; _wlg.k = 2; wlgPaint(false); afterFrame(); vgRunTimers(300);
  _wlg.k = 2.04; wlgGestureFrame(1.02, 640, 400); afterFrame(); vgRunTimers(300); afterFrame(); const fsLow = _wlg.cvLow && _wlg.cvLow.width;
  mapFs = null; BOX.w = 684; BOX.h = 480; wlgPaint(false);
  const px = () => +(canvasPx({ dom: [..._wlg.stack.children], slot: "wlg" }) / (684 * 480 * 4)).toFixed(3), a = [px(), _wlg.cvLow];
  afterFrame(); return [fsLow, a[0], a[1], px(), _wlg.cvLow && _wlg.cvLow.width]; };
fresh(); T("mem_zoomed", () => ({ cases: [[684,480,2,1.25,0],[684,480,2,4,0],[684,480,2,8,0],[360,360,3,1.25,0],[1280,800,2,1.25,1],[384,384,2,1.2,0],
  [345,345,2,1.2,0],[684,480,1.5,1.25,0],[684,480,1.5,1.5,0],[684,480,1.5,4,0],[684,480,1.3,1.25,0],[684,480,1.3,1.5,0],[684,480,1.3,4,0],
  [1280,800,1.3,1.25,1],[1280,800,1.5,1.25,1],[684,480,1,1.1,0],[684,480,1,1.25,0],[684,480,1,1.563,0],[684,480,1,4,0],[684,480,1.25,1.563,0],
  [684,480,1.3,1.563,0],[684,480,1.4,1.563,0],[1280,800,1,1.563,1],[290,290,2,1.563,0],[290,290,1.5,1.563,0],[290,290,1,1.563,0]]
  .map(([w, h, d, k, fs]) => [w + "x" + h + "@" + d + " k" + k + (fs ? " fs" : "")].concat(memRun(w, h, d, k, fs))),
  leave: memLeave() }));
// B1-1b (both reviews): the level is the zoom's at the screen's density, whatever the frame's: at k 8 a zoom
// re-projection (684x480@2, 360x360@3: drawn at 1.25x) draws 'mid', and so do a full-screen moving frame and
// re-projection over 2 MP (1280x800@2, 1.25x; D 96.1 there, 54.9 at the frame's density)
fresh(); T("level_k8", () => [[684, 480, 2, 0, true], [360, 360, 3, 0, true], [1280, 800, 2, 1, false], [1280, 800, 2, 1, true]].map(([w, h, d, fs, zoom]) => {
  fresh(); BOX.w = w; BOX.h = h; window.devicePixelRatio = d; mapFs = fs ? { host } : null; _wlg.k = 8; wlgPaint(false); afterFrame();
  wlgPaint(true, zoom); const r = [_wlg.lvl, _wlg.cv.width, Math.round(vgD(wlgView(w, h).r, d) * 10) / 10]; vgRunTimers(300); mapFs = null; return r; }));
// B1-1b (code review): the 'lo' lock keyed by the zoom, not the frame's density: on a 3x phone at k 8, a pinch's
// re-projections (1.25x) and drags (3x) alternating, all 40 ms, lock 'lo' after 8 frames and keep it (D 64.8 for both)
fresh(); T("lock_mixed_3x", () => { BOX.w = 360; BOX.h = 360; window.devicePixelRatio = 3; _wlg.k = 8; wlgPaint(false); afterFrame(); vgRunTimers(300);
  const out = []; for (let i = 0; i < 16; i++) { paintCost(40, () => wlgPaint(true, !(i % 2))); vgRunTimers(1);
    out.push((_wlg.lvl === "mid" ? "m" : "l") + (_wlg.ad.lockLo ? "L" : "")); vgClock.t += 39; }
  vgRunTimers(300); return [out.join(","), Math.round(_wlg.ad.D * 10) / 10]; });
// B1-1b fixer: the 'lo' lock is the zoom's it was learned at. (a) 30 ms moving frames at k 1.3 (the whole globe's
// never lock) lock 'lo' there; (b) at k 8 (D 57.6, past twice the lock's 9.4) cheap 12 ms frames draw 'mid', every
// one, and the lock is gone; (c) a device slow at every zoom: the lock from k 1.3, then 40 ms frames at k 8: 'mid'
// for 8 frames, then 'lo' again (locked at k 8's D)
const lockRun = (k, js, n) => { _wlg.k = k; const lv = []; for (let i = 0; i < n; i++) { paintCost(js, () => wlgPaint(true)); lv.push(_wlg.lvl); vgRunTimers(50); } return lv; };
fresh(); T("lock_zoom", () => { const out = {}, r2 = (x) => Math.round(x * 100) / 100;
  lockRun(1.3, 30, 8); out.a = [_wlg.ad.lockLo, r2(_wlg.ad.D), lockRun(1.3, 30, 1)[0]];
  out.b = [lockRun(8, 12, 10).join(","), _wlg.ad.lockLo, r2(_wlg.ad.D)];
  _wlg.ad = newAd(); lockRun(1.3, 30, 8); const c0 = _wlg.ad.lockLo;
  out.c = [c0, lockRun(8, 40, 10).join(","), _wlg.ad.lockLo, r2(_wlg.ad.D)];
  return out; });
// ... and the browser review's case: ＋ ＋ － － on a slow device (4x: 'lo' tween frames 28 ms, 5 of JS), then a ⌘-wheel
// to k 8 and a drag there with frames of 12 ms: whatever the tweens locked, k 8's moving frames draw 'mid'
fresh(); T("tween_then_k8", () => { _wlg.k = 1; wlgPaint(false); vgRunTimers(300);
  const real = vgPaintMap; vgPaintMap = function () { vgClock.t += 5; return real.apply(this, arguments); };
  let tweenLock = false;
  try { for (const f of [1.6, 1.6, 1 / 1.6, 1 / 1.6]) { wlgZoomBy(f, 342, 240, true);
      for (let i = 0; i < 80 && _wlg.tw; i++) { vgFrames(1, 2); vgClock.t += 23; vgRunTimers(0); tweenLock = tweenLock || _wlg.ad.lockLo; } vgRunTimers(200); } }
  finally { vgPaintMap = real; }
  for (let i = 0; i < 10; i++) { wlgZoomBy(1.25, 342, 240, false); vgRunTimers(16); }
  vgRunTimers(300); const k = _wlg.k;
  return [tweenLock, Math.round(k * 100) / 100, lockRun(8, 12, 10).join(",")]; });
fresh(); T("no_specks", () => [typeof wlgDots, typeof wlgSpecks, typeof _wlgSpecks]);
fresh(); T("tiny_dot", () => { wishlist = new Set(["TO"]); return [tongaDot(1), tongaDot(8)]; });
fresh(); T("mem", () => [[684,480,2,1],[684,480,2,4],[684,480,2,8],[360,360,3,1],[1280,800,2,1]].map(([w, h, d, k]) => canvasPx(wlgSurface(w, h, d, k)) / (w * h * d * d)));
fresh(); T("marks_change_zoomed", () => { _wlg.k = 4; _wlg.ctr = { lon: -3, lat: 54 }; wlgPaint(false); visited.add("GB-WLS"); wlgShow(); return [_wlg.lvl, colourFills("mid")]; });
fresh(); T("dom", () => { wlgPaint(false); const k = _wlg.stack.children;
  return { inBox: _wlg.stack.parentNode === _wlg.box && _wlg.box.children.indexOf(_wlg.stack) >= 0,
    kids: k.map((c) => (c === _wlg.back ? "back" : c === _wlg.cv ? "map" : c === _wlg.front ? "front" : c === vgShade() ? "shade" : "?")),
    hidden: k.map((c) => c.getAttribute("aria-hidden")), mapCls: _wlg.cv.className, stackCls: _wlg.stack.className,
    back: sty(_wlg.back), front: sty(_wlg.front), mapStyle: [_wlg.cv.style.left || "", _wlg.cv.style.width || ""],
    shade: [vgShade().className, sty(vgShade())],
    multiply: _wlg.cv.ops.some((op, i) => op.startsWith("drawImage(<o:512x512") && vgStateAt(_wlg.cv.ops, i).globalCompositeOperation === "multiply") }; });
fresh(); T("decor_moving", () => { wlgPaint(false); const d0 = vgDecorBuilds, f0 = _wlg.front;
  _wlg.k = 1.25; wlgPaint(true); const up = [vgDecorBuilds - d0, _wlg.front === f0, sty(_wlg.front)];
  vgRunTimers(150); const rest = [vgDecorBuilds - d0, sty(_wlg.front)];
  _wlg.k = 1; wlgPaint(true); const down = [vgDecorBuilds - d0, sty(_wlg.front)];
  BOX.w = 600; wlgPaint(true); const box = [vgDecorBuilds - d0, _wlg.stack.children.length];
  return { up, rest, down, box, shade: [sty(vgShade()), _wlg.stack.children[2] === vgShade()] }; });
fresh(); T("precision", () => { const seen = [], real = vgPaintMap; vgPaintMap = function (c, v, l, o) { seen.push([o.precision === undefined ? null : o.precision, o.shade]); return real.apply(this, arguments); };
  try { wlgPaint(false); wlgPaint(true); } finally { vgPaintMap = real; } return seen; });
fresh(); T("density", () => { const out = {}, snap = () => [_wlg.cv.width, _wlg.cv.height, _wlg.box.getAttribute("data-drawn")];
  wlgPaint(false); out.dpr2 = snap(); wlgPaint(true); out.move2 = snap();
  window.devicePixelRatio = 3; BOX.w = 360; BOX.h = 360; wlgPaint(false); out.dpr3 = snap();
  window.devicePixelRatio = 4; wlgPaint(false); out.dpr4 = snap();
  window.devicePixelRatio = 1; wlgPaint(true); out.dpr1 = snap();
  window.devicePixelRatio = 2; BOX.w = 1280; BOX.h = 800; mapFs = { host }; wlgPaint(true); out.fsMove = snap(); wlgPaint(false); out.fsRest = snap();
  BOX.w = 640; BOX.h = 400; wlgPaint(true); out.fsSmall = snap(); mapFs = null;
  BOX.w = 0; const w0 = _wlg.cv.width; out.hidden = [spyCount("vgPaintMap", () => wlgPaint(false)), _wlg.cv.width === w0];
  BOX.w = 684; _wlg.box.isConnected = false; out.gone = spyCount("vgPaintMap", () => wlgPaint(false)); _wlg.box.isConnected = true;
  return out; });
// B1-1 fixer pass 2: full screen's moving frames (1.25x since B1-1b) on a second map canvas kept while full screen, so a gesture's
// first and last frames resize nothing (one canvas resized cost 11-19 ms at 4x CPU in a zoom-out's first re-projection)
fresh(); T("fs_low_canvas", () => { const out = {}, st = _wlg.stack, main = _wlg.cvMain;
  const name = (c) => (c === _wlg.back ? "back" : c === main ? "map" : c === _wlg.cvLow ? "low" : c === _wlg.front ? "front" : c === vgShade() ? "shade" : "?");
  const kids = () => st.children.map(name).join(" "), vis = () => [main.className, _wlg.cvLow ? _wlg.cvLow.className : null];
  BOX.w = 1280; BOX.h = 800; mapFs = { host }; wlgPaint(true); const low0 = _wlg.cvLow;       // a gesture before any rest frame: made then
  out.first = [kids(), _wlg.cv === low0, low0 && [low0.width, low0.height], vis()];
  mapFs = null; wlgPaint(false); out.left = [kids(), _wlg.cvLow, low0.parentNode === st, low0.width, _wlg.cv === main, main.width, vis()];
  wlgPaint(true); out.inline = [kids(), _wlg.cv === main, main.width, !!_wlg.lowT];
  mapFs = { host }; wlgPaint(false); out.rest0 = [kids(), _wlg.cv === main, main.width, vis(), !!_wlg.lowT];
  afterFrame(); const low = _wlg.cvLow;                                                       // made in a task of its own, after the frame
  out.warm = [kids(), low && [low.width, low.height], vis(), _wlg.cv === main, !!_wlg.lowT, low !== low0];
  const mOps = main.ops, n0 = main.ops.length, w0 = low.ops; wlgPaint(true);
  out.move = [_wlg.cvLow === low, _wlg.cv === low, [main.width, low.width, low.height], main.ops === mOps && main.ops.length === n0, low.getAttribute("aria-hidden"), vis()];
  const lOps = low.ops, n1 = low.ops.length; wlgPaint(false);
  out.rest = [_wlg.cv === main, main.width, low.ops === lOps && low.ops.length === n1, low.width, vis(), !!_wlg.lowT];
  out.mem = +(canvasPx({ dom: [...st.children], slot: "wlg" }) / (1280 * 800 * 4)).toFixed(3);
  wlgPaint(true); out.again = [_wlg.cvLow === low, _wlg.cv === low, low.width, main.width, kids()];
  mapFs = null; wlgPaint(false); mapFs = { host }; wlgPaint(false); const pend = !!_wlg.lowT; mapFs = null; wlgPaint(false); afterFrame();
  out.late = [pend, _wlg.cvLow, kids(), vis()];                                                // left before its making: none made
  return out; });
fresh(); T("open_once", () => { _wlg.opened = false; pings.length = 0;
  BOX.w = 0; wlgPaint(false); const hidden = pings.length;
  BOX.w = 684; wlgPaint(false); const first = pings.slice();
  wlgPaint(true); _wlg.ctr.lon += 5; wlgPaint(false); BOX.w = 360; BOX.h = 360; wlgPaint(false);
  return { hidden, first, after: pings.length, opened: _wlg.opened }; });
// B1 fixer: as the globe outgrows the box (r from half the short side to 1.3 x that) the gloss fades out and the rim
// narrows to 4 px (wlgDecorLook); the whole globe keeps vgDecor's own look
fresh(); T("decor_look", () => { const q = (x) => Math.round(x * 1000) / 1000, seen = [], real = vgDecor;
  const looks = [1, 1.16, 1.25, 1.5, 2].map((k) => { const o = wlgDecorLook({ ...wlgView(BOX.w, BOX.h), r: 0.43 * 480 * k }); const out = {};
    for (const n in o) out[n] = typeof o[n] === "number" ? q(o[n]) : o[n]; return out; });
  vgDecor = function (v, o) { seen.push([q(v.r), o.glossA == null ? null : q(o.glossA), o.gloss !== false, o.rimMax == null ? null : q(o.rimMax)]); return real.apply(this, arguments); };
  try { for (const k of [1, 1.25, 2, 8]) { _wlg.k = k; wlgPaint(false); } } finally { vgDecor = real; }
  return { looks, seen }; });
// B1 fixer: a moving frame of the whole globe is paced for 'lo' frames but never locks 'lo' for the zoom-in (k 1 slow
// frames: no lock; zoomed in past the box: the same frames lock it)
fresh(); T("pace_whole", () => { const out = []; for (const k of [1, 1.3]) { _wlg.spin = false; _wlg.ad = { ms: [], loMs: [], lockLo: false, fast: false }; _wlg.k = k;
    wlgPaint(false); for (let i = 0; i < 10; i++) { vgRunTimers(60); paintCost(30, () => wlgPaint(true)); } vgRunTimers(1); out.push([_wlg.ad.lockLo, _wlg.ad.ms.length, _wlg.ad.loMs.length]); }
  vgRunTimers(300); return out; });
// B1 fixer pass 2: a zoom-out's moving frames build the decoration (at 1x) for a globe 1.3 times smaller (never under
// the whole globe's) and show it CSS-scaled up until they pass it: from k 2 to 1 by x0.95, three builds, never
// scaled by more than 1.3
fresh(); T("decor_out_ahead", () => { _wlg.k = 2; wlgPaint(false); const d0 = vgDecorBuilds, fs = [];
  while (_wlg.k > 1) { _wlg.k = Math.max(1, _wlg.k * 0.95); wlgPaint(true); fs.push(wlgView(BOX.w, BOX.h).r / _wlg.decV.r); }
  const q = (x) => Math.round(x * 1000) / 1000; return [vgDecorBuilds - d0, q(Math.min(...fs)), q(Math.max(...fs)), fs.length, q(_wlg.decV.r)]; });
T("errors", () => vgErrors.slice());
"""
DRV5_SHOW = r"""
T("lo_on_show", () => { wlgShow(); const a = _wlg.box.getAttribute("data-drawn"); drainMicrotasks(); return [a, _wlg.box.getAttribute("data-drawn"), _wlg.lvl, geoAsks()]; });
"""
DRV5_SHOW3 = r"""
T("lo_once", () => { wlgShow(); visited.add("IS"); wlgShow(); wlgShow(); return [_wlg.box.getAttribute("data-drawn"), spyCount("vgPaintMap", () => drainMicrotasks()), _wlg.lvl]; });
"""
DRV5_MID = r"""
wlgShow(); drainMicrotasks(); fresh();
T("want_mid", () => { const out = {}; vgFailFetch("/geo/"); _wlg.k = 4; _wlg.ctr = { lon: -3, lat: 54 }; wlgPaint(false); out.inline = [geoAsks(), _wlg.lvl];
  wlgWantMid(); out.asking = _wlg.midAsked; drainMicrotasks(); out.failed = [geoAsks(), _wlg.midAsked, _wlg.lvl];
  wlgWantMid(); drainMicrotasks(); out.again = [geoAsks(), _wlg.midAsked];
  vgServeFiles({ "/geo/": GEO }); wlgWantMid(); wlgWantMid(); drainMicrotasks(); out.served = [geoAsks(), !!vgLayerNow("mid"), _wlg.lvl];
  wlgWantMid(); drainMicrotasks(); out.after = geoAsks(); return out; });
"""
DRV5_FS = r"""
wlgShow(); drainMicrotasks(); fresh();
T("fs_mid", () => { window.devicePixelRatio = 3; wlgPaint(false); drainMicrotasks(); const inline = [geoAsks(), _wlg.midAsked, _wlg.lvl];
  window.devicePixelRatio = 2; BOX.w = 1280; BOX.h = 800; mapFs = { host }; wlgPaint(true); const fs = [_wlg.midAsked, _wlg.lvl];
  drainMicrotasks(); const landed = [geoAsks(), _wlg.lvl]; vgRunTimers(150); const settled = [geoAsks(), _wlg.lvl];
  wlgPaint(true); wlgPaint(false); mapFs = null;
  return { inline, fs, landed, settled, after: [geoAsks(), _wlg.lvl] }; });
"""
J5 = jsc_json("{" + PRE5 + LAYERS5 + HELP5 + DRV5 + "}", SUBS5, timeout=300)
results.append(ok("error" not in J5 and not [k for k, v in J5.items() if isinstance(v, dict) and "error" in v],
                  "B1: jsc ran every Task 5 case %s" % ({k: v for k, v in J5.items() if isinstance(v, dict) and "error" in v} or J5.get("error", ""))))
G5 = lambda k: J5.get(k) if J5.get(k) is not None else {}
uk = G5("uk_whole_every_lod")
results.append(ok(uk == [["GB"], NATIONS, ["GB"], NATIONS],
                  "Doug's whole-UK rule at every level: a Scotland Been, then an England Want, fills GB on 'lo' (k 1) and the "
                  "four nations on 'mid' (k 4) %s" % uk))
us = G5("uk_whole_styles")
results.append(ok(us == [["lo", ["rgb(10,125,40)"]], ["mid", ["rgb(10,125,40)"]], ["lo", ["rgb(249,115,22)"]], ["mid", ["rgb(249,115,22)"]]],
                  "... green then orange, the same colour at both levels: nothing changes colour when detail loads %s" % us))
results.append(ok(G5("lod_rest_moving") == ["lo", "mid", "lo", "mid"],
                  "levels: rest k 1 'lo' (D 7.2), rest k 1.6 'mid' (D 11.5), moving k 4 'lo' (D 28.8), moving k 8 'mid' (D 57.6) %s"
                  % G5("lod_rest_moving")))
results.append(ok(G5("lock_lo") == "lo", "slow moving frames (median over 25 ms) lock moving frames to 'lo', even at k 8 %s" % G5("lock_lo")))
results.append(ok(G5("decor_once") == [0, 1], "30 moving frames build no decoration; one shade per page %s" % G5("decor_once")))
results.append(ok(G5("pace_gap") == {"spin": [0, False], "idle": [False, 8, 0, "lo"], "idle100": [False, 8, 0], "slowJs": [True, 30, "lo"],
                                     "raster": [False, False, 20], "rasterSlow": [True, 30], "quick": [True, 5], "nextFirst": [10],
                                     "reset": [1, 0], "whole": [False, 0, 8]},
                  "pass 2 pacing, by what a moving frame costs (its paint to the first task after it, or to the next paint): the "
                  "spin's frames don't count; cheap frames 50 or 100 ms apart (a slow, careful drag) count 0 and never lock 'lo'; "
                  "30 ms paints lock it; 5 ms of JS and 15 after the paint (a software raster) count 20, never fast, and 5 + 25 "
                  "lock; 4 + 1 at 60 Hz is fast; a paint that starts before the last one's timer ends it there; a pacing reset "
                  "drops what was pending; a whole globe's slow frames never lock %s" % G5("pace_gap")))
results.append(ok(G5("tween_pacing") == [False, False, ["lo"], "mid"],
                  "pass 2 (browser review): ＋ ＋ － － where a 'lo' frame costs 14 ms (5 of JS): never fast, so no zoom-out frame "
                  "is 'mid' and the lock never latches; a k 8 moving frame then draws 'mid' %s" % G5("tween_pacing")))
results.append(ok(G5("decor_out_ahead") == [3, 1, 1.3, 14, 206.4],
                  "pass 2 (G2): a zoom-out's moving frames (k 2 to 1 by x0.95: 14) build the decoration 3 times, each for a "
                  "globe 1.3 times smaller (not under the whole globe's), shown scaled up by 1 to 1.3 %s" % G5("decor_out_ahead")))
results.append(ok(G5("settle") == ["lo", 150, "mid"], "a moving frame at k 1.6 draws 'lo'; the rest redraw 150 ms later draws 'mid' %s" % G5("settle")))
gn = G5("gesture_no_project")
gnum = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", gn[1])] if isinstance(gn, list) and len(gn) == 2 and isinstance(gn[1], str) else []
results.append(ok(isinstance(gn, list) and gn[0] == 0 and gn[1].startswith("translate(") and "scale(" in gn[1] and len(gnum) == 3
                  and all(abs(a - b) <= 0.01 for a, b in zip(gnum, [-106.25, -81.25, 1.5625])),
                  "two gesture frames (x1.25 about (100, 100), then (300, 200)) project nothing and scale the stack: %s" % gn))
gs = G5("gesture_settle")
results.append(ok(gs == [True, 150, 1, "", 1], "a gesture frame schedules the rest redraw 150 ms on, which re-projects once and clears the "
                  "transform %s" % gs))
gr = G5("gesture_reproject")
results.append(ok(gr == [1, "", 1, 150], "200 ms after the last projection (and the gesture's first frame) a gesture frame re-projects "
                  "(moving) instead, the transform reset %s" % gr))
gf = G5("gesture_first") or {}
_r14 = round(825.6 / 1.015 ** 14 / 1.3, 2)
results.append(ok(gf == {"rest0": [None, True, [855, 600], "wlgmap wlgoff", True],
                         "first": [1, True, "", True, 855, 0, True],
                         "notYet": [0, True],
                         "ahead": [1, round(825.6 / 1.015 / 1.3, 2), round(825.6 / 1.015 / 1.3, 2), True, False],
                         "reproj": [208, True, 855, 0, "", True, True],
                         "ahead2": [1, _r14, _r14],
                         "rest": [True, 1368, "wlgmap wlgoff", True, None]},
                  "B1-1b (G2, review pass 1): a rest frame at k 4 has the low canvas made after it (855x600 at 1.25x, hidden); "
                  "a zoom-out's first frame re-projects at once on it, no transform left, no decoration built in its frame; "
                  "its work ahead waits for the frame (not a timer alone), then builds the decoration ahead (1x, r / 1.3, "
                  "placed for the view on screen); the next re-projection comes 200 ms on, on the low canvas, building nothing, "
                  "and another ahead follows; the rest frame on the main canvas at 2x, the low one kept %s" % gf))
gfi = G5("gesture_first_in")
results.append(ok(gfi == [None, 0, True, False, 0, [855, 600], [None, True, "wlgmap"]],
                  "B1-1b: no low canvas at k 1; a zoom-in's first frame only scales; its ahead, after the frame, makes the low "
                  "canvas only (no decoration built); Map view drops it %s" % gfi))
no = G5("notch_out") or {}
results.append(ok(no == {"k4": [1, False, True, 855, 0, 3.2], "whole": [0, True, False, 1368, 1, 1], "phone2x": [1, False, False, 768, 0, 3.2, None]},
                  "B1-1b (browser review): one ⌘-wheel notch out at k 4, 300 ms after a rest frame, projects once on the low "
                  "canvas (no transform: no shrunken map with empty margins), building no decoration in its frame; a whole "
                  "globe's notch out only scales (building the 1x decoration in its frame: the box cut its halo, notch_cut); a 2x phone's 384px box (no low canvas: G10) re-projects at 2x %s" % no))
dc = G5("decor_cut")
results.append(ok(dc == [False, True, True, True, False, False],
                  "B1-1b review pass 2: wlgDecorCut: covering rects are no cut; a cut front (back covering), a cut back (front "
                  "covering) and a missing back where the halo shows are; never zooming in, nor where the box reaches only "
                  "inside 0.7 r %s" % dc))
nc = G5("notch_cut") or {}
def _nc_ok(c, seen=True):
    return (isinstance(c, dict) and c.get("frame") == ["", 1, True, True, True, True]
            and (c.get("rim") or [1])[0] == 0 and ((c.get("rim") or [0, 0])[1] > 0) == seen and (c.get("halo") or [1])[0] == 0
            and c.get("ahead") == [1, True, True] and c.get("rest") == [2, True, True])
results.append(ok(all(_nc_ok(nc.get(x)) for x in ("a", "b", "c")) and _nc_ok(nc.get("limb"), False)
                  and (nc.get("far") or {}).get("frame", [None, None])[:2] == ["", 0] and (nc.get("far") or {}).get("ahead", [None])[0] == 1
                  and all(isinstance(x, list) and x[:4] == [0, 1, True, True] and x[4][0] == 0 and x[4][1] > 0 and x[5][0] == 0
                          and x[5][1] > 0 and x[6:] == [1, True] for x in (nc.get("whole") or [None])),
                  "B1-1b review pass 2 (blocking): a notch out where the box cut the decoration (684x480@2 k 2, 390x360@3 k 1.4, "
                  "full screen 1248x732@2 k 2.5; at k 3 only the limb at the box's corners) re-projects at once and builds the 1x "
                  "decoration for r / 1.3 (halo 0.5x) in "
                  "that frame: no transform, every rim point and the halo's ring in the box inside the placed canvases; its "
                  "work ahead builds nothing more, the rest frame builds it whole at the screen's density; at k 6 nothing is "
                  "built in the frame (the ahead builds as before); a whole globe's notch (k 1.1, 1.15) only scales, building "
                  "the 1x decoration in its frame (the box cut its halo): the rim and halo ring inside the canvases as the "
                  "transform places them; its next scaled frame builds nothing %s" % nc))
le = G5("low_edges")
results.append(ok(le == {"fs15": [[True, 1920, False], [True, 1920, False]], "fitDrop": [True, None, False, True],
                         "aheadBox": [True, 0, 855, 684], "warmShown": [True, 855, 600]},
                  "B1-1b review pass 2 (mutation gaps): full screen 1280x800@1.5 draws moving frames and zoom re-projections "
                  "at 1.5x on the main canvas, no second one (it does not fit G10 there); a second canvas that stops fitting "
                  "(the page zoomed from 2x to 1.5x) goes at the next zoom frame; a zoom-out's work ahead builds nothing once "
                  "the box changed size; the low canvas's making never resizes the one on screen %s" % le))
sp = G5("shade_px") or {}
results.append(ok(sp.get("px") == [512, 512, 512, 512, 512, 256, 256, 256, 256, 128, 512]
                  and (sp.get("dpr2") or [None])[0] == [512] and sp["dpr2"][1][0] == round(sp["dpr2"][1][1])
                  and (sp.get("dpr1") or [None])[:3] == [[256], True, 0] and sp["dpr1"][3][0] == round(sp["dpr1"][3][1] * 0.5)
                  and (sp.get("dpr125") or [None])[0] == [256] and sp["dpr125"][1][0] == round(sp["dpr125"][1][1] * 0.5)
                  and (sp.get("back2") or [None])[0] == [512] and sp["back2"][1][0] == round(sp["back2"][1][1]) and sp["back2"][2] is True,
                  "B1-1b review pass 2 (G10): the shade sized for the box (512 at 684x480@2, 360x360@3, 1280x800@2 and 1.5x; 256 "
                  "at 1.25x, 1x and a 290px box at 2x and 1.5x; 128 at 290px 1x), one shade canvas in the stack (the old one out "
                  "and freed); the halo at 0.5x under 1.5x, 1x from 1.5x %s" % sp))
mz = G5("mem_zoomed") or {}
_mzc = mz.get("cases") or []
_mzlow = [True, True, True, True, True, False, False, False, False, False, False, False, False, False, False] + [False] * 11
results.append(ok(len(_mzc) == 26 and all(isinstance(x, list) and len(x) == 3 and x[1] <= 3 for x in _mzc) and [x[2] for x in _mzc] == _mzlow
                  and isinstance(mz.get("leave"), list) and mz["leave"][0] == 1600 and mz["leave"][1] <= 3 and mz["leave"][2] is None
                  and mz["leave"][3] <= 3 and mz["leave"][4] == 855,
                  "B1-1b (G10, code review): every surface <= 3 x box x dpr^2 at rest, mid-gesture and after it, the low canvas "
                  "only where it fits (684x480@2, 360x360@3, full screen 1280x800@2; not a 2x phone's box, nor at 1.5x or "
                  "1.3x); review pass 2: also at 1x (684x480 k 1 to 4, full screen 1280x800), 1.25x, 1.3x and 1.4x at k 1.56, and "
                  "a 320px phone's 290px box at 2x, 1.5x and 1x; leaving a zoomed full screen drops its low canvas at the first frame on the page, the page's made "
                  "after it %s" % mz))
lk8 = G5("level_k8")
results.append(ok(lk8 == [["mid", 855, 57.6], ["mid", 450, 64.8], ["mid", 1600, 96.1], ["mid", 1600, 96.1]],
                  "B1-1b (both reviews): at k 8 a zoom re-projection (684x480@2, 360x360@3, at 1.25x) and a full-screen moving "
                  "frame and re-projection (1280x800@2, 1.25x) draw 'mid': the level is the zoom's at the screen's density %s" % lk8))
lm3 = G5("lock_mixed_3x")
results.append(ok(lm3 == [",".join(["m"] * 7 + ["mL"] + ["lL"] * 8), 64.8],
                  "B1-1b (code review): a 3x phone at k 8, pinch re-projections and drags alternating at 40 ms: 'lo' locked "
                  "after 8 frames and kept (one D, 64.8, for both) %s" % lm3))
lz = G5("lock_zoom") or {}
results.append(ok(lz == {"a": [True, 9.37, "lo"], "b": [",".join(["mid"] * 10), False, 57.64],
                         "c": [True, ",".join(["mid"] * 8 + ["lo"] * 2), True, 57.64]},
                  "B1-1b: the 'lo' lock is its zoom's: (a) 30 ms frames at k 1.3 lock 'lo' there (D 9.37); (b) at k 8 (D 57.6, "
                  "past twice that) 12 ms frames all draw 'mid' and the lock is gone; (c) a device slow at every zoom draws 'mid' "
                  "8 frames at k 8, then 'lo' (locked again at its D) %s" % lz))
tk8 = G5("tween_then_k8")
results.append(ok(isinstance(tk8, list) and len(tk8) == 3 and tk8[1] == 8 and tk8[2] == ",".join(["mid"] * 10),
                  "B1-1b: ＋ ＋ － － on a slow device (28 ms 'lo' tween frames; locked: %s), then a wheel to k 8 and a drag of "
                  "12 ms frames: every moving frame at k 8 draws 'mid' %s" % (tk8[0] if isinstance(tk8, list) and tk8 else None, tk8)))
results.append(ok(G5("no_specks") == ["undefined"] * 3, "no archipelago specks anywhere: wlgDots, wlgSpecks and _wlgSpecks are gone (B1-3 Task 17) %s" % G5("no_specks")))
results.append(ok(G5("tiny_dot") == [1, 0], "Tonga (Want) a dot at k 1, its own shape at k 8 %s" % G5("tiny_dot")))
mm = G5("mem")
results.append(ok(isinstance(mm, list) and len(mm) == 5 and all(isinstance(x, (int, float)) and x <= 3 for x in mm),
                  "G10: canvasPx <= 3 x box x dpr^2 at 684x480@2 k 1/4/8, 360x360@3, 1280x800@2 %s" % [round(x, 2) for x in mm or [] if isinstance(x, (int, float))]))
mz = G5("marks_change_zoomed")
results.append(ok(mz == ["mid", NATIONS], "marks changed while zoomed in (k 4) repaint at 'mid', Wales colouring the whole UK %s" % mz))
dm = G5("dom")
results.append(ok(dm.get("inBox") is True and dm.get("kids") == ["back", "map", "shade", "front"] and dm.get("hidden") == ["true"] * 4
                  and dm.get("mapCls") == "wlgmap" and dm.get("stackCls") == "wlgstack" and dm.get("mapStyle") == ["", ""]
                  and dm.get("back") == ["94px", "0px", "496px", "480px"] and dm.get("front") == ["130.5px", "28.5px", "423px", "423px"]
                  and dm.get("shade") == ["wlgshade", ["135.6px", "33.6px", "412.8px", "412.8px"]] and dm.get("multiply") is False,
                  "the stack in the box: back, map, the light, front (all aria-hidden); back/front at their rects and the light "
                  "(the page's shade canvas, .wlgshade: CSS multiply) at (cx - r, cy - r, 2r, 2r) inline, CSS px; the map canvas "
                  "sized by CSS alone and drawn unlit (no multiply drawImage on it) %s" % dm))
dmv = G5("decor_moving")
results.append(ok(dmv.get("up") == [0, True, ["77.625px", "-24.375px", "528.75px", "528.75px"]]
                  and dmv.get("rest", [None])[0] == 1 and dmv.get("rest", [None, None])[1] != dmv["up"][2]
                  and dmv.get("down", [None])[0] == 2 and dmv.get("down", [None, None])[1] == ["130px", "28px", "424px", "424px"]
                  and dmv.get("box") == [3, 4] and dmv.get("shade") == [["93.6px", "33.6px", "412.8px", "412.8px"], True],
                  "moving: a bigger globe shows the decor it has CSS-scaled about the centre (no build); at rest it is rebuilt "
                  "sharp; a smaller globe or a new box size rebuilds it at once (the halo and rim never go missing), a smaller one "
                  "while moving at 1x (whole px: the rest frame rebuilds it sharp) %s" % dmv))
dlk = G5("decor_look")
results.append(ok(dlk == {"looks": [{}, {}, {"glossA": 0.75, "rimMax": 8.442}, {"glossA": 0.033, "rimMax": 4.264}, {"gloss": False, "rimMax": 4}],
                          "seen": [[206.4, None, True, None], [258, 0.75, True, 8.442], [412.8, None, False, 4], [1651.2, None, False, 4]]},
                  "B1 fixer: past half the box's short side the gloss fades (k 1.25: 0.75, the rim 8.44 px) to none at 1.3 x that "
                  "(k 1.51; rim 4 px); the whole globe as before; wlgPaint passes it to vgDecor %s" % dlk))
results.append(ok(G5("pace_whole") == [[False, 0, 8], [True, 8, 8]],
                  "B1 fixer: slow moving frames of the whole globe (k 1) never lock 'lo' (vgPace lock false); zoomed in past the "
                  "box (k 1.3) the same frames lock it %s" % G5("pace_whole")))
results.append(ok(G5("precision") == [[None, "none"], [1, "none"]],
                  "the map canvas is drawn unlit (the shade layer lights it); a moving frame resamples at VG_MOVE_PRECISION (1 CSS px), "
                  "the frame at rest at d3's default %s" % G5("precision")))
dn = G5("density")
results.append(ok(dn.get("dpr2") == [1368, 960, "globe"] and dn.get("move2") == [1368, 960, "globe"]
                  and dn.get("dpr3") == [1080, 1080, "globe"] and dn.get("dpr4") == [1080, 1080, "globe"] and dn.get("dpr1") == [360, 360, "globe"],
                  "density: box x min(dpr, 3), moving or at rest (inline) %s" % dn))
results.append(ok(dn.get("fsMove") == [1600, 1000, "globe"] and dn.get("fsRest") == [2560, 1600, "globe"] and dn.get("fsSmall") == [1280, 800, "globe"],
                  "full screen: a moving frame over 2 MP at 1.25x, sharp at rest; under 2 MP at the screen's density %s"
                  % {k: dn.get(k) for k in ("fsMove", "fsRest", "fsSmall")}))
fl = G5("fs_low_canvas") or {}
results.append(ok(re.search(r"^\.wlgstack > \.wlgoff \{ visibility: hidden; \}$", CSS, re.M) is not None,
                  "styles.css hides the map canvas not in use (.wlgoff: full screen's other one)"))
results.append(ok(fl.get("first") == ["back map low shade front", True, [1600, 1000], ["wlgmap wlgoff", "wlgmap"]]
                  and fl.get("left") == ["back map shade front", None, False, 0, True, 2560, ["wlgmap", None]]
                  and fl.get("inline") == ["back map shade front", True, 2560, False]
                  and fl.get("rest0") == ["back map shade front", True, 2560, ["wlgmap", None], True]
                  and fl.get("warm") == ["back map low shade front", [1600, 1000], ["wlgmap", "wlgmap wlgoff"], True, False, True]
                  and fl.get("move") == [True, True, [2560, 1600, 1000], True, "true", ["wlgmap wlgoff", "wlgmap"]]
                  and fl.get("rest") == [True, 2560, True, 1600, ["wlgmap", "wlgmap wlgoff"], False]
                  and isinstance(fl.get("mem"), (int, float)) and fl["mem"] <= 3
                  and fl.get("again") == [True, True, 1600, 2560, "back map low shade front"]
                  and fl.get("late") == [True, None, "back map shade front", ["wlgmap", None]],
                  "full screen over 2 MP: moving frames draw on a second map canvas (1.25x, under the light, the rest one hidden "
                  "and untouched), made by a rest frame's own later task (or the first moving frame, if that comes first), the rest "
                  "frame on the first (the moving one hidden, kept: the next gesture makes and resizes nothing); G10 with both <= 3; "
                  "leaving full screen drops it, and a making still pending makes none %s" % fl))
results.append(ok(dn.get("hidden") == [0, True] and dn.get("gone") == 0,
                  "no paint while the box has no width (Map view, a hidden tab) or is out of the page %s" % {k: dn.get(k) for k in ("hidden", "gone")}))
results.append(ok(G5("errors") == [], "no timer or frame callback threw %s" % G5("errors")))
J5s = jsc_json("{" + PRE5 + HELP5 + DRV5_SHOW + "}", SUBS5)
results.append(ok(J5s.get("lo_on_show") == ["disc", "globe", "lo", 0],
                  "before 'lo' is built: decor and the sea disc (data-drawn disc), then the globe once it lands; no /geo/ "
                  "request at k 1 %s" % J5s.get("lo_on_show", J5s.get("error"))))
J5o = jsc_json("{" + PRE5 + HELP5 + DRV5_SHOW3 + "}", SUBS5)
results.append(ok(J5o.get("lo_once") == ["disc", 1, "lo"],
                  "three renders while 'lo' loads (marks changing between them): one repaint when it lands %s" % J5o.get("lo_once", J5o.get("error"))))
J5m = jsc_json("{" + PRE5 + HELP5 + DRV5_MID + "}", SUBS5)
wm = J5m.get("want_mid") or {}
results.append(ok(wm == {"inline": [0, "lo"], "asking": True, "failed": [1, False, "lo"], "again": [2, False], "served": [3, True, "mid"], "after": 3},
                  "wlgWantMid: inline at rest 'mid' waits (no ask; 'lo' draws); one ask at a time, a failure lets the next ask "
                  "retry, the layer landing repaints at 'mid'; loaded, never asked again %s" % (wm or J5m.get("error"))))
J5f = jsc_json("{" + PRE5 + HELP5 + DRV5_FS + "}", SUBS5)
fm = J5f.get("fs_mid") or {}
results.append(ok(fm == {"inline": [0, False, "lo"], "fs": [True, "lo"], "landed": [1, "lo"], "settled": [1, "mid"], "after": [1, "mid"]},
                  "full screen asks for 'mid' once its globe reaches D 10 at rest (1280x800@2), even from a moving frame; landing "
                  "while that frame's rest redraw is due, the redraw draws it (no second sharp paint); inline 684x480@3 (D 10.8) "
                  "waits for a zoom-in %s" % (fm or J5f.get("error"))))
wp5 = (re.search(r"^function wlgPaint\(moving(?:, zoom(?:, soft)?)?\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
ws5 = (re.search(r"^function wlgShow\(\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
sp5 = (re.search(r"^function wlgSpin\(now\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok("vgPaintTiny(" in wp5 and 'tiny: "zoom"' in wp5 and "vgColorsFor(" in wp5 and "wlgDots(" not in wp5 and "globeDraw(" not in wp5
                  and "_wlg.k" in (re.search(r"^function wlgView\(w, h\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
                  and re.search(r'vgLayer\("lo"\)\.then\(\(\) => \{ _wlg\.loWait = false; wlgPaint\(false\); \}, \(\) => \{ _wlg\.loWait = false; \}\)', ws5)
                  and "wlgPaint(!!_wlg.drag || !!_wlg.raf)" in ws5 and "wlgPaint(true)" in sp5,
                  "wlgPaint: vgColorsFor + vgPaintMap, then vgPaintTiny 'zoom' last; no wlgDots, no raster; wlgView's r has k; "
                  "wlgShow asks for 'lo' itself (a failure handled) and the ResizeObserver repaints moving while dragged or spun; "
                  "the spin's frames are moving"))

# --- B1 Task 6: zoom ---------------------------------------------------------------------------------------------
# Under the Task 5 prelude (684x480 box, dpr 2, both layers in unless a run says otherwise):
#   * vgZoomAbout keeps the place under the pointer under it (<= 0.5 px) from k 1 to 8 by x1.25 and back by x0.8
#     wherever a north-up centre can hold it (checked here by sampling every centre latitude), the box corner at
#     k 8 -> 6.4 too; a point off the disc, or one no centre at the new radius can hold, zooms about the centre;
#   * vgWheelFactor: clamp(exp(-px/200), 0.8, 1.25), lines x40 px, pages x800 px;
#   * wlgZoomBy: k in [1, 8], the spin stopped for good, 'mid' asked on the first zoom-in (a failure lets the next
#     zoom-in retry), a tween (＋/－) about its point, the wheel and Safari's pinch at once (a CSS-scaled
#     gesture frame), the touch-action class while k > 1; under reduced motion a tween jumps;
#   * the wheel: ⌘/Ctrl zooms (prevented), and so does a plain wheel in full screen; on the page a plain one scrolls
#     and shows mapWheelHint; Safari's gesture events zoom only without touch points; in Map view nothing is touched;
#   * ＋/－/⌂ in Globe view are the globe's (stopped before attachMapZoom's handler; the flat map's zoom untouched),
#     ⌂ and a chip turned off fly to wlgStartView (today's ⌂ centre, k 1); a chip flies to wlgContView;
#   * a tween builds the decoration at most once (zooming in: none until the rest redraw); a Map/Globe switch mid
#     tween or mid gesture lands it on its target with no transform left.
DRV6 = r"""
const r6 = (v) => Math.round(v * 1e6) / 1e6;
const fresh6 = () => { fresh(); if (typeof wlgTweenStop === "function") wlgTweenStop(); host.classList.remove("wlgzoom"); de.setAttribute("data-wlv", "globe");
  navigator.maxTouchPoints = 0; wlgPaint(false); };
const finishTween = () => { for (let i = 0; i < 200 && _wlg.tw; i++) vgFrames(1, 16); };
const sameCentre = (a, b) => Math.abs(tgWrap(a.lon - b.lon)) < 1e-6 && Math.abs(a.lat - b.lat) < 1e-6;
const evt = (o) => Object.assign({ stopped: false, defaultPrevented: false, stopPropagation() { this.stopped = true; }, preventDefault() { this.defaultPrevented = true; } }, o);
// a click on a zoom button: its target's closest() finds the button for any .mapzoom / data-z selector
const clickOn = (sel) => { const z = (/data-z="(\w+)"/.exec(sel) || [])[1], btn = { dataset: { z }, getAttribute: (k) => (k === "data-z" ? z : null) };
  return evt({ type: "click", target: { closest: (s) => (/mapzoom|data-z/.test(s) ? btn : null) } }); };
// the view of the 684x480 box at k
const VB = (lon, lat, k) => ({ lon, lat, r: 0.43 * 480 * k, cx: 342, cy: 240, w: 684, h: 480 });
let seed6 = 20261205;
const rnd6 = () => { seed6 = (seed6 + 0x6D2B79F5) | 0; let t = Math.imul(seed6 ^ (seed6 >>> 15), 1 | seed6); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
// some north-up centre at r2 puts g under (X, Y): the latitude under that screen point, asin(z sin(lat0) + y cos(lat0)),
// sampled over every centre latitude lat0 in [-90, 90] (the longitude can always follow); sampling only narrows the range
const canHold = (g, X, Y, r2) => { const x = (X - 342) / r2, y = (240 - Y) / r2; if (x * x + y * y > 1) return false;
  const z = Math.sqrt(1 - x * x - y * y); let lo = 9, hi = -9;
  for (let p = -90; p <= 90; p += 0.05) { const s = z * Math.sin(p * G_RAD) + y * Math.cos(p * G_RAD); if (s < lo) lo = s; if (s > hi) hi = s; }
  const sg = Math.sin(g[1] * G_RAD); return sg >= lo && sg <= hi; };
const ZA = { n: 0, ins: 0, outs: 0, stops: 0, corners: 0, two: 0, rootBad: 0, otherHeld: 0 };
// B1 fixer (review A7): where two north-up centres hold the place under the pointer, vgZoomAbout takes the one whose
// latitude is nearer the view's (the other is a real one too: it also keeps the place under the pointer)
const rootCheck = (v, X, Y, r2, g, c) => { const x = (X - v.cx) / r2, y = (v.cy - Y) / r2, d2 = x * x + y * y; if (!(d2 <= 1)) return;
  const z = Math.sqrt(1 - d2), R = Math.hypot(y, z), s = Math.sin(g[1] * G_RAD) / R; if (!(Math.abs(s) <= 1)) return;
  const a = Math.asin(s), cc = Math.atan2(y, z), wr = (t) => Math.atan2(Math.sin(t), Math.cos(t));
  const roots = [wr(a - cc), wr(Math.PI - a - cc)].filter((t) => Math.abs(t) <= Math.PI / 2).map((t) => t / G_RAD);
  if (roots.length < 2 || Math.abs(roots[0] - roots[1]) < 1e-6) return;
  ZA.two++; const other = Math.abs(c.lat - roots[0]) < Math.abs(c.lat - roots[1]) ? roots[1] : roots[0];
  if (Math.abs(c.lat - v.lat) > Math.abs(other - v.lat) + 1e-9) ZA.rootBad++;
  const ol = g[0] - Math.atan2(x, z * Math.cos(other * G_RAD) - y * Math.sin(other * G_RAD)) / G_RAD, q = globeProject(g[0], g[1], { ...v, lon: ol, lat: other, r: r2 });
  if (q[2] && Math.hypot(q[0] - X, q[1] - Y) <= 0.5) ZA.otherHeld++; };
// the worst f(view, X, Y, r2) over 200 seeded cases: view lat within ±60, a point within 0.9 r of the centre and
// within ±75° latitude; zoomed in from k 1 to 8 by x1.25, then out from 8 by x0.8 while a centre can hold it; and a
// box corner at k 8 zoomed to 6.4 where one can
const worstPx200 = (f) => { let worst = 0;
  for (let c = 0; c < 200; c++) {
    let v = VB(rnd6() * 360 - 180, rnd6() * 120 - 60, 1), X, Y, g;
    do { X = 342 + (rnd6() * 2 - 1) * 0.9 * v.r; Y = 240 + (rnd6() * 2 - 1) * 0.9 * v.r; g = globeInverse(X, Y, v); }
    while (!g || Math.hypot(X - 342, Y - 240) > 0.9 * v.r || Math.abs(g[1]) > 75);
    let k = 1;
    while (k < 8) { const k2 = Math.min(8, k * 1.25), r2 = 0.43 * 480 * k2; worst = Math.max(worst, f(v, X, Y, r2)); ZA.n++; ZA.ins++;
      const cc = vgZoomAbout(v, X, Y, r2); v = VB(cc.lon, cc.lat, k2); k = k2; }
    while (k > 1) { const k2 = Math.max(1, k * 0.8), r2 = 0.43 * 480 * k2, gg = globeInverse(X, Y, v);
      if (!gg || !canHold(gg, X, Y, r2)) { ZA.stops++; break; }
      worst = Math.max(worst, f(v, X, Y, r2)); ZA.n++; ZA.outs++; const cc = vgZoomAbout(v, X, Y, r2); v = VB(cc.lon, cc.lat, k2); k = k2; }
    const v8 = VB(rnd6() * 360 - 180, rnd6() * 120 - 60, 8), Xc = c % 2 ? 0 : 684, Yc = c % 4 < 2 ? 0 : 480, gc = globeInverse(Xc, Yc, v8);
    if (gc && canHold(gc, Xc, Yc, 0.43 * 480 * 6.4)) { worst = Math.max(worst, f(v8, Xc, Yc, 0.43 * 480 * 6.4)); ZA.n++; ZA.corners++; }
  }
  return worst; };
T("zoom_about", () => worstPx200((v, X, Y, r2) => { const c = vgZoomAbout(v, X, Y, r2), g = globeInverse(X, Y, v), q = globeProject(g[0], g[1], { ...v, ...c, r: r2 }); rootCheck(v, X, Y, r2, g, c);
  return q[2] && isFinite(q[0]) && isFinite(q[1]) ? Math.hypot(q[0] - X, q[1] - Y) : 1e9; }));
T("zoom_about_n", () => ZA);
T("zoom_off_disc", () => vgZoomAbout({ lon: 5, lat: 6, r: 100, cx: 100, cy: 100 }, 250, 100, 150));
T("zoom_out_limb", () => vgZoomAbout({ lon: 0, lat: 0, r: 258, cx: 342, cy: 240 }, 342 + 245, 240, 206.4));
// on the new disc, but past what north-up allows: looking down on the pole (lat 85), a place 0.9 r below the centre
// (20.8N) can sit no lower than latitude asin(z) = 18.7 at 0.95 r
T("zoom_out_northup", () => { const v = VB(0, 85, 4), X = 342, Y = 240 + 0.9 * v.r, g = globeInverse(X, Y, v), r2 = v.r * 0.95, c = vgZoomAbout(v, X, Y, r2);
  return [Math.hypot(X - 342, Y - 240) < r2, canHold(g, X, Y, r2), c]; });
T("wheel_factor", () => [[-100,0],[100,0],[-10,0],[-3,1],[3,1],[0.5,2]].map(([d, m]) => vgWheelFactor(d, m)));
const kClamp = () => { fresh6(); _wlg.k = 7.9; for (let i = 0; i < 20; i++) wlgZoomBy(1.25, 342, 240, false); const a = r6(_wlg.k);
  fresh6(); const c0 = { ..._wlg.ctr }; wlgZoomBy(0.8, 100, 100, false); return [a, r6(_wlg.k), sameCentre(c0, _wlg.ctr)]; };
T("k_clamp", () => kClamp());
// B1 fixer (review A2): a wheel notch off the disc zooms about the centre, and so does the CSS preview between projections:
// two notches at (20, 20), k 1: the disc's centre stays at the box's
T("wheel_off_disc_preview", () => { fresh6(); const c0 = { ..._wlg.ctr }; wlgZoomBy(1.25, 20, 20, false); wlgZoomBy(1.25, 20, 20, false);
  const tf = _wlg.stack.style.transform || "", m = /^translate\(([-\d.e]+)px, ([-\d.e]+)px\) scale\(([-\d.e]+)\)$/.exec(tf);
  const out = { centre: m ? [r6(+m[1] + +m[3] * 342), r6(+m[2] + +m[3] * 240), r6(+m[3])] : tf, same: sameCentre(c0, _wlg.ctr), k: r6(_wlg.k) };
  vgRunTimers(300); return out; });
// a wheel notch (deltaY -100) over the box centre: on the page or in full screen (mapFs), with or without ctrl
const wheelIn = (o) => { fresh6(); mapFs = o.fs ? { host } : null; let hints = 0; const real = mapWheelHint; mapWheelHint = () => { hints++; };
  const ev = evt({ type: "wheel", deltaY: -100, deltaX: 0, deltaMode: 0, ctrlKey: !!o.ctrl, metaKey: false, clientX: 342, clientY: 240, target: _wlg.cv });
  try { wlgWheel(ev); } finally { mapWheelHint = real; mapFs = null; }
  return { prevented: ev.defaultPrevented, k: r6(_wlg.k), hint: hints > 0, stopped: ev.stopped }; };
T("fs_plain_wheel", () => [wheelIn({ fs: true, ctrl: false }), wheelIn({ fs: false, ctrl: false }), wheelIn({ fs: false, ctrl: true })]);
T("cont_view", () => ["NA","SA","EU","AS","AF","OC"].map((c) => { const v = wlgContView(c, 684, 480); return { lon: r6(v.lon), lat: r6(v.lat), k: r6(v.k) }; }));
fresh6(); T("home", () => { wlgZoomBy(2, 100, 100, false); wlgZoomBtn(clickOn('[data-z="reset"]')); finishTween(); return [r6(_wlg.k), sameCentre(_wlg.ctr, wlgStartView())]; });
fresh6(); T("chip_off_home", () => { setContFilter("EU"); finishTween(); setContFilter(null); finishTween(); const a = { ..._wlg.ctr }; wlgZoomBy(2, 100, 100, false);
  wlgZoomBtn(clickOn('[data-z="reset"]')); finishTween(); return [sameCentre(a, _wlg.ctr), r6(_wlg.k)]; });
fresh6(); T("chip_flies", () => { setContFilter("EU"); const mid = [!!_wlg.tw, host.classList.contains("wlgzoom")]; finishTween();
  const want = wlgContView("EU", 684, 480), at = [r6(_wlg.k) === r6(want.k), sameCentre(_wlg.ctr, want), _wlg.spin, contFilter];
  setContFilter("EU"); finishTween(); return { mid, at, off: [r6(_wlg.k), sameCentre(_wlg.ctr, wlgStartView()), contFilter, host.classList.contains("wlgzoom")] }; });
fresh6(); T("decor_tween", () => { _wlg.k = 1; wlgPaint(false); const d0 = vgDecorBuilds; wlgZoomBy(1.6, 342, 240, true); vgFrames(10, 16); const d1 = vgDecorBuilds; finishTween(); vgRunTimers(150); return [d1 - d0, vgDecorBuilds - d1]; });
fresh6(); T("decor_tween_out", () => { _wlg.k = 4; wlgPaint(false); const d0 = vgDecorBuilds; wlgZoomBy(1 / 1.6, 342, 240, true); const d1 = vgDecorBuilds;
  vgFrames(10, 16); const d2 = vgDecorBuilds; finishTween(); vgRunTimers(150); return [d1 - d0, d2 - d1, vgDecorBuilds - d2, r6(_wlg.k)]; });
// ＋ in Globe view, then in Map view: {k after the tween, stopped, the flat map's zoom touched}
const btnIn = (view, z) => { fresh6(); if (view !== "globe") de.removeAttribute("data-wlv");
  const z0 = JSON.stringify(host._zoom || null), ev = clickOn('[data-z="' + z + '"]'); wlgZoomBtn(ev); finishTween();
  de.setAttribute("data-wlv", "globe"); const out = { k: r6(_wlg.k), stopped: ev.stopped };
  if (view === "globe") out.flatZoomTouched = JSON.stringify(host._zoom || null) !== z0; return out; };
T("btn_capture", () => [btnIn("globe", "in"), btnIn("map", "in")]);
T("btn_out_fs", () => { fresh6(); _wlg.k = 2.56; wlgPaint(false); const o = clickOn('[data-z="out"]'); wlgZoomBtn(o); finishTween(); const out = [r6(_wlg.k), o.stopped];
  const f = clickOn('[data-z="fs"]'); wlgZoomBtn(f); return out.concat([f.stopped, r6(_wlg.k)]); });
// Safari's trackpad pinch: gesturestart (scale 1) then gesturechange (scale), with navigator.maxTouchPoints = mtp
const gestureIn = (mtp, scale) => { fresh6(); navigator.maxTouchPoints = mtp;
  const a = evt({ type: "gesturestart", scale: 1, clientX: 342, clientY: 240, target: _wlg.cv }), b = evt({ type: "gesturechange", scale, clientX: 342, clientY: 240, target: _wlg.cv });
  wlgGesture(a); wlgGesture(b); navigator.maxTouchPoints = 0;
  return { k: r6(_wlg.k), prevented: a.defaultPrevented && b.defaultPrevented ? true : a.defaultPrevented || b.defaultPrevented ? "partly" : false }; };
T("safari_gesture", () => [gestureIn(0, 1.25), gestureIn(5, 1.25)]);
T("touch_class", () => { fresh6(); _wlg.k = 2; wlgTouchMode(); const a = host.classList.contains("wlgzoom"); _wlg.k = 1; wlgTouchMode(); return [a, host.classList.contains("wlgzoom")]; });
T("touch_class_tween", () => { fresh6(); wlgZoomBy(2, 342, 240, true); const a = host.classList.contains("wlgzoom"); finishTween(); const b = host.classList.contains("wlgzoom");
  wlgZoomBtn(clickOn('[data-z="reset"]')); vgFrames(3, 16); const c = host.classList.contains("wlgzoom"); finishTween(); return [a, b, c, host.classList.contains("wlgzoom")]; });
// B1-1c: no double-click zoom on the globe (a click marks; two clicks toggle twice: the B1-1c section)
T("dbl", () => [typeof wlgDblClick, typeof wlgDbl, vgListeners(host, "dblclick").length]);
// Map view: none of the globe's handlers touches an event or the camera
T("map_view_passes", () => { fresh6(); _wlg.box.contains = (t) => t === _wlg.cv; de.removeAttribute("data-wlv");
  const w = evt({ type: "wheel", deltaY: -100, deltaX: 0, deltaMode: 0, ctrlKey: true, clientX: 342, clientY: 240, target: _wlg.cv });
  const g = evt({ type: "gesturechange", scale: 1.5, clientX: 342, clientY: 240, target: _wlg.cv }), c = clickOn('[data-z="in"]');
  const d = evt({ type: "click", button: 0, pointerType: "mouse", clientX: 342, clientY: 240, target: _wlg.cv }), v0 = [...visited].sort().join();
  wlgWheel(w); wlgGesture(g); wlgZoomBtn(c); wlgClick(d); finishTween(); de.setAttribute("data-wlv", "globe");
  return { touched: [w, g, c, d].map((x) => x.stopped || x.defaultPrevented), k: r6(_wlg.k), tw: !!_wlg.tw, marks: [...visited].sort().join() === v0 }; });
// a flight: longitude the shortest way (170 -> -170 crosses 180, never 0), latitude straight, k log-linear
T("fly", () => { fresh6(); _wlg.ctr = { lon: 170, lat: 10 }; wlgPaint(false); const lons = [], lats = [], ks = [];
  wlgFlyTo({ lon: -170, lat: 30, k: 4 }); for (let i = 0; i < 100 && _wlg.tw; i++) { vgFrames(1, 16); lons.push(_wlg.ctr.lon); lats.push(_wlg.ctr.lat); ks.push(_wlg.k); }
  const mono = (a) => a.every((x, i) => !i || x >= a[i - 1] - 1e-9);
  return { far: lons.every((x) => Math.abs(x) >= 170 - 1e-9), lat: mono(lats), k: mono(ks), end: [r6(_wlg.ctr.lon), r6(_wlg.ctr.lat), r6(_wlg.k)], frames: ks.length,
           // log-linear: lat and log k move by the same eased fraction every frame
           logk: ks.every((k, i) => Math.abs(Math.log(k) / Math.log(4) - (lats[i] - 10) / 20) < 1e-6) }; });
T("reduced", () => { fresh6(); const mm = window.matchMedia; window.matchMedia = (q) => ({ matches: /reduce/.test(q), addEventListener() {}, addListener() {} });
  let rest = 0; const real = wlgPaint; wlgPaint = function (m) { if (!m) rest++; return real.apply(this, arguments); };
  try { wlgZoomBy(1.6, 342, 240, true); const a = [!!_wlg.tw, r6(_wlg.k), rest]; wlgZoomBtn(clickOn('[data-z="reset"]')); return a.concat([!!_wlg.tw, r6(_wlg.k)]); }
  finally { wlgPaint = real; window.matchMedia = mm; } });
// a Map/Globe switch mid tween or mid gesture lands it: the target k, no transform, no tween left
T("snap_switch", () => { fresh6(); wlgZoomBy(2, 100, 100, true); vgFrames(3, 16); setWlView("map"); const a = [r6(_wlg.k), !!_wlg.tw, _wlg.stack.style.transform]; setWlView("globe");
  fresh6(); wlgZoomBy(1.25, 100, 100, false); const t = _wlg.stack.style.transform; setWlView("map"); const b = [t !== "", r6(_wlg.k), _wlg.stack.style.transform, _wlg.gest.s]; setWlView("globe");
  return [a, b]; });
T("zoom_stops_spin", () => { fresh6(); _wlg.spin = true; wlgZoomBy(1.25, 342, 240, false); const a = _wlg.spin; _wlg.spin = true; wlgZoomBy(1.6, 342, 240, true); finishTween();
  const b = _wlg.spin; _wlg.spin = true; wlgFlyTo(wlgStartView()); finishTween(); return [a, b, _wlg.spin]; });
T("k_round_trip", () => { fresh6(); const out = [];
  for (const [a, b] of [[1.6, 1 / 1.6], [1.25, 0.8], [1.1618, 1 / 1.1618]]) { wlgZoomBy(a, 300, 200, false); wlgZoomBy(b, 300, 200, false); out.push([_wlg.k, host.classList.contains("wlgzoom")]); }
  wlgZoomBy(1.6, 342, 240, true); finishTween(); wlgZoomBy(1 / 1.6, 342, 240, true); finishTween(); out.push([_wlg.k, host.classList.contains("wlgzoom")]); return out; });
// B1 fixer pass 2: ＋'s tween eases out (cubic, 1 - (1 - t)^3) in log k: a quarter and half of the way through (130 and
// 260 of 520 ms), k is 1.6^(1 - 0.75^3) and 1.6^(1 - 0.5^3)
T("ease", () => { fresh6(); vgRunTimers(300); wlgZoomBy(1.6, 342, 240, true); vgFrames(1, 130); const a = _wlg.k; vgFrames(1, 130); const b = _wlg.k; finishTween();
  return [a, b, _wlg.k]; });
T("errors6", () => vgErrors.slice());
"""
DRV6_MID = r"""
wlgShow(); drainMicrotasks(); fresh();
const midOnce = () => { vgFailFetch("/geo/"); wlgZoomBy(1.25, 342, 240, false); const asked = _wlg.midAsked; drainMicrotasks(); const after = _wlg.midAsked;
  vgServeFiles({ "/geo/": GEO }); wlgZoomBy(1.25, 342, 240, false); drainMicrotasks(); wlgZoomBy(1.25, 342, 240, false); drainMicrotasks();
  wlgZoomBy(0.8, 342, 240, false); drainMicrotasks(); return geoAsks() + "|" + !!vgLayerNow("mid") + (asked && !after ? "" : "|asked " + asked + " " + after); };
T("mid_once", () => midOnce());
"""
DRV6_CHIP = r"""
wlgShow(); drainMicrotasks(); fresh();
T("mid_chip", () => { setContFilter("EU"); drainMicrotasks(); setContFilter(null); setContFilter("AS"); drainMicrotasks();
  return vgFetched.filter((u) => u.startsWith("/geo/world-50m")).length; });
"""
DRV6_K1 = r"""
wlgShow(); drainMicrotasks(); fresh();
T("mid_never_k1", () => { _wlg.spin = true; wlgPaint(true); wlgPaint(true); vgRunTimers(200); wlgZoomBy(0.8, 342, 240, false); wlgZoomBtn((() => {
  const btn = { dataset: { z: "out" }, getAttribute: () => "out" }; return { target: { closest: () => btn }, stopPropagation() {}, preventDefault() {} }; })());
  for (let i = 0; i < 50; i++) vgFrames(1, 16); de.removeAttribute("data-wlv"); setContFilter("EU"); drainMicrotasks(); de.setAttribute("data-wlv", "globe");
  return geoAsks(); });
"""
J6 = jsc_json("{" + PRE5 + LAYERS5 + HELP5 + DRV6 + "}", SUBS5, timeout=300)
results.append(ok("error" not in J6 and not [k for k, v in J6.items() if isinstance(v, dict) and "error" in v],
                  "B1: jsc ran every Task 6 case %s" % ({k: v for k, v in J6.items() if isinstance(v, dict) and "error" in v} or J6.get("error", ""))))
G6 = lambda k: J6.get(k) if J6.get(k) is not None else {}
za, zn = G6("zoom_about"), G6("zoom_about_n")
results.append(ok(isinstance(za, (int, float)) and za <= 0.5 and zn.get("n", 0) >= 3000 and zn.get("outs", 0) >= 1000 and zn.get("corners", 0) >= 50,
                  "vgZoomAbout keeps the place under the pointer under it: worst %s px over %s zooms (k 1 -> 8 by x1.25, back by x0.8 "
                  "where a centre exists, box corners k 8 -> 6.4) %s" % (za, zn.get("n"), zn)))
results.append(ok(G6("zoom_off_disc") == {"lon": 5, "lat": 6}, "a point off the disc zooms about the centre %s" % G6("zoom_off_disc")))
results.append(ok(zn.get("two", 0) >= 10 and zn.get("rootBad") == 0 and zn.get("otherHeld") == zn.get("two"),
                  "B1 fixer: where two north-up centres hold the place (%s zooms; each also holds it: %s), vgZoomAbout takes the "
                  "latitude nearer the view's (%s not) %s" % (zn.get("two"), zn.get("otherHeld"), zn.get("rootBad"), zn)))
wod = G6("wheel_off_disc_preview")
results.append(ok(wod == {"centre": [342, 240, 1.5625], "same": True, "k": 1.5625},
                  "B1 fixer: two wheel notches off the disc (20, 20): k x1.25 twice about the centre, the CSS preview too (the "
                  "disc's centre stays at 342, 240) %s" % wod))
results.append(ok(G6("zoom_out_limb") == {"lon": 0, "lat": 0}, "zooming out near the rim (no centre can hold it): the view's own centre, finite %s" % G6("zoom_out_limb")))
zs = G6("zoom_out_northup")
results.append(ok(zs == [True, False, {"lon": 0, "lat": 85}], "zooming out about a point on the new disc that no north-up centre can hold: the "
                  "view's own centre %s" % zs))
wf = G6("wheel_factor")
results.append(ok(isinstance(wf, list) and len(wf) == 6 and all(abs(a - b) <= 1e-9 for a, b in zip(wf, [1.25, 0.8, math.exp(0.05), 1.25, 0.8, 0.8])),
                  "vgWheelFactor: a mouse notch x1.25 / x0.8, a trackpad's small deltas smooth, lines x40 px, pages x800 px %s" % wf))
results.append(ok(G6("k_clamp") == [8, 1, True], "k never past 8 (from 7.9, twenty x1.25) or under 1 (x0.8 at 1: the centre unchanged) %s" % G6("k_clamp")))
fw = G6("fs_plain_wheel")
results.append(ok(fw == [{"prevented": True, "k": 1.25, "hint": False, "stopped": True}, {"prevented": False, "k": 1, "hint": True, "stopped": True},
                         {"prevented": True, "k": 1.25, "hint": False, "stopped": True}],
                  "the wheel: in full screen a plain notch zooms (prevented, no hint); on the page it scrolls (not prevented) and "
                  "shows the hint; ⌘/Ctrl zooms; never the flat map's %s" % fw))
cv6 = G6("cont_view")
cvd = dict(zip(["NA", "SA", "EU", "AS", "AF", "OC"], cv6 if isinstance(cv6, list) else []))
results.append(ok(len(cvd) == 6 and cvd["OC"]["lon"] == 145 and cvd["OC"]["lat"] == -17 and all(1 <= v["k"] <= 8 for v in cvd.values())
                  and cvd["EU"]["k"] > cvd["NA"]["k"],
                  "wlgContView: CONT_VIEW's middle (Oceania 145E -17), k in [1, 8], Europe closer than North America %s" % cv6))
results.append(ok(G6("home") == [1, True], "⌂ flies back to the start view: k 1, today's ⌂ centre %s" % G6("home")))
results.append(ok(G6("chip_off_home") == [True, 1], "a chip turned off flies to the same start view as ⌂ %s" % G6("chip_off_home")))
cf6 = G6("chip_flies")
results.append(ok(cf6 == {"mid": [True, True], "at": [True, True, False, "EU"], "off": [1, True, None, False]},
                  "a chip in Globe view flies the globe to its continent (k, centre; the spin stopped; the touch class at once), "
                  "and off again to the start view %s" % cf6))
results.append(ok(G6("decor_tween") == [0, 1], "a zoom-in tween builds no decoration while it runs, one at rest %s" % G6("decor_tween")))
dto = G6("decor_tween_out")
results.append(ok(isinstance(dto, list) and dto[:3] == [1, 0, 0] and abs(dto[3] - 2.5) < 1e-6,
                  "a zoom-out tween builds its end's decoration once, at its start, and nothing after %s" % dto))
results.append(ok(G6("btn_capture") == [{"k": 1.6, "stopped": True, "flatZoomTouched": False}, {"k": 1, "stopped": False}],
                  "＋ in Globe view: k x1.6 (tweened), stopped before attachMapZoom, the flat map's zoom untouched; Map view: left "
                  "to the flat map %s" % G6("btn_capture")))
bo = G6("btn_out_fs")
results.append(ok(bo == [1.6, True, False, 1.6], "－ x1/1.6 (stopped); ⛶ passes untouched %s" % bo))
results.append(ok(G6("safari_gesture") == [{"k": 1.25, "prevented": True}, {"k": 1, "prevented": False}],
                  "Safari's trackpad pinch zooms by its scale (prevented) without touch points; on a touch screen it is left alone "
                  "%s" % G6("safari_gesture")))
results.append(ok(G6("touch_class") == [True, False], "wlgTouchMode: .wlgzoom on the host while k > 1 %s" % G6("touch_class")))
results.append(ok(G6("touch_class_tween") == [True, True, True, False],
                  "... at once when a tween zooms in, kept while one zooms back out, off once it lands at k 1 %s" % G6("touch_class_tween")))
db = G6("dbl")
results.append(ok(db == ["undefined", "undefined", 0], "B1-1c: no double-click zoom on the globe: wlgDblClick, wlgDbl and the listener gone %s" % db))
mv = G6("map_view_passes")
results.append(ok(mv == {"touched": [False, False, False, False], "k": 1, "tw": False, "marks": True},
                  "Map view: the wheel, Safari's pinch, ＋ and a click pass to the flat map untouched (the click marks nothing from the globe) %s" % mv))
fl6 = G6("fly")
results.append(ok(fl6.get("far") is True and fl6.get("lat") is True and fl6.get("k") is True and fl6.get("logk") is True
                  and fl6.get("end") == [-170, 30, 4] and 25 <= fl6.get("frames", 0) <= 40,
                  "wlgFlyTo: the shortest way round (170 -> -170 over 180), latitude straight, k log-linear, eased over 520 ms %s" % fl6))
results.append(ok(G6("reduced") == [False, 1.6, 1, False, 1], "reduced motion: a tween jumps (one paint at rest) %s" % G6("reduced")))
results.append(ok(G6("snap_switch") == [[2, False, ""], [True, 1.25, "", 1]],
                  "a Map/Globe switch mid tween lands it on its target, mid gesture clears the transform %s" % G6("snap_switch")))
results.append(ok(G6("zoom_stops_spin") == [False, False, False], "any zoom (wheel, ＋, a flight) stops the spin for good %s" % G6("zoom_stops_spin")))
results.append(ok(G6("k_round_trip") == [[1, False]] * 4, "in and back out lands on k 1 exactly (a hair over is 1), the touch class off %s" % G6("k_round_trip")))
ea = G6("ease")
results.append(ok(isinstance(ea, list) and len(ea) == 3 and all(isinstance(x, (int, float)) for x in ea)
                  and abs(ea[0] - 1.6 ** (1 - 0.75 ** 3)) <= 1e-6 and abs(ea[1] - 1.6 ** (1 - 0.5 ** 3)) <= 1e-6 and abs(ea[2] - 1.6) <= 1e-9,
                  "pass 2: ＋'s tween eases out (cubic) in log k: k 1.6^(1 - 0.75^3) a quarter of the way, 1.6^(1 - 0.5^3) half "
                  "way, 1.6 at the end %s" % ea))
results.append(ok(G6("errors6") == [], "no timer or frame callback threw %s" % G6("errors6")))
J6m = jsc_json("{" + PRE5 + HELP5 + DRV6_MID + "}", SUBS5)
results.append(ok(J6m.get("mid_once") == "2|true",
                  "'mid' asked on a zoom-in: a failed request lets the next zoom-in retry, then never again %s" % J6m.get("mid_once", J6m.get("error"))))
J6c = jsc_json("{" + PRE5 + HELP5 + DRV6_CHIP + "}", SUBS5)
results.append(ok(J6c.get("mid_chip") == 1, "the first chip in Globe view asks for 'mid' once; later chips don't %s" % J6c.get("mid_chip", J6c.get("error"))))
J6k = jsc_json("{" + PRE5 + HELP5 + DRV6_K1 + "}", SUBS5)
results.append(ok(J6k.get("mid_never_k1") == 0, "the spin, zooming out at k 1, and a chip in Map view never ask for 'mid' %s" % J6k.get("mid_never_k1", J6k.get("error"))))
SG6 = APP[APP.find("// ---- small globes"):APP.find("// ---- end of small globes")]
sc6 = (re.search(r"^function setContFilter\(c\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok(re.search(r"^const VG_TWEEN_MS = 520;", SG6, re.M)
                  and re.search(r"^function vgZoomAbout\(view, X, Y, r2(, X2 = X, Y2 = Y)?\) \{", SG6, re.M) and re.search(r"^function vgWheelFactor\(deltaY, deltaMode\) \{", SG6, re.M)
                  and "wlgFlyTo(contFilter ? wlgContView(contFilter, " in sc6 and "wlgStartView())" in sc6 and "map._zoomTo(" in sc6,
                  "VG_TWEEN_MS 520 (B1-1c: no VG_DBL_*), vgZoomAbout and vgWheelFactor in the small-globes section; "
                  "setContFilter still moves the flat map and, in Globe view, flies the globe"))

# --- B1 Task 7: drag, touch, pinch and the idle spin ---------------------------------------------------------------
# Under the Task 5 prelude (684x480 box, dpr 2, both layers in unless a run says otherwise), pointer events driven
# straight into wlgDragStart / wlgDragMove / wlgDragEnd (the stub box sits at 0, 0: box px are client px):
#   * vgDragStep: 1 px turns the globe 1/r radians on each axis, north up (dragged right, the surface goes right;
#     dragged down, north comes into view), the latitude held within ±latMax, the longitude wrapped into [-180, 180);
#   * vgDirLock: undecided under 8 px, then mostly sideways "turn", else "page";
#   * Doug's Q1 on a phone at k 1 inline: a touch that starts up or down is the page's (the globe ignores the whole
#     gesture), one that starts sideways turns it and then follows the finger both ways; zoomed in (or in full
#     screen) a finger turns it any way after 8 px (B1-1c review: a tap that rolls a few px is a tap), the first
#     turn carrying the whole movement; a mouse any way after 3 px; one paint a frame; letting go moves nothing,
#     then one sharp paint;
#   * two fingers pinch about their midpoint (k by their spread, the place under the midpoint kept under it, the
#     midpoint's movement turning it), a spread asks for 'mid' once (B1-1c: no double-tap zoom, a tap marks); a drag
#     or pinch eats the click that follows;
#   * the idle spin: 6°/s at k 1, a frame only every 1000/30 ms; none after a drag, a chip or a pinch, at k 2, or
#     under reduced motion; paused offscreen, in a hidden tab and in Map view;
#   * a Map/Globe switch mid tween lands it: no transform left, k kept, the last paint sharp.
HELP7 = r"""
const r6 = (v) => Math.round(v * 1e6) / 1e6;
const finishTween = () => { for (let i = 0; i < 200 && _wlg.tw; i++) vgFrames(1, 16); };
// the box holds pointers as the DOM's would (pointer capture)
const capBox = (b) => { b.cap = {}; b.setPointerCapture = (id) => { b.cap[id] = 1; }; b.hasPointerCapture = (id) => !!b.cap[id];
  b.releasePointerCapture = (id) => { delete b.cap[id]; }; };
const fresh7 = () => { if (_wlg.drag || _wlg.ptrs.size) wlgDragEnd(null); fresh(); wlgTweenStop(); wlgSpinGo(); host.classList.remove("wlgzoom");
  de.setAttribute("data-wlv", "globe"); mapFs = null; navigator.maxTouchPoints = 5; Object.assign(_wlg, { touchUp: null, eatClick: 0, lock: null, vis: true });
  capBox(_wlg.box); wlgPaint(false); vgRunTimers(300); };
const pe = (type, id, x, y, extra) => Object.assign({ type: "pointermove", pointerId: id, pointerType: type, button: 0, buttons: 1, clientX: x, clientY: y,
  target: _wlg.cv, stopped: false, defaultPrevented: false, stopPropagation() { this.stopped = true; }, preventDefault() { this.defaultPrevented = true; } }, extra || {});
const down = (type, id, x, y, extra) => { const e = pe(type, id, x, y, Object.assign({ type: "pointerdown" }, extra || {})); wlgDragStart(e); return e; };
const move = (type, id, x, y, extra) => { const e = pe(type, id, x, y, extra); wlgDragMove(e); return e; };
const up = (type, id, x, y, cancel) => { const e = pe(type, id, x, y, { type: cancel ? "pointercancel" : "pointerup", buttons: 0 }); wlgDragEnd(e); return e; };
const turned = (c0) => ({ dLon: r6(tgWrap(_wlg.ctr.lon - c0.lon)), dLat: r6(_wlg.ctr.lat - c0.lat) });
// a one-finger touch at k pressed at (300, 200), moved by each [dx, dy] from there (a frame after each), lifted: how far it turned
const touchSeq = (k, moves) => { fresh7(); _wlg.k = k; wlgTouchMode(); wlgPaint(false); const c0 = { ..._wlg.ctr }, X = 300, Y = 200;
  down("touch", 5, X, Y); let p = [X, Y]; for (const [dx, dy] of moves) { p = [X + dx, Y + dy]; move("touch", 5, p[0], p[1]); vgFrames(1, 16); }
  up("touch", 5, p[0], p[1]); return turned(c0); };
const mouseSeq = (moves) => { fresh7(); const c0 = { ..._wlg.ctr }, X = 300, Y = 200;
  down("mouse", 1, X, Y); let p = [X, Y]; for (const [dx, dy] of moves) { p = [X + dx, Y + dy]; move("mouse", 1, p[0], p[1]); vgFrames(1, 16); }
  up("mouse", 1, p[0], p[1]); return turned(c0); };
// two fingers from `from` to `to` in n steps (one frame each), lifted: k, and how far the place first under their
// midpoint is drawn from the midpoint at the end
const midOf = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
const pinchSeq = (o, n = 10) => { const v0 = wlgView(BOX.w, BOX.h), m0 = midOf(o.from[0], o.from[1]), g0 = globeInverse(m0[0], m0[1], v0);
  down("touch", 1, o.from[0][0], o.from[0][1]); down("touch", 2, o.from[1][0], o.from[1][1]);
  for (let i = 1; i <= n; i++) { const t = i / n, at = (j) => [o.from[j][0] + (o.to[j][0] - o.from[j][0]) * t, o.from[j][1] + (o.to[j][1] - o.from[j][1]) * t];
    move("touch", 1, ...at(0)); move("touch", 2, ...at(1)); vgFrames(1, 16); }
  const during = { pinch: !!(_wlg.drag && _wlg.drag.pinch), transform: _wlg.stack.style.transform };
  up("touch", 1, o.to[0][0], o.to[0][1]); up("touch", 2, o.to[1][0], o.to[1][1]);
  const after = { drag: _wlg.drag, transform: _wlg.stack.style.transform, eat: _wlg.eatClick > 0 }; vgRunTimers(300);
  const m1 = midOf(o.to[0], o.to[1]), q = globeProject(g0[0], g0[1], wlgView(BOX.w, BOX.h));
  return { k: r6(_wlg.k), midDriftPx: q[2] ? r6(Math.hypot(q[0] - m1[0], q[1] - m1[1])) : 999, during, after }; };
const PINCH = { from: [[150, 150], [250, 150]], to: [[100, 150], [300, 150]] };
// the spin over ms of frames frameMs apart: its paints (moving ones) and how far it turned
const spinRun = (o) => { let paints = 0; const real = wlgPaint, lon0 = _wlg.ctr.lon;
  wlgPaint = function (m) { if (m) paints++; return real.apply(this, arguments); };
  try { wlgSpinGo(); vgFrames(Math.round(o.ms / o.frameMs), o.frameMs); } finally { wlgPaint = real; }
  return { paints, dLon: r6(tgWrap(_wlg.ctr.lon - lon0)) }; };
"""
DRV7 = r"""
T("drag_step", () => { const a = vgDragStep({ lon: 0, lat: 0 }, 20, 0, 150, 90), v = { lon: a.lon, lat: a.lat, r: 150, cx: 200, cy: 200 };
  return [a.lon, globeProject(0, 0, v)[0] - 200, vgDragStep({ lon: 0, lat: 0 }, 0, 20, 150, 90).lat, vgDragStep({ lon: 0, lat: 89 }, 0, 900, 150, 90).lat,
          vgDragStep({ lon: 0, lat: 50 }, 0, 900, 150, 60).lat, vgDragStep({ lon: 179, lat: 0 }, -300, 0, 150, 90).lon,
          vgDragStep({ lon: 0, lat: 60 }, 20, 0, 150, 90).lon, vgDragStep({ lon: 0, lat: 89 }, 20, 0, 150, 90).lon]; });
T("drag_step_edges", () => [vgDragStep({ lon: 10, lat: 20 }, 30, 40, 0, 90), vgDragStep({ lon: 0, lat: -89 }, 0, -900, 150, 90).lat,
  vgDragStep({ lon: -180, lat: 0 }, 0, 0, 150, 90).lon]);
T("dir_lock", () => [[5,3],[7,5],[3,8],[-8,-1],[6,6]].map(([x, y]) => vgDirLock(x, y)));
T("touch_k1_page", () => [touchSeq(1, [[0,4],[1,9],[1,40]]), touchSeq(1, [[9,1],[9,40],[30,80]])]);
T("touch_k1_lock", () => { const out = {}; touchSeq(1, [[0,4],[1,9]]); out.page = [_wlg.lock, _wlg.spin];
  fresh7(); _wlg.spin = true; wlgSpinGo(); const c0 = { ..._wlg.ctr }; down("touch", 5, 300, 200); move("touch", 5, 304, 201); out.under = [_wlg.lock, turned(c0)];
  move("touch", 5, 290, 202); out.turn = [_wlg.lock, _wlg.spin, turned(c0).dLon > 0]; move("touch", 5, 290, 260); out.follows = turned(c0).dLat > 0;
  up("touch", 5, 290, 260); return out; });
T("touch_zoomed", () => [touchSeq(2, [[0,4]]), touchSeq(2, [[0,7]]), touchSeq(2, [[0,9]]), touchSeq(2, [[0,9]]).dLat === touchSeq(2, [[0,5],[0,9]]).dLat]);
const fsSeq = (dy) => { fresh7(); mapFs = { host }; const c0 = { ..._wlg.ctr }; down("touch", 5, 300, 200); move("touch", 5, 300, 200 + dy); vgFrames(1, 16);
  up("touch", 5, 300, 200 + dy); mapFs = null; return turned(c0); };
T("touch_fs", () => [fsSeq(5), fsSeq(9)]);
T("mouse_any", () => mouseSeq([[0,5]]));
T("mouse_dead", () => mouseSeq([[2,1]]));
// a diagonal mouse drag: both axes move with each frame (by 1/r a px up and down, 1/(r cos lat) sideways: the place under
// the pointer keeps up with it), the drawn frames one per animation frame; letting go moves nothing, then one sharp paint
T("mouse_live", () => { fresh7(); _wlg.spin = true; const r = wlgView(BOX.w, BOX.h).r, c0 = { ..._wlg.ctr }, rows = [], log = [], real = wlgPaint;
  wlgPaint = function (m) { log.push(m ? "m" : "r"); return real.apply(this, arguments); };
  try { down("mouse", 1, 300, 200); for (let k = 1; k <= 5; k++) { move("mouse", 1, 300 - 12 * k, 200 - 8 * k); move("mouse", 1, 300 - 12 * k, 200 - 8 * k);
      vgFrames(1, 16); rows.push([r6(_wlg.ctr.lon), r6(_wlg.ctr.lat)]); }
    const before = { ..._wlg.ctr }, nMoving = log.filter((x) => x === "m").length; up("mouse", 1, 240, 160);
    let w = { ...c0 }; for (let k = 1; k <= 5; k++) w = { lon: w.lon + 12 / (r * Math.cos(w.lat * G_RAD)) / G_RAD, lat: w.lat - 8 / r / G_RAD };
    return { rows, want: [r6(tgWrap(w.lon)), r6(w.lat)], spin: _wlg.spin, nMoving,
             jump: r6(Math.abs(_wlg.ctr.lon - before.lon) + Math.abs(_wlg.ctr.lat - before.lat)), last: log.slice(nMoving), drag: _wlg.drag, lvl: _wlg.lvl }; }
  finally { wlgPaint = real; } });
// latitude clamps at ±90 on the Wander List, the way back live at once
T("clamp90", () => { fresh7(); _wlg.ctr = { lon: 10, lat: 80 }; down("mouse", 1, 300, 100); move("mouse", 1, 300, 400); const top = _wlg.ctr.lat;
  move("mouse", 1, 300, 399); const back = _wlg.ctr.lat; up("mouse", 1, 300, 399); return [top, back < 90]; });
T("drag_edges", () => { const out = {};
  // a right button never drags; a mouse released where the box never heard it: its next move (no buttons) ends the drag
  fresh7(); down("mouse", 8, 10, 10, { button: 2 }); out.right = [_wlg.drag, _wlg.ptrs.size];
  down("mouse", 11, 10, 10); move("mouse", 11, 40, 10, { buttons: 0 }); out.lost = [_wlg.drag, _wlg.ptrs.size];
  // a drag left without its pointer capture (the box put back in the map) gives way to the next press
  down("touch", 12, 10, 10); delete _wlg.box.cap[12]; down("touch", 13, 10, 10); out.stale = [_wlg.drag && _wlg.drag.id, [..._wlg.ptrs.keys()]];
  up("touch", 13, 10, 10);
  // a touch with a mouse drag on: not the globe's; a third finger: not the globe's
  down("mouse", 1, 300, 200); down("touch", 9, 50, 50); out.mixed = [_wlg.drag && _wlg.drag.id, _wlg.ptrs.size]; up("mouse", 1, 300, 200);
  down("touch", 1, 100, 100); down("touch", 2, 200, 100); down("touch", 3, 300, 100); out.third = [_wlg.ptrs.size, !!(_wlg.drag && _wlg.drag.pinch)];
  up("touch", 3, 300, 100); up("touch", 2, 200, 100); up("touch", 1, 100, 100);
  out.clean = [_wlg.drag, _wlg.ptrs.size];
  // a press takes over from a tween where it is
  wlgZoomBy(2, 342, 240, true); vgFrames(3, 16); const kMid = _wlg.k; down("mouse", 1, 300, 200); out.tween = [!!_wlg.tw, r6(_wlg.k) === r6(kMid), kMid > 1 && kMid < 2];
  up("mouse", 1, 300, 200); vgRunTimers(300);
  return out; });
T("pinch", () => { fresh7(); return pinchSeq(PINCH); });
T("pinch_pan", () => { fresh7(); _wlg.k = 2; wlgTouchMode(); wlgPaint(false); const c0 = { ..._wlg.ctr };
  const p = pinchSeq({ from: [[250, 200], [350, 200]], to: [[300, 260], [400, 260]] }); return { k: p.k, midDriftPx: p.midDriftPx, moved: turned(c0) }; });
T("pinch_clamp", () => { fresh7(); _wlg.k = 7; wlgTouchMode(); wlgPaint(false); const a = pinchSeq(PINCH).k; fresh7();
  const b = pinchSeq({ from: PINCH.to, to: PINCH.from }).k; return [a, b]; });
// one finger of a pinch lifted: the other goes on turning it (any way, no dead zone); its lift is no tap
T("pinch_then_drag", () => { fresh7(); const v0 = [...visited, "|", ...wishlist].join(); down("touch", 1, 150, 150); down("touch", 2, 250, 150); move("touch", 2, 300, 150); up("touch", 1, 150, 150);
  const a = [!!_wlg.drag, !!(_wlg.drag && _wlg.drag.pinch), _wlg.ptrs.size]; const c0 = { ..._wlg.ctr }; move("touch", 2, 300, 152); const t = turned(c0);
  up("touch", 2, 300, 152); vgRunTimers(400); return { a, dLat: t.dLat > 0, tap: [...visited, "|", ...wishlist].join() === v0, drag: _wlg.drag, size: _wlg.ptrs.size }; });
// the click after a drag or pinch is eaten (one, straight after it); after a tap it is not
T("eat_click", () => { const ck = (t) => ({ type: "click", target: t || _wlg.cv, stopped: false, defaultPrevented: false, stopPropagation() { this.stopped = true; }, preventDefault() { this.defaultPrevented = true; } });
  const inBox = () => { _wlg.box.contains = (t) => t === _wlg.cv || t === _wlg.box; };
  fresh7(); inBox(); down("mouse", 1, 300, 200); move("mouse", 1, 340, 200); up("mouse", 1, 340, 200); const a = ck(), b = ck(); wlgEatClick(a); wlgEatClick(b);
  fresh7(); inBox(); down("mouse", 1, 300, 200); up("mouse", 1, 300, 200); const c = ck(); wlgEatClick(c);
  fresh7(); inBox(); down("touch", 1, 150, 150); down("touch", 2, 250, 150); move("touch", 2, 300, 150); up("touch", 2, 300, 150); up("touch", 1, 150, 150);
  const d = ck(); wlgEatClick(d);
  fresh7(); inBox(); down("mouse", 1, 300, 200); move("mouse", 1, 340, 200); up("mouse", 1, 340, 200); vgRunTimers(1000); const e = ck(); wlgEatClick(e);
  // a drag let go off the box (a mouse's capture), then a click on a button or link elsewhere: never eaten
  fresh7(); inBox(); down("mouse", 1, 300, 200); move("mouse", 1, 340, 200); up("mouse", 1, 340, 200); const f = ck({ id: "elsewhere" }); wlgEatClick(f);
  return [[a.stopped, a.defaultPrevented], b.stopped, c.stopped, d.stopped, e.stopped, [f.stopped, f.defaultPrevented]]; });
T("spin", () => { const out = [], S = { ms: 2000, frameMs: 16 };
  fresh7(); _wlg.spin = true; out.push(spinRun(S));
  fresh7(); _wlg.spin = true; wlgSpinGo(); down("mouse", 1, 300, 200); move("mouse", 1, 330, 200); vgFrames(1, 16); up("mouse", 1, 330, 200); vgRunTimers(300); out.push(spinRun(S));
  fresh7(); _wlg.spin = true; wlgSpinGo(); setContFilter("EU"); finishTween(); vgRunTimers(300); out.push(spinRun(S)); setContFilter("EU"); finishTween(); vgRunTimers(300);
  fresh7(); _wlg.spin = true; wlgSpinGo(); pinchSeq(PINCH); out.push(spinRun(S));
  fresh7(); _wlg.spin = true; _wlg.k = 2; wlgPaint(false); out.push(spinRun(S));
  fresh7(); _wlg.spin = true; const mm = window.matchMedia; window.matchMedia = (q) => ({ matches: /reduce/.test(q), addEventListener() {}, addListener() {} });
  try { out.push(spinRun(S)); } finally { window.matchMedia = mm; }
  return out; });
// 60 Hz frames: one paint every other one (30 a second)
T("spin_60hz", () => { fresh7(); _wlg.spin = true; return spinRun({ ms: 2000, frameMs: 1000 / 60 }); });
// paused offscreen, in a hidden tab, in Map view and while pressed; it goes on after each (a tap keeps it)
T("spin_pause", () => { const out = {}, S = { ms: 500, frameMs: 16 };
  fresh7(); _wlg.spin = true; _wlg.vis = false; out.off = spinRun(S).paints; _wlg.vis = true; out.on = spinRun(S).paints > 0;
  Object.defineProperty(document, "hidden", { configurable: true, get: () => true }); out.hidden = spinRun(S).paints;
  Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
  de.removeAttribute("data-wlv"); out.mapView = spinRun(S).paints; de.setAttribute("data-wlv", "globe");
  down("touch", 5, 300, 200); out.pressed = spinRun(S).paints; up("touch", 5, 300, 200); out.afterTap = [_wlg.spin, spinRun(S).paints > 0];
  return out; });
T("switch_mid_tween", () => { fresh7(); const log = [], real = wlgPaint; wlgPaint = function (m) { log.push(m ? "moving" : "rest"); return real.apply(this, arguments); };
  try { wlgZoomBy(2, 100, 100, true); vgFrames(3, 16); setWlView("map"); setWlView("globe"); finishTween(); vgRunTimers(300); }
  finally { wlgPaint = real; }
  return [_wlg.stack.style.transform, r6(_wlg.k), log.length > 0 && log[log.length - 1] === "rest"]; });
// a box resize mid pinch (a phone turned): the gesture's transform goes, the globe sharp at the new size; the pinch goes on
T("resize_mid_pinch", () => { fresh7(); down("touch", 1, 150, 150); down("touch", 2, 250, 150); move("touch", 2, 280, 150); move("touch", 2, 300, 150);
  const t0 = _wlg.stack.style.transform;
  // (the ResizeObserver's callback, as wlgShow gives it)
  BOX.w = 480; BOX.h = 684; if (_wlg.tw || _wlg.gest.s !== 1) wlgSnap(); else wlgPaint(true); const a = [t0 !== "", _wlg.stack.style.transform, _wlg.cv.width, !!_wlg.drag];
  move("touch", 2, 320, 150); up("touch", 2, 320, 150); up("touch", 1, 150, 150); vgRunTimers(300); return a.concat([_wlg.stack.style.transform, !!_wlg.drag]); });
// B1 fixer (review B3): sideways the place under the pointer keeps up with it at any latitude: 20 px at 45N moves it
// 20 px (to 0.5); near a pole the rate is capped (cos lat at least 0.2)
T("drag_lat45", () => { const a = vgDragStep({ lon: 0, lat: 45 }, 20, 0, 150, 90), q = globeProject(0, 45, { lon: a.lon, lat: a.lat, r: 150, cx: 200, cy: 200 });
  return [r6(q[0] - 200), a.lat, r6(vgDragStep({ lon: 0, lat: 89.9 }, 20, 0, 150, 90).lon)]; });
// B1 fixer (review A2): a pinch whose fingers are off the disc (and stay off it) zooms about the centre, the preview with it
T("pinch_off_disc", () => { fresh7(); const c0 = { ..._wlg.ctr }; down("touch", 1, 10, 10); down("touch", 2, 40, 10); move("touch", 1, 5, 10); move("touch", 2, 45, 10);
  const tf = _wlg.stack.style.transform || "", m = /^translate\(([-\d.e]+)px, ([-\d.e]+)px\) scale\(([-\d.e]+)\)$/.exec(tf);
  const out = { centre: m ? [r6(+m[1] + +m[3] * 342), r6(+m[2] + +m[3] * 240), r6(+m[3])] : tf, k: r6(_wlg.k), turned: turned(c0) };
  up("touch", 2, 45, 10); up("touch", 1, 5, 10); vgRunTimers(300); return out; });
// B1 fixer (review B7): a finger the page took at 8 px (mostly down) that the browser still gives the globe past its own
// ~15 px slop, gone mostly sideways, turns it after all; one gone mostly down stays the page's
T("touch_late_turn", () => { const out = {}; fresh7(); _wlg.spin = true; wlgSpinGo(); let c0 = { ..._wlg.ctr };
  down("touch", 5, 300, 200); move("touch", 5, 301, 209); out.page = [_wlg.lock, turned(c0)];
  move("touch", 5, 314, 212); vgFrames(1, 16); out.turn = [_wlg.lock, _wlg.spin, turned(c0).dLon < 0]; up("touch", 5, 314, 212);
  fresh7(); c0 = { ..._wlg.ctr }; down("touch", 6, 300, 200); move("touch", 6, 301, 209); move("touch", 6, 315, 230); vgFrames(1, 16);
  out.down = [_wlg.lock, turned(c0)]; up("touch", 6, 315, 230); return out; });
// B1 fixer (review B5): paints that hold the main thread 40 ms (to the first task after their frame) space the spin's
// paints to 3 x that, at the same 6 degrees a second; cheap ones keep 30 a second
T("spin_costly", () => { const run = (cost) => { fresh7(); _wlg.spin = true; _wlg.spinCost = 0; let paints = 0; const real = wlgPaint, lon0 = _wlg.ctr.lon, t0 = vgClock.t;
    wlgPaint = function (m) { if (m) { paints++; vgClock.t += cost; } return real.apply(this, arguments); };
    try { wlgSpinGo(); while (vgClock.t - t0 < 2000) vgFrames(1, 16); } finally { wlgPaint = real; }
    return { paints, dLon: r6(tgWrap(_wlg.ctr.lon - lon0)), cost: r6(_wlg.spinCost), ms: r6(vgClock.t - t0) }; };
  return [run(40), run(5)]; });
// B1 fixer pass 2 (browser review): a finger whose first 8 px went sideways owns the gesture however it curves later:
// its touchmoves are prevented once it turned the globe (the page, pan-y, would otherwise judge the direction at its
// own 15 px slop and scroll too); so are a pinch's; a vertical start's are not, nor any that can't be cancelled (a
// scroll begun), nor any after the gesture; the listener is on the box, non-passive, once
T("touchmove_guard", () => { const out = {}, tm = (c = true) => vgFire(_wlg.box, "touchmove", { cancelable: c }).defaultPrevented;
  out.listener = vgListeners(_wlg.box, "touchmove").map((l) => [l.fn === wlgTouchMove, l.passive, l.capture]);
  fresh7(); let c0 = { ..._wlg.ctr }; down("touch", 5, 300, 200); move("touch", 5, 303, 200); out.before = tm();
  move("touch", 5, 309, 202); out.turned = [_wlg.lock, tm(), tm(false)]; move("touch", 5, 311, 212); move("touch", 5, 312, 280); vgFrames(1, 16);
  out.curve = [tm(), turned(c0).dLat > 0, turned(c0).dLon < 0]; up("touch", 5, 312, 280); out.after = tm();
  fresh7(); down("touch", 5, 300, 200); move("touch", 5, 301, 209); out.page = [_wlg.lock, tm()]; move("touch", 5, 302, 260); out.pageLater = tm(); up("touch", 5, 302, 260, true);
  fresh7(); down("touch", 1, 150, 150); down("touch", 2, 250, 150); move("touch", 1, 140, 150); move("touch", 2, 260, 150); vgFrames(1, 16);
  out.pinch = tm(); up("touch", 1, 140, 150); up("touch", 2, 260, 150);
  fresh7(); down("mouse", 1, 300, 200); move("mouse", 1, 320, 200); out.mouse = tm(); up("mouse", 1, 320, 200);
  return out; });
T("errors7", () => vgErrors.slice());
"""
DRV7_TW = r"""
wlgShow(); drainMicrotasks(); fresh7();
T("mid_tween", () => { vgHoldFetch("/geo/"); const log = [], real = wlgPaint, rests = () => log.filter((x) => x === "r").length;
  wlgPaint = function (m) { log.push(m ? "m" : "r"); return real.apply(this, arguments); };
  try { wlgZoomBy(2, 342, 240, true); vgFrames(5, 16); const asked = [_wlg.midAsked, !!vgLayerNow("mid")]; vgReleaseFetch("/geo/");
    const during = [!!vgLayerNow("mid"), !!_wlg.tw, rests()]; finishTween(); const landed = [rests(), _wlg.lvl]; vgRunTimers(300);
    return { asked, during, landed, after: [rests(), _wlg.lvl] }; } finally { wlgPaint = real; } });
"""
DRV7_MID = r"""
wlgShow(); drainMicrotasks(); fresh7();
T("pinch_mid", () => { _wlg.spin = true; wlgSpinGo(); pinchSeq(PINCH); drainMicrotasks(); return [vgFetched.filter((u) => u.startsWith("/geo/world-50m")).length, _wlg.spin]; });
"""
J7v = jsc_json("{" + PRE5 + LAYERS5 + HELP5 + HELP7 + DRV7 + "}", SUBS5, timeout=300)
results.append(ok("error" not in J7v and not [k for k, v in J7v.items() if isinstance(v, dict) and "error" in v],
                  "B1: jsc ran every Task 7 case %s" % ({k: v for k, v in J7v.items() if isinstance(v, dict) and "error" in v} or J7v.get("error", ""))))
GV = lambda k: J7v.get(k) if J7v.get(k) is not None else {}
ds = GV("drag_step")
results.append(ok(isinstance(ds, list) and len(ds) == 8 and all(abs(a - b) <= t for a, b, t in zip(ds, [-7.639, 20, 7.639, 90, 60, -66.41, -15.279, -38.197], [0.01, 0.5, 0.01, 0.01, 0.01, 0.01, 0.01, 0.01])),
                  "vgDragStep: 20 px right turns lon -7.639 (the surface right: lon 0 drawn 20 px right of centre), 20 px down "
                  "lat +7.639, the latitude held at latMax (90, 60), the longitude wrapped (179 + 114.59 -> -66.41); sideways "
                  "1/(r cos lat) (Appendix B 14): at 60N 20 px turn lon -15.279, at 89N capped at cos 0.2: -38.197 %s" % ds))
dse = GV("drag_step_edges")
results.append(ok(dse == [{"lon": 10, "lat": 20}, -90, -180], "vgDragStep: no radius turns nothing (no NaN); -90 held; -180 stays in [-180, 180) %s" % dse))
results.append(ok(GV("dir_lock") == [None, "turn", "page", "turn", "page"], "vgDirLock: undecided under 8 px, then sideways turn, else page %s" % GV("dir_lock")))
tk = GV("touch_k1_page")
results.append(ok(isinstance(tk, list) and len(tk) == 2 and tk[0] == {"dLon": 0, "dLat": 0} and tk[1].get("dLon", 0) != 0 and tk[1].get("dLat", 0) != 0,
                  "Doug's Q1 at k 1 inline: a touch that starts down is the page's (nothing turns, %s); one that starts sideways "
                  "turns it and then follows the finger both ways (%s)" % (tk[0] if tk else None, tk[1] if len(tk or []) > 1 else None)))
tl = GV("touch_k1_lock")
results.append(ok(tl.get("page") == ["page", False] and tl.get("under") == [None, {"dLon": 0, "dLat": 0}] and tl.get("turn") == ["turn", False, True]
                  and tl.get("follows") is True,
                  "... decided once at 8 px (undecided before it, nothing turned); sideways: the spin stopped, then down tilts it %s" % tl))
tz = GV("touch_zoomed")
results.append(ok(isinstance(tz, list) and len(tz) == 4 and tz[0] == tz[1] == {"dLon": 0, "dLat": 0} and tz[2].get("dLat", 0) > 0 and tz[2].get("dLon") == 0
                  and tz[3] is True,
                  "zoomed in (k 2) a finger turns it any way after 8 px (B1-1c review: a tap that rolls 4 or 7 px is a tap, "
                  "nothing turns); 9 px down tilts it, the first turn carrying the whole movement from the press %s" % tz))
tf = GV("touch_fs")
results.append(ok(isinstance(tf, list) and len(tf) == 2 and tf[0] == {"dLon": 0, "dLat": 0} and tf[1].get("dLat", 0) > 0,
                  "in full screen too (k 1): 5 px down turns nothing, 9 px tilts it %s" % tf))
ma = GV("mouse_any")
results.append(ok(isinstance(ma, dict) and ma.get("dLat", 0) > 0 and ma.get("dLon") == 0 and GV("mouse_dead") == {"dLon": 0, "dLat": 0},
                  "a mouse turns it any way after the 3 px dead zone (5 px down %s; 2,1 px nothing %s)" % (ma, GV("mouse_dead"))))
ml = GV("mouse_live")
mrows = ml.get("rows") or []
results.append(ok(len(mrows) == 5 and all(mrows[i][0] > mrows[i - 1][0] and mrows[i][1] < mrows[i - 1][1] for i in range(1, 5))
                  and mrows[-1] == ml.get("want") and ml.get("nMoving") == 5 and ml.get("jump") == 0 and ml.get("last") == ["r"]
                  and ml.get("drag") is None and ml.get("spin") is False,
                  "a diagonal mouse drag left and up: both axes live frame by frame (1/r a px up, 1/(r cos lat) sideways: %s = %s), one moving paint a frame "
                  "(%s for 10 moves), letting go moves nothing, then one sharp paint %s; the spin stopped"
                  % (mrows[-1] if mrows else None, ml.get("want"), ml.get("nMoving"), ml.get("last"))))
results.append(ok(GV("clamp90") == [90, True], "the Wander List's latitude stops at 90, and the way back is live at once %s" % GV("clamp90")))
de7 = GV("drag_edges")
results.append(ok(de7.get("right") == [None, 0] and de7.get("lost") == [None, 0] and de7.get("stale") == [13, [13]]
                  and de7.get("mixed") == [1, 1] and de7.get("third") == [2, True] and de7.get("clean") == [None, 0]
                  and de7.get("tween") == [False, True, True],
                  "a right button never drags; a mouse released unseen ends it; a drag without its capture gives way; a touch "
                  "beside a mouse drag and a third finger are not the globe's; a press takes over a tween where it is %s" % de7))
pn = GV("pinch")
results.append(ok(isinstance(pn, dict) and abs(pn.get("k", 0) - 2) <= 0.02 and pn.get("midDriftPx", 99) <= 1
                  and (pn.get("during") or {}).get("pinch") is True and (pn.get("after") or {}).get("drag") is None
                  and (pn.get("after") or {}).get("transform") == "" and (pn.get("after") or {}).get("eat") is True,
                  "two fingers spread 100 -> 200 px: k %s (2), the place under their midpoint %s px from it; lifted: drawn sharp, "
                  "no transform left, the next click eaten %s" % (pn.get("k"), pn.get("midDriftPx"), pn)))
pp = GV("pinch_pan")
results.append(ok(isinstance(pp, dict) and abs(pp.get("k", 0) - 2) <= 1e-6 and pp.get("midDriftPx", 99) <= 1
                  and (pp.get("moved") or {}).get("dLon", 0) < 0 and (pp.get("moved") or {}).get("dLat", 0) > 0,
                  "two fingers moved together (k 2): the midpoint's movement turns it, the place under it kept under it (%s px) %s"
                  % (pp.get("midDriftPx"), pp)))
results.append(ok(GV("pinch_clamp") == [8, 1], "a pinch never zooms past 8 or under 1 %s" % GV("pinch_clamp")))
ptd = GV("pinch_then_drag")
results.append(ok(ptd.get("a") == [True, False, 1] and ptd.get("dLat") is True and ptd.get("tap") is True and ptd.get("drag") is None and ptd.get("size") == 0,
                  "one finger of a pinch lifted: the other goes on turning it at once, any way; its lift is no tap (nothing marked) %s" % ptd))
results.append(ok(GV("eat_click") == [[True, True], False, False, True, False, [False, False]],
                  "the click straight after a drag or a pinch is eaten (one only, on the box); after a tap, long after, or on "
                  "something outside the box, it is not %s" % GV("eat_click")))
sp7 = GV("spin")
results.append(ok(isinstance(sp7, list) and len(sp7) == 6 and sp7[0].get("paints", 99) <= 61 and sp7[0].get("paints", 0) >= 30
                  and abs(sp7[0].get("dLon", 0) + 12) <= 0.6 and all(x == {"paints": 0, "dLon": 0} for x in sp7[1:]),
                  "idle spin: %s paints in 2 s (<= 61: 30 a second), %s° (-12 ± 5%%); none after a drag, a chip or a pinch, at "
                  "k 2, or under reduced motion %s" % ((sp7 or [{}])[0].get("paints"), (sp7 or [{}])[0].get("dLon"), sp7)))
s60 = GV("spin_60hz")
results.append(ok(isinstance(s60, dict) and 58 <= s60.get("paints", 0) <= 61 and abs(s60.get("dLon", 0) + 12) <= 0.6,
                  "at 60 Hz it paints every other frame (%s in 2 s), %s° (smooth: no mask steps)" % (s60.get("paints"), s60.get("dLon"))))
spp = GV("spin_pause")
results.append(ok(spp == {"off": 0, "on": True, "hidden": 0, "mapView": 0, "pressed": 0, "afterTap": [True, True]},
                  "the spin pauses offscreen, in a hidden tab, in Map view and while pressed; a tap keeps it %s" % spp))
results.append(ok(GV("switch_mid_tween") == ["", 2, True], "a Map/Globe switch mid tween lands it (k 2), no transform left, sharp %s" % GV("switch_mid_tween")))
rmp = GV("resize_mid_pinch")
results.append(ok(rmp == [True, "", 960, True, "", False],
                  "a resize mid pinch: the gesture's transform goes, sharp at the new size (960 px wide at 2x), the pinch goes "
                  "on and ends clean %s" % rmp))
results.append(ok(GV("errors7") == [], "no timer or frame callback threw %s" % GV("errors7")))
tg = GV("touchmove_guard")
results.append(ok(tg == {"listener": [[True, False, False]], "before": False, "turned": ["turn", True, False], "curve": [True, True, True],
                         "after": False, "page": ["page", False], "pageLater": False, "pinch": True, "mouse": False},
                  "pass 2 (browser review): a finger that started sideways keeps the gesture as it curves down (its touchmoves "
                  "prevented once it turned the globe: the page never scrolls it too; the globe follows both ways); a pinch's "
                  "too; never a vertical start's, an uncancellable one's, a mouse's or after the gesture; the box's touchmove "
                  "listener is non-passive %s" % tg))
dl45 = GV("drag_lat45")
results.append(ok(isinstance(dl45, list) and len(dl45) == 3 and abs(dl45[0] - 20) <= 0.5 and dl45[1] == 45
                  and abs(dl45[2] + 20 / (150 * 0.2) * 180 / math.pi) <= 1e-5,
                  "B1 fixer: a sideways drag at 45N keeps the place under the pointer (20 px moves it %s px); near the pole "
                  "the rate is capped at cos 0.2 (%s deg for 20 px at 89.9N) %s" % (dl45[0] if dl45 else None, dl45[2] if dl45 else None, dl45)))
pod = GV("pinch_off_disc")
results.append(ok(isinstance(pod, dict) and isinstance(pod.get("centre"), list) and abs(pod["centre"][0] - (342 + 2.5 * (40 / 35) * (1 - 35 / 30))) <= 1e-3
                  and pod["centre"][1] == 240 and abs(pod.get("k", 0) - 40 / 30) <= 1e-6,
                  "B1 fixer: a pinch off the disc (fingers 30 -> 40 px apart about (25, 10)) zooms about the centre: the preview "
                  "keeps the disc where it is but for the midpoint's own moves (-2.5 then +2.5 px), each scaled by the frames "
                  "after it (B1-1b: the pinch's first frame only scales too, so both moves compose) %s" % pod))
tlt = GV("touch_late_turn")
results.append(ok(tlt == {"page": ["page", {"dLon": 0, "dLat": 0}], "turn": ["turn", False, True], "down": ["page", {"dLon": 0, "dLat": 0}]},
                  "B1 fixer: a finger the page took at 8 px that the globe still hears past 16 px, mostly sideways, turns it "
                  "(the spin stopped); one gone mostly down stays the page's %s" % tlt))
spc = GV("spin_costly")
sc40, sc5 = (spc if isinstance(spc, list) and len(spc) == 2 else [{}, {}])
results.append(ok(abs(sc40.get("cost", 0) - 40) <= 1 and 13 <= sc40.get("paints", 0) <= 18 and sc40.get("paints", 99) * 40 <= sc40.get("ms", 0) * 0.36
                  and abs(sc40.get("dLon", 0) / sc40.get("ms", 1) * 1000 + 6) <= 0.4
                  and sc5.get("cost") == 5 and 50 <= sc5.get("paints", 0) <= 62,
                  "B1 fixer: paints holding the main thread 40 ms: the spin learns it (%s ms) and paints every ~3 x 40 ms (%s in "
                  "%s ms: at most about a third of the time) at 6 deg a second (%s deg); 5 ms paints keep the 30 fps cap (%s: every "
                  "other 16 ms frame, each paint's frame 5 ms late) %s"
                  % (sc40.get("cost"), sc40.get("paints"), sc40.get("ms"), sc40.get("dLon"), sc5.get("paints"), spc)))
J7t = jsc_json("{" + PRE5 + HELP5 + HELP7 + DRV7_TW + "}", SUBS5)
mtw = J7t.get("mid_tween")
results.append(ok(isinstance(mtw, dict) and mtw.get("asked") == [True, False] and mtw.get("during") == [True, True, 0]
                  and (mtw.get("landed") or [None])[0] == 0 and mtw.get("after") == [1, "mid"],
                  "B1 fixer (review B2): 'mid' landing mid tween paints nothing sharp (the tween's own frames go on, to the "
                  "end); its rest redraw draws 'mid' %s" % (mtw or J7t.get("error"))))
J7m = jsc_json("{" + PRE5 + HELP5 + HELP7 + DRV7_MID + "}", SUBS5)
results.append(ok(J7m.get("pinch_mid") == [1, False], "a pinch that spreads asks for 'mid' once and stops the spin for good %s" % J7m.get("pinch_mid", J7m.get("error"))))
results.append(ok(bvs.count('addEventListener("click", wlgEatClick, true)') == 1
                  and bvs.index('addEventListener("click", wlgEatClick, true)') < bvs.index('addEventListener("click", wlgZoomBtn, true)'),
                  "buildVisited: the click after a drag or pinch is eaten by a capture-phase listener added once, before the zoom buttons'"))
wa7 = (re.search(r"^function wlgAttach\(host, focusBtn\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok("_wlg.ptrs" in wa7 and "setPointerCapture(" in wa7, "wlgAttach gives the box back every pointer of a gesture in progress"))

# --- B1-1c: tap a country on the globe to mark it (1: the hit test) -------------------------
# What it holds the code to (plan ROUND B1-1c, 2-3; Appendix B 22):
#   * wlgHit(X, Y) (box px) reads the frame on screen back to [lon, lat]: lastView, under any zoom gesture's
#     CSS transform (gest: screen = canvas x s + t), through globeInverse; off the disc, nothing;
#   * the drawn layer's unit there (vgUnitAt: d3's spherical geoContains, the smallest polygon holding it; a lake
#     is its country's, as on the flat map, which has no lakes), mapped to the flat map's code (wlgFlatCode): the
#     UK's four nations GB, France's folded overseas regions FR, any world.geojson code (not -99) or BQ itself,
#     anything else (X-KAS, X-CYN, X-SOL, -99, AS, CC, ...: places the flat map never marks) nothing;
#   * real geometry: England, Scotland, Wales, Northern Ireland -> GB at k 1 ('lo') and k 4 ('mid'); French Guiana
#     -> FR; Western Sahara EH, Morocco MA (and the Saharan coast strip world.geojson gives Morocco, MA on both);
#     Antarctica AQ; the Siachen point (X-KAS's centre) the flat map's PK on 'lo' and nothing on 'mid'; the
#     Atlantic nothing; where the coasts disagree the drawn one wins: Cardigan Bay GB on 'lo', sea on 'mid' at
#     k 8; Mallorca and Skye nothing on 'lo' (110m has neither), ES and GB on 'mid'; San Marino SM (inside Italy
#     on 'lo': the smaller polygon wins, as the flat map's later path does); Svalbard SJ; Lesotho LS;
#   * the parity sweep: the deepest point of each flat-map feature's largest polygon (a 16 x 16 grid, geoContains-
#     verified, farthest from its edges) hits what the flat map's topmost path there marks, at k 1 on 'lo' (every
#     one) and at k 4 on 'mid' (every miss listed and justified: MID_OK);
#   * tiny marked places (vgTinyDots, the dots vgPaintTiny draws, read back from the canvas): a tap on a dot's
#     drawn radius (+ half its 1.2 px edge) is that place, the last drawn on top (a Been over a Want); else the
#     land under it; else the nearest dot within its radius + 6 screen px (the gesture's scale counted); an
#     unmarked tiny place has no dot, so the sea beside it marks nothing;
#   * the hit test is quick under jsc at 1x: median <= 0.25 ms, max <= 1.5 ms over 200 taps (the browser gate is 2 ms
#     at 4x CPU, vglobe_perf hit).
HELP1C = r"""
// the frame drawn at k with [lon, lat] off-centre (the view's centre 6/k degrees east and 4/k north of it): what
// a tap there hits, and the level drawn
const hitLL = (p, k) => { fresh7(); _wlg.spin = false; wlgSpinGo(); _wlg.k = k;
  _wlg.ctr = { lon: tgWrap(p[0] + 6 / k), lat: Math.max(-89, Math.min(89, p[1] + 4 / k)) }; wlgPaint(false);
  const q = globeProject(p[0], p[1], _wlg.lastView); return [q[2] ? wlgHit(q[0], q[1]) : "hidden", _wlg.lvl]; };
// the dots drawn on the map canvas, in drawing order: {x, y, rad} in CSS px and their colour
const drawnDots = () => { const ops = _wlg.cv.ops, out = [];
  ops.forEach((op, i) => { const r = ops.refs && ops.refs[i]; if (op !== "fill()" || !r || !r.path || r.path.geo || r.path.cmds.length !== 1) return;
    const a = r.path.cmds[0]; if (a[0] === "arc" && a[3] <= 4) out.push({ x: a[1], y: a[2], rad: a[3], c: r.st.fillStyle }); });
  return out; };
// the deepest point of a polygon: a 16 x 16 grid over its outer ring's box, the contained point farthest from
// its edges (longitude scaled by cos lat)
const deepIn = (poly) => { let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const p of poly[0]) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); y0 = Math.min(y0, p[1]); y1 = Math.max(y1, p[1]); }
  const P = { type: "Polygon", coordinates: poly }, N = 16; let best = null, bd = -1;
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
    const p = [x0 + (x1 - x0) * (i + 0.5) / N, y0 + (y1 - y0) * (j + 0.5) / N];
    if (!d3g.geoContains(P, p)) continue;
    const c = Math.cos(p[1] * Math.PI / 180); let d = Infinity;
    for (const ring of poly) for (let k = 0; k + 1 < ring.length; k++) {
      const ax = (ring[k][0] - p[0]) * c, ay = ring[k][1] - p[1], bx = (ring[k + 1][0] - p[0]) * c, by = ring[k + 1][1] - p[1];
      const dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy, t = L2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / L2)) : 0;
      d = Math.min(d, Math.hypot(ax + t * dx, ay + t * dy)); }
    if (d > bd) { bd = d; best = p; } }
  return best ? [best, bd] : null; };
// the polygon with the largest area (shoelace, longitude scaled by cos of its mean latitude)
const biggest = (g) => { let best = null, ba = -1;
  for (const poly of (g.type === "MultiPolygon" ? g.coordinates : [g.coordinates])) { const r = poly[0], n = r.length - 1; let a = 0, my = 0;
    for (let i = 0; i < n; i++) { a += r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1]; my += r[i][1]; }
    a = Math.abs(a / 2) * Math.cos(my / Math.max(1, n) * Math.PI / 180); if (a > ba) { ba = a; best = poly; } }
  return best; };
// the flat map's mark at [lon, lat]: its topmost path there (the last world.geojson feature holding it); -99 none
const flatAt = (p) => { let code = null; for (const f of worldGeo.features) if (f.geometry && d3g.geoContains(f, p)) code = f.properties.iso;
  return code === "-99" ? null : code; };
// a tap at [lon, lat] on the frame wlgPaint leaves at k on level lvl, set as it sets it (the view's centre off the point)
const frameHit = (p, k, lvl) => { _wlg.k = k; _wlg.ctr = { lon: tgWrap(p[0] + 6 / k), lat: Math.max(-89, Math.min(89, p[1] + 4 / k)) };
  _wlg.lastView = wlgView(BOX.w, BOX.h); _wlg.lvl = lvl; _wlg.gest = { s: 1, tx: 0, ty: 0 };
  const q = globeProject(p[0], p[1], _wlg.lastView); return q[2] ? wlgHit(q[0], q[1]) : "hidden"; };
"""
DRV1C = r"""
wlgShow(); drainMicrotasks(); fresh7();
const NAMED = { england: [-1.5, 52.5], scotland: [-4, 57], wales: [-3.7, 52.3], nireland: [-6.7, 54.6], fguiana: [-53, 4],
  wsahara: [-12.5, 23.8], wsahara2: [-10, 26.4], morocco: [-6, 32], saharacoast: [-15.5, 22.5], antarctica: [0, -80],
  atlantic: [-30, 40], sanmarino: [12.46, 43.94], svalbard: [16, 78.5], lesotho: [28.2, -29.6] };
T("named", () => { const o = {}; for (const n in NAMED) o[n] = [hitLL(NAMED[n], 1), hitLL(NAMED[n], 4)]; return o; });
T("kashmir", () => { const c = L.mid.units.get("X-KAS").c; return { inKas: d3g.geoContains(L.mid.units.get("X-KAS").geo, c), flat: flatAt(c), lo: hitLL(c, 1), mid: hitLL(c, 4) }; });
T("coast_k8", () => ({ cardigan: [hitLL([-4.4, 52.5], 1), hitLL([-4.4, 52.5], 8)], mallorca: [hitLL([2.95, 39.6], 1), hitLL([2.95, 39.6], 8)],
  skye: [hitLL([-6.2, 57.3], 1), hitLL([-6.2, 57.3], 8)],
  precond: [flatAt([-4.4, 52.5]), !!vgUnitAt(L.mid, [-4.4, 52.5]), flatAt([2.95, 39.6]), flatAt([-6.2, 57.3])] }));
// a lake drawn on 'mid' (Lake Superior, Lake Victoria): the country under it, as the flat map marks there
T("lakes", () => [[-87.5, 47.6], [33.3, -1.2]].map((p) => [flatAt(p), d3g.geoContains(L.mid.lakes, p), hitLL(p, 1)[0], hitLL(p, 4)[0]]));
T("off_disc", () => { fresh7(); _wlg.k = 1; wlgPaint(false); const v = _wlg.lastView; return [wlgHit(v.cx + v.r + 2, v.cy), wlgHit(2, 2)]; });
T("flat_code", () => ["GB-ENG", "GB-SCT", "GB-WLS", "GB-NIR", "GF", "GP", "MQ", "RE", "YT", "FR", "BQ", "EH", "SJ", "XK", "AQ",
  "X-KAS", "X-CYN", "X-SOL", "-99", "AS", "CC", "CX", "HM", "IO", "TK", "PM", "WF", "BL", "MF", "NOT_SITE", "", null].map((c) => wlgFlatCode(c)));
// a zoom gesture's CSS transform: Mallorca drawn at k 8, then scaled 1.25 about the box's far corner (only scaled, no
// re-projection): a tap where it now shows is Spain; a tap at its unscaled place is the sea
T("gesture", () => { const p = [2.95, 39.6]; fresh7(); _wlg.spin = false; _wlg.k = 8; _wlg.ctr = { lon: p[0], lat: p[1] }; wlgPaint(false);
  const q = globeProject(p[0], p[1], _wlg.lastView), n0 = _wlg.lastProj; wlgGestureFrame(1.25, BOX.w, BOX.h); const g = _wlg.gest;
  return [_wlg.lastProj === n0, g.s, wlgHit(q[0] * g.s + g.tx, q[1] * g.s + g.ty), wlgHit(q[0], q[1])]; });
// Malta marked (a dot at k 2: 2 big r < 4), the box centred 1 degree east of it
const maltaFrame = (k, been) => { fresh7(); _wlg.spin = false; visited = new Set(been ? ["MT"] : []); wishlist = new Set(); _wlg.marks = wlgMarks();
  _wlg.k = k; _wlg.ctr = { lon: 15.4, lat: 35.9 }; wlgPaint(false); };
T("tiny_malta", () => { maltaFrame(2, true); const v = _wlg.lastView, d = drawnDots(), u = vgLayerNow(_wlg.lvl).units.get("MT");
  const m = d[0], east = (px) => wlgHit(m.x + px, m.y), out = { dots: d.length, lvl: _wlg.lvl, big: 2 * u.big * v.r < 4, rad: m && m.rad };
  const at = globeProject(u.c[0], u.c[1], v); out.drawnAtC = !!m && Math.hypot(m.x - at[0], m.y - at[1]) < 1e-6;
  out.centre = wlgHit(m.x, m.y); out.edge = east(m.rad + 0.5); out.slop = [east(m.rad + 5.9), east(m.rad + 6.2), east(-(m.rad + 5.9))];
  const sic = globeProject(14.4, 37.2, v); out.sicily = [Math.hypot(sic[0] - m.x, sic[1] - m.y) < m.rad + 6, flatAt([14.4, 37.2]), wlgHit(sic[0], sic[1])];
  // the same, under a zoom gesture's scale 2 about the box's centre: its radius and the 6 px slop on screen
  const s = 2, tx = (1 - s) * v.cx, ty = (1 - s) * v.cy; _wlg.gest = { s, tx, ty }; const sx = m.x * s + tx, sy = m.y * s + ty;
  out.scaled = [wlgHit(sx + s * m.rad + 5.8, sy), wlgHit(sx + s * m.rad + 6.3, sy)]; _wlg.gest = { s: 1, tx: 0, ty: 0 };
  maltaFrame(2, false); out.unmarked = [drawnDots().length, wlgHit(m.x + m.rad + 3, m.y)];
  maltaFrame(8, true); out.k8 = [drawnDots().length, hitLL(u.c, 8)[0]];
  visited = new Set(["FR", "DE", "JP"]); _wlg.marks = wlgMarks(); return out; });
// two overlapping dots (Grenada and St Vincent at k 1): the one drawn last (a Been over a Want) takes their overlap
const caribFrame = (been, want) => { fresh7(); _wlg.spin = false; visited = new Set(been); wishlist = new Set(want); _wlg.marks = wlgMarks();
  _wlg.k = 1; _wlg.ctr = { lon: -61.5, lat: 13 }; wlgPaint(false); };
T("tiny_overlap", () => { const out = {};
  for (const [name, been, want] of [["vcBeen", ["VC"], ["GD"]], ["gdBeen", ["GD"], ["VC"]]]) {
    caribFrame(been, want); const d = drawnDots(), [a, b] = d, mid = [(a.x + b.x) / 2, (a.y + b.y) / 2];
    const far = (p, q) => { const n = Math.hypot(p.x - q.x, p.y - q.y); return [p.x + (p.x - q.x) / n * 3, p.y + (p.y - q.y) / n * 3]; };
    out[name] = { n: d.length, apart: Math.round(Math.hypot(a.x - b.x, a.y - b.y) * 100) / 100, last: d[1].c, mid: wlgHit(mid[0], mid[1]),
      farA: wlgHit(...far(a, b)), farB: wlgHit(...far(b, a)) }; }
  visited = new Set(["FR", "DE", "JP"]); wishlist = new Set(["PE"]); _wlg.marks = wlgMarks(); return out; });
// Caribbean Netherlands (BQ: no shape on the flat map, a dot there once marked) marked: its 'mid' dot is BQ
T("tiny_bq", () => { fresh7(); _wlg.spin = false; visited = new Set(["BQ"]); wishlist = new Set(); _wlg.marks = wlgMarks(); _wlg.k = 2;
  const c = L.mid.units.get("BQ").c; _wlg.ctr = { lon: c[0] + 1, lat: c[1] }; wlgPaint(false); const d = drawnDots();
  const r = [d.length, _wlg.lvl, d.length ? wlgHit(d[0].x, d[0].y) : null]; visited = new Set(["FR", "DE", "JP"]); _wlg.marks = wlgMarks(); return r; });
// the parity sweep (frames set as wlgPaint sets them; no marks, so no dots)
T("sweep", () => { _wlg.marks = new Map(); const out = { n: 0, none: [], lo: [], mid: [] };
  for (const f of worldGeo.features) { const code = f.properties.iso; if (code === "-99" || !f.geometry) continue;
    const dp = deepIn(biggest(f.geometry)); if (!dp) { out.none.push(code); continue; }
    const p = dp[0], want = flatAt(p); out.n++;
    const lo = frameHit(p, 1, "lo"), mid = frameHit(p, 4, "mid");
    if (lo !== want) out.lo.push([code, want, lo, p.map((x) => +x.toFixed(3))]);
    if (mid !== want) { const u = vgUnitAt(L.mid, p); out.mid.push([code, want, mid, u ? u.code : null, p.map((x) => +x.toFixed(3)), +dp[1].toFixed(3)]); } }
  _wlg.marks = wlgMarks(); return out; });
// ... and the other way: the deepest point of each 'mid' unit's largest polygon hits its country as the flat map
// has it (the four nations GB, France's folded regions FR, a flat-map code itself), or nothing for land the flat
// map never marks (X-*, and places it has no shape for)
T("sweep_mid", () => { _wlg.marks = new Map(); const flat = new Set(worldGeo.features.map((f) => f.properties.iso).concat("BQ")), out = { n: 0, none: [], miss: [] };
  const as = (c) => (/^GB-/.test(c) ? "GB" : ["GF", "GP", "MQ", "RE", "YT"].includes(c) ? "FR" : c !== "-99" && flat.has(c) ? c : null);
  for (const u of L.mid.units.values()) { const dp = deepIn(biggest(u.geo.geometry)); if (!dp) { out.none.push(u.code); continue; }
    out.n++; const got = frameHit(dp[0], 4, "mid"); if (got !== as(u.code)) out.miss.push([u.code, as(u.code), got, dp[0].map((x) => +x.toFixed(3))]); }
  _wlg.marks = wlgMarks(); return out; });
// (review pass 2) a coarse guard beside the sweep, against the flat map as it is drawn: an equirectangular SVG, so
// its edges are straight in lon/lat (planar nonzero winding over each feature's rings, the last feature on top, -99
// none, only between its 83 and -56 degree edges), not d3's great circles. A 2 degree grid off whole degrees: what
// 'lo' at k 1 and 'mid' at k 4 hit there, each disagreement with its distance from the nearest flat edge (degrees,
// longitude scaled by cos lat): 'lo''s are great circle against straight line, 'mid''s country swaps 50m against
// 110m borders; land against sea on 'mid' is the drawn coast winning (counted)
T("grid", () => { _wlg.marks = new Map(); const hasSubs = worldGeo.features.some((f) => f.properties.sub);
  const F = worldGeo.features.filter((f) => f.geometry && !(f.properties.iso === "GB" && !f.properties.sub && hasSubs)).map((f) => {
    const g = f.geometry, rings = [], b = [Infinity, Infinity, -Infinity, -Infinity];
    for (const poly of (g.type === "MultiPolygon" ? g.coordinates : [g.coordinates])) for (const r of poly) if (r.length >= 3) { rings.push(r);
      for (const p of r) { b[0] = Math.min(b[0], p[0]); b[1] = Math.min(b[1], p[1]); b[2] = Math.max(b[2], p[0]); b[3] = Math.max(b[3], p[1]); } }
    return { iso: f.properties.iso, rings, b }; });
  const wind = (rings, x, y) => { let w = 0;
    for (const r of rings) for (let i = 0, n = r.length; i < n; i++) { const a = r[i], b = r[(i + 1) % n], c = (b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1]);
      if (a[1] <= y) { if (b[1] > y && c > 0) w++; } else if (b[1] <= y && c < 0) w--; }
    return w; };
  const flat = (p) => { let code = null; for (const f of F) if (p[0] >= f.b[0] && p[0] <= f.b[2] && p[1] >= f.b[1] && p[1] <= f.b[3] && wind(f.rings, p[0], p[1])) code = f.iso;
    return code === "-99" ? null : code; };
  const edge = (p) => { const c = Math.cos(p[1] * Math.PI / 180); let d = Infinity;
    for (const f of F) { if (p[0] < f.b[0] - 3 || p[0] > f.b[2] + 3 || p[1] < f.b[1] - 3 || p[1] > f.b[3] + 3) continue;
      for (const r of f.rings) for (let k = 0; k + 1 < r.length; k++) {
        const ax = (r[k][0] - p[0]) * c, ay = r[k][1] - p[1], bx = (r[k + 1][0] - p[0]) * c, by = r[k + 1][1] - p[1];
        const dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy, t = L2 ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / L2)) : 0;
        d = Math.min(d, Math.hypot(ax + t * dx, ay + t * dy)); } }
    return d; };
  const r3 = (x) => +x.toFixed(3), out = { n: 0, land: 0, lo: { n: 0, max: 0, far: [] }, mid: { coast: 0, swaps: 0, max: 0, far: [] } };
  for (let i = 0; i < 90; i++) { const lat = -89.9137 + 2 * i; if (lat < -56 || lat > 83) continue;
    for (let j = 0; j < 180; j++) { const p = [-179.8613 + 2 * j, lat], want = flat(p); out.n++; if (want) out.land++;
      const lo = frameHit(p, 1, "lo"), mid = frameHit(p, 4, "mid");
      if (lo !== want) { const d = edge(p); out.lo.n++; out.lo.max = Math.max(out.lo.max, d); if (d > 0.05) out.lo.far.push([r3(p[0]), r3(p[1]), want, lo, r3(d)]); }
      if (mid !== want) { if (!want || !mid) { out.mid.coast++; continue; }
        const d = edge(p); out.mid.swaps++; out.mid.max = Math.max(out.mid.max, d); if (d > 0.6) out.mid.far.push([r3(p[0]), r3(p[1]), want, mid, r3(d)]); } } }
  out.lo.max = r3(out.lo.max); out.mid.max = r3(out.mid.max); _wlg.marks = wlgMarks(); return out; });
// speed: 200 taps over the disc at k 1 ('lo') and k 8 ('mid'), ms each (preciseTime: the harness's Date is its clock)
T("speed", () => { const out = {};
  for (const [k, ctr] of [[1, { lon: 10, lat: 45 }], [8, { lon: 10, lat: 50 }], [8, { lon: -100, lat: 55 }], [8, { lon: 90, lat: 60 }]]) {
    fresh7(); _wlg.spin = false; _wlg.k = k; _wlg.ctr = ctr; wlgPaint(false); const v = _wlg.lastView, ts = []; let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 200; i++) { const X = rnd() * v.w, Y = rnd() * v.h, t = preciseTime(); wlgHit(X, Y); ts.push((preciseTime() - t) * 1000); }
    ts.sort((a, b) => a - b); out["k" + k + "_" + ctr.lon] = [_wlg.lvl, +ts[100].toFixed(3), +ts[199].toFixed(3)]; }
  return out; });
T("errors1c", () => vgErrors.slice());
"""
# 'mid' misses of the parity sweep, each justified (the deepest point of the flat map's polygon falls where 'mid'
# draws something else): filled in from the first run, see Appendix B 22
MID_OK = {
    # Brunei's 110m outline is one crude polygon; 50m draws its two parts with Malaysia's Limbang between them,
    # where the 110m polygon's deepest point falls
    "BN": "MY",
    # specks whose 110m polygons sit a few km off the 50m coast (the point is under 0.05 deg from the 110m edge):
    # 'mid' draws sea there; each island is the country's own on 'mid' (sweep_mid)
    "KY": None, "VG": None, "KI": None, "TV": None,
}
J1c = jsc_json("{" + PRE5 + LAYERS5 + HELP5 + HELP7 + HELP1C + DRV1C + "}", SUBS5, timeout=400)
results.append(ok("error" not in J1c and not [k for k, v in J1c.items() if isinstance(v, dict) and "error" in v],
                  "B1-1c: jsc ran every hit-test case %s" % ({k: v for k, v in J1c.items() if isinstance(v, dict) and "error" in v} or J1c.get("error", ""))))
G1c = lambda k: J1c.get(k) if J1c.get(k) is not None else {}
nm = G1c("named")
want_named = {"england": "GB", "scotland": "GB", "wales": "GB", "nireland": "GB", "fguiana": "FR", "wsahara": "EH", "wsahara2": "EH",
              "morocco": "MA", "saharacoast": "MA", "antarctica": "AQ", "atlantic": None, "sanmarino": "SM", "svalbard": "SJ", "lesotho": "LS"}
results.append(ok(isinstance(nm, dict) and all(nm.get(n) == [[c, "lo"], [c, "mid"]] for n, c in want_named.items()),
                  "a tap on real geometry marks the flat map's code at k 1 ('lo') and k 4 ('mid'): England, Scotland, Wales, "
                  "Northern Ireland GB; French Guiana FR; Western Sahara EH, Morocco and the coast strip world.geojson gives it "
                  "MA; Antarctica AQ; the Atlantic nothing; San Marino SM (the smaller polygon inside Italy); Svalbard SJ; "
                  "Lesotho LS %s" % {n: v for n, v in (nm or {}).items() if v != [[want_named.get(n), "lo"], [want_named.get(n), "mid"]]}))
ks = G1c("kashmir")
results.append(ok(ks == {"inKas": True, "flat": "PK", "lo": ["PK", "lo"], "mid": [None, "mid"]},
                  "the Siachen point (X-KAS's centre on 'mid'): the flat map's PK on 'lo', nothing on 'mid' (X-* is never marked) %s" % ks))
c8 = G1c("coast_k8")
results.append(ok(c8 == {"cardigan": [["GB", "lo"], [None, "mid"]], "mallorca": [[None, "lo"], ["ES", "mid"]], "skye": [[None, "lo"], ["GB", "mid"]],
                         "precond": ["GB", False, None, None]},
                  "where the coasts disagree the drawn one wins: Cardigan Bay (110m land, 50m sea) GB at k 1, nothing at k 8; "
                  "Mallorca and Skye (none on 110m) nothing at k 1, ES and GB at k 8 %s" % c8))
lk = G1c("lakes")
results.append(ok(isinstance(lk, list) and len(lk) == 2 and all(r[0] and r[1] is True and r[2] == r[0] and r[3] for r in lk),
                  "a lake 'mid' draws (Lake Superior, Lake Victoria) is its country's, as the flat map marks there (it has no "
                  "lakes): [flat, in a 'mid' lake, k 1, k 4] %s" % lk))
results.append(ok(G1c("off_disc") == [None, None], "off the disc (beside it, a box corner) nothing %s" % G1c("off_disc")))
fc = G1c("flat_code")
results.append(ok(fc == ["GB", "GB", "GB", "GB", "FR", "FR", "FR", "FR", "FR", "FR", "BQ", "EH", "SJ", "XK", "AQ"] + [None] * 17,
                  "wlgFlatCode: the four nations GB, France's folded regions FR, world.geojson's codes and BQ themselves, X-*, "
                  "-99 and places the flat map has no shape for (AS CC CX HM IO TK PM WF BL MF) nothing %s" % fc))
gs = G1c("gesture")
results.append(ok(gs == [True, 1.25, "ES", None],
                  "under a zoom gesture's CSS transform (scaled x1.25, not re-projected) a tap reads the frame as it shows: "
                  "Mallorca where it now is ES, its unscaled place the sea %s" % gs))
tm = G1c("tiny_malta")
results.append(ok(isinstance(tm, dict) and tm.get("dots") == 1 and tm.get("big") is True and tm.get("rad") == 4 and tm.get("drawnAtC") is True
                  and tm.get("centre") == "MT" and tm.get("edge") == "MT" and tm.get("slop") == ["MT", None, "MT"]
                  and tm.get("sicily") == [True, "IT", "IT"] and tm.get("scaled") == ["MT", None]
                  and tm.get("unmarked") == [0, None] and tm.get("k8") == [0, "MT"] and tm.get("lvl") == "mid",
                  "a marked Malta at k 2 is a dot (radius 4) at its centre: its middle and edge are MT; the sea within radius "
                  "+ 6 px is MT, past it nothing; Sicily within that reach is IT (land beats the reach); under a scale-2 "
                  "gesture the reach is 6 screen px past the scaled dot; unmarked: no dot, the sea beside it nothing; at "
                  "k 8 its shape, MT %s" % tm))
to = G1c("tiny_overlap")
results.append(ok(isinstance(to, dict) and (to.get("vcBeen") or {}).get("n") == 2 and (to.get("vcBeen") or {}).get("apart", 99) < 8
                  and {k: v for k, v in (to.get("vcBeen") or {}).items() if k in ("last", "mid", "farA", "farB")} == {"last": "rgb(10,125,40)", "mid": "VC", "farA": "GD", "farB": "VC"}
                  and {k: v for k, v in (to.get("gdBeen") or {}).items() if k in ("last", "mid", "farA", "farB")} == {"last": "rgb(10,125,40)", "mid": "GD", "farA": "VC", "farB": "GD"},
                  "two overlapping dots (Grenada, St Vincent at k 1): their overlap is the one drawn last (the Been, over the "
                  "Want); each one's far side is its own %s" % to))
tb = G1c("tiny_bq")
results.append(ok(tb == [1, "mid", "BQ"], "a marked Caribbean Netherlands (no flat-map shape, its dot there) is BQ on 'mid' %s" % tb))
sw = G1c("sweep")
mid_bad = [m for m in (sw.get("mid") or []) if m[0] not in MID_OK or MID_OK[m[0]] != m[2] or m[5] > (0.6 if m[0] == "BN" else 0.05)]
results.append(ok(isinstance(sw, dict) and sw.get("n", 0) >= 220 and sw.get("none") == [] and sw.get("lo") == [] and not mid_bad,
                  "the parity sweep: the deepest point of each of %s flat-map features (no feature without one: %s) hits the flat "
                  "map's mark there on 'lo' at k 1 (misses %s) and on 'mid' at k 4 but for the justified MID_OK (%d; unexplained %s)"
                  % (sw.get("n"), sw.get("none"), sw.get("lo"), len(sw.get("mid") or []), mid_bad)))
swm = G1c("sweep_mid")
results.append(ok(isinstance(swm, dict) and swm.get("n", 0) >= 240 and swm.get("none") == [] and swm.get("miss") == [],
                  "drawn land always marks its country: the deepest point of each of %s 'mid' units hits its flat-map code "
                  "(GB for the nations, FR for the folded regions) or, for land the flat map never marks, nothing (misses "
                  "%s, none found %s)" % (swm.get("n"), swm.get("miss"), swm.get("none"))))
gd = G1c("grid")
gl, gm = (gd.get("lo") or {}) if isinstance(gd, dict) else {}, (gd.get("mid") or {}) if isinstance(gd, dict) else {}
results.append(ok(isinstance(gd, dict) and gd.get("n", 0) >= 12000 and gd.get("land", 0) >= 3000 and gl.get("far") == [] and gl.get("max", 9) <= 0.05
                  and gl.get("n", 999) <= gd.get("land", 0) // 100 and gm.get("far") == [] and gm.get("max", 9) <= 0.6 and gm.get("swaps", 0) >= 1,
                  "review pass 2: a 2 degree grid against the flat map as drawn (planar, straight edges in lon/lat): every 'lo' "
                  "disagreement within 0.05 degrees of a flat edge (great circle against straight line; under 1%% of the land "
                  "points), every 'mid' country swap within 0.6 degrees of a 110m border; land against sea on 'mid' is the "
                  "drawn coast (counted) %s" % gd))
sp1c = G1c("speed")
results.append(ok(isinstance(sp1c, dict) and len(sp1c) == 4 and all(v[1] <= 0.25 and v[2] <= 1.5 for v in sp1c.values()),
                  "the hit test is quick: [level, median, max] ms over 200 taps under jsc at 1x (median <= 0.25, max <= 1.5: one "
                  "slow tap of 200 is a pause of the machine's, not the hit test; the browser gate is 2 ms at 4x) %s" % sp1c))
results.append(ok(G1c("errors1c") == [], "no timer or frame callback threw %s" % G1c("errors1c")))

# --- B1-1c (2: the tap marks; 4: the view stays put) -----------------------------------------
# What it holds the code to (plan ROUND B1-1c, 1, 4, 6; review pass 1):
#   * a finger's or a pen's tap (pressed and lifted without turning the globe; not a pinch's last finger, not
#     cancelled by a page pan) marks on the click the browser sends for it, never on its pointerup: exactly one toggleMapMark (the
#     place wlgHit finds) and one renderVisited, through wlTapMark, the flat map's own helper (the same scroll
#     compensation); a click from touch (its pointerType, sourceCapabilities.firesTouchEvents, or any within 800 ms
#     of a finger lifting, "mouse" or none: iOS) marks only by using up that tap (within 800 ms and 24 px), so one
#     tap is one toggle whatever the click says it is, and a tap the browser sends no click for (it stopped a
#     fling) marks nothing; zoomed in or in full screen a finger that rolls under 8 px is still a tap; at k 1 one
#     lifted after rolling 8-15 px down (the page's way, short of the browser's slop: the page never panned, no
#     pointercancel) is a tap too, as on the flat map (review pass 2); a tap right after a drag marks (its press
#     forgets the drag's click still to eat);
#   * a mouse marks on its click (wlgClick, bubble phase on #visitedMap, after wlgEatClick's capture), never on its
#     pointerup; the click after a mouse drag is eaten, so it never marks; a click outside the box (⛶ ＋ － ⌂, the
#     switch) or in Map view marks nothing; a mouse's press forgets a finger's lift, so on a touch laptop its click
#     300 ms after a finger's tap is the mouse's and marks (review pass 2);
#   * the active list: ✓ Been toggles visited, ★ Want to go the wishlist; the UK whole (a Been Scotland, the UK
#     tapped: every UK mark off, toggleMapMark's rule);
#   * gestures never mark: a sideways finger drag, a vertical page scroll at k 1 (the page pans: pointercancel),
#     sideways-then-down, a flick, a pinch (and its last finger), a mouse drag and its click;
#   * the view stays put: centre, k, level and the stack's transform unchanged; the frame on screen repainted at
#     once in the tap's own task, only where the mark changed it (wlgPaintMarks: no wlgPaint, no blank frame, the
#     new colour in it, nothing scheduled), at full density in full screen too (no soft frame); inside the
#     repainted rects it draws exactly what a full paint of that frame draws (every subpath that reaches them, in
#     the same order and styles, nothing else), and they cover every changed place's outline and dot; the idle
#     spin goes on; a tap mid tween marks what is under the finger on the frame shown and the tween stops where it
#     is.
HELP1T = r"""
const inBox = () => { _wlg.box.contains = (t) => t === _wlg.cv || t === _wlg.box; };
// toggleMapMark's and renderVisited's calls (the real ones still run), window.scrollBy's and wlgPaint's
const spyTap = (f) => { const n = { mark: [], render: 0, scroll: [], paints: [] }, tm = toggleMapMark, rv = renderVisited, sb = window.scrollBy, wp = wlgPaint;
  toggleMapMark = function (iso) { n.mark.push(iso); return tm.apply(this, arguments); };
  renderVisited = function () { n.render++; return rv.apply(this, arguments); };
  window.scrollBy = function (x, y) { n.scroll.push([x, y]); };
  wlgPaint = function (m) { n.paints.push(m ? "m" : "r"); return wp.apply(this, arguments); };
  try { f(n); } finally { toggleMapMark = tm; renderVisited = rv; window.scrollBy = sb; wlgPaint = wp; } return n; };
const ck = (x, y, o) => Object.assign({ type: "click", button: 0, clientX: x, clientY: y, target: _wlg.cv, stopped: false, defaultPrevented: false,
  stopPropagation() { this.stopped = true; }, preventDefault() { this.defaultPrevented = true; } }, o || {});
// a click as #visitedMap's listeners take it: wlgEatClick (capture), then, unless stopped, wlgClick (bubble)
const clickBox = (e) => { wlgEatClick(e); if (!e.stopped) wlgClick(e); return e; };
const where = (lon, lat) => globeProject(lon, lat, _wlg.lastView);
// (the switch made, as buildVisited makes it before its first render: wlgAttach puts the globe back only then)
const tapFresh = (k, ctr) => { if (!_wlg.ui) wlgUI(); fresh7(); inBox(); visitMode = "visited"; visited = new Set(["FR", "DE", "JP"]); wishlist = new Set(["PE"]);
  saveVisited(); saveWishlist(); _wlg.marks = wlgMarks(); _wlg.marksSig = null; _wlg.spin = false; wlgSpinGo(); _wlg.k = k || 1; _wlg.hov = null; wlgHoverSet(null);
  _wlg.ctr = ctr || { lon: 5, lat: 45 }; wlgTouchMode(); wlgPaint(false); vgRunTimers(300); };
const lists = () => [[...visited].sort(), [...wishlist].sort()];
// a finger's (pen's, mouse's) tap as a browser sends it: pressed, moved by (dx, dy) if asked, lifted, then its click
const tapAt = (type, id, x, y, dx = 0, dy = 0) => { down(type, id, x, y); if (dx || dy) move(type, id, x + dx, y + dy);
  up(type, id, x + dx, y + dy); return clickBox(ck(x + dx, y + dy, { pointerType: type })); };
// the drawing ops of a recorded canvas from op i0 (a path filled or stroked): kind, style, transform, line width
// and the path's subpaths (each from a moveTo, or a lone arc or rect), as drawn
const drawOps = (ops, i0) => { const out = [];
  for (let i = i0 || 0; i < ops.length; i++) { const r = ops.refs && ops.refs[i]; if (!r || !r.path || !/^(fill|stroke)\(/.test(ops[i])) continue;
    const st = r.st, kind = /^fill/.test(ops[i]) ? "fill" : "stroke", subs = []; let cur = null;
    for (const c of r.path.cmds) { if (c[0] === "moveTo" || c[0] === "rect" || !cur || (c[0] === "arc" && cur.length && cur[cur.length - 1][0] === "closePath")) { cur = []; subs.push(cur); } cur.push(c); }
    out.push({ i, kind, style: kind === "fill" ? st.fillStyle + "|" + st.globalCompositeOperation : st.strokeStyle + "|" + st.lineWidth, m: st.m, lw: st.lineWidth, subs }); }
  return out; };
// a subpath's box in device px (m: the op's transform), pad px wider
const subBox = (sub, m, pad) => { let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const pt = (x, y, r = 0) => { const X = m[0] * x + m[4], Y = m[3] * y + m[5], R = Math.abs(m[0]) * r; x0 = Math.min(x0, X - R); x1 = Math.max(x1, X + R); y0 = Math.min(y0, Y - R); y1 = Math.max(y1, Y + R); };
  for (const c of sub) { if (c[0] === "moveTo" || c[0] === "lineTo") pt(c[1], c[2]); else if (c[0] === "arc") pt(c[1], c[2], c[3]); else if (c[0] === "rect") { pt(c[1], c[2]); pt(c[1] + c[3], c[2] + c[4]); } }
  return [x0 - pad, y0 - pad, x1 + pad, y1 + pad]; };
const meetsAny = (b, rs) => rs.some((r) => b[0] < r[2] && b[2] > r[0] && b[1] < r[3] && b[3] > r[1]);
const withinOne = (b, rs) => rs.some((r) => b[0] >= r[0] && b[2] <= r[2] && b[1] >= r[1] && b[3] <= r[3]);
// the repaint's drawing ops C against a full paint's F of the same frame, inside the rects rs (device px): op by op
// in order, the same style and transform, every one of C's subpaths one of F's, and every F subpath that reaches
// the rects (a fill's box 1 px wider, a stroke's by its half width and 1 px) in C; an F op with none there may be
// left out. [] when they draw the same pixels there.
const sameIn = (C, F, rs) => { let j = 0; const bad = [];
  for (const f of F) { const pad = f.kind === "fill" ? 1 : f.lw * Math.abs(f.m[0]) / 2 + 1;
    const need = f.subs.filter((q) => meetsAny(subBox(q, f.m, pad), rs)).map((q) => JSON.stringify(q)), c = C[j];
    if (c && c.kind === f.kind && c.style === f.style && c.m.join() === f.m.join()) {
      const have = new Set(c.subs.map((q) => JSON.stringify(q))), all = new Set(f.subs.map((q) => JSON.stringify(q)));
      const extra = [...have].filter((q) => !all.has(q)).length, missing = need.filter((q) => !have.has(q)).length;
      if (extra || missing) bad.push([f.i, f.kind, f.style, "extra " + extra, "missing " + missing]); j++;
    } else if (need.length) bad.push([f.i, f.kind, f.style, "op left out", need.length]); }
  if (j < C.length) bad.push(["ops C has over F", C.length - j]); return bad; };
// a frame's paint (wlgPaint's: the layer, then the dots) on a recording canvas of its size, with these colours
const fullPaint = (f, colors) => { const c = vgRecCanvas(f.cw, f.ch), x = c.getContext("2d"); x.setTransform(1, 0, 0, 1, 0, 0);
  vgPaintMap(x, f.view, f.layer, Object.assign({ colors, shade: "none" }, f.how)); vgPaintTiny(x, f.view, f.layer, { tiny: "zoom", colors }); return c.ops; };
// a tap's repaint checked: the ops it appended to the frame's canvas from n0 (clearRects, then the clip, then the
// drawing), the rects (device px) from the clip's path, sameIn against a full paint of the frame with the new
// colours, and the changed places' outlines (each subpath, 1 px wider) and dots (old and new) inside one rect each
const repaintCheck = (f, n0, before) => { const ops = f.cv.ops, after = f.colors, out = {};
  const ci = ops.findIndex((o, i) => i >= n0 && o === "clip()"); out.clears = ops.slice(n0, ci < 0 ? ops.length : ci).filter((o) => /^clearRect/.test(o)).length;
  const rs = ci < 0 ? [] : ops.refs[ci].path.cmds.filter((c) => c[0] === "rect").map((c) => [c[1], c[2], c[1] + c[3], c[2] + c[4]]);
  out.rects = rs.length; out.whole = ops.slice(n0).some((o) => /^clearRect\(0,0,/.test(o) && rs.every((r) => r[2] - r[0] < f.cw));
  // (review pass 2) rects touching or overlapping another (one inside another was cleared and clipped twice): none
  out.overlap = rs.filter((a, i) => rs.some((b, j) => j > i && a[0] <= b[2] && a[2] >= b[0] && a[1] <= b[3] && a[3] >= b[1])).length;
  const C = drawOps(ops, ci + 1), F = drawOps(fullPaint(f, after), 0); out.bad = ci < 0 ? ["no clip"] : sameIn(C, F, rs);
  const key = (c) => (c ? c.join() : ""), codes = [...new Set([...before.keys(), ...after.keys()])].filter((c) => key(before.get(c)) !== key(after.get(c)));
  out.codes = codes.sort(); const mark = new Map(codes.map((c) => [c, [1, 2, 3]])), U = drawOps(fullPaint(f, mark), 0);
  const own = U.filter((o) => o.kind === "fill" && o.style === "rgb(1,2,3)|source-over").flatMap((o) => o.subs.map((q) => subBox(q, o.m, 1)));
  const dots = [before, after].flatMap((cs) => vgTinyDots(f.view, f.layer, cs).filter((d) => codes.includes(d.code)))
    .map((d) => { const s = f.cw / f.view.w; return [(d.x - d.rad - 0.6) * s - 1, (d.y - d.rad - 0.6) * s - 1, (d.x + d.rad + 0.6) * s + 1, (d.y + d.rad + 0.6) * s + 1]; });
  const onCanvas = (b) => [Math.max(0, b[0]), Math.max(0, b[1]), Math.min(f.cw, b[2]), Math.min(f.ch, b[3])];
  out.shapes = own.length; out.dots = dots.length;
  out.outside = own.concat(dots).map(onCanvas).filter((b) => b[2] > b[0] && b[3] > b[1] && !withinOne(b, rs)).length;
  out.drawnC = C.filter((o) => o.kind === "fill").reduce((n, o) => n + o.subs.length, 0); out.drawnF = F.filter((o) => o.kind === "fill").reduce((n, o) => n + o.subs.length, 0);
  return out; };
"""
DRV1C_TAP = r"""
wlgShow(); drainMicrotasks();
T("tap_touch", () => { tapFresh(); const out = {}; const q = where(2.5, 46.5);
  out.up = spyTap(() => { down("touch", 5, q[0], q[1]); up("touch", 5, q[0], q[1]); }).mark;
  out.tap = spyTap(() => clickBox(ck(q[0], q[1], { pointerType: "touch" }))); out.after = lists();
  out.compat = spyTap(() => { clickBox(ck(q[0], q[1], { pointerType: "touch" })); clickBox(ck(q[0], q[1])); clickBox(ck(q[0], q[1], { pointerType: "mouse" })); vgRunTimers(300);
    clickBox(ck(q[0], q[1], { pointerType: "pen" })); clickBox(ck(q[0], q[1], { sourceCapabilities: { firesTouchEvents: true } })); }).mark;
  vgRunTimers(1000); out.mouseLater = spyTap(() => clickBox(ck(q[0], q[1], { pointerType: "mouse" }))).mark; out.end = lists(); return out; });
// (review pass 1) the click a touch screen sends for a tap, whatever it says it is: "mouse" (iOS has said so) or
// nothing, 30 ms after the lift: one toggle; a tap the browser sends no click for (it stopped a fling) marks nothing
// and the next tap marks once; a touch click 900 ms after the lift, or 30 px from it, nothing
T("tap_click_kinds", () => { const out = {}; let p;
  tapFresh(); p = where(2.5, 46.5); out.mouseTyped = spyTap(() => { down("touch", 5, p[0], p[1]); up("touch", 5, p[0], p[1]); vgRunTimers(30);
    clickBox(ck(p[0], p[1], { pointerType: "mouse" })); vgRunTimers(30); clickBox(ck(p[0], p[1], { pointerType: "mouse" })); }).mark;
  tapFresh(); p = where(2.5, 46.5); out.untyped = spyTap(() => { down("touch", 5, p[0], p[1]); up("touch", 5, p[0], p[1]); vgRunTimers(30); clickBox(ck(p[0], p[1])); }).mark;
  tapFresh(); p = where(2.5, 46.5); out.fling = spyTap(() => { down("touch", 5, p[0], p[1]); up("touch", 5, p[0], p[1]); vgRunTimers(200); }).mark;
  out.next = spyTap(() => tapAt("touch", 6, p[0], p[1])).mark;
  tapFresh(); p = where(2.5, 46.5); out.late = spyTap(() => { down("touch", 5, p[0], p[1]); up("touch", 5, p[0], p[1]); vgRunTimers(900); clickBox(ck(p[0], p[1], { pointerType: "touch" })); }).mark;
  tapFresh(); p = where(2.5, 46.5); out.far = spyTap(() => { down("touch", 5, p[0], p[1]); up("touch", 5, p[0], p[1]); clickBox(ck(p[0] + 30, p[1], { pointerType: "touch" })); }).mark;
  out.lists = lists();
  // (review pass 2) a touch laptop: a finger's tap on France, then 300 ms later a mouse's press, release and click on
  // Spain: the mouse's press forgets the finger's lift, so its click is the mouse's and marks Spain
  tapFresh(); p = where(2.5, 46.5); const s = where(-3.7, 40.4);
  out.mouseAfter = spyTap(() => { tapAt("touch", 5, p[0], p[1]); vgRunTimers(300); tapAt("mouse", 1, s[0], s[1]); }).mark; return out; });
T("tap_mouse", () => { tapFresh(); const q = where(2.5, 46.5), out = {};
  out.up = spyTap(() => { down("mouse", 1, q[0], q[1]); up("mouse", 1, q[0], q[1]); }).mark;
  out.click = spyTap(() => clickBox(ck(q[0], q[1], { pointerType: "mouse" }))); out.after = lists();
  // Safari's click has no pointerType
  out.plain = spyTap(() => { down("mouse", 1, q[0], q[1]); up("mouse", 1, q[0], q[1]); clickBox(ck(q[0], q[1])); }).mark; out.end = lists(); return out; });
T("tap_pen", () => { tapFresh(); const q = where(2.5, 46.5); const a = spyTap(() => { down("pen", 3, q[0], q[1]); up("pen", 3, q[0], q[1]); }).mark;
  const n = spyTap(() => { clickBox(ck(q[0], q[1], { pointerType: "pen" })); clickBox(ck(q[0], q[1], { pointerType: "pen" })); });
  return [a, n.mark, n.render, lists()]; });
T("tap_want", () => { tapFresh(); visitMode = "wishlist"; const q = where(-3.7, 40.4);
  const n = spyTap(() => tapAt("touch", 5, q[0], q[1])); const r = [n.mark, lists()]; visitMode = "visited"; return r; });
T("tap_uk", () => { tapFresh(); visited = new Set(["GB-SCT", "FR"]); saveVisited(); renderVisited(); const q = where(-1.5, 52.5);
  const n = spyTap(() => tapAt("touch", 5, q[0], q[1])); const a = [n.mark, lists()[0]]; vgRunTimers(1000);
  const m = spyTap(() => tapAt("touch", 6, q[0], q[1])); return a.concat([m.mark, lists()[0]]); });
T("tap_sea", () => { tapFresh(); const q = where(-30, 40); const n = spyTap(() => { tapAt("touch", 5, q[0], q[1]); vgRunTimers(1000);
  clickBox(ck(q[0], q[1], { pointerType: "mouse" })); }); return [n.mark, n.render, lists()]; });
// the "Save this map" line opens above the map: the page scrolls by what the map moved (40 px), as the flat map's tap
T("tap_scroll", () => { tapFresh(); visited = new Set(); wishlist = new Set(); saveVisited(); saveWishlist(); renderVisited(); let top = 300;
  const gb = host.getBoundingClientRect; host.getBoundingClientRect = () => ({ top, left: 0, right: 684, bottom: top + 480, width: 684, height: 480 });
  const rv = renderVisited; renderVisited = function () { const r = rv.apply(this, arguments); top = visited.size || wishlist.size ? 340 : 300; return r; };
  const q = where(2.5, 46.5); let n;
  try { n = spyTap(() => tapAt("touch", 5, q[0], q[1])); } finally { renderVisited = rv; host.getBoundingClientRect = gb; }
  return [n.mark, n.scroll]; });
// each gesture then a click as a touch screen would send it where the finger lifted (browsers send none after a
// finger's drag, pinch or page scroll; one that did would still mark nothing: no tap was seen)
T("no_gesture", () => { const out = {}, q0 = () => where(2.5, 46.5), tc = (x, y) => clickBox(ck(x, y, { pointerType: "touch" }));
  // a finger sideways at k 1 (it turns the globe)
  tapFresh(); let q = q0(); out.side = spyTap(() => { down("touch", 5, q[0], q[1]); move("touch", 5, q[0] + 12, q[1] + 1); vgFrames(1, 16); move("touch", 5, q[0] + 30, q[1] + 2); up("touch", 5, q[0] + 30, q[1] + 2); tc(q[0] + 30, q[1] + 2); }).mark;
  // (review pass 2, M10) a sideways drag, then a tap on France 100 ms later (a quick user): the drag left its click to
  // eat (a mouse's would follow at once), and the tap's press forgets it, so the tap's click marks once
  tapFresh(); q = q0(); let ate = false; out.dragTap = [spyTap(() => { down("touch", 5, q[0] - 60, q[1] + 60); move("touch", 5, q[0] - 40, q[1] + 61); vgFrames(1, 16);
    move("touch", 5, q[0] - 20, q[1] + 62); up("touch", 5, q[0] - 20, q[1] + 62); ate = _wlg.eatClick > 0; vgRunTimers(100); const p = q0(); tapAt("touch", 6, p[0], p[1]); }).mark, ate];
  // a vertical page scroll at k 1: the page takes it (the browser cancels the pointer)
  tapFresh(); q = q0(); out.page = spyTap(() => { down("touch", 5, q[0], q[1]); move("touch", 5, q[0], q[1] + 10); move("touch", 5, q[0], q[1] + 30); up("touch", 5, q[0], q[1] + 30, true); tc(q[0], q[1] + 30); }).mark;
  // a pointer the browser cancels where it pressed (a system gesture) is no tap
  tapFresh(); q = q0(); out.cancel = spyTap(() => { down("touch", 5, q[0], q[1]); up("touch", 5, q[0], q[1], true); tc(q[0], q[1]); }).mark;
  // (review pass 2) 10 px down, then lifted: the page's by its first 8 px (vgDirLock), yet short of the browser's own
  // slop (Chrome's 15 px), so the page never panned (a pan cancels the pointer): a tap, and its click marks once, as
  // on the flat map, nothing turned; the same press cancelled there (the page panned) marks nothing
  tapFresh(); q = q0(); { const c = { ..._wlg.ctr }; out.pageUp = [spyTap(() => { down("touch", 5, q[0], q[1]); move("touch", 5, q[0] + 1, q[1] + 10); up("touch", 5, q[0] + 1, q[1] + 10); tc(q[0] + 1, q[1] + 10); }).mark, _wlg.lock, turned(c)]; }
  tapFresh(); q = q0(); out.pageCancel = spyTap(() => { down("touch", 5, q[0], q[1]); move("touch", 5, q[0] + 1, q[1] + 10); up("touch", 5, q[0] + 1, q[1] + 10, true); tc(q[0] + 1, q[1] + 10); }).mark;
  // sideways then down (the globe's from its first 8 px)
  tapFresh(); q = q0(); out.sideDown = spyTap(() => { down("touch", 5, q[0], q[1]); move("touch", 5, q[0] + 9, q[1]); move("touch", 5, q[0] + 10, q[1] + 40); up("touch", 5, q[0] + 10, q[1] + 40); tc(q[0] + 10, q[1] + 40); }).mark;
  // a flick (two quick moves)
  tapFresh(2); q = q0(); out.flick = spyTap(() => { down("touch", 5, q[0], q[1]); move("touch", 5, q[0] + 25, q[1] + 5); move("touch", 5, q[0] + 80, q[1] + 12); up("touch", 5, q[0] + 80, q[1] + 12); tc(q[0] + 80, q[1] + 12); }).mark;
  // a pinch, and the last finger of one lifted where it pressed
  tapFresh(); q = q0(); out.pinch = spyTap(() => { pinchSeq({ from: [[q[0] - 50, q[1]], [q[0] + 50, q[1]]], to: [[q[0] - 80, q[1]], [q[0] + 80, q[1]]] }); tc(q[0] - 80, q[1]); }).mark;
  tapFresh(); q = q0(); out.pinchLast = spyTap(() => { down("touch", 1, q[0], q[1]); down("touch", 2, q[0] + 90, q[1]); up("touch", 2, q[0] + 90, q[1]); up("touch", 1, q[0], q[1]); tc(q[0], q[1]); }).mark;
  // a mouse drag and the click that follows it
  tapFresh(); q = q0(); out.mouseDrag = spyTap(() => { down("mouse", 1, q[0], q[1]); move("mouse", 1, q[0] + 20, q[1]); up("mouse", 1, q[0] + 20, q[1]); clickBox(ck(q[0] + 20, q[1], { pointerType: "mouse" })); }).mark;
  // clicks outside the box (a zoom button, the switch) and in Map view
  tapFresh(); q = q0(); out.outside = spyTap(() => { clickBox(ck(q[0], q[1], { pointerType: "mouse", target: { id: "zoombtn" } })); }).mark;
  de.removeAttribute("data-wlv"); out.mapView = spyTap(() => clickBox(ck(q[0], q[1], { pointerType: "mouse" }))).mark; de.setAttribute("data-wlv", "globe");
  // (review pass 1) zoomed in (k 2, .wlgzoom) or in full screen (both free: any way at once) a finger that rolls under
  // 8 px is still a tap: (2, 1), 5 and 7 px mark once; 9 px down turns the globe and marks nothing; a mouse keeps its
  // 3 px (spec 4): 4 px is a drag
  tapFresh(2); q = q0(); out.tiny = spyTap(() => tapAt("touch", 5, q[0], q[1], 2, 1)).mark;
  tapFresh(2); q = q0(); out.roll5 = spyTap(() => tapAt("touch", 5, q[0], q[1], 4, 3)).mark;
  tapFresh(2); q = q0(); out.roll7 = spyTap(() => tapAt("touch", 5, q[0], q[1], 0, 7)).mark;
  tapFresh(2); q = q0(); let c0 = { ..._wlg.ctr }; out.move9 = [spyTap(() => tapAt("touch", 5, q[0], q[1], 0, 9)).mark, turned(c0).dLat > 0];
  tapFresh(1); mapFs = { host }; wlgPaint(false); q = q0(); c0 = { ..._wlg.ctr }; out.fsRoll5 = [spyTap(() => tapAt("touch", 5, q[0], q[1], 3, 4)).mark, turned(c0)];
  tapFresh(1); mapFs = { host }; wlgPaint(false); q = q0(); c0 = { ..._wlg.ctr }; out.fsMove9 = [spyTap(() => tapAt("touch", 5, q[0], q[1], 0, 9)).mark, turned(c0).dLat > 0];
  mapFs = null; tapFresh(2); q = q0(); c0 = { ..._wlg.ctr }; out.mouse4 = [spyTap(() => tapAt("mouse", 1, q[0], q[1], 4, 0)).mark, turned(c0).dLon !== 0];
  tapFresh(); return out; });
// the view stays put: what a tap changes on the globe, at k 1 ('lo') and k 4 ('mid'), inline and in full screen;
// the frame on screen repainted where the mark changed it, in the tap's own task (no wlgPaint, nothing scheduled)
const fillsFrom = (ops, n0) => { const out = {}; ops.forEach((op, i) => { if (i < n0) return; const m = /^fill\(path\[ids=([^\]]*)\]/.exec(op); if (!m) return;
  const s = vgStateAt(ops, i).fillStyle; m[1].split(",").forEach((c) => { out[c] = s; }); }); return out; };
const stays = (k, fs) => { tapFresh(k, { lon: 5, lat: 45 }); mapFs = fs ? { host } : null; if (fs) { BOX.w = 1248; BOX.h = 732; } wlgPaint(false); vgRunTimers(300);
  const cv0 = _wlg.cv, v0 = _wlg.lastView;
  const st = () => ({ ctr: [r6(_wlg.ctr.lon), r6(_wlg.ctr.lat)], k: r6(_wlg.k), lvl: _wlg.lvl, tf: _wlg.stack.style.transform, drawn: _wlg.box.getAttribute("data-drawn"),
    proj: _wlg.lastProj, view: _wlg.lastView === v0, cv: _wlg.cv === cv0, settle: !!_wlg.settle, low: !!_wlg.cvLow && _wlg.cv === _wlg.cvLow });
  const a = st(), q = where(2.5, 46.5), ops0 = cv0.ops, n0 = ops0.length;
  const n = spyTap(() => tapAt("touch", 5, q[0], q[1]));
  const ops = _wlg.cv.ops, fr = fillsFrom(ops, n0), b = st(); vgRunTimers(1000); const c = st(); mapFs = null; BOX.w = 684; BOX.h = 480;
  return { same: JSON.stringify(a) === JSON.stringify(b) && JSON.stringify(b) === JSON.stringify(c), a, paints: n.paints, sameOps: ops === ops0, added: ops.length - n0 > 0,
    frLand: fr.FR === VG_LAND, deGreen: fr.DE || null, mark: n.mark }; };
T("stays", () => { const r = { k1: stays(1, false), k4: stays(4, false), fs1: stays(1, true) }; wlgPaint(false); return r; });
// (review pass 1, 8: speed) a tap's repaint, checked against a full paint of the frame it lands on (repaintCheck):
// inside the repainted rects exactly what a full paint draws there, every changed outline and dot inside them, the
// ops appended to the frame's own (no clear of the whole canvas, no wlgPaint), far fewer shapes than a full paint
const exact = (setup, act, after) => { setup(); const f = _wlg.frame; if (!f) return { error: "no frame" };
  const ops0 = f.cv.ops, n0 = ops0.length, before = new Map(f.colors), proj = _wlg.lastProj, view = _wlg.lastView, cv = f.cv;
  const n = spyTap(() => act()), r = repaintCheck(f, n0, before);
  Object.assign(r, { mark: n.mark, paints: n.paints, sameOps: f.cv.ops === ops0, kept: _wlg.frame === f && _wlg.lastProj === proj && _wlg.lastView === view,
    cv: [cv.width, cv.height], low: !!_wlg.cvLow && cv === _wlg.cvLow, lvl: f.layer.name, few: r.drawnC * 4 < r.drawnF, hair: f.how.lines === "hair" });
  if (after) after(); return r; };
const fsOn = () => { mapFs = { host }; BOX.w = 1248; BOX.h = 732; wlgPaint(false); vgRunTimers(300); };
const fsOff = () => { _wlg.spin = false; wlgSpinGo(); vgRunTimers(1000); mapFs = null; BOX.w = 684; BOX.h = 480; wlgPaint(false); };
const tapOn = (lon, lat, type) => () => { const q = where(lon, lat); tapAt(type || "touch", 5, q[0], q[1]); };
T("tap_exact", () => { const out = {};
  out.k1 = exact(() => tapFresh(1, { lon: 5, lat: 45 }), tapOn(2.5, 46.5));
  out.k4 = exact(() => tapFresh(4, { lon: 5, lat: 45 }), tapOn(2.5, 46.5));
  out.fs = exact(() => { tapFresh(1, { lon: 5, lat: 45 }); fsOn(); }, tapOn(10.5, 51), fsOff);
  // (review pass 2) France in full screen with the Caribbean on show: its folded regions' caps and dots (Guadeloupe,
  // Martinique) repainted too, no rect left inside or across another
  out.fsFR = exact(() => { tapFresh(1, { lon: -25, lat: 30 }); fsOn(); }, tapOn(2.5, 46.5), fsOff);
  // the idle spin's moving frame in full screen: on the low canvas, its hairlines
  out.spin = exact(() => { tapFresh(1, { lon: 5, lat: 45 }); fsOn(); _wlg.spin = true; _wlg.vis = true; wlgSpinGo(); vgFrames(3, 40); }, tapOn(2.5, 46.5), fsOff);
  // a wheel zoom's gesture frame (the CSS transform): marked where it shows, the transform kept
  out.wheel = exact(() => { tapFresh(2, { lon: 5, lat: 45 }); wlgZoomBy(1.25, 500, 380, false); },
    () => { const g = _wlg.gest, p = globeProject(2.5, 46.5, _wlg.lastView); tapAt("mouse", 1, p[0] * g.s + g.tx, p[1] * g.s + g.ty); }, () => vgRunTimers(1000));
  // Malta's dot (k 2), a Been Malta tapped off: the old dot repainted
  out.dot = exact(() => { tapFresh(2, { lon: 14.4, lat: 38 }); visited.add("MT"); saveVisited(); renderVisited(); },
    () => { const l = vgLayerNow(_wlg.lvl), d = vgTinyDots(_wlg.lastView, l, vgColorsFor(l, _wlg.marks)).find((x) => x.code === "MT"); tapAt("touch", 5, d.x, d.y); });
  // the UK's nations (k 4): a Been Scotland, England tapped (the UK whole off), then again (all four on)
  out.uk1 = exact(() => { tapFresh(4, { lon: -3, lat: 54.5 }); visited = new Set(["GB-SCT", "FR"]); saveVisited(); renderVisited(); }, tapOn(-1.5, 52.5));
  out.uk2 = exact(() => vgRunTimers(1000), tapOn(-1.5, 52.5));
  // ★ Want to go on, a Been place tapped: its colour stays (Been wins), nothing drawn
  out.same = exact(() => { tapFresh(1, { lon: 5, lat: 45 }); visitMode = "wishlist"; }, tapOn(2.5, 46.5), () => { visitMode = "visited"; });
  out.sameLists = lists(); tapFresh(); return out; });
// (review pass 1) a colour keeps its place in clip mode when none of its units reach the rects: a far unit F before
// X and Y in the layer's order, F and Y one colour, X another: a full paint fills F's colour (F, Y) then X's; so must
// the clipped one (a clip that dropped F would fill X's first, then Y over it)
T("clip_order", () => { tapFresh(1, { lon: 5, lat: 45 }); const v = _wlg.lastView, layer = L.lo, seen = vgSeen(v), box = vgCapBoxes(v);
  const c = where(4.35, 50.85), rect = [c[0] - 12, c[1] - 12, c[0] + 12, c[1] + 12];
  const meets = (u) => u.caps.some((k) => { const b = seen(k) && box(k, 3); return !!b && b[0] <= rect[2] && b[2] >= rect[0] && b[1] <= rect[3] && b[3] >= rect[1]; });
  const us = [...layer.units.values()], ins = us.filter(meets);
  if (ins.length < 2) return { error: "fewer than 2 units reach the rect" };
  const X = ins[0], Y = ins[ins.length - 1], F = us.slice(0, us.indexOf(X)).find((u) => u.caps.some(seen) && !meets(u));
  if (!F) return { error: "no far unit before " + X.code };
  const colors = new Map([[F.code, [1, 1, 1]], [X.code, [2, 2, 2]], [Y.code, [1, 1, 1]]]), mine = ["rgb(1,1,1)", "rgb(2,2,2)"];
  const seq = (ops) => ops.map((o, i) => (/^fill\(/.test(o) ? vgStateAt(ops, i).fillStyle : null)).filter((s) => mine.includes(s));
  const full = vgRecCanvas(1368, 960), fx = full.getContext("2d"); vgPaintMap(fx, v, layer, { colors, shade: "none" });
  const cut = vgRecCanvas(1368, 960), cx = cut.getContext("2d"); cx.save(); cx.beginPath(); cx.rect(rect[0] * 2, rect[1] * 2, 48, 48); cx.clip();
  vgPaintMap(cx, v, layer, { colors, shade: "none", clip: [rect] }); cx.restore();
  return { units: [F.code, X.code, Y.code], full: seq(full.ops), clip: seq(cut.ops) }; });
// (8: speed) in Globe view a render leaves the hidden flat map as drawn (no drawMap); Map view draws it again, as the
// marks stand, once; a render in Map view always draws it; the first render draws it in either view
T("flat_lazy", () => { const out = {}; tapFresh(); renderVisited(); const q = where(2.5, 46.5);
  out.tap = spyCount("drawMap", () => tapAt("touch", 5, q[0], q[1])); out.marks = lists()[0].join();
  let seen = null; const d0 = drawMap; drawMap = function () { seen = visited.has("FR"); return d0.apply(this, arguments); };
  try { out.toMap = spyCount("drawMap", () => setWlView("map")); out.drewFR = seen;
    out.mapRender = spyCount("drawMap", () => renderVisited());
    out.again = spyCount("drawMap", () => { setWlView("globe"); setWlView("map"); });
    setWlView("globe"); _wlFlatDrawn = false; out.first = spyCount("drawMap", () => renderVisited()); out.next = spyCount("drawMap", () => renderVisited());
  } finally { drawMap = d0; setWlView("globe"); }
  return out; });
// no double-tap or double-click zoom (B1-1c): two quick taps (200 ms, 4 px) on France toggle it twice, as on the flat
// map; so do two clicks (a dblclick, after them, has no listener); quick taps on neighbours mark each; k stays 1
T("quick_taps", () => { const out = {}, k0 = () => [r6(_wlg.k), !!_wlg.tw];
  tapFresh(); let q = where(2.5, 46.5); out.twice = spyTap(() => { tapAt("touch", 7, q[0], q[1]); vgRunTimers(200);
    tapAt("touch", 8, q[0] + 4, q[1]); finishTween(); }).mark.concat(k0(), [lists()[0].join()]);
  tapFresh(); q = where(2.5, 46.5); out.clicks = spyTap(() => { for (let i = 0; i < 2; i++) { down("mouse", 1, q[0], q[1]); up("mouse", 1, q[0], q[1]);
      clickBox(ck(q[0], q[1], { pointerType: "mouse" })); vgRunTimers(120); } vgFire(host, "dblclick", ck(q[0], q[1], { type: "dblclick" })); finishTween(); }).mark.concat(k0());
  tapFresh(); const a = where(2.5, 46.5), b = where(-3.7, 40.4); out.neighbours = spyTap(() => { tapAt("touch", 7, a[0], a[1]); vgRunTimers(150);
    tapAt("touch", 8, b[0], b[1]); finishTween(); }).mark.concat(k0());
  return out; });
// the idle spin goes on after a tap
T("tap_spin", () => { tapFresh(); _wlg.spin = true; _wlg.vis = true; wlgSpinGo(); vgFrames(3, 40); const q = where(2.5, 46.5);
  const n = spyTap(() => tapAt("touch", 5, q[0], q[1])); const a = [n.mark, _wlg.spin, !!_wlg.raf];
  const lon0 = _wlg.ctr.lon; vgFrames(30, 16); return a.concat([_wlg.ctr.lon !== lon0]); });
// mid tween: the press stops it where it is; the tap marks what is under the finger on the frame shown
T("tap_tween", () => { tapFresh(); wlgZoomBy(2, 342, 240, true); vgFrames(4, 16); const k0 = _wlg.k, mid = !!_wlg.tw, q = where(2.5, 46.5);
  const n = spyTap(() => tapAt("touch", 5, q[0], q[1])); vgRunTimers(1000);
  return [mid, k0 > 1 && k0 < 2, n.mark, r6(_wlg.k) === r6(k0), !!_wlg.tw]; });
// (review pass 1, M22) a real wheel zoom (wlgZoomBy, not wlgGestureFrame alone: k and the centre change first, the
// old frame shown scaled by CSS), then a click on Mallorca where it shows: ES, read off lastView under the transform;
// a reading off the new view (wlgView) under the same transform finds another place there (Algeria: the case tells
// them apart)
T("gesture_real", () => { const m = [2.95, 39.6]; tapFresh(4, { lon: m[0], lat: m[1] }); const v0 = _wlg.lastView;
  wlgZoomBy(1.25, BOX.w - 40, BOX.h - 40, false); const g = { ..._wlg.gest }, p = globeProject(m[0], m[1], v0), S = [p[0] * g.s + g.tx, p[1] * g.s + g.ty];
  const nv = wlgView(BOX.w, BOX.h), q = globeInverse((S[0] - g.tx) / g.s, (S[1] - g.ty) / g.s, nv), u = q && vgUnitAt(vgLayerNow(_wlg.lvl), q);
  const n = spyTap(() => tapAt("mouse", 1, S[0], S[1]));
  const out = { mark: n.mark, view: _wlg.lastView === v0, s: r6(_wlg.gest.s), k: r6(_wlg.k), lvl: _wlg.lvl, viaNewView: u ? wlgFlatCode(u.code) : null };
  vgRunTimers(1000); out.rest = [r6(_wlg.gest.s), _wlg.lastView !== v0]; return out; });
// desktop hover (B1-1c, 5): a mouse over markable land: the pointer cursor (.wlghot) and the flat map's title for
// it (wlMapLook, renderVisited's own colour callback); the sea: neither; at most one hit test an animation frame
const hovMove = (x, y, o) => vgFire(_wlg.box, "pointermove", Object.assign({ pointerType: "mouse", buttons: 0, clientX: x, clientY: y, target: _wlg.cv }, o || {}));
const hovState = () => [_wlg.box.classList.contains("wlghot"), _wlg.box.getAttribute("title")];
T("hover_title", () => { tapFresh(); const out = {}, at = (lon, lat) => { const q = where(lon, lat); hovMove(q[0], q[1]); const a = hovState(); vgFrames(1, 16); return [a, hovState()]; };
  wishlist.add("FR"); saveWishlist(); renderVisited();
  out.fr = at(2.5, 46.5); out.es = at(-3.7, 40.4); out.pe = at(-75, -10); out.de = at(10.5, 51); out.sea = at(-30, 40);
  visitMode = "wishlist"; out.esWant = at(-3.7, 40.4)[1]; visitMode = "visited";
  visited = new Set(["GB-SCT"]); saveVisited(); renderVisited(); out.uk = at(-1.5, 52.5)[1];
  out.leave = (vgFire(_wlg.box, "pointerleave", { pointerType: "mouse", target: _wlg.box }), hovState()); return out; });
T("hover_raf", () => { tapFresh(); let n = 0; const real = wlgHit; wlgHit = function () { n++; return real.apply(this, arguments); };
  try { const q = where(2.5, 46.5); for (let i = 0; i < 5; i++) hovMove(q[0] + i, q[1]); const before = n; vgFrames(1, 16); const one = n; vgFrames(3, 16); return [before, one, n, hovState()[0]]; }
  finally { wlgHit = real; } });
T("hover_never", () => { tapFresh(); const out = {}, q = where(2.5, 46.5); let n = 0; const real = wlgHit; wlgHit = function () { n++; return real.apply(this, arguments); };
  try { hovMove(q[0], q[1]); vgFrames(1, 16); out.on = hovState()[0];
    // a mouse drag: off at its first move with a button down, no hit test while it lasts
    down("mouse", 1, q[0], q[1]); n = 0; hovMove(q[0] + 5, q[1], { buttons: 1 }); move("mouse", 1, q[0] + 5, q[1]); vgFrames(2, 16); out.drag = [hovState(), n];
    up("mouse", 1, q[0] + 5, q[1]); vgRunTimers(300);
    // a finger or a pen (hovering) never
    tapFresh(); n = 0; hovMove(q[0], q[1], { pointerType: "touch" }); hovMove(q[0], q[1], { pointerType: "pen" }); vgFrames(2, 16); out.touch = [hovState(), n];
  } finally { wlgHit = real; } return out; });
// a click marks and the title says so at once (no move needed); the spin turning the globe under a still mouse
// updates it after the frame it paints
T("hover_after", () => { tapFresh(); const out = {}, q = where(2.5, 46.5); hovMove(q[0], q[1]); vgFrames(1, 16); out.before = hovState()[1];
  clickBox(ck(q[0], q[1], { pointerType: "mouse" })); out.after = hovState()[1];
  let n = 0; const real = wlgHit; wlgHit = function () { n++; return real.apply(this, arguments); };
  try { wlgPaint(true); out.paint = n; vgFrames(1, 16); out.frame = n; } finally { wlgHit = real; }
  vgFire(_wlg.box, "pointerleave", { pointerType: "mouse", target: _wlg.box }); n = 0; wlgPaint(true); vgFrames(1, 16); out.left = n; vgRunTimers(300); return out; });
// the ✓ Been / ★ Want switch under a still mouse: the title follows after a frame (wlgShow asks for it)
T("hover_mode", () => { tapFresh(); const q = where(-3.7, 40.4); hovMove(q[0], q[1]); vgFrames(1, 16); const a = hovState()[1];
  visitMode = "wishlist"; renderVisited(); vgFrames(1, 16); const b = hovState()[1]; visitMode = "visited"; renderVisited(); vgFrames(1, 16);
  return [a, b, hovState()[1]]; });
// the flat map's look, by your marks (renderVisited's colour callback, unchanged)
T("map_look", () => { visited = new Set(["FR", "GB-ENG"]); wishlist = new Set(["FR", "PE"]); const f = (iso, name) => wlMapLook({ properties: { iso, name } });
  const out = [f("FR", "France"), f("GB", "United Kingdom"), f("PE", "Peru"), f("ES", "Spain")]; visitMode = "wishlist"; out.push(f("ES", "Spain").title); visitMode = "visited";
  return out; });
// B1-2 Task 13b: a marked Caribbean Netherlands (BQ). world.geojson has no BQ shape, so 'lo' has no BQ unit; at k 1
// its dot is at countryCentroids' BQ point, the one drawMap dots on the flat map. vgTinyDots holds it there, it is
// drawn on the canvas once, wlgHit reads it as "BQ", and a tap takes BQ off: the tap's repaint (exact) covers the old
// dot. Unmarked: no dot, and the same tap marks nothing (the sea there). On 'mid' (k 2) its dot is where it was before
// Task 13b: at 'mid''s own BQ unit's centre (d3's centroid of its 50m shape, [-68.2843, 12.2219]), not at
// countryCentroids' point, and it is the only dot drawn
const bqC = () => countryCentroids().BQ;
const bqDots = () => { const l = vgLayerNow(_wlg.lvl); return vgTinyDots(_wlg.lastView, l, vgColorsFor(l, _wlg.marks)).filter((d) => d.code === "BQ"); };
const nearQ = (a, q) => Math.hypot(a.x - q[0], a.y - q[1]) < 1e-6;
T("bq_lo_dot", () => { const c = bqC(), ctr = { lon: c[0] + 6, lat: c[1] + 4 }, out = {};
  out.tap = exact(() => { tapFresh(1, ctr); visited.add("BQ"); saveVisited(); renderVisited(); const q = where(c[0], c[1]);
      out.lvl = _wlg.lvl; out.unit = vgLayerNow("lo").units.has("BQ"); out.flat = placeSpans().BQ >= 0;
      out.dot = bqDots().map((d) => [nearQ(d, q), d.rad, d.c.join()]); out.drawn = drawnDots().filter((d) => nearQ(d, q)).map((d) => d.c); out.all = drawnDots().length;
      out.hit = wlgHit(q[0], q[1]); },
    () => { const q = where(c[0], c[1]); tapAt("touch", 5, q[0], q[1]); });
  out.off = [visited.has("BQ"), bqDots().length];
  tapFresh(1, ctr); const q = where(c[0], c[1]);
  out.unmarked = { dots: bqDots().length, drawn: drawnDots().filter((d) => nearQ(d, q)).length, hit: wlgHit(q[0], q[1]),
    mark: spyTap(() => tapAt("touch", 6, q[0], q[1])).mark, lists: lists() };
  tapFresh(); return out; });
T("bq_mid_unchanged", () => { const c = bqC(); tapFresh(2, { lon: c[0] + 1, lat: c[1] }); visited = new Set(["BQ"]); wishlist = new Set();
  saveVisited(); saveWishlist(); renderVisited(); const u = vgLayerNow(_wlg.lvl).units.get("BQ"), q = where(u.c[0], u.c[1]), p = where(c[0], c[1]);
  const out = { lvl: _wlg.lvl, c: u.c.map((x) => +x.toFixed(4)), dots: bqDots().map((d) => nearQ(d, q)), drawn: drawnDots().map((d) => [nearQ(d, q), d.rad, d.c]),
    notCentroid: Math.hypot(q[0] - p[0], q[1] - p[1]) > 0.1, hit: wlgHit(q[0], q[1]) };
  tapFresh(); return out; });
T("errors1t", () => vgErrors.slice());
"""
J1t = jsc_json("{" + PRE5 + LAYERS5 + HELP5 + HELP7 + HELP1C + HELP1T + DRV1C_TAP + "}", SUBS5, timeout=300)
results.append(ok("error" not in J1t and not [k for k, v in J1t.items() if isinstance(v, dict) and "error" in v],
                  "B1-1c: jsc ran every tap case %s" % ({k: v for k, v in J1t.items() if isinstance(v, dict) and "error" in v} or J1t.get("error", ""))))
G1t = lambda k: J1t.get(k) if J1t.get(k) is not None else {}
tt = G1t("tap_touch")
results.append(ok(isinstance(tt, dict) and tt.get("up") == [] and (tt.get("tap") or {}).get("mark") == ["FR"] and (tt.get("tap") or {}).get("render") == 1
                  and tt.get("after") == [["DE", "JP"], ["PE"]] and tt.get("compat") == [] and tt.get("mouseLater") == ["FR"]
                  and tt.get("end") == [["DE", "FR", "JP"], ["PE"]],
                  "a finger's tap on France (Been on) marks nothing on its pointerup and once on its click: one "
                  "toggleMapMark('FR'), one renderVisited, FR off; more clicks after it (touch, none or \"mouse\" within 800 ms "
                  "of the lift, pen, firesTouchEvents) find no tap and mark nothing; a mouse's click later does %s" % tt))
tck = G1t("tap_click_kinds")
results.append(ok(tck == {"mouseTyped": ["FR"], "untyped": ["FR"], "fling": [], "next": ["FR"], "late": [], "far": [], "lists": [["DE", "FR", "JP"], ["PE"]],
                         "mouseAfter": ["FR", "ES"]},
                  "review pass 1: one tap is one toggle whatever its click says it is (\"mouse\" twice, or no pointerType); a tap "
                  "with no click (it stopped a fling) marks nothing and the next tap marks once; a touch click 900 ms after "
                  "the lift or 30 px from it marks nothing; review pass 2: a mouse's click 300 ms after a finger's tap (a "
                  "touch laptop) is the mouse's and marks %s" % tck))
tmo = G1t("tap_mouse")
results.append(ok(isinstance(tmo, dict) and tmo.get("up") == [] and (tmo.get("click") or {}).get("mark") == ["FR"] and (tmo.get("click") or {}).get("render") == 1
                  and tmo.get("after") == [["DE", "JP"], ["PE"]] and tmo.get("plain") == ["FR"] and tmo.get("end") == [["DE", "FR", "JP"], ["PE"]],
                  "a mouse marks on its click, never its pointerup; Safari's click (no pointerType) too %s" % tmo))
results.append(ok(G1t("tap_pen") == [[], ["FR"], 1, [["DE", "JP"], ["PE"]]],
                  "a pen's tap marks on its click (never its pointerup), once: a second pen click finds no tap %s" % G1t("tap_pen")))
results.append(ok(G1t("tap_want") == [["ES"], [["DE", "FR", "JP"], ["ES", "PE"]]], "★ Want to go on: a tap on Spain adds it to the wishlist %s" % G1t("tap_want")))
results.append(ok(G1t("tap_uk") == [["GB"], ["FR"], ["GB"], ["FR", "GB"]],
                  "a Been Scotland: a tap on England toggles the UK whole (every UK mark off, toggleMapMark's rule); again, GB on %s" % G1t("tap_uk")))
results.append(ok(G1t("tap_sea") == [[], 0, [["DE", "FR", "JP"], ["PE"]]], "a tap or click on the sea marks nothing and renders nothing %s" % G1t("tap_sea")))
results.append(ok(G1t("tap_scroll") == [["FR"], [[0, 40]]],
                  "the first mark opens the 'Save this map' line above the map: the page scrolls by what the map moved (40 px), "
                  "as the flat map's tap %s" % G1t("tap_scroll")))
ng = G1t("no_gesture")
results.append(ok(ng == {"side": [], "dragTap": [["FR"], True], "page": [], "cancel": [], "pageUp": [["FR"], "page", {"dLon": 0, "dLat": 0}], "pageCancel": [],
                         "sideDown": [], "flick": [], "pinch": [], "pinchLast": [], "mouseDrag": [],
                         "outside": [], "mapView": [], "tiny": ["FR"], "roll5": ["FR"], "roll7": ["FR"], "move9": [[], True],
                         "fsRoll5": [["FR"], {"dLon": 0, "dLat": 0}], "fsMove9": [[], True], "mouse4": [[], True]},
                  "gestures never mark, a touch click after each included: a sideways drag, a page scroll (cancelled), a "
                  "cancelled press, sideways-then-down, a flick, a pinch and its last finger, a mouse drag and its click, a click "
                  "outside the box or in Map view; review pass 1: zoomed in (k 2) a finger that rolls (2, 1), 5 or 7 px is a tap "
                  "and marks once, 9 px turns the globe and marks nothing; in full screen 5 px marks (nothing turned), 9 px "
                  "turns; a mouse's 4 px is a drag (3 px, spec 4); review pass 2: at k 1 a finger lifted after 10 px down (the "
                  "page's way, never panned: no pointercancel) is a tap and marks once, nothing turned, and cancelled there "
                  "nothing; a tap 100 ms after a sideways drag marks once (its press forgets the drag's click to eat) %s" % ng))
sy = G1t("stays")
results.append(ok(isinstance(sy, dict) and all(isinstance(sy.get(c), dict) and sy[c].get("same") is True and sy[c].get("paints") == [] and sy[c].get("sameOps") is True
                                               and sy[c].get("added") is True and sy[c].get("frLand") is True and sy[c].get("deGreen") == "rgb(10,125,40)"
                                               and sy[c].get("mark") == ["FR"] for c in ("k1", "k4", "fs1"))
                  and [sy[c]["a"]["lvl"] for c in ("k1", "k4", "fs1")] == ["lo", "mid", "mid"],
                  "the view stays put (k 1 'lo', k 4 'mid', full screen 1248x732 k 1 'mid'): centre, k, level, transform, data-drawn, "
                  "the view and projection time, the canvas the same after the tap and after its timers, nothing scheduled; no "
                  "wlgPaint: the frame on screen drawn on (its ops appended), France in the land colour, Germany's green "
                  "kept %s" % sy))
tx = G1t("tap_exact")
EXACT = {"k1": (["FR"], "lo", [1368, 960], False), "k4": (["FR"], "mid", [1368, 960], False), "fs": (["DE"], "mid", [2496, 1464], False),
         "fsFR": (["FR"], "mid", [2496, 1464], False),
         "spin": (["FR"], None, [1560, 915], True), "wheel": (["FR"], None, [1368, 960], False), "dot": (["MT"], None, [1368, 960], False),
         "uk1": (["GB"], "mid", [1368, 960], False), "uk2": (["GB"], "mid", [1368, 960], False)}
for c, (mk, lvl, cvs, low) in EXACT.items():
    r = tx.get(c) if isinstance(tx, dict) else None
    good = (isinstance(r, dict) and r.get("mark") == mk and r.get("paints") == [] and r.get("sameOps") is True and r.get("kept") is True
            and r.get("bad") == [] and r.get("outside") == 0 and r.get("whole") is False and r.get("clears", 0) >= 1 and r.get("rects", 0) >= 1
            and r.get("overlap") == 0 and r.get("clears") == r.get("rects")
            and r.get("shapes", 0) + r.get("dots", 0) >= 1 and r.get("few") is True and r.get("cv") == cvs and r.get("low") is low
            and (lvl is None or r.get("lvl") == lvl))
    results.append(ok(good, "review pass 1 (8: speed): a tap's repaint (%s) exact: inside its rects every subpath a full paint of that "
                            "frame draws there, in its order, styles and transform, nothing else; every changed outline and dot "
                            "inside one rect; the frame's own ops appended (no whole clear, no wlgPaint, view and projection time "
                            "kept); under a quarter of a full paint's shapes; review pass 2: no rect touching, inside or across another "
                            "(each cleared once) %s" % (c, r)))
sp, wh = (tx.get("spin") or {}) if isinstance(tx, dict) else {}, (tx.get("wheel") or {}) if isinstance(tx, dict) else {}
results.append(ok(sp.get("hair") is True and (tx.get("k1") or {}).get("hair") is False
                  and (tx.get("uk1") or {}).get("codes") == NATIONS and (tx.get("uk2") or {}).get("codes") == NATIONS and (tx.get("dot") or {}).get("dots", 0) >= 1,
                  "... the spin's moving frame (full screen: the low canvas) repainted with its own hairlines; a Been Scotland "
                  "(the UK green whole) with England tapped repaints all four nations, again all four; Malta's old dot "
                  "covered %s"
                  % {c: (tx.get(c) or {}).get("codes") for c in ("spin", "uk1", "uk2", "dot")} if isinstance(tx, dict) else tx))
sm = (tx.get("same") or {}) if isinstance(tx, dict) else {}
results.append(ok(sm.get("mark") == ["FR"] and sm.get("paints") == [] and sm.get("sameOps") is True and sm.get("clears") == 0 and sm.get("rects") == 0
                  and sm.get("codes") == [] and tx.get("sameLists") == [["DE", "FR", "JP"], ["FR", "PE"]],
                  "★ Want to go on, a tap on a Been France: on the wishlist, its colour unchanged (Been wins), nothing drawn %s" % sm))
co = G1t("clip_order")
results.append(ok(isinstance(co, dict) and co.get("full") == ["rgb(1,1,1)", "rgb(2,2,2)"] and co.get("clip") == co.get("full"),
                  "review pass 1: clip mode keeps a colour's place when none of its units reach the rects (a far unit first "
                  "in its colour): the fills in the full paint's order %s" % co))
fl = G1t("flat_lazy")
results.append(ok(fl == {"tap": 0, "marks": "DE,JP", "toMap": 1, "drewFR": False, "mapRender": 1, "again": 0, "first": 1, "next": 0},
                  "in Globe view a tap's render leaves the hidden flat map as drawn (no drawMap); Map view draws it once, as the "
                  "marks stand (FR off); a render in Map view always draws it; Map again with nothing changed draws nothing; "
                  "the first render draws it, in Globe view too %s" % fl))
qt = G1t("quick_taps")
results.append(ok(qt == {"twice": ["FR", "FR", 1, False, "DE,FR,JP"], "clicks": ["FR", "FR", 1, False], "neighbours": ["FR", "ES", 1, False]},
                  "no double-tap or double-click zoom: two quick taps on France (200 ms, 4 px) toggle it twice; two clicks and the "
                  "dblclick after them toggle it twice; quick taps on France then Spain mark each; k stays 1, no tween %s" % qt))
ts = G1t("tap_spin")
results.append(ok(ts == [["FR"], True, True, True], "the idle spin goes on after a tap %s" % ts))
tw = G1t("tap_tween")
results.append(ok(tw == [True, True, ["FR"], True, False],
                  "mid tween: the press stops it where it is (k kept), the tap marks France as the frame shows it %s" % tw))
gr = G1t("gesture_real")
results.append(ok(isinstance(gr, dict) and {k: v for k, v in gr.items() if k != "viaNewView"} == {"mark": ["ES"], "view": True, "s": 1.25, "k": 5, "lvl": "mid", "rest": [1, True]}
                  and gr.get("viaNewView") != "ES",
                  "review pass 1 (M22): a real wheel zoom (wlgZoomBy x1.25 at k 4: k and the centre change first, the old frame "
                  "scaled by CSS), then a click on Mallorca where it shows: ES, the frame and its transform kept until the "
                  "rest redraw; a reading off the new view under that transform finds somewhere else there %s" % gr))
ht = G1t("hover_title")
results.append(ok(isinstance(ht, dict) and ht.get("fr") == [[False, None], [True, "France — been ✓ and want to go again ★"]]
                  and ht.get("es") == [[True, "France — been ✓ and want to go again ★"], [True, "Spain — click to mark been"]]
                  and (ht.get("pe") or [0, 0])[1] == [True, "Peru — want to go ★ (click to remove)"]
                  and (ht.get("de") or [0, 0])[1] == [True, "Germany — been ✓ (click to remove)"]
                  and (ht.get("sea") or [0, 0])[1] == [False, None] and ht.get("esWant") == [True, "Spain — click to mark want to go"]
                  and ht.get("uk") == [True, "United Kingdom — been ✓ (click to remove)"] and ht.get("leave") == [False, None],
                  "desktop hover: over markable land after the frame (not before), the pointer cursor (.wlghot) and the flat map's "
                  "title (both, been, want, click to mark been / want to go; a Been Scotland makes the UK's 'been'); the sea and "
                  "leaving the box: neither %s" % ht))
hr = G1t("hover_raf")
results.append(ok(hr == [0, 1, 1, True], "five moves in a frame: one hit test, after the frame, none in the frames after %s" % hr))
hn = G1t("hover_never")
results.append(ok(hn == {"on": True, "drag": [[False, None], 0], "touch": [[False, None], 0]},
                  "never during a mouse drag (off at its first move with a button down, no hit test), never for a finger or "
                  "a pen %s" % hn))
ha = G1t("hover_after")
results.append(ok(ha == {"before": "France — been ✓ (click to remove)", "after": "France — click to mark been", "paint": 0, "frame": 1, "left": 0},
                  "a click marks and the title follows at once; a paint under a still mouse updates it after its frame (one hit "
                  "test), none once the mouse left %s" % ha))
hm = G1t("hover_mode")
results.append(ok(hm == ["Spain — click to mark been", "Spain — click to mark want to go", "Spain — click to mark been"],
                  "review pass 1: the ✓ Been / ★ Want switch under a still mouse: the title follows after a frame %s" % hm))
ml = G1t("map_look")
results.append(ok(ml == [{"fill": "#0a7d28", "cls": "been both", "title": "France — been ✓ and want to go again ★"},
                         {"fill": "#0a7d28", "cls": "been", "title": "United Kingdom — been ✓ (click to remove)"},
                         {"fill": "#d9480f", "cls": "want", "title": "Peru — want to go ★ (click to remove)"},
                         {"fill": "#e0e4e8", "title": "Spain — click to mark been"}, "Spain — click to mark want to go"],
                  "wlMapLook: the flat map's colours, classes and titles by your marks, word for word as before %s" % ml))
bq = G1t("bq_lo_dot")
bqt = (bq.get("tap") or {}) if isinstance(bq, dict) else {}
results.append(ok(isinstance(bq, dict) and bq.get("lvl") == "lo" and bq.get("unit") is False and bq.get("flat") is False
                  and bq.get("dot") == [[True, 4, "10,125,40"]] and bq.get("drawn") == ["rgb(10,125,40)"] and bq.get("all") == 1 and bq.get("hit") == "BQ"
                  and bqt.get("mark") == ["BQ"] and bqt.get("lvl") == "lo" and bqt.get("codes") == ["BQ"] and bqt.get("dots") == 1 and bqt.get("shapes") == 1
                  and bqt.get("bad") == [] and bqt.get("outside") == 0 and bqt.get("paints") == [] and bqt.get("kept") is True and bqt.get("whole") is False
                  and bqt.get("overlap") == 0 and bqt.get("clears") == bqt.get("rects") and bqt.get("rects", 0) >= 1
                  and bq.get("off") == [False, 0]
                  and bq.get("unmarked") == {"dots": 0, "drawn": 0, "hit": None, "mark": [], "lists": [["DE", "FR", "JP"], ["PE"]]},
                  "B1-2 Task 13b (bq_lo_dot): a Been Caribbean Netherlands at k 1 on 'lo' (no BQ unit there, no flat-map shape): "
                  "vgTinyDots holds its dot at countryCentroids' BQ point (drawMap's), radius 4, Been green, drawn once (the only "
                  "dot); wlgHit there is BQ and a finger's tap takes it off, the old dot repainted exactly (one rect each, nothing "
                  "else drawn, no wlgPaint; its one shape in the mark's colour is that dot: no BQ unit); unmarked: no dot, the "
                  "same tap marks nothing %s" % bq))
bm = G1t("bq_mid_unchanged")
results.append(ok(bm == {"lvl": "mid", "c": [-68.2843, 12.2219], "dots": [True], "drawn": [[True, 4, "rgb(10,125,40)"]], "notCentroid": True, "hit": "BQ"},
                  "B1-2 Task 13b (bq_mid_unchanged): on 'mid' (k 2) a Been BQ's dot is where it was: at 'mid''s own BQ unit's "
                  "centre [-68.2843, 12.2219] (not countryCentroids' point), the only dot drawn, and a tap there is BQ %s" % bm))
rv1c = (re.search(r"^function renderVisited\(\).*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok('drawMap("visitedMap", wlMapLook, "Your travel map");' in rv1c and "f.properties.name" not in rv1c,
                  "renderVisited draws the flat map with wlMapLook (its colour callback, moved out word for word; drawMap untouched)"))
ws1c = (re.search(r"^function wlgShow\(\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
fc1c = (re.search(r"^function wlgFlatCode\(code\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok("wlgFlatSet();" in ws1c and "wlgFlatSet()" in fc1c and "new Set(" not in fc1c,
                  "the flat map's code set (wlgFlatSet) is made when the globe is shown, not on the first tap"))
results.append(ok(re.search(r"\.wlglobe\.wlghot \{ cursor: pointer; \}\n\.wlglobe\.wlgdragging \{ cursor: grabbing; \}", CSS),
                  "styles.css: .wlglobe.wlghot is the pointer cursor, just before the drag's grabbing (a drag wins)"))
results.append(ok(G1t("errors1t") == [], "no timer or frame callback threw %s" % G1t("errors1t")))
fl = (re.search(r'\$\("visitedMap"\)\.addEventListener\("click", \(e\) => \{.*?\n  \}\);', bvs, re.S) or [""])[0]
wtm = (re.search(r"^function wlTapMark\(iso\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok(fl and 'const p = e.target.closest("path");' in fl and 'if (iso && iso !== "-99") wlTapMark(iso);' in fl and "toggleMapMark" not in fl
                  and wtm and "toggleMapMark(iso); renderVisited();" in wtm and "window.scrollBy(0, dy)" in wtm
                  and "map.getBoundingClientRect().top" in wtm,
                  "the flat map's click marks through wlTapMark, the helper the globe's tap shares (toggleMapMark, renderVisited, "
                  "the scroll by what the map moved): its behaviour unchanged"))
results.append(ok(bvs.count('addEventListener("click", wlgClick)') == 1
                  and bvs.index('addEventListener("click", wlgEatClick, true)') < bvs.index('addEventListener("click", wlgClick)'),
                  "buildVisited: the globe's click listener, bubble phase on #visitedMap (after the capture-phase eater), added once"))

# --- Task 8: the share image with one or two globes ---------------------------------------
dv = (re.search(r"^async function downloadVisitedImage\(.*?^\}", APP, re.M | re.S) or [""])[0]
SG17 = (re.search(r"^function wlgShareGlobes\(.*?^\}", APP, re.M | re.S) or [""])[0]
WAIT17 = 'if (globe) await Promise.all([vgLayer("lo"), vgLayer("mid").catch(() => null)]);'
results.append(ok('orientation === "story" && wlView() === "globe"' in dv
                  and '"wandergrade-wander-list-story-globe.png"' in dv
                  and '"wandergrade-wander-list-story.png"' in dv and '"wandergrade-wander-list-map.png"' in dv
                  and "buildVisitedShareSVG(orientation, SHARE_PINS, globe)" in dv
                  and WAIT17 in dv and dv.index(WAIT17) < dv.index("drawImage(img") < dv.index("wlgShareGlobes(") < dv.index("fitFlagRows("),
                  "downloadVisitedImage: Globe view's story waits for 'lo' and 'mid' (a failed 'mid' is null: the globes draw "
                  "from 'lo'), then gets the globes (after the SVG, before the flags) and a -globe file name; Map view's image "
                  "and names as before"))
# B1-3 Task 17: the story's globes are vector, drawn straight into the card at SHARE_SCALE: no 2x copy, no specks
results.append(ok(not re.search(r"\b(SHARE_GLOBE_SCALE|wlgSpecks|wlgDots|_wlgSpecks)\b", APP)
                  and SG17 and "globeDraw(ctx.canvas," in SG17 and "drawImage(" not in SG17 and 'createElement("canvas")' not in SG17
                  and "imageSmoothingQuality" not in SG17,
                  "B1-3 Task 17: no SHARE_GLOBE_SCALE, wlgSpecks, wlgDots or _wlgSpecks left; wlgShareGlobes draws into the "
                  "story's own canvas (no offscreen canvas, no stretched copy)"))

DRIVER8 = r"""
worldGeo = JSON.parse(read(WORLD_PATH));
var R = {};
function T(n, f) { try { R[n] = f(); } catch (e) { R[n] = { ERR: String(e) + " " + (e.stack || "").split("\n").slice(0, 3).join(" | ") }; } }
const C = countryCentroids(), P = (isos) => isos.map((i) => C[i]);
const far = (pts, cs) => Math.max(...pts.map((p) => Math.min(...cs.map((c) => Math.acos(Math.max(-1, Math.min(1, tgVec(p).reduce((s, v, k) => s + v * tgVec([c.lon, c.lat])[k], 0)))) / G_RAD))));
T("split_empty", () => wlgSplit([]));
T("split_europe", () => wlgSplit(P(["FR", "DE", "IT", "ES", "PT"])).length);
T("split_one_centre", () => { const pts = P(["FR", "DE", "IT", "ES", "PT"]), c = wlgSplit(pts)[0];
  let b = 180; for (let la = 20; la <= 70; la += 0.1) for (let lo = -30; lo <= 40; lo += 0.1) b = Math.min(b, far(pts, [{ lon: lo, lat: la }]));
  const m = pts.map(tgVec).reduce((a, v) => [a[0] + v[0], a[1] + v[1], a[2] + v[2]], [0, 0, 0]), mid = { lon: Math.atan2(m[1], m[0]) / G_RAD, lat: Math.atan2(m[2], Math.hypot(m[0], m[1])) / G_RAD };
  return [c.lon, c.lat, far(pts, [c]), b, far([[mid.lon, mid.lat]], [c])]; });
T("split_three", () => { const pts = P(["US", "FR", "JP"]), cs = wlgSplit(pts); return [cs.length, far(pts, cs), cs[0].lon < cs[1].lon]; });
T("split_ring", () => { const pts = [...Array(12)].map((_, k) => [-180 + 30 * k, 0]), cs = wlgSplit(pts); return [cs.length, far(pts, cs)]; });
T("split_world", () => { const pts = P(["IS","NO","AR","ZA","AU","JP","US","BR","IN","EG","NZ","CA","MX","TH","KE","PE","RU","CL","MA","FJ"]), cs = wlgSplit(pts); return far(pts, cs); });
T("split_fast", () => { const pts = P(Object.keys(C).filter((i) => i !== "AQ" && i !== "-99").slice(0, 200)), t = Date.now(), cs = wlgSplit(pts); return [Date.now() - t, far(pts, cs)]; });
T("split_all", () => { const pts = P(Object.keys(C).filter((i) => i !== "AQ" && i !== "-99")), cs = wlgSplit(pts); return [pts.length, cs.length, far(pts, cs)]; });
T("split_dateline", () => { const pts = P(["FJ", "NZ", "TO", "WS"]), cs = wlgSplit(pts); return [cs.length, far(pts, cs)]; });
T("layout", () => [wlgShareLayout([{ lon: 0, lat: 0 }]), wlgShareLayout([{ lon: -90, lat: 10 }, { lon: 100, lat: 10 }])]);
const AQM = 'fill="rgba(148,163,184,.10)"';
T("split_variants", () => { const o = {};
  for (const [k, isos] of Object.entries({ usOnly: ["US", "CA", "MX", "AU"], ukSpainThai: ["GB", "ES", "FR", "TH", "AU"], eu1: ["FR", "DE", "IT", "ES", "PT", "GR"] })) {
    const pts = P(isos), cs = wlgSplit(pts); o[k] = [cs.length, Math.round(far(pts, cs))]; }
  return o; });
T("svg_globe_noaq", () => { visited = new Set(["FR"]); wishlist = new Set(["PE"]); const s = buildVisitedShareSVG("story", true, true).svg;
  return { medal: s.includes(AQM), anyPath: (s.match(/<path/g) || []).length }; });
T("svg_globe_aqwant", () => { visited = new Set(["FR"]); wishlist = new Set(["AQ"]); const s = buildVisitedShareSVG("story", true, true).svg;
  return { medal: s.includes(AQM), anyPath: (s.match(/<path/g) || []).length, fill: (s.match(/<path d="[^"]*" fill="(#[0-9a-f]+)"/) || [])[1] }; });
T("svg_globe", () => { visited = new Set(["FR", "AQ"]); wishlist = new Set(["PE"]); const s = buildVisitedShareSVG("story", true, true).svg;
  return { paths: (s.match(/data-iso=/g) || []).length, medal: s.includes(AQM), been: s.includes('fill="#0a7d28"'), want: s.includes('fill="#f97316"'),
           anyPath: (s.match(/<path/g) || []).length, flatWant: s.includes('fill="#fb923c"'),
           wander: s.includes("WANDER LIST"), cta: s.includes("Make your own map"), pins: s.includes("#ff4d57") }; });
T("svg_flat", () => { visited = new Set(["FR", "AQ"]); wishlist = new Set(["PE"]); const s = buildVisitedShareSVG("story", true).svg, s2 = buildVisitedShareSVG("story", true, false).svg;
  return { paths: (s.match(/<path/g) || []).length, legendWant: s.includes('fill="#fb923c"'), same: s === s2, globeDots: s.includes('fill="#f97316"') }; });
T("svg_landscape", () => { const a = buildVisitedShareSVG("map", true).svg, b = buildVisitedShareSVG("map", true, true).svg; return a === b; });
T("points", () => { visited = new Set(["FR", "GB-ENG", "AQ", "ZZ"]); wishlist = new Set(["GB", "PE", "FR"]);
  return wlgSharePoints().map((m) => [m[0].join(",") === C[["FR", "GB", "PE"][0]].join(",") ? "FR" : m[0].join(",") === C.GB.join(",") ? "GB" : m[0].join(",") === C.PE.join(",") ? "PE" : "?", m.length]); });
T("globes", () => {
  // B1-3 Task 17: what downloadVisitedImage draws: each layout globe straight into the story's canvas (globeDraw on
  // ctx.canvas, the whole 1080x1920 story as the view's box, at SHARE_SCALE, tiny "zoom"), 'mid' when it is in, else 'lo'
  visited = new Set(["US", "FR", "JP"]); wishlist = new Set(); const out = {};
  const gd = globeDraw, ln = vgLayerNow, made = []; const mk0 = document.createElement;
  document.createElement = function (t) { const e = mk0.apply(this, arguments); if (t === "canvas") made.push(e); return e; };
  const canvas = { width: 4320, height: 7680 }, ctx = { canvas, drawImage() { out.drew = 1; } };
  for (const mid of [true, false]) { const calls = [];
    globeDraw = (cv, view, opts) => { calls.push({ same: cv === canvas, view, opts: Object.assign({}, opts, { colors: [...opts.colors].map(([k, c]) => k + ":" + c.join(",")).sort().join(" ") }) }); return true; };
    vgLayerNow = (n) => (n === "mid" ? (mid ? { name: "mid" } : null) : ln(n));
    let n = 0; try { n = wlgShareGlobes(ctx); } finally { globeDraw = gd; vgLayerNow = ln; }
    out[mid ? "mid" : "lo"] = { n, calls }; }
  document.createElement = mk0; out.made = made.length; out.marks = [...wlgMarks()].map(([k, c]) => k + ":" + c.join(",")).sort().join(" ");
  return out; });
print(JSON.stringify(R));
"""
r8 = jsc_run(HARNESS + "\n" + APP + "\n" + DRIVER8.replace("WORLD_PATH", json.dumps(P("public", "world.geojson"))), 180)
try:
    J8 = json.loads(r8.stdout.strip().splitlines()[-1])
except Exception:
    J8 = {}
    print("jsc output (Task 8):", r8.stdout[-1500:], r8.stderr[-1500:])
G8 = lambda k: J8.get(k) if J8.get(k) is not None else {}
errs8 = {k: v["ERR"] for k, v in J8.items() if isinstance(v, dict) and "ERR" in v}
results.append(ok(J8 and not errs8, "jsc ran every Task 8 case %s" % (errs8 or "")))
results.append(ok(G8("split_empty") == [] and G8("split_europe") == 1, "wlgSplit: nothing -> no globe; five European countries -> one globe %s %s"
                  % (G8("split_empty"), G8("split_europe"))))
oc = G8("split_one_centre")
results.append(ok(isinstance(oc, list) and len(oc) == 5 and -10 <= oc[0] <= 20 and 35 <= oc[1] <= 55 and oc[2] <= 30 and oc[4] <= 0.01,
                  "its centre: slid from the smallest circle (a 0.1° grid's best %.2f°) to their middle, the normalised "
                  "mean (%.3f° off it), with the farthest %.2f°, within 30° (wlgSlide) %s"
                  % (oc[3] if isinstance(oc, list) else -1, oc[4] if isinstance(oc, list) and len(oc) > 4 else -1,
                     oc[2] if isinstance(oc, list) else -1, oc)))
s3 = G8("split_three")
results.append(ok(isinstance(s3, list) and s3[0] == 2 and s3[1] < 80 and s3[2] is True,
                  "US, France, Japan: two globes, west first, nothing more than 80° from a centre %s" % s3))
sr = G8("split_ring")
results.append(ok(isinstance(sr, list) and sr[0] == 2 and sr[1] < 90, "a ring round the equator: two globes, nothing hidden %s" % sr))
sw = G8("split_world")
results.append(ok(isinstance(sw, (int, float)) and sw < 85, "20 countries all round the world: none past 85° on both globes (%s)" % sw))
sf = G8("split_fast")
results.append(ok(isinstance(sf, list) and sf[0] < 50 and sf[1] < 85, "200 places split in under 50 ms, none hidden on both %s" % sf))
sa = G8("split_all")
results.append(ok(isinstance(sa, list) and sa[1] == 2 and sa[2] < 85, "every centroid: two globes, the farthest %.1f° from one (%s)" % (sa[2] if isinstance(sa, list) else -1, sa)))
sd = G8("split_dateline")
results.append(ok(isinstance(sd, list) and sd[0] == 1 and sd[1] < 40, "Pacific islands across the dateline: one globe %s" % sd))
ly = G8("layout")
one_ok = isinstance(ly, list) and len(ly) == 2 and len(ly[0]) == 1 and len(ly[1]) == 2
if one_ok:
    a1, (b1, b2) = ly[0][0], ly[1]
    one_ok = ((a1["cx"], a1["cy"], a1["R"], a1["lon"], a1["lat"]) == (540, 1080, 205, 0, 0)
              and a1["cy"] + a1["R"] == b1["cy"] + b1["R"] == 1285
              and (b1["cx"], b1["cy"], b1["R"], b1["lon"]) == (305, 1090, 195, -90)
              and (b2["cx"], b2["cy"], b2["R"], b2["lon"]) == (775, 1090, 195, 100)
              and all(830 <= g["cy"] - 1.2 * g["R"] and g["cy"] + 1.2 * g["R"] <= 1352 and 0 <= g["cx"] - 1.2 * g["R"]
                      and g["cx"] + 1.2 * g["R"] <= 1080 for g in (a1, b1, b2))
              and b1["cx"] + 1.2 * b1["R"] <= b2["cx"] - 1.2 * b2["R"])
results.append(ok(one_ok, "wlgShareLayout: one globe 540/1080 R205, two at 305 and 775 R195, every disc ending at 1285 (clear "
                  "of the flags); every halo inside y 830..1352, x 0..1080, the two apart %s" % ly))
sg = G8("svg_globe")
results.append(ok(sg.get("paths") == 0 and sg.get("medal") is True and sg.get("been") and sg.get("want")
                  and sg.get("anyPath") == 1 and sg.get("flatWant") is False and sg.get("pins") is False
                  and sg.get("wander") and sg.get("cta"),
                  "the globe story's SVG: no flat country or pin; Antarctica marked, its medallion (the one path: no "
                  "globe shows it); legend dots #0a7d28 / #f97316; the rest (title, stats, CTA) as the flat story %s" % sg))
results.append(ok(G8("svg_globe_noaq") == {"medal": False, "anyPath": 0},
                  "Antarctica unmarked: no medallion on the globe story %s" % G8("svg_globe_noaq")))
aw = G8("svg_globe_aqwant")
results.append(ok(aw.get("medal") is True and aw.get("anyPath") == 1 and aw.get("fill") == "#f97316",
                  "Antarctica on the Want list: its medallion, in the globes' want colour (the legend's) %s" % aw))
sv = G8("split_variants")
results.append(ok(isinstance(sv, dict) and sv.get("usOnly", [0])[0] == 2 and sv["usOnly"][1] < 30
                  and sv.get("ukSpainThai", [0])[0] == 2 and sv["ukSpainThai"][1] < 30
                  and sv.get("eu1", [0])[0] == 1 and sv["eu1"][1] < 30,
                  "one globe only when every mark is under 60° from its centre: the US + Australia and a UK, Spain, "
                  "Thailand + Australia list get two globes, every mark well inside (not one mid-ocean globe with "
                  "them all on its rim); a European list stays one %s" % sv))
sfl = G8("svg_flat")
results.append(ok(isinstance(sfl, dict) and sfl.get("paths", 0) > 150 and sfl.get("legendWant") and sfl.get("same") is True
                  and sfl.get("globeDots") is False,
                  "the flat story is as before through the two-argument call (and globe false) %s" % sfl))
results.append(ok(G8("svg_landscape") is True, "the landscape card never takes the globes"))
pt = G8("points")
results.append(ok(isinstance(pt, list) and [x[0] for x in pt] == ["FR", "GB", "PE"] and all(x[1] >= 1 for x in pt),
                  "the split's marks: each Been and Want place once, its centroid first (England as the UK; Antarctica "
                  "and places without a centroid left out) %s" % pt))
gl = G8("globes")
def _share_calls(lvl):
    o = gl.get(lvl) or {}
    return o.get("n"), [[c.get("same"), c.get("view"), c.get("opts")] for c in (o.get("calls") or [])]
for lvl in ("mid", "lo"):
    n_, cs_ = _share_calls(lvl)
    want_cs = [[True, {"lon": v["lon"], "lat": v["lat"], "r": 195, "cx": cx, "cy": 1090, "w": 1080, "h": 1920},
                {"colors": gl.get("marks"), "level": lvl, "scale": 4, "tiny": "zoom", "slot": "share"}]
               for v, cx in zip([c[1] for c in cs_], (305, 775))] if len(cs_) == 2 else None
    results.append(ok(n_ == 2 and cs_ == want_cs and not gl.get("drew") and gl.get("made") == 0
                      and cs_[0][1]["lon"] < cs_[1][1]["lon"],
                      "wlgShareGlobes ('%s' %s): US, France, Japan: two globes, each globeDraw on the story's own canvas, view "
                      "{lon, lat, r: R, cx, cy, w: 1080, h: 1920} from wlgShareLayout (305 and 775, cy 1090, R 195, west first), "
                      "opts {colors: wlgMarks(), level, scale: SHARE_SCALE (4), tiny: \"zoom\", slot \"share\"}; no offscreen "
                      "canvas, nothing copied %s" % (lvl, "in" if lvl == "mid" else "not in (failed): 'lo'", gl.get(lvl))))


# --- Round 20b: the share image's globe centres -----------------------------------------------------
# wlgSplit picks the centres by minimax: the worst mark's angle from its globe's centre as small as it can be,
# a big place counted by the edge of its main land (wlgExtent), its edge points pulled WLG_EDGE_SLACK (15°)
# in; one globe when that worst is under WLG_ONE_MAX (45°), or under WLG_ONE_WIDE (52°) with the marks' mean
# angle WLG_ONE_MEAN (33°) or less (one wide region, not two clusters). Then each centre slides toward its
# marks' middle (wlgSlide: never past the image's worst before the slide, or out to 30°). A true point still 89° from both
# after every pull gets two opposite centres (wlgAnti). Places are taken in iso order (the same globes for
# any order), and the share image reads the split from a cache filled at idle (wlgShareSplit/wlgShareSoon).
# The shipped round 20 split is kept here, verbatim, as the reference (OLD_SPLIT: it took each place's
# centroid).
OLD_SPLIT = r"""
function oldSplit(pts) {
  if (!pts || !pts.length) return [];
  const V = pts.map(tgVec), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const arc = (ix) => {                     // [middle, span] of the shortest arc covering ix's longitudes
    const ls = ix.map((i) => pts[i][0]).sort((a, b) => a - b);
    let gap = 360 - (ls[ls.length - 1] - ls[0]), start = ls[0];
    for (let k = 1; k < ls.length; k++) if (ls[k] - ls[k - 1] > gap) { gap = ls[k] - ls[k - 1]; start = ls[k]; }
    return [tgWrap(start + (360 - gap) / 2), 360 - gap];
  };
  const centre = (ix) => {                  // cos: the cosine of its farthest point's angle
    const lon = arc(ix)[0], mlat = ix.reduce((t, i) => t + pts[i][1], 0) / ix.length;
    let best = null;
    for (let lat = -60; lat <= 60; lat += 5) {
      const c = tgVec([lon, lat]);
      let mn = 1;
      for (const i of ix) { const d = dot(c, V[i]); if (d < mn) mn = d; }
      if (!best || mn > best.cos + 1e-12 || (mn > best.cos - 1e-12 && Math.abs(lat - mlat) < Math.abs(best.lat - mlat)))
        best = { lon, lat, cos: mn };
    }
    return best;
  };
  const all = pts.map((_, i) => i), one = centre(all);
  if (arc(all)[1] <= 150 && one.cos > Math.cos(60 * G_RAD)) return [{ lon: one.lon, lat: one.lat }];
  const cuts = [];
  for (const L of new Set(pts.map((p) => p[0]))) {
    const A = [], B = [];
    for (const i of all) ((((pts[i][0] - L) % 360) + 360) % 360 < 180 ? A : B).push(i);
    if (!A.length || !B.length) continue;
    const a = centre(A), b = centre(B), va = tgVec([a.lon, a.lat]), vb = tgVec([b.lon, b.lat]);
    let worst = 0, sum = 0;                 // degrees from each point to its nearer centre
    for (const i of all) {
      const d = Math.acos(Math.min(1, Math.max(dot(va, V[i]), dot(vb, V[i])))) / G_RAD;
      if (d > worst) worst = d;
      sum += d;
    }
    cuts.push({ worst, mean: sum / all.length, a, b });
  }
  if (!cuts.length) return [{ lon: one.lon, lat: one.lat }];
  const low = Math.min(...cuts.map((c) => c.worst));
  let best = null;
  for (const c of cuts) if (c.worst <= low + 3 && (!best || c.mean < best.mean)) best = c;
  return [best.a, best.b].map((c) => ({ lon: c.lon, lat: c.lat })).sort((p, q) => p.lon - q.lon);
}
"""
results.append(ok(re.search(r"const WLG_ONE_MAX = 45, WLG_EDGE_SLACK = 15;", APP)
                  and re.search(r"const WLG_ONE_WIDE = 52, WLG_ONE_MEAN = 33, WLG_SLIDE = \[0, 30\];", APP)
                  and "function oldSplit" not in APP,
                  "the split's numbers: one globe under 45° (or under 52° with a mean of 33° or less), edges pulled "
                  "15° in, the slide never past the image's worst before it (0° more, or out to 30°)"))
_fn = lambda n: (re.search(r"^function %s\(.*?^\}" % n, APP, re.M | re.S) or [""])[0]
results.append(ok("wlgShareSplit()" in _fn("wlgShareGlobes") and "wlgSplit(" not in _fn("wlgShareGlobes")
                  and _fn("wlgShow").rstrip("}").rstrip().endswith("wlgShareSoon();")
                  and "requestIdleCallback(f, { timeout: 3000 })" in _fn("wlgShareSoon") and "setTimeout(f, 400)" in _fn("wlgShareSoon")
                  and "_wlgShare.idle = soon(marks);" in _fn("wlgShareSoon") and "_wlgShare.idle = soon(split);" in _fn("wlgShareSoon"),
                  "the share image takes its centres from wlgShareSplit's cache; wlgShow fills it at idle in two steps, "
                  "the marks then the split (requestIdleCallback, timeout 3 s; setTimeout where there's none)"))
DRIVER8B = r"""
worldGeo = JSON.parse(read(WORLD_PATH));
var R = {};
function T(n, f) { try { R[n] = f(); } catch (e) { R[n] = { ERR: String(e) + " " + (e.stack || "").split("\n").slice(0, 3).join(" | ") }; } }
const C = countryCentroids();
const ISOS = Object.keys(C).filter((i) => i !== "AQ" && i !== "-99");
const now = () => (typeof preciseTime === "function" ? preciseTime() * 1000 : Date.now());
const r1 = (v) => Math.round(v * 10) / 10;
const dotv = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const ang = (p, c) => Math.acos(Math.max(-1, Math.min(1, dotv(tgVec(p), tgVec([c.lon, c.lat]))))) / G_RAD;
// the test's own pull: e moved d degrees toward c along their great circle (null within d)
function pull(c, e, d) {
  const A = tgVec(c), B = tgVec(e), t = Math.acos(Math.max(-1, Math.min(1, dotv(A, B))));
  if (t <= d * G_RAD) return null;
  const u = t - d * G_RAD, x = [0, 1, 2].map((i) => (Math.sin(t - u) * A[i] + Math.sin(u) * B[i]) / Math.sin(t));
  return [Math.atan2(x[1], x[0]) / G_RAD, Math.atan2(x[2], Math.hypot(x[0], x[1])) / G_RAD];
}
const pulled = (m) => [m[0]].concat(m.slice(1).map((e) => pull(m[0], e, 15)).filter(Boolean));
const mAng = (m, c) => Math.max(...m.map((p) => ang(p, c)));
const worstOf = (marks, cs) => Math.max(...marks.map((m) => Math.min(...cs.map((c) => mAng(m, c)))));   // each whole on its nearer globe
// obj: the split's own measure (centroids, edges pulled 15° in); cen: centroids alone; full: edges in full;
// rim: any extent point's angle from the NEARER centre (90+ = round the back of both)
// meanC: the marks' centroids' mean angle from the nearer centre; m55: centroids past 55°; p79: true points past
// 78.8° (under the rim's stroke: globeDraw's ring, R/26 wide, starts at 0.981R)
const meas = (full, cs) => { const nr = (p) => Math.min(...cs.map((c) => ang(p, c))), cen = full.map((m) => nr(m[0]));
  return { obj: worstOf(full.map(pulled), cs), cen: worstOf(full.map((m) => [m[0]]), cs), full: worstOf(full, cs),
           rim: Math.max(...full.map((m) => Math.max(...m.map(nr)))), meanC: cen.reduce((a, b) => a + b, 0) / cen.length,
           m55: cen.filter((a) => a > 55).length, p79: full.reduce((a, m) => a + m.filter((p) => nr(p) > 78.8).length, 0),
           npts: full.reduce((a, m) => a + m.length, 0) }; };
const markOf = (iso) => wlgMarkPts([iso])[0];
const sideOf = (iso, cs) => { const m = pulled(markOf(iso)), a = cs.map((c) => mAng(m, c)); return a.indexOf(Math.min(...a)); };
const brute1 = (marks) => { let b = 180, at = null;           // the best single centre on a 1° grid, |lat| <= 60
  for (let la = -60; la <= 60; la++) for (let lo = -180; lo < 180; lo++) { const c = { lon: lo, lat: la }, w = Math.max(...marks.map((m) => mAng(m, c))); if (w < b) { b = w; at = c; } }
  return [r1(b), at]; };
const OUT = (cs) => cs.map((c) => [r1(c.lon), r1(c.lat)]);
const run = (isos) => { const full = wlgMarkPts(isos), cs = wlgSplit(full), old = oldSplit(full.map((m) => m[0])), M = meas(full, cs), O = meas(full, old);
  return { n: cs.length, cs: OUT(cs), obj: r1(M.obj), cen: r1(M.cen), full: r1(M.full), rim: r1(M.rim),
           old: { n: old.length, cs: OUT(old), obj: r1(O.obj), cen: r1(O.cen), full: r1(O.full), rim: r1(O.rim) }, _cs: cs }; };
const LIST = ["AR","AT","BS","BO","BA","BR","CA","CL","CN","CO","CZ","DO","GB-ENG","FR","DE","GR","GT","HU","IS","IT",
  "JP","MX","MA","PE","PL","PT","PR","SK","ES","SE","CH","TH","US","VN"], WANT = ["NZ", "KE", "PE"];
T("fx_a", () => { const r = run(LIST.concat(WANT));
  r.amer = [...new Set(["US","CA","MX","BR","AR","CL","PE","CO","BO","GT","DO","BS","PR"].map((i) => sideOf(i, r._cs)))];
  r.asia = [...new Set(["CN","JP","TH","VN","KE","NZ"].map((i) => sideOf(i, r._cs)))]; delete r._cs; return r; });
T("fx_b", () => { const isos = ["US","CA","MX","JP"], r = run(isos);
  r.na = [...new Set(["US","CA","MX"].map((i) => sideOf(i, r._cs)))]; r.jp = sideOf("JP", r._cs);
  r.jpOff = r1(ang(C.JP, r._cs[r.jp])); r.one = brute1(wlgMarkPts(isos).map(pulled)); delete r._cs; return r; });
T("fx_c", () => { const r = run(["FR","DE","IT","ES","PT","NL","BE","AT","CH","GR"]); delete r._cs; return r; });
T("fx_d", () => { const f = run(["FR"]), u = run(["US"]), ru = run(["RU"]);
  const fo = r1(ang(C.FR, f._cs[0])), uo = r1(ang(C.US, u._cs[0])); [f, u, ru].forEach((x) => delete x._cs); return { fr: f, frOff: fo, us: u, usOff: uo, ru }; });
// one wide region: Africa with Europe (16 Been + 4 Want), one globe; two clusters keep two
const AF = ["MA","EG","TN","ZA","KE","TZ","NA","BW","GH","SN","FR","ES","IT","GB","DE","PT","MG","ET","NO","IS"];
const capOf = (isos) => { const pm = wlgMarkPts(isos).map(pulled), X = [], Y = [], Z = [], of = [];
  for (const m of pm) { of.push(X.length); for (const p of m) { const v = tgVec(p); X.push(v[0]); Y.push(v[1]); Z.push(v[2]); } } of.push(X.length);
  const v = wlgCap(Float64Array.from(X), Float64Array.from(Y), Float64Array.from(Z), Int32Array.from(of), pm.map((_, i) => i)), c = { lon: Math.atan2(v[1], v[0]) / G_RAD, lat: Math.asin(v[2]) / G_RAD };
  return [r1(worstOf(pm, [c])), r1(pm.reduce((a, m) => a + ang(m[0], c), 0) / pm.length)]; };
T("fx_af", () => { const r = run(AF); r.cap = capOf(AF); delete r._cs; return r; });
T("fx_two", () => { const L = { b: ["US","CA","MX","JP"], usCaribEurope: ["US","MX","DO","PR","BS","CR","FR","ES","IT","GB"], europeThai: ["FR","ES","IT","GB","DE","TH"],
    brazilIberia: ["BR","AR","PT","ES"] }, out = {};
  for (const [k, isos] of Object.entries(L)) out[k] = [run(isos).n].concat(capOf(isos));
  return out; });
// nothing round the back of both, even for made-up marks the minimax can't place (two opposite centres)
T("anti", () => { const syn = [[[0,0],[60,0],[-60,0],[0,60],[0,-60]], [[120,0],[180,0],[60,0]], [[-120,0],[-60,0],[-180,0]]], cs = wlgSplit(syn);
  return [cs.length, r1(Math.max(...syn.flat().map((p) => Math.min(...cs.map((c) => ang(p, c))))))]; });
// the same places in any order: the same centres
T("order", () => { let s = 4242, diff = 0; const rnd = () => { s = (Math.imul(s, 1103515245) + 12345) >>> 0; return (s >>> 8) / 16777216; };
  for (let t = 0; t < 300; t++) { const pick = new Set(), k = 2 + Math.floor(rnd() * 60); while (pick.size < k) pick.add(ISOS[Math.floor(rnd() * ISOS.length)]);
    const l = [...pick]; if (JSON.stringify(wlgSplit(wlgMarkPts(l))) !== JSON.stringify(wlgSplit(wlgMarkPts(l.slice().reverse())))) diff++; }
  return diff; });
// wlgShareSplit's cache, and wlgShareSoon filling it at idle in two steps, the marks then the split (one
// request at a time; one step and nothing more when the centres for these marks are made)
T("cache", () => { const q = [], ric = requestIdleCallback; requestIdleCallback = (f, o) => { q.push([f, o]); return 7; };
  try {
    visited = new Set(["FR", "IT"]); wishlist = new Set(["JP"]); _wlgShare.idle = 0; _wlgShare.key = null; _wlgExt = null;
    wlgShareSoon(); wlgShareSoon(); const queued = q.length, timeout = q[0] && q[0][1] && q[0][1].timeout, before = _wlgShare.key;
    q[0][0]();
    const step1 = { queued: q.length, key: _wlgShare.key, pending: _wlgShare.idle === 7, marks: _wlgExt ? Object.keys(_wlgExt.pts).sort().join() : null };
    wlgShareSoon(); step1.again = q.length;
    q[1][0](); const filled = _wlgShare.key, done = _wlgShare.idle, a = wlgShareSplit(); a[0].lon = 999; const b = wlgShareSplit();
    const fresh = JSON.stringify(b) === JSON.stringify(wlgSplit(wlgMarkPts(["FR", "IT", "JP"])));
    wlgShareSoon(); q[2][0](); const same = { queued: q.length, idle: _wlgShare.idle };
    visited.add("US"); const c = wlgShareSplit(), again = _wlgShare.key;
    wishlist = new Set(["JP", "US"]); visited = new Set(["IT", "FR"]); const d = wlgShareSplit();
    return { queued, timeout, before, step1, filled, done, kept: b[0].lon !== 999, fresh, same, changed: again, n: [b.length, c.length], sameAsAnyOrder: JSON.stringify(c) === JSON.stringify(d) };
  } finally { requestIdleCallback = ric; } });
T("fx_e", () => { const r = run(["ES","NZ"]); delete r._cs; return r; });
// lists people have: how many globes each gets, and its worst
T("fx_real", () => { const L = { usEurope: ["US","GB","FR","IT","ES"], safariEurope: ["KE","TZ","ZA","GB","FR"], usOnly: ["US"],
    northAmerica: ["US","CA","MX"], seAsiaAu: ["TH","VN","KH","LA","MY","SG","ID","AU"], eastAsiaOceania: ["JP","KR","CN","TH","AU","NZ"],
    americas: ["MX","US","CA","BR","AR","PE"], pacific: ["AU","NZ","FJ","US"] }, out = {};
  for (const [k, isos] of Object.entries(L)) { const r = run(isos); out[k] = [r.n, r.obj, r.rim]; }
  return out; });
T("fx_f", () => { visited = new Set(); wishlist = new Set(); const calls = [];
  const gd = globeDraw; globeDraw = (cv, view) => calls.push([r1(view.lon), r1(view.lat)]);
  const ctx = { drawImage() {} }; let n = 0; try { n = wlgShareGlobes(ctx); } finally { globeDraw = gd; }
  const w = wlgCentre([], travelOrigin()); return { split: wlgSplit([]), marks: wlgSharePoints().length, n, calls, want: [r1(w.lon), r1(w.lat)] }; });
T("extents", () => { const X = {}; for (const i of Object.keys(C)) X[i] = wlgExtent(i); const pt = (iso) => X[iso] || [];
  const big = Object.keys(X).filter((i) => X[i].slice(1).some((p) => ang(p, { lon: X[i][0][0], lat: X[i][0][1] }) > 15)).sort();
  return { usAlaska: pt("US").some((p) => p[0] < -140 && p[1] > 55), usHawaii: pt("US").some((p) => p[1] < 23),
           frGuiana: pt("FR").some((p) => p[0] < -6), caNorth: pt("CA").some((p) => p[1] > 65),
           idWide: pt("ID").some((p) => p[0] < 100) && pt("ID").some((p) => p[0] > 135),
           small: ["BE","SG","KI","FJ","MT","PF","FM","BQ"].map((i) => (X[i] || []).length), none: wlgExtent("ZZ"),
           first: Object.keys(X).every((i) => X[i][0] === C[i]), far: r1(Math.max(...Object.keys(X).map((i) => Math.max(...X[i].map((p) => ang(p, { lon: X[i][0][0], lat: X[i][0][1] })))))),
           n: Object.keys(X).length, big }; });
T("pull", () => { const P = (c, e) => { const a = tgVec(c), b = tgVec(e), v = wlgPull(a, b, Math.acos(Math.min(1, dotv(a, b))), 15 * G_RAD);
    return v && [r1(Math.atan2(v[1], v[0]) / G_RAD), r1(Math.atan2(v[2], Math.hypot(v[0], v[1])) / G_RAD), r1(Math.hypot(...v) * 1e6) / 1e6]; };
  return [P([0, 0], [20, 0]), P([0, 0], [10, 0]), P([0, 0], [0, 40]), P([170, 0], [-170, 0])]; });
// the split with every edge pulled 15° in and nothing else (wlgSplit's first pass) -> { the true points' rim, the centres }
const firstPass = (full) => { const X = [], Y = [], Z = [], of = [];
  for (const m of full) { of.push(X.length); for (const p of pulled(m)) { const v = tgVec(p); X.push(v[0]); Y.push(v[1]); Z.push(v[2]); } }
  of.push(X.length);
  const cs = wlgSplitPts(Float64Array.from(X), Float64Array.from(Y), Float64Array.from(Z), Int32Array.from(of))
    .map((c) => ({ lon: Math.atan2(c[1], c[0]) / G_RAD, lat: Math.asin(Math.max(-1, Math.min(1, c[2]))) / G_RAD }));
  const m = meas(full, cs); m.cs = cs.slice().sort((p, q) => p.lon - q.lon); return m; };
// the slide never pushes the image's farthest mark out: a South America list's globe holds it, so it stays where
// the minimax put it; the other globe has room and slides toward its marks
T("fx_sa", () => { const isos = ["AR","BR","CL","PE","CO","EC","BO","UY","PY","VE","PA","CR","MX","ES","PT","IT","GY","SR","CU","MA"];
  const r = run(isos), F = firstPass(wlgMarkPts(isos)), M = meas(wlgMarkPts(isos), r._cs);
  r.pre = { cs: OUT(F.cs), obj: r1(F.obj), meanC: r1(F.meanC) }; r.meanC = r1(M.meanC); delete r._cs; return r; });
T("cap", () => { let s = 99; const rnd = () => { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff; };
  let bad = 0, worstGain = 0;
  for (let t = 0; t < 60; t++) {
    const c0 = [-180 + 360 * rnd(), -45 + 90 * rnd()], spread = 5 + 60 * rnd(), n = 2 + Math.floor(rnd() * 40), pts = [];
    while (pts.length < n) { const p = [c0[0] + (rnd() - 0.5) * 3 * spread, Math.max(-85, Math.min(85, c0[1] + (rnd() - 0.5) * 2 * spread))];
      if (ang(p, { lon: c0[0], lat: c0[1] }) <= spread) pts.push([tgWrap(p[0]), p[1]]); }
    const Xs = new Float64Array(n), Ys = new Float64Array(n), Zs = new Float64Array(n), of = new Int32Array(n + 1), ix = [];
    pts.forEach((p, i) => { const v = tgVec(p); Xs[i] = v[0]; Ys[i] = v[1]; Zs[i] = v[2]; of[i] = i; ix.push(i); }); of[n] = n;
    const v = wlgCap(Xs, Ys, Zs, of, ix), c = { lon: Math.atan2(v[1], v[0]) / G_RAD, lat: Math.asin(v[2]) / G_RAD };
    if (Math.abs(c.lat) > 59.9) continue;                       // held at 60°: not the free optimum
    const w = Math.max(...pts.map((p) => ang(p, c)));
    for (let k = 0; k < 16; k++) { const a = k * Math.PI / 8, q = { lon: c.lon + 0.05 * Math.cos(a) / Math.cos(c.lat * G_RAD), lat: c.lat + 0.05 * Math.sin(a) };
      const g = w - Math.max(...pts.map((p) => ang(p, q))); if (g > worstGain) worstGain = g; if (g > 1e-6) bad++; } }
  return { bad, worstGain }; });
T("cap_held", () => { const pts = [[0, 75], [120, 75], [-120, 75]], n = 3, Xs = new Float64Array(n), Ys = new Float64Array(n), Zs = new Float64Array(n), of = new Int32Array([0, 1, 2, 3]);
  pts.forEach((p, i) => { const v = tgVec(p); Xs[i] = v[0]; Ys[i] = v[1]; Zs[i] = v[2]; });
  const v = wlgCap(Xs, Ys, Zs, of, [0, 1, 2]); return r1(Math.asin(v[2]) / G_RAD); });
// mainland: every vertex of each place's largest polygon (countryCentroids' choice), as unit vectors, once
const LAND = {};
for (const f of worldGeo.features) { const polys = f.geometry.type === "MultiPolygon" ? f.geometry.coordinates : [f.geometry.coordinates];
  let best = null, ba = -1; for (const p of polys) { let a = 0; const r = p[0]; for (let i = 0; i < r.length - 1; i++) a += r[i][0] * r[i + 1][1] - r[i + 1][0] * r[i][1]; a = Math.abs(a); if (a > ba) { ba = a; best = r; } }
  if (best && !LAND[f.properties.iso]) LAND[f.properties.iso] = best.map(tgVec); }
// the fuzz's lists: the round 20 gate's generator (GATE: its float product loses bits, so its lists repeat every
// 306 after the 225th, about 530 different lists in 1500), the same LCG done exactly in 32 bits (1500 different),
// or the round 20b gate's (G20B: 2400 lists, xorshift seed 0x5eed2b0b; in turn 1-40 or 1-150 places at random,
// travel lists round 1-3 hubs plus up to 4 wants anywhere, and 1-4 big countries plus up to 14 others)
function FUZZ(kind) {
  let seed = 12345, s32 = 0x5eed2b0b;
  const rnd = kind === "gate" ? () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; }
    : kind === "g20b" ? () => { s32 ^= s32 << 13; s32 >>>= 0; s32 ^= s32 >>> 17; s32 ^= s32 << 5; s32 >>>= 0; return s32 / 4294967296; }
    : () => { seed = (Math.imul(seed, 1103515245) + 12345) >>> 0; return (seed >>> 8) / 16777216; };
  const pickN = (k) => { const s = new Set(); while (s.size < k) s.add(ISOS[Math.floor(rnd() * ISOS.length)]); return [...s]; };
  const clustered = () => { const hubs = ["FR","US","TH","BR","ZA","JP","AU","MX","EG","IN","PE","DE","KE","CN","AR","TR","ID","CA","RU","MA","NZ","CL","VN","ES","GB"];
    const nr = 1 + Math.floor(rnd() * 3), out = new Set();
    for (let r = 0; r < nr; r++) { const h = C[hubs[Math.floor(rnd() * hubs.length)]], rad = 8 + rnd() * 35, k = 1 + Math.floor(rnd() * 20);
      const near = ISOS.filter((i) => ang(C[i], { lon: h[0], lat: h[1] }) <= rad);
      for (let j = 0; j < k && near.length; j++) out.add(near[Math.floor(rnd() * near.length)]); }
    const w = Math.floor(rnd() * 5); for (let j = 0; j < w; j++) out.add(ISOS[Math.floor(rnd() * ISOS.length)]);
    return [...out]; };
  const bigMix = () => { const bigs = ["US","CA","RU","BR","AU","CN","AR","IN","KZ","DZ","CL","ID","MX","GL"], out = new Set(), nb = 1 + Math.floor(rnd() * 4);
    for (let j = 0; j < nb; j++) out.add(bigs[Math.floor(rnd() * bigs.length)]);
    for (const i of pickN(Math.floor(rnd() * 15))) out.add(i);
    return [...out]; };
  const seen = new Set(), NL = kind === "g20b" ? 2400 : 1500;
  const D = { objN: [], objO: [], objF: [], cenN: [], cenO: [], fullN: [], fullO: [], rimN: [], rimO: [], landN: [], meanN: [], meanS: [], meanF: [], meanO: [], ms: [], msOld: [] };
  let one = 0, n = 0, worseObj = 0, worseCen = 0, worseFull = 0, worst = null, ex = { obj: null, cen: null }, retry = { n: 0, before: 0, after: 0, worse: 0, fewest: 999, minWorst: 999 };
  let worseMin = 0, slideOver = 0, rimOver = 0, m55 = [0, 0, 0, 0], p79 = 0, npts = 0;   // m55: slid, minimax, old (all lists), slid (not redone)
  // the lists more than 1° worse than round 20 on the split's own measure: lt30 [count, most worse by, its worst]
  // (every mark within 30° of its centre); named [isos, globes, round 20's globes, worst, round 20's, before the slide]
  const wb = { lt30: [0, 0, 0], named: [] };
  for (let t = 0; t < NL; t++) {
    let list;
    if (kind === "g20b") { const g = t % 3; list = g === 0 ? pickN(1 + Math.floor(rnd() * (t % 2 ? 150 : 40))) : g === 1 ? clustered() : bigMix(); }
    else { const k = 1 + Math.floor(rnd() * (t % 3 === 0 ? 120 : 30)), pick = new Set(); while (pick.size < k) pick.add(ISOS[Math.floor(rnd() * ISOS.length)]); list = [...pick]; }
    const full = wlgMarkPts(list);
    if (!full.length) continue;
    n++; seen.add(list.slice().sort().join());
    const t0 = now(), cs = wlgSplit(full), t1 = now(), old = oldSplit(full.map((m) => m[0])), t2 = now();
    const N = meas(full, cs), O = meas(full, old), CV = cs.map((c) => tgVec([c.lon, c.lat]));
    const F = firstPass(full), r15 = F.rim; // a true point 89° or more out after the first pass: the split was redone
    let land = 0;
    for (const iso of list) for (const v of (LAND[GUIDE_PARENT[iso] || iso] || [])) { let b = -1; for (const c of CV) b = Math.max(b, dotv(c, v)); land = Math.max(land, Math.acos(Math.max(-1, Math.min(1, b))) / G_RAD); }
    D.objN.push(N.obj); D.objO.push(O.obj); D.cenN.push(N.cen); D.cenO.push(O.cen); D.fullN.push(N.full); D.fullO.push(O.full);
    D.rimN.push(N.rim); D.rimO.push(O.rim); D.landN.push(land); D.ms.push(t1 - t0); D.msOld.push(t2 - t1);
    if (cs.length === 1) one++;
    if (N.obj > O.obj + 1) {
      worseObj++;
      if (N.obj <= 30.05) { wb.lt30[0]++; if (N.obj - O.obj > wb.lt30[1]) { wb.lt30[1] = r1(N.obj - O.obj); wb.lt30[2] = r1(N.obj); } }
      else wb.named.push([wlgMarkIsos(list).join(" "), cs.length, old.length, r1(N.obj), r1(O.obj), r1(F.obj)]);
    }
    m55[0] += N.m55; m55[2] += O.m55; p79 += N.p79; npts += N.npts; D.meanN.push(N.meanC); D.meanO.push(O.meanC);
    if (N.cen > O.cen + 1) { worseCen++; if (!ex.cen || N.cen - O.cen > ex.cen[1] - ex.cen[2]) ex.cen = [t, r1(N.cen), r1(O.cen), list.length, list.slice(0, 8).join(",")]; }
    if (N.full > O.full + 1) worseFull++;
    if (!worst || N.rim > worst[0]) worst = [r1(N.rim), list.length, list.slice(0, 8).join(",")];
    if (r15 >= 89) { retry.n++; retry.before = Math.max(retry.before, r15); retry.after = Math.max(retry.after, N.rim); retry.fewest = Math.min(retry.fewest, full.length); retry.minWorst = Math.min(retry.minWorst, r1(F.obj)); if (N.rim > r15 + 1e-9) retry.worse++; }
    else {                                  // F: the minimax centres before the slide
      D.objF.push(F.obj); D.meanF.push(F.meanC); D.meanS.push(N.meanC); m55[1] += F.m55; m55[3] += N.m55;
      if (F.obj > O.obj + 1) { worseMin++; if (!ex.obj) ex.obj = [t, r1(F.obj), r1(O.obj), list.slice(0, 8).join(",")]; }
      if (N.obj > Math.max(F.obj, 30) + 0.05) slideOver++;
      if (N.rim > Math.max(F.rim, 85) + 1e-6) rimOver++;
    }
  }
  const q = (a, p) => { const s = a.slice().sort((x, y) => x - y); return r1(s[Math.min(s.length - 1, Math.floor(p * s.length))]); };
  const dist = {};
  for (const [k2, a] of Object.entries(D)) dist[k2] = [q(a, 0.5), q(a, 0.9), q(a, 0.95), q(a, 0.99), r1(Math.max(...a))];
  return { n, one, two: n - one, distinct: seen.size, worseObj, worseCen, worseFull, ex, worstRim: worst, retry, dist,
           worseMin, slideOver, rimOver, m55, p79: r1(1000 * p79 / npts) / 10, wb }; }
T("fuzz", () => FUZZ("rand"));
T("fuzz_gate", () => FUZZ("gate"));
T("fuzz_g20b", () => FUZZ("g20b"));
T("timing", () => { const m = wlgMarkPts(ISOS.slice(0, 200)), ts = [];
  for (let i = 0; i < 20; i++) { const t0 = now(); wlgSplit(m); ts.push(now() - t0); }
  const s = ts.slice().sort((a, b) => a - b); return { marks: m.length, first: r1(ts[0]), median: r1(s[10]), max: r1(s[19]) }; });
T("determinism", () => { const a = wlgMarkPts(LIST.concat(WANT)), b = wlgMarkPts(ISOS.slice(0, 150));
  return JSON.stringify(wlgSplit(a)) === JSON.stringify(wlgSplit(a)) && JSON.stringify(wlgSplit(b)) === JSON.stringify(wlgSplit(b)); });
print(JSON.stringify(R));
"""
t8b0 = __import__("time").time()
r8b = jsc_run(HARNESS + "\n" + APP + "\n" + OLD_SPLIT + "\n" + DRIVER8B.replace("WORLD_PATH", json.dumps(P("public", "world.geojson"))), 600)
try:
    J8B = json.loads(r8b.stdout.strip().splitlines()[-1])
except Exception:
    J8B = {}
    print("jsc output (round 20b):", r8b.stdout[-1500:], r8b.stderr[-1500:])
G8B = lambda k: J8B.get(k) if J8B.get(k) is not None else {}
errs8b = {k: v["ERR"] for k, v in J8B.items() if isinstance(v, dict) and "ERR" in v}
results.append(ok(J8B and not errs8b, "jsc ran every round 20b case (%.1f s) %s" % (__import__("time").time() - t8b0, errs8b or "")))
# (a): its worst as shipped (65.8°: the minimax's, at the optimum a brute-force grid finds; the slide may not
# push it out), within the 66° asked
FA_SHIPPED = 65.8
fa = G8B("fx_a")
_fa_old = (fa.get("old") or {}).get("obj", 0)
results.append(ok(fa.get("n") == 2 and isinstance(fa.get("obj"), (int, float)) and fa["obj"] <= FA_SHIPPED
                  and fa["obj"] <= _fa_old - 3 and len(fa.get("amer") or []) == 1
                  and len(fa.get("asia") or []) == 1 and fa["amer"] != fa["asia"] and fa.get("rim", 99) < 90,
                  "(a) the 34 Been + 3 Want seed: two globes, the worst %s° (shipped %s°: %.1f° to spare; %.1f° under the 66° "
                  "asked, %.1f° under round 20's %s°; centroids alone %s°, was %s°; edges in full %s°, was %s°), the "
                  "Americas on one globe and Kenya, Asia and New Zealand on the other %s"
                  % (fa.get("obj"), FA_SHIPPED, FA_SHIPPED - (fa.get("obj") or 0), 66 - (fa.get("obj") or 0),
                     _fa_old - (fa.get("obj") or 0), _fa_old, fa.get("cen"), (fa.get("old") or {}).get("cen"),
                     fa.get("full"), (fa.get("old") or {}).get("full"), fa)))
fb = G8B("fx_b")
results.append(ok(fb.get("n") == 2 and fb.get("obj", 99) <= 30.5 and len(fb.get("na") or []) == 1 and fb["na"][0] != fb.get("jp")
                  and fb.get("jpOff", 99) <= 1 and (fb.get("one") or [0])[0] >= 45,
                  "(b) US, Canada, Mexico + Want Japan: the best single globe has a mark %s° out (45 or more), so two "
                  "globes, North America on one and Japan at the other's centre; the worst %s° (was one globe at %s, "
                  "the worst %s°) %s" % ((fb.get("one") or [None])[0], fb.get("obj"), (fb.get("old") or {}).get("cs"),
                                         (fb.get("old") or {}).get("obj"), fb)))
fc8 = G8B("fx_c")
results.append(ok(fc8.get("n") == 1 and fc8.get("obj", 99) < 20,
                  "(c) ten European countries with Greece: one globe, the worst %s° %s" % (fc8.get("obj"), fc8)))
fd = G8B("fx_d")
results.append(ok((fd.get("fr") or {}).get("n") == 1 and fd.get("frOff", 99) <= 0.5 and (fd.get("us") or {}).get("n") == 1
                  and (fd.get("us") or {}).get("full", 99) <= (fd.get("us") or {}).get("obj", 0) + 15.1
                  and fd.get("usOff", 99) <= 3 and (fd.get("ru") or {}).get("n") == 1,
                  "(d) one country: one globe; France's on its centroid (%s° off); the US's on the lower 48 (%s, %s° "
                  "from its centroid; Alaska in, its edges %s° out), Russia's %s %s" % (fd.get("frOff"), (fd.get("us") or {}).get("cs"),
                  fd.get("usOff"), (fd.get("us") or {}).get("full"), (fd.get("ru") or {}).get("cs"), fd)))
faf = G8B("fx_af")
results.append(ok(faf.get("n") == 1 and (faf.get("cap") or [99])[0] < 52 and (faf.get("cap") or [0, 99])[1] <= 33
                  and faf.get("rim", 99) < 70 and (faf.get("old") or {}).get("n") == 1,
                  "Africa with Europe (16 Been + 4 Want): one globe (its smallest circle %s°, mean %s°: one wide region), "
                  "as round 20 drew it, not two showing the same half of the Earth; edges in full %s° %s"
                  % ((faf.get("cap") or [None])[0], (faf.get("cap") or [None, None])[1], faf.get("full"), faf)))
ftw = G8B("fx_two")
results.append(ok(isinstance(ftw, dict) and len(ftw) == 4 and all(v[0] == 2 and 45 <= v[1] < 52 and v[2] > 33 for v in ftw.values()),
                  "two clusters keep two globes though one would fit under 52°: their marks round its rim, the mean near "
                  "the worst ([globes, one globe's worst, its mean]) %s" % ftw))
fsa = G8B("fx_sa")
_sa_pre = fsa.get("pre") or {}
results.append(ok(fsa.get("n") == 2 and fsa.get("obj", 99) <= _sa_pre.get("obj", 0) + 0.05
                  and (fsa.get("cs") or [None])[0] == (_sa_pre.get("cs") or [0])[0]
                  and (fsa.get("cs") or [None, None])[1] != (_sa_pre.get("cs") or [0, 0])[1]
                  and fsa.get("meanC", 99) < _sa_pre.get("meanC", 0) and fsa.get("rim", 99) < 60,
                  "the slide never pushes the farthest mark out: a South America list's worst %s° (before the slide %s°) "
                  "is on the South America globe, which stays at the minimax's %s; the other globe slides %s -> %s "
                  "toward its marks (the marks' mean angle %s° -> %s°) %s"
                  % (fsa.get("obj"), _sa_pre.get("obj"), (fsa.get("cs") or [None])[0], (_sa_pre.get("cs") or [None, None])[1],
                     (fsa.get("cs") or [None, None])[1], _sa_pre.get("meanC"), fsa.get("meanC"), fsa)))
an = G8B("anti")
results.append(ok(an == [2, 60], "made-up marks the minimax leaves 104° from both centres get two opposite ones: none past 60° %s" % an))
results.append(ok(G8B("order") == 0, "the same places in reverse order: the same centres (300 lists; %s differ)" % G8B("order")))
ch = G8B("cache")
results.append(ok(ch.get("queued") == 1 and ch.get("timeout") == 3000 and ch.get("before") is None
                  and ch.get("step1") == {"queued": 2, "key": None, "pending": True, "marks": "FR,IT,JP", "again": 2}
                  and ch.get("filled") == "FR,IT,JP" and ch.get("done") == 0 and ch.get("same") == {"queued": 3, "idle": 0}
                  and ch.get("kept") is True and ch.get("fresh") is True and ch.get("changed") == "FR,IT,JP,US"
                  and ch.get("sameAsAnyOrder") is True,
                  "wlgShareSoon queues one idle request (timeout 3 s) that makes the marks' points and queues a second, "
                  "which fills wlgShareSplit's cache for the marks (iso order); no other request while one is pending; "
                  "with the centres made, one step and nothing more; a caller can't change the cache; a new mark makes "
                  "new centres %s" % ch))
fe = G8B("fx_e")
results.append(ok(fe.get("n") == 2 and fe.get("full", 99) <= 10 and fe.get("cen", 99) <= 10,
                  "(e) Spain + New Zealand (antipodes): two globes, each place within %s° of its centre (edges in full) %s"
                  % (fe.get("full"), fe)))
fr8 = G8B("fx_real")
results.append(ok(isinstance(fr8, dict) and [fr8.get(k, [0])[0] for k in ("usEurope", "safariEurope", "usOnly", "northAmerica", "seAsiaAu")] == [1] * 5
                  and [fr8.get(k, [0])[0] for k in ("eastAsiaOceania", "americas", "pacific")] == [2] * 3
                  and all(v[2] < 60 for v in fr8.values()),
                  "lists people have, [globes, worst, edges in full]: the US with western Europe, a safari with Europe, the US "
                  "alone, North America and Southeast Asia with Australia one globe; East Asia with Oceania, the Americas and "
                  "the Pacific two; nothing past 60° %s" % fr8))
ff = G8B("fx_f")
results.append(ok(ff.get("split") == [] and ff.get("marks") == 0 and ff.get("n") == 1 and ff.get("calls") == [ff.get("want")],
                  "(f) nothing marked: no split, one globe facing the From country as before %s" % ff))
ex8 = G8B("extents")
results.append(ok(ex8.get("usAlaska") is True and ex8.get("usHawaii") is False and ex8.get("frGuiana") is False
                  and ex8.get("caNorth") is True and ex8.get("idWide") is True and ex8.get("small") == [1] * 8
                  and ex8.get("first") is True and ex8.get("far", 99) < 60 and "none" in ex8 and ex8["none"] is None,
                  "wlgExtent: the centroid first, then the edge of the main land: Alaska in, Hawaii and French Guiana out, "
                  "Canada's north, Indonesia from Sumatra to Papua; small places and archipelagos the centroid alone; "
                  "places whose edges count (past 15°): %s %s" % (ex8.get("big"), {k: v for k, v in ex8.items() if k != "big"})))
pl = G8B("pull")
results.append(ok(pl == [[5, 0, 1], None, [0, 25, 1], [175, 0, 1]],
                  "wlgPull: an edge moved 15° in toward its centroid along their great circle (a unit vector), none "
                  "within 15° (across the dateline too) %s" % pl))
cp = G8B("cap")
results.append(ok(cp.get("bad") == 0, "wlgCap: the smallest circle (no 0.05° move of its centre lowers its farthest point, 60 random "
                  "sets) %s" % cp))
results.append(ok(G8B("cap_held") == 60, "wlgCap holds the centre within 60° of the equator %s" % G8B("cap_held")))
# The lists of each fuzz more than 1° worse than round 20 on the split's own measure whose worst mark is past
# 30° (a list whose marks are all within 30° of their centres can lose a few degrees to the slide: no harm):
# exactly these, each one the one-globe rule merging what round 20 split in two (Greenland + Hong Kong: one globe
# at 41°, round 20 two at 15°). Any other list here means the centres pushed a far mark farther out.
WORSE_NAMED = {"fuzz": [], "fuzz_gate": [], "fuzz_g20b": ["CA ES IQ IR LU LY RO SM", "GL HK"]}
for fzk, fzname in (("fuzz", "1500 random lists"), ("fuzz_gate", "the round 20 gate's 1500 lists"),
                    ("fuzz_g20b", "the round 20b gate's 2400 lists")):
    fz = G8B(fzk)
    dz = fz.get("dist") or {}
    wb = fz.get("wb") or {}
    named = wb.get("named") or []
    results.append(ok(fz.get("worseMin") == len(WORSE_NAMED[fzk]) and fz.get("slideOver") == 0 and fz.get("rimOver") == 0
                      and dz.get("objN") and dz["objN"][2] < dz["objO"][2] and dz["objN"][4] < dz["objO"][4],
                      "%s (%s different): the worst mark (the split's own measure) of the minimax centres more than "
                      "1° worse than the round 20 split's on %s lists (the one-globe rule's, below), the slide never "
                      "past the worst before it or 30° (%s) nor a true point past 85° (%s); p95 and max lower: "
                      "minimax %s, slid %s, old %s; one globe %s, two %s"
                      % (fzname, fz.get("distinct"), fz.get("worseMin"), fz.get("slideOver"), fz.get("rimOver"),
                         dz.get("objF"), dz.get("objN"), dz.get("objO"), fz.get("one"), fz.get("two"))))
    results.append(ok(sorted(x[0] for x in named) == WORSE_NAMED[fzk]
                      and all(x[1] == 1 and x[2] == 2 and x[5] > x[4] + 1 for x in named)
                      and fz.get("worseObj") == (wb.get("lt30") or [0])[0] + len(named) and (wb.get("lt30") or [0, 0, 99])[2] <= 30.05,
                      "%s: %s lists more than 1° worse than round 20 (the split's own measure, after the slide): %s "
                      "with every mark within 30° of its centre (at most %s° worse, that list's worst %s°), and %s "
                      "past 30°, which only the one-globe rule's may be (one globe where round 20 drew two, already "
                      "worse before the slide: [isos, globes, round 20's, worst, round 20's, before the slide]) %s"
                      % (fzname, fz.get("worseObj"), (wb.get("lt30") or [None])[0], (wb.get("lt30") or [None, None])[1],
                         (wb.get("lt30") or [None, None, None])[2], len(named), named)))
    rt = fz.get("retry") or {}
    results.append(ok((rt.get("n", 0) > 0 or fzk == "fuzz_g20b") and rt.get("worse") == 0 and rt.get("after", 99) < 89,
                      "%s: the %s lists whose first pass (edges pulled 15° in) left a true point %.2f° out at worst are "
                      "split again with less pull: every one now under 89° (worst %.2f°), none worse (the fewest places "
                      "among them: this generator's) %s"
                      % (fzname, rt.get("n"), rt.get("before", -1), rt.get("after", -1), rt)))
    results.append(ok(dz.get("rimN") and dz["rimN"][4] < 90 and dz.get("landN") and dz["landN"][4] < 90,
                      "%s: nothing marked round the back of both globes: every extent point %s and every mainland vertex "
                      "%s (p50/p90/p95/p99/max) under 90° from the nearer centre (the round 20 split's extent points: %s) "
                      "worst list %s" % (fzname, dz.get("rimN"), dz.get("landN"), dz.get("rimO"), fz.get("worstRim"))))
    mm = fz.get("m55") or [0, 0, 0, 0]
    results.append(ok(dz.get("fullN") and dz["fullN"][2] < dz["fullO"][2] and dz["fullN"][4] < dz["fullO"][4]
                      and dz.get("meanS") and dz["meanS"][0] < dz["meanF"][0] and dz["meanS"][1] < dz["meanF"][1]
                      and mm[3] < mm[1],
                      "%s, other measures: edges in full new %s vs old %s (%s lists more than 1° worse); on the lists not "
                      "redone, the marks' mean angle (p50/p90/p95/p99/max) slid %s vs minimax %s and marks past 55° slid "
                      "%s vs minimax %s; on all, marks past 55° %s (old %s), mean angle %s (old %s); true points under the "
                      "rim's stroke (past 78.8°) %.2f%%; centroids alone new %s vs old %s (%s lists more than 1° worse, "
                      "worst %s: the price of big countries' edges and the slide)"
                      % (fzname, dz.get("fullN"), dz.get("fullO"), fz.get("worseFull"), dz.get("meanS"), dz.get("meanF"),
                         mm[3], mm[1], mm[0], mm[2], dz.get("meanN"), dz.get("meanO"), fz.get("p79", -1),
                         dz.get("cenN"), dz.get("cenO"), fz.get("worseCen"), (fz.get("ex") or {}).get("cen"))))
dz = (G8B("fuzz") or {}).get("dist") or {}
tm = G8B("timing")
results.append(ok(tm.get("marks") == 200 and tm.get("max", 99) <= 20,
                  "200 places split in %s ms at most under jsc (first %s, median %s; random lists p50/p95/max %s ms, the "
                  "round 20 split %s ms)" % (tm.get("max"), tm.get("first"), tm.get("median"), dz.get("ms"), dz.get("msOld"))))
results.append(ok(G8B("determinism") is True, "the same marks give the same centres"))

# --- B1-3 Task 17: the story's globes in vector, at 4x from 'mid' -------------------------------------------------
# Under scripts/vgtest.py (PRE5's stub DOM, a recording 4320x7680 card): wlgShareGlobes draws each globe straight into
# the card (no clear: the card's own drawing is kept), at setTransform(4...), from 'mid'; a marked place drawn under
# 4 story px is a dot in its colour (tiny "zoom": the archipelagos wlgDots used to mark, Tonga, Palau, the Marshalls,
# Cayman, each spanning 1.5 degrees or more, so "spans" would drop them) at its drawn centroid on each globe that shows
# it; downloadVisitedImage in Globe view asks for 'lo' and 'mid' and waits for both (a failed 'mid' draws from 'lo',
# the card still saved), Map view asks for neither; the share leaves the Wander List's light as its box sized it.
PRE17 = r"""
const STUBS17 = () => {
  globalThis.Blob = function (parts, o) { this.parts = parts; this.type = o && o.type; };
  globalThis.File = function (parts, name, o) { this.name = name; this.type = o && o.type; };
  globalThis.URL = { createObjectURL: () => "blob:vgtest", revokeObjectURL() {} };
  globalThis.Image = function () { const o = { width: 1080, height: 1920 };
    Object.defineProperty(o, "src", { set() { Promise.resolve().then(() => o.onload && o.onload()); } }); return o; };
};
const said = []; const __st = status; status = function (m, k) { said.push([k, String(m).slice(0, 40)]); return __st.apply(this, arguments); };
const spyShare = () => { const seen = [], real = wlgShareGlobes, gd = globeDraw;
  wlgShareGlobes = function (ctx) { seen.push({ lo: !!vgLayerNow("lo"), mid: !!vgLayerNow("mid"), levels: [] });
    globeDraw = function (cv, view, opts) { seen[seen.length - 1].levels.push(opts.level); return gd.apply(this, arguments); };
    try { return real.apply(this, arguments); } finally { globeDraw = gd; } };
  return { seen, off() { wlgShareGlobes = real; } }; };
const share17 = () => { STUBS17(); const sp = spyShare(); downloadVisitedImage("story"); const sync = sp.seen.length;
  for (let i = 0; i < 12; i++) { drainMicrotasks(); vgRunTimers(0); } sp.off();
  return { sync, seen: sp.seen, said: said.slice(), geo: vgFetched.filter((u) => u.indexOf("/geo/") === 0).map((u) => u.split("?")[0]),
           lo: !!vgLayerNow("lo"), mid: !!vgLayerNow("mid") }; };
"""
DRV17_WAIT = r"""
visited = new Set(["FR", "JP"]); wishlist = new Set(["PE"]); vgFetched.length = 0;
T("dl_wait", () => [!!vgLayerNow("lo"), !!vgLayerNow("mid")].concat([share17()]));
"""
DRV17_FAIL = r"""
visited = new Set(["FR", "JP"]); wishlist = new Set(["PE"]); vgFailFetch("/geo/world-50m"); vgFetched.length = 0;
T("dl_mid_failed", () => share17());
"""
DRV17_MAP = r"""
visited = new Set(["FR", "JP"]); wishlist = new Set(["PE"]); de.removeAttribute("data-wlv"); vgFetched.length = 0;
T("dl_map", () => share17());
"""
DRV17 = r"""
// the card: a recording 4320x7680 canvas, scaled to story units as downloadVisitedImage's, one op of its own first
const card = () => { const cv = vgRecCanvas(4320, 7680), x = cv.getContext("2d"); x.scale(4, 4); x.fillStyle = "#123"; x.fillRect(0, 0, 1080, 1920); return [cv, x]; };
const near = (lay, isos) => { const mid = vgLayerNow("mid"), C = countryCentroids(), out = [];
  lay.forEach((g, gi) => { const view = { lon: g.lon, lat: g.lat, r: g.R, cx: g.cx, cy: g.cy, w: 1080, h: 1920 };
    for (const iso of isos) { const u = mid.units.get(iso); if (!u) continue; const q = globeProject(u.c[0], u.c[1], view), k = C[iso] ? globeProject(C[iso][0], C[iso][1], view) : q;
      if (q[2]) out.push({ iso, g: gi, x: q[0], y: q[1], off: Math.hypot(q[0] - k[0], q[1] - k[1]) }); } });
  return out; };
const arcFills = (ops, style) => vgPaths(ops).filter((p) => /^fill\(/.test(p.op) && p.cmds.length === 1 && p.cmds[0][0] === "arc"
  && vgStateAt(ops, p.i).fillStyle === style).map((p) => ({ x: p.cmds[0][1], y: p.cmds[0][2], r: p.cmds[0][3], m: vgStateAt(ops, p.i).m.join(",") }));
T("share_tiny", () => { visited = new Set(["FR"]); wishlist = new Set(["TO", "PW", "MH", "KY"]);
  const [cv, x] = card(), n = wlgShareGlobes(x), lay = wlgShareLayout(wlgShareSplit()), want = near(lay, ["TO", "PW", "MH", "KY"]);
  const dots = arcFills(cv.ops, "rgb(249,115,22)"), hit = want.map((w) => dots.filter((d) => Math.hypot(d.x - w.x, d.y - w.y) < 0.01));
  const fr = cv.ops.some((op, i) => /^fill\(path\[ids=[^\]]*\bFR\b/.test(op) && vgStateAt(cv.ops, i).fillStyle === "rgb(10,125,40)");
  return { n, isos: [...new Set(want.map((w) => w.iso))].sort(), want: want.length, dots: dots.length,
           each: hit.map((h) => h.length), rad: [...new Set(dots.map((d) => d.r))], m: [...new Set(dots.map((d) => d.m))],
           off: Math.max(...want.map((w) => w.off)), fr,
           // Been green dots: France's own overseas regions only (VG_FOLD: drawn in its colour on 'mid'), never France
           frDots: arcFills(cv.ops, "rgb(10,125,40)").map((d) => { const m = near(lay, ["FR"].concat(VG_FOLD.FR)).filter((w) => Math.hypot(d.x - w.x, d.y - w.y) < 0.01);
             return m.length ? m[0].iso : "?"; }).sort() }; });
T("share_card", () => { visited = new Set(["US", "FR", "JP"]); wishlist = new Set(["PE"]);
  const [cv, x] = card(), n = wlgShareGlobes(x), ops = cv.ops;
  return { n, first: ops.slice(0, 3), clears: ops.filter((o) => o.startsWith("clearRect")).length, s4: ops.filter((o) => o === "setTransform(4,0,0,4,0,0)").length > 0,
           ids: [...new Set(vgPaths(ops).flatMap((p) => p.ids))].filter((i) => i.startsWith("GB-")).sort(), slot: _vgDecor.has("share"),
           decor: vgDrawn(ops).map((c) => c.width + "x" + c.height), last: ops[ops.length - 1] }; });
// a 1x desktop box (684x480@1: the Wander List's light is 256 px, wlgShadePx): the share sizes the light for the card
// (512) and puts the Wander List's back as its box sized it, in its stack
T("share_shade", () => { fresh(); window.devicePixelRatio = 1; visited = new Set(["FR"]); wishlist = new Set(); wlgPaint(false);
  const a = [_vgShadeCv.width, _vgShadeCv.parentNode === _wlg.stack], sizes = [], real = vgShade;
  vgShade = function (k) { const c = real.apply(this, arguments); sizes.push(c.width); return c; };
  try { wlgShareGlobes(card()[1]); } finally { vgShade = real; }
  return a.concat([[...new Set(sizes)], _vgShadeCv.width, _vgShadeCv.parentNode === _wlg.stack, _vgShadeCv.nextElementSibling === _wlg.front]); });
"""
J17w = jsc_json("{" + PRE5 + HELP5 + PRE17 + DRV17_WAIT + "}", SUBS5, timeout=240)
J17f = jsc_json("{" + PRE5 + HELP5 + PRE17 + DRV17_FAIL + "}", SUBS5, timeout=240)
J17m = jsc_json("{" + PRE5 + HELP5 + PRE17 + DRV17_MAP + "}", SUBS5, timeout=240)
J17 = jsc_json("{" + PRE5 + LAYERS5 + HELP5 + PRE17 + DRV17 + "}", SUBS5, timeout=300)
for nm, jj in (("wait", J17w), ("mid failed", J17f), ("map view", J17m), ("drawing", J17)):
    e17 = jj.get("error") or {k: v["error"] for k, v in jj.items() if isinstance(v, dict) and "error" in v}
    results.append(ok(jj and not e17, "jsc ran the B1-3 Task 17 %s cases %s" % (nm, e17 or "")))
dw = J17w.get("dl_wait") or []
d0 = dw[2] if len(dw) > 2 and isinstance(dw[2], dict) else {}
results.append(ok(dw[:2] == [False, False] and d0.get("sync") == 0 and d0.get("seen") == [{"lo": True, "mid": True, "levels": ["mid", "mid"]}]
                  and d0.get("geo") == ["/geo/world-50m.json"] and d0.get("lo") and d0.get("mid")
                  and (d0.get("said") or [[None]])[-1][0] == "ok",
                  "📸 in Globe view with no layer in yet: it asks for 'lo' and 'mid' (once) and waits; both globes then draw "
                  "from 'mid'; the card is saved %s" % dw))
df = J17f.get("dl_mid_failed") or {}
results.append(ok(df.get("sync") == 0 and df.get("seen") == [{"lo": True, "mid": False, "levels": ["lo", "lo"]}]
                  and df.get("geo") == ["/geo/world-50m.json"] and df.get("mid") is False and (df.get("said") or [[None]])[-1][0] == "ok",
                  "'mid' failing: the globes draw from 'lo' and the card is still saved (no error) %s" % df))
dm = J17m.get("dl_map") or {}
results.append(ok(dm.get("seen") == [] and dm.get("geo") == [] and dm.get("lo") is False and dm.get("mid") is False
                  and (dm.get("said") or [[None]])[-1][0] == "ok",
                  "Map view's story: no globes, no layer asked for (no d3 work, no /geo/ request) %s" % dm))
stn = J17.get("share_tiny") or {}
results.append(ok(stn.get("n") == 2 and stn.get("isos") == ["KY", "MH", "PW", "TO"] and stn.get("want", 0) >= 4
                  and stn.get("each") == [1] * stn.get("want", -1) and stn.get("dots") == stn.get("want")
                  and stn.get("rad") == [4] and stn.get("m") == ["4,0,0,4,0,0"] and stn.get("off", 99) < 1.5
                  and stn.get("fr") is True and stn.get("frDots") and set(stn["frDots"]) <= {"GP", "MQ", "RE", "YT"},
                  "share_tiny: Been France, Want Tonga, Palau, the Marshalls and Cayman: a rgb(249,115,22) dot (r 4 story px, "
                  "at 4x) at each one's drawn centroid on every globe that shows it, and no other (all four shown; within "
                  "1.5 story px of countryCentroids'); France filled in the Been green, no dot (its tiny overseas regions, drawn as "
                  "France on 'mid', are Been dots) %s" % stn))
sc = J17.get("share_card") or {}
results.append(ok(sc.get("n") == 2 and sc.get("first") == ["scale(4,4)", "fillStyle=#123", "fillRect(0,0,1080,1920)"]
                  and sc.get("clears") == 0 and sc.get("s4") is True and sc.get("slot") is False
                  and sc.get("ids") == ["GB-ENG", "GB-NIR", "GB-SCT", "GB-WLS"],
                  "the globes draw over the card (its own ops kept, no clearRect), at setTransform(4,0,0,4,0,0), from 'mid' "
                  "(the four nations' units), the decoration's \"share\" slot let go after %s" % sc))
ss = J17.get("share_shade") or []
results.append(ok(ss == [256, True, [512, 256], 256, True, True],
                  "the share on a 1x desktop (684x480: the Wander List's light 256 px) builds the 512 light for the card and "
                  "puts the Wander List's 256 back in its stack, under its front %s" % ss))


# --- Task 9: the two anonymous pings -------------------------------------------------------------
wc = (re.search(r"^function wlCount\(ev\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok(wc and 'fetch("/api/count", {' in wc and 'method: "POST"' in wc and "body: ev," in wc
                  and "keepalive: true" in wc and 'credentials: "omit"' in wc and 'referrerPolicy: "no-referrer"' in wc
                  and '"Content-Type": "text/plain"' in wc and ".catch(() => {})" in wc
                  and not re.search(r"cookie|localStorage|visited|wishlist|travelOrigin|userAgent", wc),
                  "wlCount posts the event's name alone: no credentials (cookie), no referrer, never awaited, "
                  "errors swallowed"))
pings = re.findall(r'\bwlCount\("([^"]*)"\)', APP)
results.append(ok(sorted(pings) == ["globe_image", "globe_open"], "two pings in all of app.js, one per event %s" % pings))
wp = (re.search(r"^function wlgPaint\(moving(?:, zoom(?:, soft)?)?\) \{.*?^\}", APP, re.M | re.S) or [""])[0]
results.append(ok(re.search(r'if \(!_wlg\.opened\) \{ _wlg\.opened = true; wlCount\("globe_open"\); \}', wp)
                  and "vgPaintMap(" in wp and wp.index("wlCount(") > wp.rindex("vgPaintMap(") and wp.index("wlCount(") > wp.rindex("VG_OCEAN"),
                  "globe_open: once per page view, at the globe's first visible paint (the switch or the remembered "
                  "choice; never while the box has no width)"))
results.append(ok(re.search(r'const blob = await new Promise\(\(r\) => canvas\.toBlob\(r, "image/png"\)\);\s*'
                            r'if \(globe && blob\) wlCount\("globe_image"\);', dv),
                  "globe_image: after each globe story image's toBlob succeeds, before the share sheet or download"))

DRIVER9 = r"""
const __mk0 = document.createElement, __ins = function (c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1);
  this.children.unshift(c); c.parentNode = this; return c; }, __app = function (c) { const i = this.children.indexOf(c);
  if (i >= 0) this.children.splice(i, 1); this.children.push(c); c.parentNode = this; return c; };
const __dom = (e) => { e.insertBefore = __ins; e.appendChild = __app; return e; };
document.createElement = function () { return __dom(__mk0.apply(this, arguments)); };
__dom(document.getElementById("visitedMap"));
worldGeo = JSON.parse(read(WORLD_PATH));
wlgUI();
var R = {};
function T(n, f) { try { R[n] = f(); } catch (e) { R[n] = { ERR: String(e) + " " + (e.stack || "").split("\n").slice(0, 3).join(" | ") }; } }
const de = document.documentElement, host = document.getElementById("visitedMap");
const mkCv = () => { const c = document.createElement("canvas"); c.width = 0; c.height = 0;
  c.getContext = () => ({ setTransform() {}, clearRect() {}, drawImage() {} }); return c; };
const mkBox = (w, h) => { const b = document.createElement("div"); b.clientWidth = w; b.clientHeight = h; b.isConnected = true; return b; };
const fresh = (w, h) => Object.assign(_wlg, { box: mkBox(w, h), cv: mkCv(), stack: null, back: null, front: null, k: 1, lastProj: null,
  ctr: { lon: 0, lat: 20 }, marks: new Map(), marksSig: "", drag: null, dragRaf: 0, spin: false, raf: 0, spinT: null, vis: true, lastLon: null });
const calls = [], realFetch = fetch;
fetch = function (u, o) { calls.push({ u, o: JSON.parse(JSON.stringify(o)) }); return Promise.reject(new Error("offline")); };
T("ping", () => { calls.length = 0; const r = wlCount("globe_open"); return { ret: r === undefined, calls: calls.slice() }; });
T("ping_throws", () => { const f = fetch; fetch = () => { throw new Error("no fetch here"); };
  try { wlCount("globe_image"); return "quiet"; } catch (e) { return "threw " + e; } finally { fetch = f; } });
T("show_no_ping", () => { calls.length = 0; visited = new Set(["FR"]); wishlist = new Set(); de.setAttribute("data-wlv", "globe");
  Object.assign(_wlg, { box: null, stack: null, cv: null, startCtr: null, ctr: null, marks: null, marksSig: null, opened: false, lastProj: null });
  const realPaint = wlgPaint; wlgPaint = () => { _wlg.lastProj = 0; }; wlgShow(); wlgShow(); wlgPaint = realPaint;
  return [calls.length, _wlg.opened]; });
// Task 10
T("label", () => [wlgLabel(34, 3), wlgLabel(1, 0), wlgLabel(0, 0), wlgLabel(0, 2), wlgLabel(2, 1)]);
T("label_show", () => { visited = new Set(["FR", "DE"]); wishlist = new Set(["PE"]); de.setAttribute("data-wlv", "globe");
  Object.assign(_wlg, { box: null, stack: null, cv: null, startCtr: null, ctr: null, marks: null, marksSig: null, lastProj: null });
  const realPaint = wlgPaint; wlgPaint = () => { _wlg.lastProj = 0; }; wlgShow(); const a = _wlg.box.getAttribute("aria-label");
  visited.add("JP"); wlgShow(); const b = _wlg.box.getAttribute("aria-label"); wlgPaint = realPaint; return [a, b]; });
T("label_attach", () => { visited = new Set(["FR", "DE", "JP", "GB-ENG", "US"]); wishlist = new Set(["PE", "KE"]);
  de.removeAttribute("data-wlv"); fresh(726, 480); const h = document.createElement("div"); wlgAttach(h);
  const a = _wlg.box.getAttribute("aria-label"); visited.clear(); wishlist.clear(); wlgAttach(h); const b = _wlg.box.getAttribute("aria-label");
  return [a, b]; });
T("focus", () => { const h = document.createElement("div"), got = [];
  _wlg.btns.map.focus = (o) => got.push(["map", !!(o && o.preventScroll)]); _wlg.btns.globe.focus = (o) => got.push(["globe", !!(o && o.preventScroll)]);
  de.removeAttribute("data-wlv"); wlgAttach(h, _wlg.btns.globe); const a = got.splice(0);
  wlgAttach(h, _wlg.btns.map); const b = got.splice(0); wlgAttach(h, null); const c = got.splice(0); wlgAttach(h); const d = got.splice(0);
  return { a, b, c, d, last: h.children[h.children.length - 1] === _wlg.ui }; });
T("focused_btn", () => { const out = []; for (const t of [_wlg.btns.map, _wlg.btns.globe, _wlg.ui, host, null, undefined]) { const b = wlgBtnOf(t);
  out.push(b === _wlg.btns.map ? "map" : b === _wlg.btns.globe ? "globe" : b); } return out; });
fetch = realFetch;
print(JSON.stringify(R));
"""
r9 = jsc_run(HARNESS + "\n" + APP + "\n" + DRIVER9.replace("WORLD_PATH", json.dumps(P("public", "world.geojson"))), 180)
try:
    J9 = json.loads(r9.stdout.strip().splitlines()[-1])
except Exception:
    J9 = {}
    print("jsc output (Tasks 9-10):", r9.stdout[-1500:], r9.stderr[-1500:])
G9 = lambda k: J9.get(k) if J9.get(k) is not None else {}
errs9 = {k: v["ERR"] for k, v in J9.items() if isinstance(v, dict) and "ERR" in v}
results.append(ok(J9 and not errs9, "jsc ran every Task 9-10 case %s" % (errs9 or "")))
pg = G9("ping")
results.append(ok(pg == {"ret": True, "calls": [{"u": "/api/count", "o": {"method": "POST", "body": "globe_open", "keepalive": True,
                                                                        "credentials": "omit", "referrerPolicy": "no-referrer",
                                                                        "headers": {"Content-Type": "text/plain"}}}]},
                  "wlCount(\"globe_open\"): one POST of the name alone, keepalive, no credentials, no referrer; a "
                  "rejected fetch is swallowed %s" % pg))
results.append(ok(G9("ping_throws") == "quiet", "a fetch that throws never breaks the globe %s" % G9("ping_throws")))
oo = (J5.get("open_once") if isinstance(J5.get("open_once"), dict) else {})
results.append(ok(oo == {"hidden": 0, "first": ["globe_open"], "after": 1, "opened": True},
                  "globe_open once per page view: not while the box has no width, then at the first paint, never "
                  "again (moves, turns, a new size) %s" % oo))
results.append(ok(G9("show_no_ping") == [0, False], "wlgShow alone never pings (a paint has to show it) %s" % G9("show_no_ping")))

# --- Task 10: labels, keyboard, focus ------------------------------------------------------------------
lb = G9("label")
results.append(ok(lb == ["Your travel map on a globe: 34 countries been, 3 want to go",
                         "Your travel map on a globe: 1 country been, 0 want to go",
                         "Your travel map on a globe: nothing marked yet",
                         "Your travel map on a globe: 0 countries been, 2 want to go",
                         "Your travel map on a globe: 2 countries been, 1 want to go"],
                  "wlgLabel: the globe's summary %s" % lb))
results.append(ok(G9("label_show") == ["Your travel map on a globe: 2 countries been, 1 want to go",
                                       "Your travel map on a globe: 3 countries been, 1 want to go"],
                  "the globe box is named from the marks when made and each time it's shown %s" % G9("label_show")))
results.append(ok(G9("label_attach") == ["Your travel map on a globe: 5 countries been, 2 want to go",
                                         "Your travel map on a globe: nothing marked yet"],
                  "every renderVisited (wlgAttach) renames it from visited.size / wishlist.size, in Map view too %s"
                  % G9("label_attach")))
fc = G9("focus")
results.append(ok(fc == {"a": [["globe", True]], "b": [["map", True]], "c": [], "d": [], "last": True},
                  "wlgAttach gives focus back to the switch button that had it before drawMap (without scrolling), "
                  "and takes it nowhere otherwise %s" % fc))
results.append(ok(G9("focused_btn") == ["map", "globe", None, None, None, None],
                  "wlgBtnOf: the switch button an element is (or is in), else null %s" % G9("focused_btn")))
rvs = rv.group(0) if rv else ""
results.append(ok("const wlFocus = wlgBtnOf(document.activeElement);" in rvs
                  and rvs.index("const wlFocus = wlgBtnOf(document.activeElement);") < rvs.index('drawMap("visitedMap"')
                  and re.search(r'(\}|wlMapLook), "Your travel map"\);\s*wlgAttach\(\$\("visitedMap"\), wlFocus\);', rvs),
                  "renderVisited notes the focused switch button before drawMap rewrites the map, and hands it to wlgAttach"))
results.append(ok(APP.count('"Your travel map on a globe') == 1 and "Your travel map on a globe\")" not in APP,
                  "the globe's name comes from wlgLabel alone (the interim fixed label is gone)"))

# --- Round 23's moving geometry tables (globeGeo's): until B1-3 Task 18 ---------------------------------------------
# Round 23's raster turn (globeTurn, globeRebase, globeAt, globeSettle) went with B1-3 Task 16: the Trip globe turns by
# vgDragStep (test_trip_order). globeGeo's moving tables stay until Task 18 deletes the raster code, so their own
# check stays: a moving frame's geometry goes in its own list (globeGeo's three moving tables, the oldest's arrays
# reused), never churning the three kept at rest, and draws the same bytes as the rest path for the same view; each
# list keeps to its bytes.
PRE23 = DRIVER7[:DRIVER7.index('T("marks",')]
DRIVER23 = PRE23 + r"""
const fnv = (d) => { let h = 2166136261; for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 16777619) >>> 0; } return h; };
T("geo_moving", () => { const v = { lon: 10, lat: 20, r: 100, cx: 120, cy: 120, w: 240, h: 240 }, out = {};
  const colors = new Map([["FR", [10, 125, 40]], ["PE", [249, 115, 22]], ["JP", [10, 125, 40]]]);
  _gGeo.length = 0; _gGeoM.length = 0;
  globeRaster(v, 240, 240, { colors }); globeRaster(Object.assign({}, v, { lat: 40 }), 300, 300, { colors });
  const kept = _gGeo.map((g) => g.key).join(";"), mv = [], bufs = [];
  for (let k = 0; k < 6; k++) { const vk = Object.assign({}, v, { lat: 20 + 0.7 * (k + 1) });
    mv.push(fnv(globeRaster(vk, 240, 240, { colors, moving: true }))); bufs.push(_gGeoM[0].pix); }
  out.kept = _gGeo.map((g) => g.key).join(";") === kept && _gGeo.length === 2;
  out.own = new Set(bufs.slice(0, 3)).size === 3; out.reused = bufs[3] === bufs[0] && bufs[4] === bufs[1] && bufs[5] === bufs[2]; out.len = _gGeoM.length;
  // back to a tilt drawn two frames ago: found, moved to the front, nothing rebuilt
  const was = _gGeoM.map((g) => g.pix); globeRaster(Object.assign({}, v, { lat: 20 + 0.7 * 5 }), 240, 240, { colors, moving: true });
  out.hit = _gGeoM[0].pix === was[1] && _gGeoM[1].pix === was[0] && _gGeoM[2].pix === was[2];
  _gGeo.length = 0; _gGeoM.length = 0; const rest = [];
  for (let k = 0; k < 6; k++) rest.push(fnv(globeRaster(Object.assign({}, v, { lat: 20 + 0.7 * (k + 1) }), 240, 240, { colors })));
  out.same = mv.join(",") === rest.join(","); out.distinct = new Set(mv).size;
  // a smaller frame fits the oldest's bigger arrays; a rest call never lands in the moving list
  _gGeoM.length = 0; for (let k = 1; k <= 3; k++) globeRaster(Object.assign({}, v, { lat: k }), 240, 240, { colors, moving: true });
  const big = _gGeoM[2].pix; globeRaster(Object.assign({}, v, { lat: 4, r: 60, cx: 70, cy: 70, w: 140, h: 140 }), 140, 140, { colors, moving: true });
  out.smaller = _gGeoM[0].pix === big && _gGeoM[0].n < big.length;
  const m0 = _gGeoM.slice(); globeRaster(Object.assign({}, v, { lat: 5 }), 240, 240, { colors }); out.restApart = _gGeoM.every((g, i) => g === m0[i]) && _gGeo[0].key.endsWith("5.0000");
  // bytes: rest tables of an 800x800 globe (r 390: 9.7 MB each) keep to G_GEO_REST_B (two), the newest always kept
  _gGeo.length = 0; const V = { lon: 0, r: 390, cx: 400, cy: 400, w: 800, h: 800 };
  for (let k = 0; k < 3; k++) globeGeo(Object.assign({}, V, { lat: k }), 800, 800);
  out.restBytes = [_gGeo.length, Math.round(globeGeoBytes(_gGeo) / 1e5) / 10, _gGeo[0].key.endsWith("|2.0000")];
  const huge = globeGeo(Object.assign({}, V, { r: 1200, cx: 1250, cy: 1250, w: 2500, h: 2500 }), 2500, 2500);   // 92 MB alone: kept, alone
  out.alone = _gGeo.length === 1 && _gGeo[0] === huge;
  _gGeo.length = 0; _gGeoM.length = 0;
  return out; });
print(JSON.stringify(R));
"""
r23 = jsc_run(HARNESS + "\n" + APP + "\n" + DRIVER23.replace("WORLD_PATH", json.dumps(P("public", "world.geojson"))), 180)
try:
    J23 = json.loads(r23.stdout.strip().splitlines()[-1])
except Exception:
    J23 = {}
    print("jsc output (round 23):", r23.stdout[-1500:], r23.stderr[-1500:])
G23 = lambda k: J23.get(k) if J23.get(k) is not None else {}
errs23 = {k: v["ERR"] for k, v in J23.items() if isinstance(v, dict) and "ERR" in v}
results.append(ok(J23 and not errs23, "jsc ran every round 23 case %s" % (errs23 or "")))
gm = G23("geo_moving")
results.append(ok(gm.get("kept") is True and gm.get("own") is True and gm.get("reused") is True and gm.get("len") == 3
                  and gm.get("hit") is True and gm.get("same") is True and gm.get("distinct") == 6 and gm.get("smaller") is True
                  and gm.get("restApart") is True,
                  "moving frames keep three tables of their own (then each new one rebuilds the oldest's arrays), never touching "
                  "the ones kept at rest; a tilt drawn two frames back is found, not rebuilt; same bytes as the rest path for each "
                  "view; a smaller frame fits the bigger arrays; a rest call stays out of the moving list %s" % gm))
results.append(ok(gm.get("restBytes") == [2, 19.5, True] and gm.get("alone") is True,
                  "review A: the tables kept at rest keep to 24 MB (two 9.7 MB ones of an 800x800 globe, the newest first %s); "
                  "one bigger than that is still kept, alone (%s)" % (gm.get("restBytes"), gm.get("alone"))))
SRC = {n: (re.search(r"^function %s\(.*?^\}" % n, APP, re.M | re.S) or [""])[0] for n in ("wlgDragMove", "wlgDragEnd", "wlgPaint")}
results.append(ok("vgPaintMap(" in SRC["wlgPaint"] and "globeDraw(" not in SRC["wlgPaint"] and not re.search(r"\bmoving\s*:", SRC["wlgPaint"]),
                  "wlgPaint calls vgPaintMap and passes no moving option (B1)"))
results.append(ok(SRC["wlgDragMove"] and "vgDragStep(" in SRC["wlgDragMove"] and not re.search(r"\bglobe(Turn|Rebase|At|Settle)\(", SRC["wlgDragMove"] + SRC["wlgDragEnd"]),
                  "B1 Task 7: the Wander List's drag turns by vgDragStep, never round 23's raster turn"))

passed = sum(1 for r_ in results if r_)
print("\n%d/%d passed" % (passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
