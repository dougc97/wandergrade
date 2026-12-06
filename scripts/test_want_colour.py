"""Want to go is a warm colour everywhere it is drawn (round 20, Doug
2026-11-29: "Warm colour everywhere"), and it stands off everything it sits
next to. No network, no server process.

    /usr/bin/python3 scripts/test_want_colour.py

The old want-to-go blue (#2b6cb0 light, #4f9bf0 dark and share image) was
almost the small globe's ocean, rgb(38,122,202). The values (Doug's approval,
"proceed with your recommendations"):
  * light flat map #d9480f (app.js WISH_COLOR, the inline fill, and
    styles.css .map svg path.want); dark flat map #fb923c;
  * the globe, both themes: WISH_GLOBE_RGB [249, 115, 22] (#f97316);
  * the flat share image (dark card) #fb923c; the globe story image's legend
    the globe's own #f97316;
  * the ★ chips: light #9a3412 on #fdeadb, dark #fdba74 on #3b2210;
  * the visa chips (.visa.veasy) keep their blue.

What it holds them to, every value parsed out of styles.css / app.js:
  * WCAG contrast >= 3:1 against unmarked land and the map background, light
    (#e0e4e8 / #f7fafc) and dark (#3a434c / #161a1e);
  * CIE76 delta E (Lab, D65) >= 40 against Been's green, and >= 25 after a
    Machado 2009 deuteranopia simulation (severity 1.0, linear RGB);
  * on the globe, at the module's darkest and brightest light (L 0.62 and
    1.04, channel x L rounded, capped 255): the same against the land green,
    the ocean blue and Been's green as the vector globes draw them (vg.js
    VG_LAND, app.js VG_OCEAN and G_HL; B1-3 deleted the raster's G_LAND and
    G_OCEAN, which held the same two colours);
  * the flat share image: >= 3:1 against its land #243449 and >= 25 from its
    Been green #34d27b under deuteranopia;
  * chip text >= 4.5:1 in both themes;
  * no old blue anywhere in styles.css or app.js.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
CSS = open(os.path.join(ROOT, "public", "styles.css"), encoding="utf-8").read()
JS = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()
VGJS = open(os.path.join(ROOT, "public", "vg.js"), encoding="utf-8").read()


# ---- colour maths ---------------------------------------------------------
def rgb(c):
    if isinstance(c, str):
        c = c.strip().lstrip("#")
        if len(c) == 3:
            c = "".join(ch * 2 for ch in c)
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(c)


def lin(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def unlin(v):
    v = min(1.0, max(0.0, v))
    return 255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055)


def lum(c):
    r, g, b = (lin(x) for x in rgb(c))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def cr(a, b):
    """WCAG 2 contrast ratio."""
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def lab(c):
    r, g, b = (lin(x) for x in rgb(c))
    X = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    Y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    Z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    Xn, Yn, Zn = 0.95047, 1.0, 1.08883          # D65

    def f(t):
        return t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29
    fx, fy, fz = f(X / Xn), f(Y / Yn), f(Z / Zn)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def de(a, b):
    """CIE76 delta E."""
    return sum((p - q) ** 2 for p, q in zip(lab(a), lab(b))) ** 0.5


# Machado, Oliveira & Fernandes 2009, deuteranopia, severity 1.0 (linear RGB)
MACHADO_D = [[0.367322, 0.860646, -0.227968],
             [0.280085, 0.672501, 0.047413],
             [-0.011820, 0.042940, 0.968881]]


def deut(c):
    l = [lin(x) for x in rgb(c)]
    return tuple(unlin(sum(MACHADO_D[i][k] * l[k] for k in range(3))) for i in range(3))


def sh(c, L):
    """A globe colour under the module's light: channel x L rounded, capped 255."""
    return tuple(min(255, round(x * L)) for x in rgb(c))


# ---- values, parsed -------------------------------------------------------
def css_decl(selector, prop, dark=False):
    """The value of `prop` in the one-line rule for `selector` (outside any
    @media), the html[data-theme="dark"] copy when dark."""
    sel = ('html[data-theme="dark"] ' if dark else "") + selector
    for line in CSS.splitlines():
        m = re.match(r"\s*(.+?)\s*\{(.*)\}\s*$", line)
        if m and m.group(1) == sel:
            d = re.search(r"(?:^|;)\s*%s:\s*([^;]+)" % re.escape(prop), m.group(2))
            if d:
                return d.group(1).strip()
    return None


