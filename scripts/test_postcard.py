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
    fixed 96-112px box right after the words (round 24: pcPin keeps the
    words' width + a 4px pad per From country and fact set, taken again
    only inside the reader's own input, never for the From the page seeds
    from /api/geo; owed while off screen, taken when the reader shows the
    card; where the one line wraps, laid out in the room it had before and
    kept as wide as its widest line there, taken again on a resize; all the
    room on a machine-translated page, re-pinned when translation turns on
    or off), narrower as a 72px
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
// pcPin (round 24): the words' width a row postcard keeps from 960px, decided on stubs (jsc has no
// layout): the body's width is base (+ extra with "✓ On your trip" on its button) while measured
// (flex: none), else --pcw, no wider than room (the room left beside the photo and the globe; '100%' is
// all of it); the facts and buttons rows end at factsEnd / btnEnd (+ extra with "✓ On your trip"), the
// one line's widest line, as it wraps in the room, at lineEnd (pcRowEnd / pcLineEnd stubbed); time is
// ours (performance.now), input is pcInputStamp.
T("pin", () => {
  const keepMQ = PC_BADGE_MQ.matches, keepNow = performance.now, keepA = activities, keepRow = pcRowEnd, keepLine = pcLineEnd;
  const html = document.documentElement, keepLang = html.lang;
  PC_BADGE_MQ.matches = true;
  let now = 5000; performance.now = () => now;
  pcRowEnd = (row) => (row ? row.end() : 0);
  pcLineEnd = (b) => b.lineEnd;
  const mk = (m, base, extra, label) => {
    const at = {}, st = {}, trip = { textContent: label || "🧳 Add to trip" };
    const on = () => (trip.textContent.indexOf("✓") === 0 ? extra : 0);
    const b = { style: { flex: "" }, pend: null, base, room: 9999, factsEnd: 0, btnEnd: 0, lineEnd: 0,
      querySelector: (s) => (s === ".pctrip" ? trip : s.indexOf(".pcpend") === 0 ? b.pend : s === ".pcfacts" ? facts : s === ".pcbtns" ? btns : null),
      getBoundingClientRect: () => {
        if (b.hid) return { left: 0, width: 0 };
        if (b.style.flex === "none") return { left: 0, width: b.base + on() };
        const v = st["--pcw"] || "100%";
        return { left: 0, width: Math.min(b.room, /px$/.test(v) ? parseFloat(v) : b.room) };
      } };
    const facts = { end: () => b.factsEnd }, btns = { end: () => (b.btnEnd ? b.btnEnd + on() : 0) };
    const tr = { dataset: { m: m ? "3" : "" }, querySelectorAll: () => [] };
    const el = { isConnected: true, previousElementSibling: tr, getAttribute: (k) => (k in at ? at[k] : null), setAttribute: (k, v) => { at[k] = String(v); },
      removeAttribute: (k) => { delete at[k]; }, style: { setProperty: (k, v) => { st[k] = v; } }, querySelector: (s) => (s === ".pcbody" ? b : null) };
    const snap = () => [at["data-pcw-for"] === undefined ? null : at["data-pcw-for"], st["--pcw"] || null];
    return { el, b, tr, trip, snap };
  };
  const r = {};
  setOrigin("US");
  // The open: the reader's click (stamped), then the first width, always taken; the trip button's other label measured too and
  // put back; the body's flex put back.
  let c = mk(false, 400.2, 3);
  pcInputStamp({ isTrusted: true }); now += 1;
  pcPin(c.el);
  r.first = c.snap().concat([c.trip.textContent, c.b.style.flex]);
  c.b.base = 300; now += 50; pcPin(c.el); r.same = c.snap();
  // The fact set changes (an "Any time" row: 🧳 days, not 📅 months) with no input since: kept.
  c.tr.dataset.m = "3"; now += 120; pcPin(c.el); r.noinput = c.snap();
  // ... with the reader's input since the width was taken, inside 400 ms: taken again.
  c.tr.dataset.m = ""; now += 2000; pcInputStamp({ isTrusted: true }); now += 30; pcPin(c.el); r.input = c.snap();
  // ... the same input (it was before this width) does not take it again on the next flip.
  c.b.base = 350; c.tr.dataset.m = "3"; now += 100; pcPin(c.el); r.again = c.snap();
  // ... an input older than 400 ms: kept.
  c.tr.dataset.m = ""; now += 1000; pcInputStamp({ isTrusted: true }); now += 401; pcPin(c.el); r.stale = c.snap();
  // ... a script's own event (seedGeoDefaults' change on #valueOrigin): not input.
  c.tr.dataset.m = "3"; now += 1000; pcInputStamp({ isTrusted: false }); now += 10; pcPin(c.el); r.untrusted = c.snap();
  // ... another From country by the reader's own pick: taken again.
  setOrigin("DE"); now += 1000; pcInputStamp({ isTrusted: true }); now += 5; c.b.base = 512.5; pcPin(c.el); r.from = c.snap();
  // ... the late /api/geo answer (no input): the key moves on, the width stays.
  setOrigin("GB"); now += 3000; pcPin(c.el); r.geo = c.snap();
  // ... a screen that crosses 960px (force): taken again.
  setOrigin("US"); now += 3000; c.b.base = 200; pcPin(c.el, true); r.force = c.snap();
  // ... forced with the same key (the reader's window changing size, or turning translation on or off): taken again too.
  c.b.base = 250; now += 3000; pcPin(c.el, true); r.forceSame = c.snap();
  // Opened on "✓ On your trip": "🧳 Add to trip" measured too (the wider of the two kept), label put back.
  c = mk(true, 250, 5, "✓ On your trip"); now += 1000; pcPin(c.el); r.ontrip = c.snap().concat([c.trip.textContent]);
  // Opened before the app's data, or with a fact other than the visa one waiting: all the room.
  c = mk(false, 400, 3); c.b.pend = {}; now += 1000; pcPin(c.el); r.pend = c.snap();
  c.b.pend = null; now += 100; pcPin(c.el); r.pendKept = c.snap();
  activities = null; c = mk(false, 400, 3); now += 1000; pcPin(c.el); r.noacts = c.snap(); activities = keepA;
  // Not on screen (0 wide, display: none): the key moves on, nothing measured, the width owed ...
  const keepOpen = _pcOpen;
  c = mk(false, 0, 0); now += 1000; pcPin(c.el); r.hidden = c.snap().concat([!!c.el._pcOwed]);
  // ... a redraw with no input since (a late load): still owed, nothing taken ...
  c.b.base = 300; now += 1000; pcPin(c.el); r.owedKept = c.snap().concat([!!c.el._pcOwed]);
  // ... the reader shows it (pcPinOwed, forced: their tab click, their unfold): taken, once.
  _pcOpen = { el: c.el }; pcPinOwed(); r.owedShown = c.snap().concat([!!c.el._pcOwed]);
  c.b.base = 100; now += 10; pcPinOwed(); r.owedOnce = c.snap();
  // A card with its width, hidden when the reader picks another From on another tab (inside their input, 0 wide):
  // its width stays, owed; a redraw with no input (a late load): kept; their tab click back (input): taken.
  c = mk(false, 400, 3); _pcOpen = { el: c.el }; now += 1000; pcPin(c.el);
  c.b.hid = true; setOrigin("DE"); now += 1000; pcInputStamp({ isTrusted: true }); now += 5; pcPin(c.el); r.hidPick = c.snap().concat([!!c.el._pcOwed]);
  c.b.hid = false; c.b.base = 450; now += 3000; pcPin(c.el); r.hidLate = c.snap().concat([!!c.el._pcOwed]);
  pcInputStamp({ isTrusted: true }); now += 5; pcPin(c.el); r.hidBack = c.snap().concat([!!c.el._pcOwed]);
  // The From the page seeds itself (seedGeoDefaults, after clearing the stamp): the open card's key moves on to it
  // at once, its width stays, so a redraw still to come takes it for no change, a tap 100 ms before included.
  pcInputStamp({ isTrusted: true }); now += 100; setOrigin("GB"); pcFromSeeded(); r.seeded = c.snap().concat([!!c.el._pcOwed]);
  c.b.base = 500; now += 50; pcPin(c.el); r.seededRedraw = c.snap();
  c.tr.dataset.m = "3"; pcFromSeeded(); r.seededKeepsSet = c.snap();
  // ... seeded while the card is off screen (the reader on another tab): owed, so their tab click back takes it.
  c = mk(false, 400, 3); _pcOpen = { el: c.el }; setOrigin("US"); now += 1000; pcPin(c.el);
  c.b.hid = true; now += 1000; setOrigin("DE"); pcFromSeeded(); r.seededHidden = c.snap().concat([!!c.el._pcOwed]);
  c.b.hid = false; c.b.base = 440; now += 2000; pcInputStamp({ isTrusted: true }); now += 5; pcPinOwed(); r.seededShown = c.snap().concat([!!c.el._pcOwed]);
  // ... and a redraw with no input while it is off screen (a late load moving the key on): owed too.
  c.b.hid = true; now += 1000; setOrigin("GB"); pcPin(c.el); r.lateHidden = c.snap().concat([!!c.el._pcOwed]);
  c.b.hid = false; c.b.base = 460; pcPinOwed(); r.lateShown = c.snap().concat([!!c.el._pcOwed]);
  setOrigin("US");
  // Too little room (the one line wraps): laid out first in the room it had before round 24 (--pcw over it: the body
  // shrinks to it), then pinned to the widest line as wrapped there, + PAD (the facts or buttons row, if wider) ...
  c = mk(false, 400.2, 3); _pcOpen = { el: c.el }; c.b.room = 380; c.b.lineEnd = 351.3; c.b.factsEnd = 300; c.b.btnEnd = 230;
  now += 1000; pcPin(c.el); r.wrap = c.snap();
  c = mk(false, 400.2, 3); c.b.room = 380; c.b.lineEnd = 280.5; c.b.factsEnd = 330.2; c.b.btnEnd = 230;
  now += 1000; pcPin(c.el); r.wrapFacts = c.snap();
  c = mk(false, 400.2, 3); c.b.room = 380; c.b.lineEnd = 280.5; c.b.factsEnd = 300; c.b.btnEnd = 330.4;
  now += 1000; pcPin(c.el); r.wrapBtns = c.snap();
  // ... the trip button's other label counted in its row's end too ("✓ On your trip", +3) ...
  c = mk(false, 400.2, 3); c.b.room = 380; c.b.lineEnd = 280.5; c.b.factsEnd = 300; c.b.btnEnd = 329.5;
  now += 1000; pcPin(c.el); r.wrapTrip = c.snap();
  // ... the facts cut short there (their row as wide as the room or wider): nothing narrower, all the room as before ...
  c = mk(false, 400.2, 3); c.b.room = 380; c.b.lineEnd = 351.3; c.b.factsEnd = 390;
  now += 1000; pcPin(c.el); r.wrapCut = c.snap();
  // ... the widest line within PAD of the room: kept at the room (no narrower than it).
  c = mk(false, 400.2, 3); c.b.room = 380; c.b.lineEnd = 376.5;
  now += 1000; pcPin(c.el); r.wrapNear = c.snap();
  // The reader's window wider (resize: forced): the words fit, their whole width again; narrower: wrapped there again.
  c = mk(false, 400.2, 3); _pcOpen = { el: c.el }; c.b.room = 380; c.b.lineEnd = 351.3; now += 1000; pcPin(c.el);
  c.b.room = 9999; now += 1000; window.innerWidth = 1400; pcResized(); r.resizeWide = c.snap();
  c.b.room = 360; c.b.lineEnd = 330.1; now += 1000; window.innerWidth = 1000; pcResized(); r.resizeNarrow = c.snap();
  c.b.room = 9999; now += 1000; pcResized(); r.resizeHeight = c.snap();
  // Machine translation (html.translated-ltr / -rtl, or a lang that isn't English): all the room, its words not the ones
  // measured. Turned on with a card open: taken again (the reader's own act); its lang changing too: nothing more; off: the
  // words' width again.
  c = mk(false, 400.2, 3); _pcOpen = { el: c.el }; now += 1000; pcPin(c.el); r.xlBefore = c.snap();
  html.classList.add("translated-ltr"); pcXlateCheck(); r.xlOn = c.snap();
  c.b.base = 500; html.lang = "de"; pcXlateCheck(); r.xlLang = c.snap();
  html.classList.remove("translated-ltr"); pcXlateCheck(); r.xlLangOnly = c.snap();
  html.lang = "en-GB"; pcXlateCheck(); r.xlOff = c.snap();
  html.classList.add("translated-rtl"); pcXlateCheck(); r.xlRtl = c.snap();
  html.classList.remove("translated-rtl"); pcXlateCheck(); r.xlRtlOff = c.snap();
  // ... a card opened on a page already translated: all the room from the first paint; a window resize keeps it.
  html.lang = "fr"; pcXlateCheck(); c = mk(false, 400.2, 3); _pcOpen = { el: c.el }; now += 1000; pcPin(c.el); r.xlOpen = c.snap();
  c.b.room = 380; window.innerWidth = 1010; pcResized(); r.xlResize = c.snap();
  c.b.room = 9999; html.lang = "en"; pcXlateCheck(); r.xlOpenOff = c.snap();
  // ... no card open: nothing to do.
  _pcOpen = null; html.classList.add("translated-ltr"); pcXlateCheck(); html.classList.remove("translated-ltr"); pcXlateCheck(); window.innerWidth = 1280; pcResized();
  r.xlNoCard = [pcTranslated(), _pcXl];
  html.lang = keepLang;
  _pcOpen = null; pcFromSeeded(); pcPinOwed(); _pcOpen = keepOpen; setOrigin("US");
  // Below 960px: nothing.
  PC_BADGE_MQ.matches = false; c = mk(false, 400, 3); pcPin(c.el); r.narrow = c.snap();
  PC_BADGE_MQ.matches = keepMQ; performance.now = keepNow; pcRowEnd = keepRow; pcLineEnd = keepLine; setOrigin("US");
  return r;
});
// The photo loader, on a stubbed iconicPhotos (the guide hero's lookup).
// wmThumbAt measures a file name's bytes with TextEncoder, which browsers
// have and jsc doesn't.
if (typeof TextEncoder === "undefined") this.TextEncoder = function () { this.encode = (s) => ({ length: unescape(encodeURIComponent(s)).length }); };
const W = "https://upload.wikimedia.org/wikipedia/commons/", TH = "https://thumb.wikimedia.org/wikipedia/commons/";
const UTM = "?utm_source=en.wikipedia.org&utm_campaign=api&utm_content=";
let calls = 0, mode = "ok";
iconicPhotos = async (iso) => {
  calls++;
  if (mode === "throw") throw new Error("api down");
  if (mode === "empty") return [];
  if (iso === "IS") return [{ thumb: W + "a/ab/Small_falls.jpg", full: W + "a/ab/Small_falls.jpg", w: 900, file: "Small_falls.jpg", place: "Gullfoss" }];
  // Wikimedia's new URL form (the live answers of 2026-11-30, scripts/fixtures/wikimedia_api_2026-11-30): a
  // thumb on thumb.wikimedia.org, an original back unscaled on upload.wikimedia.org, utm_* tails on both.
  if (iso === "EG") return [{ thumb: TH + "thumb/9/96/Pyramids_of_the_Giza_Necropolis.jpg/1920px-Pyramids_of_the_Giza_Necropolis.jpg" + UTM + "thumbnail",
    full: W + "9/96/Pyramids_of_the_Giza_Necropolis.jpg" + UTM + "original", file: "Pyramids_of_the_Giza_Necropolis.jpg", ow: 10104, ar: 1600 / 667, place: "Giza pyramid complex" }];
  if (iso === "SS") return [{ thumb: W + "9/9c/Sudan_Juba_bridge.jpg" + UTM + "thumbnail_unscaled", full: W + "9/9c/Sudan_Juba_bridge.jpg" + UTM + "original",
    file: "Sudan_Juba_bridge.jpg", w: 1024, ow: 1024, ar: 1024 / 768, place: "Juba Nile Bridge" }];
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
  out.ph_new = await postcardPhoto("EG");
  out.ph_new_un = await postcardPhoto("SS");
  out.ph_new_html = postcardHTML("EG", { rowHasMonth: false, mapFact: null, photo: out.ph_new, inTrip: false, secondary: false });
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
# pcPin sets when the card opens, auto until then), the globe ~28px after them as the eye sees it, the spare
# room right of the globe by the ✕. Narrower screens and map cards keep .pcbody's flex: 1.
pcb_w = rule(".postcard:not(.pcmap) .pcbody", media(BESIDE_Q))
results.append(ok(pcb_w.get("flex") == "0 1 var(--pcw, auto)" and rule(".pcbody").get("flex") == "1"
                  and ".pcbody" not in media(NARROW_Q) and "--pcw" not in re.sub("|".join(map(re.escape, media(BESIDE_Q, blocks=True))), "", CSSNC),
                  "from 960px a row postcard's words take the width they need (flex: 0 1 var(--pcw, auto)), "
                  "everywhere else all the room (flex: 1) (%s / %s)" % (pcb_w, rule(".pcbody").get("flex"))))
# The gap is the card's 14px gap + PC_PIN_PAD, which pcPin adds to the width it keeps (the words' box ends
# PAD past their longest line), not a margin on the globe: so where the words don't fit they get exactly
# the room they had before round 24 (no earlier wrap between 960 and ~1100px). PAD 4, set by what the eye
# sees: the globe's box sits ~20px after the end of the words' ink (14 + 4 + the rounding up + the last
# letter's side bearing), and the drawn sphere ~9-10px inside its 104px canvas (its edge; in dark mode its
# glow shows from ~6px), so the gap from the end of the words' ink to the sphere is ~28-30px in light mode
# and ~25-27px to the glow in dark (by pixels at 960, 1280, 1440 and 2000@2, 2026-12-01: postcard_check's gap
# case holds it to 24-32px).
cgap = px(rule(".postcard").get("gap"))
pad = re.search(r"\nconst PC_PIN_PAD = (\d+);", APP)
results.append(ok(cgap == 14 and pad and int(pad.group(1)) == 4 and not any(k.startswith("margin") for k in wide),
                  "  ... and the globe a short gap after them: the card's %spx gap + PC_PIN_PAD %s inside the kept width = %spx "
                  "of box, ~28px seen; no margin on the globe (%s)" % (cgap, pad and pad.group(1), (cgap or 0) + int(pad.group(1) if pad else 0), wide)))
# The visa fact a non-US reader's late table fills in ("🛂 …" → its VISA_META label) must not widen the words after
# the card opened: the waiting ⓘ holds that room after it. The widest label is "Restricted" (IL→MY, TW→GE, PH→KW):
# 57.4px more than "…" at 13.5px in Plus Jakarta Sans (53.3 in system-ui, the font a cold first visit keeps), then
# "Visa req'd" 53.7, against 4.5em = 60.75px (postcard_check visalab measures every label against the computed
# margin, 2026-12-01).
pww = rule(".postcard:not(.pcmap) .pcfacts .pcinfo.pcwait", media(BESIDE_Q))
mr = re.fullmatch(r"(\d+(?:\.\d+)?)em", pww.get("margin-right", ""))
results.append(ok(mr and 4.25 <= float(mr.group(1)) <= 5.5 and set(pww) == {"margin-right"},
                  "from 960px a waiting ⓘ holds room for the widest visa label after it (margin-right %s, 4.25-5.5em: "
                  "\"Restricted\" needs ~4.25em) (%s)" % (pww.get("margin-right"), pww)))
# ... held here by the labels themselves: a new or longer label (say "Visa on arrival") needs visalab run again.
vm = APP[APP.find("\nconst VISA_META = {"):APP.find("\n};", APP.find("\nconst VISA_META = {"))]
vlabels = re.findall(r'label: "([^"]+)"', vm)
results.append(ok(sorted(vlabels) == sorted(["Visa-free", "eTA", "On arrival", "eVisa", "Visa req'd", "Restricted", "Check"])
                  and max(map(len, vlabels)) <= 10,
                  "  ... the visa labels are the 7 measured against the reserve (the longest %d characters: %s)"
                  % (max(map(len, vlabels)) if vlabels else 0, vlabels)))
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
# pcPin: the words' width taken when the card opens (from 960px), kept on its row for as long as it stays
# open, so a fact filling in, a fact left out or the trip button's other label never slides the globe; the
# width they need (flex none, the wider trip label, rounded up so the one line never wraps for a fraction,
# + PC_PIN_PAD), or all the room when opened before the app's data (a served row: the one line still empty,
# a fact other than the visa one waiting); nothing below 960px; a screen that crosses 960px with a card
# open takes it then.
pp = body("pcPin")
pr = body("pcRender")
results.append(ok(pp and "pcPin(el" in pr and pr.find("td.innerHTML = postcardHTML") < pr.find("pcPin(el") and "pcPin(" not in body("renderCountryCard"),
                  "the row postcard pins its words' width after drawing them (pcRender → pcPin), a map card doesn't"))
# Round 24 fix pass (orchestrator's decisions 1, 2, 5): the width is kept per From country AND fact set
# (📅 months on a plain row, 🧳 days on one that names a month: the reader's month change swaps them), and
# taken again for a new one only inside the reader's own input (pointerdown / keydown / click / change,
# trusted, stamped in the capture phase) that came after the width was taken, within 400 ms: a late
# /api/geo answer (seedGeoDefaults dispatches the change itself) or data landing never moves the globe.
results.append(ok(pp and "PC_BADGE_MQ.matches" in pp and 'guidePassport() + "|" + (pcRowHasMonth(tr) ? "d" : "m")' in pp
                  and 'el.setAttribute("data-pcw-for", key)' in pp and "if (was === key && !force && !(el._pcOwed && input)) return;" in pp
                  and pp.count('setProperty("--pcw"') == 3 and 'style.flex = "none"' in pp and "Math.ceil(" in pp
                  and "w + PC_PIN_PAD" in pp,
                  "  ... from 960px only, per From country and fact set (data-pcw-for = home|d or home|m), the width they need "
                  "rounded up, + PC_PIN_PAD (%s)" % re.sub(r"\s+", " ", pp)[:200]))
stamp = re.search(r'for \(const t of \[((?:"[a-z]+"(?:, )?)+)\]\) document\.addEventListener\(t, pcInputStamp, true\);', APP)
results.append(ok(stamp and set(json.loads("[" + stamp.group(1) + "]")) == {"pointerdown", "keydown", "click", "change"}
                  and '\nwindow.addEventListener("popstate", pcInputStamp, true);' in APP
                  and re.search(r"function pcInputStamp\(e\) \{ if \(e\.isTrusted\) _pcInputAt = performance\.now\(\); \}", APP)
                  and re.search(r"\nconst PC_INPUT_MS = 400;", APP)
                  and "input = _pcInputAt > el._pcAt && now - _pcInputAt <= PC_INPUT_MS;" in pp
                  and "if (was !== null && !force && !input) { if (!b.getBoundingClientRect().width) el._pcOwed = true; return; }" in pp,
                  "  ... taken again only inside the reader's own input after it (trusted pointerdown/keydown/click/change, "
                  "capture phase, or Back/Forward; 400 ms) (%s)" % (stamp and stamp.group(0))))
# Review pass 2: the From the page seeds itself (seedGeoDefaults: a first visit's late /api/geo answer) is never the
# reader's input, though they tapped 250 ms before: the stamp is cleared before both of its paths (the change it
# dispatches on #valueOrigin, its direct setTravelOrigin) and the open card's key moved on after them (pcFromSeeded), so
# neither the redraw inside the seed nor one still to come (the app's rows replacing served ones) takes a new width.
sg = APP[APP.find("(async function seedGeoDefaults() {"):APP.find("(function armSubscribeAutoPrompt() {")]
i_reset, i_disp, i_set, i_seed = (sg.find("_pcInputAt = -1e9;"), sg.find('vo.dispatchEvent(new Event("change"));'),
                                  sg.find("setTravelOrigin(iso);"), sg.find("pcFromSeeded();"))
results.append(ok(sg and 0 <= i_reset < i_disp < i_seed and i_reset < i_set < i_seed and sg.count("_pcInputAt") == 1
                  and sg.count("pcFromSeeded();") == 1 and sg.count("setTravelOrigin(") == 1 and sg.count("dispatchEvent(") == 1,
                  "  ... the seeded From (late /api/geo) clears the input stamp before both seed paths and moves the open card's "
                  "key on after them (%s %s %s %s)" % (i_reset, i_disp, i_set, i_seed)))
# ... and off screen (a hidden tab; a folded Hidden gems where the browser lays nothing out inside it) the width is
# owed, never dropped: taken when the reader shows the card, before it paints (pcPinOwed, forced): their tab click
# (activateTab draws Top Picks again, then pcPinOwed) or their unfold (the open attribute's mutation, in their click:
# the toggle event comes a frame late, so the stale width painted once; postcard_check owed, PC_MODE=gem).
at = APP[APP.find("\nasync function activateTab("):APP.find("\nasync function activateTab(") + 4000]
results.append(ok('removeAttribute("data-pcw-for")' not in APP and "el._pcOwed = true;" in pp
                  and 'if (name === "value" && loaded.value) { renderValue(); pcPinOwed(); }' in at
                  and '\nif ($("gemsBox")) new MutationObserver(() => { if ($("gemsBox").open) pcPinOwed(); }).observe($("gemsBox"), { attributes: true, attributeFilter: ["open"] });' in APP
                  and "pcPin(_pcOpen.el, true)" in body("pcPinOwed") and "_pcOwed" in body("pcPinOwed")
                  and "if (key !== was && b && !b.getBoundingClientRect().width) el._pcOwed = true;" in body("pcFromSeeded"),
                  "  ... off screen the width is owed, never dropped (a redraw with no input, the seeded From included), and taken "
                  "when the reader shows the card (tab click, unfold)"))
results.append(ok(pp and re.search(r'pcTranslated\(\) \|\| !activities \|\| b\.querySelector\(\'\.pcpend:not\(\[data-k="visa"\]\)\'\)\) \{ el\.style\.setProperty\("--pcw", "100%"\)', pp),
                  "  ... all the room on a machine-translated page and when opened before the app's data (no one line yet, a fact "
                  "other than the visa one waiting)"))
# Orchestrator's decision A (2026-12-01): a machine-translated page (Chrome's translate marks <html> translated-ltr or
# translated-rtl and sets its lang; others set the lang) gets the layout before round 24: its words are not the ones
# measured and arrive after the card paints, so a kept English width cut its facts and wrapped its one line. Watched
# on <html> (class, lang): translation turned on or off with a card open takes it again (to all the room, or back to the
# words' width), the reader's own act; nothing for a change that leaves it as it was.
pt = body("pcTranslated")
xc = body("pcXlateCheck")
results.append(ok(pt and 'classList.contains("translated-ltr")' in pt and 'classList.contains("translated-rtl")' in pt
                  and '!/^en\\b/i.test(h.lang || "en")' in pt and "document.documentElement" in pt
                  and "\nlet _pcXl = pcTranslated();" in APP
                  and '\nnew MutationObserver(pcXlateCheck).observe(document.documentElement, { attributes: true, attributeFilter: ["class", "lang"] });' in APP
                  and "if (x === _pcXl) return;" in xc and "_pcXl = x;" in xc and "pcPin(_pcOpen.el, true)" in xc,
                  "  ... a machine-translated page (translated-ltr/-rtl, a lang not English): all the room, re-pinned when "
                  "translation turns on or off with a card open (%s)" % re.sub(r"\s+", " ", pt)[:160]))
# Orchestrator's decision B: where the one line wraps it is laid out first in the room it had before round 24 (--pcw
# = the width it needs + PAD, more than there is: the body shrinks to exactly that room, so the same line breaks, cuts
# and button rows), then pinned to its widest line as wrapped there (Range client rects over .pcline), the facts and
# buttons rows (where their last item ends, a waiting ⓘ's room and the wider trip label included) if wider, + PAD,
# when that is narrower than the room; so the globe sits right after the words there too. That width depends on the
# room, so the reader's window changing size takes it again (resize, forced, before the frame paints).
le, re_ = body("pcLineEnd"), body("pcRowEnd")
results.append(ok("const r = b.getBoundingClientRect();" in pp and "if (r.width < w + PC_PIN_PAD - 0.5) {" in pp
                  and "Math.ceil(Math.max(rows, pcLineEnd(b) - r.left)) + PC_PIN_PAD" in pp and "if (pin < r.width)" in pp
                  and 'pcRowEnd(b.querySelector(".pcfacts"))' in pp and 'pcRowEnd(b.querySelector(".pcbtns"))' in pp
                  and "const take = () => {" in pp and pp.find("const take = () => {") < pp.find('b.style.flex = "none";') < pp.find("take();") < pp.find('b.style.flex = "";')
                  and "document.createRange()" in le and "selectNodeContents(l)" in le and "getClientRects()" in le and '".pcline"' in le
                  and "marginRight" in re_ and ".children" in re_,
                  "  ... too little room: laid out in the room it had before, then pinned to its widest line as wrapped there + PAD"))
rz = body("pcResized")
results.append(ok("if (window.innerWidth === _pcVW) return;" in rz and "_pcVW = window.innerWidth;" in rz
                  and "if (_pcOpen && _pcOpen.el.isConnected) pcPin(_pcOpen.el, true);" in rz and "\nlet _pcVW = window.innerWidth;" in APP
                  and '\nwindow.addEventListener("resize", pcResized);' in APP,
                  "  ... and taken again when the reader's window changes width (resize: pcResized, forced; its height alone: nothing)"))
results.append(ok(re.search(r'\nconst PC_TRIP_LABELS = \["🧳 Add to trip", "✓ On your trip"\];', APP)
                  and "o.inTrip ? PC_TRIP_LABELS[1] : PC_TRIP_LABELS[0]" in body("postcardHTML") and "PC_TRIP_LABELS[" in pp,
                  "  ... the trip button's labels in one place (PC_TRIP_LABELS), both measured by pcPin"))
# ... and the buttons row is never the words' widest line, so the gap reads from the one line and a toggle can't wrap
# them: postcard_check's tripw case measured the shortest one line over all 190 countries (NP's, 31 characters,
# 243.8px) against the widest buttons row with either label (232.9px, with "✓ On your trip"), 2026-12-01. Held here by
# length: a one line shorter than NP's (the labels are pinned above) needs tripw run again.
short1 = sorted((len(v["summary"]), k) for k, v in FIX["activities"].items() if isinstance(v, dict) and v.get("summary"))
results.append(ok(len(short1) >= 190 and short1[0][0] >= 31,
                  "  ... the shortest one line (%s, %d characters) no shorter than NP's 31, measured 243.8px against the widest "
                  "buttons row's 232.9px (postcard_check tripw)" % (short1[0][1], short1[0][0]) if short1 else "no one lines"))
mql = APP[APP.find("if (PC_BADGE_MQ) {"):APP.find("if (PC_BADGE_MQ) {") + 400]
results.append(ok("pcPin(_pcOpen.el, true)" in mql, "  ... and a screen that crosses 960px with a card open takes it then (forced)"))
# The decisions, run (DRIVER "pin": base width 400.2, +3 with "✓ On your trip"; PAD 4).
pin = js.get("pin") if isinstance(js.get("pin"), dict) else {}
want_pin = {
    "first": ["US|m", "408px", "🧳 Add to trip", ""],   # the open: max(400.2, 403.2) → 404 + 4; label and flex put back
    "same": ["US|m", "408px"],                           # the same From and fact set: nothing taken again
    "noinput": ["US|d", "408px"],                        # the fact set changed, no input since: kept
    "input": ["US|m", "307px"],                          # the reader's input since, 30 ms before: taken again (303 + 4)
    "again": ["US|d", "307px"],                          # that input was before the new width: not again
    "stale": ["US|m", "307px"],                          # an input 401 ms old: kept
    "untrusted": ["US|d", "307px"],                      # a script's own event: kept
    "from": ["DE|d", "520px"],                           # the reader's own From pick: taken again (515.5 → 516 + 4)
    "geo": ["GB|d", "520px"],                            # the late /api/geo answer: kept
    "force": ["US|d", "207px"],                          # a screen crossing 960px: taken again
    "ontrip": ["US|d", "259px", "✓ On your trip"],       # opened on the trip: the wider label (255) + 4, label put back
    "pend": ["US|m", "100%"], "pendKept": ["US|m", "100%"], "noacts": ["US|m", "100%"],
    "hidden": ["US|m", None, True],                   # off screen: the key moves on, the width owed
    "owedKept": ["US|m", None, True],                 # a redraw with no input: still owed
    "owedShown": ["US|m", "304px", False],            # the reader shows it (pcPinOwed): taken (300 + 4)
    "owedOnce": ["US|m", "304px"],                    # ... once: pcPinOwed with nothing owed takes nothing
    "hidPick": ["DE|m", "407px", True],               # hidden at the reader's From pick: its width stays, owed
    "hidLate": ["DE|m", "407px", True],               # a redraw with no input: kept, still owed
    "hidBack": ["DE|m", "457px", False],              # their tab click back: taken (453 + 4)
    "seeded": ["GB|m", "457px", False],               # the seeded From: the key moves on, the width stays (on screen: not owed)
    "seededRedraw": ["GB|m", "457px"],                # ... a redraw 150 ms after a tap: nothing taken
    "seededKeepsSet": ["GB|m", "457px"],              # ... pcFromSeeded keeps the fact set the width was kept for
    "forceSame": ["US|d", "257px"],                   # forced, the same key (a resize, translation on/off): taken again (253 + 4)
    "seededHidden": ["DE|m", "407px", True],          # seeded while off screen: the width stays, owed
    "seededShown": ["DE|m", "447px", False],          # ... the reader's tab click back: taken (443 + 4)
    "lateHidden": ["GB|m", "447px", True],            # a redraw with no input while off screen (the key moves on): owed
    "lateShown": ["GB|m", "467px", False],            # ... shown: taken (463 + 4)
    # Too little room (decision B, 2026-12-01): laid out in the room it had before (408px > 380: shrunk to it), then the widest
    # line as wrapped there + PAD; the facts or buttons row if wider (the buttons with "✓ On your trip", +3).
    "wrap": ["US|m", "356px"],                        # the one line's widest line 351.3 → 352 + 4
    "wrapFacts": ["US|m", "335px"],                   # the facts row 330.2 → 331 + 4
    "wrapBtns": ["US|m", "338px"],                    # the buttons row 330.4 + 3 → 334 + 4
    "wrapTrip": ["US|m", "337px"],                    # 329.5 + 3 → 333 + 4 (not 334: the other label counted)
    "wrapCut": ["US|m", "408px"],                     # the facts row wider than the room (cut short): all the room, as before
    "wrapNear": ["US|m", "408px"],                    # the widest line within PAD of the room: all the room
    "resizeWide": ["US|m", "408px"],                  # the reader's wider window: the words fit, their whole width
    "resizeNarrow": ["US|m", "335px"],                # ... narrower: wrapped there, 330.1 → 331 + 4
    "resizeHeight": ["US|m", "335px"],                # ... its height alone (the same width): nothing taken
    # Machine translation (decision A): all the room ("100%", the layout before round 24), taken again when turned on or off.
    "xlBefore": ["US|m", "408px"], "xlOn": ["US|m", "100%"], "xlLang": ["US|m", "100%"], "xlLangOnly": ["US|m", "100%"],
    "xlOff": ["US|m", "507px"], "xlRtl": ["US|m", "100%"], "xlRtlOff": ["US|m", "507px"],
    "xlOpen": ["US|m", "100%"], "xlResize": ["US|m", "100%"], "xlOpenOff": ["US|m", "408px"],
    "xlNoCard": [False, False],
    "narrow": [None, None]}
bad_pin = {k: [pin.get(k), v] for k, v in want_pin.items() if pin.get(k) != v}
results.append(ok(pin and not bad_pin, "pcPin's decisions on stubs: open, fact-set change with/without input, stale and script events, "
                  "From pick, late geo, 960px crossing, trip labels, waiting data, hidden, narrow (%s)"
                  % (json.dumps(bad_pin, ensure_ascii=False)[:600] if bad_pin else "all %d" % len(want_pin))))
gb = body("globeBadge")
results.append(ok(gb and "requestAnimationFrame" not in gb and "requestAnimationFrame" not in body("pcBadge"), "the badge is drawn once, static (no animation frame)"))
results.append(ok(re.search(r"function globeBadge\(iso, size\)", APP) and re.search(r"key = iso \+ \"\|\" \+ dpr \+ \"\|\" \+ size", gb)
                  and re.search(r"globeBadge\(iso, \w+\)", body("pcBadge")),
                  "globeBadge draws the size asked for, cached per country, screen density and size; pcBadge asks for the shown size"))
# B1-3 Task 15: the badge is vector, drawn from 'lo' (d3 and vg.js, asked for when the first postcard opens, never on
# a cold landing: postcard_check no_prefetch): pcBadge's retry waits for 'lo' (vgLayer, memoised: no request loop),
# never for world.geojson or the raster mask; the rest of the postcard byte for byte (sha256[:16], test_globe_math's
# fn_src for the functions, the line and the block as their source text), as at 3044ba0 and 9aaf61a (Appendix B 27).
import hashlib
def _src_block(start):
    i = APP.find(start)
    if i < 0:
        return None
    depth, k = 0, APP.find("{", i)
    while k < len(APP):
        if APP[k] == "{":
            depth += 1
        elif APP[k] == "}":
            depth -= 1
            if depth == 0:
                return APP[i:k + 1]
        k += 1
    return None
_h = lambda s_: hashlib.sha256(s_.encode("utf-8")).hexdigest()[:16] if s_ else None
_pbx = next((l for l in APP.split("\n") if l.lstrip().startswith("const pcBadgePx")), None)
PC_KEPT = {"postcardHTML": "80583dd38fca6bfa", "pcPin": "06eb5a171d409190", "pcBadgePx": "2b34c90d018237c7", "PC_BADGE_MQ": "3505a15c196e36f1"}
got_kept = {"postcardHTML": _h(_src_block("\nfunction postcardHTML(")[1:] if _src_block("\nfunction postcardHTML(") else None),
            "pcPin": _h(_src_block("\nfunction pcPin(")[1:] if _src_block("\nfunction pcPin(") else None),
            "pcBadgePx": _h(_pbx), "PC_BADGE_MQ": _h(_src_block("if (PC_BADGE_MQ) {"))}
results.append(ok(got_kept == PC_KEPT, "postcardHTML, pcPin, the pcBadgePx line and the PC_BADGE_MQ listener block unchanged (%s)" % got_kept))
pcb = APP[APP.find("\nfunction pcBadge("):APP.find("\nif (PC_BADGE_MQ) {")]
results.append(ok('vgLayer("lo").then(' in pcb and "globeMask" not in pcb and "ensureWorld" not in pcb,
                  "pcBadge's retry waits for 'lo' (vgLayer), not world.geojson (ensureWorld) or the raster mask (globeMask)"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from vgtest import jsc_json  # noqa: E402
# pc_retry (a run of its own, 'lo' not built yet): pcBadge on a row postcard's canvas (a recording canvas in the card)
# draws nothing until 'lo' is in, then the badge, once: data-drawn null, then "JP|72"; the run ends (no microtask loop)
PC_RETRY = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgRecOn(); window.devicePixelRatio = 2; drainMicrotasks();
const __cv = vgRecCanvas(10, 10), __root = { querySelector: (q) => (q === "canvas.pcglobe" ? __cv : null) };
__cv.isConnected = true; __cv.attrs = {}; __cv.getAttribute = (k) => (k in __cv.attrs ? __cv.attrs[k] : null); __cv.setAttribute = (k, v) => { __cv.attrs[k] = String(v); };
const pcCanvas = () => __cv;
T("pc_retry", () => { pcBadge(__root, "JP"); const a = pcCanvas().getAttribute("data-drawn"); drainMicrotasks(); return [a, pcCanvas().getAttribute("data-drawn"), __cv.width, vgDrawn(__cv.ops).length]; });
T("pc_errors", () => vgErrors.slice());
"""
pr = jsc_json(PC_RETRY, {"WORLD": P("public", "world.geojson")}, timeout=120)
results.append(ok(pr.get("pc_retry") == [None, "JP|72", 144, 1] and pr.get("pc_errors") == [],
                  "pc_retry: before 'lo' is in, the badge waits; once it lands, drawn (JP|72, 144px at 2x, the badge copied in"
                  " once) and the run ends (%s)" % (pr.get("pc_retry") or pr.get("error"))))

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
results.append(ok(isinstance(po, dict) and po.get("src", "").startswith("https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Small_falls.jpg/330px-Small_falls.jpg")
                  and "/500px-Small_falls.jpg 2x" in po.get("srcset", ""),
                  "an unscaled original gets real thumbnails (%s | %s)" % ((po or {}).get("src"), (po or {}).get("srcset"))))
bad = [w for w in widths(ph) + widths(po) if w not in STEPS]
results.append(ok(widths(ph) and widths(po) and not bad, "only Wikimedia's thumbnail steps (%s)" % (widths(ph) + widths(po))))
results.append(ok(js.get("ph_same") is True and js.get("ph_calls1") == 1 and js.get("ph_again") is True and js.get("ph_calls2") == 1,
                  "one lookup per country: the same promise, iconicPhotos asked once (%s, %s)" % (js.get("ph_calls1"), js.get("ph_calls2"))))
results.append(ok(js.get("ph_now") is True, "postcardPhotoNow hands back the landed photo at once (no flicker on a redraw)"))
pm = re.search(r'<div class="pcphoto[^"]*">(.*?)</div>', S("ph_html"), re.S)
results.append(ok(pm and "330px-Fushimi.jpg" in pm.group(1) and "500px-Fushimi.jpg 2x" in pm.group(1), "the loader's photo drops into the markup"))
TH = "https://thumb.wikimedia.org/wikipedia/commons/"
UTM = "?utm_source=en.wikipedia.org&utm_campaign=api&utm_content="
pn, pu = js.get("ph_new") or {}, js.get("ph_new_un") or {}
GZ = TH + "thumb/9/96/Pyramids_of_the_Giza_Necropolis.jpg/%dpx-Pyramids_of_the_Giza_Necropolis.jpg" + UTM + "thumbnail"
JB = TH + "thumb/9/9c/Sudan_Juba_bridge.jpg/%dpx-Sudan_Juba_bridge.jpg" + UTM + "thumbnail_unscaled"
results.append(ok(pn.get("src") == GZ % 330 and pn.get("srcset") == GZ % 330 + " 1x, " + GZ % 500 + " 2x",
                  "Wikimedia's new form (a thumb on thumb.wikimedia.org with a utm_* tail): 330 and 500 on the same host, "
                  "the tail kept byte for byte (%s | %s)" % (pn.get("src"), pn.get("srcset"))))
results.append(ok(pu.get("src") == JB % 330 and pu.get("srcset") == JB % 330 + " 1x, " + JB % 500 + " 2x",
                  "the new form's unscaled original (upload.wikimedia.org, thumbnail_unscaled): real 330 and 500 thumbnails "
                  "on thumb.wikimedia.org, the tail kept (%s | %s)" % (pu.get("src"), pu.get("srcset"))))
pmn = re.search(r'<div class="pcphoto[^"]*">(.*?)</div>', S("ph_new_html"), re.S)
results.append(ok(pmn and html.unescape(pmn.group(1)).count(GZ % 330) == 2 and (GZ % 500 + " 2x") in html.unescape(pmn.group(1)),
                  "the new form's photo drops into the markup, its tail escaped and read back whole"))
bad = [w for w in widths(pn) + widths(pu) if w not in STEPS]
results.append(ok(widths(pn) and widths(pu) and not bad, "the new form: only Wikimedia's thumbnail steps (%s)" % (widths(pn) + widths(pu))))
results.append(ok(js.get("ph_throw") is None and "ph_throw" in js, "a lookup that throws resolves null"))
results.append(ok(js.get("ph_throw_retry") == 2, "and is asked again on the next open (calls %s)" % js.get("ph_throw_retry")))
results.append(ok(js.get("ph_empty") is None and "ph_empty" in js, "no photo found: null (the flag shows)"))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
