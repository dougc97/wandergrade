"""The guide's month-by-month table (fxtracker/render_guide.month_table,
/guide/<slug>#when-to-go), in-process: no network, no fare token. Fares come
from scripts/parity/fixture_flight_value.json (US origin, months 2026-09 to
2027-08).

    /usr/bin/python3 scripts/test_month_table.py

What it holds the code to:
  * rows: a header and twelve <tr id="january">…<tr id="december">, January
    first; each month's °C/°F, rain (mm and days over 1 mm), weather score
    with ★ on the best months, a ⚠️ cell where a hazard falls (a column only
    where the country has hazards), from climate.json and activities.json;
  * below it: one line per hazard in the chart's words ("⚠️ <b>Nov–Apr:</b>
    …", guide_sizers.chart) and the one "How we grade" line;
  * the caption: "Measured at {at}, Open-Meteo {window}; fares as of {date}",
    and "one representative point in the country" where climate.json names
    no place, never a guessed city;
  * every table has its Rain column; where the rain is a weather station's
    (build_climate.STATION_RAIN, climate.json "rain_src": Paro, Quito and 25
    more whose reanalysis rain was over 1.5 times off) the caption says
    "Temperatures measured at {at}, Open-Meteo {window}; rain: {rain_src}",
    and a station that doesn't count days at 1 mm (rain_days None) shows
    millimetres only, its column title without the days;
  * the fare column ("Fare from the US", price and Low/Typical/High): only
    with the country's typical range (median, i.e. MIN_MONTHS months),
    never on the UK-market guides (CV IM GG LT) or where no bookings are
    offered (Level 4), "—" for a month with no cached fare, the January row
    on the next January's fare, each band flightvalue.band's;
  * no table where scores are flat (Antarctica) or a month's temperature or
    rain is missing; every eligible guide since review #19 (MONTH_TABLE_ALL,
    Nov 2026), only the first 23 (MONTH_TABLE) with it off;
  * folded away (Doug, 2026-11-27: the guide should be pleasant to scroll
    for ideas; the bare table is data for those who want it): the block is
    a closed <details class="monthfold"> whose one visible line is the
    "📊 Month-by-month data" button, the table, its caption, the hazard
    lines and the "How we grade" line inside it, so all twelve rows stay in
    the page's HTML (what Google reads for "best time to visit X"), on
    every guide with a table; served right after it, a pre-paint script
    opens it when the address names #when-to-go or a month row (/guide/
    x#march), and app.js opens it for such a link followed later;
  * the page: the block right after #bestDetail on a guide, once, with the
    committed climate.json for all 186 that have the data; the homepage
    without it; app.js hides it when another country is opened in-app;
    /guide/<slug>/<anything> is still a 404, the guide itself a 200.
    (That each table's place is a named one is review #1's test, with the
    named points.)
"""
import copy, datetime, html, json, os, re, sys, threading, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fxtracker import flightvalue, guide_sizers, render_guide as rg   # noqa: E402
import server  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
FV = json.load(open(os.path.join(ROOT, "scripts", "parity", "fixture_flight_value.json"), encoding="utf-8"))
APP = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()
DAY = datetime.date(2026, 10, 28)
D = rg._load()
CLIM, ACTS = D["clim"], D["acts"]
REAL_CLIM = copy.deepcopy(CLIM)

# A fixture country on Australia's code (allowlisted, hazards, a typical range in
# the fixture): fixed numbers, so the test doesn't move with a climate rebuild.
FIX = {"name": "Australia", "at": "Sydney", "curated": True, "best": [3, 4, 9, 10, 11], "window": "2021–2025",
       "scores": [76, 81, 67, 80, 66, 66, 59, 65, 81, 86, 83, 87],
       "temps": [22, 22, 21, 18, 15, 12, 12, 13, 16, 18, 19, 21],
       "rain_mm": [133, 107, 182, 106, 119, 53, 97, 91, 57, 74, 95, 72],
       "rain_days": [15, 15, 16, 12, 12, 7, 9, 9, 7, 12, 13, 1]}
CLIM["AU"] = FIX


FOLD = '<details id="when-to-go" class="monthfold whentogo"><summary>📊 Month-by-month data</summary>'


def rows_of(t):
    return re.findall(r"<tr(?: id=\"([a-z]+)\")?(?: class=\"best\")?>(.*?)</tr>", t)


def cells(row):
    return [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row)]


