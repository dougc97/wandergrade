"""Travel advisories from multiple governments, normalized to a 1-4 level per
country so the map can color them and the score can use them. Which source is
used follows the traveler's home country (US State Dept by default; German
Federal Foreign Office for German travelers) — government advisories reflect
each country's own foreign policy, so a single source can feel skewed. No key."""

import time
import os
import re
import json
import html
import copy
import threading

from . import canada, rates  # reuse fetch_json's verifying SSL + retries

FEED = "https://travel.state.gov/_res/rss/TAsTWs.xml"
US_URL = "https://travel.state.gov/content/travel/en/traveladvisories/traveladvisories.html"

# German Federal Foreign Office (Auswärtiges Amt) open data — per-country travel
# warnings with ISO-2 country codes and warning/partialWarning flags.
AA_FEED = "https://www.auswaertiges-amt.de/opendata/travelwarning"
AA_URL = "https://www.auswaertiges-amt.de/de/ReiseUndSicherheit/reise-und-sicherheitshinweise"

# Global Affairs Canada open data: one JSON, ISO-2 codes already in it, and a
# native four-level scale that lands 1:1 on ours. The best-shaped feed of the
# three, which is why it fills gaps before the others do.
CA_FEED = canada.LIST
CA_MIN = 150             # countries in a whole list (229 on 2026-12-24)
CA_URL = "https://travel.gc.ca/travelling/advisories"

SOURCES = {
    "us": "U.S. State Department",
    "de": "German Federal Foreign Office (Auswärtiges Amt)",
    "ca": "Global Affairs Canada",
}

# Who fills a gap first. Ordered by how well the source's own scale maps to ours:
# Canada and the US publish four levels; Germany publishes a binary warning and
# cannot express Level 3, so it goes last and only covers what the others miss.
FALLBACK_ORDER = ("ca", "us", "de")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEOJSON = os.path.join(ROOT, "public", "world.geojson")

LEVEL_TEXT = {
    1: "Exercise Normal Precautions",
    2: "Exercise Increased Caution",
    3: "Reconsider Travel",
    4: "Do Not Travel",
}

# One US advisory covering several places, each of which has an ISO here.
UMBRELLA = {"french west indies": ("GP", "MQ", "BL", "MF")}
# Whose advisory an ISO shows when two of its places tie on level.
PRIMARY = {"BQ": "bonaire"}
# State Dept names that don't match the map's country names.
ALIASES = {
    "burma": "MM", "myanmar": "MM",
    "democratic republic of the congo": "CD", "dr congo": "CD",
    "republic of the congo": "CG", "republic of congo": "CG", "congo": "CG",
    "cote d ivoire": "CI", "ivory coast": "CI",
    "south korea": "KR", "korea": "KR", "north korea": "KP",
    "russia": "RU", "russian federation": "RU",
    "czech republic": "CZ", "czechia": "CZ",
    "the gambia": "GM", "gambia": "GM",
    "eswatini": "SZ", "swaziland": "SZ",
    "timor leste": "TL", "east timor": "TL",
    "cabo verde": "CV", "cape verde": "CV",
    "north macedonia": "MK", "macedonia": "MK",
    "bosnia and herzegovina": "BA",
    "central african republic": "CF",
    "dominican republic": "DO",
    "south sudan": "SS", "sudan": "SD",
    "equatorial guinea": "GQ", "guinea bissau": "GW",
    "united kingdom": "GB", "great britain": "GB",
    # was world.geojson's own name for its Northern Ireland feature (out 2026-11-29)
    "northern ireland": "GB",
    "united states": "US", "united states of america": "US",
    "laos": "LA", "syria": "SY", "vietnam": "VN", "brunei": "BN",
    "moldova": "MD", "tanzania": "TZ", "venezuela": "VE", "bolivia": "BO",
    "iran": "IR", "palestinian territories": "PS", "west bank": "PS",
    # The feed publishes Gaza (Level 4) as its own row; unmatched, Palestine was
    # left on the West Bank's Level 3 and ranked when the floor was "Any".
    "gaza": "PS", "gaza strip": "PS",
    # "Mainland China, Hong Kong & Macau - See Summaries" rows are matched by the
    # slug of their link (china-travel-advisory.html) — see _us_advisories.
    "mainland china": "CN",
    "micronesia": "FM", "trinidad and tobago": "TT", "saint lucia": "LC",
    "bahrain": "BH", "comoros": "KM", "solomon islands": "SB", "hong kong": "HK",
    "macau": "MO", "sao tome and principe": "ST", "maldives": "MV",
    "mauritius": "MU", "kingdom of denmark": "DK",
    # The French and Dutch Caribbean: unmatched, each US row stood ISO-less
    # beside Canada's gap-fill for the same island, which then said "no US
    # advisory". Bonaire and Saba (and Sint Eustatius) are both BQ; the most
    # cautious of the two is kept. "French West Indies" is an umbrella row
    # (Guadeloupe, Martinique, St Barthélemy, St Martin) and stays unmatched.
    "guadeloupe": "GP", "martinique": "MQ", "saint barthelemy": "BL", "st barthelemy": "BL",
    "french saint martin": "MF", "saint martin": "MF", "bonaire": "BQ",
    "saba and sint eustatius": "BQ", "saba": "BQ", "sint eustatius": "BQ",
    # Names the feed publishes that the map spells differently. Without these the
    # country silently has no advisory and safetyPill() reads it as Level 2 — so
    # Kyrgyzstan (actually Level 1) was being marked down, not up.
    "kyrgyz republic": "KG", "kyrgyzstan": "KG",
    "federated states of micronesia": "FM",
    "turks and caicos islands": "TC", "montserrat": "MS",
    "saint kitts and nevis": "KN", "saint vincent and the grenadines": "VC",
    "french guiana": "GF",
    # Nauru's row is titled in Nauruan.
    "naoero": "NR",
}


