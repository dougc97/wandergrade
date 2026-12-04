#!/usr/bin/env python3
"""Render the monthly digest for every month from FROZEN inputs, offline, so
a render can be pinned (the golden hashes), read back and checked against
its payload (digest_check.py), and compared with another code tree's.

    /usr/bin/python3 scripts/digest_snapshot.py --root <tree> --out <file.json>
        [--variants USD|all|EUR,GBP] [--html-dir DIR] [--month N] [--data-out <file.json>]
        [--window N | --single]

<tree> is any checkout of the repo (this one, or extract_code's copy of an
older commit's code): its fxtracker package and public/ data are what get
imported and read. Everything that would touch the network or the clock is
replaced through seams that exist in the old and new code alike:

  dates               picks.datetime / pricelevel.datetime: today 2026-10-03,
                      now 12:00 UTC
  rates.compute_favorability(base=...)   scripts/digest_golden/fixtures/rates_<CUR>.json
  advisories.get_advisories              .../advisories_us.json
  popularity.get_arrivals                raises: the fixed fallback popular set
  rates.fetch_json                       .../flights_<ISO>.json and flight_value_<ISO>.json
                                         by origin; any other URL raises
  flights.is_configured                  False
  picks.cover / picks.cover_file        deterministic fakes keyed on the title or
                                         the pinned file's name (None for some);
                                         cover_file only where the tree has it;
                                         snapshot(offline_covers=True) keeps the
                                         tree's own, every lookup failing on the
                                         frozen urlopen (no pick gets a cover)
  urllib.request.urlopen                 raises: a live call fails the run

The fixtures are copies, frozen on purpose: refreshing scripts/parity's own
fixtures must not move the golden output.

Writes {"USD": {"1": [subject, body], ...}, ...}. --data-out also writes the
payloads the bodies were rendered from ({"USD": {"1": {...}, ...}, ...}:
picks.build_window's (picks.build's in a tree without the window) for a
USD-only run, picks.build_variant's otherwise), which is how one tree's
picks, grades, links and numbers are compared with another's whatever either
email looks like.

The window (Doug, 2026-11-03: "window 1-3"; first issue Jan 1 2027): a tree
with picks.gather_window renders each month's WINDOW issue, keyed by the
window's FIRST month, so "2" is the Jan 1 issue (February to April) and
--month 2 renders it. --window N renders it with an N-month window instead
(--window 1: the one month [m], which picks what a single-month build picks
for m). --single renders the single-month issue (picks.build(month=m) /
picks.build_variant on picks.gather(m)), the payload an older tree such as
BASE builds, and the one the payload comparisons hold to it. A tree without
the window (BASE, REDESIGN) always renders that one.

BASE is the commit the Dec 2026 redesign started from. The tests compare this
tree with it in two ways that don't read the body: the payloads must be equal
but for ADDED_FIELDS and CHANGED_FIELDS below, each held to its rule
(test_digest_variants 1), and every Buttondown call and printed line must be
equal once each body is swapped for a token (test_send_digest 1). The base
runs with GRAFTS applied: the scoring changes made on purpose since (review
#21's Affordability, item D's visitor-fee rule), each named with its
reason. Until then the tests compared bodies with commit 4788fd2's, less a
list of stripped pieces; that machinery went with the redesign (REVIEW3,
COVERS, CHEAP_LINK, the cost-line and weights grafts, the subject mapping),
since a body nearly every piece of which changed can't be compared that way.
What the body says is now checked against its own payload (digest_check.py).

REDESIGN is the Dec 2026 redesign itself (dec/newsletter-polish), which the
window was carried onto in Nov 2026, as main has it since: scripts/
test_digest_window.py --wording-base holds this tree's single-month
payloads, and its one-month window renders less the window's own pieces,
to it. WINDOW_REF is the window branch (dec/digest-window), built on the
old layout: --window-ref holds this tree's window payloads, subjects and
hidden preheaders to it, run with GRAFTS too.
"""

