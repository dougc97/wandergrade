"""Invisible stand-ins for the guide blocks app.js fills late, served inside
those blocks so each one is its own height from the first paint.

The visa line, the advisory (the level, the government's sentence, Canada's
safety notes and the health line), the AI buttons, the weather chart, the
stays and the insurance line are empty until app.js and their fetches land,
and were held at one height each (per advisory level for the advisory): the
median of 55 guides. Real advisories run from 69 to 700px, and every guide
away from the median moved the weather chart, the fare column and everything
under them when it filled — Thailand +36px at 768 and +68 at 1024, Italy -73
at 1024, Mexico +80-99 on a phone, Japan and Iceland -26; the AI buttons are
one row or two by the country's name (Italy 45px on a phone, held at 100),
the stays 154px at 1000-1149 for Thailand (held at 115), the chart 309 for
Thailand at 768 (held at 272). For a reader scrolling during a slow load
that was CLS 0.02-0.07 on most guides. The server has what those blocks will
say: the three governments' advisory lists (one stand-in each, the
reader's own picked before the first paint) and Canada's notes as its own
caches hold them, the health document, and the visa (one visa line per
passport the From picker offers, the reader's picked before the first
paint: visa_passports), climate, activity and stay files app.js reads too. So it writes them, in app.js's own markup and classes, into a
hidden wrapper (.gsizer): the browser wraps that at the reader's real width,
which no per-level or per-band number could (measured equal to the drawn
blocks, to the pixel, on 20 guides at 390-1280). app.js replaces it, and
where it empties a block before refilling it holds the wrapper's height
until then (holdSizer). "Things to do in X" (acts) has one too since it
moved right under the photos (round 15), where anything it gained as it
filled moved the whole guide under it, and so has "What's in season"
(season), which left that block for one of its own.

The markup mirrors renderGuideVisa / renderGuideSafety / renderWatchouts /
renderGuideHealth / renderGuideAI / renderCountryClimate / renderGuideStay /
fillGuideInsurance / renderActivity / renderGuideSeason in public/app.js — change them
together; it only has to wrap like them, so links have no targets and
nothing in it can be focused, clicked or read aloud (aria-hidden,
visibility:hidden, data-nosnippet for search). A block the server can't
see the content of yet (cold caches) gets no stand-in and keeps the
stylesheet's median.
"""

import datetime
import html
import json
import os
import re

from . import avoid_marks

PUBLIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public")
_files = {}


def _json(name):
    """A public/ data file app.js reads too, loaded once (they ship with
    the code)."""
    if name not in _files:
        try:
            with open(os.path.join(PUBLIC, name), encoding="utf-8") as f:
                _files[name] = json.load(f)
        except (OSError, ValueError):
            _files[name] = {}
    return _files[name]


ADV_LVL_WORDS = {
    "us": ["Normal precautions", "Increased caution", "Reconsider travel", "Do not travel"],
    "ca": ["Normal security precautions", "High degree of caution",
           "Avoid non-essential travel", "Avoid all travel"],
}
DE_LVL_LABEL = {1: "No warning", 2: "Some regions", 4: "Travel warning"}
MON_ABBR = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ADV_MOVE_DAYS = 180          # app.js ADV_MOVE_DAYS: a move shows for this long
WN_CHIP = "West Nile"


def _e(s):
    return html.escape(str(s or ""), quote=True)


def _wrap(iso, inner, src=None, pp=None):
    return ('<div class="gsizer" aria-hidden="true" data-nosnippet data-for="%s"%s%s>%s</div>'
            % (_e(iso), ' data-src="%s"' % _e(src) if src else "", ' data-pp="%s"' % _e(pp) if pp else "", inner))


def _day_short(d, today):
    """app.js fmtDayShort: "7 Jul", the year only when it isn't this one."""
    p = str(d or "")[:10].split("-")
    if len(p) < 3 or not p[1].isdigit() or not 1 <= int(p[1]) <= 12:
        return str(d or "")
    return "%d %s%s" % (int(p[2]), MON_ABBR[int(p[1]) - 1],
                        "" if int(p[0]) == today.year else " " + p[0])


def _chip(name, kind=""):
    """app.js chipHTML, less the visually-hidden words (out of the flow)."""
    if kind == "notice":
        return ('<span class="rkchip notice"><span>⚠️ </span><span class="rkname">%s</span></span>' % _e(name))
    if kind == "area":
        return '<span class="rkchip"><span class="rkname">%s</span><span class="rkmark"> ◐</span></span>' % _e(name)
    return '<span class="rkchip"><span class="rkname">%s</span></span>' % _e(name)