def _norm(name):
    # Accents fold to their letters first: "Saint Barthélemy" used to become
    # "saint barth lemy" and match nothing.
    import unicodedata
    # A curly apostrophe has no ASCII fold and vanished, so the feed's
    # "Côte d’Ivoire" became "cote divoire" and matched nothing; read as a
    # space like a straight one, it is "cote d ivoire".
    name = re.sub("[\u2018\u2019\u02bc`\u00b4]", "'", html.unescape(name))
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    name = re.sub(r"\btravel advisory\b", "", name)
    name = re.sub(r"[^a-z ]", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    if name.startswith("the "):
        name = name[4:]
    return name


def _name_to_iso():
    """Map normalized country name -> ISO from the geojson, plus aliases."""
    out = {}
    try:
        with open(GEOJSON, encoding="utf-8") as f:
            geo = json.load(f)
        for feat in geo["features"]:
            iso = feat["properties"].get("iso")
            nm = feat["properties"].get("name")
            if iso and iso != "-99" and nm:
                out[_norm(nm)] = iso
    except Exception:
        pass
    out.update(ALIASES)
    return out


def _canadian_advisories():
    """Global Affairs Canada -> 1-4. advisory-state is 0-3 on a scale that matches
    ours rung for rung (normal precautions / high degree of caution / avoid
    non-essential travel / avoid all travel), so the mapping is +1 and no
    interpretation is needed. Countries arrive with ISO-2 attached, so unlike the
    US feed there is no name matching to get wrong. Each also carries the day
    its advisory was last published ("date-published"), kept as `updated`
    like the US and German dates; a row without a readable one has none.
    `published` ({ISO: that day and time, as the country's page dates itself})
    and `generated` (when Canada wrote the list) are for fxtracker/canada.py,
    which asks again only for the pages that changed; /api/advisories leaves
    them out. A list of fewer than CA_MIN countries is an error, not an answer:
    what it leaves out would read as not rated and not on the list."""
    raw = canada.ask(CA_FEED)
    data = (raw or {}).get("data") or {}
    items, times = [], {}
    for v in (data.values() if isinstance(data, dict) else data):
        if not isinstance(v, dict):
            continue
        iso = (v.get("country-iso") or "").strip().upper()
        state = v.get("advisory-state")
        if len(iso) != 2 or state is None:
            continue
        eng = v.get("eng") or {}
        slug = eng.get("url-slug")
        item = {
            "iso": iso,
            "country": eng.get("name") or v.get("country-eng") or iso,
            "level": int(state) + 1,
            "level_text": eng.get("advisory-text") or LEVEL_TEXT.get(int(state) + 1, ""),
            "link": ("https://travel.gc.ca/destinations/" + slug) if slug else CA_URL,
        }
        day = _ca_date(v.get("date-published"))
        if day:
            item["updated"] = day
        items.append(item)
        times[iso] = canada.stamp(eng.get("friendly-date")) or day
    if len(items) < CA_MIN:
        raise ValueError("Canada's list has %d countries in it" % len(items))
    items.sort(key=lambda r: (-r["level"], r["country"]))
    published = {i["iso"]: times[i["iso"]] for i in items}
    generated = canada.written(raw) or max(published.values(), default="")
    return {"items": items, "count": len(items),
            "matched": sum(1 for i in items if i["iso"]),
            "source": "ca", "source_name": SOURCES["ca"], "source_url": CA_URL,
            "generated": generated, "published": published}


def _ca_date(published):
    """Canada's "date-published" -> 'YYYY-MM-DD', or '' when nothing in it
    reads as a date. The feed gives it three ways, {"date": "2026-10-13
    16:30:41", "asp": "2026-10-13T16:30:41.78-04:00", "timestamp":
    1791923441}; "date" and "asp" are Ottawa's day, the one Canada's own
    page shows ("October 13, 2026"), so they are read first. The timestamp
    is the last resort, as a UTC day like Germany's. A day before 2000 is
    not an advisory date (a zero timestamp is 1970)."""
    if isinstance(published, dict):
        texts, stamp = (published.get("date"), published.get("asp")), published.get("timestamp")
    else:
        texts, stamp = (published,), None
    days = []
    for t in texts:
        m = re.match(r"\s*(\d{4}-\d\d-\d\d)(?!\d)", t) if isinstance(t, str) else None
        if m:
            days.append(m.group(1))
    if stamp is not None and not isinstance(stamp, bool):
        try:
            days.append(time.strftime("%Y-%m-%d", time.gmtime(int(stamp))))
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    import datetime
    for d in days:
        try:
            if datetime.date.fromisoformat(d).year >= 2000:
                return d
        except ValueError:
            continue
    return ""


def _from(source):
    if source == "de":
        return _german_advisories()
    if source == "ca":
        return _canadian_advisories()
    return _us_advisories()


# One parse of each feed, shared for FEED_MEMO_TTL seconds. get_advisories
# reads every source: its own and the other two as gap-fills, so refreshing
# the three lists parsed the US feed (551 KB of RSS, ~0.4 s of CPU on a Mac,
# 6-13 s on the server's 0.1 CPU) three times and Canada's and Germany's
# twice each, and Render's /healthz timed out (2026-11-10, 2026-11-16). With a
# TTL, the first caller of a source parses it and every caller that arrives
# while that parse is in flight waits for it and gets its outcome: the same
# list, or the same error. Sharing the error matters as much as the list: a
# timing-out feed takes ~65 s (3 tries of 20 s plus the backoff), and
# callers that each retried in turn after it, behind one lock, waited N
# times that and fetched it N times anyway. Each caller gets its own deep
# copy (get_advisories appends gap-fills to its list, advhistory stamps
# items). A parse that raises is not kept past its flight, so a caller
# arriving after it tries again, as before. 0 (the default) is off: every
# call parses, which is what the newsletter build (check.py, send_digest.py,
# picks.py) and the tests get. server.main() turns it on.
FEED_MEMO_TTL = 0
# A caller joins a parse in flight only while that parse is younger than
# this: past one fetch's worst case (3 tries of rates.TIMEOUT, 20 s, plus
# 1.5 + 3 s of backoff = 64.5 s) the fetch is stuck (a response trickling in
# under the per-read timeout, a DNS hang), and the caller fetches the feed
# itself, as it did with the memo off. Without it server.py's escape from a
# stuck advisory computation (_adv_compute_once past ADV_FLIGHT_WAIT) joined
# the very fetch it was escaping and waited on it with no timeout.
FEED_FLIGHT_WAIT = 70
_feed_memo = {}                # source -> (parsed at, payload)
_feed_flights = {}             # source -> {"done": Event, "at": started, "data" | "error"}: the parse in flight
_feed_lock = threading.Lock()


def _from_shared(source):
    ttl = FEED_MEMO_TTL
    if not ttl or ttl <= 0:
        return _from(source)
    with _feed_lock:
        hit = _feed_memo.get(source)
        if hit is not None and time.time() - hit[0] < ttl:
            fresh, lead, flight = hit, False, None
        else:
            fresh = None
            flight = _feed_flights.get(source)
            lead = flight is None
            if lead:
                flight = _feed_flights[source] = {"done": threading.Event(), "at": time.time()}
    if fresh is not None:
        return copy.deepcopy(fresh[1])
    if lead:
        try:
            flight["data"] = _from(source)
        except BaseException as e:
            flight["error"] = e         # for this flight's waiters only, never memoized
            raise
        finally:
            with _feed_lock:
                if "data" in flight:
                    _feed_memo[source] = (time.time(), flight["data"])
                _feed_flights.pop(source, None)
            flight["done"].set()
    elif not flight["done"].wait(max(0.0, flight["at"] + FEED_FLIGHT_WAIT - time.time())):
        data = _from(source)            # the parse in flight is stuck: fetch it ourselves
        with _feed_lock:
            _feed_memo[source] = (time.time(), data)
        return copy.deepcopy(data)
    elif "error" in flight:
        raise flight["error"]
    return copy.deepcopy(flight["data"])


def _fill_rows(source):
    """`source`'s own rows, for another list to fill its gaps from. Canada's
    are the copy the server has in hand, when it has one: on 2026-12-24, with
    its host refusing, the US and German lists waited 65 s after a restart
    for rows that were in storage, and each list asking anew is one more
    request to it."""
    hit = canada.in_hand() if source == "ca" else None
    if hit:
        return [{k: i[k] for k in ("iso", "country", "level", "level_text", "link", "updated") if k in i}
                for i in hit[1]["items"] if not i.get("via")]
    return _from_shared(source)["items"]


def get_advisories(source="us"):
    """Advisories from the given government source, normalized to a common shape:
    {items: [{iso, country, level, level_text, link, updated?, via?, via_name?}],
    source, ...}; `updated` is the feed's own date for the item ('YYYY-MM-DD')
    where it gives one.

    Where the home government publishes nothing, the other government fills in and
    the item is stamped with `via` so the UI can say whose call it is. This is not
    tidiness: the US feed is unstable (it has dropped Israel, the West Bank, Gaza
    and Brazil between fetches, and 213/209 items on consecutive days), and an
    unrated country used to be read as Level 2, so Palestine came out graded B and
    recommendable. Germany rates it Level 4. When the feed does publish Gaza
    (Level 4) and the West Bank (Level 3) as separate rows, both map to PS and
    the most cautious one is kept.

    Nothing is invented. A country neither government rates stays unrated, and
    valueScores() drops it from the picks rather than guess a level for it.

    Gap-fills are MOST-CAUTIOUS-WINS: when more than one other government rates
    a country the home source is silent on, the sternest published level fills
    the gap (ties go to the earlier source in FALLBACK_ORDER, which is ordered
    by scale fidelity). The home government stays authoritative whenever it
    speaks — this only governs substitutes. Rationale: the German feed is
    binary (warning / partial warning), so it can never express Level 3 and a
    partial warning arrives here as a flat Level 2. Under first-source-wins,
    Canada's feed dropping a country it rates L3 would have silently handed the
    fill to that lossy L2 — the country would look SAFER because a cautious
    voice vanished. A substitute judgment must never be softer than any
    government's published view.
    """
    primary = _from_shared(source)
    have = {i["iso"] for i in primary["items"] if i.get("iso")}
    fills = {}   # iso -> (item, source_key) with the highest level seen
    for key in FALLBACK_ORDER:
        if key == source:
            continue
        try:
            rows = _fill_rows(key)
        except Exception:
            continue            # a filler that won't load must never break the page
        for it in rows:
            iso = it.get("iso")
            if not iso or iso in have:
                continue
            best = fills.get(iso)
            if best is None or it["level"] > best[0]["level"]:
                fills[iso] = (it, key)
    for it, key in fills.values():
        primary["items"].append(dict(it, via=key, via_name=SOURCES[key]))
    primary["items"].sort(key=lambda r: (-r["level"], r["country"]))
    primary["count"] = len(primary["items"])
    primary["matched"] = sum(1 for i in primary["items"] if i["iso"])
    primary["filled"] = sum(1 for i in primary["items"] if i.get("via"))
    return primary


# ---- "do not travel" by any of the three ----------------------------------
# A guide draws no stay or tour links for a country any of the three
# governments tells its people not to enter at all, whichever one the reader
# follows: Burkina Faso is Level 4 to the US and Canada and only a warning for
# some regions to Germany, and a German-source reader was offered hotels
# there. Each government counts for its OWN top level only (US "Do Not
# Travel", Canada "Avoid all travel", Germany's Reisewarnung for the whole
# country) — a gap one fills in another's list (`via`) is its call already,
# counted once under its own name.
DNT_ORDER = ("us", "ca", "de")


def own_levels(payload):
    """{ISO: level} of a government's OWN ratings in one /api/advisories
    payload (gap-fills stamped `via` left out). Numbers whatever the payload
    holds: a level read back as "4" is Level 4, and one that isn't a number
    rates nothing. Two rows for one ISO (Gaza and the West Bank are both PS):
    the most cautious, as everywhere on the site."""
    out = {}
    for it in (payload or {}).get("items") or []:
        iso = it.get("iso")
        if not iso or it.get("via"):
            continue
        try:
            lvl = int(str(it.get("level")).strip())
        except (TypeError, ValueError):
            continue
        out[iso] = max(out.get(iso, lvl), lvl)
    return out


def dnt_for(iso, own, parents=None):
    """The governments whose own list rates `iso` Level 4, in DNT_ORDER, from
    {source: own_levels(...)} (a source missing from `own` is not in hand and
    says nothing). A territory a list doesn't rate on its own reads its
    parent's there (parents: app.js ADV_PARENT — Guernsey under the UK, the
    Faroes under Denmark), as its guide's level does."""
    parent = (parents or {}).get(iso)
    out = []
    for src in DNT_ORDER:
        levels = own.get(src)
        if levels is None:
            continue
        lvl = levels.get(iso)
        if lvl is None and parent:
            lvl = levels.get(parent)
        if lvl is not None and lvl >= 4:
            out.append(src)
    return out


def dnt_sources(payloads, parents=None):
    """({ISO: [source, ...]}, unknown) from the three governments' payloads
    ({source: payload, or None for a list not in hand}): every rated country
    at least one of them puts at Level 4 in its own list, and `unknown`, the
    sources whose list is missing. A missing list is not a "no": nobody can
    say it doesn't rate Saudi Arabia Level 4 (Germany's does since
    2026-10-11, the US's and Canada's say 3), so a caller must treat the
    countries it could flag as not known yet."""
    own = {s: own_levels(p) for s, p in payloads.items() if s in DNT_ORDER and p is not None}
    unknown = [s for s in DNT_ORDER if payloads.get(s) is None]
    flags = {}
    for iso in set().union(*own.values()):
        by = dnt_for(iso, own, parents)
        if by:
            flags[iso] = by
    return flags, unknown


def _german_advisories():
    """German Foreign Office warnings -> 1-4 levels. Germany only issues warnings
    for genuinely risky places, so most countries read as Level 1 (normal) — a
    deliberately less-alarmist, non-US view."""
    raw = rates.fetch_json(AA_FEED)
    resp = (raw or {}).get("response", {}) if isinstance(raw, dict) else {}
    items = []
    for key, v in resp.items():
        if not isinstance(v, dict):
            continue
        iso = (v.get("countryCode") or "").strip().upper()
        if len(iso) != 2:
            continue
        if v.get("warning"):
            level, txt = 4, "Reisewarnung (avoid travel)"
        elif v.get("partialWarning"):
            # A Teilreisewarnung covers specific regions, not the whole country
            # (e.g. Japan's is just the Fukushima exclusion zone) — country-wide
            # that reads as "increased caution", not "reconsider travel".
            level, txt = 2, "Teilreisewarnung (warning for some regions)"
        else:
            level, txt = 1, "Keine Warnung (no warning)"
        # The feed's key is the country page's content id: /de/-/<id> redirects
        # to that country's safety advice (the general index said nothing
        # about the country). lastModified is epoch seconds.
        link = "https://www.auswaertiges-amt.de/de/-/%s" % key if str(key).isdigit() else AA_URL
        item = {"iso": iso, "country": v.get("countryName", ""),
                "level": level, "level_text": txt, "link": link}
        try:
            item["updated"] = time.strftime("%Y-%m-%d", time.gmtime(int(v.get("lastModified"))))
        except (TypeError, ValueError):
            pass
        items.append(item)
    items.sort(key=lambda r: (-r["level"], r["country"]))
    return {"items": items, "count": len(items),
            "matched": sum(1 for i in items if i["iso"]),
            "source": "de", "source_name": SOURCES["de"], "source_url": AA_URL}


def _us_advisories():
    """Return {items: [{iso, country, level, level_text, link}], source...}."""
    raw = _fetch_text(FEED)
    name_iso = _name_to_iso()

    rows = []
    for block in re.findall(r"<item>(.*?)</item>", raw, re.S):
        title = _tag(block, "title")
        link = _tag(block, "link")
        if not title:
            continue
        m = re.match(r"(.+?)\s*[-–]\s*Level\s*(\d)", html.unescape(title))
        if not m:
            continue
        country = re.sub(r"\s*travel advisory\s*$", "", m.group(1).strip(), flags=re.I)
        key = _norm(country)
        if not key:
            continue
        # Composite rows ("Mainland China, Hong Kong & Macau - See Summaries -
        # Level 2") are the ONLY China advisory the feed carries, so skipping them
        # credited China's level to Canada. Their link slug says which place each
        # one is (china-travel-advisory.html); they only fill places no
        # single-country row covers.
        composite = "see summaries" in _norm(title)
        if composite:
            slug = re.search(r"/([a-z-]+?)(?:-travel-advisory)?\d*\.html?$", link or "", re.I)
            key = _norm(slug.group(1).replace("-", " ")) if slug else ""
            if not key:
                continue
            country = key.title()
        rows.append((composite, key, country, int(m.group(2)), link, block))

    items = []
    seen = set()
    by_iso = {}
    umbrellas = []
    # Single-country rows first, so a composite never shadows one.
    for composite, key, country, level, link, block in sorted(rows, key=lambda r: r[0]):
        if key in seen:              # the feed repeats some countries
            continue
        seen.add(key)
        iso = name_iso.get(key)
        desc = _tag(block, "description")
        risks, titled = _item_risks(desc, level, iso, name_iso)
        item = {
            "iso": iso,
            "country": country,
            "level": level,
            "level_text": LEVEL_TEXT.get(level, ""),
            "link": link,
            # The government's own words on WHY, not just the level number.
            # 1-4 is black and white; "conditions vary widely from state to
            # state" is the nuance a traveler actually needs, and quoting the
            # feed keeps us out of the business of authoring safety claims.
            "summary": _summary(desc, level, iso, name_iso),
            # The reasons may come from a lead of another level naming this
            # place (any_level): it still says what the State Department
            # names as the risks. Quoted as the summary, it would contradict
            # the pill beside it (see _summary).
            "risks": risks,
            # The bookkeeping sentences _summary discards ("The advisory level
            # was decreased to 1") are exactly the change signal — captured
            # here with the item's publish date so the UI can show what moved.
            "change": _change(desc),
            "updated": _pubdate(_tag(block, "pubDate")),
        }
        if titled:
            # Every reason is a section heading (Mali, Liberia): the summary
            # names none of them, so the chips' tip says where they come from
            # instead of quoting it. Only on such rows, so every other row
            # reads as before.
            item["risks_from"] = "headings"
        if key in UMBRELLA:
            umbrellas.append((key, item))
            continue
        if not iso:
            items.append(item)
            continue
        # One row per country, most cautious wins (Gaza L4 over West Bank L3).
        # Clients keep the last row per ISO, so a duplicate would silently let
        # whichever sorted later decide. On a tie the place the ISO is named
        # for wins (Bonaire over Sint Eustatius for BQ).
        if (iso not in by_iso or level > by_iso[iso]["level"]
                or (level == by_iso[iso]["level"] and PRIMARY.get(iso) == key)):
            by_iso[iso] = item
    # An umbrella advisory speaks for each of its places the feed doesn't
    # rate on its own — a US row for each, not a nameless one beside Canada's
    # gap-fills (which then read "no US advisory" for St Barthélemy).
    for key, item in umbrellas:
        for u_iso in UMBRELLA[key]:
            if u_iso not in by_iso:
                by_iso[u_iso] = dict(item, iso=u_iso)
    items.extend(by_iso.values())

    items.sort(key=lambda r: (-r["level"], r["country"]))
    return {"items": items, "count": len(items),
            "matched": sum(1 for i in items if i["iso"]),
            "source": "us", "source_name": SOURCES["us"], "source_url": US_URL}


# The lead phrase each level opens with. A summary whose lead doesn't match the
# row's own level is quoting a different advisory: Macau's item (Level 3) opens
# with the shared China/Hong Kong text, so its tooltip read "Exercise increased
# caution in Hong Kong..." — a lower level for a different place.
# "increased?": Comoros's Level 2 item opens "Exercise increase caution".
LEVEL_LEAD = {1: r"exercise normal precaution", 2: r"exercise (increased?|a high degree of) caution",
              3: r"reconsider travel", 4: r"do not travel"}


def _fold(text):
    """Lower-case ASCII for loose name matching (Côte -> cote)."""
    import unicodedata
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]+", " ", t.lower()).strip()


