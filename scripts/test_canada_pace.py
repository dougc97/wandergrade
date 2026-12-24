"""gen_stay_spots.py --check asks Canada slowly (2026-12-23: its host cut a Mac
off after 10 to 13 quick requests), without the network and on a clock the
test moves.

    /usr/bin/python3 scripts/test_canada_pace.py

  * one page at a time, CANADA_GAP after the last answer, whether it came,
    was a 404 or failed; a page is asked for twice at most;
  * a page read is kept: a second run asks only for what is missing, and an
    old, future-dated or broken kept page is asked for again;
  * a 404 is "no page" and a 200 that is no country's page is a failure, so
    neither a hiccup nor a cut-off reads as "no zones" or "zone gone";
  * after CANADA_GIVE_UP countries in a row it asks for no more, says the
    check is not complete and which countries it left, and a later run ends
    with the same review as a run that was never cut off;
  * --dir reads the folder and asks for nothing.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from fxtracker import rates, watchouts  # noqa: E402

spec = importlib.util.spec_from_file_location("gen_stay_spots", os.path.join(ROOT, "scripts", "gen_stay_spots.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

results = []


def ok(cond, name):
    print("  %s  %s" % ("PASS" if cond else "FAIL", name))
    return bool(cond)


class Clock:
    """gen_stay_spots' `time`: the real one at the start (the kept files' own
    dates are real), then moved by sleep and by each answer (0.5 s)."""
    def __init__(self):
        self.t = time.time()

    def time(self):
        return self.t

    def sleep(self, s):
        assert s >= 0
        self.t += s


class NotFound(Exception):
    code = 404


CLOCK, ASKED, ANSWERS = Clock(), [], {}
g.time = CLOCK
BLOCK = "<h3>Border with Y - Avoid all travel</h3><p>Avoid all travel to within 5 km of the border with Y.</p>"


def page(zone=False):
    return {"data": {"advisory-state": 1, "eng": {"name": "X", "url-slug": "x", "advisories": BLOCK if zone else "",
                                                  "security": "<h3>Crime</h3><p>Petty crime occurs.</p>"}}}


def fetch_json(url, retries=3):
    iso = re.search(r"cta-cap-(\w\w)\.json", url).group(1).upper()
    ASKED.append((iso, CLOCK.t, retries))
    CLOCK.t += 0.5
    a = ANSWERS.get(iso, page())
    a = a.pop(0) if isinstance(a, list) else a
    if isinstance(a, Exception):
        raise a
    return a


rates.fetch_json = fetch_json
ISOS = ["A" + c for c in "ABCDEFGHIJKL"]
DATA = {i: [] for i in ISOS}
g.SKIP = {"countries": {}, "marks": {"countries": {}}}


def fresh(folder):
    """As a new run of the script would find things."""
    g.CANADA_DIR = folder
    g._BLOCKS.clear()
    g._canada.update(next=0.0, row=0)
    del ASKED[:]


def run(mirror=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        lines = g.canada_review(DATA, mirror)
    return lines, out.getvalue()


def gaps():
    return [round(b[1] - a[1] - 0.5, 3) for a, b in zip(ASKED, ASKED[1:])]


with tempfile.TemporaryDirectory() as d:
    d1 = os.path.join(d, "one")
    fresh(d1)
    ANSWERS.update({"AC": page(True), "AD": NotFound("404")})
    lines, said = run()
    results.append(ok([a[0] for a in ASKED] == ISOS and gaps() == [g.CANADA_GAP] * (len(ISOS) - 1) and g.CANADA_GAP >= 5,
                      "each country is asked for once, %.0f s after the last answer, a 404 included" % g.CANADA_GAP))
    results.append(ok(all(a[2] == 1 for a in ASKED), "with no quick retries of its own (fetch_json retries=1)"))
    results.append(ok(len(lines) == 1 and lines[0].startswith("AC ") and "12 of 12 pages to read" in said,
                      "Canada's zone is flagged, a country without a page isn't (%s)" % lines))
    whole = lines

    fresh(d1)
    lines, said = run()
    results.append(ok(ASKED == [] and lines == whole and "0 of 12 pages to read" in said,
                      "a run soon after reads the kept pages, asks for nothing and says the same"))

    fresh(d1)
    old, ahead, broken = [os.path.join(d1, i + ".json") for i in ("aa", "ab", "ac")]
    os.utime(old, (CLOCK.t - g.CANADA_KEEP - 1,) * 2)
    os.utime(ahead, (CLOCK.t + 3600,) * 2)
    open(broken, "w").write('{"data": ')
    os.utime(broken, (CLOCK.t, CLOCK.t))
    lines, _ = run()
    results.append(ok([a[0] for a in ASKED] == ["AA", "AB", "AC"] and lines == whole,
                      "a kept page that is old, from the future or broken is asked for again (%s)" % [a[0] for a in ASKED]))

    fresh(os.path.join(d, "blip"))
    ANSWERS.update({"AE": [TimeoutError("slow"), page(True)], "AF": [{"data": {}}, {"data": {}}]})
    lines, _ = run()
    results.append(ok([a[0] for a in ASKED].count("AE") == 2 and set(gaps()) == {g.CANADA_GAP}
                      and any(x.startswith("AE ") and "Border with Y" in x for x in lines),
                      "one failure is asked again at the same pace, and its zone is reviewed"))
    results.append(ok([a[0] for a in ASKED].count("AF") == 2 and any(x.startswith("AF ") and "unreadable" in x for x in lines)
                      and not os.path.exists(os.path.join(d, "blip", "af.json")),
                      "a 200 that is no country's page is unreadable, not \"no zones\", and isn't kept"))
    ANSWERS.clear()

    ANSWERS.update({"AC": page(True), "AD": NotFound("404")})
    d2 = os.path.join(d, "cut")
    fresh(d2)
    cut = {i: TimeoutError("timed out") for i in ISOS[4:]}
    ANSWERS.update(cut)
    lines, _ = run()
    asked = [a[0] for a in ASKED]
    results.append(ok(asked == ISOS[:4] + [i for i in ISOS[4:8] for _ in (0, 1)],
                      "cut off, it stops after %d countries in a row (%d requests, not %d)" % (g.CANADA_GIVE_UP, len(asked), 4 + 2 * 8)))
    last = lines[-1]
    results.append(ok(last.startswith("NOT COMPLETE") and all(i in last for i in ISOS[8:]) and not any(i in last for i in ISOS[:8])
                      and sum("unreadable" in x for x in lines) == 4 and len(lines) == 6,
                      "it says so, once, with the countries left out (%s)" % last))
    for i in cut:
        del ANSWERS[i]
    fresh(d2)
    CLOCK.t += 1800
    lines, said = run()
    results.append(ok([a[0] for a in ASKED] == ISOS[4:] and lines == whole and "8 of 12 pages to read" in said,
                      "run again half an hour later it asks only for the rest and ends as a run that was never cut off"))

    fresh(os.path.join(d, "none"))
    lines, said = run(d2)
    results.append(ok(ASKED == [] and lines == whole and said == "" and not os.path.exists(os.path.join(d, "none")),
                      "--dir reads the folder, a country kept as having no page too, and asks for nothing"))

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