def _watchouts(wo, lvl, today=None):
    """renderWatchouts: at Level 1-2 the regional lines and a closed fold
    (its summary line only); at 3-4 the heading, the chips, the regional
    lines and the Safety-tab link. Notes that speak for an earlier day
    (as_of) are dated after Canada's name, as app.js woAsOf dates them, and
    on a fold that has no credit of its own."""
    if not wo or not (wo.get("watchouts") or wo.get("regional")):
        return ""
    chips = '<span class="wochips">' + "".join(
        '<span class="wochip">%s</span>' % _e(x.get("t")) for x in wo.get("watchouts") or []) + "</span>"
    reg = ""
    for r in wo.get("regional") or []:
        if isinstance(r.get("line"), str) and r.get("line") and r.get("call"):
            # watchouts.py's line, the words app.js draws, ⓘ and all (its tip
            # left off: nothing here is read or hovered).
            reg += ('<span class="woreg">📍 <b>%s</b>: %s%s</span>'
                    % (_e(r["call"]), _e(r["line"]), ' <span class="muted">ⓘ</span>' if r.get("text") else ""))
            continue
        head = (r.get("t") or "").split(" - ")[-1]
        regions = r.get("regions") or []
        if regions:
            lst = ": " + ", ".join(regions[:10]) + (" +%d more" % (len(regions) - 10) if len(regions) > 10 else "")
        else:
            lst = ": " + r["lead"] if r.get("lead") else ""
        starred = any(str(x).endswith("*") for x in regions)
        reg += ('<span class="woreg">📍 <b>%s</b>%s%s</span>'
                % (_e(head), _e(lst), ' <span class="muted">(* parts excepted — see details)</span>' if starred else ""))
    as_of = ", as of " + _day_short(wo["as_of"], today or datetime.date.today()) if wo.get("as_of") else ""
    src = ('<span class="muted">(per %s%s)</span>'
           % (_e((wo.get("source") or "") + as_of), " — <a>details ↗</a>" if wo.get("link") else ""))
    if 0 < lvl <= 2:
        return (('<span class="wohead">Regional advice %s</span>' % src + reg if reg else "")
                + '<details class="wofold"><summary>🧭 Safety notes (%d)%s</summary></details>'
                % (len(wo.get("watchouts") or []), _e(as_of) if reg else " " + src))
    return ('<span class="wohead">Safety notes %s</span>' % src + chips + reg
            + '<span class="advsrcnote"><button type="button" class="linkbtn wotab" tabindex="-1">'
              'full picture → Safety tab</button></span>')


def _wn_agency(w, c):
    m = re.match(r"^(ECDC|CDC):", (c or {}).get("t") or "")
    return m.group(1) if m else (w.get("source") or "ECDC")


def _health(hdoc, iso, parent):
    """renderGuideHealth: Canada's diseases as chips, then West Nile."""
    cs = (hdoc or {}).get("c") or {}
    hp = parent if (iso not in cs and parent) else None
    hz = cs.get(hp or iso)
    if not hz:
        return ""
    w = (hdoc or {}).get("w") or {}
    wc = ((w.get("c") or {}).get(hp or iso)) if w else None
    notice, areas = hz.get("n") or [], hz.get("a") or []
    names = list(notice) + [x for x in hz.get("h") or [] if x not in notice]
    chips = "".join(_chip(n, "notice" if n in notice else "area" if n in areas else "") for n in names)
    body = ('<span class="hzwrap">%s</span> <span class="muted">ⓘ</span>' % chips if hz.get("h")
            else '<span class="muted">only the usual ⓘ</span>')
    link = " <a>health advice ↗</a>" if hz.get("s") else ""
    wn = ""
    if wc:
        by = _wn_agency(w, wc)
        ym = re.search(r"\b(?:in|the) (\d{4})\b", wc.get("t") or "")
        year = ym.group(1) if ym else (w.get("season") or "")
        cite = ("<a>per %s%s ↗</a>" % (_e(by), ", " + _e(year) if year else "")) if by in ("ECDC", "CDC") else "per " + _e(by)
        wn = ' <span class="hzwrap">%s</span> %s <span class="muted">ⓘ</span>' % (_chip(WN_CHIP), cite)
    who = " (%s)" % _e(parent_name(hp)) if hp else ""
    return ('<div class="guidehealth"><b><span>💉 </span>Health · per the Government of Canada%s:</b> '
            % who + body + link + wn + "</div>")


_PARENT_NAMES = {"GB": "United Kingdom", "DK": "Denmark"}


def parent_name(iso):
    return _PARENT_NAMES.get(iso, iso)


# app.js GUIDE_PARENT and ADV_PARENT: England, Scotland and Wales read the
# UK's advisory and health advice; the Crown Dependencies the UK's advisory,
# the Faroes Denmark's.
GUIDE_PARENT = {"GB-ENG": "GB", "GB-SCT": "GB", "GB-WLS": "GB"}
ADV_PARENT = dict(GUIDE_PARENT, GG="GB", IM="GB", JE="GB", FO="DK")


# app.js advSrcName's fallbacks, for a payload without its source_name.
_SRC_SHORT = {"us": "U.S. State Department", "ca": "Global Affairs Canada", "de": "German Foreign Office"}


def level_of(iso, items):
    """app.js guideAdvLevel on one list's {ISO: entry}: the country's level,
    a territory the list doesn't rate on its own reading its parent's, 0
    when the list rates neither (or rates it with no number)."""
    parent = ADV_PARENT.get(iso) if iso not in items and ADV_PARENT.get(iso) in items else None
    item = items.get(iso) or (items.get(parent) if parent else None)
    try:
        return int(str((item or {}).get("level") or 0).strip())
    except (TypeError, ValueError):
        return 0