def _names(sentence, iso, name_iso):
    """(names this row's place, names some OTHER mapped place) for the "where"
    part of a lead sentence — the words before "due to"."""
    where = " " + _fold(re.split(r"\bdue to\b", sentence, 1, flags=re.I)[0]) + " "
    hits = [(nm, i) for nm, i in name_iso.items() if len(nm) >= 4 and " " + nm + " " in where]
    # "guinea" inside "papua new guinea" is not a second place.
    hits = [(nm, i) for nm, i in hits if not any(nm != o and nm in o for o, _ in hits)]
    return any(i == iso for _, i in hits), any(i != iso for _, i in hits)


def _sentences(desc, titles=None):
    """The advisory description as plain-text sentences, in order, before
    _summary picks from them: markup gone, section titles dropped, and a
    block (paragraph, list item, heading, line break, list, <div>) that ends
    without punctuation ending its sentence. One ending in a colon runs on
    into the list it opens ("Do not travel to: …"). The tests read every
    recorded advisory through it, so no title is glued onto a sentence.
    Given a list as `titles`, each title it drops is added to it as
    (where its markup starts in the description, the title), for _titles."""
    if not desc:
        return []
    text = re.sub(r"<!\[CDATA\[|\]\]>", "", desc)
    # Markup boundaries that are sentence breaks (\x01), handled before tags go:
    #  * the bold-italic change note ("...Advisory summary was updated</i>") has
    #    no full stop, so it ran into the next sentence and the bookkeeping
    #    filter dropped both. Its text stays (Vietnam's lead is inside it);
    #  * headings, as their own bold paragraph ("<p><b>Crime</b></p>", possibly
    #    in a <span>) or run into the text ("<b>Crime<br></b>Violent crime..."),
    #    read as "Crime Violent crime..." once tags were stripped. Dropped.
    text = re.sub(r"<p>\s*<b>\s*<i>(.*?)</i>\s*</b>\s*</p>", " \\1 \x01 ", text, flags=re.I | re.S)
    marked = text           # where each title's markup sits, for `titles`
    # What a bold line, a styled heading or a heading tag holds:
    #  * "lead": a level lead (a bold "Do not travel to Belarus due to:" is
    #    the lead, not a heading), kept as it is;
    #  * "intro": an instruction that opens a list ("Americans should
    #    reconsider travel to:" over Egypt's places), kept as it is, so it
    #    runs on into its list as the leads do. Cut off at its colon it read
    #    "Americans should reconsider travel to.";
    #  * "sentence": an instruction ("U.S. citizens in Russia should leave
    #    immediately", the item's most actionable line) or a whole statement
    #    (Afghanistan's "There is a high risk of wrongful detention of U.S.
    #    nationals in Afghanistan."), kept as a sentence of its own;
    #  * "title": a section title, dropped. Titles are noun phrases, short
    #    ("Crime", "U.S. embassy operations") or long ("Dual nationals and
    #    U.S. citizens of Chinese heritage", China; "Missile and drone attacks
    #    from Iran and threats from Houthis in Yemen", Saudi Arabia: a length
    #    test kept those as sentences), with or without a full stop ("Crime
    #    and kidnapping.", Ecuador) or a colon. An aside in brackets says
    #    nothing about which: Mexico's "U.S. government employee travel
    #    restrictions (U.S. citizens are strongly advised to follow):" is a
    #    title.
    #  A short line that ends in a full stop and has a verb ("Terrorists may
    #  attack.", "The airport has closed.") is a sentence; a short one with
    #  no verb ("Crime and kidnapping.") is a title. The feed's apostrophes
    #  are curly as often as straight ("don’t", Egypt).
    SAYS = r"\b(should|must|leave|depart|avoid|do not|don['’]t|won['’]t|can['’]t|are|is|will|cannot)\b"
    STATES = r"\b(has|have|had|was|were|been|may|can|could|might|remains?|continues?)\b"
    def kind(t):
        t = re.sub(r"\s+$", "", html.unescape(t).strip())
        if re.match(r"(exercise|reconsider|do not travel)\b", t, re.I):
            return "lead"
        bare = re.sub(r"\([^)]*\)", " ", t)
        says = re.search(SAYS, bare, re.I)
        if t.endswith(":"):
            return "intro" if says else "title"
        stop, states = re.search(r"[.!?]$", t), re.search(STATES, bare, re.I)
        if says or (stop and states) or (len(t.split()) > 6 and (stop or states)):
            return "sentence"
        return "title"
    def dropped(m, t):
        # Each pattern below only rewrites what it matches, so a title's
        # markup is still found as it was; one that isn't (a match spanning
        # an earlier cut) goes last.
        t = " ".join(html.unescape(t).split()).rstrip(" :.")
        if titles is not None and t and "\x01" not in t:
            at = marked.find(m.group(0))
            titles.append((at if at >= 0 else len(marked), t))
        return " \x01 "
    def heading(m):
        t = m.group(1).strip()
        if not html.unescape(t).strip():
            return m.group(0)       # a styled span holding only a line break is no title
        k = kind(t)
        if k == "title":
            return dropped(m, t)
        if k != "sentence" or re.search(r"[.!?]\s*$", t):
            return m.group(0)
        return " " + t.rstrip(":;, ") + ". "
    # The bold tag may carry a style of its own, here and below (Oman's
    # "<p><b style='white-space: initial;'>Armed conflict</b></p>", Gaza's
    # "Terrorism").
    text = re.sub(r"<p>\s*(?:<span[^>]*>\s*)?<b\b[^>]*>([^<]{1,80})</b>(?:\s|&nbsp;)*(?:</span>\s*)?</p>",
                  heading, text, flags=re.I)
    text = re.sub(r"<b\b[^>]*>\s*([^<]{1,60}?)<br\s*/?>\s*</b>", heading, text, flags=re.I)
    # …or closed before the break: "<p><b>U.S. government employee travel
    # restrictions</b><br> U.S. government employees…" (UAE, Guinea), and the
    # styled headings ("<span class='header-paragraph'>Crime<br></span>",
    # Mauritius; "…>Unrest</span></p>", Gabon) that read "Crime Most crimes…",
    # bold inside too ("…'header-paragraph'><b>Aviation safety</b></span>",
    # Somalia, quoted as a sentence "Aviation safety."), with a line break
    # styled on its own after the title (Belarus: "…><b>Ordered
    # departure</b><span class='header-callout'><br /></span></span>On
    # February 28, 2022…"). Colombia styles its titles as a callout instead:
    # "<span class='header-callout'>Demonstrations&nbsp;</span>".
    text = re.sub(r"<p>\s*(?:<span[^>]*>\s*)?<b\b[^>]*>([^<]{1,80})</b>\s*<br\s*/?>", heading, text, flags=re.I)
    text = re.sub(r"<span class=['\"]header-(?:paragraph|callout)['\"]>\s*(?:<(?:b|strong)\b[^>]*>\s*)?([^<]{1,80}?)\s*"
                  r"(?:</(?:b|strong)>\s*)?(?:<br\s*/?>\s*)?"
                  r"(?:<span class=['\"]header-callout['\"]>(?:\s|&nbsp;|<br\s*/?>)*</span>\s*)?</span>",
                  heading, text, flags=re.I)
    # Section titles in heading tags (the feed's template since 2026:
    # "<h5>Crime</h5>", "<h5><b>Terrorism</b></h5>") ran into the sentence
    # after them once tags went: Belgium's tip quoted "…due to crime,
    # terrorism, and unrest. Crime Petty crime is common…", Ukraine's
    # "…war. U.S. embassy operations The Embassy is open…". A heading tag is
    # its own block: it ends whatever came before it, and the title in it is
    # dropped. Whatever else it holds stays, as a paragraph of its own: a
    # lead, an intro, a sentence (see kind), and the body that follows a
    # title already cut above (Belarus, Mauritius: a header-paragraph span,
    # then the text, all inside one <h4>).
    def heading_tag(m):
        inner = m.group(2)
        t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", inner)).split())
        if "\x01" in inner or kind(t) != "title":
            return " \x01 <p>%s</p> " % inner
        return dropped(m, t)
    text = re.sub(r"<(h[1-6])\b[^>]*>(.*?)</\1\s*>", heading_tag, text, flags=re.I | re.S)
    INL = r"</?(?:span|b|i|em|strong|u|a|font)\b[^>]*>"
    # A list's lead-in on its own ("If you decide to travel to Tonga:" over a
    # list of tips; Yemen's ends a paragraph) says nothing without the list:
    # it ends the sentence before it and is dropped. Only as a whole sentence
    # that ends its block: "If you decide to travel to Belgium, avoid the
    # north: it is unsafe." is an instruction, and stays.
    text = re.sub(r"(?:^|(?<=>)|(?<=[.!?]))(?:\s|&nbsp;)*(?-i:If) you decide to travel"
                  r"(?:\s+to\b(?:[^.:!?,<]|" + INL + r"){0,80})?:"
                  r"(?=(?:\s|&nbsp;|" + INL + r")*(?:</?(?:p|li|ul|ol|div|h[1-6])\b|<br\b|$))",
                  " \x01 ", text, flags=re.I)
    # An inline tag INSIDE a word is no word break ("a<b>rbitrary",
    # "citizen</span>s", "W<u>eather"): the feed's markup split words, and
    # quoted back they read "a rbitrary". Only where one side is a single
    # letter — "caution</b>in Mexico" stays two words.
    # A block that ends without punctuation ends its sentence: "Exercise normal
    # precaution<p>in Aruba</p> <p>Aruba is…" and Afghanistan's "…for any
    # reason</span></p>" were quoted as one run-on sentence.
    # So does a list or a <div> (Greece's text is one).
    text = re.sub(r"(?<=[A-Za-z0-9)])((?:\s|&nbsp;|</(?:span|b|i|em|strong|u|a|font)>)*)"
                  r"(</p>|</li>|<br\s*/?>|</div>|</ul>|</ol>)", r".\1\2", text, flags=re.I)
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"(?<![A-Za-z])([A-Za-z])" + INL + r"(?=[a-z])", r"\1", text, flags=re.I)
        text = re.sub(r"(?<=[a-z])" + INL + r"([a-z])(?![A-Za-z])", r"\1", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    # "Read the entire Travel Advisory." is boilerplate in most items;
    # "Advisory summary:" is a section heading that survives tag-stripping (its
    # colon used to survive too: "...due to terrorism. : Terrorist groups...");
    # "Summary not available" is the feed's placeholder, glued onto the lead
    # ("Exercise normal precautionSummary not available").
    # A bare "Read the entire" also turns up before a link to another level's
    # area (Rwanda, Oct 2026: "Read the entire <a>Do not travel</a> to within
    # 10 kilometers..."), and was quoted as the row's summary.
    # Belize's "Please read the entire Travel Advisory." left a "Please".
    text = re.sub(r"\s*(?:Please\s+)?Read the entire(?:\s+Travel Advisory\.?)?", "", text, flags=re.I)
    text = re.sub(r"\bAdvisory summary\b\s*:?", "", text, flags=re.I)
    # One more heading that survives as text: the old template's "Country
    # Summary:" (Morocco's tip read "…due to terrorism. Country Summary:
    # Terrorist groups…"). It ends the sentence before it and is dropped;
    # only where it opens a sentence ("See the Country Summary: …" stays).
    text = re.sub(r"(^|[.!?]\s*|\x01\s*)Country Summary\s*:", "\\1 \x01 ", text, flags=re.I)
    text = re.sub(r"\s*Summary not available\.?", " \x01 ", text, flags=re.I)
    # Shield abbreviations the sentence splitter would break on ("...travel to
    # Japan, U.S. government employees...").
    text = text.replace("U.S.", "U\x00S\x00")
    parts = [re.sub(r"^[\s:;,.]+", "", p.replace("U\x00S\x00", "U.S."))
             for p in re.split(r"(?<=[.!?])\s+|\s*\x01\s*", text)]
    return [p for p in parts if p.strip()]


def _titles(desc):
    """The section titles ("Crime", "Armed Conflict") _sentences drops from an
    advisory, in the order the advisory gives them."""
    found = []
    _sentences(desc, titles=found)
    return [t for _, t in sorted(found, key=lambda f: f[0])]


def _summary(desc, level=None, iso=None, name_iso=None, full=False, any_level=False):
    """First two meaningful sentences of the advisory description, plain text.
    The description opens by restating the level ("Exercise increased caution
    in Mexico due to...") — that first sentence carries the WHY (due to
    terrorism, crime, and kidnapping), the next carries the flavor. Capped so
    a chatty advisory can't flood a guide page; the full text is one click
    away on the linked page.

    With `level`/`iso`/`name_iso`, the lead must be this row's own: in order of
    preference, this level's phrase naming this place; this level's phrase
    naming no other place; with `any_level` (the risk chips only), any level's
    phrase naming only this place. Failing those, lead sentences are dropped
    and the plain sentences quoted, so a summary never opens with another
    place's or another level's advisory: Rwanda's Level 3 item carried the
    Level 2 lead "Exercise increased caution in Rwanda due to crime and
    unrest", quoted as the reason beside a "Reconsider travel" pill."""
    if not desc:
        return ""
    parts = _sentences(desc)
    # Drop the bookkeeping sentences ("Reissued after periodic review...",
    # "An area of increased risk was added.") — they describe the document,
    # not the country — and the read-more boilerplate.
    BOILER = re.compile(r"reissued|periodic review|advisory level was|no changes to the risk"
                        r"|there (was|were) no changes? to the advisory level"
                        r"|risk indicators|updated? to reflect|w(as|ere) (added|updated|removed|combined)"
                        r"|country information page|travel guidance for"
                        r"|always exercise caution when traveling"
                        r"|smart traveler enrollment|general tips to stay safe", re.I)
    keep = [p.strip() for p in parts if p.strip() and not BOILER.search(p)]
    LEAD = re.compile(r"^(exercise|reconsider|do not travel)", re.I)
    # Headings glued onto the sentence that repeats them: "Level 3: Reconsider
    # Travel to Macau SAR Reconsider travel to Macau SAR due to..." / "Summary: ..."
    for i, p in enumerate(keep):
        p = re.sub(r"^(level \d:\s*|(advisory )?su+m+ary:?\s*)", "", p, flags=re.I)
        hits = list(re.finditer(r"\b(exercise|reconsider|do not travel)\b", p, re.I))
        if len(hits) >= 2 and hits[0].start() == 0 and "due to" not in p[:hits[1].start()].lower():
            p = p[hits[1].start():]
        keep[i] = p
    # An umbrella or unmatched row (no ISO of its own) names other places by
    # design ("…the French West Indies, which includes Guadeloupe,
    # Martinique…"): the lead test would drop its lead for Facebook plugs.
    if level in LEVEL_LEAD and name_iso is not None and iso:
        own_lvl = re.compile("^" + LEVEL_LEAD[level], re.I)
        tags = [(bool(LEAD.match(p)), bool(own_lvl.match(p))) + _names(p, iso, name_iso)
                for p in keep]
        pick = next((i for i, t in enumerate(tags) if t[1] and t[2] and not t[3]), None)
        if pick is None:
            pick = next((i for i, t in enumerate(tags) if t[1] and not t[3]), None)
        if pick is None and any_level:
            pick = next((i for i, t in enumerate(tags) if t[0] and t[2] and not t[3]), None)
        if pick is not None:
            keep = keep[pick:]
        else:
            keep = [p for p, t in zip(keep, tags) if not t[0]]
    else:
        # Anchor on the canonical lead ("Exercise increased caution in X due
        # to...", "Reconsider travel to X...") — everything before it is noise.
        for i, p in enumerate(keep):
            if LEAD.match(p):
                keep = keep[i:]
                break
    # Some items open with the bare level phrase as a heading fragment
    # ("Exercise increased caution") glued to the real sentence that repeats
    # it — drop the fragment when the next sentence starts the same way.
    if len(keep) >= 2 and LEAD.match(keep[1]) and len(keep[0]) < 40:
        keep = keep[1:]
    # A "normal precautions" advisory has said everything in sentence one —
    # every sentence after it is program plugs and generic tips, and padding a
    # Level 1 country's summary with them made safe places read scary.
    take = keep[:1] if keep and re.match(r"exercise normal precautions", keep[0], re.I) else keep[:2]
    # Hong Kong and Macau open with the lead twice ("…when traveling to the
    # Hong Kong SAR due to the arbitrary enforcement of local laws. Exercise
    # increased caution due to the arbitrary enforcement of local laws."): the
    # second says nothing new.
    # Only when both open with the same level phrase: Honduras's "Reconsider
    # travel… due to crime." is followed by "Do not travel to: Gracias a
    # Dios… due to crime.", a different, sterner message.
    STOP = {"the", "a", "an", "to", "for", "of", "and", "in", "us", "u", "s"}
    def _due(p):
        m = re.search(r"\bdue to\b(.*)", p, re.I)
        return {w for w in re.findall(r"[a-z]+", m.group(1).lower()) if w not in STOP} if m else None
    def _lead(p):
        m = LEAD.match(p)
        return m.group(1).lower() if m else None
    if len(take) == 2 and _lead(take[0]) and _lead(take[0]) == _lead(take[1]):
        a, b = _due(take[0]), _due(take[1])
        if a and b and len(a & b) >= 0.7 * len(b):
            take = take[:1]
    out = re.sub(r"\s+", " ", " ".join(take)).strip()
    out = re.sub(r"\s+([.,;])", r"\1", out)   # feed HTML leaves "Thailand ." artifacts
    if out and not LEAD.match(out) and len(out) < 40:
        return ""          # nothing informative survived; better silent than junk
    if re.fullmatch(r"(exercise normal precautions?|exercise increased caution|reconsider travel"
                    r"|do not travel)\.?", out, re.I):
        return ""          # a bare level phrase says no more than the level itself
    if full:
        return out
    if len(out) <= 280:
        return out
    # Cut at the last full sentence that fits, else at a word: a fixed 277
    # characters quoted the State Department mid-word ("U.S. pas...").
    cut = out[:280]
    # A sentence ends at punctuation before a capital, not after an initial
    # ("U.S. government", "D.C.").
    ends = [m.end() for m in re.finditer(r"[.!?](?= [A-Z])", cut)
            if not re.search(r"(?:^|[\s(])(?:[A-Z]\.)*[A-Z]\.$", cut[:m.end()])]
    if ends and ends[-1] >= 120:
        return cut[:ends[-1]]
    return cut[:279].rsplit(" ", 1)[0].rstrip(",;:") + "…"


# The reasons a US advisory gives for its level, in its own "due to" clause
# ("…due to crime, terrorism, and kidnapping"), as short labels so the Safety
# table can show them as chips — several of them the State Department's own
# risk indicators (Crime, Terrorism, Unrest, Health, Kidnapping, Natural
# disasters), the rest the advisories' own recurring words. Order is the
# advisory's: the first reason it names comes first. A reason no label fits
# becomes "Other" (the State Department's name for its catch-all indicator),
# so a row never looks complete when it isn't; the tip quotes the sentence.
# Read off the untruncated lead, not the 280-character summary — Hong Kong's
# clause fell past the cut ("…(SAR) due t...").
#
# Canada's leads (build_health.reasons) say the same things in other words,
# hence the wider patterns: "criminal activity", "banditry" and "gang
# violence" are Crime; "political tensions", "political instability", strikes,
# roadblocks and inter-ethnic or sectarian violence are Unrest (the State
# Department's civil-unrest indicator is about political, religious and
# ethnic instability); "ongoing conflict", "armed groups" and
# "airstrikes" are Armed conflict. Canada's commonest reason — "the volatile
# security situation in the region" — names no risk this list has, so it
# stays "Other", with the sentence in the tip.
RISK_WORDS = [
    ("Crime", r"\bcrim(e|inal)|\bgangs?\b|gang-related|bandit|spiked (?:food|drinks?)"),
    ("Terrorism", r"terror"),
    ("Unrest", r"unrest|\bpolitic|demonstration|(?<!drone )(?<!air )(?<!missile )(?<!rocket )\bstrikes\b"
               r"|general strike|roadblock|blockade|social (?:conflict|tension)"
               r"|inter-?ethnic|inter-?communal|sectarian"),
    ("Kidnapping", r"kidnap|hostage"),
    ("Armed conflict", r"armed (?:conflict|clash|group|attack)|(?<!social )\bconflicts?\b|\bwar\b|drone"
                       r"|missile|military|air ?strike"),
    ("Landmines", r"landmine|land mine"),
    ("Explosives", r"unexploded(?! land ?mines?)|ordnance|\bUXO\b|\bIEDs?\b|improvised explosive"),
    ("Detention", r"\bdetention|\barrest|exit bans?|detain"),
    ("Arbitrary laws", r"arbitrary enforcement"),
    # "Medical", not "Health care": in the Safety table the 🚨 Risks column
    # sits beside the 💉 Health column, and Comoros's "Limited help · Health
    # care" chip read as the Health column's word said twice. The advisories
    # mean the care itself ("inadequate medical facilities", "limited health
    # care"). One word, not "Medical care": that was 7px wider than "Health
    # care" and at 1280 Ghana's fourth chip (Anti-LGBTQI+, 303px of a 297px
    # cell) folded into a "+1" that "Health care" had left standing.
    ("Medical", r"health ?care|health (infrastructure|services|system|facilit)|medical"),
    ("Health", r"\bhealth\b(?! ?care| infrastructure| services| system| facilit)|ebola|disease|outbreak"),
    ("Limited help", r"consular|emergency services|ability to (help|assist|provide)"),
    ("Natural disasters", r"natural disaster|weather|environmental hazard|hurricane|earthquake|volcan"),
    ("Piracy", r"pirac"),
    ("Anti-LGBTQI+", r"\bgay\b|lesbian|lgbt|same-sex"),
]


def _risks(lead, level=None, sentences=True):
    """['Crime', 'Terrorism', …] from the lead's "due to" clauses, or [].

    Every clause counts (Hong Kong's first one arrived as "a rbitrary"), but
    at Level 1 only the country's own "Exercise normal precautions…" sentence:
    Senegal's "Exercise increased caution in the Casamance region due to crime
    and landmines" is one region's reasons, not the country's. An advisory
    above Level 1 that gives no "due to" still names its dangers in its
    opening lines (Uganda: "Violent crime is a real danger"), so those are
    read instead — never at Level 1, where general tips would become risks —
    unless `sentences` is off (see _item_risks)."""
    text = (lead or "").replace("U.S.", "US")
    sents = re.split(r"(?<=[.!?])\s+", text)
    # Reasons come from the advisory's own level sentences ("Exercise…",
    # "Reconsider…", "Do not travel…"), not from others that happen to say
    # "due to" — the DRC's "Due to the Ebola outbreak, the Department of
    # Homeland Security has implemented new restrictions" is an entry rule,
    # the UAE's "…due to UAE government restrictions" is about US staff.
    lead_re = r"exercise normal precaution" if (level or 0) <= 1 else r"exercise|reconsider|do not travel"
    lead_text = " ".join(x for x in sents if re.match(lead_re, x, re.I))
    full_text = text
    text = lead_text
    # "due to:" opens a list whose items are sentences of their own (Russia:
    # "…due to: Danger associated with the continuing war… The risk of
    # harassment or wrongful detention…"): everything after the colon counts.
    listed = re.search(r"(?:^|[.!?]\s+)(?:exercise|reconsider|do not travel)[^.]*?\bdue to:\s+(.+)", full_text, re.I | re.S)
    clauses = [listed.group(1)] if listed else []
    clauses += re.findall(r"\bdue to(?!:)\s+(.+?)(?:\.(?=\s|$)|$)", text, re.I | re.S)
    fallback = not clauses and (level or 0) >= 2
    if fallback and not sentences:
        return []
    if fallback:
        clauses = [full_text]
    clause = " / ".join(clauses)
    if not clause:
        return []
    # Not "Other" in the fallback, which reads whole sentences rather than a
    # list of reasons.
    return label_reasons(clause, other=not fallback)


def _title_risks(desc, level=None):
    """['Crime', 'Terrorism', …] from the advisory's section titles, or [].

    Above Level 1 the feed's template gives each risk a section of its own
    ("<h5><b>Crime</b></h5>", "Armed Conflict"), and those titles are the
    reasons when the lead names none: Mali's "Do not travel to Mali for any
    reason." has no "due to", but its sections are Crime, Terrorism,
    Kidnapping, Unrest, Armed Conflict and Health. A title is a reason only
    when the risk vocabulary has a word for it ("Air Travel" and "U.S.
    government employee travel restrictions" are not), so no "Other". Never
    at Level 1, whose titles are general tips ("Soufrière Hills volcano",
    "State of Exception"). A "Health" title is Health, as a bare "health" in
    a "due to" is (Lesotho's "due to crime and health", over a Health section
    word for word Liberia's); "Medical" is for a lead naming the care itself
    ("inadequate health infrastructure": The Gambia, Sierra Leone)."""
    if (level or 0) < 2:
        return []
    return label_reasons(" / ".join(_titles(desc)), other=False)


def _item_risks(desc, level, iso, name_iso):
    """(risks, whether every one is a section title) for a US row, the risks
    from the first of:
      * the "due to" of the lead naming the place (any level, see _summary);
      * the "due to" of a lead naming no place: Afghanistan's "Do not travel
        to Afghanistan for any reason" beside "Do not travel due to civil
        unrest, crime…". No ISO names that one first;
      * the section titles (_title_risks), the advisory's own list of its
        risks, followed by any risk the sentences read for a lead with no
        "due to" name that they don't (first the lead naming the place's,
        then the other's; see _risks). Those sentences named only Crime for
        Liberia ("Exercise increased caution" and then "Violent crime… are
        common"), whose sections are Crime, Unrest and Health, and nothing
        for Mali; added to, not replaced, so a section list that misses a
        risk the opening names can't drop it."""
    own = _summary(desc, level, iso, name_iso, full=True, any_level=True)
    found = _risks(own, level, sentences=False)
    if found:
        return found, False
    placeless = _summary(desc, level, "", name_iso, full=True)
    found = _risks(placeless, level, sentences=False)
    if found:
        return found, False
    titled = _title_risks(desc, level)
    said = _risks(own, level) or _risks(placeless, level)
    extra = [r for r in said if r not in titled]
    return titled + extra, bool(titled) and not extra


def label_reasons(clause, other=True):
    """['Crime', 'Terrorism', …] for a government's own list of reasons — the
    words after "due to" — in the order the list names them. Shared by the US
    feed (_risks) and Canada's pages (build_health), so one vocabulary covers
    every government the Safety table quotes. With `other`, a listed reason no
    label fits adds "Other" (see unlabelled)."""
    clause = clause or ""
    hits = {}
    for label, pat in RISK_WORDS:
        f = re.search(pat, clause, re.I)
        if f:
            hits[label] = f.start()
    if other:
        for pos, _part in unlabelled(clause)[:1]:
            hits["Other"] = pos
    return [label for label, _ in sorted(hits.items(), key=lambda kv: kv[1])]


def unlabelled(clause):
    """[(position, text)] for the reasons in a "due to" list that no label
    fits. Items are split on commas, semicolons, "and", "or" and full stops;
    one-word leftovers are fragments of a split ("…war between Russia / and
    Ukraine"), not reasons."""
    out = []
    for m in re.finditer(r"[^,;.]+", clause or ""):
        where = False
        for pm in re.finditer(r"(?:(?!\s+(?:and|or)\s+).)+", m.group(0)):
            part = pm.group(0)
            head = re.sub(r"^\s*(?:(?:and|or)\s+)?", "", part)
            words = re.sub(r"^(?:\s*(?:the|a|an|risk|risks|of|threat|potential|and|or)\b)+", "", part.strip(), flags=re.I).split()
            # Not reasons: qualifiers of the one before ("crime, especially in
            # Nassau and Freeport", "terrorism, particularly against Western
            # interests", "gang-related and other violence"), and an "and"
            # inside a place ("…unexploded ordnance on roads and bridges in
            # certain areas") — though "…crime in some regions and the
            # tensions that exist in the Sahel region" is a second reason, and
            # says so with "the".
            skip = re.match(r"(?:especially|particularly|notably|mainly|including|elsewhere|other)\b", head, re.I) \
                or (where and not re.match(r"(?:the|a|an|its|their)\b", head, re.I))
            if len(words) >= 2 and not skip and not any(re.search(p, part, re.I) for _, p in RISK_WORDS):
                out.append((m.start() + pm.start(), part.strip()))
            if re.search(r"\b(?:in|on|near|along|throughout|across|outside|within)\s", part, re.I):
                where = True
    return out


def _change(desc):
    """'up' if the advisory level was raised (riskier), 'down' if lowered."""
    if not desc:
        return None
    text = re.sub(r"<[^>]+>", " ", desc)
    m = re.search(r"\b(increased|raised|decreased|lowered)\b[^.]{0,40}\bLevel\b"
                  r"|advisory level was (increased|raised|decreased|lowered)", text, re.I)
    if not m:
        return None
    word = (m.group(1) or m.group(2) or "").lower()
    return "up" if word in ("increased", "raised") else "down"


def _pubdate(raw):
    """'Fri, 10 Jul 2026' -> '2026-07-10' (empty on anything unparseable)."""
    m = re.search(r"\d{1,2} \w{3} \d{4}", raw or "")
    if not m:
        return ""
    try:
        import datetime
        return datetime.datetime.strptime(m.group(0), "%d %b %Y").date().isoformat()
    except ValueError:
        return ""


def _tag(block, tag):
    m = re.search(r"<{0}>(.*?)</{0}>".format(tag), block, re.S)
    if not m:
        return ""
    val = m.group(1)
    cdata = re.match(r"\s*<!\[CDATA\[(.*?)\]\]>\s*$", val, re.S)
    return (cdata.group(1) if cdata else val).strip()


def _fetch_text(url, retries=3):
    """GET text with the same retry/backoff as rates.fetch_json. This was the one
    unretried fetch in the monthly digest, so a single travel.state.gov blip
    lost the month's issue."""
    import time
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 fx-tracker/1.0"})
    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=rates.TIMEOUT, context=rates._SSL) as resp:
                return resp.read().decode("utf-8", "replace")
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            last = e
            code = getattr(e, "code", None)
            if code is not None and 400 <= code < 500:
                raise
            if attempt < retries - 1:
                time.sleep(1.5 * (attempt + 1))
    raise last
