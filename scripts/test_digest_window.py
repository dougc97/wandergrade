#!/usr/bin/env python3
"""The newsletter's window (Doug, 2026-11-03: "window 1-3"): from the Jan 1
2027 issue each country in the Top 5 and the Hidden gems is graded in its
best month of the three after the send month (Jan 1 -> Feb, Mar, Apr), the
site's "Any time" rule (app.js bestOfWindow; its tested Python copy is
fxtracker/home_picks.best_of_window) on a fixed three-month window. Offline,
on scripts/digest_snapshot.py's frozen inputs (today 2026-10-03):

  1. the window: picks.gather_window's default is next month and the two
     after ([11, 12, 1] on 2026-10-03), an explicit start N gives N..N+2
     across the Dec->Jan wrap, the first month's year its next occurrence
     (render_cheapest.year_for) and the next year from January on;
     picks.gather(m) and picks.build(month=m) carry no window at all;
  2. the selection, all ten editions x 12 window starts: each pick's and
     gem's month is home_picks.best_of_window's choice over that country's
     per-month picks._score, its scores are that month's _score exactly, and
     the lists are every eligible country (Level 3 and 4 out, and a country
     whose visitor fee is the US-dollar rate for the edition's home:
     picks.fee_isos, main's item D) ranked by the shown value, then the
     chosen month's unrounded raw, then the name, split into
     picks._popular_set's top 5 and the rest's top 3;
  3. the rules on made-up scores: a tie on the shown value between two
     months goes to the sooner one (the raw does not break it), a country
     with no score in a month is chosen from the others, Level 3 is out,
     ranking ties break on raw then name, gems are the non-popular rest,
     and Bhutan (its US$100 a night visitor fee) is out however it scores;
  4. a window of three identical months, and a one-month window, give the
     single-month list exactly (picks.build_variant on picks.gather(m)),
     every edition and month: the window changes the choice of month and
     nothing else.

    /usr/bin/python3 scripts/test_digest_window.py [--wording-base <rev>] [--window-ref <rev>]

Checks 1 to 4 are the window branch's (dec/digest-window): the window was
carried onto the Dec 2026 redesign (dec/newsletter-polish) in Nov 2026 and
its selection with it, untouched; since main's 1a1d75b was merged in, 2 and
3 also hold its visitor-fee rule (item D), which build_variant applies to
the window's best month as to a single month.

--wording-base <rev> (digest_snapshot.REDESIGN, 8243f64: the redesign the
window was ported onto, cut from 8587315 and merged up to cf43953, 140a733
and 643835f on 2026-11-12, then main up to 1a1d75b on 2026-11-25 with the
site reviews' scoring and wording, up to 39aca9b on 2026-11-26, round 10's
site-only changes, and up to 8243f64 on 2026-12-04, rounds 11-24, whose
guide photos batch 1 gives Turkey's cover a pinned file) is the proof that
the window is the only change to it: git archive <rev> into a temp dir and
  a. hold picks.build_variant(picks.gather(m)) and picks.build(month=m) to
     <rev>'s, payload for payload (JSON), all ten editions x 12 months: the
     single-month build is as it was;
  b. render this tree with a ONE-month window [m] (digest_snapshot
     --window 1) and hold all ten editions x 12 months to <rev>'s render,
     byte for byte, once the window's own pieces are taken out of both,
     each found where it belongs: the hidden preheader's sentence (the
     window branch's wording), a "Best in Feb" chip after every card's and
     gem's badge (none in <rev>'s), the footer's clause (", each pick in
     the month shown" for <rev>'s " planning {Month} travel"), the big
     button's link (?vmf=1 for ?vmn=N), USD's budget line after "On a
     budget?" (one full-name month button for <rev>'s sentence link), and
     on a gem row that names another government the non-breaking space
     after its last dot (none in the frozen months). The subject, the
     intro, every card, the grade key, the quote, the credits and every
     other byte are equal. (Until the port, --wording-base held the window
     branch to 0b3cab3, the old layout, through digest_snapshot's strip
     machinery; the redesign removed that machinery.)

--window-ref <rev> (digest_snapshot.WINDOW_REF, 59f69b7: the window branch
on the old layout, run with digest_snapshot.GRAFTS, main's scoring changes
since: review #21's Affordability and item D's visitor-fee rule, in the
window's loop too) holds what the owner decided on that branch to this
tree, all ten editions x 12 window starts: the window payloads equal field
for field (but for digest_snapshot.ADDED_FIELDS and CHANGED_FIELDS, the
redesign's, the one changed field, "activities", held to its rule: the
window branch's first two highlights less any the guide marks as inside an
avoid-all zone, the next unmarked moved up), the subjects and hidden
preheaders byte for byte, each card's chip month, the big button's link and
USD's budget buttons (the exact markup) the same.
"""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import digest_snapshot as ds  # noqa: E402
import digest_check as dc  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c