def safety(iso, items, source_name, wo, hdoc, today=None, source="us"):
    """The advisory block as renderGuideSafety draws it for a reader of the
    `source` government's list (the US's, the default), or "" without an
    entry to draw from. `items` maps ISO -> entry of that cached
    /api/advisories payload, `wo` is Canada's cached notes for the country,
    `hdoc` the health document. Canada's and Germany's are marked data-src
    (styles.css shows the one for the reader's source, data-gsrc)."""
    parent = ADV_PARENT.get(iso) if iso not in items and ADV_PARENT.get(iso) in items else None
    item = items.get(iso) or (items.get(parent) if parent else None)
    if not item or not item.get("level"):
        return ""
    today = today or datetime.date.today()
    try:
        lvl = int(item.get("level") or 0)
    except (TypeError, ValueError):
        return ""
    src_of = item.get("via") or source
    words = (DE_LVL_LABEL.get(lvl, "") if src_of == "de"
             else (ADV_LVL_WORDS.get(src_of) or ADV_LVL_WORDS["us"])[lvl - 1] if 1 <= lvl <= 4 else "")
    badge = words if src_of == "de" else "Level %d · %s" % (lvl, words)
    cls = "nowarn" if src_of == "de" and lvl == 1 else "advlvl%d" % lvl
    src = (item.get("via_name") or source_name or _SRC_SHORT.get(source, _SRC_SHORT["us"])) + (
        " (%s advisory)" % parent_name(parent) if parent else "")
    moved = ""
    on = item.get("changed") or item.get("updated") or ""
    cutoff = (today - datetime.timedelta(days=ADV_MOVE_DAYS)).isoformat()
    if item.get("change") in ("up", "down") and on and str(on)[:10] >= cutoff:
        up = item["change"] == "up"
        moved = ' <span class="advmoved %s">%s %s</span>' % (
            "chup" if up else "chdown", "▲ raised" if up else "▼ lowered", _e(_day_short(on, today)))
    why = ' <span class="advwhy">“%s”</span>' % _e(item["summary"]) if item.get("summary") else ""
    inner = ('<span class="advbadge %s">🛡️ %s</span>%s <span class="guidevisa-txt"><b>Safety · per %s:</b>%s '
             '<span class="advlinks"><a>full advisory ↗</a> · <button type="button" class="linkbtn" tabindex="-1">'
             'switch source (US · CA · DE) → Safety tab</button></span> <span>%s</span></span>'
             % (cls, _e(badge.rstrip(" ·")), moved, _e(src), why,
                _watchouts(wo, int((items.get(iso) or {}).get("level") or 0), today)))
    return _wrap(iso, inner + _health(hdoc, iso, GUIDE_PARENT.get(iso)), None if source == "us" else source)


def vrbo(iso):
    """app.js vrboOK: whether the stays block has a Vrbo button. The
    Americas, Europe and Oceania, less Russia (Expedia Group stopped selling
    travel there), Papua New Guinea, the Solomon Islands, Greenland, the
    Falklands and Cuba (next to no homes on Vrbo), plus the holiday-home
    markets of Thailand, Indonesia, South Africa, Morocco, the UAE,
    Mauritius, the Philippines and Sri Lanka; app.js says why for each.
    ISO_REGION is regionOf for every guide."""
    return iso in VRBO_ALSO or (ISO_REGION.get(iso) in VRBO_REGIONS and iso not in VRBO_NOT)


def stay(iso, spots=None, hw=None, globe=True):
    """The stays block as renderGuideStay draws it (first spot chosen), or ""
    with no spots (app.js hides the block then). Under the heading, the
    globe's fixed box (styles.css .stayglobe: 240px on a phone, 300 from
    561px; app.js stayGlobeMount draws into it); globe=False leaves it out
    (server.py: a government's list still on its way), and app.js then
    draws none over it (stayGlobeWanted). `spots` defaults to the
    country's entry in public/stay-coords.json and `hw` to its entry in
    public/hw-cities.json (each spot's Hostelworld city page), the files
    app.js reads. Its buttons are app.js's, in order: Booking.com and Vrbo
    where vrbo() says so (Portugal, Mexico, Australia; not Japan or Kenya),
    each naming the first spot, then Hostelworld: naming the first spot too
    where it has a city page (Japan's Kyoto), unnamed but as wide as a named
    one where another spot has one (styles.css .stayhw), and the plain
    button it always was where none has. The named ones are app.js's spans
    less the screen-reader words (out of the flow): styles.css .stayto wraps
    them on fixed widths, Booking.com on a row of its own on a phone and
    Hostelworld under Booking.com and Vrbo at 1280."""
    if spots is None:
        spots = _json("stay-coords.json").get(iso)
    if hw is None:
        hw = _json("hw-cities.json").get(iso)
    if isinstance(spots, dict):
        spots = [{"n": spots.get("near"), "ll": spots.get("ll")}]
    spots = [s for s in spots or [] if isinstance(s, dict) and s.get("ll") and s.get("n")]
    if not spots:
        return ""
    hw = hw if isinstance(hw, dict) else {}
    chips = ('<div class="staychips">' + "".join(
        '<button type="button" class="staychip%s" tabindex="-1">📍 %s</button>' % (" active" if i == 0 else "", _e(s["n"]))
        for i, s in enumerate(spots)) + "</div>") if len(spots) > 1 else ""

    def at(cls, emoji, name):
        return ('<a class="staybtn %s"><span><span aria-hidden="true">%s </span>%s</span>'
                '<span class="staysep" aria-hidden="true">·</span><span class="stayat">%s</span>'
                '<span class="ext" aria-hidden="true">↗</span></a>' % (cls, emoji, name, _e(spots[0]["n"])))
    if spots[0]["n"] in hw:
        hw_btn = at("stayto stayhw", "🎒", "Hostelworld")
    elif any(s["n"] in hw for s in spots):
        hw_btn = ('<a class="staybtn stayto stayhw"><span><span aria-hidden="true">🎒 </span>Hostelworld</span>'
                  '<span class="ext" aria-hidden="true">↗</span></a>')
    else:
        hw_btn = '<a class="staybtn">🎒 Hostelworld <span class="ext">↗</span></a>'
    # A <div>, not the h3 app.js writes: no heading in the served outline
    # for a block that isn't there yet (.staytitle sets the h3's font and
    # margins, so it lays out the same).
    return _wrap(iso, '<div class="staytitle">🏨 Where to stay</div>'
                 + ('<div class="stayglobe" aria-hidden="true"></div>' if globe else "")
                 + chips + '<div class="staybtns">' + at("stayto", "🏨", "Booking.com")
                 + (at("stayto stayvr", "🏡", "Vrbo") if vrbo(iso) else "")
                 + hw_btn + '</div>')