def js_rgb(name):
    m = re.search(r"\b%s = \[(\d+), (\d+), (\d+)\]" % name, JS)
    return tuple(int(x) for x in m.groups()) if m else None


WANT_L = css_decl(".map svg path.want", "fill")
WANT_D = css_decl(".map svg path.want", "fill", dark=True)
BOTH_L = css_decl(".map svg path.both", "stroke")
BOTH_D = css_decl(".map svg path.both", "stroke", dark=True)
WANT_G = js_rgb("WISH_GLOBE_RGB")
def js_css_rgb(name, src):
    m = re.search(r'\b%s = "rgb\((\d+),\s*(\d+),\s*(\d+)\)"' % name, src)
    return tuple(int(x) for x in m.groups()) if m else None


# what the vector globes draw: land (vg.js, vgPaintMap), the sea disc and ocean (app.js), Been (app.js G_HL)
G_LAND, G_OCEAN, G_HL = js_css_rgb("VG_LAND", VGJS), js_css_rgb("VG_OCEAN", JS), js_rgb("G_HL")
wc = re.search(r'\bWISH_COLOR = "(#[0-9a-f]{6})"', JS)
WISH_COLOR = wc.group(1) if wc else None
sw = re.search(r'const fill = marked \? "#34d27b" : wished \? "(#[0-9a-f]{6})" : "#243449"', JS)
SHARE_WANT = sw.group(1) if sw else None
CHIP_L_BG, CHIP_L_FG = css_decl(".chip2.rm.w", "background"), css_decl(".chip2.rm.w", "color")
CHIP_D_BG, CHIP_D_FG = css_decl(".chip2.rm.w", "background", True), css_decl(".chip2.rm.w", "color", True)

found = all(v for v in (WANT_L, WANT_D, WANT_G, G_LAND, G_OCEAN, G_HL, WISH_COLOR, SHARE_WANT,
                        CHIP_L_BG, CHIP_L_FG, CHIP_D_BG, CHIP_D_FG))
results.append(ok(found, "every want-to-go value found (flat map light/dark, globe, share image, chips) %r"
                  % ((WANT_L, WANT_D, WANT_G, SHARE_WANT, CHIP_L_BG, CHIP_L_FG, CHIP_D_BG, CHIP_D_FG),)))
if not found:
    print("\n%d/%d passed" % (sum(1 for r in results if r), len(results)))
    sys.exit(1)

# the values Doug approved
results.append(ok((WANT_L, WANT_D, WANT_G, SHARE_WANT) == ("#d9480f", "#fb923c", (249, 115, 22), "#fb923c"),
                  "the approved shades: #d9480f light map, #fb923c dark map and share image, [249,115,22] globe"))
results.append(ok(WISH_COLOR == WANT_L, "renderVisited's inline fill (WISH_COLOR) is the light map's want colour"))
results.append(ok(BOTH_L == WANT_L and BOTH_D == WANT_D
                  and re.search(r"\.map svg path\.both \{[^}]*stroke-width:\s*1\.8", CSS),
                  "Been + Want: the ring is the warm colour, still 1.8 wide"))
results.append(ok(G_HL == (10, 125, 40), "Been on the globe stays the site green #0a7d28"))

# ---- contrast -------------------------------------------------------------
results.append(ok(cr(WANT_L, "#e0e4e8") >= 3.0 and cr(WANT_L, "#f7fafc") >= 3.0,
                  "light: want stands off unmarked land and the map background (%.2f, %.2f)"
                  % (cr(WANT_L, "#e0e4e8"), cr(WANT_L, "#f7fafc"))))
results.append(ok(cr(WANT_D, "#3a434c") >= 3.0 and cr(WANT_D, "#161a1e") >= 3.0,
                  "dark: want stands off unmarked land and the map background (%.2f, %.2f)"
                  % (cr(WANT_D, "#3a434c"), cr(WANT_D, "#161a1e"))))
