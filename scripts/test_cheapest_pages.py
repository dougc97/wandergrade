#!/usr/bin/env python3
"""/cheapest and /cheapest/<month> (fxtracker/render_cheapest.py and the
server's route), from fixtures: no network, no server process beyond a
loopback one for the routes.

    /usr/bin/python3 scripts/test_cheapest_pages.py

What it holds the code to:
  * the year: a month's next occurrence counting the current month, for
    every month seen from every day class in October and in December;
  * the ranking on production data (scripts/fixtures/cheapest_2026-10-23.json,
    GETs of /api/rates, the three /api/advisories, /api/flights?origin=US,
    /api/flight-value?origin=US and /ppp.json): each month's rows are exactly
    picks._score's US-edition output (computed here the way the parity
    harness computes it) filtered by the rule and sorted as build_variant
    sorts, and each row prints that same score's grade, score and price;
  * the rule at its edges with a stand-in scorer: 50% in and 51% out, 70 in
    and 69 out, US Level 2 in and 3 out, a gap-fill never a US rating, any
    government's own Level 4 out (a territory by its parent's), unrated out,
    ties by the unrounded score and then the name;
  * fares: the month's picks.month_fare with its flightvalue.band word, an
    em dash and the one footnote otherwise; dashes and not degraded when no
    fare source is configured;
  * degraded (no-store, said on the page): each advisory list missing, the
    rates or PPP or climate or snapshot missing, fares still loading, a
    failing refresh; with prices, climate or every US level missing the page
    says the list isn't available — never "0 countries" or "No country
    meets", in the page or its description;
  * the Left-out line names the guide countries missing from the State
    Department's feed that would otherwise qualify (Côte d'Ivoire, the
    Republic of Congo), the hub every month's; one country reads singular;
    phone labels match the headers; the alternative-rate † and its note;
    a feed date after today is never the "newest advisory";
  * titles <= 60 and descriptions <= 157, all 13 unique, no "best time";
    one h1, no ad-blocker class names, real guide links, prev/next/hub and
    /safe-and-cheap links, HTML that parses, no "None";
  * the server: 200 for the 13 paths (cached 5 min, or no-store degraded),
    301 for a trailing slash (query kept), 404 for anything else under
    /cheapest/, HEAD, the memo (one render for repeated requests and equal
    curves; a new one for a refreshed list, changed curves, a new fares
    state, a new UTC day), no upstream call on the request path with the
    rates, PPP and a list cold (urlopen and the fetchers patched to record
    and raise), the sitemap's 13 URLs at the data's date, llms.txt;
  * the footer: Cheapest by month, Dollar strength and Privacy linked exactly
    once in the footer of the homepage, the guides, /data, 404, /privacy and
    the list pages (index.html's own footer and _shell_page's), with no
    {{FOOTER_*}} token left to fill.
"""
import copy
import datetime
import html.parser
import json
import os
import re
import sys
import threading
import time
import types
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fxtracker import advisories, flightvalue, geo, guide_sizers, picks, pricelevel  # noqa: E402
from fxtracker import render_cheapest as RC, render_guide as rg, render_lists as RL  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []

FIX = json.load(open(os.path.join(ROOT, "scripts", "fixtures", "cheapest_2026-10-23.json"), encoding="utf-8"))
for _it in FIX["adv_us"]["items"]:
    if not _it.get("via"):
        _it["level_text"] = advisories.LEVEL_TEXT[_it["level"]]
CLIM = json.load(open(os.path.join(ROOT, "public", "climate.json"), encoding="utf-8"))
FACTS = json.load(open(os.path.join(ROOT, "public", "guide-facts.json"), encoding="utf-8"))
TODAY = "2026-10-23"
FETCHED = {"us": 1792735200, "ca": 1792735300, "de": 1792735400}   # 2026-10-23 UTC
CENT = geo.country_centroids()
GUIDES = {iso for _s, iso in rg.all_slugs()}


def fx():
    return copy.deepcopy(FIX)


def render(f=None, **kw):
    f = f or FIX
    args = dict(flights=f["flights"], fv=f["fv"], fares_state="warm", fetched=FETCHED, today=TODAY, cent=CENT)
    args.update(kw)
    return RC.pages(f["adv_us"], f["adv_ca"], f["adv_de"], f["rates"], f["ppp"], CLIM, FACTS, **args)