import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import types
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "digest_golden", "fixtures")
TODAY = datetime.date(2026, 10, 3)
# main before the Dec 2026 redesign (the tree dec/newsletter-polish was cut from).
BASE = "7a1491f"
# The Dec 2026 redesign (dec/newsletter-polish), the tree the window was ported
# onto: cut from 8587315, then merged in up to cf43953 (its photo credits
# without a signature's "(more photos)" and its footer date in non-breaking
# hyphens) and up to 140a733 (compact-card photos that grow with the card on
# a desktop, and no "Don't miss" highlight inside an avoid-all zone) and up
# to 643835f (that change's review fixes, which leave every render as it was,
# and the offline fx-trend check), and then main up to 1a1d75b (Nov 2026:
# the redesign shipped there with 643835f, then the site reviews' batch B
# and rounds 6-8, whose review #21 Affordability, household prices, station
# rain, Taiwan's price basis and visitor-fee rule change which countries,
# grades and numbers the email shows), and then main up to 39aca9b (round 10,
# Nov 2026: the site's failed-live-rates lines, Top Picks with no partial
# ranking, control names, quoted sentences cut at a word, all of which leave
# every render as it was), and then main up to 8243f64 (rounds 11-24, Nov 26
# to Dec 1 2026: stay buttons, Top Picks postcard, Canada's advisory dates,
# Mali's reasons, the fare shadow test, guide layout and photos, globes, the
# UK map, the GetYourGuide button). Of those only a035265 (guide photos batch
# 1) reaches the email, through public/activities.json: Turkey's first
# gallery entry is now a pinned file, so its cover follows the guide hero,
# and the new "p" photo pins ride along unrendered in a pick's highlights.
# No frozen USD issue features Turkey, so every USD render stays as it was.
# Move this with each later merge from main, to the commit that ships.
REDESIGN = "8243f64"
# The window branch (dec/digest-window), on the old layout: its selection,
# subject and hidden preheader are what the port keeps.
WINDOW_REF = "59f69b7"
# Fields this tree adds to a pick or gem that BASE's payload doesn't have, each
# with its reason. The payload comparison (test_digest_variants 1) sets these
# aside and nothing else, so name every one.
ADDED_FIELDS = (
    # A pick's cover at 440x336 (picks.THUMB_W x THUMB_H; 220x168 until
    # 2026-11-12), for the compact cards (picks._banner's "thumb"): the same
    # photo as "photo" from the same image service, where the cards used to
    # load the 1024x420 banner into a 110x84 box. None on a pick with no
    # cover and on every gem, as "photo" is.
    "photo_thumb",
)
# Fields BASE's payload has too, whose value this tree changes on purpose,
# each with its rule. The payload comparison sets these aside for its
# field-for-field equality and holds each to its rule on its own
# (test_digest_variants 1), so name every one with the rule that proves it.
CHANGED_FIELDS = (
    # A pick's or gem's highlights (the top card's "Don't miss" line): BASE
    # keeps the country's first two in activities.json; this tree keeps the
    # first two that its guide does not mark as inside a Global Affairs
    # Canada avoid-all zone (picks.highlights, public/avoid-marks.json; Doug,
    # 2026-11-12). The only differences allowed: a marked label gone, and the
    # next unmarked one moved up.
    "activities",
)


