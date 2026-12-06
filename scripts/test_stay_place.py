#!/usr/bin/env python3
"""The guide's "Where to stay" buttons name the spot they search, without the
network or a server process.

    /usr/bin/python3 scripts/test_stay_place.py

The chips (📍 Kyoto, Tokyo, Osaka…) choose where the Booking.com search (and
Vrbo's, where vrboOK) lands, by lat/lng in the Stay22 link. The only sign of a
tap used to be the heading's small grey "near Osaka", so readers took the
chips for dead buttons. Now Booking.com and Vrbo name the spot
("🏨 Booking.com · Osaka ↗") and the heading is just "🏨 Where to stay".
Hostelworld names it too, and opens its city page, where the spot has one
(public/hw-cities.json: "🎒 Hostelworld · Kyoto ↗"); elsewhere it opens the
country page, unnamed.

  * renderGuideStay under jsc (its page stubbed: chips that can be tapped and
    focused): on Portugal (Vrbo), Japan (no Vrbo) and Ethiopia (one spot, no
    chips) the heading is "🏨 Where to stay" with no place; every chip tap
    names that chip's spot on Booking.com (and Vrbo), marks only that chip
    aria-pressed="true", and points the links at its lat/lng — the hrefs
    exactly main's (aid, lat, lng, checkin, checkout), rel="sponsored
    nofollow noopener", new tab; Hostelworld's button follows the chip too:
    Japan's Kyoto, Tokyo, Osaka and Hakone name the spot and open its city
    page, Hokkaido (a region: no city page) opens the country page unnamed,
    in the same spans less the place (.stayhw, so its row breaks as a named
    one's would); Portugal's Lisbon and Porto (and Pena Palace, Sintra's)
    name theirs, the Algarve doesn't; Ethiopia and Guam (no city page) keep
    main's plain button, byte for byte;
  * a screen reader hears where each link searches: the link's words less
    the aria-hidden parts read "Booking.com hotels near Lisbon (opens in a
    new tab)" / "Vrbo homes near Lisbon (opens in a new tab)" / "Hostelworld
    hostels near Lisbon (opens in a new tab)" ("near": Pena Palace, a
    landmark, opens Sintra's page), the full name whatever the
    ellipsis shows, and the place span's title holds it too; Hostelworld
    unnamed reads "Hostelworld (opens in a new tab)";
  * a chip tapped with the focus on it (keyboard Enter or Space) hands the
    focus to the redrawn chip with the same index (no scroll), so a keyboard
    user isn't dropped to <body>; a tap that didn't focus the chip (Safari's
    mouse click) moves no focus;
  * the served stand-in (guide_sizers.stay) is the drawn block less what
    can't change its size (screen-reader words, title, link targets, chip
    state; a <div> for the h3), for every country with spots: the same
    spans, so it wraps the same, Hostelworld named for the first spot where
    it has a city page, .stayhw where any spot has one, main's plain button
    elsewhere; the longest name (Guam's "War in the Pacific National
    Historical Park", its second chip) in both;
  * styles.css wraps the named buttons on fixed widths, never on the name:
    Booking.com at least 19em, Vrbo 13em, each growing only up to its
    content and shrinking only to the column (min(…, 100%): alone on a row
    narrower than 19em, under ~290px, it isn't 7px wider than the column),
    one line, the place cut with an ellipsis and the containing
    block of its screen-reader words (else a cut name's 1px box sat past the
    page's edge and scrolled a phone sideways); Hostelworld's .stayhw starts
    from a fixed width of its own, named or not; no .staynear left in the
    stylesheet, app.js or the stand-in;
  * the empty block's CSS hold (an in-app open before the files land) for
    the countries renderGuideStay marks data-hw: 245px beside Vrbo on a
    phone up to 442px, 160 from 561 to 651px, 199 without Vrbo from 900 to
    922px, the bands worked out from the start widths and the column; on a
    phone a row of buttons with .stayhw fills its rows; every hold counts
    the globe box (+250 on a phone, +310 from 561px);
  * the globe box (round 17): right under the heading in the drawn block
    and the stand-in alike (one box, no id, aria-hidden); the stand-in
    leaves it out on request (globe=False: a government's list still on its
    way), and a block drawn over this country's own block without a box
    (the stand-in, or its own earlier draw) draws none (stayGlobeWanted),
    while an empty host or another country's block gets it; its fixed
    heights (240 on a phone, 300 from 561px: centred up to 480 wide, the
    column's width from 900px), contained, on the maps' ground.
"""
import html
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fxtracker import guide_sizers  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
BOX = '<div class="stayglobe" aria-hidden="true"></div>'   # the globe's box (round 17), drawn and stand-in alike
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
with open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8") as f:
    APP = f.read()
with open(os.path.join(ROOT, "public", "styles.css"), encoding="utf-8") as f:
    CSS = f.read()
with open(os.path.join(ROOT, "public", "stay-coords.json"), encoding="utf-8") as f:
    COORDS = json.load(f)
with open(os.path.join(ROOT, "public", "hw-cities.json"), encoding="utf-8") as f:
    HWC = json.load(f)


def js_fn(name):
    m = re.search(r"^function %s\(.*?^\}" % name, APP, re.M | re.S)
    return m.group(0) if m else ""


def js_const(name):
    m = re.search(r"^(?:const|let) %s = [^\n]*;$" % re.escape(name), APP, re.M)
    if m and not m.group(0).rstrip(";").endswith(("{", "(() => {")):
        return m.group(0)
    m = re.search(r"^(?:const|let) %s = .*?^\}\)?(?:\(\))?;$" % re.escape(name), APP, re.M | re.S)
    return m.group(0) if m else ""


def jsnum(x):
    """String(x) in JS for the coordinates in stay-coords.json."""
    return str(int(x)) if float(x) == int(x) else repr(float(x))


def spots(iso):
    return [s for s in COORDS[iso] if s.get("ll") and s.get("n")]


