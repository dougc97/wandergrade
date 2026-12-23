"""Server-side rendering for per-country Travel Guide pages (SEO).

Every country gets a real URL (/guide/<slug>) whose HTML the server fills in
with country-specific <title>/meta/canonical and a crawlable content block
(best months, things to do with their insight sentences, what's in season,
visa). The SPA then hydrates on top — app.js removes the SSR block (#ssrGuide)
once it renders the interactive guide, so users never see it twice.

All content is read from the same JSON the frontend uses, plus one dated
snapshot (the guide-facts document, fxtracker/guide_facts.py) for the two
figures only WanderGrade answers — the price level against the US and the US
State Dept advisory — so a guide's title and snippet can say what the page is
actually for. The server recomputes that document once a day from its own
cached rates and advisories, and render() reads whichever copy is current via
guide_facts.get_doc(): it never calls a live API itself, so the HTML (which is
edge-cached) moves once a day, not with every rates blip.
"""

import datetime
import html
import json
import os
import re
import sys

from . import avoid_marks, flightvalue, guide_facts, guide_sizers, picks, pricelevel

PUBLIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public")
SITE = "https://wandergrade.com"
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
       "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Spelled out for prose. Every search that reaches these pages is some form of
# "best time to visit <country>", and people type "December", not "Dec" — the
# abbreviations were fine as chip labels and invisible as body copy.
MON_FULL = ["January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December"]


def _join_and(items):
    """a, b and c — reads as a sentence rather than a data dump."""
    items = list(items)
    if len(items) <= 1:
        return items[0] if items else ""
    return "%s and %s" % (", ".join(items[:-1]), items[-1])

_data = None


def _load():
    global _data
    if _data is not None:
        return _data

    def j(name):
        with open(os.path.join(PUBLIC, name), encoding="utf-8") as f:
            return json.load(f)

    slugs = j("slugs.json")            # slug -> iso
    try:
        og = j("og-images.json")       # iso -> hero photo URL (optional)
    except OSError:
        og = {}
    # No guide-facts here: this cache lives as long as the process, and that
    # document is replaced daily (see _doc()).
    _data = {
        "slugs": slugs,
        "iso2slug": {iso: s for s, iso in slugs.items()},
        "names": j("country-names.json"),  # iso -> name
        "acts": j("activities.json"),
        "clim": j("climate.json"),
        "visa": j("visa.json"),
        "og": og,
    }
    return _data


# Names that read wrong bare inside a sentence or question ("Is Bahamas cheap to
# visit?", "Things to do in United States"). app.js NAME_THE is the same set:
# change them together (scripts/test_guide_meta.py holds the two equal). Labels
# ("Bahamas: local prices…", "Bahamas Travel Guide") and the h1 keep the bare name.
THE = {"BS", "PH", "NL", "AE", "GB", "US", "DO", "GM", "SB", "FO", "FK", "CF", "CG", "IM", "TF"}


def name_in_text(iso):
    """The country's name as it sits inside a sentence: "the Bahamas", "Japan"."""
    n = _load()["names"].get(iso, iso)
    return "the " + n if iso in THE else n


def activities(iso):
    """The country's activities.json entry (its hazards size the weather
    chart's stand-in, guide_sizers.chart)."""
    return _load()["acts"].get(iso) or {}


def iso_for_slug(slug):
    """ISO-2 for a URL slug, or None if it isn't a known country."""
    return _load()["slugs"].get(slug)


# ---- the guide's h1 ------------------------------------------------------------
# app.js flagEmoji/SPECIAL_FLAGS: England, Scotland and Wales are Unicode tag
# sequences, every other guide a regional-indicator pair.
_SUBDIV = {"GB-ENG": "gbeng", "GB-SCT": "gbsct", "GB-WLS": "gbwls"}


def flag_emoji(iso):
    if iso in _SUBDIV:
        return "\U0001F3F4" + "".join(chr(0xE0000 + ord(c)) for c in _SUBDIV[iso]) + "\U000E007F"
    if re.fullmatch(r"[A-Z]{2}", iso or ""):
        return "".join(chr(0x1F1E6 + ord(c) - 65) for c in iso)
    return "\U0001F30D"


def h1_topics(iso, doc=None):
    """'cost, safety & when to go' — only the topics this guide has data for:
    cost where the snapshot has a price figure (not Taiwan, Cuba, the US
    itself…), safety where it has an advisory (not Western Sahara or the French
    Southern Territories). app.js guideH1Text() reads the same two fields of
    guide-facts.json. Topics, never figures, so a stale snapshot claims nothing."""
    f = _facts(iso, doc)
    t = (["cost"] if f.get("pct") is not None else []) + (["safety"] if f.get("adv") else []) + ["when to go"]
    return t[0] if len(t) == 1 else "%s & %s" % (", ".join(t[:-1]), t[-1])


def h1_html(iso, doc=None):
    """The guide's one h1, the same markup as app.js guideH1Html(): it is served
    as #guideH1 itself and hydration leaves it alone (renderGuide compares
    textContent, so html.escape's &#x27; vs esc()'s &#39; doesn't matter). No
    figures — the client never waits on live data to draw it, and it can never
    contradict any. "<Country> travel" keeps the page's strongest heading on
    the query the titles no longer lead with; the name is green (.gname), as
    the country was in the old "Travel Guide — Japan" heading."""
    name = _load()["names"].get(iso, iso)
    return '<span aria-hidden="true">%s</span> <span class="gname">%s</span> travel: %s' % (
        flag_emoji(iso), html.escape(name), html.escape(h1_topics(iso, doc)))


