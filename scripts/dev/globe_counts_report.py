#!/usr/bin/env python3
"""The Wander List globe's anonymous daily counts (fxtracker/usecount.py), in
plain words: how many page views showed the globe and how many globe share
images were made, day by day, with the last 7 and 30 days' totals. Read-only.

    /usr/bin/python3 scripts/dev/globe_counts_report.py https://wandergrade.com/api/count
    /usr/bin/python3 scripts/dev/globe_counts_report.py saved.json

The argument is GET /api/count's JSON: its URL, or a file saved from it.
"stored": false means the server couldn't read Upstash and answered with its
own counts since it last started (a part of the real numbers).
"""
import gzip
import json
import sys
import urllib.request


def read(src):
    if src.startswith(("http://", "https://")):
        # Cloudflare answers Python's default User-Agent with a 403.
        req = urllib.request.Request(src, headers={"User-Agent": "wandergrade-report/1.0",
                                                   "Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))
    with open(src, encoding="utf-8") as f:
        return json.load(f)


def words(n, one, many):
    return "%d %s" % (n, one if n == 1 else many)


def totals(rows):
    return (sum(int(r.get("globe_open") or 0) for r in rows), sum(int(r.get("globe_image") or 0) for r in rows))


def report(doc, out=print):
    rows = [r for r in doc.get("days") or [] if isinstance(r, dict) and r.get("d")]
    rows.sort(key=lambda r: r["d"], reverse=True)
    out("Wander List globe: anonymous daily counts (UTC days, newest first)")
    out("Source: %s" % ("stored in Upstash" if doc.get("stored")
                        else "the server's own memory since its last restart (Upstash unreadable): a part of the real numbers"))
    if not rows:
        out("\nNo days in the answer.")
        return
    cap = doc.get("cap")
    capped = lambda v: "+" if cap and v >= cap else " "
    out("\n  %-10s %12s %13s" % ("day", "globe opens", "globe images"))
    for r in rows:
        o, i = int(r.get("globe_open") or 0), int(r.get("globe_image") or 0)
        out("  %-10s %11d%s %12d%s" % (r["d"], o, capped(o), i, capped(i)))
    out("")
    if cap and any(int(r.get(k) or 0) >= cap for r in rows for k in ("globe_open", "globe_image")):
        out("+ reached the daily cap of %d a server process counts: there may have been more\n" % cap)
    for n in (7, 30):
        o, i = totals(rows[:n])
        out("%s %s, %s" % (("Last %d days:" % n).ljust(14), words(o, "globe open", "globe opens"),
                           words(i, "globe image", "globe images")))
    o, i = totals(rows)
    if o:
        out("Images per open: %.2f" % (i / o))


def main(argv):
    if len(argv) < 2:
        print(__doc__.split("\n\n")[1])
        return 2
    report(read(argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