# --- renderGuideStay under jsc: draw, tap every chip (keyboard, then a mouse) -------------
PICK = ["PT", "JP", "ET", "GU", "ID"]
DATES = {"checkin": "2026-12-15", "checkout": "2026-12-18"}
REGION_JS = "\n".join([js_const("REGIONS"), js_const("ISO_REGION"), js_const("EXTRA_CONTINENT"),
                       js_const("_SOUTH_AMERICA"), js_const("_MENA_AFRICA"), js_fn("continentOf"), js_fn("regionOf"),
                       js_const("VRBO_REGIONS"), js_const("VRBO_ALSO"), js_const("VRBO_NOT"), js_fn("vrboOK")])
prog = "\n".join([js_const("esc"), REGION_JS, js_const("STAY22_AID"), js_const("HW_CAMREF"), js_const("HW_COUNTRY"),
                  js_fn("hostelworldURL"), js_const("HW_ANY"), "let _hwFailed = false;",
                  "let _staySpotIdx = 0, _staySpotIso = null, _ssrNoStay = null;",
                  "let _sgPend = null;", js_fn("stayGlobeWanted"), "function stayGlobeKeep() {}", "function stayGlobeMount() {}",
                  # a chip's tap goes through stayPick (B1-2 Task 13: the map's pins choose places too)
                  js_fn("stayPick"), js_fn("renderGuideStay")]) + """
const COORDS = %s, HWC = %s, DATES = %s, PICK = %s, out = {};
let host = null, ccGuideIso = null, advisories = null, focused = [];
const document = { activeElement: null };
const window = {}, $ = (id) => (id === "guideStay" ? host : null), holdSizer = () => {};
const guideNoBookings = () => false, dntSettled = () => true;
const ensureStayCoords = () => Promise.resolve(COORDS), ensureBookingsKnown = () => Promise.resolve(null);
const ensureHwCities = () => Promise.resolve(HWC);
const stayDates = () => DATES;
function mkHost() {
  // Just enough DOM: the chips app.js wires up, found by their data-si.
  return { _html: "", _chips: null, hidden: true, style: {}, firstChild: null, dataset: {},
    get innerHTML() { return this._html; },
    set innerHTML(v) { this._html = v; this._chips = null; this.firstChild = v ? {} : null; },
    chips() {
      if (!this._chips) {
        this._chips = [];
        const re = /data-si="(\\d+)"/g; let m;
        while ((m = re.exec(this._html))) this._chips.push({ dataset: { si: m[1] }, fns: [],
          addEventListener(t, f) { if (t === "click") this.fns.push(f); },
          click() { this.fns.forEach((f) => f()); },
          focus(o) { focused.push({ si: this.dataset.si, preventScroll: !!(o && o.preventScroll) }); } });
      }
      return this._chips;
    },
    querySelectorAll(sel) { return sel === ".staychip" ? this.chips() : []; },
    querySelector(sel) {
      const m = /^\\.staychip\\[data-si="(\\d+)"\\]$/.exec(sel);
      return m ? this.chips().find((c) => c.dataset.si === m[1]) || null : null;
    } };
}
const settle = async () => { for (let k = 0; k < 20; k++) await null; };
(async () => {
  for (const iso of PICK) {
    host = mkHost(); ccGuideIso = iso;
    renderGuideStay(iso); await settle();
    const o = out[iso] = { first: host.innerHTML, kbd: [], mouse: [] };
    const n = host.chips().length, order = [];
    for (let i = 1; i < n; i++) order.push(i);
    if (n) order.push(0);
    for (const mode of ["kbd", "mouse"]) {
      for (const i of order) {
        const c = host.chips()[i];
        document.activeElement = mode === "kbd" ? c : null;   // a mouse click in Safari leaves the focus on <body>
        focused = [];
        c.click(); await settle();
        o[mode].push({ i, html: host.innerHTML, focused });
      }
    }
  }
  print(JSON.stringify(out));
})();""" % (json.dumps({i: COORDS[i] for i in PICK}), json.dumps({i: HWC[i] for i in PICK if i in HWC}),
            json.dumps(DATES), json.dumps(PICK))
try:
    p = subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30)
    drawn = json.loads(p.stdout) if p.stdout.strip() else {"error": p.stderr[:300]}
except Exception as e:  # noqa: BLE001
    drawn = {"error": str(e)}
err = " " + drawn["error"] if "error" in drawn else ""

BTN = re.compile(r'<a class="staybtn(?: ([^"]*))?"( target="_blank" rel="[^"]*" href="[^"]*")?>(.*?)</a>', re.S)


def heard(inner):
    """A link's name as a screen reader computes it from its words: the
    aria-hidden parts left out, the rest (screen-reader words included)."""
    t = re.sub(r'<span aria-hidden="true">.*?</span>', "", inner)
    t = re.sub(r'<span class="(?:staysep|ext)" aria-hidden="true">.*?</span>', "", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).strip()


def buttons(h):
    out = []
    for cls, attrs, inner in BTN.findall(h):
        href = re.search(r'href="([^"]*)"', attrs)
        place = re.search(r'<span class="stayat"( title="[^"]*")?>(.*?)(?:<span class="vh">.*?</span>)?</span>', inner)
        out.append({"cls": cls, "href": html.unescape(href.group(1)) if href else None,
                    "rel": (re.search(r'rel="([^"]*)"', attrs) or [None, None])[1] if attrs else None,
                    "target": "_blank" if 'target="_blank"' in attrs else None,
                    "place": html.unescape(place.group(2)) if place else None,
                    "title": html.unescape(place.group(1)[8:-1]) if place and place.group(1) else None,
                    "heard": heard(inner), "html": '<a class="staybtn%s"%s>%s</a>' % (" " + cls if cls else "", attrs, inner)})
    return out


def pressed(h):
    return re.findall(r'aria-pressed="(true|false)" data-si="(\d+)"', h)