class Check(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.h1, self.names, self.hrefs, self.text, self.open = 0, [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.h1 += tag == "h1"
        for k in ("class", "id"):
            if a.get(k):
                self.names += a[k].split()
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag not in ("br", "meta", "link", "img", "input"):
            self.open.append(tag)

    def handle_endtag(self, tag):
        if self.open and self.open[-1] == tag:
            self.open.pop()
        else:
            raise ValueError("unbalanced </%s> (open: %s)" % (tag, self.open[-3:]))

    def handle_data(self, data):
        self.text.append(data)


FORBIDDEN = re.compile(r"^(ad|adv|sponsor|banner|promo)|advert", re.I)


def parse(page):
    c = Check()
    c.feed(page["html"])
    c.close()
    return c


# --- the year -------------------------------------------------------------------------
oct_days = ["2026-10-01", "2026-10-15", "2026-10-31"]
dec_days = ["2026-12-01", "2026-12-31"]
yr_oct = all(RC.year_for(m, d) == (2026 if m >= 10 else 2027) for d in oct_days for m in range(1, 13))
yr_dec = all(RC.year_for(m, d) == (2026 if m == 12 else 2027) for d in dec_days for m in range(1, 13))
results.append(ok(yr_oct, "October: October to December are 2026, January to September 2027 (%s)" % ", ".join(oct_days)))
results.append(ok(yr_dec, "December: December is 2026, January to November 2027 (%s)" % ", ".join(dec_days)))
results.append(ok(RC.year_for(1, "2027-01-05") == 2027 and RC.year_for(12, "2027-01-05") == 2027,
                  "January 2027: January is this year, December too"))
results.append(ok(RC.month_order("2026-10-23")[:3] == [10, 11, 12] and RC.month_order("2026-10-23")[-1] == 9,
                  "the hub's rows start at this month"))
results.append(ok([RC.month_of(RC.path_for(m)) for m in range(1, 13)] == list(range(1, 13))
                  and RC.month_of("/cheapest/November") is None and RC.month_of("/cheapest/nov") is None
                  and RC.month_of("/cheapest") is None and len(set(RC.PATHS)) == 13,
                  "13 paths, the months in lowercase English only"))
P = render(today=TODAY)
P_dec = render(today="2026-12-10")
results.append(ok(P["/cheapest/october"]["year"] == 2026 and P["/cheapest/september"]["year"] == 2027
                  and "October 2026" in P["/cheapest/october"]["title"] and "September 2027" in P["/cheapest/september"]["title"]
                  and P_dec["/cheapest/november"]["year"] == 2027 and P_dec["/cheapest/december"]["year"] == 2026,
                  "titles carry the year: October 2026, September 2027; from December, November 2027"))

# --- the ranking on production data -------------------------------------------------------
rate_by = {r["code"]: r["rate_now"] for r in FIX["rates"]["rows"]}
strength = {r["code"]: r["strength_pct"] for r in FIX["rates"]["rows"]}
adv_by = picks.advisory_levels(FIX["adv_us"]["items"])
fit = pricelevel.plausibility_fit(FIX["ppp"], rate_by, picks.CUR_BY_ISO)
anchor = picks._price_level("US", FIX["ppp"], rate_by, fit) or 1
fares = picks.fare_context(FIX["flights"], CENT)
fares["fv"] = FIX["fv"]
own = {s: advisories.own_levels(FIX["adv_" + s]) for s in ("us", "ca", "de")}


def expected(month):
    keep = []
    for iso in picks.CUR_BY_ISO:
        if iso not in GUIDES or "-" in iso:
            continue
        s = picks._score(iso, month, FIX["ppp"], CLIM, rate_by, strength, adv_by, fit, fares, anchor,
                         home_iso="US", home_cur="USD")
        if not s or own["us"].get(iso) not in (1, 2):
            continue
        if advisories.dnt_for(iso, own, guide_sizers.ADV_PARENT):
            continue
        if pricelevel.js_round(100 * s["pl"]) > 50 or s["wx"] is None or s["wx"] < 70:
            continue
        if rg.visitor_fee(iso):            # a mandatory daily visitor fee (review #10)
            continue
        keep.append(s)
    keep.sort(key=lambda s: (-s["value"], -s["raw"], s["name"]))
    return keep


same, row_ok, total = [], [], 0
for m in range(1, 13):
    exp = expected(m)
    page = P[RC.path_for(m)]
    total += len(exp)
    if page["isos"] == [s["iso"] for s in exp]:
        same.append(m)
    trs = re.findall(r"<tr><td class=\"num\".*?</tr>", page["html"], re.S)
    good = len(trs) == len(exp)
    for s, tr in zip(exp, trs):
        g = picks.grade(s["value"])
        good = good and ('>%s</span> %d<' % (g, s["value"]) in tr
                         and '"Prices"><span class="v">%d%%<' % pricelevel.js_round(100 * s["pl"]) in tr
                         and "/guide/" in tr and "<strong>%d</strong>" % s["wx"] in tr)
    row_ok.append(good)
results.append(ok(len(same) == 12 and total > 200,
                  "every month's rows are picks._score's US output, ruled and sorted as build_variant sorts "
                  "(%d rows over 12 months; counts %s)" % (total, [P[RC.path_for(m)]["counts"]["rows"] for m in range(1, 13)])))
results.append(ok(all(row_ok), "each row prints that score's grade, score, price and weather"))
nov = P["/cheapest/november"]
all_rows = [(m, i) for m in range(1, 13) for i in P[RC.path_for(m)]["isos"]]
results.append(ok(all(own["us"].get(i) in (1, 2) and not advisories.dnt_for(i, own, guide_sizers.ADV_PARENT)
                      and i in GUIDES and "-" not in i for _m, i in all_rows),
                  "no row is US Level 3-4, anyone's do not travel, a non-guide or a subdivision"))
via_only = {it["iso"] for it in FIX["adv_us"]["items"] if it.get("via")}
results.append(ok(not ({i for _m, i in all_rows} & via_only),
                  "no country the US list only gap-fills (%d such) is ever a row" % len(via_only)))
# DE or CA Level 4 while the US says 1-2: excluded although cheap with good weather.
de4 = sorted(i for i, l in own["de"].items() if l == 4 and own["us"].get(i) in (1, 2))
ca4 = sorted(i for i, l in own["ca"].items() if l == 4 and own["us"].get(i) in (1, 2))
results.append(ok(not ({i for _m, i in all_rows} & set(de4 + ca4)),
                  "Germany's or Canada's own Level 4 keeps a US Level 1-2 country off (%s)"
                  % ((de4 + ca4) or "none in this data; the mutations below make one")))

# Mutations of the real data: the top November row leaves for each rule.
top = nov["isos"][0]


def without_top(f, label):
    p = render(f)["/cheapest/november"]
    results.append(ok(top not in p["isos"] and p["isos"] == [i for i in nov["isos"] if i != top],
                      "%s: %s leaves November, the rest keep their order" % (label, top)))


f = fx()
next(it for it in f["adv_us"]["items"] if it.get("iso") == top and not it.get("via"))["level"] = 3
without_top(f, "US Level 3")
f = fx()
next(it for it in f["adv_de"]["items"] if it.get("iso") == top)["level"] = 4
without_top(f, "Germany's own Level 4")
f = fx()
next(it for it in f["adv_ca"]["items"] if it.get("iso") == top)["level"] = 4
without_top(f, "Canada's own Level 4")
f = fx()
it = next(it for it in f["adv_us"]["items"] if it.get("iso") == top and not it.get("via"))
it.update(via="ca", via_name="Global Affairs Canada", level=1)
without_top(f, "a Canadian gap-fill in the US list")
f = fx()
f["adv_us"]["items"] = [it for it in f["adv_us"]["items"] if it.get("iso") != top]
f["adv_ca"]["items"] = [it for it in f["adv_ca"]["items"] if it.get("iso") != top]
f["adv_de"]["items"] = [it for it in f["adv_de"]["items"] if it.get("iso") != top]
without_top(f, "rated by nobody")

# A mandatory daily visitor fee (review #10): a stand-in scorer puts Bhutan
# (visa.json's US$100 a night) inside every other rule in November; it stays
# off, is named under the table with its price and fee, and the rule says so.
def _bt_score(iso, month, *a, **k):
    s = picks._score(iso, month, *a, **k)
    if iso == "BT" and s:
        s = dict(s, wx=max(s["wx"] or 0, 90), pl=0.25)
    return s


BTP = render(score=_bt_score)
bnov = BTP["/cheapest/november"]
_bl = re.search(r'<p class="sub feeout">(.*?)</p>', bnov["html"])
results.append(ok(RC.why_out("BT", _bt_score("BT", 11, FIX["ppp"], CLIM, rate_by, strength, adv_by, fit, fares, anchor,
                                             home_iso="US", home_cur="USD"), RC.context(
                      FIX["adv_us"], FIX["adv_ca"], FIX["adv_de"], FIX["rates"], FIX["ppp"], CLIM, FACTS)) == "fee"
                  and "BT" not in bnov["isos"] and bnov["fee"] == ["BT"] and _bl
                  and '<a href="/guide/bhutan">Bhutan</a> (25% <span class="fee"' in _bl.group(1)
                  and "+ $100/night fee</span>)" in _bl.group(1),
                  "Bhutan meeting every other rule is left out for its fee, named under the table with its price "
                  "and fee"))
# On production data the one fee country is Bhutan, named in exactly the months whose
# Weather score meets the rule: with Paro's own station rain (build_climate.STATION_RAIN,
# 2026-11-24) that is most of the year; the reanalysis's rain had kept it under.
_bt_wx = ["/cheapest/" + rg.MON_FULL[m].lower() for m in range(12) if CLIM["BT"]["scores"][m] >= RC.MIN_WX]
_named = sorted(k for k, p in P.items() if p.get("fee"))
results.append(ok(all("no mandatory daily visitor fee" in p["html"] and "countries with a mandatory daily visitor fee"
                      in p["html"] for p in P.values())
                  and all(p.get("fee") in (None, [], ["BT"]) for p in P.values())
                  and _named == sorted(_bt_wx) and len(_bt_wx) >= 6
                  and all(('class="sub feeout"' in P[k]["html"]) == (k in _bt_wx) for k in P if k != "/cheapest"),
                  "every page states the fee rule and the Left-out clause; on production data the one fee country "
                  "named is Bhutan, in the %d months its weather meets the rule (%s)"
                  % (len(_bt_wx), " ".join(k.split("/")[-1][:3] for k in _bt_wx))))

# Fares: month_fare's price and band; a dash and the footnote otherwise.
fare_rows, dash_rows, fare_good = 0, 0, True
for s in expected(11):
    tr = re.search(r'<tr><td class="num"[^<]*</td><td class="name"[^>]*><span class="rk">\d+\.</span> [^<]*'
                   r'<a href="/guide/[a-z0-9-]+">%s</a>.*?</tr>' % re.escape(rg.name_for_iso(s["iso"])),
                   nov["html"], re.S).group(0)
    mf = picks.month_fare(FIX["fv"], s["iso"], 11)
    if mf:
        fare_rows += 1
        band = flightvalue.band(mf[0], FIX["fv"]["countries"][s["iso"]])
        fare_good = fare_good and ('$%s <span class="fvband %s"' % (format(mf[0], ","), band) in tr
                                   and ">%s</span>" % RC.FV_WORD[band] in tr)
    else:
        dash_rows += 1
        fare_good = fare_good and '"Fare" class="nil"><span class="v">—<sup class="fn">*</sup>' in tr
results.append(ok(fare_good and fare_rows > 5 and dash_rows > 5,
                  "November fares: month_fare's price with its Low/Typical/High band (%d rows), a dash with the "
                  "footnote mark otherwise (%d rows)" % (fare_rows, dash_rows)))
results.append(ok(nov["html"].count("Fares are cached searches, not live prices, and many months have none") == 1,
                  "one footnote on the fares"))
# The fare links (review #6): with the production shape — the fares' hub
# and each month's [price, city] — each shown fare links to a live search of
# that route, the city that month's fare is to, leaving the 15th (tomorrow
# once past) for 10 days, with the marker; the * note then names the
# commission. The trimmed fixture has neither, so its fares stay plain text.
results.append(ok("farelink" not in nov["html"] and "commission" not in nov["html"],
                  "no hub in the fares: no fare links and no affiliate wording"))
fl = fx()
fl["flights"]["hub"] = "NYC"
_dest_of = {r["iso"]: r.get("dest") for r in fl["flights"]["countries"]}
for _iso, _c in fl["fv"]["countries"].items():
    for _k, _rec in (_c.get("curve") or {}).items():
        if _iso == "TH" and _k == "2026-11":
            _rec.append("HKT")                       # this month's fare is to another city than the row's
        elif _dest_of.get(_iso):
            _rec.append(_dest_of[_iso])
FL = render(fl)
fnov = FL["/cheapest/november"]
links = re.findall(r'<a class="farelink" href="([^"]+)" target="_blank" rel="sponsored nofollow noopener" '
                   r'title="Cached fare: check it live on Aviasales">\$([\d,]+)&nbsp;↗</a> <span class="fvband', fnov["html"])
_want = []
for s in expected(11):
    mf = picks.month_fare(fl["fv"], s["iso"], 11)
    if mf and flightvalue.band(mf[0], fl["fv"]["countries"][s["iso"]]):
        rec = fl["fv"]["countries"][s["iso"]]["curve"]["2026-11"]
        _want.append(("https://www.aviasales.com/search/NYC1511%s25111?marker=738472" % rec[1], format(mf[0], ",")))
results.append(ok(links == [(html.unescape(u), p) for u, p in _want] and len(links) == fare_rows,
                  "November: every shown fare links to NYC -> that month's city, 15 Nov to 25 Nov, marker 738472 "
                  "(%d links): %s" % (len(links), links[:1])))
results.append(ok("TH" not in fnov["isos"] or "NYC1511HKT25111" in fnov["html"],
                  "a month whose fare is to another city searches that city (Thailand: HKT)"))
results.append(ok(fnov["html"].count("Fares ↗ open a live search on Aviasales: affiliate links, so booking through "
                                     "them may earn us a commission, at no extra cost to you.") == 1
                  and all(("commission" in p["html"]) == ("farelink" in p["html"]) for p in FL.values()),
                  "the * note names the commission exactly where a page has fare links"))
results.append(ok(RC.search_url("NYC", "BKK", "2026-10", "2026-10-23") ==
                  "https://www.aviasales.com/search/NYC2410BKK03111?marker=738472"
                  and RC.search_url("NYC", "BKK", "2027-02", "2026-10-23").startswith(
                      "https://www.aviasales.com/search/NYC1502BKK25021")
                  and RC.search_url("NYC", "BKK", None, "2026-10-23") ==
                  "https://www.aviasales.com/search/NYC2212BKK01011?marker=738472"
                  and RC.search_url(None, "BKK", "2027-02", "2026-10-23") is None
                  and RC.search_url("NYC", None, "2027-02", "2026-10-23") is None,
                  "search_url is app.js flightSearchURL: the 15th, tomorrow once that has passed, 60 days out "
                  "without a month, 10 nights; none without a hub or a city"))
_nolist = RC.pages(fl["adv_us"], None, fl["adv_de"], fl["rates"], fl["ppp"], CLIM, FACTS, flights=fl["flights"],
                   fv=fl["fv"], fares_state="warm", fetched=FETCHED, today=TODAY, cent=CENT)
results.append(ok("farelink" not in _nolist["/cheapest/november"]["html"]
                  and "commission" not in _nolist["/cheapest/november"]["html"],
                  "a list not in hand (Canada's): no fare links, as a guide offers no booking then"))
off = render(flights=None, fv=None, fares_state="off")["/cheapest/november"]
results.append(ok(not off["degraded"] and "fvband" not in off["html"] and off["counts"]["rows"] > 0,
                  "no fare source configured: every fare a dash, the page not degraded for that"))
results.append(ok(not nov["degraded"] and nov["lastmod"] == "2026-10-23" and P["/cheapest"]["lastmod"] == "2026-10-23",
                  "complete inputs: not degraded; lastmod is the rates' own date"))
results.append(ok("Level 1: Exercise normal precautions" in nov["html"]
                  and "Level 2: Exercise increased caution" in nov["html"]
                  and 'title="U.S. State Department: Exercise Normal Precautions, dated' in nov["html"],
                  "the US advisory in the State Department's own words, its date in the tooltip"))
th = next(s for s in expected(11) if s["iso"] == "TH") if "TH" in nov["isos"] else None
results.append(ok(th is None or "measured at Bangkok" in nov["html"],
                  "the weather tooltip names the sample place where climate.json has one"))
results.append(ok(re.search(r"<strong>\d+</strong> · -?\d+°C / -?\d+°F", nov["html"]) is not None
                  and "average daily mean temperature" in nov["html"],
                  "weather: the score, then the average daily mean temperature in C and F"))

# --- the rule at its edges, with a stand-in scorer --------------------------------------
def item(iso, level, **kw):
    return dict({"iso": iso, "level": level, "level_text": advisories.LEVEL_TEXT[level]}, **kw)


US = {"items": [item("VN", 1), item("TH", 1), item("LA", 1), item("KH", 2), item("EG", 3), item("CO", 1),
                item("GG", 1), item("GB", 1), item("MA", 2), item("PE", 1), item("BO", 1),
                item("PR", 1, via="ca"), item("NP", 2)]}
CA = {"items": [item("CO", 4), item("VN", 2)]}
DE = {"items": [item("GB", 4), item("NP", 1)]}
#            pl      wx   value raw    advLvl
FAKE = {"VN": (0.50, 70, 80, 80.2, 1), "TH": (0.505, 90, 95, 95, 1), "LA": (0.30, 69, 95, 95, 1),
        "KH": (0.4049, 75, 80, 80.4, 2), "EG": (0.2, 99, 99, 99, 3), "CO": (0.3, 90, 90, 90, 1),
        "GG": (0.4, 90, 90, 90, 1), "MA": (0.45, 80, 80, 80.2, 2), "PE": (0.45, 80, 70, 70, 1),
        "BO": (0.5049, 71, 60, 60, 1), "PR": (0.3, 90, 90, 90, 1)}


def fake_score(iso, month, *a, **k):
    if iso not in FAKE:
        return None          # NP: unrated / no price for the scorer
    pl, wx, value, raw, adv = FAKE[iso]
    return {"iso": iso, "name": rg.name_for_iso(iso), "pl": pl, "wx": wx, "value": value, "raw": raw,
            "advLvl": adv, "fare": None, "fly_basis": None}


rates_min = {"as_of": "2026-10-20", "rows": [{"code": "EUR", "rate_now": 0.9, "strength_pct": 1.0}]}
E = RC.pages(US, CA, DE, rates_min, {"US": {}}, CLIM, FACTS, score=fake_score, fetched=FETCHED, today=TODAY,
             cent=CENT)["/cheapest/november"]
results.append(ok(E["isos"] == ["KH", "MA", "VN", "PE", "BO"],
                  "edges: 50%% in, 50.5%% (51) out, 50.49 in; weather 70 in, 69 out; US Level 2 in, 3 out; "
                  "Canada's Level 4 out; Germany's Level 4 on the UK takes Guernsey out; a gap-fill out; "
                  "unrated out; ties by the unrounded score, then the name: %s" % E["isos"]))
results.append(ok(E["lastmod"] == "2026-10-20", "lastmod follows the rates' date"))

# --- degraded -------------------------------------------------------------------------------
def deg(label, page, needle, rows=None):
    results.append(ok(page["degraded"] and needle in page["html"]
                      and "This page is served uncached until then." in page["html"]
                      and (rows is None or (page["counts"]["rows"] > 0) == rows),
                      "%s: degraded, says so%s" % (label, "" if rows is None else (", rows kept" if rows else ", no rows"))))


f = FIX
deg("Canada's list missing", RC.pages(f["adv_us"], None, f["adv_de"], f["rates"], f["ppp"], CLIM, FACTS, flights=f["flights"],
                                       fv=f["fv"], fares_state="warm", today=TODAY, cent=CENT)["/cheapest/november"],
    "Global Affairs Canada list is not available right now", True)
deg("both other lists missing", RC.pages(f["adv_us"], None, None, f["rates"], f["ppp"], CLIM, FACTS, today=TODAY,
                                         cent=CENT)["/cheapest/november"],
    "Global Affairs Canada and German Federal Foreign Office (Auswärtiges Amt) lists are not available right now, "
    "so their “do not travel” check could not be applied.", True)
U = RC.pages(None, f["adv_ca"], f["adv_de"], f["rates"], f["ppp"], CLIM, FACTS, today=TODAY, cent=CENT)
deg("US list missing", U["/cheapest/november"], "the US levels are from WanderGrade's daily snapshot of", True)
deg("rates missing", RC.pages(f["adv_us"], f["adv_ca"], f["adv_de"], None, f["ppp"], CLIM, FACTS, today=TODAY,
                              cent=CENT)["/cheapest/november"],
    "Exchange rates or World Bank PPP are not loaded yet", False)
deg("PPP missing", RC.pages(f["adv_us"], f["adv_ca"], f["adv_de"], f["rates"], None, CLIM, FACTS, today=TODAY,
                            cent=CENT)["/cheapest/november"],
    "Exchange rates or World Bank PPP are not loaded yet", False)
deg("climate missing", RC.pages(f["adv_us"], f["adv_ca"], f["adv_de"], f["rates"], f["ppp"], None, FACTS, today=TODAY,
                                cent=CENT)["/cheapest/november"], "Climate data is not loaded", False)
deg("snapshot missing", RC.pages(f["adv_us"], f["adv_ca"], f["adv_de"], f["rates"], f["ppp"], CLIM, None, today=TODAY,
                                 cent=CENT)["/cheapest/november"], "WanderGrade's daily snapshot is not loaded", True)
deg("fares still loading", render(fares_state="cold")["/cheapest/november"],
    "US fares are still loading, so fares and flight grades may change", True)
S = render(stale={"us": 7 * 3600 + 100})["/cheapest/november"]
results.append(ok(S["degraded"] and "refresh failing, showing the copy from 7h ago" in S["html"]
                  and "refresh failing" not in nov["html"],
                  "a failing refresh: noted by the fetch time, degraded"))
results.append(ok(all(p["degraded"] for p in U.values()), "a missing input degrades all 13 pages, the hub too"))

# --- titles, descriptions, hygiene -----------------------------------------------------------
titles = [p["title"] for p in P.values()]
descs = [p["desc"] for p in P.values()]
results.append(ok(all(len(t) <= 60 for t in titles), "titles <= 60 (longest %d)" % max(map(len, titles))))
results.append(ok(all(len(d) <= 157 for d in descs), "descriptions <= 157 (longest %d)" % max(map(len, descs))))
results.append(ok(len(set(titles)) == 13 and len(set(descs)) == 13, "all 13 titles and descriptions unique"))
for variant in (U, P_dec, render(dict(FIX, rates=None))):
    results.append(ok(all(len(p["title"]) <= 60 and len(p["desc"]) <= 157 for p in variant.values())
                      and len({p["desc"] for p in variant.values()}) == 13,
                      "degraded and December variants keep the limits and unique descriptions"))
results.append(ok(not any("best time" in (p["title"] + p["desc"] + p["h1"] + p["html"]).lower() for p in P.values()),
                  "no \"best time\" anywhere"))
results.append(ok(nov["title"] == "Cheapest Countries to Visit in November 2026 (From the US)"
                  and P["/cheapest"]["title"] == "Cheapest Countries to Visit Each Month (From the US)",
                  "the titles: %r, %r" % (nov["title"], P["/cheapest"]["title"])))
results.append(ok(re.match(r"\d+ countries at most half US prices", nov["desc"])
                  and str(nov["counts"]["rows"]) in nov["desc"] and rg.name_for_iso(nov["isos"][0]) in nov["desc"],
                  "the description from the live count and names: %r" % nov["desc"]))
hy = []
for path, p in P.items():
    c = parse(p)
    text = " ".join(c.text)
    guides = [h for h in c.hrefs if h.startswith("/guide/")]
    hy.append(c.h1 == 1 and not [n for n in c.names if FORBIDDEN.search(n)] and not c.open
              and all(rg.iso_for_slug(h[7:]) for h in guides) and "None" not in text
              and "<script" not in p["html"] and "/safe-and-cheap" in c.hrefs
              and "23 Oct 2026" in text)
results.append(ok(all(hy), "all 13: one h1, no ad-blocker names, closed tags, real guide links, no None, no "
                           "script, a /safe-and-cheap link, the snapshot date"))
c = parse(nov)
results.append(ok({"/cheapest/october", "/cheapest/december", "/cheapest", "/safe-and-cheap"} <= set(c.hrefs)
                  and "/?vmn=11&vo=US" in c.hrefs,
                  "November links October, December, the hub, /safe-and-cheap and its Top Picks view"))
jan = parse(P["/cheapest/january"])
results.append(ok({"/cheapest/december", "/cheapest/february"} <= set(jan.hrefs), "January wraps back to December"))
hub = parse(P["/cheapest"])
results.append(ok(all(RC.path_for(m) in hub.hrefs for m in range(1, 13)) and "October 2026" in " ".join(hub.text)
                  and "September 2027" in " ".join(hub.text)
                  and all(str(P[RC.path_for(m)]["counts"]["rows"]) in P["/cheapest"]["html"] for m in range(1, 13)),
                  "the hub: a row per month with its link, year and count"))
results.append(ok(all(rg.name_for_iso(i) in P["/cheapest"]["html"] for i in P["/cheapest/november"]["isos"][:3]),
                  "the hub names each month's top three"))
_top_cells = re.findall(r'data-l="Top three"><span class="v">(.*?)</span></td>', P["/cheapest"]["html"])
_top_ok = len(_top_cells) == 12
for m, cell in zip(RC.month_order(TODAY), _top_cells):
    want = ", ".join('<a href="/guide/%s">%s</a>' % (RL._slug(i), html.escape(rg.name_for_iso(i)))
                     for i in P[RC.path_for(m)]["isos"][:3]) or "—"
    _top_ok = _top_ok and cell == want
results.append(ok(_top_ok and all(RL._slug(i) for m in range(1, 13) for i in P[RC.path_for(m)]["isos"][:3]),
                  "the hub's top three each link to their guide, in the month's order (item 36): %s"
                  % (_top_cells[:1],)))
results.append(ok(all("at or under 50% of the US" in p["html"] and "weather score of 70+" in p["html"]
                      and "US State Department Level 1 or 2" in p["html"] for p in P.values())
                  and all("Left out: US Level 3 and 4" in p["html"] for p in P.values()),
                  "the rule and the exclusions line on every page"))

# --- inputs missing: the list isn't available, never "no country qualifies" -------------------
for label, page_set in (("rates missing", render(dict(FIX, rates=None))),
                        ("PPP missing", render(dict(FIX, ppp=None))),
                        ("climate missing", RC.pages(FIX["adv_us"], FIX["adv_ca"], FIX["adv_de"], FIX["rates"], FIX["ppp"],
                                                     None, FACTS, today=TODAY, cent=CENT)),
                        ("US list and snapshot missing", RC.pages(None, FIX["adv_ca"], FIX["adv_de"], FIX["rates"],
                                                                  FIX["ppp"], CLIM, None, today=TODAY, cent=CENT))):
    good = True
    for path, p in page_set.items():
        h = p["html"]
        good = good and (p["degraded"] and not p["available"] and "No country meets" not in h
                         and "No country meets" not in p["desc"] and "0</strong> countr" not in h
                         and not re.search(r"\b0 countr", p["desc"]) and "isn't available right now" in h
                         and len(p["desc"]) <= 157)
    hub_cells = re.findall(r'data-l="Countries"(?: class="nil")?><span class="v">([^<]*)<', page_set["/cheapest"]["html"])
    results.append(ok(good and hub_cells == ["—"] * 12 and len({p["desc"] for p in page_set.values()}) == 13,
                      "%s: every page says the list isn't available (no count, no \"No country meets\", in the page "
                      "or the description), the hub's counts are dashes, the 13 descriptions stay unique" % label))
results.append(ok("No country meets" not in render(dict(FIX, rates=None))["/cheapest/november"]["desc"]
                  and "November 2026" in render(dict(FIX, rates=None))["/cheapest/november"]["desc"],
                  "rates missing: the description is the rule for that month and year, no count"))

# --- countries missing from the State Department's feed: named where they'd qualify -------------
def gaps_expected(month):
    out = []
    for iso in picks.CUR_BY_ISO:
        if iso not in GUIDES or "-" in iso or iso in own["us"]:
            continue
        s = picks._score(iso, month, FIX["ppp"], CLIM, rate_by, strength, adv_by, fit, fares, anchor,
                         home_iso="US", home_cur="USD")
        if (s and s["advLvl"] in (1, 2) and not advisories.dnt_for(iso, own, guide_sizers.ADV_PARENT)
                and pricelevel.js_round(100 * s["pl"]) <= 50 and s["wx"] is not None and s["wx"] >= 70):
            out.append(iso)
    return sorted(out, key=RL._name)


gap_same = all(P[RC.path_for(m)]["gaps"] == gaps_expected(m) for m in range(1, 13))
# Brazzaville's December (60) misses the weather rule since the Republic of
# Congo is measured there (review 2026-11-23 item 1); it qualifies Jun-Sep.
results.append(ok(gap_same and "CI" in nov["gaps"] and "CI" not in nov["isos"]
                  and "CI" in P["/cheapest/december"]["gaps"] and "CG" in P["/cheapest/july"]["gaps"],
                  "the feed gaps are the guide countries with no own US level, a Level 1-2 gap-fill and the rest "
                  "of the rule met (November %s, December %s, July %s)" % (
                      nov["gaps"], P["/cheapest/december"]["gaps"], P["/cheapest/july"]["gaps"])))
ci = rg.name_for_iso("CI")
left = re.search(r'<p class="note">(Left out:.*?)</p>', nov["html"]).group(1)
results.append(ok("missing from the State Department's feed" in left and "no government rates" not in left
                  and '<a href="/guide/%s">%s</a>' % (RL._slug("CI"), html.escape(ci)) in left
                  and "this month:" in left and "Canada or Germany rates it" in left,
                  "November's Left-out line names %s as missing from the State Department's feed, linked, with "
                  "the reason in its tooltip: %r" % (ci, re.sub(r"<[^>]+>", "", left)[:160])))
hub_left = re.search(r'<p class="note">(Left out:.*?)</p>', P["/cheapest"]["html"]).group(1)
results.append(ok("in some months:" in hub_left and P["/cheapest"]["gaps"] == sorted(
                      {i for m in range(1, 13) for i in P[RC.path_for(m)]["gaps"]}, key=RL._name)
                  and all(RL._slug(i) in hub_left for i in P["/cheapest"]["gaps"]),
                  "the hub names every month's feed gaps once (%s)" % P["/cheapest"]["gaps"]))
f = fx()
it = next(it for it in f["adv_us"]["items"] if it.get("iso") == "CI")
for k in ("via", "via_name"):
    it.pop(k, None)
it["level_text"] = advisories.LEVEL_TEXT[it["level"]]
nov_ci = render(f)["/cheapest/november"]
results.append(ok("CI" in nov_ci["isos"] and "CI" not in nov_ci["gaps"] and len(nov_ci["isos"]) == len(nov["isos"]) + 1,
                  "once the State Department rates Côte d'Ivoire itself, it is a row and no longer named as a gap"))
results.append(ok(E["gaps"] == ["PR"] and "Puerto Rico" in E["html"],
                  "edges: the gap-filled Puerto Rico, which otherwise qualifies, is the one gap named: %s" % E["gaps"]))

# --- one country: singular words ---------------------------------------------------------------------
ONE = RC.pages({"items": [item("VN", 1)]}, CA, DE, rates_min, {"US": {}}, CLIM, FACTS, score=fake_score,
               fetched=FETCHED, today=TODAY, cent=CENT)
o = ONE["/cheapest/november"]
results.append(ok(o["isos"] == ["VN"] and "<strong>1</strong> country qualifies," in o["html"]
                  and o["desc"].startswith("1 country at most half US prices") and "Vietnam leads." in o["desc"]
                  and "November 2026: 1 country, led by Vietnam." in ONE["/cheapest"]["desc"]
                  and not re.search(r"\b1 countries|\b1</strong> countries", o["html"] + o["desc"] + ONE["/cheapest"]["desc"]),
                  "one qualifying country reads \"1 country qualifies\" and \"1 country\" in both descriptions"))
results.append(ok("<strong>%d</strong> countries qualify," % len(nov["isos"]) in nov["html"],
                  "more than one stays plural"))

# --- cards: the same words as the desktop headers ----------------------------------------------------
# Short card labels (review #28): Prices, Weather, US level, Fare; the
# desktop headers keep the full words.
results.append(ok(all('data-l="%s"' % l in nov["html"] for l in ("Grade", "Prices", "Weather", "US level", "Fare"))
                  and not any('data-l="%s"' % l in nov["html"] for l in ("Prices vs US", "Weather score",
                                                                          "US State Dept", "US round trip"))
                  and all("<th>%s</th>" % h in nov["html"] for h in ("Prices vs US", "US State Dept", "US round trip")),
                  "a phone card's labels are short (Prices, Weather, US level, Fare); the table headers keep the "
                  "full words"))
_nils = re.findall(r'<td data-l="([^"]+)" class="nil"><span class="v">(.*?)</span></td>', nov["html"])
results.append(ok(_nils and all(re.sub(r"<[^>]+>", "", v) in ("—", "—*") for _l, v in _nils)
                  and not re.search(r'class="nil"><span class="v">(?!—)', nov["html"]),
                  "a cell with only a dash is class nil (left out of the phone card), nothing else (%d)" % len(_nils)))

# --- the alternative-rate dagger, as /safe-and-cheap marks it --------------------------------------
A = render(pl_alt=["TM"])
tm_months = [m for m in range(1, 13) if "TM" in A[RC.path_for(m)]["isos"]]
no_tm = [m for m in range(1, 13) if "TM" not in A[RC.path_for(m)]["isos"]]
tm_ok = bool(tm_months)
for m in tm_months:
    h = A[RC.path_for(m)]["html"]
    tr = re.search(r'<tr>(?:(?!</tr>).)*?/guide/turkmenistan.*?</tr>', h, re.S).group(0)
    s = next(x for x in expected(m) if x["iso"] == "TM")
    tm_ok = tm_ok and ('<span class="v">%d%%<sup class="fn">†</sup></span>' % pricelevel.js_round(100 * s["pl"]) in tr
                       and h.count(RL.ALT_NOTE) == 1)
results.append(ok(tm_ok and all(RL.ALT_NOTE not in A[RC.path_for(m)]["html"] for m in no_tm)
                  and all(RL.ALT_NOTE not in p["html"] and '<sup class="fn">†</sup>' not in p["html"] for p in P.values()),
                  "Turkmenistan's price carries the † and the official-rate note where it is listed (%s), the "
                  "number unchanged; no note without it or without the alt list" % tm_months))

# Liberia is on the alt list only because the World Bank's unit for it is the dollar (PPP_UNIT):
# its price divides by no exchange rate, so the official-rate note would be false for it.
L = render(pl_alt=["LR"])
lr_months = [m for m in range(1, 13) if "LR" in L[RC.path_for(m)]["isos"]]
results.append(ok(lr_months and all(RL.ALT_NOTE not in L[RC.path_for(m)]["html"]
                                    and '<sup class="fn">†</sup>' not in L[RC.path_for(m)]["html"] for m in lr_months),
                  "Liberia (priced in the World Bank's own dollar unit, no exchange rate) gets no † and no "
                  "official-rate note where it is listed (%s)" % lr_months))
results.append(ok(RL.alt_marked(["AO", "LR", "TM", "VE"]) == {"AO", "TM", "VE"} and RL.alt_marked(None) == set(),
                  "alt_marked keeps every alt country but the dollar-unit ones"))

# --- dates after today are no "newest advisory" --------------------------------------------------------
results.append(ok("2 Dec 2026" not in nov["html"] and re.search(r"U\.S\. State Department: fetched [^·]*newest advisory "
                                                                  r"dated (\d+ \w+ 2026)", nov["html"]) is not None
                  and not any("dated 2 Dec 2026" in p["html"] for p in P.values()),
                  "the US list's French Polynesia item dated 2026-12-02 is not printed as the newest advisory on 23 Oct"))
newest = re.search(r"U\.S\. State Department: fetched [^·]*newest advisory dated (\d+ \w+ \d+)", nov["html"]).group(1)
cap = max(it["updated"][:10] for it in RL.own_by_iso(FIX["adv_us"]).values()
          if it.get("updated") and it["updated"][:10] <= TODAY)
results.append(ok(newest == RL._day(cap), "the newest date shown is the newest on or before today (%s)" % newest))

# --- the server --------------------------------------------------------------------------------
import server  # noqa: E402

server.Handler.log_message = lambda self, *a: None
server._warm_adv_lists = lambda: None          # no fetch from a test
server._warm_watchouts = lambda iso: None
now = time.time()
for s in ("us", "ca", "de"):
    server._adv_cache[s] = (now, FIX["adv_" + s])
cfg = server.store.load_config()
server._rates_cache[(cfg["baseline_days"], cfg["threshold_pct"], tuple(cfg["watch"]), "USD")] = (now, FIX["rates"])
server._ppp_cache.update(at=now, data=FIX["ppp"])
server._plh_cache["at"] = now                  # the price-level history's monthly refresh: not from a test
httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % httpd.server_address[1]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


opener = urllib.request.build_opener(NoRedirect)


def get(path, method="GET"):
    req = urllib.request.Request(BASE + path, method=method)
    try:
        with opener.open(req, timeout=20) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


calls = [0]
_real_pages = RC.pages


def counting(*a, **k):
    calls[0] += 1
    return _real_pages(*a, **k)


RC.pages = counting
configured = server.flights.is_configured()
codes = {}
for p in RC.PATHS:
    st, hd, body = get(p)
    codes[p] = (st, hd.get("Cache-Control"), "<h1>" in body)
results.append(ok(all(v[0] == 200 and v[2] for v in codes.values()), "200 with a page for all 13 paths"))
results.append(ok(configured or all(v[1] == "public, max-age=300" for v in codes.values()),
                  "cached 5 minutes when nothing is missing (%s)" % sorted({v[1] for v in codes.values()})))
results.append(ok(calls[0] == 1, "13 requests, one render (memoized): %d" % calls[0]))
st, hd, body = get("/cheapest/november")
# The server titles a month by its next occurrence from today (UTC, as
# _cheap_page dates it): "November 2026" until 2026-11-30, 2027 from
# December. Written as 2026, this failed from 2026-12-01 with nothing wrong.
nov = RC.year_for(11, time.strftime("%Y-%m-%d", time.gmtime()))
results.append(ok(calls[0] == 1 and "Cheapest countries to visit in November %d" % nov in body
                  and '<link rel="canonical" href="https://wandergrade.com/cheapest/november">' in body,
                  "the November page from the memo (November %d, its next occurrence), canonical to itself" % nov))
server._adv_cache["us"] = (now, copy.deepcopy(FIX["adv_us"]))     # a refreshed list: a new object
get("/cheapest/september")
results.append(ok(calls[0] == 2, "a refreshed list re-renders"))
del server._adv_cache["ca"]
st, hd, body = get("/cheapest/november")
results.append(ok(st == 200 and hd.get("Cache-Control") == "no-store" and "Global Affairs Canada list is not available" in body,
                  "Canada's list not in hand: served no-store and says so"))
server._adv_cache["ca"] = (now, FIX["adv_ca"])
st, hd, _b = get("/cheapest/")
st2, hd2, _b = get("/cheapest/november/?utm_source=x")
results.append(ok(st == 301 and hd.get("Location") == "/cheapest" and st2 == 301
                  and hd2.get("Location") == "/cheapest/november?utm_source=x",
                  "a trailing slash 301s to the canonical URL, query kept"))
nf = [get(p)[0] for p in ("/cheapest/novv", "/cheapest/november/x", "/cheapest/13", "/cheapest//",
                          "/cheapest/0", "/cheapest/nov/x")]
results.append(ok(nf[:3] == [404] * 3 and nf[3] == 301 and nf[4:] == [404, 404],
                  "anything else under /cheapest/ is a 404: %s" % nf))
# A short spelling of a month (three letters, Sept, 1-12, zero-padded) 301s
# to the month's page in one hop, query kept (review #38).
short = [get(p)[:2] for p in ("/cheapest/feb", "/cheapest/Sept?utm_source=ig", "/cheapest/2", "/cheapest/09/",
                              "/cheapest/DEC")]
results.append(ok([(st, hd.get("Location")) for st, hd in short]
                  == [(301, "/cheapest/february"), (301, "/cheapest/september?utm_source=ig"),
                      (301, "/cheapest/february"), (301, "/cheapest/september"), (301, "/cheapest/december")],
                  "/cheapest/feb, /Sept, /2, /09/ and /DEC 301 to the month's page, query kept: %s"
                  % [(st, hd.get("Location")) for st, hd in short]))
results.append(ok([RC.month_alias(s) for s in ("jan", "Sept", "sep", "1", "01", "12", "13", "0", "ju", "june", "001")]
                  == [1, 9, 9, 1, 1, 12, None, None, None, None, None],
                  "month_alias: three letters, Sept, 1-12 (zero-padded too), nothing else"))
# The 404 page suggests the page a typo was one or two letters from, and
# opens the guide index (review #38).
dym = {p: get(p) for p in ("/guide/columbia", "/cheapest/febuary", "/safe-and-cheep", "/guide/xyzzy", "/app.jsx")}
_dym = lambda p: re.search(r'<p class="didyoumean">Did you mean <a href="([^"]+)"><strong>([^<]+)</strong></a>\?</p>',
                           dym[p][2])
results.append(ok(all(v[0] == 404 and v[1].get("Cache-Control") == "no-store" for v in dym.values())
                  and _dym("/guide/columbia") and _dym("/guide/columbia").groups() == ("/guide/colombia", "Colombia")
                  and _dym("/cheapest/febuary").groups() == ("/cheapest/february", "Cheapest countries in February")
                  and _dym("/safe-and-cheep").groups() == ("/safe-and-cheap", "Safest cheap countries")
                  and not _dym("/guide/xyzzy") and not _dym("/app.jsx")
                  and all('<details class="guideindex" open>' in v[2] for v in dym.values()),
                  "404: \"Did you mean Colombia?\" for /guide/columbia, February for /cheapest/febuary, the list "
                  "for /safe-and-cheep, nothing for a non-word; the guide index open on every one"))
# The methodology page (fxtracker/render_methodology.py) by the footer's name for it.
results.append(ok(server._did_you_mean("/how-grades-wrok") == ("/how-grades-work", "How grades work"),
                  "404: /how-grades-wrok suggests \"How grades work\""))
results.append(ok(server._did_you_mean("/guide/" + "x" * 90) is None and server._did_you_mean("") is None,
                  "no suggestion past %d characters or for an empty path" % server._SUGGEST_MAX))
# Another case 301s to the lowercase URL in one hop, query kept, as /guide/Japan does.
cs = [get(p)[:2] for p in ("/cheapest/November", "/Cheapest/January/?utm_source=x", "/Cheapest", "/Safe-and-cheap")]
results.append(ok([(st, hd.get("Location")) for st, hd in cs]
                  == [(301, "/cheapest/november"), (301, "/cheapest/january?utm_source=x"), (301, "/cheapest"),
                      (301, "/safe-and-cheap")],
                  "a capitalised spelling 301s to the lowercase URL, query kept: %s"
                  % [(st, hd.get("Location")) for st, hd in cs]))
rd = [get(p)[:2] for p in ("/Dollar-Strength/?a=1", "/Privacy", "/data/", "/Data", "/guide/France")]
results.append(ok([(st, hd.get("Location")) for st, hd in rd]
                  == [(301, "/dollar-strength?a=1"), (301, "/privacy"), (301, "/data"), (301, "/data"),
                      (301, "/guide/france")],
                  "the other shell pages 301 to one lowercase, slashless URL; /guide/ keeps its own redirect: %s"
                  % [(st, hd.get("Location")) for st, hd in rd]))
sl = [get(p)[0] for p in ("/og.png/", "/app.js/", "/robots.txt/", "/app.js", "/robots.txt")]
results.append(ok(sl == [404, 404, 404, 200, 200], "a static file with a trailing slash is a 404, not a copy: %s" % sl))
csp = get("/cheapest")[1].get("Content-Security-Policy", "")
results.append(ok("frame-src 'none'" in csp and "object-src 'none'" in csp and "stay22" not in csp,
                  "CSP: nothing may be framed (no embedded map) and no plugin content: %r" % csp))
# A provider failure answers the same empty body as a genuine empty answer, but no-store.
# The genuine empty answer: the provider answers (a stand-in year of EUR and VND
# rates, so nothing leaves this machine; the ZZZ request used to reach the live
# provider, and offline it failed and came back no-store), and the real
# rates.get_trend finds no ZZZ in it.
_trend, _ts, _latest = server.rates.get_trend, server.rates.get_timeseries, server.rates.get_latest
_trend_usd = server.rates._trend_cache.pop("USD", None)
asked = []
try:
    def _fake_ts(start, end):
        asked.append("timeseries")
        d0 = datetime.date.fromisoformat(end)
        return {(d0 - datetime.timedelta(days=i)).isoformat(): {"EUR": 0.92, "VND": 25000.0 + i} for i in range(60)}

    def _fake_latest():
        asked.append("latest")
        return datetime.date.today().isoformat(), {"EUR": 0.92, "VND": 25000.0}
    server.rates.get_timeseries, server.rates.get_latest = _fake_ts, _fake_latest
    st0, hd0, b0 = get("/api/fx-trend?cur=ZZZ")
    st2, hd2, b2 = get("/api/fx-trend?cur=VND")      # the same answer has VND: it is ZZZ that's missing
    server.rates.get_trend = lambda *a, **k: (_ for _ in ()).throw(TimeoutError("slow"))
    st1, hd1, b1 = get("/api/fx-trend?cur=VND")
finally:
    server.rates.get_trend, server.rates.get_timeseries, server.rates.get_latest = _trend, _ts, _latest
    server.rates._trend_cache.pop("USD", None)
    if _trend_usd is not None:
        server.rates._trend_cache["USD"] = _trend_usd
results.append(ok(st0 == st1 == st2 == 200 and json.loads(b1) == {"code": "VND", "base": "USD", "months": []}
                  and json.loads(b0) == {"code": "ZZZ", "base": "USD", "months": []}
                  and len(json.loads(b2).get("months") or []) >= 2 and asked == ["timeseries", "latest"]
                  and hd1.get("Cache-Control") == "no-store" and hd0.get("Cache-Control") == "public, max-age=300",
                  "/api/fx-trend: a failure is no-store, a real empty answer stays cacheable (%s / %s; the provider "
                  "a stand-in that answered once, %s)" % (hd1.get("Cache-Control"), hd0.get("Cache-Control"), asked)))
_fetch = server.watchouts.rates.fetch_json
try:
    server.watchouts._cache.pop("zw", None)
    server.watchouts.rates.fetch_json = lambda url: (_ for _ in ()).throw(TimeoutError("slow"))
    st1, hd1, b1 = get("/api/watchouts?iso=ZW")
    st2, hd2, b2 = get("/api/watchouts?iso=ZW")      # the remembered failure, within FAIL_TTL
    server.watchouts.rates.fetch_json = lambda url: (_ for _ in ()).throw(type("E", (Exception,), {"code": 404})())
    server.watchouts._cache.pop("eh", None)
    st3, hd3, b3 = get("/api/watchouts?iso=EH")
finally:
    server.watchouts.rates.fetch_json = _fetch
    server.watchouts._cache.pop("zw", None)
    server.watchouts._cache.pop("eh", None)
results.append(ok(st1 == st2 == st3 == 200 and b1 == b2
                  and json.loads(b1) == {"iso": "ZW", "source": "Global Affairs Canada", "link": "", "watchouts": [],
                                         "regional": [], "failed": True}
                  and "failed" not in json.loads(b3)
                  and hd1.get("Cache-Control") == hd2.get("Cache-Control") == "no-store"
                  and hd3.get("Cache-Control") == "public, max-age=300",
                  "/api/watchouts: a feed failure says so (failed) and is no-store; a country the feed lacks stays cacheable"))
_build, _saved = server.build_dataset.build, dict(server._dataset_cache)
try:
    server._dataset_cache.update(at=0, payload=None, csv=None)
    server.build_dataset.build = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("rates down"))
    st1, hd1, _b = get("/data")
    # Back (a copy built a moment ago, so no rebuild and no fetch from a test).
    server._dataset_cache.update(at=time.time(), payload={"countries": [{}] * 3, "meta": {"rates_as_of": "2026-10-23"}},
                                 csv="")
    st2, hd2, b2 = get("/data")
finally:
    server.build_dataset.build = _build
    server._dataset_cache.update(_saved)
results.append(ok(st1 == st2 == 200 and hd1.get("Cache-Control") == "no-store"
                  and hd2.get("Cache-Control") == "public, max-age=300" and "<strong>3 countries</strong>" in b2,
                  "/data: no-store while the dataset is down, cached once it is back (%s / %s)"
                  % (hd1.get("Cache-Control"), hd2.get("Cache-Control"))))
# /data's Dataset markup and shorter title (review #32): the two downloads,
# the sources, the rates' date as dateModified, and no licence claimed.
_ld = re.findall(r'<script type="application/ld\+json">(.*?)</script>', b2, re.S)
_ds = [d for d in (json.loads(x) for x in _ld) if d.get("@type") == "Dataset"]
_d = _ds[0] if _ds else {}
_title = re.search(r"<title>(.*?)</title>", b2).group(1)
results.append(ok(len(_ds) == 1 and _d.get("@context") == "https://schema.org"
                  and _d.get("url") == "https://wandergrade.com/data"
                  and sorted((x["encodingFormat"], x["contentUrl"]) for x in _d.get("distribution", []))
                  == [("application/json", "https://wandergrade.com/data/price-levels.json"),
                      ("text/csv", "https://wandergrade.com/data/price-levels.csv")]
                  and _d.get("dateModified") == "2026-10-23" and "license" not in _d
                  and "https://data.worldbank.org" in _d.get("isBasedOn", [])
                  and 50 <= len(_d.get("description", "")) <= 5000 and _d.get("isAccessibleForFree") is True,
                  "/data carries one schema.org Dataset: both downloads, World Bank among its sources, "
                  "dateModified the rates' date, no license property"))
results.append(ok(_title == "Cost of Living by Country: Free CSV &amp; JSON Dataset" and len(html.unescape(_title)) <= 50,
                  "/data's title is the 50-character one: %r" % _title))
_ld_down = re.findall(r'<script type="application/ld\+json">(.*?)</script>', _b, re.S)
results.append(ok(_ld_down and "dateModified" not in json.loads(_ld_down[0]),
                  "the dataset down: the markup without a dateModified (no date to claim)"))
st, hd, body = get("/cheapest", "HEAD")
results.append(ok(st == 200 and body == "", "HEAD answers 200 with no body"))
st, hd, sm = get("/sitemap.xml")
stamp = open(os.path.join(ROOT, "public", "content-stamp.txt")).read().strip()[:10]
lm = re.findall(r"<loc>https://wandergrade\.com(/cheapest[^<]*)</loc><lastmod>([^<]+)</lastmod>", sm)
results.append(ok(sorted(p for p, _ in lm) == sorted(RC.PATHS) and {d for _, d in lm} == {max(stamp, "2026-10-23")},
                  "the sitemap lists the 13 at the rates' date floored at the stamp (%s)" % sorted({d for _, d in lm})))
st, hd, llms = get("/llms.txt")
results.append(ok("https://wandergrade.com/cheapest)" in llms and "https://wandergrade.com/dollar-strength)" in llms,
                  "llms.txt carries the hub and the dollar page"))

# --- the memo: a new UTC day, the curves by value, the fares' state ----------------------------
def page_now():
    return server._cheap_page("/cheapest/november")


real_fares, real_time = server._cheap_fares, server.time
fv1 = copy.deepcopy(FIX["fv"])
try:
    server._cheap_fares = lambda: (FIX["flights"], fv1, "warm")
    page_now()
    c0 = calls[0]
    page_now()
    same_again = calls[0] == c0
    server._cheap_fares = lambda: (FIX["flights"], copy.deepcopy(fv1), "warm")   # equal curves, a new object
    page_now()
    equal_fv = calls[0] == c0
    fv2 = copy.deepcopy(fv1)
    k0 = next(iter(fv2["countries"]))
    fv2["countries"][k0] = dict(fv2["countries"][k0], lo=(fv2["countries"][k0].get("lo") or 0) + 1)
    server._cheap_fares = lambda: (FIX["flights"], fv2, "warm")
    page_now()
    new_fv = calls[0] == c0 + 1
    server._cheap_fares = lambda: (FIX["flights"], fv2, "cold")
    cold = page_now()
    new_state = calls[0] == c0 + 2 and cold["degraded"]
    shim = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("__")})
    shim.gmtime = lambda *a: time.gmtime(*a) if a else time.gmtime(time.time() + 86400)
    server.time = shim
    page_now()
    new_day = calls[0] == c0 + 3