# ---- the price level / advisory snapshot (fxtracker/guide_facts.py) -------------
# Each government's own words for its levels: app.js ADV_LVL_WORDS / DE_LVL_LABEL.
ADV_LVL_WORDS = {
    "us": ["Normal precautions", "Increased caution", "Reconsider travel", "Do not travel"],
    "ca": ["Normal security precautions", "High degree of caution",
           "Avoid non-essential travel", "Avoid all travel"],
}
DE_LVL_LABEL = {1: "No warning", 2: "Some regions", 4: "Travel warning"}
# app.js ADV_SRC_SHORT. Puerto Rico, the US itself, Guam and the Falklands are
# rated by Canada in the US feed's gaps: they are never called a US advisory.
ADV_SRC_SHORT = {"us": "US State Dept", "ca": "Global Affairs Canada", "de": "German Foreign Office"}
# Still guarded although the server recomputes the snapshot daily: if that
# stops landing (a feed down for months, the refresher off), the figures age
# out rather than being presented as current.
STALE_DAYS = 90
_stale_warned = None      # the snapshot date last warned about


def lvl_words(src, lvl):
    if src == "de":
        return DE_LVL_LABEL.get(lvl, "")
    w = ADV_LVL_WORDS.get(src) or ADV_LVL_WORDS["us"]
    return w[lvl - 1] if lvl and 1 <= lvl <= 4 else ""


def _doc():
    """The guide-facts document in force: the freshest of the server's daily
    recompute and the committed public/guide-facts.json (guide_facts.get_doc).
    Fetched per call and never cached here — the refresher replaces it in
    place, and a copy pinned in this module would keep yesterday's titles
    until a restart. A render takes it once and passes it down (doc=), so one
    page never mixes two documents."""
    return guide_facts.get_doc() or {}


def snapshot_asof(doc=None):
    """The snapshot's date, or None."""
    try:
        return datetime.date.fromisoformat(str((_doc() if doc is None else doc).get("_asof") or ""))
    except ValueError:
        return None


def snapshot_fresh(today=None, doc=None):
    """False once the snapshot is more than STALE_DAYS old: from then on every
    number and advisory clause drops out of the description and SSR lines
    (the title only ever asks a question, so it keeps its variant)."""
    global _stale_warned
    doc = _doc() if doc is None else doc
    a = snapshot_asof(doc)
    ok = bool(a) and ((today or datetime.date.today()) - a).days <= STALE_DAYS
    if not ok and doc and _stale_warned != a:
        _stale_warned = a
        print("WARNING: the guide facts are from %s (over %d days old) — guide pages dropped "
              "their price and advisory figures. The server's daily recompute isn't landing "
              "(see its [guide-facts] log lines; DEPLOY.md has the manual fallback)"
              % (a, STALE_DAYS), file=sys.stderr)
    return ok


def snapshot_expired_on(today=None, doc=None):
    """The first day past STALE_DAYS (the day every guide dropped its figures),
    once that day has come; else None. The sitemap dates that change."""
    a = snapshot_asof(doc)
    if not a:
        return None
    d = a + datetime.timedelta(days=STALE_DAYS + 1)
    return d if d <= (today or datetime.date.today()) else None


def snapshot_changed(iso, doc=None):
    """The day this guide's snapshot entry last changed ("m", kept by
    guide_facts.date_entries), or "" — the guide's sitemap <lastmod>."""
    return str(_facts(iso, doc).get("m") or "")[:10]


def _facts(iso, doc=None):
    return (_doc() if doc is None else doc).get(iso) or {}


def _mon_year(d, full=False):
    return ("%s %d" % ((MON_FULL if full else MON)[d.month - 1], d.year)) if d else ""


def _band_q(f):
    """"Cheap" or "Expensive": which question the title asks. "a bit cheaper"
    (75-90%, review #20) still asks "Cheap": whether those 16 titles should
    stop asking it waits on Search Console (review #20 option b)."""
    return "Cheap" if f.get("band") in ("cheap", "very cheap", "a bit cheaper") else "Expensive"


def _months_ranges(best):
    """December–February and July: runs of 3+ months as a range (wrapping
    December into January). Description only — it is a length rung."""
    s = sorted(set(m for m in best if 1 <= m <= 12))
    runs = []
    for m in s:
        if runs and m == runs[-1][-1] + 1:
            runs[-1].append(m)
        else:
            runs.append([m])
    if len(runs) > 1 and runs[0][0] == 1 and runs[-1][-1] == 12:
        runs[0] = runs.pop() + runs[0]
    out = []
    for r in runs:
        if len(r) >= 3:
            out.append("%s–%s" % (MON_FULL[r[0] - 1], MON_FULL[r[-1] - 1]))
        else:
            out.extend(MON_FULL[m - 1] for m in r)
    return _join_and(out)


TITLE_MAX = 60
DESC_MAX = 155

# A second name people search a country by, given once in its description:
# "Turkey (Türkiye)". The name stays Turkey everywhere else — the title, the
# h1, country-names.json and the footer index on every guide (Doug, 2026-10).
ALSO_NAMED = {"TR": "Türkiye"}