# app.js VISA_META: the chip's word and colour, and the line's words.
VISA_META = {
    "free": ("Visa-free", "vfree", "Visa-free entry"),
    "eta": ("eTA", "veasy", "Electronic travel authorization (apply online)"),
    "voa": ("On arrival", "veasy", "Visa on arrival"),
    "evisa": ("eVisa", "vmid", "eVisa — apply online before you go"),
    "required": ("Visa req'd", "vhard", "Visa required in advance (embassy/consulate)"),
    "special": ("Restricted", "vhard", "Special restrictions apply"),
    "check": ("Check", "vchk", "Requirements vary — verify before booking"),
}
MON_FULL = ["January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December"]


def visa(iso):
    """The visa line as renderGuideVisa draws it for a US passport (the
    default origin), or "" where it shows none. A reader from elsewhere gets
    their own passport's line, a line or two either way."""
    if (GUIDE_PARENT.get(iso) or iso) == "US":
        return _wrap(iso, '<span class="visa vfree">🛂 Home</span> '
                     '<span class="guidevisa-txt">Your home country — no visa needed.</span>')
    vj = _json("visa.json")
    v = vj.get(iso) or vj.get(GUIDE_PARENT.get(iso, iso)) or {}
    if not isinstance(v, dict) or not v.get("status"):
        return ""
    label, cls, long_ = VISA_META.get(v["status"]) or VISA_META["check"]
    detail = long_ + (" · " + v["note"] if v.get("note") else "")
    link = " <a>official details ↗</a>" if str(v.get("link") or "").startswith("https://travel.state.gov/") else ""
    y, _, m = str(vj.get("_verified") or "").partition("-")
    checked = (MON_FULL[int(m) - 1] + " " + y if m.isdigit() and 1 <= int(m) <= 12 else y) if y else ""
    as_of = (" Checked %s; verify before booking — rules change." % _e(checked) if checked
             else " Verify before booking — rules change.")
    return _wrap(iso, '<span class="visa %s">🛂 %s</span> <span class="guidevisa-txt"><b>Visa · US passport:</b> '
                 '%s.%s %s</span>' % (cls, _e(label), _e(detail), link, as_of))


# app.js DEMONYM: "German passport", not "Germany passport" (every From the
# picker offers is here; passportLabel says "passport of X" for the rest).
DEMONYM = {
    "US": "US", "GB": "British", "DE": "German", "FR": "French", "CA": "Canadian",
    "AU": "Australian", "NZ": "New Zealand", "IN": "Indian", "IT": "Italian", "ES": "Spanish", "PT": "Portuguese",
    "NL": "Dutch", "BE": "Belgian", "CH": "Swiss", "AT": "Austrian", "IE": "Irish", "SE": "Swedish", "NO": "Norwegian",
    "DK": "Danish", "FI": "Finnish", "PL": "Polish", "CZ": "Czech", "GR": "Greek", "TR": "Turkish", "IL": "Israeli",
    "JP": "Japanese", "KR": "South Korean", "CN": "Chinese", "TW": "Taiwanese", "HK": "Hong Kong", "SG": "Singaporean",
    "MY": "Malaysian", "TH": "Thai", "PH": "Filipino", "ID": "Indonesian", "VN": "Vietnamese", "AE": "Emirati",
    "SA": "Saudi", "ZA": "South African", "NG": "Nigerian", "KE": "Kenyan", "EG": "Egyptian", "MA": "Moroccan",
    "BR": "Brazilian", "AR": "Argentine", "CL": "Chilean", "CO": "Colombian", "PE": "Peruvian", "MX": "Mexican",
    "RU": "Russian", "UA": "Ukrainian", "RO": "Romanian", "HU": "Hungarian", "PK": "Pakistani", "BD": "Bangladeshi",
    "IS": "Icelandic", "LK": "Sri Lankan", "KH": "Cambodian", "CR": "Costa Rican", "DO": "Dominican", "PA": "Panamanian",
    "GH": "Ghanaian", "QA": "Qatari"}
MX_STATUS = {"f": "free", "t": "eta", "v": "voa", "e": "evisa", "r": "required", "x": "special"}
_CTA = {"GG": "GB", "JE": "GB", "IM": "GB"}   # app.js visaInfo: the Common Travel Area's UK rules
_GOV_LINK = re.compile(r"^https://(www\.)?(auswaertiges-amt\.de|travel\.gc\.ca)/")


def _visa_alt(iso, passport, adv_items):
    """One passport's visa line as renderGuideVisa draws it once the
    Passport Index matrix is in, wrapped and marked data-pp; an empty
    wrapper where it draws none (the matrix has no entry: app.js hides the
    line); None where the line can't be known here (a German or Canadian
    passport whose government's list isn't cached: its link comes from it)."""
    viso = GUIDE_PARENT.get(iso, iso)
    if passport == viso:
        return _wrap(iso, '<span class="visa vfree">🛂 Home</span> '
                     '<span class="guidevisa-txt">Your home country — no visa needed.</span>', pp=passport)
    row = _json("visa-passport.json").get(passport) or {}
    code = row.get(viso) or (row.get(_CTA[iso]) if iso in _CTA else None)
    if not code:
        return _wrap(iso, "", pp=passport)
    code = str(code)
    status, note = ("free", code + " days") if code.isdigit() else (MX_STATUS.get(code, "check"), "")
    label, cls, long_ = VISA_META.get(status) or VISA_META["check"]
    detail = long_ + (" · " + note if note else "")
    link = ""
    if passport in ("DE", "CA"):
        items = adv_items.get(passport)
        if items is None:
            return None
        aviso = GUIDE_PARENT.get(iso) or ADV_PARENT.get(iso) or iso
        it = next((x for x in items if x.get("iso") == aviso and not x.get("via")), None)
        if it and _GOV_LINK.match(str(it.get("link") or "")):
            link = " <a>official details ↗</a>"
    y, _, m = str(_json("visa-passport.json").get("_verified") or "").partition("-")
    checked = (MON_FULL[int(m) - 1] + " " + y if m.isdigit() and 1 <= int(m) <= 12 else y) if y else ""
    as_of = (" Checked %s (Passport Index); verify before booking — rules change." % _e(checked) if checked
             else " Verify before booking (Passport Index) — rules change.")
    inner = ('<span class="visa %s">🛂 %s</span> <span class="guidevisa-txt"><b>Visa · %s passport:</b> %s.%s %s</span>'
             % (cls, _e(label), _e(DEMONYM[passport]), _e(detail), link, as_of))
    return _wrap(iso, inner, pp=passport)