finally:
    server._cheap_fares, server.time = real_fares, real_time
results.append(ok(same_again and equal_fv, "the memo holds for a repeat and for equal flight-value curves in a new object"))
results.append(ok(new_fv and new_state and new_day,
                  "the memo re-renders for changed curves (%s), a new fares state (%s) and a new UTC day (%s)"
                  % (new_fv, new_state, new_day)))

# --- cold caches: no upstream fetch on the request path ------------------------------------------
fetches = []


def no_fetch(name):
    def f(*a, **k):
        fetches.append(name)
        raise OSError("test: no upstream fetch (%s)" % name)
    return f


rkey = (cfg["baseline_days"], cfg["threshold_pct"], tuple(cfg["watch"]), "USD")
saved = (urllib.request.urlopen, server.advisories.get_advisories, server.rates.fetch_json, server.flights.get_flights)
saved_rates, saved_ppp, saved_ca = server._rates_cache.get(rkey), dict(server._ppp_cache), server._adv_cache.get("ca")
urllib.request.urlopen = no_fetch("urlopen")
server.advisories.get_advisories = no_fetch("advisories.get_advisories")
server.rates.fetch_json = no_fetch("rates.fetch_json")
server.flights.get_flights = no_fetch("flights.get_flights")
server._rates_cache.pop(rkey, None)
server._ppp_cache.update(at=0, data=None)
server._adv_cache.pop("ca", None)
try:
    cold_codes = [get(p) for p in ("/cheapest/november", "/cheapest")]