HW = '<a class="staybtn" target="_blank" rel="sponsored nofollow noopener" href="%s">🎒 Hostelworld <span class="ext">↗</span></a>'
HW_OFF = ('<a class="staybtn stayto stayhw" target="_blank" rel="sponsored nofollow noopener" href="%s">'
          '<span><span aria-hidden="true">🎒 </span>Hostelworld<span class="vh"> (opens in a new tab)</span></span>'
          '<span class="ext" aria-hidden="true">↗</span></a>')
HW_URL = {"PT": "https://hostelworld.prf.hn/click/camref:1101l5NoBM/pubref:guide-PT/destination:"
                "https%3A%2F%2Fwww.hostelworld.com%2Fhostels%2Feurope%2Fportugal%2F",
          "JP": "https://hostelworld.prf.hn/click/camref:1101l5NoBM/pubref:guide-JP/destination:"
                "https%3A%2F%2Fwww.hostelworld.com%2Fhostels%2Fasia%2Fjapan%2F",
          "ET": "https://hostelworld.prf.hn/click/camref:1101l5NoBM/pubref:guide-ET/destination:"
                "https%3A%2F%2Fwww.hostelworld.com%2Fhostels%2Fafrica%2Fethiopia%2F",
          "GU": "https://hostelworld.prf.hn/click/camref:1101l5NoBM/pubref:guide-GU/destination:"
                "https%3A%2F%2Fwww.hostelworld.com%2Fhostels%2Foceania%2Fguam%2F",
          "ID": "https://hostelworld.prf.hn/click/camref:1101l5NoBM/pubref:guide-ID/destination:"
                "https%3A%2F%2Fwww.hostelworld.com%2Fhostels%2Fasia%2Findonesia%2F"}
# Each spot's Hostelworld page, typed out: Japan's cities (Hokkaido, a region,
# has none), Portugal's (the Algarve, a region, has none; Pena Palace is in
# Sintra); Ethiopia and Guam have none.
HW_CITY = {"JP": {"Kyoto": "asia%2Fjapan%2Fkyoto", "Tokyo": "asia%2Fjapan%2Ftokyo", "Osaka": "asia%2Fjapan%2Fosaka",
                  "Hakone": "asia%2Fjapan%2Fhakone"},
           "PT": {"Lisbon": "europe%2Fportugal%2Flisbon", "Porto": "europe%2Fportugal%2Fporto",
                  "Pena Palace": "europe%2Fportugal%2Fsintra"},
           "ID": {"Yogyakarta": "asia%2Findonesia%2Fyogyakarta", "Borobudur": "asia%2Findonesia%2Fborobudur"}}
VRBO = {"PT": True, "JP": False, "ET": False, "GU": True, "ID": True}


def hw_city_url(iso, page):
    return ("https://hostelworld.prf.hn/click/camref:1101l5NoBM/pubref:guide-%s/destination:"
            "https%%3A%%2F%%2Fwww.hostelworld.com%%2Fhostels%%2F%s%%2F" % (iso, page))


def expect(iso, i):
    """What main 1a1d75b links for spot i (its query, byte for byte)."""
    ll = spots(iso)[i]["ll"]
    q = "aid=wandergrade&lat=%s&lng=%s&checkin=%s&checkout=%s" % (jsnum(ll[0]), jsnum(ll[1]), DATES["checkin"], DATES["checkout"])
    return ["https://www.stay22.com/allez/booking?" + q] + (["https://www.stay22.com/allez/vrbo?" + q] if VRBO[iso] else [])


def check_state(iso, h, i):
    """One drawn state for spot i: heading, labels, hrefs, pressed chip, Hostelworld."""
    sp = spots(iso)
    b = buttons(h)
    page = HW_CITY.get(iso, {}).get(sp[i]["n"])
    named = [x for x in b if x["place"] is not None]
    want = ["🏨 Booking.com"] + (["🏡 Vrbo"] if VRBO[iso] else []) + (["🎒 Hostelworld"] if page else [])
    hw_ok = (b[-1]["place"] == sp[i]["n"] and b[-1]["href"] == hw_city_url(iso, page) and b[-1]["cls"] == "stayto stayhw"
             and b[-1]["heard"] == "Hostelworld hostels near %s (opens in a new tab)" % sp[i]["n"]) if page \
        else b[-1]["html"] == (HW_OFF if iso in HW_CITY else HW) % HW_URL[iso]
    return (h.startswith('<h3 class="staytitle">🏨 Where to stay</h3>' + BOX) and "near" not in h.split("</h3>")[0]
            and [x["href"] for x in named][: len(expect(iso, i))] == expect(iso, i)
            and all(x["place"] == sp[i]["n"] and x["title"] == sp[i]["n"] and x["rel"] == "sponsored nofollow noopener"
                    and x["target"] == "_blank" for x in named)
            and [x["heard"].split(" ")[0] for x in named] == [w.split(" ")[1] for w in want]
            and hw_ok and len(b) == len(want) + (0 if page else 1)
            and (pressed(h) == [("true" if k == i else "false", str(k)) for k in range(len(sp))] if len(sp) > 1
                 else "staychip" not in h))


res = {}
for iso in PICK:
    d = drawn.get(iso) or {}
    states = [(0, d.get("first", ""))] + [(t["i"], t["html"]) for t in d.get("kbd", []) + d.get("mouse", [])]
    res[iso] = bool(d) and all(check_state(iso, h, i) for i, h in states)
results.append(ok(all(res.values()),
                  "heading \"🏨 Where to stay\"; each chip's tap names its spot on Booking.com (and Vrbo), presses only"
                  " that chip and links its lat/lng exactly as main does; Hostelworld names it and opens its city page"
                  " where it has one, else the country page (%s%s)" % (res, err)))
