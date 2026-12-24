"""Canada's regional advisories as fxtracker/watchouts.py reads them, offline,
from the trimmed feed copies in scripts/fixtures/gac (2026-10-14, checked
against travel.gc.ca that day; see its README).

  blocks     every regional block kept (Israel's Lebanon and Gaza lines,
             Thailand's and Cambodia's shared border, Indonesian Papua), the
             country-wide one left out however its heading spells the name
             (counted by hand per fixture); notices with no call and no
             area (the Ebola border measures) left out, and only those
  line       the area as Canada's first sentence names it, the listed places
             with their sub-lists folded in, the exceptions named (the
             second-sentence ones Kenya, Uganda, Mozambique, Azerbaijan,
             Tanzania and India carry), what a block includes (Benin's
             parks, never cut); a qualifier is never an exception; several
             exceptions under words that say they are exceptions (Egypt),
             each of Canada's sentences its own (Tanzania); every place
             named before any detail (Honduras, Pakistan, Mexico, Colombia,
             Peru's VRAEM, Karachi), at its shortest honest form ("parts of
             Cortés", "parts of Amazonas", "(parts excepted)"), past the cap
             only for that — a whole's regions among them (Mauritania) —
             then for a group's places, never other detail (Colombia's
             Chocó towns); Benin's four bands and parks at the ceiling;
             more room never names fewer places; every
             excepted place flagged or none (Colombia); "and N more"
             counting places, not headings (Guatemala); "the city of" kept
             in an exception; a stricter exception's call never dropped
             (Pakistan's Chitral), nor a bare exception after one; a
             repeated "the province of" said once among places only; no
             line past the ceiling; no stars; Canada's "we advise" said
             "Canada advises"; nothing straight after an aside
             (Azerbaijan's "which is closed"); Tunisia's Mghila as before
  full       the block uncut, in Canada's words, for the guide's AI prompt,
             with Canada's sentence on its exceptions (Colombia's "do so by
             air"), which follows every form naming one that lets a part
             off, straight after it, and none flagging them or naming only a
             stricter one; it never costs a line a place (Colombia without
             its first six places) or a brief its stricter exception; the
             feed's other dropped sentences are background
  brief      the trip prompt's form: short lines whole, a named heading (or
             Canada's own fuller words for it: "and surroundings") with what
             it includes, its qualifier kept and the block's tag on the
             heading (Egypt's northern Sinai "east of the Suez Canal") — or,
             where that fits, its exceptions as the line says them (the Al
             Qantra Shark – Ras Sedr road) — past BRIEF_CAP if need be
             (Togo's Dapaong) for a long one, up to ten names for a list —
             under a named heading too (Peru's VRAEM, Benin's bands and
             parks) — or every one where they all fit at their shortest,
             then what the block includes, then the places below them where
             they fit (Ecuador's 14 Guayaquil neighbourhoods, Honduras's
             Cortés), a stricter exception as the line says it (a sentence
             of its own after a cut list), and a place's exceptions as the
             line says them in place of its star where they fit (Georgia's
             Highway E60, Pakistan's Khyber Pakhtunkhwa); a stricter
             exception is never "parts excepted" and never left out
             (Tanzania's 10 km band), a place's never bare or starred; a
             place whose list names parts of it never bare
  lead call  Canada's words where its first sentence states the call on the
             exceptions once for them all (Colombia's border areas' "with
             exclusions where you should avoid non-essential travel") lead
             every form that names one, behind Canada's words for the area
             ("the following departments and border areas") before a list,
             right before the exception with no list, never before what a
             block includes: full always, the brief within BRIEF_NAMES, each
             named in Canada's order while it fits and starred where it
             doesn't; none for a form that only flags them; a list where
             only some places carry a call takes them for the rest; an
             exception stricter only by them said after them on every path;
             a short block keeps the line's form, and the block's star is
             never on the last place
  latent     shapes the feed lacks today: an exclusion inside an exception,
             a paragraph after an unclosed list, a call-less block that
             names a call further on, a heading over places two levels down,
             a call spelled with a non-breaking hyphen or space or "non
             essential", a stricter exception or an include on the
             over-ceiling paths
  text       Canada's whole block for the tip, without "Useful links"
  API        backward-compatible keys (iso, source, link, watchouts,
             regional[].t/.lead/.regions) beside the new ones
  stand-in   guide_sizers.py draws the same words as app.js's
             watchoutsBlockHTML, which reads line and puts text in its ⓘ
  caching    an answer is kept, an old one served at once with its day, a
             country the feed lacks is an empty answer

    /usr/bin/python3 scripts/test_watchouts.py
"""
import io
import json
import os
import re
import subprocess
import sys
import time
from contextlib import redirect_stderr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fxtracker import canada, guide_sizers, watchouts as W  # noqa: E402

FIX = os.path.join(ROOT, "scripts", "fixtures", "gac")
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []


def feed(iso):
    with open(os.path.join(FIX, iso + ".json"), encoding="utf-8") as f:
        return json.load(f)


ALL = sorted(f[:-5] for f in os.listdir(FIX) if f.endswith(".json"))
OUT = {iso: W.from_feed(iso, feed(iso)) for iso in ALL}


def block(iso, heading_part):
    for r in OUT[iso]["regional"]:
        if heading_part.lower() in r["t"].lower():
            return r
    return {"t": "", "call": "", "line": "", "brief": "", "text": "", "items": [], "excepts": [], "includes": [], "lead": "", "regions": []}


def line(iso, heading_part):
    r = block(iso, heading_part)
    return (r["call"] + ": " + r["line"]) if r["line"] else ""


# --- every block kept ------------------------------------------------------------
# Counted by hand from each fixture's h3s (2026-10-14): all of them but the
# country's own level — which Israel and Palestine's page doesn't have — so
# a fault in the parser's country-wide test can't hide here behind the same
# test re-implemented.
BLOCKS = {"az": 2, "bj": 3, "br": 2, "bs": 0, "cd": 0, "ci": 2, "co": 3, "dz": 2, "ec": 4, "eg": 3, "et": 4, "ge": 2,
          "gt": 1, "hn": 1, "id": 1, "il": 6, "in": 3, "jo": 2, "jp": 0, "ke": 4, "kh": 1, "la": 2, "ma": 3, "mr": 1,
          "mx": 2, "mz": 4, "ng": 2, "pa": 4, "pe": 4, "ph": 2, "pk": 2, "ss": 0, "tg": 2, "th": 2, "tn": 2, "tz": 2,
          "ug": 1, "xk": 1}
missing = [(iso, BLOCKS.get(iso), len(OUT[iso]["regional"])) for iso in ALL if BLOCKS.get(iso) != len(OUT[iso]["regional"])]
order = [iso for iso in ALL if [r["t"] for r in OUT[iso]["regional"]] != [
    h[:120] for h in [re.sub(r"\s+", " ", W._txt(x)) for x in re.findall(r"<h3[^>]*>(.*?)</h3>", feed(iso)["data"]["eng"]["advisories"], re.S)]
    if h[:120] in [r["t"] for r in OUT[iso]["regional"]]]]
results.append(ok(not missing and not order, "every regional block kept, in Canada's order, on all %d fixtures (counts off: %s; order off: %s)" % (len(ALL), missing, order)))
il = [r["t"] for r in OUT["il"]["regional"]]
results.append(ok(len(il) == 6 and any("Lebanon" in t for t in il) and any("Gaza" in t for t in il),
                  "Israel keeps all six blocks, the Lebanon and Gaza borders among them (the old cap of 4 dropped both) (got %s)" % il))
results.append(ok(line("il", "Border with Lebanon") == "Avoid all travel: the area within 5 kilometres of the border with Lebanon"
                  and line("il", "Gaza Strip") == "Avoid all travel: the area within 10km of the border with the Gaza Strip",
                  "Israel's Lebanon and Gaza lines say Canada's bands (got %r / %r)" % (line("il", "Lebanon"), line("il", "Gaza Strip"))))
pal = line("il", "PALESTINE")
results.append(ok(pal == "Avoid all travel: Palestine. This advisory excludes the following roads, where you should avoid non-essential travel: "
                         "Highway 1; Route 90, from the intersection with Highway 1 to King Hussein Bridge (Allenby), near Jericho",
                  "Palestine: the area, then the two roads in Canada's own sentence of exceptions with their own call (got %r)" % pal))
results.append(ok(line("th", "Thailand-Cambodia") == "Avoid all travel: the area within 50 kilometres of the Thailand-Cambodia border",
                  "Thailand's Cambodia border line is kept (its heading starts with the country's name; a prefix test hid it) (got %r)" % line("th", "Thailand-Cambodia")))
results.append(ok(line("th", "Southern provinces") == "Avoid all travel: Narathiwat; Pattani; Yala; southern Songkhla province (Hat Yai city; east of Highways 408 and 4113, including Sakom)",
                  "Thailand's south: southern Songkhla's sibling list (Hat Yai) folded under it (got %r)" % line("th", "Southern provinces")))
results.append(ok(block("kh", "Cambodia-Thailand")["line"] and block("id", "Indonesian Papua")["line"].startswith("all the provinces of Indonesian Papua, except"),
                  "Cambodia's Thai border and Indonesian Papua are kept too, Papua with its Raja Ampat and Sorong exception"))
results.append(ok(not OUT["bs"]["regional"] and not OUT["ci"]["regional"][0]["t"].startswith("Côte"),
                  "the country-wide block is left out where its heading spells the name otherwise (The Bahamas on 'Bahamas', Côte d’Ivoire)"))
# Canada's Ebola border measures (no call, no area: its re-entry rules for
# Canadians) read as a 📍 place line. Every block the parser leaves out of
# the fixtures, besides the country-wide one, must be exactly those three.
H3 = re.compile(r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|$)", re.S)
gone = []
for iso in ALL:
    eng = feed(iso)["data"]["eng"]
    kept = [r["t"] for r in OUT[iso]["regional"]]
    for m in H3.finditer(eng.get("advisories") or ""):
        t = re.sub(r"\s+", " ", W._txt(m.group(1)))
        if t[:120] not in kept and not W._country_wide(t.split(" - ")[0], (eng.get("name") or "").strip()):
            B = W._analyze(t, m.group(2))
            gone.append((iso, t[:60], B["notice"] and not B["L"] and W._rank(B["call"]) < 0))
results.append(ok(sorted(g[:2] for g in gone) == [
    ("cd", "Canadian border measures related to Ebola for travellers fro"), ("ss", "Canadian border measures related to Ebola for travellers fro"),
    ("ug", "Canadian border measures related to Ebola for travellers fro")] and all(g[2] for g in gone),
                  "only the Ebola border-measure notices (no call, no area) are left out — the Congo's, South Sudan's, Uganda's (got %s)" % gone))
results.append(ok([r["t"] for r in OUT["ug"]["regional"]] == ["Border with South Sudan - Avoid all travel"],
                  "Uganda keeps its South Sudan border block; only its notice goes"))
kept_later = W.regional_blocks("<h3>Northern zone</h3><p>The situation is volatile.</p><p>Avoid all travel to the northern zone.</p>"
                               "<h3>Health measures for travellers</h3><p>Until 2027, travellers must quarantine.</p>", "Nowhere")
results.append(ok([r["t"] for r in kept_later] == ["Northern zone"],
                  "a block with no call in its heading or first sentence is kept when its text names one further on; one naming none goes (got %s)"
                  % [r["t"] for r in kept_later]))

# --- exceptions and inclusions from later sentences --------------------------------
SECOND = [
    ("ke", "Border with Somalia", "Mandera, Wajir, Garissa and Lamu counties bordering Somalia, except Lamu Island and Manda Island"),
    ("ug", "Border with South Sudan", "areas within 50 km of the border with South Sudan, except visits to national parks when accompanied by a reputable guide"),
    ("mz", "Cabo Delgado", "Cabo Delgado Province, except Pemba City to which you should avoid non-essential travel"),
    ("az", "Border with Armenia", "which is closed. This advisory excludes the border between Armenia and the Azerbaijani Autonomous Republic of Nakhchivan, "
                              "where you should exercise a high degree of caution"),
    ("bj", "Border areas with Burkina Faso", "This advisory includes the W National Park and the Pendjari National Park"),
    ("tz", "Portion of Mtwara", "This advisory excludes the areas within 10 km from the border with Mozambique, where you should avoid all travel. "
                             "This advisory also excludes Mtwara City"),
    ("in", "Jammu and Kashmir", "the Union Territory of Jammu and Kashmir, except travelling to or within the Union Territory of Ladakh"),
    ("jo", "Borders with Iraq and Syria", "within 5 km of the borders with Iraq and Syria, except the tourist site Umm Qais"),
    ("tg", "Border with Burkina Faso", "including the city and area north of Dapaong, travel along the N28 and N16 highways, as well as the cities of Cinkassé"),
    ("eg", "Northern Sinai", "except the Al Qantra Shark – Ras Sedr road"),
]
for iso, h, want in SECOND:
    got = block(iso, h)["line"]
    results.append(ok(want in got, "%s %s: %r in the line (got %r)" % (iso.upper(), h, want, got)))
results.append(ok("within 10 km from the border with Mozambique, where you should avoid all travel" in block("tz", "Portion of Mtwara")["line"]
                  and "where you should avoid all travel" in W._shorten("x where you should avoid all travel", {"rank": 2, "floor": 1}),
                  "Tanzania's line: a stricter exception keeps its own call ('where you should avoid all travel'), which shortening never drops"))
tzf = block("tz", "Portion of Mtwara")["full"]
results.append(ok(tzf.endswith(", where you should avoid all travel. This advisory also excludes Mtwara City where you should exercise a high degree of caution"),
                  "Tanzania's full: Canada's two sentences, each with its own call — the city never in the avoid-all band's list (got %r)" % tzf))
# A stricter exception is no relief: no "(parts excepted)" or star for it in a
# brief (Ecuador's, Tunisia's), and each one has a stricter block of its own
# in the same country, which the trip prompt lists first.
stricter = []
for iso in ALL:
    for r in OUT[iso]["regional"]:
        for x in r["excepts"]:
            m = W._WHERE.search(x)
            if m and W._rank(m.group(1)) > W._rank(r["call"]):
                stricter.append((iso, r, W._rank(m.group(1))))
results.append(ok(len(stricter) >= 3 and all(any(W._rank(o["call"]) >= rk for o in OUT[iso]["regional"] if o is not r) for iso, r, rk in stricter),
                  "every stricter exception (%s) has a block of that call of its own" % sorted({i for i, _, _ in stricter})))