t = rg.month_table("AU", FV, DAY)
rs = rows_of(t)
results.append(ok(len(rs) == 13 and rs[0][0] == "" and [r[0] for r in rs[1:]] == rg.MONTH_IDS
                  and t.count('id="when-to-go"') == 1 and t.startswith(FOLD),
                  "13 rows: a header, then <tr id=\"january\"> … <tr id=\"december\"> in calendar order"))
head = cells(rs[0][1])
results.append(ok(head == ["Month", "Avg temp", "Rain", "Weather score", "⚠️", "Fare from the US"],
                  "columns: Month, Avg temp, Rain, Weather score, ⚠️, Fare from the US (%s)" % head))
jan, apr, jul, dec = (cells(rs[m][1]) for m in (1, 4, 7, 12))
results.append(ok(jan[:4] == ["January", "22°C / 72°F", "133 mm · 15 days", "76"]
                  and jul[:4] == ["July", "12°C / 54°F", "97 mm · 9 days", "59"]
                  and dec[2] == "72 mm · 1 day" and apr[3] == "80 ★",
                  "temperature °C/°F, rain mm · days (1 day), score, ★ on a best month: %s / %s" % (jan[:4], apr[:4])))
best = [rs[m][0] for m in range(1, 13) if 'class="best"' in t.split('<tr id="%s"' % rs[m][0])[1][:20]]
results.append(ok(best == ["march", "april", "september", "october", "november"]
                  and all(cells(rs[m][1])[3].endswith("★") == (m in FIX["best"]) for m in range(1, 13)),
                  "the best months (climate.json best) are starred and marked, the rest not: %s" % best))
hz_months = set(ACTS["AU"]["hazards"][0]["months"])
results.append(ok(all((cells(rs[m][1])[4] == "⚠️") == (m in hz_months) for m in range(1, 13))
                  and 'title="%s"' % ACTS["AU"]["hazards"][0]["note"].replace("(", "(") in t,
                  "a ⚠️ cell in each hazard month (Nov–Apr), the note as its title, empty elsewhere"))
# Below the table: the chart's hazard lines (the stand-in guide_sizers.chart serves).
chart = guide_sizers.chart("AU", "Australia", ACTS["AU"]["hazards"])
lines = re.findall(r'<div class="hazardline">.*?</div>', t)
results.append(ok(lines and all(l in chart for l in lines) and "⚠️ <b>Nov–Apr:</b> Cyclone" in lines[0]
                  and "avoid" not in t.lower(),
                  "one line per hazard below it, worded as the weather chart words it: %s" % lines))
results.append(ok('<p class="wtgnote">How we grade: comfort peaks at 18–26°C, hot months lose points faster than '
                  "cold ones, and rain lowers the score.</p>" in t, "one \"How we grade\" line"))
cap = re.search(r"<caption>(.*?)</caption>", t).group(1)
results.append(ok(cap == "Measured at Sydney, Open-Meteo 2021–2025; fares as of 28 Oct 2026",
                  "caption: %s" % cap))
CLIM["AU"] = dict(FIX); CLIM["AU"].pop("at")
cap2 = re.search(r"<caption>(.*?)</caption>", rg.month_table("AU", None, None)).group(1)
results.append(ok(cap2 == "Measured at one representative point in the country, Open-Meteo 2021–2025",
                  "no place in climate.json: \"one representative point in the country\", no fare date: %s" % cap2))
CLIM["AU"] = FIX

# --- the fare column ------------------------------------------------------------------
fc = FV["countries"]["AU"]
key = {int(k[5:7]): k for k in FV["months"]}
bad = []
for m in range(1, 13):
    c = cells(rs[m][1])[5]
    p = (fc["curve"].get(key[m]) or [None])[0]
    want = "—" if p is None else "$%s %s" % (format(p, ","), flightvalue.band(p, fc).capitalize())
    if c != want:
        bad.append((m, c, want))
results.append(ok(not bad and key[1] == "2027-01" and cells(rs[1][1])[5].startswith("$1,269"),
                  "each month's fare and band from the curve (January = 2027-01, the next January), "
                  "\"—\" with none cached %s" % (bad or "")))
results.append(ok(sum(cells(rs[m][1])[5] == "—" for m in range(1, 13)) == 12 - fc["n_curve"]
                  and {flightvalue.band(p, fc) for p, _c in fc["curve"].values()} >= {"low", "typical", "high"},
                  "a dash for each of the %d uncached months; Low, Typical and High all shown" % (12 - fc["n_curve"])))
