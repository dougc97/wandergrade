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
    the flat svg is hidden and ＋/－ stay hidden even in full screen;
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

results.append(ok(decls('html[data-wlv="globe"] #visitedMap', "height") == ["360px", "min(100cqw, 480px)"]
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
zsel = 'html[data-wlv="globe"] #visitedMap .mapzoom [data-z="in"], html[data-wlv="globe"] #visitedMap .mapzoom [data-z="out"]'
results.append(ok(decls(zsel, "display") == ["none"]
                  and spec('html[data-wlv="globe"] #visitedMap .mapzoom [data-z="in"]') > spec('.mapfs .map .mapzoom [data-z="in"]'),
                  "＋/－ hidden in Globe view and stay hidden in full screen %r > %r"
                  % (spec('html[data-wlv="globe"] #visitedMap .mapzoom [data-z="in"]'), spec('.mapfs .map .mapzoom [data-z="in"]'))))

# the switch's place: top-right beside ⌂/⛶ on phones; from 561px at the bottom of the map box, over the
# South Atlantic (.vsave holds the top-right corner there) — Doug's approval 1
base_r = first_rule(".wlview")
phone = [b for m, s, b in RULES if s == ".wlview" and "max-width: 560px" in m]
wide = [b for m, s, b in RULES if s == ".wlview" and "min-width: 561px" in m]
results.append(ok(re.search(r"position:\s*absolute", base_r) and re.search(r"z-index:\s*5\b", base_r)
                  and re.search(r"height:\s*32px", base_r) and re.search(r"background:\s*var\(--card\)", base_r)
                  and "inset 0 0 0 1px var(--line)" in base_r,
                  ".wlview: absolute, z-index 5, a 32px card pill with the zoom buttons' 1px line"))
results.append(ok(phone and re.search(r"top:\s*10px", phone[0]) and re.search(r"right:\s*50px", phone[0])
                  and wide and re.search(r"left:\s*44\.4%", wide[0]) and re.search(r"bottom:\s*10px", wide[0])
                  and re.search(r"transform:\s*translateX\(-50%\)", wide[0]),
                  "≤560px top 10px right 50px (left of ⌂/⛶); from 561px bottom 10px, centred at 44.4%"))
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
results.append(ok(rv and re.search(r'\}, "Your travel map"\);\s*wlgAttach\(\$\("visitedMap"\)\);', rv.group(0)),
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
var R = {};
function T(n, f) { try { R[n] = f(); } catch (e) { R[n] = { ERR: String(e) + " " + (e.stack || "").split("\n").slice(0, 3).join(" | ") }; } }
const de = document.documentElement, host = document.getElementById("visitedMap");
const st = (b) => [b.getAttribute("aria-checked"), b.getAttribute("tabindex")];
const LS = globalThis.localStorage;
T("ui", () => { const ui = wlgUI(), again = wlgUI(); const [m, g] = [_wlg.btns.map, _wlg.btns.globe];
  return { same: ui === again && ui === _wlg.ui, cls: ui.className, role: ui.getAttribute("role"), label: ui.getAttribute("aria-label"),
           kids: ui.children.length, first: ui.children[0] === m, second: ui.children[1] === g,
           m: [m.getAttribute("type"), m.getAttribute("role"), m.textContent, m.dataset.v],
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
                  and u.get("m") == ["button", "radio", "Map", "map"]
                  and u.get("g") == ["button", "radio", '<span aria-hidden="true">🌍 </span>Globe', "globe"],
                  "the switch: one radiogroup \"View\" with radio buttons Map and 🌍 Globe (emoji aria-hidden) %s" % u))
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
results.append(ok(pr.get("map") == want_press and pr.get("globe") == want_press,
                  "a press on the switch never reaches attachMapZoom (down and its release stopped, click guard "
                  "cleared), in both views; a press elsewhere passes %s" % pr))
a = G("attach")
results.append(ok(a == {"map": {"has": True, "shown": 0}, "globe": {"has": True, "shown": 1}, "viaSet": 1},
                  "wlgAttach puts the switch in the host and draws the globe only in Globe view; setWlView(\"globe\") draws it %s" % a))

passed = sum(1 for r_ in results if r_)
print("\n%d/%d passed" % (passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