ecb = block("ec", "Esmeraldas province")["brief"]
results.append(ok(ecb.startswith("the province of Esmeraldas; in El Oro (Machala, Huaquillas); in Guayas (Durán; Milagro;") and "*" not in ecb
                  and "excepted" not in ecb and block("tn", "non-essential")["brief"] == block("tn", "non-essential")["line"]
                  == "the Delegation of Remada; Mount Orbata — except areas less than 20 km from the Algerian border and 30 km from the "
                     "Libyan border where you should avoid all travel"
                  and block("tz", "Portion of Mtwara")["brief"].endswith("where you should avoid all travel. This advisory also excludes Mtwara City"),
                  "brief: a stricter exception doesn't read as parts let off (Ecuador, Tunisia) — it is said as the line says it; "
                  "Tanzania's Mtwara City named after its band (got %r / %r)" % (ecb, block("tn", "non-essential")["brief"])))

# --- nested lists ------------------------------------------------------------------
NESTED = [
    ("mx", "Regional Advisory", "Chiapas (except the city and ruins of Palenque (and highway 186 leading there); the city of Tuxtla Gutiérrez (and its "
                                "airport and the main road leading there); the city of San Cristobal de las Casas (and toll highway 190D between this "
                                "city and Tuxtla Gutiérrez))"),
    ("gt", "Regional advisories", "Within Guatemala City: Zone 1, Zone 3, Zones 5–7, Zone 18, Zone 21. Municipalities: in Guatemala Department (San Pedro Ayampuc"),
    ("hn", "Regional advisory", "within 20 km of the border with Guatemala (except Copán Ruinas"),
    ("hn", "Regional advisory", "within 20 km of the border with El Salvador (except CA-1 Highway"),
    ("hn", "Regional advisory", "in the departments of: Choluteca: the city of Choluteca; Colón (except the city of Trujillo); Cortés (the eastern"),
    ("co", "Border areas", "Chocó (except the towns of Bahía Solano, Capurganá, Nuquí)"),
    ("ec", "Esmeraldas province", "in the province of El Oro (Machala, Huaquillas); in the province of Guayas (Durán"),
    ("mr", "Northern and eastern", "especially all of the following regions (Tiris Zemmour, Hodh El Gharbi, Hodh Ech Chargui)"),
    ("pe", "VRAEM", "in the Department of Apurímac (Province of Abancay, Province of Andahuaylas, Province of Chincheros)"),
    ("et", "Central regions", "zones in the Oromia region (North Shewa"),
    ("tn", "Avoid all travel", "following tourist towns, where you should exercise a high degree of caution: Aïn Draham, Chebika, Mides, Tabarka, Tamerza"),
    ("pk", "Regional advisory", "the province of Khyber Pakhtunkhwa (except Haripur and Abbottabad districts"),
    ("ph", "Central and Eastern", "Davao del Sur (except Davao City)"),
    ("ph", "Central and Eastern", "Surigao del Norte (except Siargao Island)"),
    ("br", "Border areas", "within 20 km of the border with Bolivia (except Pantanal National Park), Colombia, French Guiana, Guyana, Paraguay, Peru, Suriname; within 50 km of the border with Venezuela"),
    ("dz", "Border areas", "Tunisia (except travel by land to/from Tunisia via the N44 highway and the Oum Tboul border crossing"),
    ("ge", "occupied regions", "(except Highway E60)"),
    ("la", "Bokeo", "(except Bokeo International Airport and Road 3 leading there)"),
    ("xk", "Northern Kosovo", "the northern part of Kosovo, particularly in the municipalities of Leposavić, North Mitrovica, Zubin Potok, Zvečan"),
    ("pa", "High-crime", "District of San Miguelito, especially the following areas (Amelia Denis de Icaza"),
]
# The sub-lists folded in, as the uncut form (full) says them, in Canada's
# words — asides and calls kept: a line short of room says a place at its
# shortest (Chocó "(parts excepted)").
for iso, h, want in NESTED:
    got = block(iso, h)["full"]
    results.append(ok(want in got, "%s %s: %r (got %r)" % (iso.upper(), h, want, got)))
mx = block("mx", "Regional Advisory")["items"]
co = block("co", "Border areas")["items"]
results.append(ok(len(mx) == 14 and len(mx[0].get("items", [])) == 3 and len(mx[5].get("items", [])) == 2
                  and len([x for x in co if x["t"].startswith("Chocó")][0].get("items", [])) == 3,
                  "items: Mexico's 14 states, Chiapas's 3 exclusions in its <li>, Jalisco's 2 and Chocó's 3 in a sibling <ul> after theirs"))
ka, kaf = block("pk", "Karachi")["line"], block("pk", "Karachi")["full"]
results.append(ok(ka == "the city of Karachi, except the following areas: parts of District of Karachi (formerly Karachi South); "
                        "DHA Phase 7 Extension in the District of Korangi; Lalazar, Naval Officers Residential Estate 1 and Port Tower Complex "
                        "in the District of Keamari; and 1 more",
                  "Karachi: three of its four exceptions named, not the first one's own list — that one, which carries an exclusion of its own, "
                  "as 'parts of' it (said whole without the exclusion it would except more than Canada); Canada's 'the following areas:' "
                  "says where the exceptions end (got %r)" % ka))
results.append(ok("District of Karachi (formerly Karachi South) (including Clifton area; Defence Housing Authorities (DHA) Phases 1, 2, 4, 5, 6, 7 and 8 "
                  "(except the areas northwest of Muhammad Ali Jinnah Road" in kaf and kaf.endswith("Jinnah International Airport and Shahrah-e-Faisal Road "
                  "between the airport and the city, in the District of Gulshan"),
                  "Karachi's full: every exception, the first with its exclusion whole, '(formerly Karachi South)' and '(DHA)' kept (got %r)" % kaf))
pkl, pkf = block("pk", "Regional advisory")["line"], block("pk", "Regional advisory")["full"]
results.append(ok("Chitral district where you should avoid non-essential travel" in pkf
                  and ("Chitral" not in pkl or "Chitral district where you should avoid non-essential travel" in pkl),
                  "Pakistan: Chitral's own call (stricter than the country's) is never dropped — the line names Chitral with it or not at all (got %r)" % pkl))

# --- "and N more" -------------------------------------------------------------------
def top_split(s, sep):
    out, depth, cur = [], 0, ""
    i = 0
    while i < len(s):
        c = s[i]
        depth += (c == "(") - (c == ")")
        if depth == 0 and s.startswith(sep, i):
            out.append(cur)
            cur, i = "", i + len(sep)
            continue
        cur += c
        i += 1
    return out + [cur]


def analyzed(iso, r):
    """The parser's reading of one served block (its _analyze)."""
    return W._analyze(r["t"], next(m.group(2) for m in H3.finditer(feed(iso)["data"]["eng"]["advisories"])
                                    if re.sub(r"\s+", " ", W._txt(m.group(1)))[:120] == r["t"]))


def places(items):
    """How many places a list is to "and N more" (W._count)."""
    return sum(W._count(it) for it in items)


# "and N more" counts the places it hides, a heading over places counting
# its places: Guatemala's "Municipalities: … (San Pedro Ayampuc, and 1
# more); and 1 more" hid Escuintla Department's three as one, its border
# crossings' "and 7 more" nine crossings.
counts = []
for iso in ALL:
    for r in OUT[iso]["regional"]:
        m = re.search(r"(?:^|[;,] )and (\d+) more$", r["line"])
        if not m or ". " in r["line"] or " — " in r["line"] or ", except " in r["line"] or not r["items"]:
            continue
        body = r["line"][:m.start()]
        body = body.split(": ", 1)[1] if ": " in body and not body.split(": ", 1)[0].count("(") else body
        sep = "; " if "; " in r["line"] else ", "
        shown = len(top_split(body, sep))
        its = [it for g in analyzed(iso, r)["groups"] for it in g["items"]]
        counts.append((iso, r["t"][:30], places(its[:shown]), int(m.group(1)), places(its)))
bad = [c for c in counts if c[2] + c[3] != c[4]]
results.append(ok(counts and not bad, "'and N more': places shown + N = Canada's places, on every cut single-list line (%d lines; wrong: %s)" % (len(counts), bad)))
# Lines that hid most of their places behind "and N more" while their room
# went to the first ones' detail (Mexico's 9 of 14 states, Colombia's 14 of
# 16, Peru's VRAEM three of five departments) name every one now.
WANT_ALL = {("mx", "Regional Advisory"): 14, ("co", "Regional advisory"): 16, ("pe", "VRAEM"): 5}
for (iso, h), n in WANT_ALL.items():
    got = block(iso, h)["line"]
    body = got.split(": ", 1)[1] if iso == "pe" else got
    results.append(ok(not re.search(r"and \d+ more$", got) and len(top_split(body, "; ")) == n == len(block(iso, h)["items"])
                      and len(got) <= W.LINE_MAX,
                      "%s %s: all %d places named (got %d: %r)" % (iso.upper(), h, n, len(got), got)))
results.append(ok(places([it for g in analyzed("co", block("co", "Regional advisory"))["groups"] for it in g["items"]]) == 18,
                  "Colombia: its 16 items are 18 places to 'and N more' — 'the following towns in Chocó' is three"))
# Several lists: each keeps its own words and its own count (Guatemala's
# border crossings once read as "and 8 more" municipalities).
multi = []
for iso in ALL:
    for r in OUT[iso]["regional"]:
        gs = [g for g in analyzed(iso, r)["groups"] if g["items"]]
        if len(gs) < 2:
            continue
        parts = top_split(r["line"], ". ")
        for g, part in zip(gs, parts):
            lab = g["intro"][:1].upper() + g["intro"][1:]
            body = part[len(lab) + 2:] if part.startswith(lab) else None
            m = body is not None and re.search(r"[;,] and (\d+) more$", body)
            shown = len(top_split(body[:m.start()] if m else body, "; " if "; " in (body or "") else ", ")) if body is not None else -1
            multi.append((iso, g["intro"][:20], len(parts) == len(gs) and shown >= 1
                          and places(g["items"][:shown]) + (int(m.group(1)) if m else 0) == places(g["items"])))
results.append(ok(multi and all(c for _, _, c in multi), "several lists: each under its own words, places shown + its own N = its own places (%s)" % multi))
gtl = block("gt", "Regional advisories")["line"]
results.append(ok("Municipalities: parts of Guatemala Department; parts of Escuintla Department. " in gtl
                  and "Border crossings on the following highways: CA-01 (La Mesilla border with Mexico, and 1 more); and 9 more" in gtl
                  and gtl.endswith("; and 9 more"),
                  "Guatemala: both departments' municipalities named as 'parts of' them (Escuintla's three hid behind 'and 3 more'), "
                  "the crossings left out nine, not the seven headings over them (got %r)" % gtl))
gtb = block("gt", "Regional advisories")["brief"]
results.append(ok(gtb.endswith("; CA-10: Agua Caliente border with Honduras; and 5 more"),
                  "brief Guatemala: its 'and N more' counts crossings too (got %r)" % gtb[-80:]))

# --- every place before any detail ----------------------------------------------------
# A line short of room names every place of its lists at its shortest honest
# form first, past LINE_CAP up to LINE_MAX if that is what it takes, and only
# then spends what is left on detail; places are hidden behind "and N more"
# only where they can't all be said by LINE_MAX.
hnl = block("hn", "Regional advisory")["line"]
results.append(ok(hnl == "within 20 km of the border with Guatemala (parts excepted), El Salvador (parts excepted); in the departments of: "
                         "Choluteca: the city of Choluteca; Colón (parts excepted); parts of Cortés; Francisco Morazán: the city of Comayagüela "
                         "(parts excepted); Gracias a Dios; Olancho; Yoro",
                  "Honduras: both bands and all seven departments named (six hid behind 'and 6 more'), each at its shortest — Cortés as "
                  "'parts of', the bands' exceptions as '(parts excepted)'; the departments after a colon, not in brackets after 'of' (got %r)" % hnl))
pkl = block("pk", "Regional advisory")["line"]
PK_PLACES = ["Pakistan-administered Kashmir", "the province of Balochistan", "Khyber Pakhtunkhwa (parts excepted)",
             "the area within 50 km of the border with Afghanistan", "the areas within 10 km of the borders with China, India and Iran (parts excepted)",
             "the areas within 10 km of the Line of Control with India", "the section of the Karakoram Highway from Mansehra to Chilas"]
results.append(ok(pkl == "; ".join(PK_PLACES) and W.LINE_CAP < len(pkl) <= W.LINE_MAX,
                  "Pakistan: all seven places named — the 10 km strips and the Karakoram Highway from Mansehra to Chilas hid behind "
                  "'and 3 more' — 'the province of' said once, both excepted places flagged now that the ceiling (359, Benin's) has room "
                  "for them (at 340 they were said bare) (got %d: %r)" % (len(pkl), pkl)))
bjl, bjf = block("bj", "Border areas with Burkina")["line"], block("bj", "Border areas with Burkina")["full"]
BJ = ("along the border with Togo in the Atacora Department west of the Boukoumbé-Tanguiéta axis; within 50 km of the border with "
      "Burkina Faso, Niger and all the area north of the Interstate 7 motorway; within 50 km of the border with Nigeria, north of the "
      "town of Nikki in Borgou Department. This advisory includes the W National Park and the Pendjari National Park")
bjB = analyzed("bj", block("bj", "Border areas with Burkina"))
bj_lower = W._line(bjB, W.LINE_CAP, W.LINE_MAX - 1)
results.append(ok(bjl == BJ == bjf and len(bjl) == W.LINE_MAX == 359 and bj_lower.endswith("; and 2 more. This advisory includes the W National "
                                                                                          "Park and the Pendjari National Park"),
                  "Benin: all four bands named and the parks in Canada's own sentence (a ' — including' after the list put them on the "
                  "Nigeria band): 359 characters, the ceiling — one less and two bands are counted again, the parks never dropped "
                  "(got %d: %r)" % (len(bjl), bjl)))
# The breadth form never says a place wider or narrower than Canada: a place
# with exceptions is "(parts excepted)" or bare (its exceptions cut), one
# whose list names parts of it "parts of", an exception with an exclusion of
# its own "parts of" too.
least = {"Colón, excluding the city of Trujillo": "Colón (parts excepted)", "Cortés:": "parts of Cortés",
         "District of San Miguelito, especially the following areas:": "District of San Miguelito"}