no_fare = lambda tt: "Fare from the US" not in tt and "fvband" not in tt and "fares as of" not in tt
results.append(ok(no_fare(rg.month_table("AU", None, DAY)), "no flight-value data: no fare column"))
thin = copy.deepcopy(FV)
thin["countries"]["AU"] = {k: v for k, v in fc.items() if k in ("curve", "n_curve", "n_months")}
thin["countries"]["AU"]["n_months"] = 5
results.append(ok(no_fare(rg.month_table("AU", thin, DAY)),
                  "no typical range (n_months < MIN_MONTHS, no median): no fare column, like the Flights tab"))
results.append(ok(no_fare(rg.month_table("AU", FV, DAY, no_bookings=True)),
                  "a guide with no bookings (a government's Level 4): no fare column"))
uk = copy.deepcopy(FV)
for iso in ("CV", "IM", "GG"):
    uk["countries"][iso] = fc
    CLIM[iso] = dict(FIX, name=iso)
results.append(ok(rg.UK_MARKET == {"CV", "IM", "GG", "LT"}
                  and all(rg.month_table(i, uk, DAY) and no_fare(rg.month_table(i, uk, DAY)) for i in ("CV", "IM", "GG")),
                  "the UK-market guides (CV IM GG; LT not rolled out) never carry it, even with a range"))
for iso in ("CV", "IM", "GG"):
    CLIM[iso] = REAL_CLIM[iso]

# --- when there is no table -------------------------------------------------------------
CLIM["AU"] = dict(FIX, temps=FIX["temps"][:6] + [None] + FIX["temps"][7:])
results.append(ok(rg.month_table("AU", FV, DAY) == "", "a month's temperature missing: no table"))
CLIM["AU"] = dict(FIX, rain_mm=None)
results.append(ok(rg.month_table("AU", FV, DAY) == "", "no rain data: no table"))
CLIM["AU"] = dict(FIX, scores=[0] * 12)
results.append(ok(rg.month_table("AU", FV, DAY) == "", "flat scores (Antarctica's all-zero year): no table"))
CLIM["AU"] = FIX
CLIM["AQ"] = dict(FIX, scores=REAL_CLIM["AQ"]["scores"])
results.append(ok(rg.MONTH_TABLE_ALL and rg.month_table_on("JP") and rg.month_table("AQ", FV, DAY) == ""
                  and "rain_mm" not in CLIM["GB-ENG"] and rg.month_table("GB-ENG", FV, DAY) == "",
                  "MONTH_TABLE_ALL (review #19): every guide is on; Antarctica (flat) and England (no rain data) "
                  "still get none"))
results.append(ok(rg.month_table("JP", FV, DAY).startswith(FOLD),
                  "a guide off the first 23 with the data (Japan) gets it"))
try:
    rg.MONTH_TABLE_ALL = False
    results.append(ok(rg.month_table("JP", FV, DAY) == "" and not rg.month_table_on("JP")
                      and rg.month_table("AU", FV, DAY) and len(rg.MONTH_TABLE) == 23,
                      "with MONTH_TABLE_ALL off, only the first 23 (MONTH_TABLE) have it"))
finally:
    rg.MONTH_TABLE_ALL = True
    CLIM["AQ"], CLIM["JP"] = REAL_CLIM["AQ"], REAL_CLIM["JP"]

# --- the real climate.json: every guide with the data ---------------------------------
for k in list(CLIM):
    CLIM[k] = REAL_CLIM[k]
GUIDES = [iso for _s, iso in rg.all_slugs()]
miss = [i for i in sorted(rg.MONTH_TABLE) if not rg.month_table(i, FV, DAY)]
none = sorted(i for i in GUIDES if not rg.month_table(i, FV, DAY))
results.append(ok(not miss and none == ["AQ", "GB-ENG", "GB-SCT", "GB-WLS"] and len(GUIDES) - len(none) >= 186,
                  "%d of %d guides have their table from the committed climate.json, the first 23 among them; none "
                  "for %s (flat, or no rain data) %s" % (len(GUIDES) - len(none), len(GUIDES), " ".join(none), miss or "")))
