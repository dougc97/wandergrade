"""Month-level hazards in public/activities.json ("hazards": [{months, note,
brings?, heat?}]), in-process, no network (macOS jsc runs app.js's sentence).

    /usr/bin/python3 scripts/test_activity_hazards.py

What it holds the data to:
  * every hazard names months 1-12 and a note, and no two of a country's
    hazards share a month: the guide chart keeps one note per month
    (app.js renderCountryClimate's hzByMonth), so an overlap would hide one;
  * winter air pollution is flagged where a best-weather month would
    otherwise hide it (review 2026-11-23 item 26): Delhi scores 99 for
    weather in November. India and Pakistan Nov-Jan, Bangladesh, Nepal and
    Mongolia Dec-Feb;
  * hazards are display-only: neither scoring copy (picks.py, app.js
    valueScores) reads them, so they never move a grade or a ranking;
  * the chart line and the month table word the span the same way
    ("Nov–Jan", guide_sizers.month_span);
  * the best-weather sentence never recommends a month without a word of the
    guide's own warning about it (Jordan's July, "Peak desert heat — tough for
    hiking Petra", 2026-12-22): wherever a guide without curated months has a
    best-weather month under a hazard, that hazard has a "brings" (what the
    sentence says of it), and nowhere else; a climate.json rebuild that makes
    a new pair fails here until the phrase is written. A heat hazard ("heat")
    takes the month off the list, in the sentence and the description; smog,
    dust, smoke and midges are a caveat and every month stays named (Ghana
    without its two dusty months was left with August, the north's rains).
    The sentence is the same in the served copy, the pre-paint chart and
    app.js for all guides.
"""
import html, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from fxtracker import guide_sizers, render_guide as rg   # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or bool(c)
results = []
ACTS = json.load(open(os.path.join(ROOT, "public", "activities.json"), encoding="utf-8"))

bad, overlap = [], []
for iso, a in sorted(ACTS.items()):
    seen = set()
    for h in a.get("hazards") or []:
        m = h.get("months") or []
        if not m or not h.get("note") or any(not isinstance(x, int) or not 1 <= x <= 12 for x in m):
            bad.append(iso)
        if seen & set(m):
            overlap.append(iso)
        seen |= set(m)
results.append(ok(not bad, "every hazard has months 1-12 and a note %s" % (bad or "")))
results.append(ok(not overlap, "no country's hazards share a month %s" % (overlap or "")))

SMOG = {"IN": ([11, 12, 1], "Delhi"), "PK": ([11, 12, 1], "Lahore"), "BD": ([12, 1, 2], "Dhaka"),
        "NP": ([12, 1, 2], "Kathmandu"), "MN": ([12, 1, 2], "Ulaanbaatar")}
for iso, (months, place) in SMOG.items():
    hit = [h for h in ACTS[iso].get("hazards") or [] if place in h["note"]]
    results.append(ok(len(hit) == 1 and hit[0]["months"] == months and re.match(r"Winter (smog|haze) — ", hit[0]["note"]),
                      "%s: winter air hazard over %s naming %s" % (iso, guide_sizers.month_span(months), place)))
results.append(ok(guide_sizers.month_span([11, 12, 1]) == "Nov–Jan" and guide_sizers.month_span([12, 1, 2]) == "Dec–Feb",
                  "a span across New Year reads Nov–Jan / Dec–Feb"))

picks = open(os.path.join(ROOT, "fxtracker", "picks.py"), encoding="utf-8").read()
app = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()
vs = re.search(r"\nfunction valueScores\(.*?\n}\n", app, re.S)
results.append(ok("hazard" not in picks and vs and "hazard" not in vs.group(0).lower(),
                  "display-only: picks.py and app.js valueScores never read hazards"))

# India's month table shows the smog in its ⚠️ column, under November.
was = rg.MONTH_TABLE_ALL
try:
    rg.MONTH_TABLE_ALL = True
    t = rg.month_table("IN")
finally:
    rg.MONTH_TABLE_ALL = was
nov = re.search(r'<tr id="november"[^>]*>(.*?)</tr>', t or "", re.S)
results.append(ok(nov and "Winter smog" in nov.group(1) and "<b>Nov–Jan:</b> Winter smog" in t,
                  "India's month table: ⚠️ in November and a Nov–Jan line under the table"))

# --- the best-weather sentence against the guide's own warnings -------------------
CLIM = json.load(open(os.path.join(ROOT, "public", "climate.json"), encoding="utf-8"))
GUIDES = sorted(rg._load()["slugs"].values())
want, have, twice = set(), set(), []
for iso in GUIDES:
    c, hz = CLIM.get(iso) or {}, (ACTS.get(iso) or {}).get("hazards") or []
    met = [i for i, h in enumerate(hz) if not c.get("curated") and set(c.get("best") or []) & set(h["months"])]
    want |= {(iso, i) for i in met}
    have |= {(iso, i) for i, h in enumerate(hz) if h.get("brings")}
    if len(met) > 1:
        twice.append(iso)