hn_items = {it["t"]: it for it in W._walk([it for g in analyzed("hn", block("hn", "Regional advisory"))["groups"] for it in g["items"]])}
pa_items = {it["t"]: it for it in W._walk([it for g in analyzed("pa", block("pa", "High-crime"))["groups"] for it in g["items"]])}
cx = {"rank": 2, "floor": 1}
got_least = {t: W._least(dict(hn_items, **pa_items)[t], "compact", cx, 0, t == "Cortés:" or t.startswith("Colón")) for t in least}
ka_items = analyzed("pk", block("pk", "Karachi"))["extras"][0]["items"]
got_ka = W._least(ka_items[0], "compact", cx, 1)
results.append(ok(got_least == least and got_ka == "parts of District of Karachi (formerly Karachi South)",
                  "the shortest honest forms: %s; Karachi's first exception %r" % (got_least, got_ka)))
co1 = block("co", "Border areas")["line"]
coB = W._derepeat(analyzed("co", block("co", "Border areas")))
co_340 = W._line(analyzed("co", block("co", "Border areas")), W.LINE_CAP, 340)
results.append(ok(co1 == "Arauca; Caquetá (parts excepted); Cauca (parts excepted); parts of Cesar; Chocó (parts excepted); within 50 km of the border "
                         "with Venezuela (parts excepted); within 100 km of the border with Panama; within 50 km of the border with Ecuador (parts "
                         "excepted); Norte de Santander (parts excepted); the Port of Tumaco and the city of Buenaventura" and len(co1) == 341
                  and co_340 == "Arauca; Caquetá; Cauca; parts of Cesar; Chocó; within 50 km of the border with Venezuela; within 100 km of the "
                                "border with Panama; within 50 km of the border with Ecuador; Norte de Santander; the Port of Tumaco and the city of "
                                "Buenaventura",
                  "Colombia: its ten areas named, all six excepted ones flagged (341, within the ceiling); under a ceiling of 340 none is — "
                  "never three flagged and three bare, which read as if Canada excepted nothing from Cúcuta or Ipiales (got %r / %r)" % (co1, co_340)))
# A list flags every place Canada lets parts off ("(parts excepted)" or its
# exceptions named) or none: some flagged and others bare reads as if
# Canada excepted nothing from those.
mixed = []
for iso, r in [(iso, r) for iso in ALL for r in OUT[iso]["regional"]]:
    B = W._derepeat(analyzed(iso, r))
    shown = {"flag": [], "bare": []}
    for it in W._marked(B):
        place = W._heading(W._split_exc(it["t"])[0]).rstrip(" ,")
        if W._qualified(W._split_exc(it["t"])[0]):
            continue                        # "parts of Jalisco": no flag needed
        for m in re.finditer(re.escape(place), r["line"]):
            rest = r["line"][m.end():]
            if rest.startswith(" ("):
                shown["flag"].append(place)       # "(parts excepted)" or its exceptions named
            elif re.match(r"(?:; |, |\. |$)", rest):
                shown["bare"].append(place)
    if shown["flag"] and shown["bare"]:
        mixed.append((iso, r["t"][:30], shown))
results.append(ok(not mixed, "no line flags some excepted places and says others bare (got %s)" % mixed))
egl = block("eg", "Western desert")["line"]
results.append(ok(egl == "within 50 kilometres of the border with Libya; the Western Desert, west of the Giza-Luxor-Aswan-Abu Simbel road, including the "
                         "oasis of Dakhla. This advisory excludes Marsa Matruh via the Marsa Matruh Road only; and 3 more",
                  "Egypt's Western desert: both places, then Canada's sentence of exceptions, 'The oases of:' counting its two (got %r)" % egl))
results.append(ok(line("ma", "Western Sahara border") == "Avoid all travel: Western Sahara border regions: within 30 km west of the militarized zone of the Berm; "
                  "between the Berm and neighbouring countries on the eastern and southern sides",
                  "Morocco: two areas Canada lists apart, joined by '; ' — a comma read the second as describing the first (got %r)" % line("ma", "Western Sahara border")))

# --- several exceptions read as exceptions -------------------------------------------------
# "— except A; B; and 1 more" after places joined by "; " read B as one more
# place to avoid (Egypt's White and Black deserts). Several exceptions are
# said in Canada's own sentence ("This advisory excludes …") or after its
# "the following areas:"; one may stay "except A".
egs = block("eg", "Northern part of the Governorate")["line"]
results.append(ok(egs == "the northern part of the Governorate of South Sinai, north of St. Catherine – Nuweiba – El Tor Road. This advisory excludes "
                         "the Dahab – Nuweiba – Taba road; the towns of Nuweiba and Taba; and 2 more",
                  "Egypt's South Sinai: its four exceptions in Canada's own sentence, 'the towns of' kept (got %r)" % egs))
several = []
for iso, r in [(iso, r) for iso in ALL for r in OUT[iso]["regional"]]:
    B = analyzed(iso, r)
    excs = [e for e in B["extras"] if e["k"] == "except"]
    if len(excs) > 1 or any(len(e["items"]) > 1 for e in excs):
        for f in ("line", "full"):
            x = r[f]
            several.append((iso, r["t"][:30], f, "This advisory excludes " in x or bool(re.search(r"except the following \w+[^:;]*:", x))
                            or not re.search(r"\bexcept\b", x)))
results.append(ok(len(several) >= 8 and all(c for *_, c in several),
                  "every block with several exceptions says them under words that end the places (%s)" % [c for c in several if not c[-1]]))

# --- caps, stars, qualifiers -----------------------------------------------------------
lines = [(iso, r) for iso in ALL for r in OUT[iso]["regional"]]


def top_hidden(line_):
    """Whether a line hides places of its lists' own level: a list (or an
    'of' heading's, after its colon) ending in 'and N more' outside brackets."""
    return any(re.fullmatch(r"and \d+ more", top_split(part, sep)[-1]) for part in top_split(line_, ". ") for sep in ("; ", ", "))


# Past LINE_CAP only to name every place (Honduras, Pakistan, Benin), or
# where nothing can be cut (northern Sinai, whole): never with a place of
# its lists' level hidden, never past LINE_MAX.
over = [(iso, len(r["line"])) for iso, r in lines
        if len(r["line"]) > W.LINE_MAX or (len(r["line"]) > W.LINE_CAP and top_hidden(r["line"]) and r["line"] != r["full"])]
results.append(ok(not over and any(len(r["line"]) > W.LINE_CAP for _, r in lines) and W.LINE_MAX <= 360,
                  "no line past %d characters, none past %d with a place hidden (%d lines; over: %s; past %d: %s)"
                  % (W.LINE_MAX, W.LINE_CAP, len(lines), over, W.LINE_CAP, sorted((iso, len(r["line"])) for iso, r in lines if len(r["line"]) > W.LINE_CAP))))
results.append(ok(top_hidden("A; B; and 2 more") and top_hidden("X: in the departments of: A; and 6 more") and not top_hidden("A; B (C, and 2 more); D")
                  and top_hidden("Zones: A, B. Municipalities: C (D, and 1 more); and 3 more. Crossings: E"),
                  "top_hidden: reads a list's own 'and N more', not one in brackets"))
# A list's brief names its places within BRIEF_NAMES, under a named heading
# too (2026-10-17: Peru's VRAEM, Benin's bands), and so does a heading with
# what its block includes (northern Sinai's governorates, Togo's Dapaong)
# or with a stricter exception (Tanzania's band, sixth pass); a heading
# alone within BRIEF_CAP.
def has_strict(iso, r):
    B = analyzed(iso, r)
    return any(e["k"] == "except" and not W._relief(B, e["t"]) for e in B["extras"])


long_b = [(iso, len(r["brief"])) for iso, r in lines
          if len(r["brief"]) > (W.BRIEF_NAMES if r["items"] or r["includes"] or has_strict(iso, r) else W.BRIEF_CAP)]
results.append(ok(not long_b and any(len(r["brief"]) > W.BRIEF_CAP and not r["items"] for _, r in lines),
                  "no brief past %d characters, a list's names or a heading's includes past %d (got %s)" % (W.BRIEF_CAP, W.BRIEF_NAMES, long_b)))
results.append(ok(not [r["line"] for _, r in lines if "*" in r["line"]], "no line marks exceptions with a bare star: they are named"))
results.append(ok(all(r["line"] and r["call"] for _, r in lines), "every block has a call and a line"))
co2 = block("co", "Regional advisory")
results.append(ok(co2["line"].startswith("parts of Amazonas; parts of Antioquia; parts of Córdoba;")
                  and co2["full"].startswith("Amazonas, within 20 km of the border with Peru, west of Puerto Narino;")
                  and not any("Peru" in x for x in co2["excepts"]),
                  "Colombia: 'Amazonas, within 20 km of the border with Peru' is a strip of Amazonas — 'parts of Amazonas' at its shortest, "
                  "never Amazonas with parts excepted (got %r)" % co2["line"][:80]))
mxl = block("mx", "Regional Advisory")["line"]
results.append(ok("Guanajuato, in all areas south of and including highways 43D and 45D" in mxl and "Guanajuato (except" not in mxl
                  and not any("Michoacán state" in x or "Sinaloa and Durango" in x for x in block("mx", "Regional Advisory")["excepts"]),
                  "Mexico: Guanajuato's highways, Jalisco's 50 km and Nayarit's 20 km are where the advice applies, never exceptions"))
# An exception is never said wider than Canada wrote it: "the city of
# Trujillo" excepted is not "Trujillo" (Honduras's "Colón (except
# Trujillo)" read as the municipality); "the towns of Nuweiba and Taba".
CITY = re.compile(r"^(?:the )?(?:city and ruins|cities|city|towns?|municipalit(?:y|ies)) of\s+(.+)$", re.I)
named_city, widened = [], []
for iso, r in lines:
    B = analyzed(iso, r)
    # A place Canada names that is also its excepted city's name ("Zacatecas,
    # excluding the city of Zacatecas"): bare in a list, it is the state.
    own = {W._split_exc(it["t"])[0].strip(" ,:").lower() for it in W._walk([it for g in B["groups"] for it in g["items"]])}
    xs = [_x for it in W._walk([it for g in B["groups"] for it in g["items"]]) for _x in
          ([W._split_exc(it["t"])[1] or ""] + ([k["t"] for k in it["items"]] if W._split_exc(it["t"])[1] is not None else []))]
    xs += [k["t"] for e in B["extras"] if e["k"] == "except" for k in e["items"]] + [e["t"] for e in B["extras"] if e["k"] == "except"]
    for x in xs:
        m = CITY.match(x)
        if not m:
            continue
        named_city.append(x)
        y = re.split(r"\s*\(", m.group(1))[0]
        if not W._shorten(x, B["cx"]).lower().startswith(x[:m.start(1)].lower()):
            widened.append((iso, x, W._shorten(x, B["cx"])))
        for f in ("line", "full"):
            lead = r"\(except " if y.lower() in own else r"(?:\(except |; |, )"
            if re.search(lead + re.escape(y) + r"\b", r[f]) and not re.search(r"\bof " + re.escape(y), r[f]):
                widened.append((iso, f, y))
results.append(ok(len(named_city) >= 15 and not widened and "Colón (except the city of Trujillo)" in block("hn", "Regional advisory")["full"]
                  and "Caquetá (except the city of Florencia)" in block("co", "Border areas")["full"],
                  "'the city of' / 'the towns of' stay in every exception (%d of them; widened: %s)" % (len(named_city), widened)))
qual = [(iso, r["t"]) for iso, r in lines for x in r["excepts"] if re.match(r"(?:within|in all areas)\b", x) and iso not in ("ec",)]
results.append(ok(not qual, "no exception is a 'within …' qualifier (Ecuador's is Canada's own 'except within 20 km' of a stricter band) (got %s)" % qual))

# --- brief ------------------------------------------------------------------------------
BRIEF = {("il", "PALESTINE"): "Palestine (parts excepted)",
         ("ke", "Border with Somalia"): "Mandera, Wajir, Garissa and Lamu counties bordering Somalia, except Lamu Island and Manda Island",
         ("th", "Southern provinces"): "Narathiwat; Pattani; Yala; southern Songkhla province (Hat Yai city; east of Highways 408 and 4113, including Sakom)",
         ("mz", "Cabo Delgado"): "Cabo Delgado Province, except Pemba City to which you should avoid non-essential travel",
         ("ph", "Western Mindanao"): "provinces of Mindanao island: Basilan, Cotabato, Lanao del Sur, Lanao del Norte, Maguindanao, Misamis "
                                    "Occidental, Sarangani, South Cotabato, Sultan Kudarat, Sulu, Tawi-Tawi, Zamboanga del Norte, Zamboanga del "
                                    "Sur, Zamboanga Sibugay",
         ("ec", "Border areas"): "the area within 20 km of the border with Colombia in the following provinces: Carchi (except the Panamerican "
                                 "Highway which connects to the official border crossing with Colombia at Tulcán/Ipiales); Esmeraldas; Sucumbíos"}
for (iso, h), want in BRIEF.items():
    results.append(ok(block(iso, h)["brief"] == want, "brief %s %s: %r (got %r)" % (iso.upper(), h, want, block(iso, h)["brief"])))
mxb = block("mx", "Regional Advisory")["brief"]
results.append(ok(mxb.startswith("Chiapas (except the city and ruins of Palenque; the city of Tuxtla Gutiérrez; the city of San Cristobal de "
                                 "las Casas); Chihuahua (except Chihuahua City); Colima*; Guanajuato, in all areas south of and including "
                                 "highways 43D and 45D")
                  and "Nayarit, within 20 km of the border with the states of Sinaloa and Durango; Nuevo León*" in mxb
                  and mxb.endswith("; Sinaloa*; Sonora*; Tamaulipas*; Zacatecas*") and len(mxb) <= W.BRIEF_NAMES,
                  "brief Mexico: all 14 states (Sinaloa, Sonora, Tamaulipas and Zacatecas hid behind 'and 4 more' with room for them), "
                  "the qualifiers kept, then the exceptions as the line says them where they fit (Chiapas, Chihuahua), starred where "
                  "not (got %r)" % mxb))
cob = block("co", "Regional advisory")["brief"]
results.append(ok(cob.startswith("Amazonas, within 20 km of the border with Peru") and cob.endswith("; Vaupés; Vichada") and len(cob) <= W.BRIEF_NAMES,
                  "brief Colombia: all 16 (Nariño, Putumayo, Valle del Cauca … hid behind 'and 8 more'), each in Canada's words while they fit (got %r)" % cob[-90:]))