# The cost clause after the question, longest first. "Costs", not "Prices":
# "<country> travel cost" is the query, and it is a character shorter. "Travel"
# is added only where it fits without dropping a clause the shorter rung keeps
# — never at the price of "vs US", the comparison only this site makes.
_COST_TAILS = [" Travel Costs vs US, Safety & Best Time", " Costs vs US, Safety & Best Time",
               " Travel Costs vs US & Best Time", " Costs vs US & Best Time",
               " Travel Costs vs US", " Costs vs US", ""]


# The fallback for the Search Console check of 9 November 2026: if the 4 October
# retitle (449496e) cost the guides their "best time to visit X" positions,
# TITLE_BEST_TIME puts that phrase back at the head of the title, followed by
# what the question titles carry, in the TITLE_MAX ladder. Off, nothing changes;
# TITLE_BEST_TIME_ONLY (a set of ISO codes) limits it to those guides. A Level 4
# guide keeps "Is X Safe to Visit?": the site sells no trips there. Turning it
# on: re-word guide-facts.json's titles with scripts/retitle_guide_facts.py.
# On for three guides only, Doug's call of 5 November 2026 after the Search
# Console read: the Dominican Republic, Morocco and the Isle of Man lost their
# "best time to visit" positions and show little or no "cheap" demand; every
# other guide keeps its value title.
TITLE_BEST_TIME = True
TITLE_BEST_TIME_ONLY = frozenset({"DO", "MA", "IM"})
_BEST_TIME_TAILS = {
    "cost": [": Weather, Costs vs US & Safety", ": Weather & Costs vs US", ": Weather & Costs", ""],
    "safety": [": Weather & Travel Advisory", ": Weather & Safety", ""],
    "guide": [": Weather & Things to Do", ": Weather", ""],
}


def best_time_title_on(iso, f):
    return (TITLE_BEST_TIME and (TITLE_BEST_TIME_ONLY is None or iso in TITLE_BEST_TIME_ONLY)
            and f.get("adv") != 4)


def _title(iso, f):
    """A question nobody else's page answers. Never a number or a level: a stale
    snapshot can only change which question is asked, and a question claims
    nothing. Level 3 and 4 countries are asked "safe?" (the query people type
    about them); Level 4 is never asked "cheap?". The first rung that fits
    TITLE_MAX wins; long names drop clauses, never letters."""
    n = _load()["names"].get(iso, iso)
    nt = name_in_text(iso)
    adv, has_p = f.get("adv"), f.get("pct") is not None
    if best_time_title_on(iso, f):
        kind = "safety" if adv == 3 and not has_p else "cost" if has_p else "guide"
        ladder = ["Best Time to Visit %s%s" % (nt, t) for t in _BEST_TIME_TAILS[kind]]
    elif adv == 4 or (adv == 3 and not has_p):
        rest = " Travel Advisory, Costs & Weather" if has_p else " Travel Advisory & Weather"
        ladder = ["Is %s Safe to Visit?%s" % (nt, rest),
                  "Is %s Safe to Visit? Travel Advisory" % nt,
                  "Is %s Safe to Visit?" % nt]
    elif has_p:
        if adv == 3:
            head = ("Is %s Safe & Cheap to Visit?" if _band_q(f) == "Cheap" else "Is %s Safe to Visit?") % nt
            tails = [t for t in _COST_TAILS if "Safety" not in t]   # the question asks it
        else:
            head = "Is %s %s to Visit?" % (nt, _band_q(f))
            tails = _COST_TAILS
        ladder = [head + t for t in tails]
    else:
        ladder = ["%s Travel Guide: Best Time to Visit & Things to Do" % n,
                  "%s Travel Guide: Best Time to Visit" % n,
                  "%s Travel Guide" % n]
    for t in ladder:
        if len(t) <= TITLE_MAX:
            return t
    return ladder[-1]


def _adv_src(f):
    """'US State Dept' / 'US State Dept (United Kingdom advisory)'."""
    src = ADV_SRC_SHORT.get(f.get("src"), ADV_SRC_SHORT["us"])
    if f.get("advof"):
        src += " (%s advisory)" % _load()["names"].get(f["advof"], f["advof"])
    return src