jp = drawn.get("JP") or {}
jp_hw = {spots("JP")[t["i"]]["n"]: buttons(t["html"])[-1] for t in [{"i": 0, "html": jp.get("first", "")}] + jp.get("kbd", [])}
results.append(ok(sorted(jp_hw) == sorted(s["n"] for s in spots("JP"))
                  and all(jp_hw[n]["href"] == hw_city_url("JP", HW_CITY["JP"][n]) and jp_hw[n]["place"] == n
                          for n in ("Kyoto", "Tokyo", "Osaka"))
                  and jp_hw["Hokkaido"]["href"] == HW_URL["JP"] and jp_hw["Hokkaido"]["place"] is None
                  and jp_hw["Hokkaido"]["heard"] == "Hostelworld (opens in a new tab)",
                  "Japan: Kyoto, Tokyo and Osaka open their Hostelworld city pages and name them; Hokkaido opens the"
                  " country page, unnamed (%s)" % {n: (x["place"], (x["href"] or "")[-40:]) for n, x in jp_hw.items()}))

pt = drawn.get("PT") or {}
pt_b = buttons(pt.get("first", ""))
results.append(ok([x["heard"] for x in pt_b] == ["Booking.com hotels near Lisbon (opens in a new tab)",
                                                 "Vrbo homes near Lisbon (opens in a new tab)",
                                                 "Hostelworld hostels near Lisbon (opens in a new tab)"]
                  and buttons((pt.get("kbd") or [{"html": ""}])[0]["html"])[0]["heard"]
                  == "Booking.com hotels near %s (opens in a new tab)" % spots("PT")[1]["n"],
                  "the links' names say where they search, and follow the chip: %s" % [x["heard"] for x in pt_b]))
gu = drawn.get("GU") or {}
gu_b = buttons(((gu.get("kbd") or [{}])[0]).get("html", ""))   # its second chip
LONG = "War in the Pacific National Historical Park"
results.append(ok(spots("GU")[1]["n"] == LONG and gu_b and gu_b[0]["place"] == LONG and gu_b[0]["title"] == LONG
                  and gu_b[0]["heard"] == "Booking.com hotels near %s (opens in a new tab)" % LONG
                  and gu_b[1]["place"] == LONG,
                  "the longest name (Guam's) is whole in the place span, its title and the link's name, whatever the"
                  " ellipsis shows"))
et = drawn.get("ET") or {}
et_b = buttons(et.get("first", ""))
results.append(ok(et and not et["kbd"] and "staychip" not in et.get("first", "")
                  and [x["place"] for x in et_b] == ["Bale Mountains National Park", None]
                  and et_b[-1]["html"] == HW % HW_URL["ET"]
                  and et.get("first", "").startswith('<h3 class="staytitle">🏨 Where to stay</h3>' + BOX + '<div class="staybtns">'),
                  "one spot (Ethiopia): no chips, the heading alone, Booking.com names Bale Mountains National Park,"
                  " Hostelworld main's plain button (a national park: no city page)"))

foc = {iso: [(t["i"], t["focused"]) for t in (drawn.get(iso) or {}).get("kbd", [])] for iso in ("PT", "JP")}
results.append(ok(all(v and all(f == [{"si": str(i), "preventScroll": True}] for i, f in v) for v in foc.values()),
                  "a chip tapped with the focus on it hands the focus to the redrawn chip of the same index, without"
                  " scrolling (%s)" % {k: v[:2] for k, v in foc.items()}))
results.append(ok(all(not t["focused"] for iso in ("PT", "JP") for t in (drawn.get(iso) or {}).get("mouse", []))
                  and all((drawn.get(iso) or {}).get("mouse") for iso in ("PT", "JP")),
                  "a tap that left the focus elsewhere (Safari's mouse click) moves no focus"))

# --- the stand-in mirrors the drawn block ------------------------------------------------
def as_drawn_layout(h):
    """The client's markup less what doesn't size it: screen-reader words,
    the title, link targets, chip state; its h3 as the stand-in's div."""
    h = re.sub(r'<span class="vh">.*?</span>', "", h)
    h = re.sub(r' title="[^"]*"', "", h)
    h = re.sub(r' target="_blank" rel="[^"]*" href="[^"]*"', "", h)
    h = re.sub(r' aria-pressed="(?:true|false)" data-si="\d+"', "", h)
    return h.replace('<h3 class="staytitle">', '<div class="staytitle">').replace("</h3>", "</div>")


def as_stand_in(h):
    h = re.sub(r'^<div class="gsizer"[^>]*>', "", h)
    return re.sub(r"</div>$", "", h).replace(' tabindex="-1"', "")


same = {iso: bool(drawn.get(iso)) and as_drawn_layout(drawn[iso]["first"]) == as_stand_in(guide_sizers.stay(iso))
        for iso in PICK}
results.append(ok(all(same.values()), "the stand-in is the drawn block's layout, span for span (%s)" % same))
# Every country with spots, its first chip drawn by renderGuideStay under jsc
# against its stand-in: named, unnamed (.stayhw) and plain Hostelworld alike.
ALL = sorted(i for i in COORDS if isinstance(COORDS[i], list) and spots(i))
prog_all = "\n".join([js_const("esc"), REGION_JS, js_const("STAY22_AID"), js_const("HW_CAMREF"), js_const("HW_COUNTRY"),
                      js_fn("hostelworldURL"), js_const("HW_ANY"), "let _hwFailed = false;",
                  "let _staySpotIdx = 0, _staySpotIso = null, _ssrNoStay = null;",
                      "let _sgPend = null;", js_fn("stayGlobeWanted"), "function stayGlobeKeep() {}", "function stayGlobeMount() {}",
                      js_fn("renderGuideStay")]) + """
const COORDS = %s, HWC = %s, DATES = %s, ALL = %s, out = {};
let host = null, ccGuideIso = null, advisories = null;
const document = { activeElement: null }, window = {}, $ = (id) => (id === "guideStay" ? host : null), holdSizer = () => {};
const guideNoBookings = () => false, dntSettled = () => true, stayDates = () => DATES;
const ensureStayCoords = () => Promise.resolve(COORDS), ensureBookingsKnown = () => Promise.resolve(null);
const ensureHwCities = () => Promise.resolve(HWC);
(async () => {
  for (const iso of ALL) {
    host = { innerHTML: "", hidden: true, style: {}, firstChild: null, dataset: {}, querySelectorAll: () => [], querySelector: () => null };
    ccGuideIso = iso; renderGuideStay(iso);
    for (let k = 0; k < 20; k++) await null;
    out[iso] = host.innerHTML;
  }
  print(JSON.stringify(out));
})();""" % (json.dumps({i: COORDS[i] for i in ALL}), json.dumps(HWC), json.dumps(DATES), json.dumps(ALL))
try:
    p_all = subprocess.run([JSC, "-e", prog_all], capture_output=True, text=True, timeout=30)
    drawn_all = json.loads(p_all.stdout) if p_all.stdout.strip() else {"error": p_all.stderr[:300]}