for h in ("Upper Huallaga", "VRAEM"):
    results.append(ok(" and surroundings: in the " in block("pe", h)["brief"],
                      "brief Peru %s: Canada's own 'and surroundings', not the bare heading, then its places (got %r)" % (h, block("pe", h)["brief"])))
gtb = block("gt", "Regional advisories")["brief"]
results.append(ok("Municipalities: in Guatemala Department (San Pedro Ayampuc, Villa Canales)" in gtb and "Border crossings on the following highways: CA-01" in gtb
                  and gtb.endswith("; and 5 more"), "brief Guatemala: each list under its own words, the crossings counted as crossings (got %r)" % gtb))
cut_h = W._regional("A very long named heading that keeps going on and on about places " * 3 + "- Avoid all travel",
                    "<p>Avoid all travel to the very long named heading that keeps going on and on about places and more places "
                    "and still more places, except the town of T, due to x.</p>", 1)["brief"]
results.append(ok(len(cut_h) <= W.BRIEF_CAP and cut_h.endswith(" (parts excepted)") and cut_h.startswith("A very long named heading"),
                  "brief: a named heading too long for the cap is cut at a word, '(parts excepted)' kept (got %r)" % cut_h))
gen = [(iso, r["brief"]) for iso, r in lines if W._GENERIC.match(r["t"].split(" - ")[0].strip()) and W._GENERIC.match(r["brief"].strip())]
results.append(ok(not gen, "a generic heading ('Border areas', 'Regional advisory') never stands for its list (got %s)" % gen))
hnb = block("hn", "Regional advisory")["brief"]
# (2026-10-17, fifth pass: the places Cortés holds come before any place's
# exceptions — the brief named Guatemala's while it hid Choloma behind
# "parts of Cortés"; Guatemala's, first in Canada's order, still fit after
# them, Colón's and Comayagüela's no longer do.)
results.append(ok(hnb == "within 20 km of the border with Guatemala (except Copán Ruinas, El Florido border crossing, CA-11 Highway to El Florido "
                         "border crossing); within 20 km of the border with El Salvador*; in the departments of: Choluteca: the city of Choluteca; "
                         "Colón*; Cortés (the eastern neighbourhoods of San Pedro Sula (Chamalecón, Cofradía, Rivera Hernandez); the city of "
                         "Choloma; the neighbourhood of El Planeta in the city of La Lima); Francisco Morazán: the city of Comayagüela*; "
                         "Gracias a Dios; Olancho; Yoro" and len(hnb) <= W.BRIEF_NAMES,
                  "brief Honduras: Cortés's places named (never 'Cortés' bare) before any place's exceptions; then the exceptions that "
                  "still fit, in Canada's order, the rest starred (got %r)" % hnb))
# No line, full or brief says a place bare where its own list names only
# parts of it (a place under an "of" heading over a list of its parts).
bare = []
for iso, r in lines:
    def walk(items, under_of=False):
        for it in items:
            k = W._kind(it, under_of)
            if k == "part":
                yield W._place(it["t"])
            yield from walk(it["items"], k == "of")
    for name in walk([it for g in analyzed(iso, r)["groups"] for it in g["items"]]):
        for f in ("line", "full", "brief"):
            for m in re.finditer(re.escape(name), r[f]):
                if not (r[f][:m.start()].endswith("parts of ") or r[f][m.end():].startswith(" (")):
                    bare.append((iso, f, name))
results.append(ok(not bare and any(W._kind(it, True) == "part" for it in W._walk(analyzed("hn", block("hn", "Regional advisory"))["groups"][0]["items"])),
                  "no line, full or brief says a place bare whose own list names parts of it (got %s)" % bare))
two = W.regional_blocks("<h3>Regional advisory - Avoid all travel</h3><p>Avoid all travel to the following areas due to x:</p><ul>"
                        "<li>in the regions of:<ul><li>Alpha:<ul><li>the city of A1</li><li>the town of A2</li></ul></li><li>Beta</li>"
                        "<li>Gamma:<ul><li>G1</li><li>G2</li></ul></li><li>in Delta:<ul><li>D1</li><li>D2</li><li>D3</li></ul></li></ul></li>"
                        + "".join("<li>a long place number %d with words enough to need a brief of names</li>" % i for i in range(3)) + "</ul>", "Nowhere", 1)[0]
results.append(ok(two["brief"].startswith("in the regions of (Alpha (the city of A1; the town of A2); Beta; Gamma (G1, G2); in Delta (D1, D2, "
                                          "D3)); a long place")
                  and two["line"].startswith("in the regions of (parts of Alpha; Beta; Gamma (G1, G2); in Delta (D1, D2, D3)); a long place"),
                  "brief and line: a place two levels down whose list names its parts is 'parts of' it, a heading over places never "
                  "bare — the brief names Alpha's, Gamma's and Delta's places where they fit (item 3 and the fifth pass, below); the "
                  "line, past its cap, names Delta's and Gamma's (got %r / %r)" % (two["brief"][:120], two["line"][:120])))

# --- room goes to places before detail, never the other way --------------------------------
# More room never names fewer places: the breadth pass once gave a place its
# exceptions whole while a heading's places stayed hidden (Mexico named 5 of
# its 14 states, Colombia 2 of 16).
syn5 = W._analyze("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to crime:</p><ul>"
                  "<li>Alphaland province, excluding the city of Alpha Town and its airport road</li><li>in Beta Department:<ul>"
                  + "".join("<li>Beta municipality number %d</li>" % i for i in range(6)) + "</ul></li>"
                  "<li>a long trailing place that pads the line out to the cap of the line here and there and more</li></ul>", 1)
named = []
for room in range(150, 300, 4):
    x = W._compose(syn5, "compact", room)
    top = sum(int(n) for n in re.findall(r"and (\d+) more", " ".join(p for p in top_split(x, "; ") if not p.startswith("in Beta"))))
    named.append((room, top, len(re.findall(r"Beta municipality number \d", x)), x))
# Top-level places hidden never rise with room, and at the same number the
# municipalities named never fall; no place has its exceptions while one of
# the municipalities could have been named instead.
mono = all(b[1] < a[1] or (b[1] == a[1] and b[2] >= a[2]) for a, b in zip(named, named[1:]))
detail_last = all("(except the city" not in x or n == 6 for _, _, n, x in named)
results.append(ok(mono and detail_last,
                  "breadth first: more room never hides more places or names fewer, no place's exceptions before every place is named "
                  "(room, top-level hidden, municipalities named: %s)" % [(r, t, n) for r, t, n, _ in named]))
# A stricter exception never goes and what a block includes never goes, on
# any of the over-ceiling paths: a place whose exception is stricter is
# never said bare, a stricter "This advisory excludes …" sentence and a
# "This advisory includes …" one stay on the line.
far = ["the northern province of Alphaland along the whole of the eastern frontier road",
       "the southern province of Betaland along the whole of the western frontier road",
       "the central province of Gammaland between the two great rivers of the plateau",
       "the coastal province of Deltaland including all of its offshore island chain"]
bands = ["within 50 km of the border with Alphaland north of the great eastern motorway",
         "within 50 km of the border with Betaland west of the great southern motorway axis",
         "within 50 km of the border with Gammaland, north of the town of Somewhere in Department",
         "along the border with Deltaland in the Department west of the long named highway axis"]
ul = lambda xs: "<ul>" + "".join("<li>%s</li>" % x for x in xs) + "</ul>"
sa = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to crime:</p>"
                 + ul(far + ["Esmeraldas, excluding within 20 km of the border with Colombia where you should avoid all travel"]), 1)["line"]
sb = W._regional("Border areas - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to crime:</p>" + ul(bands)
                 + "<p>This advisory excludes the areas within 10 km from the border with Gammaland, where you should avoid all travel.</p>", 1)["line"]
sc = W._regional("Border areas - Avoid all travel", "<p>Avoid all travel to the following areas due to crime:</p>" + ul(bands)
                 + "<p>This advisory includes the Big National Park and the Other Long National Park.</p>", 1)["line"]
results.append(ok(not re.search(r"Esmeraldas(?:;|$)", sa) and "within 10 km from the border with Gammaland, where you should avoid all travel" in sb
                  and "This advisory includes the Big National Park and the Other Long National Park" in sc
                  and all(len(x) <= W.LINE_MAX for x in (sa, sb, sc)),
                  "over the ceiling: a place with a stricter exception is never bare, a stricter exception sentence and an include stay "
                  "(got %r / %r / %r)" % (sa[-60:], sb[-110:], sc[-90:])))
# One exception keeping its call ("where you should avoid all travel") and
# the next said bare after "; " read as one more avoid-all place: a list
# keeps every call or none, Canada's sentences stay sentences.
STRICT = re.compile(r"(?:where|on which|to which|in which) (?:you should|we advise|Canada advises) (?:avoid all travel|against all travel|avoid non-essential travel); ([^;.)]*)")
after = [(iso, f, m.group(1)[:40]) for iso, r in lines for f in ("line", "full") for m in STRICT.finditer(r[f])
         if W._rank(re.search(r"(avoid all travel|against all travel|avoid non-essential travel)", m.group(0)).group(1)) > W._rank(r["call"])
         and not W._WHERE.search(", " + m.group(1)) and not re.match(r"and \d+ more", m.group(1))]
mixed_x = W._fill([{"t": "the town of A where you should exercise a high degree of caution", "items": []},
                   {"t": "the band B where you should avoid all travel", "items": []},
                   {"t": "the town of C where you should exercise a high degree of caution", "items": []}], "compact",
                  {"rank": 2, "floor": 1}, 1, None)[0]
results.append(ok(not after and mixed_x.count("where you should") == 3,
                  "no exception said bare right after a stricter one's call in a '; ' list (got %s; a mixed list: %r)" % (after, mixed_x)))

# --- shapes the 2026-10-15 feed has: Mauritania, Ecuador's Guayaquil, Peru ------------------------
mrr = block("mr", "Northern and eastern")
results.append(ok(not mrr["line"].endswith(".") and mrr["full"].startswith("northern and eastern Mauritania, especially all of the following regions"),
                  "Mauritania: no full stop left mid-line, no heading said twice in full (got %r / %r)" % (mrr["line"][-30:], mrr["full"][:60])))
ecl = block("ec", "Esmeraldas province")["line"]
results.append(ok("in Guayas (Durán; Milagro; areas of northern Guayaquil; areas of southern Guayaquil)" in ecl and ecl.startswith("the province of Esmeraldas; in El Oro (")
                  and ecl.endswith(" — except within 20 km of the border with Colombia where Canada advises against all travel") and len(ecl) <= W.LINE_CAP,
                  "Ecuador: Guayaquil named (it hid in Guayas's 'and 15 more'), 'the province of' said once, the stricter exception kept (got %r)" % ecl))
der = W._derepeat({"groups": [{"intro": "", "items": [
    {"t": "the province of Alpha", "items": []},
    {"t": "the province of Beta, excluding the province of Gamma", "items": []},
    {"t": "the province of Delta, excluding:", "items": [{"t": "the province of Epsilon", "items": []}, {"t": "the province of Zeta", "items": []}]},
    {"t": "the city of Eta", "items": []}, {"t": "the city of Theta", "items": []}]}]})
results.append(ok([it["t"] for it in der["groups"][0]["items"]] == ["the province of Alpha", "Beta, excluding the province of Gamma",
                                                                    "Delta, excluding:", "the city of Eta", "the city of Theta"]
                  and [k["t"] for k in der["groups"][0]["items"][2]["items"]] == ["the province of Epsilon", "the province of Zeta"],
                  "a repeated 'the province of' is said once among places, never in an exception, never 'the city of' (got %s)"
                  % [it["t"] for it in der["groups"][0]["items"]]))
results.append(ok(W._qualified("Amazonas, within 20 km of the border with Peru, west of Puerto Narino") == "Amazonas"
                  and W._qualified("Cesar, in the municipalities of González and Río de Oro") == "Cesar"
                  and W._qualified("within 50 km of the border with Nigeria, north of the town of Nikki in Borgou Department") is None
                  and W._qualified("areas within 25 km of the northern borders, west of the line") is None
                  and W._qualified("the Western Desert, west of the Giza-Luxor-Aswan-Abu Simbel road, including the oasis of Dakhla") is None
                  and W._qualified("Kosovo, in particular the north") is None,
                  "'parts of' a place only where the item names the place first, then the part of it"))
# Canada's calls however the feed spells them: kept, never a notice to drop.
loose = {k: W.regional_blocks(h, "Nowhere", 1) for k, h in {
    "nb-hyphen": "<h3>Northern region - Avoid non&#8209;essential travel</h3><p>Avoid non&#8209;essential travel to the northern region due to crime.</p>",
    "nbsp": "<h3>Northern region - Avoid all&nbsp;travel</h3><p>Avoid all&nbsp;travel to the northern region due to crime.</p>",
    "no-hyphen": "<h3>Northern region - Avoid non essential travel</h3><p>Avoid non essential travel to the northern region due to crime.</p>",
    "unknown call": "<h3>Northern region - Steer clear</h3><p>Until 2027, travellers must quarantine.</p>"}.items()}
results.append(ok([(k, [x["call"] for x in v]) for k, v in loose.items()] == [
    ("nb-hyphen", ["Avoid non-essential travel"]), ("nbsp", ["Avoid all travel"]), ("no-hyphen", ["Avoid non-essential travel"]),
    ("unknown call", ["Steer clear"])],
                  "a call spelled with a non-breaking hyphen or space, or 'non essential', is that call; a heading with a ' - ' segment "
                  "is never a notice (got %s)" % [(k, [x["call"] for x in v]) for k, v in loose.items()]))

# --- the third pass (2026-10-17) -----------------------------------------------------------
# Past cap, once every place of a line's lists is named, the room up to the
# ceiling names the places inside its groups, never other detail: Colombia's
# "towns in Chocó (Bahía Solano, and 2 more)" hid Capurganá and Nuquí, the
# Chocó towns Canada lets off its avoid-all line, with room for both.
cor = block("co", "Regional advisory")["line"]
results.append(ok("; towns in Chocó (Bahía Solano, Capurganá, Nuquí); " in cor and W.LINE_CAP < len(cor) <= W.LINE_MAX
                  and "Meta (parts excepted)" in cor,
                  "Colombia: past its cap the line names Chocó's three towns, its exceptions still '(parts excepted)' (got %d: %r)" % (len(cor), cor)))
