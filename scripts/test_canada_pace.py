"""gen_stay_spots.py --check asks Canada slowly (2026-12-23: its host cut a Mac
off after 10 to 13 quick requests), without the network and on a clock the
test moves.

    /usr/bin/python3 scripts/test_canada_pace.py

  * one page at a time, CANADA_GAP after the last answer, whether it came,
    was a 404 or failed; a page is asked for twice at most;
  * a page read is kept, a day at most: a second run asks only for what is
    missing, and an old, future-dated or broken kept page is asked for again;
  * a second run at the same time waits for the first one;
  * a 404 is "no page"; a refusal (403) or a 200 that is no country's page,
    or has no advisories, is a failure, so
    neither a hiccup nor a cut-off reads as "no zones" or "zone gone";
  * after CANADA_GIVE_UP countries in a row it asks for no more; whenever a
    country wasn't checked it says the check is not complete and which ones,
    and a later run ends with the same review as one that was never cut off;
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
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from fxtracker import advisories, canada, rates, watchouts  # noqa: E402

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


class Refused(Exception):
    code = 403


CLOCK, ASKED, ANSWERS = Clock(), [], {}
g.time = CLOCK
BLOCK = "<h3>Border with Y - Avoid all travel</h3><p>Avoid all travel to within 5 km of the border with Y.</p>"

CALM = "<h3>X - Take normal security precautions</h3><p>Take normal security precautions in X.</p>"


def page(zone=False):
    return {"data": {"advisory-state": 1, "eng": {"name": "X", "url-slug": "x", "advisories": BLOCK if zone else CALM,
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
    results.append(ok(g.CANADA_KEEP <= 86400, "a kept page counts for a day at most, so a month's check never reads the last one's"))
    old, ahead, broken = [os.path.join(d1, i + ".json") for i in ("aa", "ab", "ac")]
    os.utime(old, (CLOCK.t - g.CANADA_KEEP - 1,) * 2)
    os.utime(ahead, (CLOCK.t + 3600,) * 2)
    open(broken, "w").write('{"data": ')
    os.utime(broken, (CLOCK.t, CLOCK.t))
    lines, _ = run()
    results.append(ok([a[0] for a in ASKED] == ["AA", "AB", "AC"] and lines == whole,
                      "a kept page that is old, from the future or broken is asked for again (%s)" % [a[0] for a in ASKED]))

    fresh(os.path.join(d, "blip"))
    bare = page()
    del bare["data"]["eng"]["advisories"]
    ANSWERS.update({"AE": [TimeoutError("slow"), page(True)], "AF": [{"data": {}}, {"data": {}}], "AG": Refused("403"),
                    "AH": Refused("403"), "AJ": bare, "AK": TimeoutError("slow"), "AL": TimeoutError("slow")})
    lines, _ = run()
    results.append(ok([a[0] for a in ASKED].count("AE") == 2 and set(gaps()) == {g.CANADA_GAP}
                      and any(x.startswith("AE ") and "Border with Y" in x for x in lines),
                      "one failure is asked again at the same pace, and its zone is reviewed"))
    bad = ["AF", "AG", "AH", "AJ", "AK", "AL"]
    results.append(ok(all([a[0] for a in ASKED].count(i) == 2 for i in bad)
                      and all(any(x.startswith(i + " ") and "unreadable" in x for x in lines) for i in bad)
                      and not any(os.path.exists(os.path.join(d, "blip", i.lower() + ".json")) for i in bad)
                      and lines[-1].startswith("NOT COMPLETE: 6 ") and lines[-1].endswith("(%s)" % " ".join(bad)),
                      "a refusal, a timeout, a 200 that is no country's page or has no advisories is unreadable, never"
                      " \"no zones\", and isn't kept; even at the end of the list the check says it isn't complete"))
    results.append(ok({"AI", "AL"} <= {a[0] for a in ASKED},
                      "an answer in between (AI's) starts the count of failures in a row again"))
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
    results.append(ok(last.startswith("NOT COMPLETE: 8 ") and last.endswith("(%s)" % " ".join(ISOS[4:]))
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

    # Two at once: the second, in a process of its own, waits for the lock and then reads the kept pages.
    d3 = os.path.join(d, "two")
    ANSWERS.clear()
    fresh(d3)
    os.makedirs(d3)
    with open(os.path.join(d3, ".lock"), "w") as lock:
        g.fcntl.flock(lock, g.fcntl.LOCK_EX)
        said, done = [], []

        def second():
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                g.canada_review(DATA)
            said.append(out.getvalue())
            done.append(time.monotonic())
        th = threading.Thread(target=second, daemon=True)
        th.start()
        th.join(0.5)
        waited = th.is_alive() and ASKED == []
        g.fcntl.flock(lock, g.fcntl.LOCK_UN)
    th.join(20)
    results.append(ok(waited and done and "another run" in said[0] and len(ASKED) == len(ISOS),
                      "a second run at the same time asks for nothing until the first is through"))

    # --check's last line: how old Canada's data file is, by its list.
    asked, real = [], rates.fetch_json
    ago = lambda n: time.strftime("%Y-%m-%d", time.gmtime(time.time() - n * 86400)) + " 12:40:17"
    made = {"metadata": {"generated": {"date": ago(15)}}, "data": {}}
    codes = [a + b for a in "ABCDEFGH" for b in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    site = {"metadata": {"date-created": ago(0)}, "data": {c: {"country-iso": c, "advisory-state": 0, "date-published": {"date": ago(3 if n < 44 else 40)}}
                                                           for n, c in enumerate(codes)}}

    def the_list(url, retries=3):
        asked.append((url, CLOCK.t, retries))
        if url == advisories.CA_FEED and site is None:
            raise TimeoutError("timed out")
        return site if url == advisories.CA_FEED else made
    rates.fetch_json = the_list
    g._canada.update(next=CLOCK.t + g.CANADA_GAP, row=0)
    due = g._canada["next"]
    line = g.canada_data_age()
    said = "Canada's data file was last generated %s (Ottawa time), 15 days ago" % made["metadata"]["generated"]["date"][:16]
    results.append(ok(line == said + "; its website has changed 44 of 208 countries since" and asked == [(canada.LIST, due, 1), (advisories.CA_FEED, due, 1)],
                      "--check ends with Canada's data file's age, one more request in its turn, and what its website has changed since (%s)" % line))
    whole, site = site, None
    g._canada.update(next=CLOCK.t, row=0)
    line = g.canada_data_age()
    results.append(ok(line.startswith(said + "; how many countries its website has changed since isn't known (TimeoutError"), "... the age alone when the new list doesn't answer"))
    site = whole
    asked.clear()
    g._canada["row"] = g.CANADA_GIVE_UP
    line = g.canada_data_age()
    results.append(ok(asked == [] and "isn't known" in line and g.NOT_ASKED in line, "... not asked once Canada has stopped answering"))
    folder = os.path.join(d, "mirror-list")
    os.makedirs(folder)
    none = g.canada_data_age(folder)
    json.dump(made, open(os.path.join(folder, "index.json"), "w"))
    age = g.canada_data_age(folder)
    json.dump(site, open(os.path.join(folder, "countries.json"), "w"))
    results.append(ok("isn't known" in none and age.startswith(said + "; how many") and g.canada_data_age(folder) == said + "; its website has changed 44 of 208 countries since"
                      and asked == [], "... and --dir reads its index.json and countries.json, asking for nothing"))
    rates.fetch_json = real
    with open(os.path.join(ROOT, "scripts", "gen_stay_spots.py"), encoding="utf-8") as fh:
        src = fh.read()
    results.append(ok(re.search(r"print\(canada_data_age\(mirror\)\)\n\s+sys\.exit\(1 if bad or left or stale or us or marks else 0\)", src),
                      "... it is the last thing printed, and changes no exit code"))

    # avoid_lines_dump.py: the same pace, and it gives up too, writing nothing.
    spec = importlib.util.spec_from_file_location("avoid_lines_dump", os.path.join(ROOT, "scripts", "dev", "avoid_lines_dump.py"))
    al = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(al)
    asked, al.time = [], Clock()

    def dead(iso):
        asked.append((iso, al.time.t))
        raise TimeoutError("timed out")
    al.fetch = dead
    dump, argv, err = os.path.join(d, "dump.json"), sys.argv, io.StringIO()
    sys.argv = ["avoid_lines_dump.py", "--out", dump]
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(err):
            al.main()
        code = 0
    except SystemExit as e:
        code = e.code
    sys.argv = argv
    results.append(ok(code and len(asked) == al.GIVE_UP and not os.path.exists(dump) and al.PACE >= 5
                      and all(b[1] - a[1] >= al.PACE for a, b in zip(asked, asked[1:])),
                      "avoid_lines_dump.py asks as slowly, stops after %d failures in a row and writes nothing" % al.GIVE_UP))

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