def _strip_window(s):
    """A pick or gem as the single-month build has it (no month, no year)."""
    return {k: v for k, v in s.items() if k not in ("month", "year")}


def _payload_in_child(root):
    """build_variant(gather(m), v) for every edition and month of the tree
    at `root`, as JSON, in a fresh interpreter (module isolation)."""
    code = ("import json, sys; sys.path.insert(0, %r); import digest_snapshot as ds\n"
            "picks, nl, dv = ds.install(%r)\n"
            "out = {}\n"
            "for m in range(1, 13):\n"
            "    sh = picks.gather(m)\n"
            "    out[m] = {c: picks.build_variant(sh, dv.VARIANTS[c]) for c in dv.PICKER_ORDER}\n"
            "    out[m]['_shared_keys'] = sorted(sh)\n"
            "    out[m]['_build'] = picks.build(month=m)\n"
            "print(json.dumps(out, sort_keys=True, default=sorted))\n" % (HERE, root))
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=55)
    if p.returncode != 0:
        raise RuntimeError(p.stdout[-2000:] + p.stderr[-3000:])
    return json.loads(p.stdout.strip().splitlines()[-1])


def _snapshot_in_child(root, window=None, data=False):
    """A tree's renders, all ten editions x 12 months, from a fresh
    interpreter ({code: {"1": [subject, body]}}); data=True: the payloads
    they were rendered from instead."""
    out, dout = tempfile.mktemp(suffix=".json"), tempfile.mktemp(suffix=".json")
    p = subprocess.run([sys.executable, os.path.join(HERE, "digest_snapshot.py"), "--root", root,
                        "--out", out, "--variants", "all", "--data-out", dout]
                       + (["--window", str(window)] if window else []),
                       capture_output=True, text=True, timeout=55)
    if p.returncode != 0:
        raise RuntimeError(p.stdout + p.stderr)
    with open(dout if data else out, encoding="utf-8") as f:
        snap = json.load(f)
    os.unlink(out)
    os.unlink(dout)
    return snap


# The window's own pieces in a one-month render, each with what stands in
# its place in the redesign's (or nothing): wording_base_proof takes each
# out of both texts, where it belongs, and the rest must be equal.
_MON3 = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec"
PIECES = (
    ("pre", re.compile(r'(?<=;opacity:0;overflow:hidden">)Plan ahead: [^<&]*(?=&#847;)')),
    ("chip", re.compile(r" <span style='display:inline-block;padding:1px 7px;border:1px solid #0a7d28;"
                        r"border-radius:999px;[^']*'>Best&nbsp;in&nbsp;(?:%s)</span>" % _MON3)),
    ("foot", re.compile(r"(?: planning [A-Z][a-z]+ travel|, each pick in the month shown)"
                        r"(?=; set your home country on the site to )")),
    ("cta", re.compile(r'(?<=<a href="https://wandergrade\.com/)\?(?:vmn=\d{1,2}|vmf=1)(?=(?:&vo=[A-Z]{2})?" '
                       r'style="display:inline-block;background:#0a7d28;color:#fff;text-decoration:none;'
                       r'font-weight:700;font-size:15px)')),
    ("budget", re.compile(r"(?<=<b>On a budget\?</b> )(?:"
                          r'<a href="https://wandergrade\.com/cheapest/[a-z]+" style="[^"]*"><span><span style="[^"]*">'
                          r"The cheapest countries to visit in [A-Z][a-z]+&nbsp;→</span></span></a></div>"
                          r"|Cheapest countries in</div><div style='font-size:15px;line-height:20px;margin:0'>"
                          r"<a href='https://wandergrade\.com/cheapest/[a-z]+' style='[^']*'><span><span "
                          r"style='color:#0a7d28'>[A-Z][a-z]+</span></span></a></div>)")),
    ("glue", re.compile(r"(?<=&nbsp;&middot;)&nbsp;")),
)