pad = ["the long northern frontier district along the whole of the eastern highway number %d" % i for i in range(3)]
syn_p = W._regional("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to crime:</p>"
                    + ul(pad + ["Alphaland, excluding the city of Alpha"]
                         + ["the following towns in Betaland:<ul><li>Beta One</li><li>Beta Two</li><li>Beta Three</li></ul>"]), 1)
syn_whole = W._compose(W._analyze("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to crime:</p>"
                                  + ul(pad + ["Alphaland, excluding the city of Alpha"]
                                       + ["the following towns in Betaland:<ul><li>Beta One</li><li>Beta Two</li><li>Beta Three</li></ul>"]), 1),
                       "compact")
results.append(ok(syn_p["line"].endswith("; Alphaland (parts excepted); towns in Betaland (Beta One, Beta Two, Beta Three)")
                  and len(syn_whole) <= W.LINE_MAX and "(except the city of Alpha)" in syn_whole,
                  "past cap the room names a group's places, never an exception, though the whole line would fit (got %r)" % syn_p["line"][-90:]))
# A group's places named past cap follow the line's flags: said bare with
# the rest, never "Beta Two (parts excepted)" beside a bare Alphaland.
mix_p = W._regional("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to crime:</p>"
                    + ul(pad + ["Alphaland, excluding the city of Alpha", "Gammaland, excluding the city of Gamma", "Deltaland, excluding the city of Delta",
                                "the following towns in Betaland:" + ul(["Beta One", "Beta Two, excluding its old port", "Beta Three"])]), 1)["line"]
results.append(ok(mix_p.endswith("; Alphaland; Gammaland; Deltaland; towns in Betaland (Beta One, Beta Two, Beta Three)"),
                  "past cap a group's excepted place is flagged as the line's others are, all or none (got %r)" % mix_p[-110:]))
# Canada's first person said as Canada in line, brief and the guide's AI
# prompt (which credits Global Affairs Canada only in a heading, in a prompt
# the traveller speaks in the first person); the ⓘ quotes it as written.
ecr = block("ec", "Esmeraldas province")
we = [(iso, r["t"][:30], f) for iso, r in lines for f in ("line", "brief", "full") if re.search(r"\bwe\s+(?:\w+\s+)?(?:advise|recommend)\b", r[f], re.I)]
results.append(ok(not we and ecr["line"].endswith("where Canada advises against all travel") and ecr["full"].endswith("where Canada advises against all travel")
                  and "where we advise against all travel" in ecr["text"]
                  and W._third("We strongly recommend that you leave") == "Canada strongly recommends that you leave",
                  "'we advise' is 'Canada advises' in line, brief and full, Canada's own words in the tip (we: %s; got %r)" % (we, ecr["line"][-60:])))
# Mauritania's "especially: all of the following regions: …" names whole
# regions (Hodh El Gharbi is in no other item): places, named past cap where
# they fit, in Canada's order; where they can't, every other place still is.
mrl = block("mr", "Northern and eastern")["line"]
results.append(ok(mrl.startswith("northern and eastern Mauritania, especially all of the following regions (Tiris Zemmour, Hodh El Gharbi, Hodh Ech "
                                 "Chargui); east of the Zouerate-Ouadane-Tidjikdja-Kiffa-Sélibali line in the following regions (Adrar, Tagant, "
                                 "Assaba, Guidimakha); areas within 25 km") and len(mrl) <= W.LINE_MAX
                  and block("mr", "Northern and eastern")["brief"] == mrl,
                  "Mauritania: Tiris Zemmour, Hodh El Gharbi and Hodh Ech Chargui named, Canada's order kept, line and brief (got %d: %r)"
                  % (len(mrl), mrl)))
long_regs = W._regional("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to crime:</p>"
                        + ul(["northern Omegaland, especially:<ul><li>all of the following regions:"
                              + ul(["Region number %d with a very long official name of the region" % i for i in range(5)]) + "</li></ul>"] + pad), 1)["line"]
results.append(ok(long_regs == "northern Omegaland; " + "; ".join(pad),
                  "a whole's regions too long for the ceiling: the place alone, every other place still named past cap (got %r)" % long_regs))
# A named block whose body lists its places briefs the trip AI with them, as
# a generic one's does: Peru's VRAEM brief never said it takes in Abancay.
peb, bjb = block("pe", "VRAEM")["brief"], block("bj", "Border areas with Burkina")["brief"]
egw = block("eg", "Western desert")["brief"]
results.append(ok("Province of Abancay, Province of Andahuaylas" in peb and len(peb) <= W.BRIEF_NAMES
                  and "west of the Boukoumbé-Tanguiéta axis" in bjb and "north of the town of Nikki" in bjb
                  and bjb.endswith(". This advisory includes the W National Park and the Pendjari National Park") and len(bjb) <= W.BRIEF_NAMES
                  and egw.startswith("The Western desert and Libyan border area*: within 50 kilometres") and "Dakhla*" not in egw,
                  "brief: a named block's list names its places (VRAEM's Abancay, Benin's bands and parks); a block's own exceptions star "
                  "its heading, not its last place (got %r / %r / %r)" % (peb[:140], bjb[-120:], egw)))
# Nothing straight after an aside: Azerbaijan's "…, which is closed, except
# the border … of Nakhchivan" read as a closed border with one crossing open.
azr = block("az", "Border with Armenia")
aside = [(iso, r["t"][:30], f) for iso, r in lines for f in ("line", "brief", "full")
         if re.search(r", (?:which|where) [^,;:()]*(?:, (?:except|including)\b| \(parts excepted\))", r[f])]
results.append(ok(not aside and azr["line"] == azr["full"] == "the area within 1 km of the border with Armenia, which is closed. This advisory excludes "
                  "the border between Armenia and the Azerbaijani Autonomous Republic of Nakhchivan, where you should exercise a high degree of caution"
                  and azr["brief"] == "the area within 1 km of the border with Armenia (parts excepted)",
                  "Azerbaijan: Canada's own sentence after the aside on line and full, the aside dropped before the brief's tag (asides: %s; "
                  "got %r / %r)" % (aside, azr["line"], azr["brief"])))
# A named brief says what its block includes at its shortest honest form.
# Item 2 (2026-10-17): "parts of Port Said, Ismailia, Suez" read as the three
# canal cities (west of the canal), and the trailing "(parts excepted)" as
# Suez let off: the qualifier stays, the block's tag goes on its heading,
# and an include-brief may run to BRIEF_NAMES (Togo's said only its band).
egn = block("eg", "Northern Sinai")["brief"]
tgb = block("tg", "Border with Burkina")
# (Fifth pass: where that runs to BRIEF_NAMES, its exception as the line says
# it, where it fits, in place of the tag: the Al Qantra Shark – Ras Sedr road.)
results.append(ok(egn == "Northern Sinai, including all of the Governorate of North Sinai and parts of the following governorates east of the "
                         "Suez Canal: Port Said, Ismailia, Suez, except the Al Qantra Shark – Ras Sedr road between the border of the "
                         "Governorate of South Sinai and Al-Ganayen, in Suez Governorate"
                  and egn == "Northern Sinai" + block("eg", "Northern Sinai")["line"][len("northern Sinai"):]
                  and len(egn) <= W.BRIEF_NAMES and tgb["brief"] == tgb["line"]
                  and tgb["brief"].endswith(", including the city and area north of Dapaong, travel along the N28 and N16 highways, as well "
                                            "as the cities of Cinkassé, Korbongou, Kong, Mandouri, Nadioum"),
                  "brief Egypt: Northern Sinai's governorates 'east of the Suez Canal' kept and its road excepted as the line says it, "
                  "no '(parts excepted)' after Suez; Togo's include named past BRIEF_CAP (got %r / %r)" % (egn, tgb["brief"])))
inc_x = W._regional("Northern Zeta - Avoid all travel", "<p>Avoid all travel to northern Zeta due to x. This advisory includes all of "
                    "the Province of Eta and parts of the following provinces north of the Great River:</p><ul><li>Theta</li><li>Iota</li>"
                    "</ul><p>This advisory excludes the Kappa road, on which you should exercise a high degree of caution.</p>", 1)["brief"]
inc_z = W._regional("Northern Zeta - Avoid all travel", "<p>Avoid all travel to northern Zeta due to x. This advisory includes all of "
                    "the Province of Eta and parts of the following provinces north of the Great River:</p><ul><li>Theta</li><li>Iota</li>"
                    "</ul><p>This advisory excludes the Kappa road" + " and the long winding coast road along the old northern railway" * 7
                    + ", on which you should exercise a high degree of caution.</p>", 1)["brief"]
inc_y = W._included({"t": "parts of the following provinces", "items": [{"t": "Theta", "items": []}, {"t": "Iota", "items": []}]},
                    {"rank": 3, "floor": 1})
results.append(ok(inc_x == "Northern Zeta, including all of the Province of Eta and parts of the following provinces north of the Great River: "
                           "Theta, Iota, except the Kappa road"
                  and inc_z == "Northern Zeta (parts excepted), including all of the Province of Eta and parts of the following provinces north "
                               "of the Great River: Theta, Iota" and inc_y == "parts of Theta, Iota",
                  "a named brief's include: its list's qualifier kept, a bare 'the following provinces' said by its list; its exception "
                  "as the line says it where that fits in BRIEF_NAMES (fifth pass), else the block's tag on the heading (got %r / %r / %r)"
                  % (inc_x, inc_z, inc_y)))
# Tunisia's Kasserine mountains stay as they were (the owner's call, 2026-10-17).
results.append(ok(block("tn", "Avoid all travel")["line"] == "the area within 20 km of the Algerian border (parts excepted); the area within 30 km of the "
                  "border with Libya; the governorate of Kasserine, including the mountain ranges and surrounding forests of the following "
                  "mountains (Chaambi; and 3 more); the cordoned-off military zone south of the town of Remada in the governorate of Tataouine",
                  "Tunisia's line as before: Mghila, which reaches into Sidi Bouzid, under Kasserine's 'and 3 more'"))

# --- the fourth pass (2026-10-17) -----------------------------------------------------------
# Item 1: Canada's sentence on its exceptions is kept. Colombia's "If you
# intend to travel to any of the above excluded areas, do so by air" was
# dropped with the background, and the guide's AI could plan a bus through
# Valle del Cauca to Cali. It follows, whole, every form that names the
# exceptions (full, here), and none that only flags them (the line's "(parts
# excepted)", the brief's stars), where it would read on places to avoid.
COND = "If you intend to travel to any of the above excluded areas, do so by air"
cor2 = block("co", "Regional advisory")
conds = [(iso, r["t"][:30], analyzed(iso, r)["conds"]) for iso, r in lines if analyzed(iso, r)["conds"]]
results.append(ok(conds == [("co", "Regional advisory - Avoid non-", [COND])]
                  and cor2["full"].endswith("Valle del Cauca (except the cities of Buga, Cali, Palmira); Vaupés; Vichada. " + COND)
                  and COND not in cor2["line"] and "Valle del Cauca (parts excepted)" in cor2["line"]
                  and COND not in cor2["brief"] and "Valle del Cauca*" in cor2["brief"],
                  "Colombia: Canada's 'do so by air' after full's named exceptions, not after the line's flags or the brief's stars "
                  "(conds: %s; full ends %r)" % (conds, cor2["full"][-120:])))
# Every other sentence the parser leaves out of the 2026-10-15 feed is
# background — a closed crossing, consular reach, recognition, a threat —
# and conditions neither a place nor an exception.
DROPPED = ["The border between Armenia and Azerbaijan is closed.",
           "Because these areas are not easily accessible, the ability of the High Commission of Canada to Mozambique, in Maputo, and the "
           "Consulate of Canada in Luanda to offer assistance is severely limited or non-existent.",
           "The Government of Canada’s ability to provide emergency in-person consular services in these regions is extremely limited.",
           "Canada does not recognize the so-called “Turkish Republic of Northern Cyprus”.",
           "Our ability to provide consular assistance in this area may be limited.",
           "Ongoing armed conflict and civil unrest in other parts of the country could spread to major cities without warning.",
           "There is a threat of terrorism, militancy, civil unrest and kidnapping.", "The Attari-Wagah border crossing is currently closed.",
           "The Government of Canada's ability to provide consular services and support in this territory is extremely limited.",
           "Our ability to provide consular services in this region is severely limited."]
results.append(ok(W._COND.search(COND) and not [x for x in DROPPED if W._COND.search(x)]
                  and W._COND.search("Travel to the excepted cities only by air.") and W._COND.search("These exceptions apply only by day."),
                  "only a sentence that refers back to the exceptions is kept; the feed's background sentences are not"))
cond_body = "</ul><p>" + COND + ".</p>"
syn_c = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                    + ul(["Alphaland, excluding the city of Alpha", "Betaland"])[:-5] + cond_body, 1)
syn_cl = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                     + ul(pad + ["Alphaland, excluding the city of Alpha which is the old capital", "Betaland"])[:-5] + cond_body, 1)
results.append(ok(syn_c["line"] == syn_c["brief"] == syn_c["full"] == "Alphaland (except the city of Alpha); Betaland. " + COND
                  and syn_cl["line"].endswith("; Alphaland (parts excepted); Betaland") and syn_cl["full"].endswith("; Betaland. " + COND)
                  and syn_cl["brief"].endswith("; Alphaland (except the city of Alpha which is the old capital); Betaland. " + COND)
                  and len(syn_cl["line"]) <= W.LINE_MAX,
                  "a line or brief that names its exceptions says Canada's sentence on them; a line short of room flags them and "
                  "leaves it to full and the brief (got %r / %r / %r)" % (syn_c["line"], syn_cl["line"][-60:], syn_cl["brief"][-60:])))

# Item 3: the brief names the places of a list two levels down where they
# fit, in Canada's order, once every place above them is named: Ecuador's
# hid 12 of its 14 Guayaquil neighbourhoods with room for all of them. Then
# a stricter exception of the block's, as the line says it.
results.append(ok("areas of northern Guayaquil (Bastión Popular, El Fortín, Flor de Bastión, La Florida, Las Orquídeas, Monte Bello, Monte "
                  "Sinaí, Mucho Lote, Nueva Prosperina, Paraíso de la Flor, Pascuales); areas of southern Guayaquil (Esteros, Portete, Sur)); "
                  "in Los Ríos (Babahoyo, Quevedo) — except within 20 km of the border with Colombia where Canada advises against all travel" in ecb
                  and ecb.endswith("against all travel") and not re.search(r"and \d+ more", ecb) and len(ecb) <= W.BRIEF_NAMES,
                  "brief Ecuador: all 14 Guayaquil neighbourhoods, then the stricter 20 km exception in the line's words (got %d: %r)" % (len(ecb), ecb)))