except Exception as e:  # noqa: BLE001
    drawn_all = {"error": str(e)}
# (Compared as text: app.js esc() writes an apostrophe &#39;, Python's escape &#x27;.)
differ = [i for i in ALL if not drawn_all.get(i)
          or html.unescape(as_drawn_layout(drawn_all[i])) != html.unescape(as_stand_in(guide_sizers.stay(i)))]
kinds = {"named": 0, "unnamed": 0, "plain": 0}
for i in ALL:
    hh = drawn_all.get(i) or ""
    kinds["named" if "stayto stayhw" in hh and "hostels near" in hh else "unnamed" if "stayhw" in hh else "plain"] += 1
results.append(ok(len(drawn_all) == len(ALL) > 180 and not differ and min(kinds.values()) > 10,
                  "every country's stand-in is its drawn first chip's layout, span for span (%d countries: %s; differ: %s%s)"
                  % (len(ALL), kinds, differ[:6], " " + drawn_all["error"] if "error" in drawn_all else "")))
bad = []
for iso in sorted(COORDS):
    h = guide_sizers.stay(iso)
    sp = [s for s in (COORDS[iso] if isinstance(COORDS[iso], list) else []) if s.get("ll") and s.get("n")]
    if not sp:
        continue
    vr = guide_sizers.vrbo(iso)
    b = buttons(h)
    hw_named = sp[0]["n"] in HWC.get(iso, {})
    hw_cls = "stayto stayhw" if any(x["n"] in HWC.get(iso, {}) for x in sp) else ""
    if (not h.startswith('<div class="gsizer"') or '<div class="staytitle">🏨 Where to stay</div>' + BOX not in h
            or [x["place"] for x in b] != [sp[0]["n"]] * (2 if vr else 1) + [sp[0]["n"] if hw_named else None]
            or [x["cls"] for x in b] != ["stayto"] + (["stayto stayvr"] if vr else []) + [hw_cls]
            or ("staychip" in h) is not (len(sp) > 1) or "near" in h.split('<div class="staychips">')[0].split("staybtns")[0]):
        bad.append(iso)
results.append(ok(not bad, "every country's stand-in: the heading and the globe box, Booking.com (and Vrbo where vrbo()) naming the first"
                  " spot, Hostelworld naming it where it has a city page, .stayhw where any spot has one, main's plain"
                  " button elsewhere; chips only for two spots or more (wrong: %s)" % bad[:8]))
# Every chip of every country, drawn by the stand-in's rule: a chip tap that
# names Hostelworld, or stops naming it, keeps .stayhw, so the row it starts
# from is the same width (the sweep in the browser measures the heights).
flip = [iso for iso in sorted(HWC) if not all(guide_sizers.stay(iso, [s] + [x for x in spots(iso) if x is not s]).count("stayhw") == 1
                                              for s in spots(iso))]
results.append(ok(not flip, "every country with a city page keeps .stayhw on Hostelworld whichever spot comes first"
                  " (lost on: %s)" % flip[:8]))

# --- the stylesheet ------------------------------------------------------------------------
def rule(sel):
    m = re.search(r"^%s \{([^}]*)\}" % re.escape(sel), CSS, re.M)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""


bk, vr, at, hwr = rule(".staybtn.stayto"), rule(".staybtn.stayvr"), rule(".stayto .stayat"), rule(".staybtn.stayhw")
results.append(ok("flex: 1 1 19em" in bk and "min-width: min(19em, 100%)" in bk and "max-width: max-content" in bk
                  and "white-space: nowrap" in bk and "display: inline-flex" in bk
                  and "flex-basis: 13em" in vr and "min-width: min(13em, 100%)" in vr
                  and all(x in at for x in ("min-width: 0", "overflow: hidden", "text-overflow: ellipsis", "position: relative"))
                  and "flex: none" in rule(".stayto > *")
                  and re.search(r"flex-basis: ([\d.]+em); min-width: \1; min-width: min\(\1, 100%\)", hwr),
                  "styles.css: Booking.com at least 19em, Vrbo 13em, growing only to their content and shrinking only"
                  " to the column, one line, the place"
                  " cut with an ellipsis and holding its screen-reader words; Hostelworld's .stayhw a fixed start"
                  " width of its own (%s | %s | %s | %s)" % (bk, vr, at, hwr)))
# The empty block's hold for the countries renderGuideStay marks data-hw
# (a spot with a Hostelworld city page): its fixed-width button adds a row in
# three bands, worked out from the start widths at 13.5px (Booking.com 19em,
# Vrbo 13em, Hostelworld 12em, 17em on a phone, 8px gaps) and the stays
# column (the viewport less 30px on a phone, less 42px to 899px, half of it
# less 35px from 900px): beside Vrbo on a phone while Vrbo and a 17em
# Hostelworld don't fit side by side; beside Booking.com and Vrbo below 610px
# of column; beside Booking.com alone (no Vrbo) from 900px below 426.5px.
EM, GAP = 13.5, 8
bands = {"phone": int((13 + 17) * EM + GAP + 30 - 0.001),
         "mid": int((19 + 13 + 12) * EM + 2 * GAP + 42 - 0.001),
         "wide": int(((19 + 12) * EM + GAP + 35) * 2 - 0.001)}