finally:
    (urllib.request.urlopen, server.advisories.get_advisories, server.rates.fetch_json,
     server.flights.get_flights) = saved
    if saved_rates:
        server._rates_cache[rkey] = saved_rates
    server._ppp_cache.clear()
    server._ppp_cache.update(saved_ppp)
    if saved_ca:
        server._adv_cache["ca"] = saved_ca
results.append(ok(not fetches and all(st == 503 and hd.get("Cache-Control") == "no-store"
                                      and hd.get("Retry-After") == str(server.LIST_UNAVAILABLE_RETRY) == "300"
                                      and hd.get("X-Robots-Tag") is None for st, hd, _b in cold_codes)
                  and all("isn't available right now" in b and "No country meets" not in b and "0</strong> countr" not in b
                          and "Global Affairs Canada list is not available" in b and "<h1>" in b
                          for _s, _h, b in cold_codes),
                  "rates, PPP and Canada's list not cached: the page itself as a 503 with Retry-After 300 and "
                  "no-store (review #4), \"isn't available right now\", and no upstream call on the request "
                  "path (urlopen, get_advisories, fetch_json, get_flights: %s)" % (fetches or "none")))
# The US list alone missing: every month still has the snapshot's US levels
# (available), so 200 no-store, not a 503.
saved_us = server._adv_cache.pop("us", None)
try:
    us_cold = get("/cheapest/november")