results.append(ok(want == have and len(want) >= 9, "\"brings\" wherever a best-weather month is under a warning, and only there: "
                  "missing %s, idle %s" % (sorted(want - have), sorted(have - want))))
hot = {iso for iso, i in have if ACTS[iso]["hazards"][i].get("heat")}
says_heat = {iso for iso, i in have if re.search(r"\bheat\b", ACTS[iso]["hazards"][i]["note"], re.I)}
idle = [iso for iso in ACTS for h in ACTS[iso].get("hazards") or [] if h.get("heat") and not h.get("brings")]
results.append(ok(hot == says_heat == {"JO", "UZ"} and not idle, "\"heat\" on the warnings about heat, and only them: %s" % sorted(hot)))
results.append(ok(not twice, "no guide's best-weather months are under two warnings (the sentence names one) %s" % (twice or "")))

SAYS = {
    "JO": "The best weather in Jordan is in <strong>June and September</strong>. July scores well too, but brings peak desert heat.",
    "UZ": "The best weather in Uzbekistan is in <strong>September</strong>. June and August score well too, but bring desert heat.",
    "LA": "The best weather in Laos is in <strong>December, January and February</strong>, though February also brings smoke to the north.",
    "GH": "The best weather in Ghana is in <strong>January, February and August</strong>, though January and February also bring "
          "Harmattan dust haze, and August is rainy in the north.",
    "GB-SCT": "The best weather in Scotland is in <strong>June, July and August</strong>, though those months also bring midges "
              "to the west Highlands and islands.",
    "IS": "The best weather in Iceland is in <strong>June, July and August</strong>.",
}
served, chart = {}, {}
for iso in GUIDES:
    m = re.search(r"<p>(The best weather in .*?)</p>", rg.render(iso)["body"])
    served[iso] = m.group(1) if m else None
    m = re.search(r'<div class="monthslabel">📅 (The best weather in .*?)</div>',
                  guide_sizers.chart(iso, rg.name_in_text(iso), (rg.activities(iso) or {}).get("hazards")))
    chart[iso] = m.group(1) if m else None
results.append(ok(all(served[i] == s for i, s in SAYS.items()), "the sentence, for heat / a caveat on some months / on all / no warning: %s"
                  % [served[i] for i, s in SAYS.items() if served[i] != s]))
wx = [i for i in GUIDES if (CLIM.get(i) or {}).get("best") and not CLIM[i].get("curated")]
# The two served copies: the same but for how each writes an apostrophe.
off = [i for i in wx if not served[i] or html.unescape(served[i]) != html.unescape(chart[i] or "")]
results.append(ok(len(wx) > 100 and not off, "served copy = pre-paint chart on all %d best-weather guides %s" % (len(wx), off[:5] or "")))

fn = lambda name: re.search(r"\nfunction %s\(.*?\n}\n" % name, app, re.S).group(0)
js = "\n".join([re.search(r"\nconst MONTHS = \[.*?\];", app, re.S).group(0).replace("const ", "var ")]
               + [fn(n) for n in ("joinAnd", "bestSplit", "bestWeatherLine")]
               + ["var esc = (x) => String(x).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');",
                  "var IN = %s;" % json.dumps({i: [rg.name_in_text(i), CLIM[i], (rg.activities(i) or {}).get("hazards") or []] for i in wx}),
                  "var out = {}; for (const i in IN) out[i] = bestWeatherLine(esc(IN[i][0]), IN[i][1], IN[i][2]); print(JSON.stringify(out));"])
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as f:
    f.write(js)
    f.flush()
    run = subprocess.run([JSC, f.name], capture_output=True, text=True, timeout=60)
drawn = json.loads(run.stdout) if run.returncode == 0 and run.stdout.strip() else {}
off = [i for i in wx if html.unescape(drawn.get(i) or "") != html.unescape(served[i] or "")]
results.append(ok(drawn and not off, "app.js draws the served sentence on every one of them %s" % ([(i, drawn.get(i)) for i in off[:3]] or run.stderr[:200])))
rc = fn("renderCountryClimate")
results.append(ok("bestWeatherLine(esc(cname), c, hazards)" in rc, "renderCountryClimate draws it"))

# The description against the sentence: the same months, so never the hot one.
bold = lambda iso: re.search(r"<strong>(.*?)</strong>", served[iso]).group(1)
desc = [iso for iso in sorted({i for i, _ in want})
        if not any(("Best weather%s: %s." % (w, x)) in rg.meta_numberfree(iso) and ("Best weather: %s." % y) in rg.meta(iso)["desc"]
                   for w in (" in " + rg.name_in_text(iso),) for x in (bold(iso),)
                   for y in (x, rg._months_ranges(guide_sizers.best_split(CLIM[iso], ACTS[iso]["hazards"])[0])))]
results.append(ok(not desc and "July" not in rg.meta("JO")["desc"], "the descriptions name the sentence's months %s" % (desc or "")))
c = {"best": [6, 7, 9], "curated": True}
results.append(ok(guide_sizers.best_split(c, ACTS["JO"]["hazards"]) == ([6, 7, 9], [], ""), "curated months are never split"))

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