deep = lambda xs: "".join("<li>%s</li>" % x for x in xs)
syn3 = W._regional("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to x:</p><ul>"
                   "<li>in the province of Alpha:<ul><li>the following areas of north Alpha:<ul>"
                   + deep(["the long-named neighbourhood number %d of north Alpha" % i for i in range(12)]) + "</ul></li></ul></li>"
                   "<li>in the province of Beta:<ul><li>the following areas of Beta town:<ul>" + deep(["Beta One", "Beta Two", "Beta Three"])
                   + "</ul></li></ul></li>" + deep(pad) + "</ul>", 1)["brief"]
results.append(ok("in the province of Alpha (areas of north Alpha (the long-named neighbourhood number 0 of north Alpha, and 11 more))" in syn3
                  and "in Beta (areas of Beta town (Beta One, Beta Two, Beta Three))" in syn3 and len(syn3) <= W.BRIEF_NAMES,
                  "brief: a list two levels down named whole where it fits, in Canada's order, one that doesn't at its first (got %r)" % syn3))
syn3h = W._regional("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to x:</p><ul>"
                    "<li>in the province of Beta:<ul><li>the following areas of Beta town:<ul>" + deep(["Beta One", "Beta Two", "Beta Three"])
                    + "</ul></li></ul></li>" + deep(pad * 3) + "</ul>", 1)["brief"]
results.append(ok("(Beta One, and 2 more)" in syn3h and re.search(r"; and \d+ more$", syn3h),
                  "brief: with places of its own list hidden, no list two levels down is named whole (got %r)" % syn3h[-90:]))

# Item 4: a place's own exception said as the line says it, in place of its
# star, where it fits in BRIEF_NAMES: Georgia's band read as South Ossetia
# let off and said nothing of Highway E60 (the Tbilisi–Gori–Kutaisi road).
geb = block("ge", "occupied regions")["brief"]
results.append(ok(geb == "the occupied regions of Abkhazia and South Ossetia; within 5 km of the administrative boundary line with the "
                         "occupied regions of Abkhazia and South Ossetia (except Highway E60)",
                  "brief Georgia: '(except Highway E60)' as the line says it, no star after South Ossetia (got %r)" % geb))
# Wherever a brief says a place's exceptions, they are the line's own words
# for them (_render, compact); where it stars one instead, saying it would
# not have fit.
def floor_of(iso):
    """The country's own level, as regional_blocks finds it."""
    d = feed(iso)["data"]
    st = d.get("advisory-state")
    fl = st if isinstance(st, int) and 0 <= st <= 3 else None
    for t in re.findall(r"<h3[^>]*>(.*?)</h3>", d["eng"].get("advisories") or "", re.S):
        t = W._txt(t)
        if W._country_wide(t.split(" - ")[0], (d["eng"].get("name") or "").strip()):
            rk = W._rank(t.split(" - ")[-1].strip())
            fl = rk if rk >= 0 else fl
    return fl


said_bad, star_bad, reached = [], [], set()
for iso, r in lines:
    B = analyzed(iso, r)
    B["cx"]["floor"] = floor_of(iso)
    B = W._derepeat(B)          # the places as the brief says them: "the province of" once (Pakistan's Khyber Pakhtunkhwa)
    cond = "".join(". " + c for c in B["conds"])
    for it in W._walk([it for g in B["groups"] for it in g["items"]]):
        base, x = W._split_exc(it["t"])
        if x is None or not W._relief(B, x):
            continue
        place = W._heading(base).rstrip(" ,")
        form = W._render(it, "compact", B["cx"], 0)
        if place + " (except" in r["brief"]:
            reached.add((iso, place))
            if form not in r["brief"]:
                said_bad.append((iso, place))
        if r["brief"].count(place + "*") == 1:
            reached.add((iso, place))
            if len(r["brief"].replace(place + "*", form)) + (0 if cond and cond in r["brief"] else len(cond)) <= W.BRIEF_NAMES:
                star_bad.append((iso, place))
pkb = block("pk", "Regional advisory")["brief"]
results.append(ok(not said_bad and not star_bad and ("pk", "Khyber Pakhtunkhwa") in reached
                  and "; Khyber Pakhtunkhwa (except Haripur and Abbottabad districts where you should exercise a high degree of caution; "
                      "Chitral district where you should avoid non-essential travel); " in pkb,
                  "brief: a place's exceptions in the line's words where they fit, its star only where they don't — Pakistan's Khyber "
                  "Pakhtunkhwa with both calls, Chitral's being stricter than the country's level (said otherwise: %s; starred with "
                  "room: %s; got %r)" % (said_bad, star_bad, pkb[:200])))
four = ["Alphaland, excluding the city of Alpha", "Betaland, excluding the long list of towns along the old northern railway and its branches"]
syn4 = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                   + ul(pad + four)[:-5] + cond_body, 1)
syn4b = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                    + ul(pad + ["the southern frontier district along the old coast road " + "x" * 70] + four)[:-5] + cond_body, 1)
results.append(ok(syn4["brief"].endswith("; Alphaland (except the city of Alpha); Betaland (except the long list of towns along the old "
                                         "northern railway and its branches). " + COND) and len(syn4["brief"]) <= W.BRIEF_NAMES
                  and syn4b["brief"].endswith("; Alphaland*; Betaland*")
                  and len(syn4b["brief"]) - 1 + len(" (except the city of Alpha)") <= W.BRIEF_NAMES
                  < len(syn4b["brief"]) - 1 + len(" (except the city of Alpha). ") + len(COND),
                  "brief: places' exceptions said with Canada's sentence on them where both fit; starred, without it, where they "
                  "don't (got %r / %r)" % (syn4["brief"][-160:], syn4b["brief"][-60:])))

# --- the fifth pass (2026-10-17) -----------------------------------------------------------
# Canada's sentence on the exceptions never takes the places' room: where a
# line and it don't fit, the line flags its places' exceptions, every place
# named as before. Retried in the room less the sentence, Colombia's block
# without its first six places flagged Meta, Nariño and Valle del Cauca
# and hid Capurganá and Nuquí again, with no sentence either.
def unexcepted(s):
    """s without its "(except …)" brackets: the places' "and N more" only."""
    while True:
        m = re.search(r"\(except [^()]*\)", s)
        if not m:
            return s
        s = s[:m.start()] + s[m.end():]


def hidden(s):
    return sum(int(n) for n in re.findall(r"and (\d+) more", unexcepted(re.sub(r"\((?!except )([^()]*)\)", r"<\1>", s))))


co_html = next(m.group(2) for m in H3.finditer(feed("co")["data"]["eng"]["advisories"]) if W._txt(m.group(1)).startswith("Regional advisory"))
for li in re.findall(r"<li>.*?</li>", co_html, re.S)[:6]:
    co_html = co_html.replace(li, "", 1)
co6 = W._regional("Regional advisory - Avoid non-essential travel", co_html, 2)
results.append(ok(co6["line"] == "city of Popayan; Guainía; Guaviare; Meta (parts excepted); Nariño (parts excepted); Putumayo; towns in Chocó "
                                 "(Bahía Solano, Capurganá, Nuquí); Valle del Cauca (parts excepted); Vaupés; Vichada"
                  and co6["full"].endswith("Vaupés; Vichada. " + COND) and co6["brief"].endswith("; Vaupés; Vichada. " + COND),
                  "line: Colombia without its first six places names all ten and Chocó's three towns, flagging its exceptions where "
                  "they and Canada's sentence don't fit (got %d: %r)" % (len(co6["line"]), co6["line"])))
six = ["the district of Placename%d in the north" % i for i in range(6)] + ["Alphaland, excluding the city of Alpha"]
syn6 = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                   + ul(six) + "<p>" + COND + ".</p>", 1)
gam = lambda k: ["Gammaland, within 20 km of the border with Zed, west of the long river and the old mountain road through the hills "
                 + "and the valleys beyond them " * k, "Alphaland, excluding the city of Alpha", "Betaland"]
syn_g = [W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                     + ul(gam(k)) + "<p>" + COND + ".</p>", 1)["line"] for k in (4, 1)]
results.append(ok(syn6["line"].endswith("; Placename5 in the north; Alphaland (parts excepted)") and hidden(syn6["line"]) == 0
                  and COND not in syn6["line"] and len(syn6["line"]) <= W.LINE_CAP
                  and syn6["brief"].endswith("; Alphaland (except the city of Alpha). " + COND)
                  and syn_g[0] == "parts of Gammaland; Alphaland (except the city of Alpha); Betaland. " + COND
                  and syn_g[1].startswith("Gammaland, within 20 km") and syn_g[1].endswith("; Alphaland (parts excepted); Betaland"),
                  "line within its cap: an exception named with Canada's sentence where both fit; else flagged, every place and the "
                  "detail Canada's order gives the room still said (got %r / %r / %r)" % (syn6["line"][-80:], syn_g[0], syn_g[1][-60:])))
worse = []
for B in (W._derepeat(W._analyze("Regional advisory - Avoid non-essential travel", co_html, 2)),
          W._derepeat(W._analyze("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas "
                                 "due to x:</p>" + ul(six) + "<p>" + COND + ".</p>", 1))):
    for room in range(120, 400, 7):
        a, b = W._compose(B, "compact", room), W._composed(B, "compact", room)
        if hidden(a) > hidden(b) or (len(b) <= room < len(a)):
            worse.append((room, a[-60:]))
results.append(ok(not worse, "at any room, Canada's sentence never hides a place the line names without it, nor takes it past the room "
                             "(got %s)" % worse[:3]))

# The sentence follows a form that names an exception letting a part off,
# right after it — never after a stricter one alone ("— except within 20 km
# … where Canada advises against all travel. If you intend … do so by air"
# read as flying into the band), which then is a sentence of its own; nor
# does its length cost a brief its stricter exception.
zed = ('<p>Avoid non-essential travel to the following areas (except within 20 km of the border with Zed where we advise against all '
       'travel) due to x:</p><ul><li>Alphaland, excluding the city of Alpha</li><li>Betaland</li></ul><p>' + COND + '.</p>')
zr = W._regional("Regional advisory - Avoid non-essential travel", zed, 1)
band = "<p>This advisory excludes areas less than 20 km from the Zed border where you should avoid all travel.</p>"
zs = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                 + ul(pad + ["Alphaland, excluding the city of Alpha which is the old capital of the whole region and more", "Betaland"])
                 + band + "<p>" + COND + ".</p>", 1)
zb = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                 + ul(pad + ["the southern district " + "y" * 80, "Alphaland, excluding the city of Alpha which is the old capital of the "
                             "region", "Betaland"]) + band + "<p>" + COND + ".</p>", 1)["brief"]
ta = W._regional("Xland - Avoid non-essential travel", "<p>Avoid non-essential travel to Xland due to y.</p><p>This advisory excludes the "
                 "town of Tango. This advisory also excludes areas within 10 km of the border where you should avoid all travel.</p><p>"
                 + COND + ".</p>", 1)["line"]
results.append(ok(zr["line"] == zr["brief"] == zr["full"] == "Alphaland (except the city of Alpha); Betaland. " + COND
                  + ". Except within 20 km of the border with Zed where Canada advises against all travel"
                  and COND not in zs["line"] and COND not in zs["brief"] and zs["line"].endswith("; Alphaland; Betaland — except areas less "
                                                                                                "than 20 km from the Zed border where you should avoid all travel")
                  and zs["full"].endswith("Betaland. " + COND + ". This advisory excludes areas less than 20 km from the Zed border where you "
                                          "should avoid all travel")
                  and zb.endswith("; Alphaland*; Betaland — except areas less than 20 km from the Zed border where you should avoid all travel")
                  and len(zb) <= W.BRIEF_NAMES
                  and ta == "Xland. This advisory excludes the town of Tango. " + COND + ". This advisory also excludes areas within 10 km of "
                            "the border where you should avoid all travel",
                  "Canada's sentence on the exceptions after those letting parts off, before a stricter one, never after one alone; "
                  "a brief keeps its stricter exception without it (got %r / %r / %r / %r)" % (zr["line"], zs["line"][-90:], zb[-90:], ta)))

# What a block includes is decided before a brief names a lower list whole:
# the room the lower list took once left the parks out with nothing said.
def parks(n, inc=True):
    return W._regional("Regional advisory - Avoid all travel", "<p>Avoid all travel to the following areas due to x:</p><ul><li>in the "
                       "province of Beta:<ul><li>the following areas of Beta town:<ul>" + deep(["Beta neighbourhood %d" % i for i in range(n)])
                       + "</ul></li></ul></li>" + deep(pad) + "</ul>" + ("<p>This advisory includes the Gamma National Park and the Delta "
                                                                         "National Park.</p>" if inc else ""), 1)["brief"]
pk_b = [parks(n) for n in range(6, 10)]
results.append(ok(all(b.endswith("number 2. This advisory includes the Gamma National Park and the Delta National Park") and len(b) <= W.BRIEF_NAMES
                      and "(Beta neighbourhood 0, and %d more)" % (n - 1) in b for n, b in zip(range(6, 10), pk_b))
                  and "Beta neighbourhood 5))" in parks(6, False),
                  "brief: what a block includes before a lower list named whole (got %r / %r)" % (pk_b[0][-120:], parks(6, False)[:110])))

# A brief's stricter exception after a list cut to "and N more" is a sentence
# of its own, as the line says it: "…; and 3 more — except …" read as the
# three left out.
cut3 = ["Placename0", "Placename1", "Placename2", "x" * 480, "Deltaland", "Epsilonland"]
c3 = [W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas" + lead + " due to "
                  "x:</p>" + ul(cut3) + tail_, 1) for lead, tail_ in ((" (except within 20 km of the border with Zed where we advise against "
                                                                        "all travel)", ""), ("", band))]