flat = re.sub(r"\s+", " ", CSS)
holds = {"phone": "@media (max-width: %dpx) { #guideStay[data-hw=\"vrbo\"]:empty { min-height: 495px; } }" % bands["phone"],
         "mid": "@media (min-width: 561px) and (max-width: %dpx) { #guideStay[data-hw=\"vrbo\"]:empty { min-height: 470px; } }"
                % bands["mid"],
         "wide": "@media (min-width: 900px) and (max-width: %dpx) { #guideStay[data-hw=\"solo\"]:empty { min-height: 509px; } }"
                 % bands["wide"]}
fill = re.search(r"@media \(max-width: 560px\) \{[^{}]*\.staybtn\.stayhw \{[^}]*\}\s*"
                 r"\.staybtns:has\(> \.stayhw\) > \.stayto \{ max-width: none; \}\s*\}", CSS)
results.append(ok(bands == {"phone": 442, "mid": 651, "wide": 922} and all(h in flat for h in holds.values()) and fill,
                  "styles.css holds the marked countries' empty block at their own medians plus the globe box in the"
                  " bands where Hostelworld's fixed width adds a row (to %(phone)dpx beside Vrbo 245+250, 561-%(mid)dpx"
                  " 160+310, 900-%(wide)dpx without Vrbo 199+310), and on a phone the buttons of a row with .stayhw fill"
                  " their rows (%(miss)s)"
                  % dict(bands, miss=[k for k, h in holds.items() if h not in flat] + ([] if fill else ["fill"]))))
with open(os.path.join(ROOT, "fxtracker", "guide_sizers.py"), encoding="utf-8") as f:
    SIZERS = f.read()
results.append(ok(not any("staynear" in t for t in (CSS, APP, SIZERS)), "no .staynear left (styles.css, app.js, guide_sizers)"))

# --- the globe box (round 17) ----------------------------------------------------------------
# The stand-in leaves it out on request (a government's list still on its way:
# server.py _guide_sizers), and otherwise has it once, right under the heading.
pt = guide_sizers.stay("PT")
results.append(ok(pt.count(BOX) == 1 and guide_sizers.stay("PT", globe=False) == pt.replace(BOX, "", 1)
                  and BOX not in guide_sizers.stay("PT", globe=False),
                  "stand-in: the box once, under the heading; globe=False is the same block without it"))
# Every empty-block hold counts the box: +250 on a phone (240 and its 10px gap), +310 from 561px (300 + 10).
results.append(ok(re.search(r"^#guideStay:empty \{ min-height: 425px; \}", CSS, re.M)
                  and re.search(r"@media \(max-width: 560px\) \{[^{}]*(?:\{[^}]*\}[^{}]*)*?#guideStay:empty \{ min-height: 449px; \}", CSS)
                  and "@media (min-width: 900px) { #guideStay:empty { min-height: 470px; } }" in flat
                  and not re.search(r"#guideStay(?:\[data-hw=[^\]]*\])?:empty \{ min-height: (?:115|199|160|245)px; \}", CSS),
                  "the empty block's holds count the globe box: 425 (561-899), 449 on a phone, 470 from 900px"))
# stayGlobeWanted, and what renderGuideStay draws with it (under jsc).
prog_sg = "\n".join([js_const("esc"), REGION_JS, js_const("STAY22_AID"), js_const("HW_CAMREF"), js_const("HW_COUNTRY"),
                     js_fn("hostelworldURL"), js_const("HW_ANY"), "let _hwFailed = false;",
                     "let _staySpotIdx = 0, _staySpotIso = null, _ssrNoStay = null;",
                     "let _sgPend = null;", js_fn("stayGlobeWanted"), "function stayGlobeKeep() {}", "function stayGlobeMount() {}",
                     js_fn("holdSizer"), js_fn("renderGuideStay")]) + """
const COORDS = %s, HWC = %s, DATES = %s, out = {};
let host = null, ccGuideIso = null, advisories = null;
const document = { activeElement: null }, window = {}, $ = (id) => (id === "guideStay" ? host : null);
const guideNoBookings = () => false, dntSettled = () => true, stayDates = () => DATES;
const ensureStayCoords = () => Promise.resolve(COORDS), ensureBookingsKnown = () => Promise.resolve(null);
const ensureHwCities = () => Promise.resolve(HWC);
// A host holding a block: the server's stand-in (.gsizer data-for) or a drawn one (data-for on the host),
// with or without the globe box; what it holds follows its innerHTML.
const mk = (kind, iso, box) => {
  const blk = { dataset: { for: iso }, querySelector: (q) => (q === ".stayglobe" && box ? {} : null) };
  return { _html: kind ? "x" : "", _sz: kind === "sizer", _box: kind === "drawn" && box, hidden: false, style: {},
    dataset: kind === "drawn" ? { for: iso } : {}, offsetHeight: 0,
    get innerHTML() { return this._html; },
    set innerHTML(v) { this._html = v; this._sz = false; this._box = v.includes("stayglobe"); },
    get firstChild() { return this._html ? {} : null; },
    querySelectorAll: () => [],
    querySelector(q) { return q === ".gsizer" ? (this._sz ? blk : null) : q === ".stayglobe" && this._box ? {} : null; } };
};
(async () => {
  out.wanted = {
    sizer_nobox: stayGlobeWanted(mk("sizer", "PT", false), "PT"),
    sizer_box: stayGlobeWanted(mk("sizer", "PT", true), "PT"),
    empty: stayGlobeWanted(mk(null, null, false), "PT"),
    other_sizer: stayGlobeWanted(mk("sizer", "JP", false), "PT"),
    other_drawn: stayGlobeWanted(mk("drawn", "JP", false), "PT"),
    drawn_nobox: stayGlobeWanted(mk("drawn", "PT", false), "PT"),
    drawn_box: stayGlobeWanted(mk("drawn", "PT", true), "PT") };
  for (const [name, kind, box] of [["nobox", "sizer", false], ["box", "sizer", true], ["empty", null, false]]) {
    host = mk(kind, "PT", box); ccGuideIso = "PT";
    renderGuideStay("PT");
    // drawn again before the files land (a month click while a list is pending): the same answer
    const again = host.innerHTML === "" ? (renderGuideStay("PT"), 1) : 0;
    for (let k = 0; k < 20; k++) await null;
    const first = host.innerHTML;
    renderGuideStay("PT");                     // and over its own drawn block (a chip tap, a month)
    for (let k = 0; k < 20; k++) await null;
    out[name] = [first, again, host.innerHTML === first];
  }
  print(JSON.stringify(out));
})();""" % (json.dumps({"PT": COORDS["PT"]}), json.dumps({"PT": HWC["PT"]}), json.dumps(DATES))
try:
    p_sg = subprocess.run([JSC, "-e", prog_sg], capture_output=True, text=True, timeout=30)
    sg = json.loads(p_sg.stdout) if p_sg.stdout.strip() else {"error": p_sg.stderr[:300]}
