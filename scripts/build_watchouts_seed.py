#!/usr/bin/env python3
"""Write fxtracker/watchouts_seed.json: Canada's safety notes for every country
the site can ask for, as the copy a freshly started server has before storage
answers, or with nothing stored (fxtracker/watchmem.py).

    /usr/bin/python3 scripts/build_watchouts_seed.py            # about 20 minutes
    /usr/bin/python3 scripts/build_watchouts_seed.py --mirror DIR   # also keeps Canada's replies there

Run it from a machine Canada answers (curl -m 20 https://data.international.gc.ca/travel-voyage/cta-cap-jp.json),
now and then: the server re-reads every page changed since, one a minute, and
serves the older copy of those, dated, meanwhile. Then commit the file.

The countries are the guides' (public/slugs.json) and every one in the list
Canada writes with the page files (canada.LIST, not the newer one its levels
come from, whose dates are not theirs); one the feed has no file for
(404/410) is left out. One request at a time, PACE apart, with the User-Agent
and retries of scripts/dev/avoid_lines_dump.py. PACE is 5 s: on 2026-12-23, at 1.1 s,
13 requests in 20 s were answered and the next ones never got a
connection, for over 13 minutes, while at 5 s the whole list went through.
A country that failed is asked for once more at the end; GIVE_UP failures in a
row and the run stops, since Canada isn't answering this machine.

A partial run never replaces a good file: it is refused when over 5% of the
countries failed, or when it holds under 95% of the countries the file in place
has (delete that file to start over). A country that failed keeps its copy, and
its day, from the file in place.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts", "dev"))
from fxtracker import canada, watchmem, watchouts  # noqa: E402
from avoid_lines_dump import fetch  # noqa: E402

PACE = 5.0
GIVE_UP = 4          # each one is three tries of 30 s
MAX_FAILED = 0.05
MIN_KEPT = 0.95


def countries():
    """(the ISO codes to ask for, the day Canada wrote its list)."""
    with open(os.path.join(ROOT, "public", "slugs.json"), encoding="utf-8") as f:
        guides = {c[:2] for c in json.load(f).values()}     # England, Scotland and Wales read the UK's
    lst = canada.fetch_list()
    return sorted(c for c in guides | set(lst["published"]) if c.isalpha()), lst["generated"][:10]


def in_place(out):
    try:
        with open(out, encoding="utf-8") as f:
            doc = json.load(f)
        return doc["items"] if doc["v"] == watchmem.VERSION else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def build(isos, wrote, out, mirror=None, pace=PACE):
    """0 when `out` was written, 1 when the run was refused (`out` untouched)."""
    items, failed, absent, empty, last = {}, [], [], [], 0.0
    todo, again, row = list(isos), set(), 0
    while todo:
        iso = todo.pop(0)
        time.sleep(max(0.0, pace - (time.time() - last)))
        try:
            raw = fetch(iso.lower())
            if raw is not None and mirror:
                with open(os.path.join(mirror, iso.lower() + ".json"), "w", encoding="utf-8") as f:
                    json.dump(raw, f, ensure_ascii=False)
            payload = watchouts.read_feed(iso, raw) if raw is not None else None
        except Exception as e:
            print("%s failed: %s: %s" % (iso, type(e).__name__, e), flush=True)
            if iso in again:
                failed.append(iso)
                continue
            again.add(iso)
            todo.append(iso)
            row += 1
            if row >= GIVE_UP:
                print("refused: %d in a row failed, Canada isn't answering; try again in half an hour. %s is as it was" % (row, out))
                return 1
            continue
        finally:
            last = time.time()
        row = 0
        if payload is None:
            absent.append(iso)
            continue
        if payload["watchouts"] or payload["regional"]:
            items[iso] = {"at": int(last), "pub": canada.page_date(raw), "wrote": wrote, "payload": payload}
        else:
            empty.append(iso)
        print("%s %d notes, %d regional" % (iso, len(payload["watchouts"]), len(payload["regional"])), flush=True)
    print("%d countries asked for: %d with notes, %d with a page but none (%s), %d with no page (%s), %d failed (%s)" % (
        len(isos), len(items), len(empty), " ".join(empty), len(absent), " ".join(absent), len(failed), " ".join(failed)))
    old = in_place(out)
    items.update({iso: old[iso] for iso in failed if iso in old})
    if not items or len(failed) > MAX_FAILED * len(isos):
        print("refused: too many failed; %s is as it was" % out)
        return 1
    if len(items) < MIN_KEPT * len(old):
        print("refused: the file in place has %d countries, this run %d; it is as it was" % (len(old), len(items)))
        return 1
    tmp = out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        # One country a line, sorted, so a rebuild's diff reads by country.
        f.write('{"v":%d,"items":{\n' % watchmem.VERSION)
        f.write(",\n".join('"%s":%s' % (i, json.dumps(items[i], ensure_ascii=False, separators=(",", ":"))) for i in sorted(items)))
        f.write("\n}}\n")
    with open(tmp, encoding="utf-8") as f:
        json.load(f)
    os.replace(tmp, out)
    print("wrote %s (%d bytes)" % (out, os.path.getsize(out)))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=watchmem.SEED)
    ap.add_argument("--mirror", help="also keep each reply as <iso>.json in this folder")
    ap.add_argument("--pace", type=float, default=PACE, help="seconds between requests (default %(default)s)")
    a = ap.parse_args()
    if a.mirror:
        os.makedirs(a.mirror, exist_ok=True)
    try:
        isos, wrote = countries()
    except (OSError, ValueError) as e:
        print("refused: Canada's list of its page files can't be read (%s); %s is as it was" % (e, a.out))
        return 1
    return build(isos, wrote, a.out, a.mirror, a.pace)


if __name__ == "__main__":
    sys.exit(main())