# Folded on every one: a closed <details> (no open attribute), the button its
# one visible line, the whole table inside it with all twelve month rows.
folded = []
for i in GUIDES:
    tt = rg.month_table(i, FV, DAY)
    if not tt:
        continue
    inner = tt[len(FOLD):-len("</details>")] if tt.startswith(FOLD) and tt.endswith("</details>") else ""
    folded.append(bool(inner) and tt.count("<details") == 1 and tt.count("<summary>") == 1
                  and re.findall(r'<tr id="([a-z]+)"', inner) == rg.MONTH_IDS and "<table>" in inner
                  and inner.endswith("rain lowers the score.</p>"))
results.append(ok(folded and all(folded),
                  "every table (%d) is folded away: a closed details.monthfold#when-to-go, its summary \"📊 "
                  "Month-by-month data\", the table with all 12 month rows, its caption, hazard lines and how-we-grade "
                  "line inside" % len(folded)))
# The caption is HTML: Chad's "N'Djamena" is served as N&#x27;Djamena.
at = {i: html.unescape(re.search(r"<caption>(?:Measured|Temperatures measured) at (.*?), Open-Meteo",
                                 rg.month_table(i)).group(1))
      for i in GUIDES if rg.month_table(i)}
results.append(ok(at.get("AU") == "Sydney" and at.get("CL") == "Santiago" and at.get("GL") == "Nuuk"
                  and all(v == REAL_CLIM[i].get("at", "one representative point in the country") for i, v in at.items()),
                  "each caption names climate.json's place or none: AU %s, CL %s, GL %s, PT %s"
                  % (at.get("AU"), at.get("CL"), at.get("GL"), at.get("PT"))))

# Rain from a weather station (build_climate.STATION_RAIN: the reanalysis read it over
# 1.5 times off): the caption names the station, the column stays, days only where the
# station counts them at 1 mm; every table has its rain.
from fxtracker import build_climate  # noqa: E402
st = {}
for i in ("BT", "HR", "EC"):
    tt = rg.month_table(i, FV, DAY)
    st[i] = (cells(rows_of(tt)[0][1]), re.search(r"<caption>(.*?)</caption>", tt).group(1),
             cells(rows_of(tt)[5][1]), re.search(r'<th scope="col" title="([^"]*)">Rain</th>', tt).group(1))
station_rows = sorted(i for i in GUIDES if REAL_CLIM.get(i, {}).get("rain_src"))
no_rain_col = [i for i in GUIDES if rg.month_table(i) and ">Rain</th>" not in rg.month_table(i)]
bt_may = (REAL_CLIM["BT"]["rain_mm"][4], REAL_CLIM["BT"]["rain_days"][4])
results.append(ok(station_rows == sorted(build_climate.STATION_RAIN) and not no_rain_col
                  and st["BT"][1] == "Temperatures measured at Paro, Open-Meteo 2021–2025; rain: Paro station normals 1996–2017"
                  and st["BT"][2][2] == "%d mm · %d days" % bt_may
                  and st["BT"][3] == "Monthly total, and the days with more than 1 mm"
                  and REAL_CLIM["HR"]["rain_days"] is None and st["HR"][2][2] == "%d mm" % REAL_CLIM["HR"]["rain_mm"][4]
                  and st["HR"][3] == "Monthly total"
                  and st["HR"][1] == "Temperatures measured at Split, Open-Meteo 2021–2025; rain: Split station normals 1991–2020"
                  and st["EC"][1].startswith("Temperatures measured at Quito, Open-Meteo 2021–2025; rain: Quito station")
                  and all(h[:3] == ["Month", "Avg temp", "Rain"] for h, _c, _r, _t in st.values()),
                  "station rain (%d guides): the caption names it, the Rain column stays, days only where the station "
                  "counts them at 1 mm; every table has rain: %s" % (len(station_rows), {i: (v[1], v[2][2]) for i, v in st.items()})))
CLIM["AU"] = dict(FIX, rain_days=None, rain_src="Sydney station normals 1991–2020")
t3 = rg.month_table("AU", FV, DAY)
results.append(ok(cells(rows_of(t3)[1][1])[2] == "133 mm" and "Monthly total\">Rain" in t3
                  and re.search(r"<caption>(.*?)</caption>", t3).group(1)
                  == "Temperatures measured at Sydney, Open-Meteo 2021–2025; rain: Sydney station normals 1991–2020; "
                     "fares as of 28 Oct 2026"
                  and rg.month_table("AU", FV, DAY) and not rg.month_table("AU", FV, DAY).count(" days<"),
                  "a station row without days: \"133 mm\" cells, the caption's rain source before the fare date"))