except Exception as e:  # noqa: BLE001
    sg = {"error": str(e)}
results.append(ok(sg.get("wanted") == {"sizer_nobox": False, "sizer_box": True, "empty": True, "other_sizer": True,
                                       "other_drawn": True, "drawn_nobox": False, "drawn_box": True},
                  "stayGlobeWanted: no box only over this country's own block without one (its stand-in or its own"
                  " draw); an empty host or another country's block gets it (%s)" % sg))
results.append(ok(sg.get("nobox", [""])[0].startswith('<h3 class="staytitle">🏨 Where to stay</h3><div class="staychips">')
                  and "stayglobe" not in sg["nobox"][0] and sg["nobox"][1] == 1
                  and sg.get("box", [""])[0].startswith('<h3 class="staytitle">🏨 Where to stay</h3>' + BOX)
                  and sg.get("empty", [""])[0].startswith('<h3 class="staytitle">🏨 Where to stay</h3>' + BOX)
                  and sg["empty"][1] == 1 and all(sg[k][2] for k in ("nobox", "box", "empty")),
                  "over Portugal's stand-in without the box the drawn block has none, drawn twice before the files land"
                  " too, and drawn again over itself; with the box, or on an empty host, it has it, and keeps it"))

# While a government's list is on its way, another country's block drawn in-app gets no box either (the
# server's rule for its own stand-in): this page went out without it (_sgPend, read once from its own
# stand-in), or the advisories say a list is pending; unless that country's stays are already known to show.
prog_pend = "\n".join([js_const("esc"), REGION_JS, js_const("STAY22_AID"), js_const("HW_CAMREF"), js_const("HW_COUNTRY"),
                       js_fn("hostelworldURL"), js_const("HW_ANY"), "let _hwFailed = false;",
                       "let _staySpotIdx = 0, _staySpotIso = null, _ssrNoStay = null;",
                       js_const("_sgPend"), js_fn("stayGlobeWanted"), "function stayGlobeKeep() {}", "function stayGlobeMount() {}",
                       js_fn("holdSizer"), js_const("dntSettled"), js_fn("renderGuideStay")]) + """
const COORDS = %s, HWC = %s, DATES = %s, out = {};
let host = null, ccGuideIso = null, advisories = null, known = null;
const document = { activeElement: null }, window = { __WGGC__: PAGE }, $ = (id) => (id === "guideStay" ? host : null);
const guideNoBookings = () => known, stayDates = () => DATES;
const ensureStayCoords = () => Promise.resolve(COORDS), ensureBookingsKnown = () => Promise.resolve(null);
const ensureHwCities = () => Promise.resolve(HWC);
const mk = (kind, iso, box) => {
  const blk = { dataset: { for: iso }, querySelector: (q) => (q === ".stayglobe" && box ? {} : null) };
  return { _html: kind ? "x" : "", _sz: kind === "sizer", hidden: false, style: {}, dataset: {}, offsetHeight: 0,
    get innerHTML() { return this._html; }, set innerHTML(v) { this._html = v; this._sz = false; },
    get firstChild() { return this._html ? {} : null; }, querySelectorAll: () => [],
    querySelector(q) { return q === ".gsizer" ? (this._sz ? blk : null) : q === ".stayglobe" && this._html.includes("stayglobe") ? {} : null; } };
};
(async () => {
  out.own = stayGlobeWanted(mk("sizer", "PT", BOXED), "PT");
  out.pend = _sgPend;
  known = null; out.sa_unknown = stayGlobeWanted(mk(null, null, false), "SA");
  known = true; out.sa_none = stayGlobeWanted(mk(null, null, false), "SA");
  known = false; out.jp_known = stayGlobeWanted(mk(null, null, false), "JP");
  advisories = { dnt_pending: ["ca"] }; known = null; out.adv_pending = stayGlobeWanted(mk(null, null, false), "SA");
  advisories = { dnt_pending: ["ca"], dnt_failed: ["ca"] }; out.adv_failed = stayGlobeWanted(mk(null, null, false), "SA");
  advisories = {}; out.adv_settled = stayGlobeWanted(mk(null, null, false), "SA");
  // drawn in-app for Japan while unknown: no box, data-sg "0" (the CSS hold for it is base's)
  advisories = PAGE_ADV; known = null; host = mk("drawn", "PT", true); host.dataset.for = "PT"; ccGuideIso = "JP";
  renderGuideStay("JP");
  out.sg_attr = host.dataset.sg;
  known = false;
  for (let k = 0; k < 20; k++) await null;
  out.jp_html = host.innerHTML.slice(0, 120);
  print(JSON.stringify(out));
})();""" % (json.dumps({"JP": COORDS["JP"]}), json.dumps({"JP": HWC.get("JP", {})}), json.dumps(DATES))
pend = {}
for name, page, boxed, adv in [("served_pending", "PT", "false", "null"), ("served_full", "PT", "true", "{ dnt_pending: ['de'] }"),
                               ("full_settled", "PT", "true", "null")]:
    src = prog_pend.replace("PAGE_ADV", adv).replace("BOXED", boxed).replace("PAGE", json.dumps(page), 1)
    try:
        pp = subprocess.run([JSC, "-e", src], capture_output=True, text=True, timeout=30)
        pend[name] = json.loads(pp.stdout) if pp.stdout.strip() else {"error": pp.stderr[:300]}
    except Exception as e:  # noqa: BLE001
        pend[name] = {"error": str(e)}