def _desc(iso, f, asof):
    """The snippet: price level vs the US, the best months, the advisory —
    attributed and dated — then the curated summary if room is left. No letter
    grade: the overall grade moves with the month and the reader's priorities,
    so a meta letter would contradict the page most of the year."""
    d = _load()
    n = d["names"].get(iso, iso)            # the leading label: "Bahamas: local prices…"
    nt = name_in_text(iso)                  # inside a sentence: "Best weather in the Bahamas"
    c = d["clim"].get(iso) or {}
    curated = bool(c.get("curated"))
    acts = d["acts"].get(iso) or {}
    # The months the page names: without the one its own warning calls too hot
    # ("Best weather: June and September" for Jordan).
    best = guide_sizers.best_split(c, acts.get("hazards"))[0]
    summary = " ".join((acts.get("summary") or "").split())
    lvl = f.get("adv")
    src = f.get("src")
    has_p = f.get("pct") is not None

    def build(ranges=False, words=True, band=True, aka=True):
        # No "(very cheap)" beside "Do not travel": a bargain verdict is the
        # wrong thing to say about a place the government says to stay out of.
        band = band and lvl != 4
        # Each rung names the country once (P's label, else B's sentence):
        # there, and only there, the second name (ALSO_NAMED).
        n_, nt_ = (("%s (%s)" % (x, ALSO_NAMED[iso]) for x in (n, nt)) if aka and iso in ALSO_NAMED
                   else (n, nt))
        P = None
        if has_p:
            # A mandatory daily visitor fee (Bhutan's) in the band's place:
            # "very cheap" beside US$100 a night misled, as on the 💰 line.
            # In the 💰 line's words, and kept on every rung: a fact the price
            # is wrong without, not a verdict to drop for room (Bhutan's
            # curated months pushed the band rung, and the fee went with it).
            fee = visitor_fee(iso)
            word = fee_short(fee) if fee else (f.get("band") if band else None)
            extra = ([word] if word else []) + (
                ["%s-wide figure" % ("UK" if f.get("plof") == "GB" else d["names"].get(f["plof"], f["plof"]))]
                if f.get("plof") else [])
            P = "%s: local prices ≈ %d%% of the US%s." % (
                n_, f["pct"], (" (%s)" % "; ".join(extra)) if extra else "")
        B = None
        if best:
            mt = _months_ranges(best) if ranges else _join_and(MON_FULL[m - 1] for m in best)
            if P:
                B = ("Best months to visit: %s." if curated else "Best weather: %s.") % mt
            else:
                B = ("Best months to visit %s: %s." if curated else "Best weather in %s: %s.") % (nt_, mt)
        S = None
        if lvl:
            if src == "de":
                S = "%s: “%s”." % (_adv_src(f), lvl_words(src, lvl))
            else:
                S = "%s: Level %d%s." % (_adv_src(f), lvl, (", " + lvl_words(src, lvl)) if words else "")
        core = [S, P, B] if lvl == 4 else [P, B, S]
        core = [x for x in core if x]
        if (P or S) and asof:
            core.append("As of %s." % _mon_year(asof))
        return " ".join(core)

    # Cumulative rungs until it fits: month ranges, then the level words for
    # Levels 1-2, then the band, then Level 3's words, then the second name.
    # "Do not travel" stays.
    lv = lvl or 0
    s = ""
    for opts in (dict(), dict(ranges=True), dict(ranges=True, words=lv >= 3 or src == "de"),
                 dict(ranges=True, words=lv >= 3 or src == "de", band=False),
                 dict(ranges=True, words=lv >= 4 or src == "de", band=False),
                 dict(ranges=True, words=lv >= 4 or src == "de", band=False, aka=False)):
        s = build(**opts)
        if len(s) <= DESC_MAX:
            break
    if not s:
        return _clip(summary or generic_desc(iso), DESC_MAX)
    fill = _summary_fit(summary, DESC_MAX - len(s) - 1)
    return s + " " + fill if fill else s


def generic_desc(iso):
    """The number-free last resort — app.js guideMeta() shows the same sentence
    when guide-facts.json can't be loaded."""
    return ("What to do in %s, when to go, and what's in season — "
            "graded on prices, weather, safety and flights." % name_in_text(iso))


def _summary_fit(summary, room):
    """The curated summary in what room is left: whole; else up to its " — "
    (the clause before it stands alone, so it ends with a full stop); else up
    to a ", " with an ellipsis; else nothing. Never a cut mid-phrase ("…a long
    Indian Ocean coast and…"). Under 25 characters isn't worth the space."""
    if not summary or room < 25:
        return ""
    if len(summary) <= room:
        return summary
    for sep, end in ((" — ", "."), (", ", "…")):
        cuts = [i for i in range(len(summary)) if summary.startswith(sep, i)]
        for i in reversed(cuts):
            head = summary[:i].rstrip(".,;: ")
            if 25 <= len(head) + len(end) <= room:
                return head + end
    return ""


def meta(iso, f=None, asof=None, doc=None):
    """{"title", "desc"} for a guide — the ONE implementation: render() uses it,
    and guide_facts.compute stores its output in the document (t, d, and dn =
    the number-free description) for app.js to set on in-app navigation.

    f/asof default to the document in force (doc, else _doc()). Past
    STALE_DAYS the description falls back to its number-free variant; the
    title keeps its question."""
    if f is None:
        doc = _doc() if doc is None else doc
        f = _facts(iso, doc)
        fresh = snapshot_fresh(doc=doc)
        asof = snapshot_asof(doc) if fresh else None
        nums = f if fresh else {}
    else:
        nums = f
    return {"title": _title(iso, f), "desc": _desc(iso, nums, asof)}


def meta_numberfree(iso):
    """The description with every number and advisory clause dropped."""
    return _desc(iso, {}, None)


def cost_lead(band):
    """'Very cheap: local' — the 💰 line opens with its band word (review #11):
    most guide titles ask "Is X Cheap to Visit?", and the page answered only
    in numbers. Plain 'Local' with no band (a Level 4 guide gets none: no
    bargain talk where a government says not to go). app.js costLead."""
    return band[0].upper() + band[1:] + ": local" if band else "Local"


def _cost_line(iso, f, asof):
    """'Very cheap: local prices ≈ 47% of the US (Sep 2026)' — the hydrated
    💰 line's words when live rates didn't load (renderGuideCost), for a
    reader from the US: the band is measured against the US, so app.js
    drops it for any other reader. No band word at Level 4 nor beside a
    mandatory visitor fee (Bhutan's)."""
    if f.get("pct") is None:
        return ""
    tag = _mon_year(asof)
    if f.get("plof"):
        tag = "%s figure, %s" % ("UK-wide" if f["plof"] == "GB" else
                                 _load()["names"].get(f["plof"], f["plof"]) + "-wide", tag)
    return "%s prices ≈ %d%% of the US (%s)" % (
        cost_lead(None if f.get("adv") == 4 or visitor_fee(iso) else f.get("band")), f["pct"], tag)