finally:
    if saved_us:
        server._adv_cache["us"] = saved_us
results.append(ok(us_cold[0] == 200 and us_cold[1].get("Cache-Control") == "no-store"
                  and "daily snapshot" in us_cold[2],
                  "the US list alone missing: the snapshot's levels stand in, 200 no-store (%s)" % us_cold[0]))

# /safe-and-cheap without the US feed (none cached, the fetch failing): the
# snapshot's US levels stand in, a full list, so 200 no-store as /cheapest
# (never a 503 for the whole outage). With no snapshot either (no US levels
# and no prices at all) the page goes out as a 503 with Retry-After 300
# (review #4); with the feed back, 200 again.
saved_us, saved_get = server._adv_cache.pop("us", None), server.advisories.get_advisories
saved_doc = server.guide_facts.get_doc
server.advisories.get_advisories = no_fetch("advisories.get_advisories (us)")
try:
    sc_cold = get("/safe-and-cheap")
    server.guide_facts.get_doc = lambda: None
    sc_none = get("/safe-and-cheap")
finally:
    server.advisories.get_advisories, server.guide_facts.get_doc = saved_get, saved_doc
    if saved_us:
        server._adv_cache["us"] = saved_us
sc_warm = get("/safe-and-cheap")
results.append(ok(sc_cold[0] == 200 and sc_cold[1].get("Cache-Control") == "no-store"
                  and sc_cold[1].get("Retry-After") is None
                  and "daily snapshot of" in sc_cold[2] and "No country meets" not in sc_cold[2]
                  and "isn't available right now" not in sc_cold[2],
                  "/safe-and-cheap without the US feed: the snapshot's US levels stand in, 200 no-store (%s)"
                  % sc_cold[0]))
