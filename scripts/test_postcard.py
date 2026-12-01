"""The Top Picks postcard (a country at a glance): public/app.js
postcardFacts / postcardHTML, run under jsc (scripts/appjs_harness.js) on
scripts/parity/fixture_rates.json and fixture_advisories.json, public/ppp.json,
climate.json, activities.json, visa.json, visa-passport.json and slugs.json.

    /usr/bin/python3 scripts/test_postcard.py

What it holds the code to:
  * three facts in this order: 💰 prices in Top Picks' own words against the
    reader's home (aiPriceWords: plPhrase vs plAnchor(guidePassport())),
    🛂 the VISA_META label for the reader's passport ("your home country" on
    their own), then 📅 the best months (monthSpan of climate.best) or, on a
    row that already names a month, 🧳 "worth N–M days";
  * a non-US reader before /visa-passport.json lands: the visa fact holds its
    place (pending, a non-empty placeholder) and fills with the label after;
  * live rates out (round 10): no "no figure for Germany", the price fact is
    left out where nothing can be priced and a dollar-priced country still
    says "than the US"; no fact is pending once the loads are settled;
  * the markup: "Full guide →" is a real link to /guide/<slug>, the trip
    button reads "🧳 Add to trip" / "✓ On your trip", no photo means the
    flag inside the same .pcphoto box, every interpolated string escaped,
    a map's own fact appended last, and a map card's ✓ Been / ★ Want to go;
  * the photo (postcardPhoto): the guide hero's first (iconicPhotos, stubbed
    here), 330px with a 500px 2x, Wikimedia's thumbnail steps only (an
    unscaled original too), alt naming the place, a credit linking the file
    page; one lookup per country (the same promise), a failed or empty one
    resolves null and is asked again on the next open;
  * the grade tables' click (pcRowClick): a row, a badge or the name opens
    the postcard; cmd/ctrl/shift/middle on the name is left to the browser;
  * the globe badge (round 16, moved in round 18): one aria-hidden
    canvas.pcglobe in a row postcard, outside its photo box (after the words,
    before the ✕), none on a map card; styles.css shows it from 960px as a
    fixed 96-112px box in the card's right-hand space, narrower as a 72px
    badge over the photo's bottom-left corner (beside the words 601-959px,
    the flag then centred right of it; the strip on top at 600px and
    below), under the credit ⓘ, taking no taps; pcRender draws it, still,
    from globeBadge's cache (per country, screen density and size), at the
    size shown;
  * the facts' ⓘ (round 18): on a row postcard, at the end of the facts line
    right after the last fact (before any held empty line), one, with the
    same tip, no longer in the buttons row; held hidden in its slot (pcwait)
    while a fact before it still waits, so it shows once, in its final
    place; its touch target off the last fact and the buttons; a map card keeps it in its
    buttons row (its facts wrap as a row, the map's own fact a line to
    itself: there it would add a line).
    scripts/dev/postcard_check.mjs drives the rest in headless Chrome.
"""
import html, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
load = lambda *a: json.load(open(P(*a), encoding="utf-8"))
APP = open(P("public", "app.js"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()
FIX = {"rates": load("scripts", "parity", "fixture_rates.json"),
       "advisories": load("scripts", "parity", "fixture_advisories.json"),
       "ppp": load("public", "ppp.json"), "climate": load("public", "climate.json"),
       "activities": load("public", "activities.json"), "slugs": load("public", "slugs.json"),
       "visa": load("public", "visa.json"), "matrix": load("public", "visa-passport.json")}

DRIVER = r"""
const FIX = JSON.parse(read(FIX_PATH));
advisories = FIX.advisories; activities = FIX.activities; climate = FIX.climate; ppp = FIX.ppp;
lastRates = FIX.rates; visa = FIX.visa; visaMatrix = null;
SLUG2ISO = FIX.slugs; ISO2SLUG = {}; for (const k in SLUG2ISO) ISO2SLUG[SLUG2ISO[k]] = k;
const setOrigin = (o) => { localStorage.removeItem("fx_origin"); if (o) localStorage.setItem("fx_origin", o); };
const out = {};
const T = (name, f) => { try { out[name] = f(); } catch (e) { out[name] = { error: String(e && e.stack || e) }; } };
const card = (iso, o) => postcardHTML(iso, Object.assign({ rowHasMonth: false, mapFact: null, photo: null,
                                                          inTrip: false, secondary: false }, o || {}));
setOrigin("US");
T("a", () => postcardFacts("JP", { rowHasMonth: false, mapFact: null }));
T("a_want", () => "💰 " + plPhrase(priceLevel("JP") / plAnchor("US").pl, plAnchor("US").name));
T("a_months", () => "📅 " + monthSpan(climate.JP.best));
T("b", () => postcardFacts("JP", { rowHasMonth: true, mapFact: null }));
setOrigin("JP");
T("c", () => postcardFacts("JP", { rowHasMonth: false, mapFact: null }));
setOrigin("DE");
T("d", () => postcardFacts("JP", { rowHasMonth: false, mapFact: null }));
T("d_html", () => card("JP"));
T("d_map", () => card("JP", { secondary: true, mapFact: "💱 x" }));
visaMatrix = FIX.matrix;
T("d2", () => postcardFacts("JP", { rowHasMonth: false, mapFact: null }));
T("d2_want", () => "🛂 " + VISA_META[visaInfo("JP", "DE").status].label);
T("de_price", () => postcardFacts("TH", { rowHasMonth: false, mapFact: null }));
setOrigin("US");
T("e0", () => card("JP"));
T("e1", () => card("JP", { inTrip: true }));
T("f", () => card("JP", { photo: { src: "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/X.jpg/330px-X.jpg",
  srcset: "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/X.jpg/330px-X.jpg 1x", alt: "Fushimi Inari, Japan",
  credit: { text: "📷 Someone · CC BY-SA 4.0", href: "https://commons.wikimedia.org/wiki/File:X.jpg" } } }));
const keep = activities.JP;
activities = Object.assign({}, activities, { JP: Object.assign({}, keep, { summary: '<b>Temples</b> & "food"' }) });
T("g", () => card("JP", { photo: { src: 'https://upload.wikimedia.org/x.jpg"><script>', srcset: "", alt: '<img src=x onerror=alert(1)>',
  credit: { text: '<i>me</i>', href: 'https://commons.wikimedia.org/wiki/File:"x' } }, mapFact: esc("💱 <JPY>") }));
activities = FIX.activities;
const MF = "💱 JPY: your USD +1.2% vs 1-yr avg after inflation";
T("h", () => postcardFacts("JP", { rowHasMonth: false, mapFact: MF }));
T("h_html", () => card("JP", { mapFact: MF, secondary: true }));
T("noguide", () => [!!(activities.TO || climate.TO), card("TO", { secondary: true, settled: true })]);
// The facts' ⓘ names the reader's passport ("your Indian passport", never "a Indian").
const keepVM = visaMatrix; visaMatrix = FIX.matrix;
T("tip_in", () => { setOrigin("IN"); return postcardTip("TH", postcardFacts("TH", { settled: true })); });
T("tip_br", () => { setOrigin("IE"); return postcardTip("TH", postcardFacts("TH", { settled: true })); });
// A fact this open showed waiting keeps its line once the loads leave it out:
// a German reader on the Faroes (no visa entry for any passport).
T("hold_fo", () => { setOrigin("DE"); return [postcardFacts("FO", { settled: true }).map((f) => f.k), card("FO", { settled: true, hold: ["visa"] })]; });
T("hold_jp", () => { setOrigin("DE"); return card("JP", { settled: true, hold: ["visa"] }); });
T("hold_none", () => { setOrigin("DE"); return card("FO", { settled: true }); });
setOrigin("US"); visaMatrix = keepVM;
// The grade tables' click delegate: what a click on a row does.
T("click", () => [
  pcRowClick({ row: true, link: false, mods: false }), pcRowClick({ row: true, link: true, mods: false }),
  pcRowClick({ row: true, link: true, mods: true }), pcRowClick({ row: true, link: false, mods: true }),
  pcRowClick({ row: false, link: true, mods: false })]);
// Live rates out (round 10): a German reader can't be priced today, nor can Japan.
lastRates = null; ratesDown = true; setOrigin("DE");
T("r_jp", () => postcardFacts("JP", { rowHasMonth: false, mapFact: null }));
T("r_ec", () => postcardFacts("EC", { rowHasMonth: false, mapFact: null }));
T("r_ec_want", () => aiPriceWords("EC", plAnchor("DE").name));
// Settled with nothing loaded: nothing pending, nothing invented.
lastRates = FIX.rates; ratesDown = false; setOrigin("FR"); visaMatrix = null;
const keepC = climate; climate = null;
T("s_pending", () => postcardFacts("JP", { rowHasMonth: false, mapFact: null }));
T("s_settled", () => postcardFacts("JP", { rowHasMonth: false, mapFact: null, settled: true }));
climate = keepC;
// The photo loader, on a stubbed iconicPhotos (the guide hero's lookup).
// wmThumbAt measures a file name's bytes with TextEncoder, which browsers
// have and jsc doesn't.
if (typeof TextEncoder === "undefined") this.TextEncoder = function () { this.encode = (s) => ({ length: unescape(encodeURIComponent(s)).length }); };
const W = "https://upload.wikimedia.org/wikipedia/commons/";
let calls = 0, mode = "ok";
iconicPhotos = async (iso) => {
  calls++;
  if (mode === "throw") throw new Error("api down");
  if (mode === "empty") return [];
  if (iso === "IS") return [{ thumb: W + "a/ab/Small_falls.jpg", full: W + "a/ab/Small_falls.jpg", w: 900, file: "Small_falls.jpg", place: "Gullfoss" }];
  return [{ thumb: W + "thumb/1/12/Fushimi.jpg/1600px-Fushimi.jpg", full: W + "1/12/Fushimi.jpg", file: "Fushimi.jpg", place: "Fushimi Inari-taisha", ar: 1.5 },
          { thumb: W + "thumb/3/34/Second.jpg/1600px-Second.jpg", full: W + "3/34/Second.jpg", file: "Second.jpg", place: "Kyoto" }];
};
(async () => {
  setOrigin("US");
  const p1 = postcardPhoto("JP"), p2 = postcardPhoto("JP");
  out.ph_same = p1 === p2;
  out.ph = await p1;
  out.ph_calls1 = calls;
  out.ph_again = (await postcardPhoto("JP")) === out.ph;
  out.ph_calls2 = calls;
  out.ph_now = postcardPhotoNow("JP") === out.ph;
  out.ph_orig = await postcardPhoto("IS");
  out.ph_html = postcardHTML("JP", { rowHasMonth: false, mapFact: null, photo: out.ph, inTrip: false, secondary: false });
  mode = "throw"; calls = 0;
  out.ph_throw = await postcardPhoto("TH");
  out.ph_throw_retry = (await postcardPhoto("TH"), calls);
  mode = "empty";
  out.ph_empty = await postcardPhoto("VN");
  print(JSON.stringify(out));
})().catch((e) => print(JSON.stringify({ error: String(e && e.stack || e) })));
"""

with tempfile.TemporaryDirectory() as d:
    fp, sp = os.path.join(d, "fix.json"), os.path.join(d, "run.js")
    json.dump(FIX, open(fp, "w"))
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n" + DRIVER.replace("FIX_PATH", json.dumps(fp)))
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
results.append(ok(not errs, "every case ran %s" % (json.dumps(errs)[:600] if errs else "")))

ks = lambda facts: [f["k"] for f in facts] if isinstance(facts, list) else facts
fact = lambda facts, k: next((f for f in facts if f["k"] == k), None) if isinstance(facts, list) else None
txt = lambda h: html.unescape(re.sub(r"<[^>]+>", "", h if isinstance(h, str) else ""))
S = lambda k: js.get(k) if isinstance(js.get(k), str) else ""

# (a) the three facts, in order, in Top Picks' words
a = js.get("a")
results.append(ok(ks(a) == ["price", "visa", "months"], "JP for a US reader: price, visa, months (%s)" % ks(a)))
pa = fact(a, "price")
results.append(ok(pa and txt(pa["html"]) == S("a_want") and re.search(r"(cheaper|pricier) than the US|about the same as the US", txt(pa["html"])),
                  "price fact is plPhrase vs plAnchor(guidePassport()) (%r)" % (pa and txt(pa["html"]))))
va = fact(a, "visa")
results.append(ok(va and txt(va["html"]) == "🛂 Visa-free" and not va["pending"], "visa fact is VISA_META's label (%r)" % (va and va["html"])))
ma = fact(a, "months")
results.append(ok(ma and txt(ma["html"]) == S("a_months"), "months fact is monthSpan(climate.best) (%r)" % (ma and ma["html"])))
results.append(ok(isinstance(a, list) and all(not f["pending"] for f in a), "nothing pending with everything loaded"))

# (b) a row that names a month: days instead of months
b = js.get("b")
results.append(ok(ks(b) == ["price", "visa", "days"] and txt((fact(b, "days") or {}).get("html")) == "🧳 worth 10–21 days",
                  "rowHasMonth: third fact is 🧳 worth 10–21 days (%s)" % (b if not isinstance(b, list) else [txt(f["html"]) for f in b])))

# (c) the reader's own country
c = js.get("c")
vc = fact(c, "visa")
results.append(ok(vc and "your home country" in txt(vc["html"]), "own country: 🛂 your home country (%r)" % (vc and vc["html"])))
pc = fact(c, "price")
results.append(ok(not pc or "than Japan" not in txt(pc["html"]), "own country: no 'cheaper than Japan' about Japan (%r)" % (pc and pc["html"])))

# (d) a German reader before the matrix lands, and after
d = js.get("d")
vd = fact(d, "visa")
results.append(ok(vd and vd["pending"] and txt(vd["html"]).strip() not in ("", "🛂"),
                  "DE before visa-passport.json: visa fact pending with a reserved placeholder (%r)" % vd))
results.append(ok(ks(d) == ["price", "visa", "months"], "DE before the matrix: still three facts in order (%s)" % ks(d)))
results.append(ok('class="pcfact pcpend" data-k="visa"' in S("d_html"), "the pending fact is marked in the markup"))
d2 = js.get("d2")
vd2 = fact(d2, "visa")
results.append(ok(vd2 and not vd2["pending"] and txt(vd2["html"]) == S("d2_want"), "DE after the matrix: the label (%r)" % (vd2 and vd2["html"])))
pde = fact(js.get("de_price"), "price")
results.append(ok(pde and "than Germany" in txt(pde["html"]), "DE reader, rates in: prices against Germany (%r)" % (pde and pde["html"])))

# (e) the buttons
e0, e1 = S("e0"), S("e1")
g = re.search(r'<a [^>]*href="([^"]+)"[^>]*>([^<]*)</a>', e0[e0.find("pcguide") - 40:] if "pcguide" in e0 else "")
results.append(ok(g and g.group(1) == "/guide/japan" and g.group(2) == "Full guide →", "Full guide → links /guide/japan (%s)" % str(g and g.groups())))
results.append(ok("🧳 Add to trip" in txt(e0) and "On your trip" not in txt(e0), "not on the trip: 🧳 Add to trip"))
results.append(ok("✓ On your trip" in txt(e1) and "Add to trip" not in txt(e1), "on the trip: ✓ On your trip"))
results.append(ok("✓ Been" not in txt(e0) and "Want to go" not in txt(e0), "a row's postcard has just the two buttons"))

# (f) the photo box
m0 = re.search(r'<div class="pcphoto[^"]*">(.*?)</div>', e0, re.S)
results.append(ok(m0 and "🇯🇵" in m0.group(1) and "<img" not in m0.group(1), "no photo: the flag inside .pcphoto"))
f = S("f")
m1 = re.search(r'<div class="pcphoto[^"]*">(.*?)</div>', f, re.S)
results.append(ok(m1 and '<img class="pcimg"' in m1.group(1) and 'alt="Fushimi Inari, Japan"' in m1.group(1)
                  and "330px-X.jpg" in m1.group(1) and "pccredit" in m1.group(1),
                  "a photo: the img (alt = the place) and its credit ⓘ inside the same box"))

# (g) escaping
gg = S("g")
results.append(ok("&lt;b&gt;Temples&lt;/b&gt; &amp; &quot;food&quot;" in gg and "<b>Temples" not in gg, "summary escaped"))
results.append(ok("<img src=x" not in gg and "<script>" not in gg and "<i>me" not in gg and '"x"' not in gg,
                  "photo alt, src, credit text and href escaped"))
results.append(ok("💱 &lt;JPY&gt;" in gg, "the map fact goes in as given (already escaped by its maker)"))

# (h) a map card
h = js.get("h")
results.append(ok(ks(h) == ["price", "visa", "months", "map"] and (fact(h, "map") or {}).get("html") == "💱 JPY: your USD +1.2% vs 1-yr avg after inflation",
                  "mapFact appended last as k=map (%s)" % ks(h)))
hh = S("h_html")
results.append(ok("✓ Been" in txt(hh) and "★ Want to go" in txt(hh) and "Full guide →" in txt(hh) and "Add to trip" in txt(hh),
                  "secondary: ✓ Been and ★ Want to go beside the two buttons"))
results.append(ok("Japan" in txt(hh), "a map card names its country"))

ti, tb = S("tip_in"), S("tip_br")
results.append(ok("🛂 Entry with your Indian passport" in ti and "for a Indian" not in ti,
                  "the facts' ⓘ: 'Entry with your Indian passport' (%r)" % ti[ti.find("🛂"):][:70]))
results.append(ok("🛂 Entry with your Irish passport" in tb, "and 'your Irish passport' (%r)" % tb[tb.find("🛂"):][:70]))
hf = js.get("hold_fo")
results.append(ok(isinstance(hf, list) and "visa" not in hf[0] and 'class="pchold" data-hold="visa" aria-hidden="true">&nbsp;</span>' in hf[1],
                  "a fact shown waiting, then left out, keeps an empty line (%s)" % (hf[0] if isinstance(hf, list) else hf)))
results.append(ok("pchold" not in S("hold_jp") and 'data-k="visa"' in S("hold_jp"), "a held fact that filled in has no empty line beside it"))
results.append(ok("pchold" not in S("hold_none"), "no hold, no empty line (a fact never shown waiting)"))
# The grade badges' tips: a click opens the postcard, so none says "click for" a Data table or tab.
gt = re.sub(r"^\s*//.*$", "", APP[APP.find("function renderGradeTable("):APP.find("function pcRowClick(")], flags=re.M)
results.append(ok(gt and not re.search(r"[Cc]lick for", gt), "no grade badge tip says 'click for …' (%s)"
                  % re.findall(r".{0,30}[Cc]lick for.{0,30}", gt)[:3]))

ng = js.get("noguide")
results.append(ok(isinstance(ng, list) and ng[0] is False and "Full guide" not in ng[1] and "Add to trip" in txt(ng[1]),
                  "a place with no guide (Tonga) gets no Full guide →, as the old map card"))

# The globe badge (round 16; round 18 took it off the photo): a row's postcard only, outside its
# photo box, after the words and before the ✕, decorative.
BADGE_RE = r'<canvas class="pcglobe" width="\d+" height="\d+" aria-hidden="true"></canvas>'
pbox = lambda h: (re.search(r'<div class="pcphoto[^"]*">(.*?)</div>', h, re.S) or re.search("$^", "")) if isinstance(h, str) else None
for k, what in (("e0", "no photo"), ("f", "a photo"), ("e1", "on the trip"), ("ph_html", "the loader's photo")):
    h = S(k); b = pbox(h)
    results.append(ok(h.count("pcglobe") == 1 and re.search(BADGE_RE, h) and b and "pcglobe" not in b.group(1),
                      "a row's postcard (%s): one aria-hidden globe canvas, not inside .pcphoto (%d)" % (what, h.count("pcglobe"))))
    gi, bi, xi = h.find("pcglobe"), h.find('<div class="pcbody">'), h.find('class="pcclose"')
    results.append(ok(0 <= bi < gi < xi, "  ... after the words (.pcbody) and before the ✕ (%d < %d < %d)" % (bi, gi, xi)))
results.append(ok("pcglobe" not in S("h_html") and "pcglobe" not in (ng[1] if isinstance(ng, list) else "x pcglobe"),
                  "a map card (secondary) has no badge: it sits under its own map"))

# The facts' ⓘ (round 18): on a row postcard, right after the last fact, inside the facts line.
def facts_p(h):
    m = re.search(r'<p class="pcfacts">(.*?)</p>', h, re.S) if isinstance(h, str) else None
    return m.group(1) if m else ""
def btns(h):
    m = re.search(r'<div class="pcbtns">(.*?)</div>', h, re.S) if isinstance(h, str) else None
    return m.group(1) if m else ""
INFO_RE = r'<span class="muted pcinfo(?: pcwait)?" data-tip="([^"]*)" title="">ⓘ</span>'
for k, what in (("e0", "US reader"), ("e1", "on the trip"), ("f", "a photo"), ("d_html", "DE reader, visa pending"), ("hold_jp", "a held fact filled in")):
    h = S(k); fp, bt = facts_p(h), btns(h)
    m = re.search(INFO_RE, fp)
    last = max(fp.rfind('class="pcfact'), 0)
    results.append(ok(h.count("pcinfo") == 1 and m and "pcinfo" not in bt,
                      "a row's postcard (%s): one ⓘ, inside .pcfacts, none in .pcbtns" % what))
    results.append(ok(m and fp.find("pcinfo") > last and not re.search(r'class="pcfact', fp[fp.find("pcinfo"):]),
                      "  ... right after the last fact (%s)" % (fp[fp.find("pcinfo") - 60:fp.find("pcinfo") + 10] if m else fp[-120:])))
hf1 = hf[1] if isinstance(hf, list) else ""
fp = facts_p(hf1)
results.append(ok(fp.find("pcinfo") >= 0 and fp.find("pchold") > fp.find("pcinfo"),
                  "a held empty line comes after the ⓘ, which stays on the last fact's line (%s)" % fp[-200:]))
tip_e0 = re.search(INFO_RE, facts_p(S("e0")))
results.append(ok(tip_e0 and "💰" in html.unescape(tip_e0.group(1)) and "🛂" in html.unescape(tip_e0.group(1)) and "📅" in html.unescape(tip_e0.group(1)),
                  "  ... with the one tip covering every fact (%r)" % (tip_e0 and html.unescape(tip_e0.group(1))[:80])))
hh_b, hh_f = btns(S("h_html")), facts_p(S("h_html"))
results.append(ok(re.search(INFO_RE, hh_b) and "pcinfo" not in hh_f and S("h_html").count("pcinfo") == 1,
                  "a map card keeps its ⓘ in its buttons row (its facts wrap; the map's own fact is a line to itself)"))
# While a fact before it still waits ("🛂 …" for a non-US reader's late visa table), the ⓘ is held hidden
# in its slot (pcwait), so it shows once, in its final place, instead of jumping right as the fact fills in.
PW = lambda h: 'class="muted pcinfo pcwait"' in h
results.append(ok(PW(S("d_html")) and 'class="pcfact pcpend"' in S("d_html"),
                  "a fact still waiting: the ⓘ is held hidden in its place (pcwait) (%s)" % facts_p(S("d_html"))[-160:]))
results.append(ok(not [k for k in ("e0", "e1", "f", "hold_jp", "ph_html") if "pcwait" in S(k)] and all(S(k) for k in ("e0", "e1", "f", "hold_jp", "ph_html")),
                  "  ... nothing waiting: a plain ⓘ (no pcwait)"))
results.append(ok("pcpend" in S("d_map") and "pcwait" not in S("d_map") and re.search(INFO_RE, btns(S("d_map"))),
                  "  ... a map card's ⓘ (at the end of its buttons, nothing before it fills in) never waits"))

CSS = open(P("public", "styles.css"), encoding="utf-8").read()
CSSNC = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
def rule(sel, css=CSSNC):
    m = re.search(r"(?:^|[}\s])" + re.escape(sel) + r"\s*\{([^}]*)\}", css)
    return {k.strip(): v.strip() for k, v in (d.split(":", 1) for d in m.group(1).split(";") if ":" in d)} if m else {}
def media(q, css=CSSNC, blocks=False):
    """The body of every @media block whose query is q, joined (blocks: as a list)."""
    out, i = [], 0
    while True:
        i = css.find("@media " + q + " {", i)
        if i < 0: return out if blocks else "\n".join(out)
        j, depth = css.index("{", i) + 1, 1
        k = j
        while depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0); k += 1
        out.append(css[j:k - 1]); i = k
pg, pcr = rule(".pcglobe"), rule(".pcphoto a.pccredit[data-tip]")
BESIDE_Q, NARROW_Q = "(min-width: 960px)", "(min-width: 601px) and (max-width: 959.98px)"
narrow_css = media(NARROW_Q)
outside = CSSNC.replace(narrow_css, "") if narrow_css else CSSNC
results.append(ok(".pcphoto:has(.pcglobe)" not in CSSNC and not re.search(r"padding-left:\s*78px", outside)
                  and re.search(r"\.postcard:not\(\.pcmap\) \.pcphoto\s*\{\s*padding-left:\s*78px;?\s*\}", narrow_css or ""),
                  "the photo's 78px left padding (the flag clear of the badge) only where the badge is on the photo beside the words (601-959px)"))
zg, zc = pg.get("z-index"), pcr.get("z-index")
results.append(ok(zg and zc and zg.isdigit() and zc.isdigit() and int(zg) < int(zc), "the badge sits under the credit ⓘ (z-index %s < %s)" % (zg, zc)))
results.append(ok(pg.get("pointer-events") == "none", "the badge takes no clicks (%s)" % pg.get("pointer-events")))
results.append(ok(pg.get("position") == "absolute" and pg.get("width") == "72px" and pg.get("height") == "72px"
                  and pg.get("left") == "18px" and pg.get("top") == "calc(50% - 22px)",
                  "601-959px: a 72px badge 6px in from the bottom-left of the photo (12px in, centred in the card) (%s)" % pg))
wide, phone = rule(".pcglobe", media(BESIDE_Q)), rule(".pcglobe", media("(max-width: 600px)"))
px = lambda v: int(v[:-2]) if isinstance(v, str) and re.fullmatch(r"\d+px", v) else None
results.append(ok(wide.get("position") == "static" and px(wide.get("width")) and 96 <= px(wide.get("width")) <= 112
                  and wide.get("height") == wide.get("width") and wide.get("flex") == "none",
                  "from 960px: a static, fixed %s box beside the words (96-112px, flex: none) (%s)" % (wide.get("width"), wide)))
results.append(ok(phone.get("left") == "16px" and phone.get("top") == "52px" and "width" not in phone,
                  "600px and below: the 72px badge over the photo strip's bottom-left corner (16px, 52px) (%s)" % phone))
# Round 24 (Doug, 2026-12-01): from 960px the globe sits right after the words, not pushed to the far right
# with the spare room between them: the words take the width they need (flex-basis var(--pcw), which
# pcPin sets when the card opens, auto until then), the globe a 24-32px gap after them, the spare room
# right of the globe by the ✕. Narrower screens and map cards keep .pcbody's flex: 1.
pcb_w = rule(".postcard:not(.pcmap) .pcbody", media(BESIDE_Q))
results.append(ok(pcb_w.get("flex") == "0 1 var(--pcw, auto)" and rule(".pcbody").get("flex") == "1"
                  and ".pcbody" not in media(NARROW_Q) and "--pcw" not in re.sub("|".join(map(re.escape, media(BESIDE_Q, blocks=True))), "", CSSNC),
                  "from 960px a row postcard's words take the width they need (flex: 0 1 var(--pcw, auto)), "
                  "everywhere else all the room (flex: 1) (%s / %s)" % (pcb_w, rule(".pcbody").get("flex"))))
cgap = px(rule(".postcard").get("gap"))
gml = px(wide.get("margin-left")) or 0
results.append(ok(cgap and 24 <= cgap + gml <= 32 and not wide.get("margin-right") and "margin" not in wide,
                  "  ... and the globe a short gap after them: the card's %spx gap + its %spx margin = %spx (24-32px)"
                  % (cgap, gml, (cgap or 0) + gml)))
# The visa fact a non-US reader's late table fills in ("🛂 …" → "🛂 Visa req'd": up to 54px wider at 13.5px,
# 4em, measured over every country for five readers) must not widen the words after the card opened: the
# waiting ⓘ holds that room after it.
pww = rule(".postcard:not(.pcmap) .pcfacts .pcinfo.pcwait", media(BESIDE_Q))
mr = re.fullmatch(r"(\d+(?:\.\d+)?)em", pww.get("margin-right", ""))
results.append(ok(mr and 4 <= float(mr.group(1)) <= 5.5 and set(pww) == {"margin-right"},
                  "from 960px a waiting ⓘ holds room for the widest visa label after it (margin-right %s, 4-5.5em) (%s)"
                  % (pww.get("margin-right"), pww)))
mq = re.search(r'PC_BADGE_MQ = window\.matchMedia \? window\.matchMedia\("([^"]+)"\)', APP)
pxs = re.search(r"pcBadgePx = \(\) => \(PC_BADGE_MQ && PC_BADGE_MQ\.matches \? (\d+) : (\d+)\)", APP)
results.append(ok(mq and mq.group(1) == BESIDE_Q and pxs and int(pxs.group(1)) == px(wide.get("width")) and pxs.group(2) == "72",
                  "app.js draws the badge at the size styles.css shows (%s: %s / 72px) (%s, %s)"
                  % (BESIDE_Q, wide.get("width"), mq and mq.group(1), pxs and pxs.groups())))
# The facts' ⓘ: a waiting one hidden with its slot kept (so nothing after it moves and the line's
# room for it is the same); its touch target (the [data-tip]::after rule, -9px all round elsewhere) kept
# off its neighbours: not over the last fact (5px margin before it) nor the buttons (the body's 7px gap
# + their 1px margin below the facts line), still 24px or more across.
pw = rule(".pcfacts .pcinfo.pcwait")
results.append(ok(pw == {"visibility": "hidden"}, "a waiting ⓘ is hidden, its slot kept (visibility: hidden) (%s)" % pw))
pi, pa = rule(".pcfacts .pcinfo"), rule(".postcard .pcfacts .pcinfo[data-tip]::after")
iv = [float(v) for v in re.findall(r"(-?\d+(?:\.\d+)?)px", pa.get("inset", ""))]
gap = (px(rule(".pcbody").get("gap")) or 0) + (px(rule(".pcbtns").get("margin-top")) or 0)
results.append(ok(len(iv) == 4 and px(pi.get("margin-left")) and -iv[3] < px(pi.get("margin-left")) and gap and -iv[2] < gap
                  and px(pi.get("width")) - iv[1] - iv[3] >= 24 and -iv[0] >= 9 and -iv[1] >= 9,
                  "the ⓘ's touch target clear of the last fact (%s < margin %s) and the buttons (%s < gap %spx), %spx across (%s)"
                  % (len(iv) == 4 and -iv[3], pi.get("margin-left"), len(iv) == 4 and -iv[2], gap,
                     len(iv) == 4 and px(pi.get("width") or "0px") - iv[1] - iv[3], pa)))
def body(name):
    i = APP.find("\nfunction " + name + "(")
    j = APP.find("\nfunction ", i + 10)
    return APP[i:j] if i >= 0 else ""
results.append(ok("pcBadge(" in body("pcRender") and "pcBadge(" not in body("renderCountryCard"),
                  "the row postcard draws its badge (pcRender), a map card doesn't"))
# pcPin: the words' width taken once when the card opens (from 960px), kept on its row for as long as it
# stays open, so a fact filling in, a fact left out or the trip button's other label never slides the
# globe (taken again only for another From country, the reader's own change); the width they need (flex
# none, rounded up so the one line never wraps for a fraction), or all the room when opened before the
# app's data (a served row: the one line still empty, a fact other than the visa one waiting); nothing
# below 960px; a screen that crosses 960px with a card open pins then.
pp = body("pcPin")
pr = body("pcRender")
results.append(ok(pp and "pcPin(el" in pr and pr.find("td.innerHTML = postcardHTML") < pr.find("pcPin(el") and "pcPin(" not in body("renderCountryCard"),
                  "the row postcard pins its words' width after drawing them (pcRender → pcPin), a map card doesn't"))
results.append(ok(pp and "PC_BADGE_MQ.matches" in pp and re.search(r'el\.getAttribute\("data-pcw-for"\) === home\) return', pp)
                  and 'const home = guidePassport()' in pp and 'el.setAttribute("data-pcw-for", home)' in pp
                  and pp.count('setProperty("--pcw"') == 2 and 'style.flex = "none"' in pp and "Math.ceil(" in pp,
                  "  ... from 960px only, once per open and From country (data-pcw-for), the width they need rounded up (%s)"
                  % re.sub(r"\s+", " ", pp)[:160]))
results.append(ok(pp and re.search(r'!activities \|\| b\.querySelector\(\'\.pcpend:not\(\[data-k="visa"\]\)\'\)\) \{ el\.style\.setProperty\("--pcw", "100%"\)', pp),
                  "  ... all the room when opened before the app's data (no one line yet, a fact other than the visa one waiting)"))
mql = APP[APP.find("if (PC_BADGE_MQ) {"):APP.find("if (PC_BADGE_MQ) {") + 400]
results.append(ok("pcPin(_pcOpen.el)" in mql, "  ... and a screen that crosses 960px with a card open pins it then"))
gb = body("globeBadge")
results.append(ok(gb and "requestAnimationFrame" not in gb and "requestAnimationFrame" not in body("pcBadge"), "the badge is drawn once, static (no animation frame)"))
results.append(ok(re.search(r"function globeBadge\(iso, size\)", APP) and re.search(r"key = iso \+ \"\|\" \+ dpr \+ \"\|\" \+ size", gb)
                  and re.search(r"globeBadge\(iso, \w+\)", body("pcBadge")),
                  "globeBadge draws the size asked for, cached per country, screen density and size; pcBadge asks for the shown size"))

# The delegate's decision
results.append(ok(js.get("click") == ["toggle", "toggle", "browser", "toggle", ""],
                  "a row or its name toggles the postcard; cmd/ctrl/shift/middle on the name is the browser's; "
                  "outside the grade tables, not ours (%s)" % js.get("click")))

# Live rates out
rj, rec = js.get("r_jp"), js.get("r_ec")
results.append(ok(isinstance(rj, list) and fact(rj, "price") is None and all("no figure" not in f["html"] for f in rj),
                  "rates out, DE reader, Japan: no price fact, no 'no figure for' (%s)" % rj))
pe = fact(rec, "price")
results.append(ok(pe and txt(pe["html"]) == "💰 " + S("r_ec_want") and "than the US" in pe["html"] and "no figure" not in pe["html"],
                  "rates out, DE reader, Ecuador: '%s'" % (pe and txt(pe["html"]))))
results.append(ok(isinstance(rj, list) and not any(f["pending"] for f in rj), "rates known down: nothing waits for them"))

# Pending vs settled
sp_, ss = js.get("s_pending"), js.get("s_settled")
results.append(ok(isinstance(sp_, list) and (fact(sp_, "months") or {}).get("pending") and (fact(sp_, "visa") or {}).get("pending"),
                  "climate and the matrix still loading: months and visa pending (%s)" % sp_))
results.append(ok(isinstance(ss, list) and not any(f["pending"] for f in ss) and fact(ss, "months") is None and fact(ss, "visa") is None,
                  "settled with neither: both left out, nothing pending (%s)" % ss))

# The photo loader
STEPS = {20, 40, 60, 120, 250, 330, 400, 500, 960, 1280, 1920, 3840}
ph, po = js.get("ph"), js.get("ph_orig")
widths = lambda p: [int(w) for w in re.findall(r"/(\d+)px-", (p or {}).get("src", "") + " " + (p or {}).get("srcset", ""))]
results.append(ok(isinstance(ph, dict) and "/330px-Fushimi.jpg" in ph.get("src", "") and "Second" not in json.dumps(ph),
                  "the hero's first photo, at 330px (%s)" % (ph or {}).get("src")))
results.append(ok(isinstance(ph, dict) and "/500px-Fushimi.jpg 2x" in ph.get("srcset", "") and "/330px-Fushimi.jpg 1x" in ph.get("srcset", ""),
                  "500px on a 2x screen (%s)" % (ph or {}).get("srcset")))
results.append(ok(isinstance(ph, dict) and ph.get("alt") == "Fushimi Inari-taisha, Japan", "alt names the place (%r)" % (ph or {}).get("alt")))
results.append(ok(isinstance(ph, dict) and (ph.get("credit") or {}).get("href", "").endswith("File:Fushimi.jpg")
                  and "Wikimedia Commons" in (ph.get("credit") or {}).get("text", ""),
                  "credit links the file page before its author is known (%s)" % (ph or {}).get("credit")))
results.append(ok(isinstance(po, dict) and "/thumb/a/ab/Small_falls.jpg/330px-Small_falls.jpg" in po.get("src", "")
                  and "/500px-Small_falls.jpg 2x" in po.get("srcset", ""),
                  "an unscaled original gets real thumbnails (%s | %s)" % ((po or {}).get("src"), (po or {}).get("srcset"))))
bad = [w for w in widths(ph) + widths(po) if w not in STEPS]
results.append(ok(widths(ph) and widths(po) and not bad, "only Wikimedia's thumbnail steps (%s)" % (widths(ph) + widths(po))))
results.append(ok(js.get("ph_same") is True and js.get("ph_calls1") == 1 and js.get("ph_again") is True and js.get("ph_calls2") == 1,
                  "one lookup per country: the same promise, iconicPhotos asked once (%s, %s)" % (js.get("ph_calls1"), js.get("ph_calls2"))))
results.append(ok(js.get("ph_now") is True, "postcardPhotoNow hands back the landed photo at once (no flicker on a redraw)"))
pm = re.search(r'<div class="pcphoto[^"]*">(.*?)</div>', S("ph_html"), re.S)
results.append(ok(pm and "330px-Fushimi.jpg" in pm.group(1) and "500px-Fushimi.jpg 2x" in pm.group(1), "the loader's photo drops into the markup"))
results.append(ok(js.get("ph_throw") is None and "ph_throw" in js, "a lookup that throws resolves null"))
results.append(ok(js.get("ph_throw_retry") == 2, "and is asked again on the next open (calls %s)" % js.get("ph_throw_retry")))
results.append(ok(js.get("ph_empty") is None and "ph_empty" in js, "no photo found: null (the flag shows)"))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