sp_, sf_, fs_ = pend["served_pending"], pend["served_full"], pend["full_settled"]
results.append(ok(sp_.get("own") is False and sp_.get("pend") is True and sp_.get("sa_unknown") is False
                  and sp_.get("sa_none") is False and sp_.get("jp_known") is True
                  and sf_.get("pend") is False and sf_.get("sa_unknown") is True and sf_.get("adv_pending") is False
                  and sf_.get("adv_failed") is True and sf_.get("adv_settled") is True,
                  "stayGlobeWanted, a list on its way: a page served without the box draws none for another country"
                  " until its stays are known to show (Japan: box); a page served with it draws one, unless the"
                  " advisories say a list is pending (a failed one is not waited for) (%s)" % pend))
results.append(ok(sp_.get("sg_attr") == "0" and sp_.get("jp_html", "").startswith('<h3 class="staytitle">🏨 Where to stay</h3><div class="staychips">')
                  and sf_.get("sg_attr") == "0" and "stayglobe" not in sf_.get("jp_html", "x")
                  and fs_.get("sg_attr") == "1" and fs_.get("jp_html", "").startswith('<h3 class="staytitle">🏨 Where to stay</h3>' + BOX),
                  "an in-app switch to Japan while a list is on its way: emptied with data-sg=\"0\" and drawn without the"
                  " box; with every list in hand: data-sg=\"1\", the box (%s)"
                  % {k: (v.get("sg_attr"), v.get("jp_html", "")[:70]) for k, v in pend.items()}))
# Their holds: base's, after every other #guideStay:empty hold (same specificity as the data-hw ones: later wins).
sg0 = ['#guideStay[data-sg="0"]:empty { min-height: 115px; }',
       '@media (max-width: 560px) { #guideStay[data-sg="0"]:empty { min-height: 199px; } }',
       '@media (max-width: 442px) { #guideStay[data-sg="0"][data-hw="vrbo"]:empty { min-height: 245px; } }',
       '@media (min-width: 561px) and (max-width: 651px) { #guideStay[data-sg="0"][data-hw="vrbo"]:empty { min-height: 160px; } }',
       '@media (min-width: 900px) { #guideStay[data-sg="0"]:empty { min-height: 160px; } }',
       '@media (min-width: 900px) and (max-width: 922px) { #guideStay[data-sg="0"][data-hw="solo"]:empty { min-height: 199px; } }']
pos = [flat.find(x) for x in sg0]
last_other = max(m.start() for m in re.finditer(r"#guideStay(?:\[data-hw=[^\]]*\])?:empty \{ min-height", flat))
results.append(ok(all(p_ >= 0 for p_ in pos) and pos == sorted(pos) and min(pos) > last_other,
                  "styles.css: an in-app block without the box (data-sg=\"0\") is held at base's heights (115, 199 on a"
                  " phone, 245 beside Vrbo to 442px, 160 561-651px beside Vrbo, 160 from 900px, 199 900-922px without"
                  " Vrbo), after every other hold (%s)" % pos))


def media_rules(media, sel):
    """The body of each `sel` rule inside a media block written exactly `media`, with the block's whole text."""
    out = []
    for m in re.finditer(re.escape(media) + r" \{\n(.*?)\n\}", CSS, re.S):
        r = re.search(r"(?:^|\n)\s*%s \{([^}]*)\}" % re.escape(sel), m.group(1))
        if r:
            out.append((re.sub(r"\s+", " ", r.group(1)).strip(), m.group(1)))
    return out


sgb, sgc, sgf = rule(".stayglobe"), rule(".stayglobe canvas"), rule(".stayglobe canvas.fit")
m561, m900 = media_rules("@media (min-width: 561px)", ".stayglobe"), media_rules("@media (min-width: 900px)", ".stayglobe")
results.append(ok(all(x in sgb for x in ("height: 240px", "max-width: 480px", "margin: 0 auto 10px", "contain: size layout paint",
                                          "background: var(--mapbg)", "overflow: hidden", "position: relative"))
                  and all(x in sgc for x in ("position: absolute", "left: 50%", "top: 50%", "transform: translate(-50%, -50%)"))
                  and all(x in sgf for x in ("left: 0", "top: 0", "transform: none"))
                  and len(m561) == 1 and all(x in m561[0][0] for x in ("width: min(100%, 480px)", "height: 300px",
                                                                      "margin-left: auto", "margin-right: auto"))
                  and len(m900) == 1 and all(x in m900[0][0] for x in ("width: auto", "max-width: none", "margin-left: 0", "margin-right: 0"))
                  and not any(c in blk for _r, blk in m561 + m900 for c in (".guidegrid", ".staycol", ".farecol")),
                  "styles.css: the globe box 240px on a phone (at most 480 wide, centred), 300 from 561px centred up to 480"
                  " wide, the column's width from 900px; contained, on the maps' ground, the canvases laid over it at its"
                  " top left at its size (fit), else centred (B1-2: sized in CSS px by app.js, never stretched); its media"
                  " blocks its own (%s | %s | %s | %s | %s)" % (sgb, sgc, sgf, [r for r, _b in m561], [r for r, _b in m900])))

print("\n%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