results.append(ok(sc_none[0] == 503 and sc_none[1].get("Retry-After") == "300"
                  and sc_none[1].get("Cache-Control") == "no-store" and sc_none[1].get("X-Robots-Tag") is None
                  and "isn't available right now" in sc_none[2] and "No country meets" not in sc_none[2]
                  and "<h1>" in sc_none[2] and sc_warm[0] == 200,
                  "/safe-and-cheap with no feed and no snapshot: the page as a 503, Retry-After 300, no-store; "
                  "200 once the feed is back (%s, %s)" % (sc_none[0], sc_warm[0])))

# --- the footer: both links once on every page, guides included -------------------------------
# index.html's footer (the homepage and every guide, since the Search Console check of
# 9 November 2026) and _shell_page's (/data, 404, /privacy and the list pages) each link
# the two pages exactly once; the list pages' bodies may link them again under See also.
LINKS = ('<a href="/cheapest">Cheapest by month</a>', '<a href="/dollar-strength">Dollar strength</a>',
         '<a href="/privacy">Privacy</a>')
SAMPLE = ["JP", "TH", "PT", "VN", "MX", "FR", "US", "ET", "GG", "GB-ENG", "AQ", "PR", "AR", "EG"]
foot = {}
for p in ("/", "/data", "/privacy", "/safe-and-cheap", "/do-not-travel", "/cheapest", "/cheapest/november",
          "/dollar-strength", "/guide/japan/x") + tuple("/guide/" + sl for sl, iso in server.render_guide.all_slugs() if iso in SAMPLE):
    st, hd, body = get(p)
    foot[p] = (st, body[body.find("<footer>"):body.find("</footer>")], "{{" in body)