results.append(ok(c3[0]["brief"] == c3[0]["line"] == "Placename0; Placename1; Placename2; and 3 more. Except within 20 km of the border with Zed "
                                                     "where Canada advises against all travel"
                  and c3[1]["brief"] == c3[1]["line"] == "Placename0; Placename1; Placename2; and 3 more. This advisory excludes areas less than "
                                                         "20 km from the Zed border where you should avoid all travel",
                  "brief: after a cut list a stricter exception is its own sentence, in Canada's words where Canada wrote one (got %r / %r)"
                  % (c3[0]["brief"], c3[1]["brief"])))

# --- the sixth pass (2026-10-17) -----------------------------------------------------------
# Item 1: Canada states the call on Colombia's border-area exceptions once,
# in its first sentence ("…, with exclusions where you should avoid
# non-essential travel:"); the brief and full named Florencia, Popayan, the
# Chocó towns, Cúcuta and the Ipiales crossing and never said it, so the
# cities read as let off entirely. Those words lead every form that names
# one, behind Canada's words for the area (seventh pass): full always, the
# brief within BRIEF_NAMES, each exception named in Canada's order while it
# fits and starred where it doesn't; the line, which flags them all, is as
# it was.
XL = "with exclusions where you should avoid non-essential travel"
COA = "the following departments and border areas, "
COB = ("Arauca; Caquetá (except the city of Florencia); Cauca (except the city of Popayan); Cesar, in the municipalities of González "
       "and Río de Oro; Chocó (except the towns of Bahía Solano, Capurganá, Nuquí); within 50 km of the border with Venezuela (except "
       "the city of Cúcuta); within 100 km of the border with Panama; ")
cobr = block("co", "Border areas")
xleads = [(iso, r["t"], analyzed(iso, r)["xlead"]) for iso, r in lines if analyzed(iso, r)["xlead"]]
results.append(ok(xleads == [("co", "Border areas - Avoid all travel", XL)]
                  and cobr["full"] == COA + XL + ": " + COB + "within 50 km of the border with Ecuador (except the border crossing at "
                                           "Ipiales); Norte de Santander (except the city of Cúcuta); the Port of Tumaco and the city of Buenaventura"
                  and cobr["brief"] == COA + XL + ": " + COB.replace("Chocó (except the towns of Bahía Solano, Capurganá, Nuquí)", "Chocó*")
                  + "within 50 km of the border with Ecuador*; Norte de Santander*; the Port of Tumaco and the city of Buenaventura"
                  and len(cobr["brief"]) <= W.BRIEF_NAMES and cobr["line"] == co1 and XL not in cobr["line"],
                  "Colombia's border areas: Canada's 'with exclusions where you should avoid non-essential travel' leads full and the "
                  "brief behind 'the following departments and border areas', the brief's Chocó, Ecuador band and Norte de Santander "
                  "starred to fit it; the line flags them, unchanged "
                  "(first-sentence calls: %s; got %r / %r)" % (xleads, cobr["brief"], cobr["full"][:80])))
xs = "<p>Avoid all travel to the following areas due to x, with exclusions where you should avoid non-essential travel:</p>"
xp = ["Alphaland, excluding the city of Alpha", "Gammaland, excluding the town of Gamma", "Deltaland, excluding the port of Delta", "Betaland"]
x_short = W._regional("Border areas - Avoid all travel", xs + ul(xp[:1] + xp[3:]), 1)
x_star = W._regional("Border areas - Avoid all travel", xs + ul(pad + xp + ["the southern frontier district " + "y" * 60]), 1)
x_flag = W._regional("Border areas - Avoid all travel", xs + ul(pad + xp + ["the southern frontier district " + "y" * 150]), 1)
x_drop = W._regional("Border areas - Avoid all travel", xs.replace("avoid non-essential travel", "exercise a high degree of caution")
                     + ul(xp[:1] + xp[3:]), 1)
x_hard = W._regional("Border areas - Avoid non-essential travel", xs.replace("Avoid all travel", "Avoid non-essential travel")
                     .replace("avoid non-essential travel:", "avoid all travel:") + ul(pad + xp + ["the southern frontier district " + "y" * 150]), 1)
x_hB = W._analyze("Border areas - Avoid non-essential travel", xs.replace("Avoid all travel", "Avoid non-essential travel")
                  .replace("avoid non-essential travel:", "avoid all travel:") + ul(xp), 1)
XA = "the following areas, "
results.append(ok(x_short["line"] == x_short["brief"] == x_short["full"] == XA + XL + ": Alphaland (except the city of Alpha); Betaland"
                  and x_star["brief"].startswith(XA + XL + ": the long northern") and len(x_star["brief"]) <= W.BRIEF_NAMES
                  and "; Alphaland (except the city of Alpha); Gammaland*; Deltaland*; Betaland; the southern" in x_star["brief"]
                  and x_star["full"].startswith(XA + XL + ": ") and "Deltaland (except the port of Delta)" in x_star["full"] and XL not in x_star["line"]
                  and XL not in x_flag["brief"] and "; Alphaland*; Gammaland*; Deltaland*; Betaland; " in x_flag["brief"]
                  and x_drop["brief"] == "Alphaland (except the city of Alpha); Betaland"
                  and x_drop["full"].startswith(XA + "with exclusions where you should exercise a high degree of caution: ")
                  and not W._relief(x_hB, "the city of Alpha") and W._relief(x_hB, "the city of Alpha where you should exercise a high degree of caution")
                  and x_hard["brief"].startswith(XA + "with exclusions where you should avoid all travel: ")
                  and "Gammaland (except the town of Gamma); Deltaland (except the port of Delta)" in x_hard["brief"]
                  and not re.search(r"\*|parts excepted", x_hard["brief"] + x_hard["line"]),
                  "a call Canada states once for its exceptions leads every form naming one: whole where it fits, each starred "
                  "where it doesn't, in Canada's order, none for flags alone, shortened only as an exception's own call is (the country's level), and a "
                  "stricter one keeps the exceptions from reading as let off (got %r / %r / %r)"
                  % (x_star["brief"][-120:], x_flag["brief"][-80:], x_hard["brief"][:80])))

# Item 2: a brief never leaves out a stricter exception — Tanzania's said
# "Portion of Mtwara Region south of the A19 highway (parts excepted)", nothing
# of the 10 km band where Canada advises avoiding all travel, and its tag read
# as more let off. The block as the line says it, the heading for its area,
# where that fits BRIEF_NAMES; else the tag on the heading for what lets a
# part off and the stricter one in Canada's words after it.
tzb = block("tz", "Portion of Mtwara")["brief"]
miss = [(iso, r["t"][:30]) for iso, r in lines for e in analyzed(iso, r)["extras"]
        if e["k"] == "except" and not W._relief(analyzed(iso, r), e["t"]) and W._shorten(e["t"], analyzed(iso, r)["cx"]) not in r["brief"]]
results.append(ok(tzb == "Portion of Mtwara Region south of the A19 highway. This advisory excludes the areas within 10 km from the border "
                         "with Mozambique, where you should avoid all travel. This advisory also excludes Mtwara City"
                  and not miss and len(tzb) <= W.BRIEF_NAMES,
                  "brief Tanzania: its stricter 10 km band in Canada's words, Mtwara City named after it, no tag; every brief "
                  "carries its block's stricter exceptions (left out: %s; got %r)" % (miss, tzb)))
EZ = ("<p>Avoid non-essential travel to the area between the Zeta highway and the border with Omega in the Eta Region, due to x.</p>"
      "<p>This advisory excludes the areas within 10 km from the border with Omega, where you should avoid all travel.%s</p>")
ETA = " This advisory also excludes Eta City where you should exercise a high degree of caution."
EZH = "Portion of Eta Region south of the Zeta highway - Avoid non-essential travel"
BAND = "the areas within 10 km from the border with Omega, where you should avoid all travel"
z1 = W._regional(EZH, EZ % ETA, 1)["brief"]
z2 = W._regional(EZH, EZ % ETA.replace("Eta City", "Eta City" + " and the long winding coast road along the old northern railway" * 7), 1)["brief"]
z3 = W._regional(EZH, EZ % "", 1)["brief"]
z4 = W._regional("Regional advisory - Avoid non-essential travel", EZ % ETA, 1)
z5 = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                 + ul(["Placename number %d in the very long named northern district of the region" % i for i in range(8)])
                 + "<p>This advisory excludes " + BAND + ".</p>", 1)["brief"]
z6 = W._regional("Regional advisory - Avoid non-essential travel", "<p>Avoid non-essential travel to the following areas due to x:</p>"
                 + ul(pad + ["Esmeraldas, excluding within 20 km of the border with Colombia where you should avoid all travel",
                             "Alphaland, excluding the city of Alpha", "the southern frontier district " + "y" * 120]), 1)["brief"]
results.append(ok(z1 == "Portion of Eta Region south of the Zeta highway. This advisory excludes " + BAND + ". This advisory also excludes Eta City"
                  and z2 == "Portion of Eta Region south of the Zeta highway (parts excepted). This advisory excludes " + BAND
                  and z3 == "Portion of Eta Region south of the Zeta highway, except " + BAND
                  and z4["brief"] == z4["line"] and BAND in z4["brief"]
                  and z5.endswith(", and 3 more. This advisory excludes " + BAND) and len(z5) <= W.BRIEF_NAMES
                  and "; Esmeraldas (except within 20 km of the border with Colombia where you should avoid all travel); Alphaland*; " in z6,
                  "brief: a stricter exception never left out — a heading's as the line says it, else after the heading's tag; a "
                  "generic block's with it; a list's kept before its places are counted; a place's said, never bare or starred "
                  "(got %r / %r / %r / %r)" % (z1, z2, z5[-100:], z6[-160:])))

# --- the seventh pass (2026-10-17) ---------------------------------------------------------
# Canada's words for the exceptions' call opened Colombia's brief and full
# ("Avoid all travel: with exclusions where you should avoid non-essential
# travel: Arauca; …"), and the list after their colon read as the
# exclusions — Arauca, the Panama band, Tumaco and Buenaventura as places
# Canada lowers — as a list after "where you should <call>:" is Karachi's
# exceptions. Before a list they go behind Canada's words for the area
# ("the following departments and border areas"); with no list, in place of
# the word that opens the first exception they govern, never before what the
# block includes.
def xl_at(B, form):
    """Where a form says the lead words: "list" behind Canada's area words,
    "exc" right before an exception, "" nowhere, or the bad spot."""
    x = B["xlead"].lower()
    i = form.lower().find(x)
    if i < 0:
        return ""
    after = form[i + len(x):]
    if not after.startswith(": "):
        return "bad: %r" % form[i:i + len(x) + 30]
    if form[:i] == W._xanchor(B) + ", ":
        return "list"
    return "exc" if not [it for g in B["groups"] for it in g["items"]] else "bad: %r" % form[:i + len(x) + 2]


xl_mirror = [(iso, r["t"], f, xl_at(analyzed(iso, r), r[f])) for iso, r in lines if analyzed(iso, r)["xlead"] for f in ("line", "brief", "full")]
ETA_I = ("<p>Avoid non-essential travel to the Eta Region, with exceptions where you should avoid all travel.</p><p>This advisory includes "
         "the town of Iota.</p><p>This advisory excludes the coastal strip of Kappa.</p>")
eta_i = W._regional("Eta Region - Avoid non-essential travel", ETA_I, 1)
eta_iB = W._analyze("Eta Region - Avoid non-essential travel", ETA_I, 1)
x_shB = W._analyze("Border areas - Avoid all travel", xs + ul(xp[:1] + xp[3:]), 1)
results.append(ok([w for _, _, _, w in xl_mirror] == ["", "list", "list"] and cobr["brief"].startswith(COA + XL + ": Arauca; ")
                  and all(xl_at(x_shB, x_short[f]) == "list" for f in ("line", "brief", "full"))
                  and eta_i["line"] == eta_i["brief"] == eta_i["full"] == "the Eta Region, including the town of Iota, with exceptions where you "
                                                                        "should avoid all travel: the coastal strip of Kappa"
                  and all(xl_at(eta_iB, eta_i[f]) == "exc" for f in ("line", "brief", "full")),
                  "lead call: behind Canada's words for the area before a list (Colombia's 'the following departments and border "
                  "areas'), never opening a form with the places after its colon; with no list right before the exception it governs, "
                  "never before what the block includes (got %s / %r)" % (xl_mirror, eta_i["line"])))

# Where only some places an exception lists carry their own call, the rest
# take the block's: "the towns of: Bahia; Nuqui, where you should exercise a
# high degree of caution" said Bahia let off entirely, full too.
PARTS = ("<p>Avoid all travel to the following areas due to x, with exclusions where you should avoid non-essential travel:</p><ul><li>Arauca"
         "</li><li>Chocoland, excluding the towns of:<ul><li>Bahia</li><li>Nuqui, where you should exercise a high degree of caution</li></ul>"
         "</li></ul>")
x_parts = W._regional("Border areas - Avoid all travel", PARTS, 1)
NQ = "Nuqui, where you should exercise a high degree of caution"
results.append(ok(x_parts["full"] == x_parts["line"] == XA + XL + ": Arauca; Chocoland (except the towns of Bahia; " + NQ + ")"
                  and x_parts["brief"] == XA + XL + ": Arauca; Chocoland (except the towns of Bahia, Nuqui)"
                  and W._governed("the towns of", [{"t": "Bahia"}, {"t": NQ}]) and not W._governed("the towns of", [{"t": NQ}])
                  and not W._governed("the city of Alpha where you should exercise a high degree of caution"),
                  "lead call: an exception's list where only some places carry a call of their own takes Canada's words for the rest "
                  "(got %r / %r)" % (x_parts["full"], x_parts["brief"])))

# An exception stricter only by the lead call is said after those words on
# every path that says the block's stricter exceptions alone: _line's last
# resort, the brief that falls back to it, a named heading's tag route —
# ", except the coastal strip of Kappa" read as let off.
LONGA = ("<p>Avoid non-essential travel to " + "the area between the Zeta highway and the border with Omega " + "and the old northern "
         "railway corridor " * 12 + ", with exceptions where you should avoid all travel.</p><p>This advisory excludes the coastal strip of "
         "Kappa.</p>")
x_long = W._regional("Regional advisory - Avoid non-essential travel", LONGA, 1)
KAP = ", with exceptions where you should avoid all travel: the coastal strip of Kappa"
x_tag = W._regional("Eta Region - Avoid non-essential travel", ETA_I.replace("the town of Iota", "the town of Iota" + " and the long winding "
                    "coast road along the old northern railway" * 7).replace("Kappa.</p>", "Kappa.</p><p>This advisory also excludes Eta City "
                    "where you should exercise a high degree of caution.</p>"), 1)