# Scoring changes made on purpose since BASE, grafted onto the base's code by
# extract_code, so the comparisons with it (test_digest_variants 1,
# test_send_digest 1) still prove that the redesign changed wording and
# layout and nothing else, and that these are the only changes to which
# countries, grades and numbers go out. Each is (file, the base's text, what
# replaces it, why); the base's text must occur once.
GRAFTS = (
    # Review #21 (Doug, 2026-11-23): Affordability is the price level alone,
    # 100 at 15% of home prices and 0 at 130% (was 0.7 x a price part that
    # maxed at 35% + 0.3 x the currency move vs its 1-yr average).
    ("fxtracker/picks.py", "    aff = clamp100(((1.3 - pl) / 0.95) * 100)\n",
     "    aff = clamp100(((1.3 - pl) / 1.15) * 100)\n", "review #21: Affordability's wider price scale"),
    ("fxtracker/picks.py", '        "afford": clamp100(aff * 0.7 + fx * 0.3),\n',
     '        "afford": aff,\n', "review #21: no currency move inside Affordability"),
    # Item D of the 2026-11-24 follow-ups: no country with a mandatory daily
    # visitor fee (visa.json "fee": Bhutan's US$100 a night) is a pick or a
    # gem, as the site's Top Picks and Hidden gems leave it out (picks.fee_isos).
    # On the frozen fixtures, before the station rain (r6/rain), Bhutan was a
    # gem in the CNY and JPY editions' October and November and the KRW
    # edition's November, and never in USD. With Paro's station rain it would
    # be a USD gem in 9 months (Mar-Jun, Aug-Dec; staged runs 2026-11-24),
    # and the rule takes it out of each. Made origin-aware the same day
    # (Doug): a home whose nationals pay a rate of their own (visa.json fee
    # "local": Indian nationals' ₹1,200 a night) isn't held to it, so the INR
    # edition ranks Bhutan like any other country.
    ("fxtracker/picks.py", "def _load(name):\n",
     'def fee_isos(origin=None):\n    v = _load("visa.json")\n'
     '    own = lambda f: isinstance(f.get("local"), dict) and isinstance(f["local"].get(origin), dict) \\\n'
     '        and isinstance(f["local"][origin].get("amount"), (int, float)) and f["local"][origin]["amount"] > 0 \\\n'
     '        and bool(f["local"][origin].get("cur"))\n'
     '    return {i for i, x in v.items() if isinstance(x, dict) and isinstance(x.get("fee"), dict)\n'
     '            and isinstance(x["fee"].get("usd"), (int, float)) and x["fee"]["usd"] > 0\n'
     '            and not (origin and own(x["fee"]))}\n\n\n'
     "def _load(name):\n", "item D: the visitor-fee countries (picks.fee_isos), by the edition's home"),
    ("fxtracker/picks.py",
     "    scored = []\n    for iso in CUR_BY_ISO:\n        if v.exclude_home and iso == v.home_iso:\n",
     "    scored = []\n    fee = fee_isos(v.home_iso)\n    for iso in CUR_BY_ISO:\n        if v.exclude_home and iso == v.home_iso:\n",
     "item D: read them once per edition, for its home"),
    ("fxtracker/picks.py",
     '        if s and s["advLvl"] != 3:   # default "safe" floor: drop Level 3 (4 already gone)\n',
     '        if s and s["advLvl"] != 3 and iso not in fee:\n',
     "item D: no visitor-fee country among the picks and gems"),
    # The same rule in the window's loop (picks.build_variant scores each
    # window month and keeps home_picks.best_of_window's), which a window
    # tree older than main's 1a1d75b (WINDOW_REF) has in place of the
    # single month's: it uses the fee set the graft above reads.
    ("fxtracker/picks.py",
     '        if not best or best["s"]["advLvl"] == 3:   # default "safe" floor: drop Level 3 (4 already gone)\n',
     '        if not best or best["s"]["advLvl"] == 3 or iso in fee:\n',
     "item D: no visitor-fee country among a window issue's picks and gems"),
)


def extract_code(root, rev, dest):
    """Commit `rev`'s code (fxtracker/ and send_digest.py, from `root`'s
    repository) into the empty directory `dest`, on `root`'s data: dest/public
    is a link to root/public. The data is input, not code, so a comparison
    with `rev` shows what the code changed and nothing a data refresh did
    (as the 4788fd2 comparisons took this tree's climate.json). GRAFTS are
    applied where `rev` has the text they replace (a later `rev` that has the
    change already is left alone). Raises RuntimeError with git's message
    when `rev` can't be read, and when a graft's text occurs more than once."""
    q = lambda x: "'" + x.replace("'", "'\\''") + "'"
    p = subprocess.run("git -C %s archive %s fxtracker send_digest.py | tar -x -C %s"
                       % (q(root), q(rev), q(dest)), shell=True, capture_output=True, text=True, timeout=50)
    if p.returncode != 0 or not os.path.isdir(os.path.join(dest, "fxtracker")):
        raise RuntimeError("git archive %s failed: %s" % (rev, (p.stderr or p.stdout).strip()))
    for rel, old, new, why in GRAFTS:
        path = os.path.join(dest, rel)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        n = text.count(old)
        if n > 1:
            raise RuntimeError("graft %r: its text occurs %d times in %s at %s" % (why, n, rel, rev))
        if n == 1:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace(old, new))
    os.symlink(os.path.join(root, "public"), os.path.join(dest, "public"))


class _Date(datetime.date):
    @classmethod
    def today(cls):
        return cls(TODAY.year, TODAY.month, TODAY.day)