def visitor_fee(iso):
    """The mandatory daily fee a visitor from the US pays (visa.json's "fee":
    Bhutan's Sustainable Development Fee) as {usd, per, name, until, local},
    or None: the served pages are the US reader's (app.js visitorFee gives
    an Indian reader their own rate). Not in the price level, which prices
    what residents pay: said beside it on the guide and the list rows, and
    it keeps a country off the lists' rules (render_lists.SAFE rule,
    render_cheapest) and every best-value ranking (picks.fee_isos), and the
    band word off its price line (no "Very cheap" beside US$100 a night).
    picks.visitor_fee on this module's copy of visa.json."""
    return picks.visitor_fee(iso, _load()["visa"])


def fee_short(fee):
    """'+ $100/night fee': the fee beside a price, in as few words as fit; a
    nationals' own rate in its currency ('+ ₹1,200/night fee', picks.visitor_fee
    with an origin). app.js feeShort."""
    if fee.get("cur"):
        return "+ %s%s/%s fee" % (fee["symbol"], picks.fee_amount(fee["amount"], fee["cur"]), fee.get("per") or "day")
    return "+ $%s/%s fee" % (format(int(fee["usd"]), ","), fee.get("per") or "day")


def fee_tip(fee):
    """The fee in full, for a tooltip: who charges it, how much, until when,
    and who pays a rate of their own instead (visa.json "local": "Indian
    nationals pay ₹1,200 a night."). A nationals' own rate: its name, whose
    and how much. app.js feeTip."""
    per = fee.get("per") or "day"
    if fee.get("cur"):
        tip = "%s%s: %s%s per person per %s, on top of what you pay to stay" % (
            fee.get("name") or "Mandatory visitor fee", " for " + fee["who"] if fee.get("who") else "",
            fee["symbol"], picks.fee_amount(fee["amount"], fee["cur"]), per)
    else:
        tip = "%s: US$%s per person per %s, on top of what you pay to stay" % (
            fee.get("name") or "Mandatory visitor fee", format(int(fee["usd"]), ","), per)
    try:
        u = datetime.date.fromisoformat(str(fee.get("until"))[:10])
        tip += " (set until %d %s %d)" % (u.day, MON[u.month - 1], u.year)
    except (TypeError, ValueError):
        pass
    tip += ". Not in the price level."
    if not fee.get("cur"):
        for loc in (fee.get("local") or {}).values():
            if isinstance(loc, dict) and loc.get("who") and loc.get("amount"):
                tip += " %s pay %s%s a %s." % (loc["who"], loc.get("symbol") or "%s " % loc.get("cur", ""),
                                               picks.fee_amount(loc["amount"], loc.get("cur")), per)
    if fee.get("note"):
        tip += " " + fee["note"].rstrip(".") + "."
    return tip


def _safety_line(iso, f, asof):
    """'Level 3 · Reconsider travel — Safety · per US State Dept (checked Sep
    2026)' — the hydrated 🛡️ badge, attributed to whoever set it. "checked":
    the month is when the site last read the list, not when the government
    issued the advisory (Thailand's is dated 7 Jul 2026)."""
    lvl, src = f.get("adv"), f.get("src")
    if not lvl:
        return ""
    badge = lvl_words(src, lvl) if src == "de" else "Level %d · %s" % (lvl, lvl_words(src, lvl))
    who = ADV_SRC_SHORT.get(src, ADV_SRC_SHORT["us"])
    tag = "checked " + _mon_year(asof)
    if f.get("advof"):
        tag = "%s advisory, %s" % (_load()["names"].get(f["advof"], f["advof"]), tag)
    return "%s — Safety · per %s (%s)" % (badge, who, tag)


# app.js VISA_META `long` text, so the crawlable line reads like the hydrated
# one ("Visa-free entry · 90 days"). Joining the raw status code printed "check
# no visa; expedition operators arrange permits" on pages Google indexes.
VISA_LONG = {
    "free": "Visa-free entry",
    "eta": "Electronic travel authorization (apply online)",
    "voa": "Visa on arrival",
    "evisa": "eVisa — apply online before you go",
    "required": "Visa required in advance (embassy/consulate)",
    "special": "Special restrictions apply",
    "check": "Requirements vary — verify before booking",
}


def _visa_line(v, verified):
    """The US-passport visa sentence, or "" where the guide shows no visa row."""
    if not v.get("status"):          # app.js visaInfo: no status, no row
        return ""
    txt = VISA_LONG.get(v["status"], VISA_LONG["check"])
    if v.get("note"):
        txt += " · " + v["note"]
    y, _, m = (verified or "").partition("-")
    when = ("%s %s" % (MON_FULL[int(m) - 1], y)) if m.isdigit() and 1 <= int(m) <= 12 else y
    tail = (" Checked %s; verify before booking — rules change." % when if when
            else " Verify before booking — rules change.")
    return "<p><strong>Visa (US passport):</strong> %s.%s</p>" % (html.escape(txt), html.escape(tail))


def _label(x):
    """An activity is either a plain string or {'t': label, 'd': insight}."""
    return x.get("t") if isinstance(x, dict) else x


def _insight(x):
    return x.get("d") if isinstance(x, dict) else ""


def _clip(text, n=157):
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