# What goes in a piece's place: a marker where both renders have one
# (the redesign's own preheader, footer clause, link and budget line), and
# for the window's additions what the redesign has there (nothing for a
# chip, an ordinary space for the gem row's held last dot).
_IN_PLACE = {"chip": "", "glue": " "}


def without_pieces(text):
    """`text` with each of PIECES taken out (_IN_PLACE, or a marker, in its
    place), and {piece: [what was taken out, ...]}."""
    found = {}
    for name, rx in PIECES:
        found[name] = rx.findall(text)
        text = rx.sub(_IN_PLACE.get(name, "\0%s\0" % name), text)
    return text, found


def wording_base_proof(rev, results):
    print("5. this tree against %s, the redesign (--wording-base)" % rev)
    tmp = tempfile.mkdtemp(prefix="digest-wording-")
    try:
        ds.extract_code(ROOT, rev, tmp)
        mine, base = _payload_in_child(ROOT), _payload_in_child(tmp)
        results.append(ok(mine == base and len(mine) == 12 and all(len(mine[m]) == 12 for m in mine),
                          "picks.gather(m) with build_variant on it, and picks.build(month=m): every edition's "
                          "payload, all 12 months, equals %s's (no window keys, the same picks, gems and fields)" % rev))
        new, old = _snapshot_in_child(ROOT, window=1), _snapshot_in_child(tmp)
        new_data = _snapshot_in_child(ROOT, window=1, data=True)
        months = ("january february march april may june july august september october november "
                  "december").split()
        bad, placed, raw_same, n = [], [], 0, 0
        for c in old:
            for m in old[c]:
                n += 1
                (ns, nb), (os_, ob) = new[c][m], old[c][m]
                d = new_data[c][m]
                cards = d["picks"] + d["gems"]
                raw_same += nb == ob
                nb2, nf = without_pieces(nb)
                ob2, of = without_pieces(ob)
                slug = months[int(m) - 1]
                usd = c == "USD"
                flowing = sum(1 for s in d["gems"] if s.get("advBy") and s["advBy"] != ADV_MAIN[c])
                # Each piece where it belongs, and this tree's the window's:
                # the chip names the one month on every card and gem, the
                # footer and the button are the window branch's, the budget
                # line one button with the month's full name.
                if not (len(nf["pre"]) == len(of["pre"]) == 1
                        and nf["chip"] and len(nf["chip"]) == len(cards) and not of["chip"]
                        and all(x.endswith(">Best&nbsp;in&nbsp;%s</span>" % slug[:3].capitalize()) for x in nf["chip"])
                        and nf["foot"] == [", each pick in the month shown"]
                        and of["foot"] == [" planning %s travel" % slug.capitalize()]
                        and nf["cta"] == ["?vmf=1"] and of["cta"] == ["?vmn=%s" % m]
                        and len(nf["budget"]) == len(of["budget"]) == (1 if usd else 0)
                        and (not usd or (nf["budget"][0].count("<a href=") == 1
                                         and "/cheapest/%s'" % slug in nf["budget"][0]
                                         and nf["budget"][0].endswith(">%s</span></span></a></div>" % slug.capitalize())))
                        and len(nf["glue"]) == flowing and not of["glue"]):
                    placed.append((c, m, {k: len(v) for k, v in nf.items()}, {k: len(v) for k, v in of.items()}))
                if ns != os_ or nb2 != ob2:
                    bad.append((c, m))
        results.append(ok(n == 120 and not placed,
                          "each window piece is where it belongs in both renders, all %d: one preheader sentence "
                          "each, a chip naming the month on every card and gem (none in %s's), the footer's clause "
                          "', each pick in the month shown' (%s's ' planning {Month} travel'), the big button on "
                          "?vmf=1 (%s's ?vmn=N), USD's budget line one button with the month's full name (%s's "
                          "sentence link)%s" % (n, rev, rev, rev, rev, "" if not placed else " -> %r" % placed[:2])))
        # A control: the comparison notices a change outside the pieces (a
        # word of the grade key, a guide link's month, the intro's count, a
        # second chip), so equal means equal.
        nb = new["USD"]["2"][1]
        ob2 = without_pieces(old["USD"]["2"][1])[0]
        spoiled = [nb.replace("Reading the grades:", "Reading grades:", 1),
                   re.sub(r"(tab=guide&gc=[A-Z]{2}&vmn=)2\b", r"\g<1>3", nb, 1),
                   nb.replace("<b>5 top picks", "<b>6 top picks", 1),
                   nb.replace("</div>\n        <div style=\"font-size:14px;line-height:22px",
                              " <span>Best&nbsp;in&nbsp;Feb</span></div>\n        <div style=\"font-size:14px;line-height:22px", 1)]
        noticed = [x != nb and without_pieces(x)[0] != ob2 for x in spoiled]
        results.append(ok(all(noticed) and without_pieces(nb)[0] == ob2,
                          "control: four spoiled copies of the USD Feb render (a word of the grade key, a guide "
                          "link's month, the intro's count, a stray chip-like label) each differ from %s's once the "
                          "pieces are out, where the render itself does not (%s)" % (rev, noticed)))
        results.append(ok(n == 120 and not bad and raw_same == 0,
                          "a one-month window [m] renders %s's issue byte for byte for all ten editions x 12 months "
                          "once those pieces are taken out of both (the subject, the intro, every card, the grade "
                          "key, the quote, the credits and every other byte equal; all %d differ before)%s"
                          % (rev, n, "" if not bad else " -> %r" % bad[:4])))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def window_ref_proof(rev, results):
    print("6. this tree against %s, the window branch (--window-ref)" % rev)
    tmp = tempfile.mkdtemp(prefix="digest-window-ref-")
    try:
        ds.extract_code(ROOT, rev, tmp)
        new, new_data = _snapshot_in_child(ROOT), _snapshot_in_child(ROOT, data=True)
        old, old_data = _snapshot_in_child(tmp), _snapshot_in_child(tmp, data=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # Set aside: the redesign's added fields (ADDED_FIELDS) and the one it
    # changes on purpose (CHANGED_FIELDS: "activities", the top card's
    # highlights, less any the guide marks as inside an avoid-all zone),
    # each held to its rule below. Nothing else is.
    # The window branch's payload has no added field, so only the changed
    # one is set aside on its side.
    aside = ds.ADDED_FIELDS + ds.CHANGED_FIELDS
    drop = lambda d, ks: dict(d, picks=[{k: v for k, v in s.items() if k not in ks} for s in d["picks"]],
                              gems=[{k: v for k, v in s.items() if k not in ks} for s in d["gems"]])
    with open(os.path.join(ROOT, "public", "activities.json"), encoding="utf-8") as f:
        acts_now = json.load(f)
    marked = dc.avoid_marked(os.path.join(ROOT, "public"))
    label = lambda a: (a if isinstance(a, str) else a.get("t") if isinstance(a, dict) else "") or ""
    first = lambda body: body.split("\n", 1)[0]
    chips = lambda body: re.findall(r">Best&nbsp;in&nbsp;(%s)</span>" % _MON3, body)
    cta = lambda body: re.findall(r'<a href="(https://wandergrade\.com/\?[^"]*)" style="display:inline-block;background', body)
    budget = lambda body: re.findall(r"<a href='https://wandergrade\.com/cheapest/[^']*' style='[^']*'>.*?</a>", body)
    pay, words, acts_off, moved, n, n_btn, n_acts = [], [], [], [], 0, 0, 0
    for c in old:
        for m in old[c]:
            n += 1
            (ns, nb), (os_, ob) = new[c][m], old[c][m]
            if (drop(new_data[c][m], aside) != drop(old_data[c][m], ds.CHANGED_FIELDS)
                    or "window" not in old_data[c][m]
                    or any(k in s for s in old_data[c][m]["picks"] + old_data[c][m]["gems"] for k in ds.ADDED_FIELDS)):
                pay.append((c, m))
            # "activities": the window branch's are each country's first two
            # highlights, this tree's the first two unmarked; they differ
            # exactly where the window branch's had a marked one.
            for sn, so in zip(new_data[c][m]["picks"] + new_data[c][m]["gems"],
                              old_data[c][m]["picks"] + old_data[c][m]["gems"]):
                n_acts += 1
                mk = marked.get(sn["iso"], frozenset())
                full = (acts_now.get(sn["iso"]) or {}).get("activities") or []
                free = [a for a in full if label(a) not in mk]
                if (so["activities"] != full[:2] or sn["activities"] != free[:2]
                        or (sn["activities"] != so["activities"]) != any(label(a) in mk for a in so["activities"])):
                    acts_off.append((c, m, sn["iso"]))
                elif sn["activities"] != so["activities"]:
                    moved.append((c, m, sn["iso"]))
            n_btn += len(budget(nb))
            if (ns != os_ or first(nb) != first(ob) or chips(nb) != chips(ob) or len(chips(nb)) != 8
                    or cta(nb) != cta(ob) or budget(nb) != budget(ob)
                    or ("each pick in the month shown;" in nb) != ("each pick in the month shown;" in ob)):
                words.append((c, m))
    results.append(ok(n == 120 and not pay,
                      "the window payloads equal %s's for all ten editions x 12 window starts, field for field but "
                      "for %s (the same window, years, picks, gems, each card's month and scores)%s"
                      % (rev, ", ".join(aside), "" if not pay else " -> %r" % pay[:3])))
    results.append(ok(n == 120 and n_acts > 0 and not acts_off,
                      "activities, in all %d picks and gems: %s's are each country's first two highlights, this "
                      "tree's the first two its guide does not mark as inside an avoid-all zone (the redesign's "
                      "140a733), and the two differ exactly where %s's had a marked one (%d: %s)%s"
                      % (n_acts, rev, rev, len(moved), ", ".join(sorted(set("%s %s" % (c, i) for c, _m, i in moved)))
                         or "none", "" if not acts_off else " -> %r" % acts_off[:3])))
    results.append(ok(n == 120 and not words and n_btn == 36,
                      "and so do the subjects and hidden preheaders (byte for byte), each card's and gem's chip "
                      "month, the big button's link (?vmf=1), the footer's 'each pick in the month shown' and "
                      "USD's %d budget buttons (the exact markup: full names, GREEN outline, two-span labels), "
                      "all 120 renders%s" % (n_btn, "" if not words else " -> %r" % words[:3])))


def main():
    results = []
    picks, newsletter, dv = ds.install(ROOT)
    from fxtracker import home_picks
    from fxtracker.render_cheapest import year_for
    V = dv.VARIANTS

    print("1. the window")
    sh = picks.gather_window()
    w12, w2 = picks.gather_window(12), picks.gather_window(2)
    results.append(ok(picks.WINDOW == 3 and sh["window"] == [11, 12, 1] and sh["window_years"] == [2026, 2026, 2027]
                      and sh["month"] == 11 and sh["year"] == 2026,
                      "default on 2026-10-03: next month and the two after, [11, 12, 1], years 2026, 2026, 2027 "
                      "(%s %s)" % (sh["window"], sh["window_years"])))
    results.append(ok(w12["window"] == [12, 1, 2] and w12["window_years"] == [2026, 2027, 2027]
                      and w2["window"] == [2, 3, 4] and w2["window_years"] == [2027] * 3
                      and picks.gather_window(10, 1)["window"] == [10]
                      and picks.gather_window(10)["window_years"] == [2026, 2026, 2026],
                      "an explicit start N: N..N+2 across the Dec->Jan wrap, the first month's year by "
                      "render_cheapest.year_for and the next one from January"))
    results.append(ok(all(year_for(m, ds.TODAY) == picks.gather_window(m)["window_years"][0] for m in range(1, 13)),
                      "every start's year is render_cheapest.year_for's (the /cheapest page's)"))
    legacy = picks.gather(5)
    b5 = picks.build(month=5)
    results.append(ok("window" not in legacy and "window_years" not in legacy and "window" not in b5
                      and not any("month" in s or "year" in s for s in b5["picks"] + b5["gems"]),
                      "gather(m) and build(month=m) carry no window: the single-month payload as it was"))
    bad_n = []
    for n in (0, 13, -1):
        try:
            picks.gather_window(1, n)
            bad_n.append(n)
        except ValueError:
            pass
    results.append(ok(not bad_n, "a window of 0 or 13 months is refused (ValueError)"))

    print("2. the selection, ten editions x 12 window starts")
    wrong, n_checked, n_moved, n_ties = [], 0, 0, 0
    for m in range(1, 13):
        shared = picks.gather_window(m)
        win = shared["window"]
        for c, v in V.items():
            d = picks.build_variant(shared, v)
            fav = picks._fav_for(shared, v.code)
            strength = {r["code"]: r["strength_pct"] for r in fav["rows"]}
            adv = picks._adv_for(shared, v.adv_source)
            anchor = picks._price_level(v.home_iso, shared["ppp"], shared["rate_by_code"], shared["fit"]) or 1
            fares = picks.fares_for(shared, v.home_iso)
            eligible = []
            fee = picks.fee_isos(origin=v.home_iso)
            for iso in picks.CUR_BY_ISO:
                if (v.exclude_home and iso == v.home_iso) or iso in fee:
                    continue
                by = {}
                for wm in win:
                    s = picks._score(iso, wm, shared["ppp"], shared["climate"], shared["rate_by_code"], strength,
                                     adv, shared["fit"], fares, anchor, home_iso=v.home_iso, home_cur=v.code)
                    if s:
                        by[wm] = s
                b = home_picks.best_of_window(by, win)
                if b and b["s"]["advLvl"] not in (3, 4):
                    eligible.append((b, by))
            eligible.sort(key=lambda bb: (-bb[0]["s"]["value"], -bb[0]["s"]["raw"], bb[0]["s"]["name"]))
            pop = [bb for bb in eligible if bb[0]["s"]["iso"] in shared["popular"]][:5]
            rest = [bb for bb in eligible if bb[0]["s"]["iso"] not in shared["popular"]][:3]
            for got, want in ((d["picks"], pop), (d["gems"], rest)):
                if [s["iso"] for s in got] != [bb[0]["s"]["iso"] for bb in want]:
                    wrong.append((m, c, "order", [s["iso"] for s in got], [bb[0]["s"]["iso"] for bb in want]))
                    continue
                for s, (b, by) in zip(got, want):
                    n_checked += 1
                    n_moved += s["month"] != win[0]
                    n_ties += sum(1 for wm in win if wm != b["month"] and wm in by
                                  and by[wm]["value"] == b["s"]["value"])
                    core = {k: s[k] for k in b["s"]}
                    if (s["month"] != b["month"] or core != b["s"]
                            or s["year"] != shared["window_years"][win.index(b["month"])]):
                        wrong.append((m, c, s["iso"], s["month"], b["month"]))
            if d["window"] != win or d["window_years"] != shared["window_years"] or d["month"] != win[0]:
                wrong.append((m, c, "payload window", d.get("window")))
    results.append(ok(not wrong and n_checked > 900,
                      "every pick and gem (%d) is best_of_window's month with that month's _score exactly, and the "
                      "lists are the eligible countries (no Level 3 or 4, no US-dollar visitor fee for the "
                      "edition's home) by value, raw, name split by picks._popular_set (%d not in "
                      "the window's first month; %d other months tie on the shown value and lose to the sooner)%s"
                      % (n_checked, n_moved, n_ties, "" if not wrong else " -> %r" % wrong[:3])))
    results.append(ok(n_moved > 0 and n_ties > 0,
                      "the frozen data exercises the rule: some picks take a later month, some months tie"))

    print("3. the rules on made-up scores")
    table = {
        # iso: {month: (value, raw, advLvl)}
        "TH": {11: (90, 90.2, 1), 12: (90, 90.4, 1), 1: (88, 88.0, 1)},    # tie 11/12: the sooner, raw 90.2
        "VN": {11: (85, 85.0, 1), 12: (91, 90.6, 1), 1: (91, 91.4, 1)},    # tie 12/1: 12, raw 90.6
        "MA": {11: (91, 90.5, 1), 12: (70, 70.0, 1), 1: (60, 60.0, 1)},    # 91, raw 90.5: after VN
        "PE": {1: (87, 87.0, 1)},                                          # scored in January only
        "EG": {11: (99, 99.0, 3), 12: (99, 99.0, 3), 1: (99, 99.0, 3)},    # Level 3: out
        "KH": {12: (80, 80.0, 2)},                                         # tie on value and raw:
        "JO": {11: (80, 80.0, 2)},                                         # the name (Cambodia < Jordan)
        "LK": {11: (95, 94.6, 1), 12: (96, 95.7, 1), 1: (96, 96.4, 1)},    # gem, December
        "BT": {11: (99, 99.0, 1), 12: (99, 99.0, 1), 1: (99, 99.0, 1)},    # visitor fee: out
        "LA": {11: (75, 75.0, 2), 1: (89, 88.6, 1)},                       # gem, January
    }
    names = {"TH": "Thailand", "VN": "Vietnam", "MA": "Morocco", "PE": "Peru", "EG": "Egypt", "KH": "Cambodia",
             "JO": "Jordan", "LK": "Sri Lanka", "BT": "Bhutan", "LA": "Laos"}

    def fake_score(iso, month, *a, **k):
        r = table.get(iso, {}).get(month)
        if not r:
            return None
        return {"iso": iso, "name": names[iso], "value": r[0], "raw": r[1], "advLvl": r[2], "afford": 50,
                "safe": 70, "wx": 50, "fly": None, "pl": 1.0, "fare": None, "fareEst": False,
                "fly_basis": None, "fx": None, "fx_nominal": None}
    shared = picks.gather_window(11)
    shared["popular"] = {"TH", "VN", "MA", "PE", "EG", "KH", "JO"}
    shared["acts"] = {}
    saved = picks._score
    picks._score = fake_score
    try:
        d = picks.build_variant(shared, V["USD"])
        d1 = picks.build_variant(dict(shared, window=[11, 11, 11], window_years=[2026] * 3), V["USD"])
    finally:
        picks._score = saved
    got = [(s["iso"], s["month"], s["value"], s["raw"]) for s in d["picks"]]
    results.append(ok(got == [("VN", 12, 91, 90.6), ("MA", 11, 91, 90.5), ("TH", 11, 90, 90.2), ("PE", 1, 87, 87.0),
                              ("KH", 12, 80, 80.0)],
                      "picks: a shown tie between months goes to the sooner (TH Nov over Dec's higher raw, VN Dec "
                      "over Jan), raw breaks a value tie (VN 90.6 over MA 90.5), PE takes its one scored month, "
                      "Level 3 Egypt is out, a full tie goes by name (Cambodia before Jordan) -> %s" % got))
    results.append(ok([(s["iso"], s["month"], s["year"]) for s in d["gems"]] == [("LK", 12, 2026), ("LA", 1, 2027)],
                      "gems: the non-popular rest by the same rule, each with its month and year, and Bhutan, "
                      "the best score of all, out for its visitor fee (picks.fee_isos)"))
    results.append(ok([(s["iso"], s["month"]) for s in d1["picks"]] == [("MA", 11), ("TH", 11), ("VN", 11),
                                                                      ("JO", 11)],
                      "three identical months score each country in that month alone"))

    print("4. three identical months, and a one-month window, are the single-month list")
    diff = []
    for m in range(1, 13):
        single = picks.gather(m)
        trip = picks.gather_window(m, 1)
        trip3 = dict(trip, window=[m, m, m], window_years=trip["window_years"] * 3)
        for c, v in V.items():
            base = picks.build_variant(single, v)
            for label, sh_ in (("[m]", trip), ("[m,m,m]", trip3)):
                d = picks.build_variant(sh_, v)
                if ([_strip_window(s) for s in d["picks"]] != base["picks"]
                        or [_strip_window(s) for s in d["gems"]] != base["gems"]
                        or any(s["month"] != m for s in d["picks"] + d["gems"])
                        or {k: d[k] for k in base if k not in ("picks", "gems")}
                        != {k: base[k] for k in base if k not in ("picks", "gems")}):
                    diff.append((m, c, label))
    results.append(ok(not diff, "all ten editions x 12 months: a window [m] and a window [m, m, m] pick, grade "
                      "and order exactly what the single-month build does%s" % ("" if not diff else " -> %r" % diff[:3])))

    global ADV_MAIN
    ADV_MAIN = {c: picks.ADV_SRC_SHORT.get(v.adv_source, v.adv_source) for c, v in V.items()}
    if "--wording-base" in sys.argv:
        wording_base_proof(sys.argv[sys.argv.index("--wording-base") + 1], results)
    if "--window-ref" in sys.argv:
        window_ref_proof(sys.argv[sys.argv.index("--window-ref") + 1], results)

    print("\n%d/%d passed" % (sum(1 for r in results if r), len(results)))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