# Before first paint: a reader whose From is saved (or a shared link's ?vo= /
# ?fo=) gets their own passport's stand-in in place of the US one. ES5, like
# index.html's other inline scripts; app.js visaStandIn reads the same
# template when the From changes before the matrix is in (the geo seed).
# A link's From is the passport app.js draws whenever the picker offers it
# (FROMS, ",AE,...,ZA,"), stand-in or not: one without (a German or Canadian
# passport before that government's list is cached) keeps the US line, where
# falling back to the saved From held a Briton's for a German line.
_VISA_PICK = (
    '<script>(function(){try{var t=document.getElementById("guideVisaAlt"),h=document.getElementById("guideVisa");'
    'if(!t||!t.content||!h)return;var q=new URLSearchParams(location.search),v=q.get("vo")||q.get("fo"),'
    'f=function(p){return/^[A-Z]{2}$/.test(p||"")&&t.content.querySelector(\'[data-pp="\'+p+\'"]\');},'
    'o=/^[A-Z]{2}$/.test(v||"")&&"FROMS".indexOf(","+v+",")>=0?v:localStorage.getItem("fx_origin")||"US",'
    'n=o!=="US"&&f(o);if(!n)return;'
    'while(h.firstChild)h.removeChild(h.firstChild);'
    'if(n.firstChild)h.appendChild(n.cloneNode(true));else h.hidden=true;}catch(e){}})();</script>')


def visa_passports(iso, passports, adv_items):
    """The visa line's stand-ins for each of `passports` but the US (the
    From picker's origins, flights.ORIGIN_HUBS), in a <template> after #guideVisa,
    and the script that puts the reader's in place before the first paint.
    The page is served with the US line's (visa()), and a German reader's
    line is a line longer at 390 (its government's "official details" link,
    "(Passport Index)"): it filled in when the matrix landed, ~3 s into a
    slow load, and the advisory and all under it dropped 19px (CLS 0.003 on
    Thailand and Morocco). `adv_items` maps "DE"/"CA" to the cached German
    and Canadian advisory lists (their items), where the line's link comes
    from. "" when there is nothing to serve."""
    alts = [_visa_alt(iso, p, adv_items) for p in sorted(passports) if p != "US" and p in DEMONYM]
    alts = [a for a in alts if a is not None]
    if not alts:
        return ""
    froms = "," + ",".join(sorted(p for p in passports if re.match(r"^[A-Z]{2}$", p))) + ","
    return '<template id="guideVisaAlt">%s</template>%s' % ("".join(alts), _VISA_PICK.replace("FROMS", froms))


MONTHS = MON_FULL
# app.js REGIONS and ISO_REGION: the region named after the chart's heading.
REGIONS = {"AMER": "Americas", "EUR": "Europe", "MENA": "Middle East & N. Africa",
           "ASIA": "Asia", "AFRICA": "Africa (Sub-Saharan)", "OCEANIA": "Oceania"}
_ISO_REGION = {
    "AMER": "US CA MX GT BZ HN NI CR PA CU DO HT JM TT BS BB AW CW CO VE GY SR EC PE BR BO PY CL AR UY",
    "EUR": "GB GB-ENG GB-SCT GB-WLS IM JE GG CH LI NO SJ SE DK GL FO IS CZ PL HU RO BG RS BA MK AL MD UA BY "
           "RU TR AT BE CY EE FI FR DE GR IE IT LV LT LU MT NL PT SK SI ES HR AD MC SM VA ME XK",
    "MENA": "IL PS SA AE QA KW BH OM JO LB SY IQ IR YE EG MA DZ TN LY EH",
    "ASIA": "CN JP KR IN PK BD LK NP AF MM TH VN KH LA MY SG ID PH BN HK MO TW MN KZ UZ TM KG TJ AZ AM GE BT",
    "AFRICA": "ZA NG KE GH ET TZ UG RW BI SD SS ER SO DJ AO MZ ZM BW NA SZ LS MW MG MU GM GN LR CD CV KM MR "
              "SC SN CI ML BF NE BJ TG GW CM TD CF CG GA GQ",
    "OCEANIA": "AU NZ FJ PG SB VU WS TO GU",
}
ISO_REGION = {iso: r for r, isos in _ISO_REGION.items() for iso in isos.split()}
# The guides app.js places by the map's continents instead (regionOf); none
# for Antarctica and the French Southern Lands.
ISO_REGION.update(FK="AMER", PR="AMER", SV="AMER", KP="ASIA", TL="ASIA", NC="OCEANIA", SL="AFRICA", ZW="AFRICA")
# app.js VRBO_REGIONS / VRBO_ALSO / VRBO_NOT (vrbo()).
VRBO_REGIONS = {"AMER", "EUR", "OCEANIA"}
VRBO_ALSO = {"TH", "ID", "ZA", "MA", "AE", "MU", "PH", "LK"}
VRBO_NOT = {"RU", "PG", "SB", "GL", "FK", "CU"}