bad = [p for p, (st, f, tok) in foot.items()
       if st != (404 if p.endswith("/x") else 200) or tok or any(f.count(l) != 1 for l in LINKS)]
results.append(ok(not bad, "each footer links Cheapest by month, Dollar strength and Privacy exactly once, no bare "
                  "token: the homepage, %d guides, /data, 404, /privacy and the list pages (%s)"
                  % (len(SAMPLE), ", ".join(bad) or "all %d pages" % len(foot))))
tpl_now = server._index_template()
results.append(ok("{{FOOTER_" not in tpl_now and "FOOTER_" not in open(server.__file__, encoding="utf-8").read(),
                  "index.html carries the links in its own footer: no FOOTER_ token left to fill"))
safe = RL.safe_and_cheap(FIX["adv_us"], FIX["adv_ca"], FIX["adv_de"], FACTS, CLIM, {}, {})
dnt = RL.do_not_travel(FIX["adv_us"], FIX["adv_ca"], FIX["adv_de"])
results.append(ok(all('href="/cheapest"' in p["html"] and 'href="/dollar-strength"' in p["html"] for p in (safe, dnt)),
                  "/safe-and-cheap and /do-not-travel link both new pages under See also"))

httpd.shutdown()
print("\n%d/%d passed" % (sum(1 for r in results if r), len(results)))
sys.exit(0 if all(results) else 1)