results.append(ok(de(WANT_L, "#0a7d28") >= 40 and de(deut(WANT_L), deut("#0a7d28")) >= 25,
                  "light: want vs Been, also for deuteranopia (dE %.1f, %.1f)"
                  % (de(WANT_L, "#0a7d28"), de(deut(WANT_L), deut("#0a7d28")))))
results.append(ok(de(WANT_D, "#34d27b") >= 40 and de(deut(WANT_D), deut("#34d27b")) >= 25,
                  "dark: want vs Been, also for deuteranopia (dE %.1f, %.1f)"
                  % (de(WANT_D, "#34d27b"), de(deut(WANT_D), deut("#34d27b")))))
for L in (0.62, 1.04):
    for name, ref in (("land", G_LAND), ("ocean", G_OCEAN), ("been", G_HL)):
        a, b = de(sh(WANT_G, L), sh(ref, L)), de(deut(sh(WANT_G, L)), deut(sh(ref, L)))
        results.append(ok(a >= 40 and b >= 25, "globe want vs %s at L=%s (dE %.1f, deut %.1f)" % (name, L, a, b)))
results.append(ok(cr(SHARE_WANT, "#243449") >= 3.0 and de(deut(SHARE_WANT), deut("#34d27b")) >= 25,
                  "flat share image: want vs land and Been (%.2f, deut dE %.1f)"
                  % (cr(SHARE_WANT, "#243449"), de(deut(SHARE_WANT), deut("#34d27b")))))
results.append(ok(cr(CHIP_L_FG, CHIP_L_BG) >= 4.5 and cr(CHIP_D_FG, CHIP_D_BG) >= 4.5,
                  "chip text readable in both themes (%.2f, %.2f)" % (cr(CHIP_L_FG, CHIP_L_BG), cr(CHIP_D_FG, CHIP_D_BG))))

# ---- nothing left behind --------------------------------------------------
results.append(ok(not re.search(r"#2b6cb0|#4f9bf0", CSS + JS, re.I), "no old want-to-go blue left"))
results.append(ok([l for l in CSS.splitlines() if "#e3f0fb" in l] == [".visa.veasy { background: #e3f0fb; color: #1763a6; }"],
                  "visa chips keep their blue"))
share_wants = re.findall(r'wished \? "(#[0-9a-f]{6})"', JS)
share_rings = re.findall(r'marked && wished \? \' ?stroke="(#[0-9a-f]{6})"', JS)
# the Antarctica medallion: the flat card's colours, or on the globe story (its only map there) the globes'
aq = re.search(r'const cB = globeArt \? "(#[0-9a-f]{6})" : "(#[0-9a-f]{6})", cW = globeArt \? "(#[0-9a-f]{6})" : "(#[0-9a-f]{6})";\s*'
               r'const mFill = aqBeen \? cB : aqWant \? cW : "#243449";\s*'
               r'const mStroke = aqBeen && aqWant \? ` stroke="\$\{cW\}" stroke-width="2.4"`', JS)
results.append(ok(share_wants == [SHARE_WANT] and share_rings == [SHARE_WANT]
                  and aq and aq.group(4) == SHARE_WANT and aq.group(2) == "#34d27b"
                  and aq.group(3) == "#%02x%02x%02x" % tuple(WANT_G) and aq.group(1) == "#0a7d28",
                  "the share image's countries, Antarctica medallion and Been+Want rings use the share want colour "
                  "(the medallion on the globe story the globes' %s)" % (aq.groups() if aq else None,)))
legend = re.findall(r'r="\d+" fill="(#[0-9a-f]{6})"/><text[^>]*>want to go<', JS)
globe_hex = "#%02x%02x%02x" % tuple(WANT_G) if WANT_G else None
flat_legend = [c for c in legend if c != globe_hex]
results.append(ok(len(flat_legend) == 2 and set(flat_legend) == {SHARE_WANT},
                  "the flat share image's two want-to-go legend dots use it too %r" % flat_legend))
# the globe story image (Task 8) shows the globe's own colours, so its legend dot is the globe's want
results.append(ok(legend.count(globe_hex) == 1 and len(legend) == 3,
                  "the globe story image's want-to-go legend dot is the globe's %s %r" % (globe_hex, legend)))

passed = sum(1 for r in results if r)
print("\n%d/%d passed" % (passed, len(results)))
sys.exit(0 if passed == len(results) else 1)