CLIM["AU"] = dict(FIX, rain_days=FIX["rain_days"][:11] + [None])
results.append(ok(rg.month_table("AU", FV, DAY) == "", "a month's rain days missing (but not all of them): no table"))
CLIM["AU"] = REAL_CLIM["AU"]

# --- the page -----------------------------------------------------------------------------
real_fv = server._guide_fv
server._guide_fv = lambda iso: (FV, DAY) if rg.month_table_on(iso) else (None, None)
try:
    au = server._render_index("AU").decode("utf-8")
    pt = server._render_index("PT").decode("utf-8")
    jp = server._render_index("JP").decode("utf-8")
    home = server._render_index(None).decode("utf-8")
finally:
    server._guide_fv = real_fv
results.append(ok(au.count('id="when-to-go"') == 1
                  and re.search(r'<div id="bestDetail"[^>]*>.*?</div></div></div>\n        <details id="when-to-go"', au, re.S)
                  and au.index('id="when-to-go"') < au.index('class="farecol')
                  and "Fare from the US" in au and "Fare from the US" in pt,
                  "a guide: the block once, right after #bestDetail, fares from the default origin"))
results.append(ok(jp.count('id="when-to-go"') == 1 and "when-to-go" not in home
                  and "{{GUIDE_MONTHS}}" not in jp + home,
                  "a guide off the first 23 (Japan): the block once; the homepage: none, no bare token"))
tpl = server._index_template()
results.append(ok(tpl.count("{{GUIDE_MONTHS}}") == 1 and "{{GUIDE_CHART}}</div>{{GUIDE_MONTHS}}\n" in tpl,
                  "index.html's token has no bytes of its own (the other guides stay byte-identical)"))
# The pre-paint opener, right after the fold (served with it, so the homepage
# and a guide without a table carry none): ES5 like index.html's other inline
# scripts; it opens the fold when the address names it or an element inside it
# (a month row), by id, never a selector built from the address.
op = re.search(r'</details>(<script>.*?</script>)\n(?:\s*<!--.*?-->\n)?        <div id="guideSeason"', au, re.S)
ops = op.group(1) if op else ""
results.append(ok(op is not None and ops == server._FOLD_OPEN and "<script>" not in home.split('<div id="guideSeason"')[0][-400:]
                  and not re.search(r"\b(?:let|const)\b|=>", ops) and "getElementById(h)" in ops
                  and "f.contains(e)" in ops and "f.open=true" in ops and "querySelector" not in ops,
                  "a pre-paint script right after the fold opens it for #when-to-go or a month row (ES5, by id)"))
hc = re.search(r'window\.addEventListener\("hashchange", \(\) => \{.*?\n\}\);', APP, re.S)
results.append(ok(hc is not None and '$("when-to-go")' in hc.group(0) and ".open = true" in hc.group(0),
                  "app.js opens it for a link to it or a month row followed after the page loaded (hashchange)"))
hide = re.search(r'const wtg = \$\("when-to-go"\);\s*if \(wtg\) wtg\.hidden = iso !== window\.__WGGC__;', APP)
results.append(ok(hide and APP.index(hide.group(0)) > APP.index("function renderGuide(iso)")
                  and APP.index(hide.group(0)) < APP.index("function renderGuideFares("),
                  "app.js renderGuide hides it when the guide on screen isn't the server's own"))

server.Handler.log_message = lambda self, *a: None
httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % httpd.server_address[1]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def status(path):
    try:
        with urllib.request.build_opener(NoRedirect).open(BASE + path, timeout=30) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, ""


codes = {p: status(p) for p in ("/guide/australia", "/guide/australia/when-to-go", "/guide/australia/january",
                                 "/guide/australia/x/y", "/guide/portugal/months")}
httpd.shutdown()
results.append(ok(codes["/guide/australia"][0] == 200 and 'id="when-to-go"' in codes["/guide/australia"][1]
                  and all(v[0] == 404 for p, v in codes.items() if p != "/guide/australia"),
                  "/guide/australia is 200 with the table; every /guide/<slug>/<x> is a 404 (%s)"
                  % {p: v[0] for p, v in codes.items()}))

print("\n%d/%d passed" % (sum(1 for r in results if r), len(results)))
sys.exit(0 if all(results) else 1)