class _DateTime(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(TODAY.year, TODAY.month, TODAY.day, 12, 0, tzinfo=tz)


DATETIME_SHIM = types.SimpleNamespace(date=_Date, datetime=_DateTime,
                                      timezone=datetime.timezone, timedelta=datetime.timedelta)


def _fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


def fake_cover(query, width=1024, height=420):
    """Deterministic stand-in for the Wikipedia/Commons lookup of a title
    (picks.cover): about one query in four has no usable photo, as in real
    life (the site's checks refuse it, or the page has none)."""
    if not query:
        return None
    h = hashlib.sha256(query.encode("utf-8")).hexdigest()
    if int(h[:2], 16) < 64:
        return None
    slug = "".join(ch if ch.isalnum() else "_" for ch in query)[:40]
    return {"url": "https://images.example/%s_%dx%d.jpg?h=%s" % (slug, width, height, h[:8]),
            # The compact cards' small copy (picks._banner's "thumb", at
            # picks.THUMB_W x THUMB_H: test_digest_variants 8 holds the two
            # equal); BASE's code doesn't read it, so its payload is the same
            # as before.
            "thumb": "https://images.example/%s_440x336.jpg?h=%s" % (slug, h[:8]),
            "credit": {"artist": "Artist %s" % h[2:6], "license": "CC BY-SA 4.0",
                       "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
                       "page": "https://commons.wikimedia.org/wiki/File:%s.jpg" % slug}}


def fake_cover_file(name, width=1024, height=420):
    """The same for a gallery's pinned Commons file (picks.cover_file),
    keyed on "File:<name>", so a file never shares a title's answer."""
    if not name:
        return None
    return fake_cover("File:" + name, width, height)


def fake_rule_cover(a):
    """The cover the rule must pick for activities.json entry `a` under the
    fakes, worked out here rather than by the code under test: `photo` where
    there is one, then the first six gallery entries, each once; the first
    the fakes answer wins (fake_cover for a title, fake_cover_file for a
    pinned {file, label}). None when none answers."""
    seen = []
    for e in ([a["photo"]] if a.get("photo") else []) + list(a.get("gallery") or [])[:6]:
        if e in seen:
            continue
        seen.append(e)
        c = fake_cover_file(e["file"]) if isinstance(e, dict) else fake_cover(e)
        if c:
            return c
    return None


def _no_network(*a, **k):
    raise RuntimeError("digest_snapshot: live network call attempted: %r" % (a[:1],))


# The tree's own cover lookups, as install() found them before the fakes
# went in (snapshot(offline_covers=True) puts them back).
REAL_COVERS = {}


def install(root):
    """Import `root`'s fxtracker with every outside seam frozen; returns
    (picks, newsletter, variants-module-or-None)."""
    sys.path.insert(0, root)
    for m in [m for m in sys.modules if m == "fxtracker" or m.startswith("fxtracker.")]:
        del sys.modules[m]
    from fxtracker import advisories, flights, newsletter, picks, popularity, pricelevel, rates
    try:
        from fxtracker import digest_variants
    except ImportError:
        digest_variants = None
    assert os.path.realpath(picks.__file__).startswith(os.path.realpath(root)), picks.__file__

    urllib.request.urlopen = _no_network
    picks.datetime = DATETIME_SHIM
    pricelevel.datetime = DATETIME_SHIM

    def compute_favorability(baseline_days=365, threshold_pct=2.0, watch=None, base="USD"):
        return _fixture("rates_%s.json" % base)

    def get_advisories(source="us"):
        return _fixture("advisories_%s.json" % source)

    def get_arrivals():
        raise RuntimeError("popularity frozen: fallback set")

    def fetch_json(url, retries=3):
        for kind in ("flight-value", "flights"):
            pre = "/api/%s?origin=" % kind
            if pre in url:
                iso = url.split(pre, 1)[1][:2]
                return _fixture("%s_%s.json" % (kind.replace("-", "_"), iso))
        raise RuntimeError("fetch_json frozen: no fixture for %s" % url)

    rates.compute_favorability = compute_favorability
    advisories.get_advisories = get_advisories
    popularity.get_arrivals = get_arrivals
    rates.fetch_json = fetch_json
    flights.is_configured = lambda: False
    REAL_COVERS.clear()
    REAL_COVERS.update(cover=picks.cover, cover_file=getattr(picks, "cover_file", None))
    picks.cover = fake_cover
    if hasattr(picks, "cover_file"):        # the cover rule's file lookup (old trees lack it)
        picks.cover_file = fake_cover_file
    return picks, newsletter, digest_variants


def snapshot(root, codes=("USD",), months=range(1, 13), keep_data=False, offline_covers=False,
             window=None, single=False):
    """{code: {month: [subject, body]}} (and the payloads with keep_data).
    A tree with the window (picks.gather_window) renders each month's window
    issue, keyed by its first month, `window` months long (None: the tree's
    own picks.WINDOW); `single` renders the single-month issue instead, as a
    tree without the window does."""
    picks, newsletter, dv = install(root)
    windowed = hasattr(picks, "gather_window") and not single
    if window is not None and not windowed:
        raise ValueError("--window: %s has no picks.gather_window, or --single was asked for" % root)
    if offline_covers:
        # The tree's own lookups on the frozen urlopen: each fails, as with
        # Wikipedia or Commons down, and no pick gets a cover.
        picks.cover = REAL_COVERS["cover"]
        if REAL_COVERS["cover_file"]:
            picks.cover_file = REAL_COVERS["cover_file"]
    out = {}
    datas = {}
    for m in months:
        if codes == ("USD",):
            # The USD-only entry point, exactly as a USD-only send_digest run
            # calls it: build_window for a tree with the window, else the
            # legacy build (the only one an old tree has).
            data = picks.build_window(m, window) if windowed else picks.build(month=m)
            out.setdefault("USD", {})[str(m)] = list(newsletter.render_digest(data))
            datas.setdefault("USD", {})[m] = data
            continue
        shared = picks.gather_window(m, window) if windowed else picks.gather(m)
        for c in codes:
            data = picks.build_variant(shared, dv.VARIANTS[c])
            out.setdefault(c, {})[str(m)] = list(newsletter.render_digest(data))
            datas.setdefault(c, {})[m] = data
    return (out, datas) if keep_data else out


def page(subject, body):
    """A viewable HTML page around an email body."""
    import html
    return ("<!doctype html>\n<html><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>%s</title></head><body style=\"margin:0;background:#f4f5f6\">\n%s\n</body></html>\n"
            % (html.escape(subject), body))


def digest_hashes(snap):
    return {c: {m: hashlib.sha256((sb[0] + "\n" + sb[1]).encode("utf-8")).hexdigest()
                for m, sb in sorted(per.items(), key=lambda kv: int(kv[0]))}
            for c, per in snap.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.dirname(HERE))
    ap.add_argument("--out", required=True)
    ap.add_argument("--variants", default="USD", help="USD, all, or a comma list")
    ap.add_argument("--month", type=int, default=None)
    ap.add_argument("--html-dir", default=None, help="also write <CODE>-<month>.html pages")
    ap.add_argument("--data-out", default=None, metavar="FILE",
                    help="also write the payloads the bodies were rendered from")
    ap.add_argument("--window", type=int, default=None, metavar="N",
                    help="render the window issue with an N-month window (1-12; default: the tree's "
                         "picks.WINDOW); --window 1 is the single-month selection")
    ap.add_argument("--single", action="store_true",
                    help="render the single-month issue (picks.build / picks.gather), as a tree "
                         "without the window does")
    a = ap.parse_args()
    if a.window is not None and a.single:
        ap.error("--window and --single don't go together")
    root = os.path.abspath(a.root)
    if a.variants == "all":
        sys.path.insert(0, root)
        from fxtracker.digest_variants import PICKER_ORDER
        codes = tuple(PICKER_ORDER)
    else:
        codes = tuple(c.strip().upper() for c in a.variants.split(",") if c.strip())
    months = [a.month] if a.month else range(1, 13)
    snap, datas = snapshot(root, codes, months, keep_data=True, window=a.window, single=a.single)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=0, sort_keys=True)
    if a.data_out:
        with open(a.data_out, "w", encoding="utf-8") as f:
            json.dump(datas, f, ensure_ascii=False, indent=0, sort_keys=True)
    if a.html_dir:
        os.makedirs(a.html_dir, exist_ok=True)
        for c, per in snap.items():
            for m, (subj, body) in per.items():
                with open(os.path.join(a.html_dir, "%s-%s.html" % (c, m)), "w", encoding="utf-8") as f:
                    f.write(page(subj, body))
    print("wrote %s: %s" % (a.out, ", ".join("%s x%d" % (c, len(p)) for c, p in snap.items())))


if __name__ == "__main__":
    main()