results.append(ok(x_long["line"].endswith("..." + KAP) and len(x_long["line"]) <= W.LINE_CAP
                  and x_long["brief"].endswith("..." + KAP) and len(x_long["brief"]) <= W.BRIEF_NAMES and x_long["full"].endswith(KAP)
                  and x_tag["brief"].startswith("Eta Region (parts excepted), including the town of Iota and the long")
                  and x_tag["brief"].endswith(". With exceptions where you should avoid all travel: the coastal strip of Kappa")
                  and len(x_tag["brief"]) <= W.BRIEF_NAMES,
                  "lead call: an exception stricter only by it comes after Canada's words for it on the last-resort line, the brief "
                  "that falls back to it and a heading's tag route (got %r / %r / %r)" % (x_long["line"][-90:], x_long["brief"][-90:],
                                                                                          x_tag["brief"][-90:])))

# A block whose places and exceptions fit BRIEF_CAP without the lead words
# keeps the line's form (_names named none of what Canada excepts from the
# whole block: the city of Zed), and the block's star always has a heading:
# Canada's words for its area where the block has none, never the last place
# ("Caqueta (except the city of Florencia)*" read as more of Caqueta let off).
ZED = "<p>This advisory also excludes the city of Zed.</p>"
x_zed = W._regional("Border areas - Avoid all travel", xs + ul(["Arauca", "Caqueta, excluding the city of Florencia"]) + ZED, 1)
x_zst = W._regional("Border areas - Avoid all travel", xs + ul(pad + ["Arauca", "Caqueta, excluding the city of Florencia", "Gammaland, "
                    "excluding the town of Gamma and " + "y" * 200, "the southern frontier district " + "y" * 150]) + ZED, 1)
x_zno = W._regional("Border areas - Avoid all travel", xs.replace(", with exclusions where you should avoid non-essential travel", "")
                    + ul(pad + ["Arauca", "Caqueta, excluding the city of Florencia", "the southern frontier district " + "y" * 230]) + ZED, 1)
results.append(ok(x_zed["brief"] == x_zed["line"] == XA + XL + ": Arauca; Caqueta (except the city of Florencia) — except the city of Zed"
                  and x_zst["brief"].startswith("the following areas*: ") and "; Caqueta*; Gammaland*; the southern" in x_zst["brief"]
                  and not x_zst["brief"].endswith("*") and len(x_zst["brief"]) <= W.BRIEF_NAMES
                  and x_zno["brief"].startswith("the following areas*: ") and not x_zno["brief"].endswith("*")
                  and block("eg", "The Western desert")["brief"].startswith("The Western desert and Libyan border area*: "),
                  "brief: a short lead-call block keeps the line's form (the city of Zed named); the block's star on Canada's words for "
                  "its area, never the last place (got %r / %r / %r)" % (x_zed["brief"], x_zst["brief"][:60], x_zno["brief"][-60:])))

# --- text ----------------------------------------------------------------------------
ugn = next(m.group(2) for m in H3.finditer(feed("ug")["data"]["eng"]["advisories"]) if "Ebola" in m.group(1))
ugt = W._plain_text(W._body(ugn))
results.append(ok("Useful links" not in ugt and "quarantine for 21 days" in ugt,
                  "text: a block's 'Useful links' list is navigation, left out (Uganda's Ebola notice)"))
mxt = block("mx", "Regional Advisory")["text"]
results.append(ok(all(s in mxt for s in ("Chiapas", "Zacatecas, excluding the city of Zacatecas", "◦ the area around Lake Chapala")) and len(mxt) <= W.TEXT_CAP,
                  "text: Mexico's whole block, sub-items marked, within %d characters (%d)" % (W.TEXT_CAP, len(mxt))))
results.append(ok("Natural disasters and climate" not in block("mx", "West-central")["text"],
                  "text: a paragraph that only links to another section of Canada's page is left out"))
long_html = "<h3>Somewhere - Avoid all travel</h3><p>Avoid all travel to the following areas due to x:</p><ul>" + "".join(
    "<li>Place %d is a long name that goes on for a while. And then a second sentence about it.</li>" % i for i in range(60)) + "</ul>"
lt = W.regional_blocks(long_html, "Nowhere")[0]["text"]
results.append(ok(len(lt) <= W.TEXT_CAP and lt.endswith("…"), "text: cut at a line or sentence near %d characters and marked (got %d)" % (W.TEXT_CAP, len(lt))))

# --- latent shapes the feed doesn't have today ------------------------------------------------
# An exclusion inside an exception is never shortened (its aside put back
# under the block's call would read as excepted); a paragraph after an
# unclosed list or bare <li>s is a sentence, not one more place.
f5h = ("<h3>Foo - Avoid all travel</h3><p>Avoid all travel to Foo, with the exception of the following areas where you should exercise a high degree of caution:</p><ul>"
       "<li>District of Bar, excluding the town of Baz (and the coastal road leading there)</li>%s</ul>")
f5 = [W.regional_blocks(f5h % "".join("<li>Some long excepted place number %d with a long name here</li>" % i for i in range(n)), "Nowhere", 1)[0]["line"]
      for n in (6, 2)]
results.append(ok("parts of District of Bar;" in f5[0] and "District of Bar (except the town of Baz (and the coastal road leading there))" in f5[1]
                  and not any("Baz)" in x for x in f5),
                  "an exclusion from an exception is never shortened: short of room the exception is 'parts of' it, else said with "
                  "its exclusion whole (got %r / %r)" % (f5[0][:90], f5[1][:150])))
f6 = [W.regional_blocks("<h3>Foo - Avoid all travel</h3><p>Avoid all travel to the following areas due to x:</p>" + h
                        + "<li>A</li><li>B</li><p>This advisory excludes C where you should exercise a high degree of caution.</p>", "Nowhere", 1)[0] for h in ("", "<ul>")]
results.append(ok(all(r["excepts"] == ["C where you should exercise a high degree of caution"] and [i["t"] for i in r["items"]] == ["A", "B"] for r in f6),
                  "an unclosed list or bare <li>s end at the next paragraph: its 'This advisory excludes' is an exception (got %s)" % [r["line"] for r in f6]))

# --- placeholders, the cap, the API's keys -------------------------------------------------
ph_html = "<h3>[info alert heading]</h3><p>[description of event]</p><h3>Real - Avoid all travel</h3><p>Avoid all travel to Real due to y.</p>"
results.append(ok([r["t"] for r in W.regional_blocks(ph_html, "Nowhere")] == ["Real - Avoid all travel"], "GAC's [placeholder] records are skipped"))
many = {"data": {"eng": {"name": "Nowhere", "url-slug": "nowhere", "advisories": "".join(
    "<h3>Area %d - Avoid all travel</h3><p>Avoid all travel to area %d due to z.</p>" % (i, i) for i in range(15))}}}
err = io.StringIO()
with redirect_stderr(err):
    capped = W.from_feed("zz", many)
results.append(ok(len(capped["regional"]) == W.REGIONAL_CAP and "15 regional blocks" in err.getvalue(),
                  "more than %d blocks: the first %d kept, and logged (%r)" % (W.REGIONAL_CAP, W.REGIONAL_CAP, err.getvalue().strip())))
keys_ok = all({"iso", "source", "link", "watchouts", "regional"} <= set(o) for o in OUT.values()) and all(
    isinstance(r["t"], str) and isinstance(r["lead"], str) and isinstance(r["regions"], list) and all(isinstance(x, str) for x in r["regions"])
    and {"call", "line", "full", "brief", "text", "items", "excepts", "includes"} <= set(r) for _, r in lines)
results.append(ok(keys_ok, "API: iso, source, link, watchouts and regional[].t/.lead/.regions as before, call/line/full/brief/text/items/excepts/includes added"))
# full is the block uncut: no "and N more" and none of the line's shortest
# forms ("(parts excepted)", "parts of" an exception), and the line itself
# wherever the line is the whole block.
uncut = [(iso, r["t"][:30]) for iso, r in lines if r["call"].lower().startswith("avoid") and (
         re.search(r"and \d+ more|\(parts excepted\)|except (?:the following \w+: )?parts of\b", r["full"])
         or (analyzed(iso, r)["L"] and r["full"] != W._compose(analyzed(iso, r), "full")))]
pkf = block("pk", "Regional advisory")["full"]
results.append(ok(not uncut and block("et", "Border areas")["full"] != block("et", "Border areas")["line"]
                  and "Wagah (which is currently closed) and the Grand Trunk Road" in pkf and "the Kartarpur Corridor (which is intermittently open)" in pkf
                  and "Haripur and Abbottabad districts where you should exercise a high degree of caution" in pkf,
                  "full: the block uncut for the guide's AI prompt, in Canada's words — no aside or call shortened away (Pakistan's Wagah "
                  "'(which is currently closed)') (wrong: %s)" % uncut))
results.append(ok(block("pk", "Regional advisory")["regions"][:2] == ["Pakistan-administered Kashmir", "the province of Balochistan"]
                  and OUT["il"]["link"] == "https://travel.gc.ca/destinations/israel-and-palestine",
                  "regions keep today's meaning (the first list's top level), link the travel.gc.ca page"))
results.append(ok(block("ke", "Border with Somalia")["lead"] == "Avoid all travel to Mandera, Wajir, Garissa and Lamu counties bordering Somalia, due to a risk of terrorist attacks, kidnapping and armed attacks."
                  and len(block("eg", "Northern part of the Governorate")["lead"]) > 120 and "St. Catherine" in block("eg", "Northern part of the Governorate")["lead"],
                  "lead: the whole first sentence, not cut at 200 or at 'St.'"))

# --- the server's stand-in and app.js draw the same words -----------------------------------
APP = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()


def js_fn(name):
    m = re.search(r"^function %s\(.*?^\}" % name, APP, re.M | re.S)
    return m.group(0) if m else ""


m = re.search(r"^const esc = .*?;$", APP, re.M | re.S)
ESC = (m.group(0) if m else "") + "\n"
plain = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h).replace("&amp;", "&").replace("&#x27;", "'").replace("&#39;", "'")
                         .replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")).strip()
pick = ["il", "th", "ke", "mx", "pk", "co", "gt", "eg"]
prog = ESC + js_fn("watchoutsBlockHTML") + "\nconst W = %s;\nconst out = {};\nfor (const c in W) out[c] = watchoutsBlockHTML(W[c]).reg;\nprint(JSON.stringify(out));" % json.dumps(
    {iso: dict(OUT[iso], watchouts=[]) for iso in pick})
try:
    js = json.loads(subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30).stdout)
except Exception:
    js = {}
same, tips = [], []
for iso in pick:
    srv = "".join(re.findall(r'<span class="woreg">.*?</span>(?=<span class="woreg">|<details|$)', guide_sizers._watchouts(dict(OUT[iso], watchouts=[]), 1)))
    same.append(plain(js.get(iso, "x")) == plain(srv) and plain(srv))
    tips.append(all(("data-tip=\"" + "Global Affairs Canada&#39;s full text:") in js.get(iso, "") for _ in [0])
                and js.get(iso, "").count("data-tip=") == len(OUT[iso]["regional"]))
results.append(ok(all(same), "guide_sizers draws the same 📍 words as app.js's watchoutsBlockHTML (%s)" % dict(zip(pick, map(bool, same)))))
results.append(ok(all(tips), "app.js: each 📍 line carries an ⓘ whose tip is Global Affairs Canada's full text"))
il_js = plain(js.get("il", ""))
results.append(ok("Avoid all travel: Palestine. This advisory excludes the following roads" in il_js and "Highway 1; Route 90" in il_js
                  and "parts excepted" not in il_js, "app.js renders the line (Israel), not the older reader's form (got %r)" % il_js[:160]))
old = {"watchouts": [], "regional": [{"t": "PALESTINE - AVOID ALL TRAVEL", "lead": "Avoid all travel to Palestine due to x.", "regions": ["Highway 1"]}]}
prog = (ESC + "\n".join(js_fn(n) for n in ("unshout", "avoidLead", "avoidText", "watchoutsBlockHTML"))
        + "\nconst AVOID_GENERIC = /^(regional advisory|border (areas?|regions?))$/i;\nprint(JSON.stringify(watchoutsBlockHTML(%s).reg));" % json.dumps(old))
try:
    fb = json.loads(subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30).stdout)
except Exception:
    fb = ""
results.append(ok("Avoid all travel</b>: Palestine" in fb and "data-tip" not in fb,
                  "app.js: a reply without line (cached before) takes the older reader (got %r)" % fb[:120]))

# --- caching (the network stubbed) -----------------------------------------------------------
calls = []


class HTTPErr(Exception):
    def __init__(self, code):
        self.code = code


def stub(answers):
    def f(url):
        calls.append(url)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    return f


real, canada.takers = canada.rates.fetch_json, (W,)
try:
    W._cache.clear()
    canada.rates.fetch_json = stub([feed("ke")])
    a = W.get_watchouts("KE")
    b = W.get_watchouts("ke")
    results.append(ok(a == b and len(calls) == 1 and a["regional"] and W.cached("KE") == a, "an answer is kept and served by cached()"))
    W._cache["ke"] = (time.time() - canada.LIST_TTL - 1,) + W._cache["ke"][1:]
    c, old = W.lookup("ke")
    results.append(ok({k: v for k, v in c.items() if k != "as_of"} == a and c["as_of"] and old and len(calls) == 1 and "KE" in canada._wanted,
                      "one nothing says is current is served at once, with its day, and asked for in the background"))
    W._cache.clear()
    canada.rates.fetch_json = stub([HTTPErr(429)])
    d = W.get_watchouts("ug")
    results.append(ok(d["regional"] == [] and d["failed"] and W.cached("ug") is None
                      and 0 < W._retry_at["ug"] - time.time() <= W.FAIL_TTL and W.get_watchouts("ug") == d,
                      "a failure with nothing in hand is an empty answer remembered only FAIL_TTL (a 429 included)"))
    canada.rates.fetch_json = stub([HTTPErr(404)])
    e = W.get_watchouts("eh")
    results.append(ok(e["regional"] == [] and "failed" not in e and "eh" in W._cache, "a country the feed lacks (404) is an empty answer, kept"))
finally:
    canada.rates.fetch_json, canada.takers = real, ()
    W._cache.clear()
    W._retry_at.clear()
    canada._wanted.clear()

print("\n%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