def _join_and(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def month_span(ms):
    """app.js monthSpan: "Jun–Oct", "Nov–Apr" across New Year, else a list."""
    s = sorted(m for m in ms or [] if 1 <= m <= 12)
    if not s:
        return ""
    if len(s) == 1:
        return MON_ABBR[s[0] - 1]
    contig = lambda a: all(not i or m == a[i - 1] + 1 for i, m in enumerate(a))
    if contig(s):
        return MON_ABBR[s[0] - 1] + "–" + MON_ABBR[s[-1] - 1]
    missing = [m for m in range(1, 13) if m not in set(s)]
    if missing and contig(missing):
        return MON_ABBR[missing[-1] % 12] + "–" + MON_ABBR[(missing[0] + 10) % 12]
    return ", ".join(MON_ABBR[m - 1] for m in s)


def best_split(c, hazards):
    """The best-weather months as (the ones to name, those under one of the
    guide's own warnings, what that warning brings) — app.js bestSplit. The
    phrase is the hazard's "brings" (activities.json;
    scripts/test_activity_hazards.py wants one wherever they meet). Only heat
    ("heat") takes a month off the list: the scores are of day-and-night
    averages, and put Jordan's July among its best over a line that says it is
    too hot to hike Petra. Smog, dust, smoke and midges leave the weather good:
    a caveat, or Ghana would be left with August alone, the north's rains.
    Curated months were picked knowing the season, and their warnings are for
    one part of a big country: never touched. The chart's outlines, the ★s and
    the grades keep all of climate.json's best months."""
    best = [m for m in (c or {}).get("best") or [] if 1 <= m <= 12]
    if not (c or {}).get("curated"):
        for h in hazards or []:
            under = [m for m in best if isinstance(h, dict) and h.get("brings") and m in (h.get("months") or [])]
            if under:
                cool = [m for m in best if m not in under] if h.get("heat") else []
                return cool or best, under, h["brings"]
    return best, [], ""


def best_weather(name, c, hazards):
    """"The best weather in Jordan is in <strong>June and September</strong>.
    July scores well too, but brings peak desert heat.", or "… in
    <strong>December, January and February</strong>, though February also
    brings smoke to the north." — app.js bestWeatherLine, and the served copy's
    sentence (render_guide.render). `name` is escaped already."""
    named, under, brings = best_split(c, hazards)
    months = lambda ms: _e(_join_and(MONTHS[m - 1] for m in ms))
    line = "The best weather in %s is in <strong>%s</strong>" % (name, months(named))
    if not under:
        return line + "."
    s = "s" if len(under) == 1 else ""
    if under[0] not in named:
        return "%s. %s score%s well too, but bring%s %s." % (line, months(under), s, s, _e(brings))
    who = months(under) if len(under) < len(named) else "that month" if s else "those months"
    return "%s, though %s also bring%s %s." % (line, who, s, _e(brings))


def chart(iso, name_in_text, hazards):
    """The weather chart's frame as renderCountryClimate draws it — heading
    and °C/°F toggle, the best-months sentence, a line per month hazard and
    the 150px bars — or "" without climate data. `name_in_text` is "the
    Bahamas"-style, `hazards` the country's activities.json hazards."""
    c = _json("climate.json").get(iso)
    if not isinstance(c, dict) or not c.get("scores"):
        return ""
    best = _join_and(MONTHS[m - 1] for m in c.get("best") or [] if 1 <= m <= 12)
    name = _e(name_in_text)
    if not best:
        line = "📅 Curated best months:" if c.get("curated") else "📅 Best weather:"
    elif c.get("curated"):
        line = ("📅 The best months to visit %s are <strong>%s</strong> — judged on weather and seasonality."
                % (name, _e(best)))
    else:
        line = "📅 " + best_weather(name, c, hazards)
    temps = any(t is not None for t in c.get("temps") or [])
    rg = REGIONS.get(ISO_REGION.get(iso))
    head = ('<div class="besthead"><div class="gh2"><span>🌤️</span> Best time to visit %s%s%s</div>%s</div>'
            % (name, ' <span class="muted">· %s</span>' % _e(rg) if rg else "",
               '<span class="legendinfo">ⓘ</span>' if temps else "",
               '<div class="tempunit"><button type="button" tabindex="-1">°C</button>'
               '<button type="button" tabindex="-1">°F</button></div>' if temps else ""))
    lines = "".join('<div class="hazardline">⚠️ <b>%s:</b> %s</div>' % (_e(month_span(h.get("months"))), _e(h.get("note")))
                    for h in hazards or [] if isinstance(h, dict))
    return _wrap(iso, head + '<div class="monthslabel">%s</div>' % line + lines + '<div class="bars"></div>')


def insurance(iso):
    """The insurance line as fillGuideInsurance draws it. Its note's bottom
    margin runs out of the block (into the stays + insurance box, .staycol,
    which from 900px heads the right-hand column), which a held height
    can't stand in for: 12px short at 1280."""
    return _wrap(iso, '<div class="staybtns"><a class="staybtn">🛡️ Travel insurance (EKTA) <span class="ext">↗</span></a></div>'
                 '<p class="affnote">Some links in this section are affiliate links — we may earn a commission, '
                 'at no extra cost to you.</p>')


def ai(iso, name):
    """The trip and AI buttons as renderGuideAI draws them for a country not
    on the reader's trip, after "Things to do in X" (index.html .actwrap):
    below 900px one row or two by the length of the name (45px or 100 on a
    phone — Italy one, Thailand two); from 900px at the right end of that
    block's heading line, each at most 30% of it, a long name wrapping
    inside its button (styles.css .actwrap)."""
    return _wrap(iso, '<button type="button" class="tripbtn" tabindex="-1">🧳 Add %s to my trip</button>'
                 '<button type="button" class="aibtn" tabindex="-1">✨ Plan %s with AI →</button>' % (_e(name), _e(name)))


# app.js PROFILE_EMOJI and ACT_EMOJI (activityEmoji): a profile chip's emoji,
# and the first keyword match of an activity's label (lower case) or 📍. JS
# regexes, \b and \s as JS reads them (ASCII).
PROFILE_EMOJI = {
    "Nature": "🌿", "Culture": "🏛️", "Beach & islands": "🏖️", "Adventure": "🥾",
    "City": "🏙️", "Food": "🍴", "Shopping": "🛍️",
}
ACT_EMOJI = [(re.compile(rx, re.ASCII), em) for rx, em in (
    (r"aurora|northern lights|white nights", "🌌"), (r"whale|dolphin", "🐋"),
    (r"cherry blossom|sakura|blossom", "🌸"), (r"autumn leaves|foliage|fall colou?r|autumn colou?r", "🍁"),
    (r"migration", "🦓"), (r"garden|tulip|flower|keukenhof", "🌷"),
    (r"railway|train|trans-?siberian|metro|tram", "🚆"), (r"\bice\b|frozen|glacier", "🧊"),
    (r"opera|ballet|theat", "🎭"), (r"hermitage|museum|galler|\bart\b", "🖼️"), (r"red square", "🏛️"),
    (r"cheese", "🧀"), (r"rice terrace|paddy", "🌾"), (r"tulip", "🌷"), (r"beer|oktoberfest|brewery|pub", "🍺"),
    (r"flamenco|tango|salsa|dance", "💃"), (r"tapas|hawker|food|cuisine|street\s?food|culinary|dining", "🍜"),
    (r"architecture|skyline|gardens?", "🏛️"), (r"reef|snorkel|manta|coral|marine|lagoon|\bray", "🐠"),
    (r"turtle", "🐢"), (r"penguin", "🐧"), (r"bird|flamingo", "🦤"), (r"outback|savanna", "🐪"),
    (r"resort", "🏝️"), (r"cathedral|basilica", "⛪"), (r"canal", "🛶"), (r"lighthouse", "🗼"),
    (r"petra|nabataean|pyramid|ruins|ancient|archaeolog", "🏺"), (r"dead sea|salt flat|salar|uyuni", "🧂"),
    (r"crater|caldera", "🌋"), (r"canyon|gorge", "🏜️"), (r"baobab", "🌳"),
    (r"gorilla|chimp|lemur|monkey", "🐒"), (r"moai|easter island|statue", "🗿"),
    (r"gobi|kalahari|atacama|sahara|desert|dune", "🏜️"), (r"whale shark|diving|scuba|snorkel", "🤿"),
    (r"festival|naadam|carnival", "🎉"), (r"geothermal|hot spring|onsen|thermal|spa", "♨️"),
    (r"zip-?lin|bungee|adventure sport", "🪂"), (r"fjord", "🏔️"), (r"wine|vineyard|port wine", "🍷"),
    (r"div(e|ing)|snorkel|scuba", "🤿"), (r"surf", "🏄"), (r"ski|snowboard|\bsnow\b", "🎿"), (r"balloon", "🎈"),
    (r"shrine|pagoda", "⛩️"), (r"temple", "🛕"), (r"mosque", "🕌"),
    (r"church|cathedral|basilica|monaster", "⛪"), (r"ruins|ancient|archaeolog", "🏺"),
    (r"castle|palace|kremlin|\bfort\b|citadel", "🏰"), (r"safari|wildlife|gorilla|big five|game drive", "🦁"),
    (r"hik|trek|trail", "🥾"), (r"volcano", "🌋"), (r"mountain|peak|everest|kilimanjaro|alps|valley", "⛰️"),
    (r"desert|dune|sahara", "🏜️"), (r"waterfall|falls", "💦"), (r"lake", "🏞️"),
    (r"cruise|boat|sail|kayak|raft|river", "⛵"), (r"rainforest|jungle|forest", "🌴"), (r"wine|vineyard", "🍷"),
    (r"coffee|\btea\b", "☕"), (r"food|cuisine|cooking|culinary|dining|street\s?food", "🍜"),
    (r"market|bazaar|souk", "🛍️"), (r"museum|galler|\bart\b", "🖼️"),
    (r"festival|carnival|songkran|christmas", "🎉"), (r"nightlife|\bbar\b|\bclub\b|party", "🍸"),
    (r"spa|onsen|hot spring|thermal|wellness", "♨️"), (r"beach|coast|island", "🏖️"), (r"village", "🏘️"),
    (r"cit(y|ies)|town|skyline|metropolis", "🏙️"), (r"square|plaza|registan", "🏛️"), (r"steppe|nomad", "🐪"),
    (r"space|cosmodrome|baikonur", "🚀"), (r"histor|heritage", "🏛️"), (r"road trip|\broad\b", "🚗"),
    (r"bike|cycl", "🚲"),
)]


def activity_emoji(text):
    t = str(text or "").lower()
    return next((em for rx, em in ACT_EMOJI if rx.search(t)), "📍")


# The guides with a GetYourGuide country page: app.js GYG_LOC's countries
# (scripts/test_gyg_link.py keeps the two in step). Elsewhere the tours block
# has Viator's button alone.
GYG_ANY = frozenset((
    "AE AL AM AO AR AT AU AW AZ BA BB BE BG BH BI BJ BN BO BR BS BT BW BZ CA CD CG CH CI CL CM CN "
    "CO CR CV CW CY CZ DE DJ DK DO DZ EC EE EG ER ES ET FI FJ FK FO FR GB GB-ENG GB-SCT GB-WLS GE "
    "GG GH GL GM GR GT GW GY HK HN HR HU ID IE IL IM IN IQ IS IT JM JO JP KE KG KH KP KR KW KZ LA "
    "LB LK LR LS LT LU LV LY MA MD ME MG MK ML MM MN MR MU MW MX MY MZ NA NC NG NI NL NO NP NZ OM "
    "PA PE PG PH PK PL PR PS PT PY QA RO RS RU RW SA SB SD SE SG SI SK SL SN SO SR SS SV SZ TD TG "
    "TH TJ TL TM TN TR TT TW TZ UG US UY UZ VE VN VU XK YE ZA ZM ZW").split())


def acts(iso, name_in_text, no_bookings=False):
    """"Things to do in X" as renderActivity draws it, right under the photos:
    the heading, the one-line summary, the profile chips, "🎒 Top things to
    do" and its rows (emoji, label, the avoid-zone ⓘ's room where Canada's
    table marks the place, the one-line insight, and the photo's slot, which
    styles.css sizes like the photo, so the row is as tall with it as
    without), then the tours button unless no_bookings (the stays' rule:
    server.py serves neither under a government's "do not travel"); all but
    the heading in .actbody (from 900px the heading shares its line with the
    trip and AI buttons, index.html .actwrap). In
    app.js's markup with app.js's escaping, less what can't change its size:
    the links' targets and titles, the photo subjects, the ⓘ's words (its
    room only: avoid_marks' stale form). Divs for its h2 and h3 (.gh2,
    .acth3 lay them out the same): no heading in the served outline for a
    block that isn't drawn yet. `name_in_text` is "the Bahamas"-style."""
    a = _json("activities.json").get(iso)
    esc = avoid_marks.esc
    name = esc(name_in_text)
    head = '<div class="besthead"><div class="gh2">Things to do in ' + name + '</div></div>'
    if not isinstance(a, dict):
        return _wrap(iso, head + '<div class="actbody"><p class="hint">No curated activity profile yet.</p></div>')
    marks = (avoid_marks.load().get("countries") or {}).get(iso) or []

    def mark(label):
        return ('<span class="muted zonemark stale" aria-hidden="true">&nbsp;ⓘ</span>'
                if any(e.get("s") == "activity" and e.get("i") == label for e in marks) else "")

    rows = ""
    for x in a.get("activities") or []:
        label = (x if isinstance(x, str) else (x or {}).get("t")) or ""
        desc = x.get("d") if isinstance(x, dict) and x.get("d") else ""
        rows += ('<li><span class="actemoji">' + activity_emoji(label) + '</span><span class="actmain">'
                 '<span class="actlabel">' + esc(label) + mark(label) + '</span>'
                 + ('<span class="actdesc">' + esc(desc) + '</span>' if desc else "")
                 + '</span><span class="actthumbslot"></span></li>')
    summary = (a.get("summary") or "").strip()
    chips = "".join('<span class="chip2">' + (PROFILE_EMOJI[p] + " " if p in PROFILE_EMOJI else "") + esc(p) + '</span>'
                    for p in a.get("profile") or [])
    # The lead-in and its buttons, Viator then GetYourGuide where it has a page
    # for the country (renderActivity's tourBtn, less the links' targets,
    # titles and accessible names).
    gyg = iso in GYG_ANY
    tours = "" if no_bookings else (
        '<div class="guidetours"><div class="tourrow"><span class="tourlead">🎟️ Book tours &amp; activities in '
        + name + '</span><span class="tourbtns"><a class="tourbtn">Viator <span class="ext">↗</span></a>'
        + ('<a class="tourbtn">GetYourGuide <span class="ext">↗</span></a>' if gyg else '') + '</span></div>'
        '<p class="affnote">Affiliate link' + ('s' if gyg else '') + ' — we may earn a commission, at no extra cost to you.</p></div>')
    return _wrap(iso, head + '<div class="actbody">'
                 + ('<p class="actsummary muted">' + esc(summary) + '</p>' if summary else "")
                 + '<div class="chips">' + chips + '</div>'
                 + '<div class="acth3">🎒 Top things to do</div><ul class="actlist">' + rows + '</ul>' + tours + '</div>')


def season(iso, month, today=None):
    """"What's in season" as renderGuideSeason draws it for the travel month
    `month` (1-12), after the month table, on a phone and from 900px, where
    it ends the left column (round 26; round 15: it was the second half of
    "Things to do in X", and it is about timing):
    the heading ("now" for this month, else the month's name) and a row per
    seasonal item — emoji, words, the avoid-zone ⓘ's room where Canada's
    table marks the place, its months, the "in season" / "not in <month>"
    tag and the one-line note. "" without a seasonal list (app.js leaves the
    block empty). server.py writes the month a first visit's page plans for
    (guide_lines.guide_month); a reader's other month changes only the tags'
    words, which keep one width (styles.css), so the block is as tall for
    any month. A div for its h3, as acts() has."""
    a = _json("activities.json").get(iso)
    rows = (a.get("seasonal") or []) if isinstance(a, dict) else []
    if not rows:
        return ""
    today = today or datetime.date.today()
    esc = avoid_marks.esc
    marks = (avoid_marks.load().get("countries") or {}).get(iso) or []
    out = ""
    for s in rows:
        what, months = s.get("what") or "", s.get("months") or []
        zm = ('<span class="muted zonemark stale" aria-hidden="true">&nbsp;ⓘ</span>'
              if any(e.get("s") == "seasonal" and e.get("i") == what for e in marks) else "")
        on = month in months
        out += ('<div class="seasrow"><span class="what"><span class="actemoji">' + activity_emoji(what) + '</span>'
                + ('<span>' + esc(what) + zm + '</span>' if zm else esc(what)) + '</span>'
                + '<span class="months">' + ", ".join(MON_ABBR[x - 1] for x in months) + '</span>'
                + '<span class="%s">%s</span>' % (("inseason", "in season") if on else ("offseason", "not in " + MON_ABBR[month - 1]))
                + ('<span class="seasdesc">' + esc(s["d"]) + '</span>' if s.get("d") else "") + '</div>')
    head = "🗓️ What's in season now" if month == today.month else "🗓️ What's in season in " + MON_FULL[month - 1]
    return _wrap(iso, '<div class="acth3">' + head + '</div>' + out)