# EKTA travel insurance, via Travelpayouts. A plain link on purpose: their only
# alternative is an embedded widget, and a third-party script is a failure mode
# this site does not need (a blocked one silently cost us every analytics number
# we had). marker=738472 is the affiliate id and is public by design — it ships
# in the URL either way.
#
# sub_id is the only part that varies. EKTA has no per-country pages — every
# destination is chosen inside one quote form on their homepage, and guessed
# paths like /colombia 404 — so all 176 links land in the same place. Tagging
# each with its slug costs nothing and is the only way to learn which guide
# pages actually convert. It does NOT make the destination country-specific,
# which is why the link text below says "travel insurance" and not "Colombia
# travel insurance": the reader picks their own destination once they arrive,
# and promising otherwise would be a lie for a few extra clicks.
_EKTA = ("https://tp.media/r?campaign_id=225&marker=738472&p=5869"
         "&sub_id=guide-%s&trs=541205&u=https%%3A%%2F%%2Fektatraveling.com")


def _insurance_link(slug):
    # Names the insurer. "Compare travel insurance" claimed a comparison that
    # does not exist — this is one company's quote form, not a marketplace.
    return ('<p class="afflink"><a class="staybtn" href="%s" '
            'rel="sponsored nofollow noopener" target="_blank">'
            "\U0001f6e1️ Travel insurance (EKTA)</a> "
            '<span class="affnote">Affiliate link — we may earn a commission, '
            "at no extra cost to you.</span></p>" % html.escape(_EKTA % slug, quote=True))


# ---- month by month (#when-to-go) -------------------------------------------------
# A table under the guide's "Best time to visit X": each month's average
# temperature, rain, weather score (best months starred), hazard and US fare
# with its Low/Typical/High band, in the page's own HTML. The guides earned
# their "best time to visit X" searches; the chart answers them only in bars
# and hover titles. Folded away under one "📊 Month-by-month data" button
# (Doug, 2026-11-27: the guide should be pleasant to scroll for ideas; the
# bare table is data for those who want it), a closed <details>, so its rows
# stay in the HTML Google reads; server.py's pre-paint script (_FOLD_OPEN)
# opens it for /guide/x#march. Its own host after #bestDetail (server.py GUIDE_MONTHS),
# outside the blocks app.js rewrites; app.js hides it when another country is
# opened in-app. Rolled out first (Oct 2026) to the 23 guides with measured
# best-time demand (MONTH_TABLE); on every guide with the data since review
# #19 (Doug, Nov 2026: MONTH_TABLE_ALL), each measured at a named place where
# visitors spend their time (climate.json "at", review #1).
MONTH_TABLE = {"PR", "DO", "CV", "LA", "IM", "MA", "CI", "TL", "GL", "AU", "SI", "OM", "PG", "AZ",
               "PT", "CL", "SE", "MU", "CH", "TG", "HT", "GG", "CM"}
MONTH_TABLE_ALL = True
# Guides whose best-time readers are mostly in the UK (Search Console): a fare
# from the US answers nobody there, so the table leaves that column out.
UK_MARKET = {"CV", "IM", "GG", "LT"}
MONTH_IDS = [m.lower() for m in MON_FULL]     # <tr id="january">: /guide/x#march links to a row


def month_table_on(iso):
    return MONTH_TABLE_ALL or iso in MONTH_TABLE


def _day(d):
    return "%d %s %d" % (d.day, MON[d.month - 1], d.year)


def _money(p):
    return "$" + format(int(p), ",")


def month_table(iso, fv=None, fares_at=None, no_bookings=False):
    """The #when-to-go block for a guide, folded (a closed <details> whose
    summary is the one line drawn), or "" (not rolled out to it, or
    climate.json lacks a month's temperature or rain, or its scores are flat:
    Antarctica's are all 0). Rain days are shown where the row has them (a
    station's rain, build_climate.STATION_RAIN, has none when the station
    counts days at another threshold: millimetres only), and a row whose
    rain is a station's names it in the caption (climate.json "rain_src"). fv: flightvalue.build() for the US, from the
    caches; fares_at: the date of the fares it is built on. The fare column
    needs the country's typical range (median: MIN_MONTHS months of fares,
    the Flights tab's rule) and is left off for UK_MARKET guides and where
    no bookings are offered (a government's Level 4: no_bookings); a month
    with no cached fare shows "—". Curve keys run 12 months from this one, so
    the January row is the next January."""
    if not month_table_on(iso):
        return ""
    d = _load()
    c = d["clim"].get(iso) or {}
    cols = [c.get(k) or [] for k in ("scores", "temps", "rain_mm")]
    rain_days = c.get("rain_days")
    if (any(len(x) != 12 or None in x for x in cols) or len(set(cols[0])) < 2
            or (rain_days is not None and (len(rain_days) != 12 or None in rain_days))):
        return ""
    scores, temps, rain_mm = cols
    best = set(c.get("best") or [])
    hazards = [h for h in (d["acts"].get(iso) or {}).get("hazards") or [] if isinstance(h, dict) and h.get("note")]
    fc = ((fv or {}).get("countries") or {}).get(iso) or {}
    fares = None
    if fc.get("median") and iso not in UK_MARKET and not no_bookings:
        key = {int(k[5:7]): k for k in fv.get("months") or []}
        fares = {m: ((fc.get("curve") or {}).get(key.get(m)) or [None])[0] for m in range(1, 13)}
    e = lambda x: html.escape(str(x), quote=True)
    head = ['<th scope="col">Month</th>', '<th scope="col">Avg temp</th>']
    head.append('<th scope="col" title="Monthly total%s">Rain</th>'
                % (", and the days with more than 1 mm" if rain_days else ""))
    head.append('<th scope="col" title="Weather comfort, 0–100; ★ = %s">Weather score</th>'
                % ("the curated best months to visit" if c.get("curated") else "the best-weather months"))
    if hazards:
        head.append('<th scope="col" title="A month-level hazard; see the notes under the table">⚠️</th>')
    if fares:
        head.append('<th scope="col" title="The cheapest cached round-trip from the US departing that month, and '
                    'how it compares with this route\'s own year: typical %s–%s">Fare from the US</th>'
                    % (_money(fc["lo"]), _money(fc["hi"])))
    rows = []
    for m in range(1, 13):
        i, t = m - 1, temps[m - 1]
        cells = ['<th scope="row">%s</th>' % MON_FULL[i],
                 '<td>%d°C<span class="wtg2"><span class="wtgsep"> / </span>%d°F</span></td>' % (t, pricelevel.js_round(t * 9 / 5 + 32))]
        cells.append('<td>%d mm<span class="wtg2"><span class="wtgsep"> · </span>%d %s</span></td>'
                     % (rain_mm[i], rain_days[i], "day" if rain_days[i] == 1 else "days")
                     if rain_days else "<td>%d mm</td>" % rain_mm[i])
        cells.append("<td>%d%s</td>" % (scores[i], " ★" if m in best else ""))
        if hazards:
            notes = [h["note"] for h in hazards if m in (h.get("months") or [])]
            cells.append('<td><span title="%s">⚠️</span></td>' % e("; ".join(notes)) if notes else "<td></td>")
        if fares:
            p = fares[m]
            b = flightvalue.band(p, fc)
            cells.append("<td>%s</td>" % ("—" if p is None else '%s<span class="wtg2"><span class="wtgsep"> </span>'
                                          '<span class="fvband %s">%s</span></span>' % (_money(p), b, b.capitalize())))
        rows.append('<tr id="%s"%s>%s</tr>' % (MONTH_IDS[i], ' class="best"' if m in best else "", "".join(cells)))
    where = c.get("at") or "one representative point in the country"
    cap = "%s at %s, Open-Meteo %s" % ("Temperatures measured" if c.get("rain_src") else "Measured", where,
                                       c.get("window") or "")
    if c.get("rain_src"):
        cap += "; rain: %s" % c["rain_src"]
    if fares and fares_at:
        cap += "; fares as of %s" % _day(fares_at)
    lines = "".join('<div class="hazardline">⚠️ <b>%s:</b> %s</div>'
                    % (e(guide_sizers.month_span(h.get("months"))), e(h["note"])) for h in hazards)
    return ('<details id="when-to-go" class="monthfold whentogo"><summary>📊 Month-by-month data</summary>'
            '<div class="wtgscroll"><table>'
            "<caption>%s</caption><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>%s"
            '<p class="wtgnote">How we grade: comfort peaks at 18–26°C, hot months lose points faster than '
            "cold ones, and rain lowers the score.</p></details>"
            % (e(cap), "".join(head), "".join(rows), lines))


def render(iso, fv=None, fares_at=None, no_bookings=False, notes=None):
    """Return the token values for a country page: title, description, og title,
    canonical URL, the h1 (served as #guideH1 itself), the crawlable body and
    the month table (month_table's arguments). notes: Canada's watchouts for
    the country as the server holds them (watchouts.cached), or None — a
    marked place's ⓘ drops a quote whose block they show gone or reworded
    (avoid_marks.live)."""
    d = _load()
    name = name_in_text(iso)          # every use below sits inside a sentence or heading
    slug = d["iso2slug"].get(iso, iso.lower())
    a = d["acts"].get(iso, {}) or {}
    c = d["clim"].get(iso, {}) or {}
    v = d["visa"].get(iso, {}) or {}

    best = c.get("best") or []
    # Curated mirrors the hydrated page's claim exactly: only 35 countries have
    # hand-curated best months; the rest have a weather score, and saying
    # "best months to visit" about those asserts a judgement nobody made.
    curated = bool(c.get("curated"))
    # Full month names everywhere the snippet appears — people type
    # "December", not "Dec" (same reasoning as the body copy switch).
    best_txt = _join_and(MON_FULL[m - 1] for m in best if 1 <= m <= 12)
    summary = (a.get("summary") or "").strip()
    acts = a.get("activities") or []
    seasonal = a.get("seasonal") or []

    # Title and description come from meta() — the same strings guide-facts.json
    # hands app.js for in-app navigation. Past the staleness guard the figures
    # (and their date) drop out of the description and fact lines alike.
    # One document for the whole page: the daily recompute can land mid-render.
    doc = _doc()
    mt = meta(iso, doc=doc)
    fresh = snapshot_fresh(doc=doc)
    f = _facts(iso, doc) if fresh else {}
    asof = snapshot_asof(doc) if fresh else None
    url = "%s/guide/%s" % (SITE, slug)

    # No <h1> here: #guideH1 is the page's h1 on the server and after hydration.
    p = []
    if summary:
        p.append("<p>%s</p>" % html.escape(summary))
    # The two fact lines the hydrated page shows as 💰 and 🛡️, from the dated
    # snapshot — and what the description claims, said on the page.
    cost = _cost_line(iso, f, asof)
    if cost:
        # A mandatory daily visitor fee (Bhutan's) beside the figure, as the
        # hydrated line has it (app.js renderGuideCost, review #10).
        fee = visitor_fee(iso)
        p.append("<p>💰 %s%s</p>" % (html.escape(cost), (" %s" % html.escape(fee_short(fee))) if fee else ""))
    safety = _safety_line(iso, f, asof)
    if safety:
        p.append("<p>🛡️ %s</p>" % html.escape(safety))
    if best_txt:
        # Every query landing here is "best time to visit <country>", and that
        # phrase used to appear only in the <title> — the body answered it under
        # the heading "What's in season", which is a different question, and in
        # abbreviated months nobody searches for. Heading and prose now say the
        # thing people actually typed.
        p.append("<h2>🌤️ Best time to visit %s</h2>" % html.escape(name))
        # Same sentence the hydrated page shows: the strong "best months to
        # visit" claim only where months are hand-curated; a weather statement
        # everywhere else. SSR asserting more than the live page is a lie
        # Google eventually reads side by side.
        p.append("<p>The best months to visit %s are <strong>%s</strong>, judged on weather and seasonality.</p>"
                 % (html.escape(name), html.escape(best_txt)) if curated else
                 "<p>%s</p>" % guide_sizers.best_weather(html.escape(name), c, a.get("hazards")))
    # The hydrated outline (renderActivity): one h2, two h3s — h3, not h4, so
    # the outline skips no level. 1em: the size the h4s had.
    if acts or seasonal:
        p.append("<h2>Things to do in %s</h2>" % html.escape(name))
    if acts:
        p.append('<h3 style="font-size:1em">🎒 Top things to do</h3><ul>')
        for x in acts:
            t, ins = _label(x), _insight(x)
            # A place inside one of Canada's "Avoid all travel" zones: its ⓘ
            # with Canada's words, the markup app.js renderActivity writes
            # after the same label (fxtracker/avoid_marks.py).
            li = "<li><strong>%s</strong>%s" % (html.escape(t or ""), avoid_marks.html(iso, "activity", t, notes))
            if ins:
                li += " — %s" % html.escape(ins)
            p.append(li + "</li>")
        p.append("</ul>")
    if seasonal:
        p.append('<h3 style="font-size:1em">🗓️ What\'s in season</h3><ul>')
        for s in seasonal:
            months = [MON[m - 1] for m in (s.get("months") or []) if 1 <= m <= 12]
            li = "<li><strong>%s</strong>%s" % (html.escape(s.get("what", "")),
                                                avoid_marks.html(iso, "seasonal", s.get("what"), notes))
            if months:
                li += " (%s)" % ", ".join(months)
            if s.get("d"):
                li += " — %s" % html.escape(s["d"])
            p.append(li + "</li>")
        p.append("</ul>")
    vline = _visa_line(v, d["visa"].get("_verified"))
    if vline:
        p.append(vline)
    # No insurance under Level 4, as app.js renderGuideInsurance and
    # styles.css (data-level) have it for the default US reader.
    if _facts(iso, doc).get("adv") != 4:
        p.append(_insurance_link(slug))

    return {
        "iso": iso,
        "title": mt["title"],
        "desc": mt["desc"],
        # og:title and twitter:title say what the <title> says.
        "og_title": mt["title"],
        "url": url,
        "h1_html": h1_html(iso, doc),
        "body": "\n".join(p),
        "months": month_table(iso, fv, fares_at, no_bookings),
        # No FAQPage JSON-LD (it was here until Oct 2026): Google requires an
        # FAQ's questions to be visible on the page, and these 926 were only in
        # the markup (the page shows the facts as the 💰/🛡️/best-time lines,
        # not as Q&A). FAQ rich results are shown only for government and
        # health sites since 2023, so the markup could only ever count against
        # the page as structured-data spam, never earn a result.
        # og:image is the site's own card, NOT the Wikimedia hero: Wikimedia
        # returns 403 to Meta's crawlers, so a hotlinked og:image meant every
        # Facebook/Messenger share of every guide rendered imageless. The
        # photo still shows on the page itself.
        "ogimage": SITE + "/og.png",
        # Layout hints for the page's first paint (server.py GUIDE_DATA),
        # sizing the boxes app.js fills. The advisory level by the snapshot:
        # the advisory block's height follows it (133px at 768 for Level 1,
        # 317 for Level 3), and a Level 4 ("do not travel") guide's grades
        # line is a lone "—", not the ~440px of grades the empty line is held
        # at, and it shows no stays or insurance; held for them anyway, the
        # country picker sat under the title and then jumped beside it (CLS
        # 0.32 at 768-785). Taken even from a stale snapshot: it only sizes
        # empty boxes.
        "adv": _facts(iso, doc).get("adv"),
        # The weather chart's month-hazard lines (monsoon, smoke season…):
        # 25px each at 768, the chart's whole spread between countries.
        "hz": len(a.get("hazards") or []),
        # The dated snapshot's 💰 line (the SSR block's), for server.py's
        # #guideCost when its live rates aren't in: what renderGuideCost
        # draws then too. "" past the staleness guard or with no figure.
        "cost": cost,
    }


def all_slugs():
    """Every (slug, iso) for the sitemap and any build tooling."""
    return sorted(_load()["slugs"].items())


def name_for_iso(iso):
    """Display name for an ISO2, or None. Used by the homepage's crawlable
    index of every guide page — anchor text needs the country's real name, not
    the slug, both for readers and because the words in a link are a ranking
    signal for the page it points at."""
    return (_load()["names"] or {}).get(iso)
