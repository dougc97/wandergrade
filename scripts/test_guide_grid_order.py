"""The guide's two columns and the crawler block's hand-off, as far as
layout shift goes (index.html .guidegrid, styles.css, app.js renderGuide):

  - a phone lays the grid's blocks out as before — visa, safety, chart,
    month table, What's in season, fare column, rule, stays — the left
    and right column wrappers (.lcol: visa, safety; .gcol: What's in
    season, rule, stays) display:contents there; the fare column and the
    right one share a third (.gtail), a flex column below 900px that puts
    What's in season first (order), as the DOM has the fare column first
    (a screen reader reads the fares before What's in season, the one
    swap), the fare column unseen until What's in season is in, the rule's
    bottom margin and the insurance note's going (a block layout collapsed
    them into their neighbours);
  - from 900px each column stacks on its own: visa + safety (row 1), the
    chart (row 2), the fare column (row 3) and the folded month table
    (row 4, the grid's one flexible row) on the left; the stays, then What's
    in season on the right from the top (rows 1-4); the month table,
    opened, fits the left column as it fits a phone;
  - so until anything follows the grid (all of it has arrived), styles.css
    keeps every block but the visa line unseen in its place, and the grid is
    followed by an element in index.html, or the rule would never let go;
  - nothing in styles.css or app.js un-hides them before that;
  - from 900px the fare column (over the month table) holds its FX line
    at 86px and draws it at 86px too, drops a block that never came once it
    settles, and the advisory is held at its own per-level heights, not the
    rows';
  - the stand-ins the server writes (fxtracker/guide_sizers.py) land inside
    their own blocks, in the columns they stand in for, on a rendered guide;
  - the server holds the fares strip for England, Scotland and Wales, which
    draw the UK's (server._fare_strip_hint);
  - the card: the photos, "Things to do in X" with the trip and AI buttons
    (.actwrap: the block, then the buttons), the jump buttons (When to go,
    Where to stay), the grid, a rule, the crawler block last; from 900px the
    buttons sit at the right end of the "Things to do in X" heading line
    (.actwrap a grid: the heading, the two buttons, the AI panel under that
    line, then the rest of the block, .actbody), below it they follow the
    list;
  - renderGuide's hand-off of #ssrGuide, run under jsc as written: its
    height is pinned and it leaves scroll anchoring before its words go,
    then set so the span under the rule over it (to the card's foot) is what
    it was with its words in, so the margins they lent through its edges
    stay in it; the activities, held by their own stand-in at the top, are
    no longer its neighbour and change nothing in it; releaseSsrRoom gets it
    two frames after the activities settle, once;
  - releaseSsrRoom (run under jsc) moves nothing on the reader's screen
    and never their place: the room's parts off screen go at once (the part
    above with a scroll of that much, measured), the part on screen stays
    blank until it has left the screen (an IntersectionObserver), then goes
    the same way; the newsletter box stays below the screen, its shadow too.

    /usr/bin/python3 scripts/test_guide_grid_order.py
"""
import json, os, re, subprocess
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
APP = open(os.path.join(ROOT, "public", "app.js"), encoding="utf-8").read()
HTML = open(os.path.join(ROOT, "public", "index.html"), encoding="utf-8").read()
CSS = open(os.path.join(ROOT, "public", "styles.css"), encoding="utf-8").read()
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Tree(HTMLParser):
    """Elements as [tag, attrs, children]; text kept only where it is a {{TOKEN}}."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = ["#root", {}, []]
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        el = [tag, dict(attrs), []]
        self.stack[-1][2].append(el)
        if tag not in VOID:
            self.stack.append(el)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        for t in re.findall(r"\{\{[A-Z_]+\}\}", data):
            self.stack[-1][2].append(["#token", {"name": t}, []])


def find(el, pred, parent=None):
    if pred(el):
        return el, parent
    for c in el[2]:
        r = find(c, pred, el)
        if r:
            return r
    return None


def label(el):
    if el[0] == "#token":
        return el[1]["name"]
    a = el[1]
    return "#" + a["id"] if a.get("id") else el[0] + "." + (a.get("class") or "").split(" ")[0]


def gcls(el):
    return (el[1].get("class") or "").split()


WRAPS = ("lcol", "gcol", "gtail")


def flat(children):
    """The blocks in DOM order (a screen reader's) through the column wrappers."""
    out = []
    for c in children:
        if c[0] == "div" and set(WRAPS) & set(gcls(c)):
            out += flat(c[2])
        else:
            out.append(c)
    return out


def phone(children):
    """The blocks as a phone lays them out: .lcol and .gcol are display:contents there, and .gtail a flex
    column in which What's in season has order -1 (styles.css; the rest keep order 0, so DOM order)."""
    out = []
    for c in children:
        if c[0] == "div" and "gtail" in gcls(c):
            kids = flat(c[2])
            out += sorted(kids, key=lambda k: -1 if k[1].get("id") == "guideSeason" else 0)
        elif c[0] == "div" and set(WRAPS) & set(gcls(c)):
            out += phone(c[2])
        else:
            out.append(c)
    return out


PHONE = ["#guideVisa", "#guideSafety", "#bestDetail", "{{GUIDE_MONTHS}}", "#guideSeason",
         "div.farecol", "hr.softrule", "div.staycol"]
# The DOM's (a screen reader's): the fare column before What's in season, so it
# can sit in the left column from 900px while What's in season and the stays
# share the right one's wrapper.
DOM = ["#guideVisa", "#guideSafety", "#bestDetail", "{{GUIDE_MONTHS}}", "div.farecol", "#guideSeason",
       "hr.softrule", "div.staycol"]
t = Tree()
t.feed(HTML)
hit = find(t.root, lambda e: e[0] == "div" and (e[1].get("class") or "").split(" ")[0] == "guidegrid")
grid, card = hit if hit else (None, None)
# {{GUIDE_VISA_ALT}}: the visa line's stand-ins for other passports, a <template>
# and a script (guide_sizers.visa_passports); {{FM_PICK}}: a script that sets
# the fares strip's room for the reader's From (server.py _FM_PICK) — nothing
# that lays out, so no block of the grid; each sits right beside what it acts on.
INERT_TOKENS = ("{{GUIDE_VISA_ALT}}", "{{FM_PICK}}")
raw = [label(c) for c in flat(grid[2])] if grid else []
order = [x for x in raw if x not in INERT_TOKENS]
results.append(ok(order == DOM, "the grid's blocks in DOM (reading) order: %s" % order))
porder0 = [label(c) for c in phone(grid[2]) if label(c) not in INERT_TOKENS] if grid else []
results.append(ok(porder0 == PHONE, "a phone lays them out in its old order (.gtail's order): %s" % porder0))
results.append(ok(all(x in raw for x in INERT_TOKENS)
                  and raw.index("{{GUIDE_VISA_ALT}}") == raw.index("#guideVisa") + 1
                  and raw.index("{{FM_PICK}}") + 1 == raw.index("div.farecol"),
                  "the visa line's other stand-ins follow it, the strip's script comes right before the fare column: %s" % raw))


def tops(kids):
    return [(label(c), tops(c[2]) if set(WRAPS) & set(gcls(c)) else None) for c in kids
            if label(c) not in INERT_TOKENS]


top = tops(grid[2]) if grid else []
results.append(ok(top == [("div.lcol", [("#guideVisa", None), ("#guideSafety", None)]), ("#bestDetail", None),
                          ("{{GUIDE_MONTHS}}", None),
                          ("div.gtail", [("div.farecol", None),
                                         ("div.gcol", [("#guideSeason", None), ("hr.softrule", None), ("div.staycol", None)])])],
                  "the wrappers: visa + safety (.lcol), then after the chart and month table the fare column and the "
                  "right column (What's in season, rule, stays: .gcol) in one (.gtail): %s" % top))
inwrap = {label(c): [label(k) for k in c[2]] for c in (grid[2] if grid else []) if set(WRAPS) & set(gcls(c))}
results.append(ok("{{GUIDE_VISA_ALT}}" in inwrap.get("div.lcol", []) and "{{FM_PICK}}" in inwrap.get("div.gtail", []),
                  "the visa stand-ins sit in the left wrapper with the visa line, the strip's script in .gtail with the fares"))
after = []
if card:
    i = next(k for k, c in enumerate(card[2]) if c is grid)
    after = [label(c) for c in card[2][i + 1:] if c[0] != "#token"]
results.append(ok(len(after) > 0 and after[0] == "hr.softrule" and after[-1] == "#ssrGuide",
                  "an element follows the grid in its card (what lets styles.css show it), the crawler block last: %s" % after))
# The card: "Things to do in X" right under the photos (Doug, 2026-11-27: a
# reader first decides whether they want to go) with the trip and AI buttons
# (.actwrap: the block, then the buttons, so a phone reads the list first),
# then the jump buttons, the two columns, and the crawler block last. The jump
# buttons no longer offer "What to do": it is right above them.
cardkids = [label(c) for c in card[2] if c[0] != "#token"] if card else []
results.append(ok(cardkids == ["div.charthead", "#guideHero", "div.actwrap", "nav.guidejump", "div.guidegrid",
                               "hr.softrule", "#ssrGuide"],
                  "the card: photos, things to do + buttons, jump buttons, the grid, ..., the crawler block last: %s" % cardkids))
aw = find(card, lambda e: e[0] == "div" and "actwrap" in gcls(e)) if card else None
awkids = [label(c) for c in aw[0][2]] if aw else []
results.append(ok(awkids == ["#actDetail", "{{ACTS_VISITED}}", "#guideAI"]
                  and [label(c) for c in find(aw[0], lambda e: e[1].get("id") == "actDetail")[0][2]] == ["{{GUIDE_ACTS}}"]
                  and [label(c) for c in find(aw[0], lambda e: e[1].get("id") == "guideAI")[0][2]] == ["{{GUIDE_AI}}"],
                  "the things to do (and the token of its visited-tag script), then the trip and AI buttons, each "
                  "with its stand-in's token: %s" % awkids))
results.append(ok(grid is not None and not find(grid, lambda e: e[1].get("id") == "guideAI"),
                  "the AI block left the grid"))
navel = find(card, lambda e: e[0] == "nav") if card else None
gos = [k[1].get("data-go") for k in navel[0][2]] if navel else []
results.append(ok(gos == ["bestDetail", "guideStay"],
                  "the jump buttons: When to go and Where to stay only (%s)" % gos))

# styles.css: below 900px .lcol and .gcol are no box at all and .gtail is a
# flex column that reads What's in season, the fare column, the rule, the
# stays (What's in season first by order: the DOM has the fare column first).
# Its items keep their margins inside them, where a block layout collapsed
# two into their neighbours: the rule's 14px into the stays' 20 under it, and
# the insurance note's 12 into the 18 of the rule under the grid. From 900px
# each column wrapper is a flex column and .gtail no box: visa + safety in
# row 1 on the left, the chart in row 2, the fare column in row 3, the folded
# month table in row 4 (the flexible one); the stays and What's in season in
# rows 1-4 on the right — so each side stacks on its own.
outside = re.sub(r"@media[^{]*\{(?:[^{}]|\{[^{}]*\})*\}", "", CSS)
results.append(ok(re.search(r"^\.lcol, \.gcol \{ display: contents; \}$", outside, re.M)
                  and not re.search(r"\.[lg]col[^{]*\{[^}]*display: (?!contents)", outside)
                  and not re.search(r"\.gtail[^{}]*\{", re.sub(r"/\*.*?\*/", "", outside, flags=re.S)),
                  "below 900px .lcol and .gcol are display:contents (outside every media query), and nothing else sets "
                  "their display; .gtail is set inside the two media queries only"))
# To 899.98px, not 899: a zoomed window can be 899.5px wide, and with neither
# block applying .gtail drew the fares above What's in season.
m899 = [b for b in re.findall(r"@media \(max-width: 899\.98px\) \{\n((?:  [^\n]*\n)+)\}", CSS) if ".gtail" in b]
pblk = m899[0] if len(m899) == 1 else ""
results.append(ok(pblk.splitlines() == [
                      "  .gtail { display: flex; flex-direction: column; }",
                      "  .gtail #guideSeason { order: -1; }",
                      "  .gtail:not(:has(#guideSeason + hr)) > .farecol { visibility: hidden; }",
                      "  .gtail hr { margin-bottom: 0; }",
                      "  .gtail #guideInsurance .affnote { margin-bottom: 0; }"]
                  and CSS.count(".gtail #guideSeason") == 1 and len(re.findall(r"order:\s*-1", pblk)) == 1,
                  "to 899.98px .gtail is a flex column, What's in season first in it (the fare column unseen until "
                  "it has arrived whole, the rule after it: a frame painted mid-block), the rule's and the insurance "
                  "note's bottom margins kept out "
                  "(what the block layout collapsed): %r" % pblk))
m900 = [b for b in re.findall(r"@media \(min-width: 900px\) \{(.*?)\n\}", CSS, re.S) if ".guidegrid" in b]
blk = m900[0] if m900 else ""
results.append(ok(re.search(r"\.guidegrid \{ display: grid; grid-template-columns: 1fr 1fr; "
                            r"grid-template-rows: auto auto auto 1fr;", blk)
                  and ".gcol { display: flex; flex-direction: column; grid-row: 1 / 5; grid-column: 2; }" in blk
                  and ".lcol { display: flex; flex-direction: column; grid-row: 1; grid-column: 1; }" in blk
                  and ".gtail { display: contents; }" in blk
                  and ".guidegrid > *, .gtail > * { min-width: 0; }" in blk,
                  "from 900px: a 2-column grid of rows auto auto auto 1fr, visa + safety a flex column in row 1 on "
                  "the left, the stays + What's in season one in rows 1-4 on the right (from the top), .gtail no "
                  "box, each grid item no wider than its column"))
results.append(ok("#bestDetail { grid-row: 2; grid-column: 1; }" in blk and "#guideAI" not in blk
                  and ".gtail > .farecol { grid-row: 3; grid-column: 1; }" in blk
                  and "#when-to-go { grid-row: 4; grid-column: 1; }" in blk
                  and not re.search(r"#guideAI\s*\{[^}]*grid-(?:row|column)", CSS)
                  and not re.search(r"#guide(?:Visa|Safety|Season|Fares|Fx)\s*\{[^}]*grid-(?:row|column)", CSS),
                  "from 900px: the chart row 2, the fare column row 3 (right under the chart) and the folded month "
                  "table row 4 (the flexible one) on the left; nothing places an AI block or What's in season on "
                  "the grid; visa and safety placed by their wrapper only (no shared first row)"))
results.append(ok(".gcol > .staycol { order: -1; }" in blk and ".gcol > hr { display: none; }" in blk
                  and "#guideSeason { order" not in blk
                  and not re.search(r"\.(?:farecol|staycol)[^{]*\{[^}]*order:", CSS.replace(".gcol > .staycol { order: -1; }", "")),
                  "from 900px the right column reads stays, then What's in season (placed by order: the DOM has What's "
                  "in season first), and the phone's rule over the stays goes"))
results.append(ok(re.findall(r"#when-to-go \{[^}]*\}", CSS) == ["#when-to-go { grid-row: 4; grid-column: 1; }"],
                  "the month table is no longer a full-width row under both columns"))
fit = re.search(r"@media \(max-width: 560px\), \(min-width: 900px\) \{\n((?:  [^\n]*\n)+)\}", CSS)
results.append(ok(fit is not None and ".whentogo .wtg2 { display: block;" in fit.group(1)
                  and ".whentogo th, .whentogo td { padding: 6px 5px; }" in fit.group(1),
                  "the opened month table stacks each cell's second unit from 900px as on a phone, so it fits the left "
                  "column as it fits 360px"))
results.append(ok(not re.search(r"\.staycol\s*\{[^}]*grid-(?:row|column)", CSS)
                  and len(re.findall(r"\.farecol\s*\{[^}]*grid-(?:row|column)", CSS)) == 1,
                  "the fare column is placed on the grid once (row 3, left), the stays by their wrapper"))
# A guide with no stays (data-nostay="1": the server's, and app.js's before an
# in-app guide paints) keeps the fare column on the right, under the stays +
# insurance box (the insurance line or nothing) and above What's in season,
# as before round 25: there the right column would be What's in season alone
# (Belarus 108px beside 881 at 1280). .gtail is the right column's box then,
# .gcol none. Marked only after it painted (the stays' file late, or drawn
# again), an in-app guide gets "late", which keeps the fare column there.
results.append(ok('#tab-guide[data-nostay="1"] .gtail { display: flex; flex-direction: column; grid-row: 1 / 5; '
                  'grid-column: 2; }' in blk
                  and '#tab-guide[data-nostay="1"] .gtail > .gcol { display: contents; }' in blk
                  and CSS.count('[data-nostay="1"]') == 3,
                  "from 900px a guide with no stays has the fare column in the right column, under any insurance "
                  "line (.gtail the column's box, .gcol none), keyed on the before-paint mark only"))
rs = re.search(r"^function renderGuideStay\(iso, refocus\) \{.*?^\}\n", APP, re.M | re.S)
rss = rs.group(0) if rs else ""
results.append(ok('gtab.setAttribute("data-nostay", redraw && gtab.getAttribute("data-nostay") !== "1" ? "late" : "1");' in rss
                  and 'if (gtab && !gtab.hasAttribute("data-nostay")) gtab.setAttribute("data-nostay", "late");' in rss
                  and APP.count('setAttribute("data-nostay"') == 2
                  and re.search(r"const redraw = host\.dataset\.for === iso;[^\n]*\n  holdSizer\(host, iso\);", rss),
                  "app.js marks an in-app guide with no stays \"1\" before it paints, \"late\" once the stays' file is in "
                  "or when the same guide is drawn again unmarked (redraw read before holdSizer sets data-for)"))
# An advisory held at its level's usual height (no stand-in: in-app, or the
# page's own served without one) can come in taller as Canada's notes land;
# from 900px the fare column under it then waits unseen (data-grow, set by
# renderGuideSafety while it fills on the stylesheet's hold), as it moved
# with the chart (Egypt at 1000, scrolled, the notes 1.8 s late: CLS 0.108,
# 0.059 with the column on the right).
sg = re.search(r"^function renderGuideSafety\(iso\) \{.*?^\}\n", APP, re.M | re.S)
sgs = sg.group(0) if sg else ""
results.append(ok('#tab-guide:not([data-nostay="1"]) .guidegrid:has(#guideSafety[data-grow].filling) .farecol '
                  '{ visibility: hidden; }' in blk
                  and "  holdSizer(host, iso);\n  if (host.style.minHeight) delete host.dataset.grow; else host.dataset.grow = \"1\";\n" in sgs
                  and 'host.classList.remove("filling"); host.style.minHeight = ""; host.dataset.drawn = iso; delete host.dataset.grow;' in sgs
                  and APP.count("dataset.grow") == 3,
                  "from 900px the fare column under an advisory filling on the stylesheet's hold waits unseen "
                  "(renderGuideSafety marks it data-grow after holdSizer and clears it as the block settles)"))
results.append(ok(".guidegrid:not(:has(+ *)) > :not(.lcol),\n"
                  "  .guidegrid:not(:has(+ *)) > .lcol > :not(#guideVisa) { visibility: hidden; }" in blk,
                  "from 900px, until anything follows the grid, every block but the visa line is unseen (.gtail and "
                  "all in it too: visibility is inherited through a display:contents box)"))
results.append(ok(CSS.count(".guidegrid:not(:has(+ *))") == 2,
                  "that rule (its two selectors) is in the 900px block only (below it the grid lays out in flow, the "
                  "fare column alone held back until What's in season, laid out before it, is in)"))

# The trip and AI buttons beside "Things to do in X" (.actwrap). From 900px a
# grid whose items are the two blocks' own children (#actDetail and #guideAI
# display: contents, their stand-ins' children the same): the heading line
# (the heading, then each button at most 30% of it, a long name wrapping
# inside it, so it is the heading that wraps, never the buttons onto a line of
# their own), the AI panel under that line when opened, then the rest of the
# block (.actbody: summary, chips, the list, the tours button) full width.
# Below 900px nothing: the block, then the buttons after the list.
aw900 = "".join(b for b in re.findall(r"@media \(min-width: 900px\) \{(.*?)\n\}", CSS, re.S) if ".actwrap" in b)
results.append(ok(re.search(r"\.actwrap \{ display: grid; grid-template-columns: minmax\(0, 1fr\) "
                            r"fit-content\(30%\) fit-content\(30%\);", aw900) is not None
                  and ".actwrap > :is(#actDetail, #guideAI) { display: contents; }" in aw900
                  and ".actwrap .besthead { grid-area: 1 / 1; }" in aw900
                  and ".actwrap .tripbtn { grid-area: 1 / 2; }" in aw900
                  and ".actwrap .aibtn { grid-area: 1 / 3; }" in aw900
                  and ".actwrap .aipanel { grid-area: 2 / 1 / 3 / -1; }" in aw900
                  and ".actwrap .actbody { grid-area: 3 / 1 / 4 / -1; }" in aw900,
                  "from 900px .actwrap is a grid: the heading and the two buttons on one line, the AI panel under "
                  "it, the rest of the block under that, full width"))
results.append(ok(not re.search(r"\.actwrap[^{]*\{[^}]*display", re.sub(r"/\*.*?\*/", "", outside, flags=re.S))
                  and "calc(50% - 6px)" not in CSS and "#guideAI { grid-row" not in CSS,
                  "below 900px .actwrap is a plain block (the buttons follow the list); the grid's AI cell and its "
                  "half-width buttons are gone"))

# The fare column sits over the month table in the left column from 900px,
# so what it holds sets the month table's top, and where that column is the
# longer the grid's foot: its FX line is held at the half-width column's 86px. (Once the column has settled a block
# that never came takes no room at every width: .guidefares[hidden],
# .guidefx[hidden], checked below.) Below 900px the 86px rules are absent
# (phones unchanged).
fare900 = re.findall(r"@media \(min-width: 900px\) \{\n((?:  [^\n]*\n)+)\}", CSS)
fblk = next((b for b in fare900 if "#guideFx" in b), "")
results.append(ok(".farecol.loading > #guideFx[hidden] { min-height: 86px; }" in fblk,
                  "from 900px: the FX line held at 86px"))
# Its heading takes one line or two in the column above ~1150px, by the
# country: drawn at 86px too, it lands in exactly the room held for it.
results.append(ok(".farecol > #guideFx:not([hidden]) { min-height: 86px; }" in fblk
                  and CSS.count("#guideFx:not([hidden])") == 1,
                  "from 900px the drawn FX line is 86px as held (a one-line heading no longer lifts the month table 18px)"))
results.append(ok(".farecol.loading > [hidden] { display: block; visibility: hidden; }" in outside
                  and ".farecol:not(.loading) > [hidden]" not in CSS,
                  "the loading hold still applies at every width, and no wider rule than .guidefares[hidden] / "
                  ".guidefx[hidden] hides a settled column's blocks"))
# The advisory's held heights from 900px are its own (in the half-width
# column it moves only the chart under it), not the old rows' (228 / 284px:
# the stays + insurance beside it), rising with the level as on a phone
# (1 < 2 < 4 < 3).
def held(sel, media):
    m = re.search(re.escape(media) + r" \{\n(?:  [^\n]*\n)*?  " + re.escape(sel) + r" \{ min-height: (\d+)px; \}", CSS)
    return int(m.group(1)) if m else None
SAFE = "#guideSafety:is(:empty, .filling)"
lv = lambda n: '#tab-guide[data-level="%d"] ' % n + SAFE
for media in ("@media (min-width: 900px)", "@media (min-width: 900px) and (max-width: 1149px)"):
    hs = [held(lv(1), media), held(SAFE, media), held(lv(4), media), held(lv(3), media)]
    results.append(ok(None not in hs and hs == sorted(hs) and hs[1] not in (228, 284),
                      "%s: the advisory held per level in the column, rising with it (L1, L2, L4, L3 = %s)" % (media, hs)))

# Nothing un-hides them early: no rule sets them visible again and app.js
# never sets an element's visibility.
results.append(ok(not re.search(r"visibility\s*:\s*visible", CSS) and "style.visibility" not in APP,
                  "nothing un-hides those blocks early (no visibility: visible in styles.css, no style.visibility in app.js)"))

# The served page: each block's stand-in inside its own block, in the column
# it stands in for, and the rendered grid in the phone's order. Rendered by
# server.py as it serves /guide/egypt (Egypt: the long advisory), from the
# data files only — Canada's notes stubbed, no fetch.
import sys
sys.path.insert(0, ROOT)
os.environ.pop("RENDER", None)
import server  # noqa: E402
server._warm_watchouts = lambda iso: None
server.flights.is_configured = lambda: False
_now = __import__("time").time()
server._adv_cache["us"] = (_now, {"source_name": "U.S. State Department", "items": [
    {"iso": "EG", "level": "2", "summary": "Exercise increased caution."}]})
server.watchouts.cached = lambda iso: {"iso": iso, "source": "Global Affairs Canada", "watchouts": [], "regional": []}
try:
    page = server._render_index("EG").decode("utf-8")
    page_aq = server._render_index("AQ").decode("utf-8")   # Antarctica: no stay spots (guide_sizers.stay)
except Exception as e:   # noqa: BLE001
    page = page_aq = ""
    print("  render failed:", e)
tg = lambda pg: next(iter(re.findall(r'<section class="tab" id="tab-guide"[^>]*>', pg)), "")
results.append(ok('data-nostay="1"' in tg(page_aq) and "data-nostay" not in tg(page),
                  "the server marks a guide with no stays data-nostay=\"1\" (Antarctica), not one with them (Egypt): %s"
                  % [tg(page_aq)[:120], tg(page)[:120]]))
pt = Tree()
pt.feed(page)
phit = find(pt.root, lambda e: e[0] == "div" and "guidegrid" in gcls(e))
pgrid = phit[0] if phit else None


# What lays nothing out — a <template> (its content is inert) or a <script>
# — is no block of the grid, wherever the server puts one.
INERT = ("template", "script")


def sizers_in(el):
    """The ids of the blocks holding a stand-in (.gsizer) directly."""
    out = []
    for c in el[2]:
        if c[0] in INERT:
            continue
        if c[0] == "div" and "gsizer" in gcls(c) and el[1].get("id"):
            out.append(el[1]["id"])
        out += sizers_in(c)
    return out


def col_of(el, side=None):
    """{block id: the column it is in from 900px} for every block under el: .lcol's the left, .gcol's
    the right, the fare column's the left when it is in neither (its own cell, row 3), the chart's
    and the month table's the left (rows 2 and 4)."""
    out = {}
    for c in el[2]:
        if c[0] in INERT:
            continue
        s = "right" if "gcol" in gcls(c) else "left" if "lcol" in gcls(c) or ("farecol" in gcls(c) and not side) else side
        if c[1].get("id"):
            out[c[1]["id"]] = s or ("left" if c[1]["id"] in ("bestDetail", "when-to-go") else None)
        out.update(col_of(c, s))
    return out


placed = {}
cols = col_of(pgrid) if pgrid else {}
for c in (pgrid[2] if pgrid else []):
    if c[0] in INERT:
        continue
    for i in sizers_in(c):
        placed.setdefault(i, cols.get(i))
dorder = [label(c) for c in flat(pgrid[2]) if c[0] not in INERT] if pgrid else []
porder = [label(c) for c in phone(pgrid[2]) if c[0] not in INERT] if pgrid else []
# index.html's tokens are a block (GUIDE_MONTHS: #when-to-go, when the guide
# has one) or nothing that lays out.
with_m = (lambda L: [x for x in L if not x.startswith("{{")], lambda L: [("#when-to-go" if x == "{{GUIDE_MONTHS}}" else x) for x in L])
results.append(ok(porder in (with_m[0](PHONE), with_m[1](PHONE)) and dorder in (with_m[0](DOM), with_m[1](DOM)),
                  "the rendered guide's grid: a phone's order and the DOM's as index.html's (%s; %s)" % (porder, dorder)))
results.append(ok(placed.get("guideVisa") == "left" and placed.get("guideSafety") == "left",
                  "the visa and safety stand-ins are in the left column's wrapper (%s, %s)"
                  % (placed.get("guideVisa"), placed.get("guideSafety"))))
results.append(ok(placed.get("bestDetail") == "left" and placed.get("guideSeason") == "right",
                  "the chart's stand-in is in its own cell on the left, What's in season's in the right column's wrapper "
                  "(%s, %s)" % (placed.get("bestDetail"), placed.get("guideSeason"))))
results.append(ok(placed.get("guideStay") == "right" and placed.get("guideInsurance") == "right",
                  "the stays and insurance stand-ins are in the right column's wrapper, in .staycol (%s, %s)"
                  % (placed.get("guideStay"), placed.get("guideInsurance"))))
results.append(ok(cols.get("guideFares") == "left" and cols.get("guideFx") == "left",
                  "the fares strip and the FX line are in the fare column, on the left from 900px (%s, %s)"
                  % (cols.get("guideFares"), cols.get("guideFx"))))
tail = next((c for c in (pgrid[2] if pgrid else []) if "gtail" in gcls(c)), None)
book = next((c for c in (tail[2] if tail else []) if "gcol" in gcls(c)), None)
results.append(ok(tail is not None and [label(k) for k in tail[2] if k[0] not in INERT] == ["div.farecol", "div.gcol"]
                  and book is not None and [label(k) for k in book[2] if k[0] not in INERT]
                  == ["#guideSeason", "hr.softrule", "div.staycol"]
                  and find(book, lambda e: e[1].get("id") == "guideStay") and find(tail, lambda e: e[1].get("id") == "guideFares"),
                  "the rendered .gtail holds the fare column, then the right column's wrapper: What's in season, the "
                  "rule and the stays, in that order"))
left = next((c for c in (pgrid[2] if pgrid else []) if "lcol" in gcls(c)), None)
results.append(ok(left is not None and [label(k) for k in left[2] if k[0] not in INERT] == ["#guideVisa", "#guideSafety"],
                  "the rendered left-column wrapper holds the visa line and the advisory, in that order"))
results.append(ok([w for c in (pgrid[2] if pgrid else []) for w in WRAPS if w in gcls(c)] == ["lcol", "gtail"]
                  and book is not None and sum(1 for c in tail[2] if "gcol" in gcls(c)) == 1,
                  "the rendered grid has the three wrappers, as index.html"))
results.append(ok(sorted(placed) == ["bestDetail", "guideInsurance", "guideSafety", "guideSeason", "guideStay", "guideVisa"],
                  "every grid block the server stands in for has its stand-in (%s)" % sorted(placed)))
paw = find(pt.root, lambda e: e[0] == "div" and "actwrap" in gcls(e))
results.append(ok(paw is not None and [label(c) for c in paw[0][2] if c[0] not in INERT] == ["#actDetail", "#guideAI"]
                  and [c[0] for c in paw[0][2]] == ["div", "script", "div"]
                  and sorted(sizers_in(paw[0])) == ["actDetail", "guideAI"],
                  "the rendered page: the things to do, then the trip and AI buttons, each with its stand-in (%s)"
                  % (sorted(sizers_in(paw[0])) if paw else None)))

# The fares strip's hold (data-fm, server._fare_strip_hint) finds the
# country's row as /api/flight-months does, by the code's first two letters:
# England, Scotland and Wales draw the UK's strip. Looked up whole they got no
# hold, and the strip landed late and took all under it down (on main, the
# rule over "What to do" 45px at 1280 and 1000 for England and Wales, 20 for
# Scotland); from 900px it sits over the month table in the left column.
# Cached fares and a cached curve with 3 months of the window, stubbed
# (no fetch).
_conf, _gcm = server.flights.is_configured, server.flights.get_country_monthly
_hit = server._flights_cache.get(server.flightvalue.DEFAULT_ORIGIN)
try:
    server.flights.is_configured = lambda: True
    server._flights_cache[server.flightvalue.DEFAULT_ORIGIN] = (_now, {"countries": [{"iso": "GB"}, {"iso": "JP"}]})
    win = server.flightvalue.window_months()
    server.flights.get_country_monthly = lambda o, row, lookup=None: (
        {"months": {m: {"price": 500} for m in win[:3]}} if row.get("iso") == "GB" else {"months": {}})
    hints = {c: server._fare_strip_hint(c) for c in ("GB", "GB-ENG", "GB-SCT", "GB-WLS", "JP", "PT")}
finally:
    server.flights.is_configured, server.flights.get_country_monthly = _conf, _gcm
    if _hit is None:
        server._flights_cache.pop(server.flightvalue.DEFAULT_ORIGIN, None)
    else:
        server._flights_cache[server.flightvalue.DEFAULT_ORIGIN] = _hit
results.append(ok(hints == {"GB": True, "GB-ENG": True, "GB-SCT": True, "GB-WLS": True, "JP": False, "PT": False},
                  "the fares strip is held for England, Scotland and Wales as for the UK, whose strip they draw (%s)" % hints))

# A fares strip or FX line renderGuideFares / renderGuideFx hid is hidden once
# the fare column settles: their display: block outranks the browser's [hidden],
# so the last guide's strip stayed on screen after an in-app switch, and an
# empty one's margin came back as .loading went (everything under it 4px down).
# While the column loads, .farecol.loading's rule (more specific) still holds them.
results.append(ok(re.search(r"^\.guidefares\[hidden\], \.guidefx\[hidden\] \{ display: none; \}$", CSS, re.M) is not None
                  and re.search(r"^\.farecol\.loading > \[hidden\] \{ display: block; visibility: hidden; \}$", CSS, re.M) is not None
                  and "#tab-guide:not([data-fm]) .farecol.loading > #guideFares[hidden] { display: none; }" in CSS
                  and "#tab-guide[data-fx] .farecol.loading > #guideFx[hidden] { display: none; }" in CSS,
                  "a hidden fares strip or FX line is display: none once the column settles, and the same while it "
                  "loads unless held (.farecol.loading)"))

# Wherever that hidden strip is display: none (the column settled, or loading
# with no room held), the FX line keeps the strip's own top gap: the strip's
# 14px margin, not the line's 10. With the line's 10, a held strip given back
# as the column settled (a German reader the server has no fares for yet, on
# a guide the US strip holds room on) also lifted the column 4px in the
# frame everything under it rose 196px, and Chrome scored the column's move
# too (Japan 0.149 against 0.125, 390, slow, scrolled 2000). A general
# sibling (~): _GUIDE_HOLD's <script> can sit between the two.
fares_top = re.search(r"^\.guidefares \{ display: block; margin: (\d+)px 0 \d+px; \}$", CSS, re.M)
fx_gap = re.search(r"^#tab-guide\[data-fm\] \.farecol:not\(\.loading\) > #guideFares\[hidden\] ~ #guideFx "
                   r"\{ margin-top: (\d+)px; \}$", CSS, re.M)
# Only there: with no room held (no data-fm) the line keeps its own 10px from
# the first paint to the settled page. Giving it 14 while loading too made its
# held room 4px taller, so where the FX line never came (a German reader on a
# euro guide, Croatia at 390) everything under the column fell 100px, not 96.
results.append(ok("#tab-guide:not([data-fm]) .farecol.loading > #guideFares[hidden] ~ #guideFx" not in CSS
                  and ".farecol:not(.loading) > .guidefares[hidden] ~ .guidefx" not in CSS,
                  "the FX line's 14px gap applies only where a room was held (data-fm), never while loading"))
results.append(ok(fares_top is not None and fx_gap is not None and fx_gap.group(1) == fares_top.group(1),
                  "the FX line under a display: none fares strip keeps the strip's top gap (%s px; the strip's %s)"
                  % (fx_gap and fx_gap.group(1), fares_top and fares_top.group(1))))
# Below 900px the fare column is a plain block, and the top margin of
# whichever block came first in it went through it: the column started 14px
# under the block above with the strip first, 10 with the FX line first. A
# held strip given up while the column loaded (data-fm dropped for the first
# German reader after a restart, the strip not served) took the held column
# and the stays 4px up (Japan at 390, scrolled 2000: 0.0015). There it keeps
# its blocks' margins inside (as the flex item it is from 900px), and their
# bottom margins are 0 so the rule under it keeps its 18px.
below900 = re.findall(r"@media \(max-width: 899px\) \{\n((?:  [^\n]*\n)+)\}", CSS)
fcb = next((b for b in below900 if "flow-root" in b), "")
results.append(ok(".farecol { display: flow-root; }" in fcb
                  and ".farecol > :is(#guideFares, #guideFx) { margin-bottom: 0; }" in fcb,
                  "below 900px the fare column keeps its blocks' margins inside (it starts under the block above "
                  "whichever comes first), their bottom margins 0"))

# renderGuide's hand-off of the crawler block, run under jsc as written: its
# first lines (find, measure, pin, empty, keep the span) and the block after
# renderActivity.
pin = re.search(r'^  const ssr = \$\("ssrGuide"\)[^\n]*\n  const span0[^\n]*\n  if \(ssr\) \{\n.*?\n  \}\n', APP, re.M | re.S)
span_fn = re.search(r"^function ssrSpan\(ssr\) \{.*?^\}\n", APP, re.M | re.S)
hand = re.search(r"^  if \(ssr\) \{\n    // Released.*?^  \}\n(?=  renderGuideStay\(iso\);)", APP, re.M | re.S)
results.append(ok(pin and hand and span_fn, "found renderGuide's crawler-block lines and ssrSpan"))
results.append(ok(span_fn and "previousElementSibling" in span_fn.group(0) and "actDetail" not in span_fn.group(0)
                  and "MutationObserver" not in (hand.group(0) if hand else "x"),
                  "the span is measured under the element right above the crawler block (the rule after the grid), "
                  "not the activities, and nothing watches the activities for it"))
HAND = r"""
var log = [], released = [], rafQ = [], resolveActs;
// The card from the rule over the crawler block down: the block (1103px with its
// words, then its pinned height) and the card's foot (8px); LENT px of margins go
// with its words (its first h2's, its last list's, collapsing through its edges).
// The activities sit far above, and what they do moves the rule and the card's
// foot alike.
var LENT = LENT_PX, actH = 40;
var hrEl = { getBoundingClientRect: function () { return { bottom: 500 + actH }; } };
var ssrEl = { offsetHeight: 1103, style: {}, id: "ssrGuide", _w: "words", previousElementSibling: hrEl,
  setAttribute: function (k, v) { this[k] = v; } };
Object.defineProperty(ssrEl, "innerHTML", { get: function () { return this._w; },
  set: function (v) { log.push([this.style.height, this.style.overflowAnchor]); this._w = v; } });
ssrEl.parentElement = { getBoundingClientRect: function () {
  var room = ssrEl._w ? 1103 + LENT : parseFloat(ssrEl.style.height);
  return { bottom: 500 + actH + room + 8 }; } };
function $(id) { return id === "ssrGuide" ? ssrEl : null; }
SPANFN
function MutationObserver() { throw new Error("nothing is watched"); }
function requestAnimationFrame(f) { rafQ.push(f); }
function frame() { var q = rafQ; rafQ = []; q.forEach(function (f) { f(); }); }
function setTimeout() {}   // the 8 s cap: not reached here
function releaseSsrRoom(s) { released.push([s === ssrEl, s.style.height]); }
function ensureAdvisories() { return Promise.resolve(); }
var acts = new Promise(function (r) { resolveActs = r; });
var safetyFilled = Promise.resolve();   // renderGuideSafety's: a page with the advisory's stand-in
var out = {};
(function () {
PIN
  out.pinned = log;
  out.room = ssrEl.style.height;
  actH = 805;   // renderActivity drew the rows: +765, far above
HAND
  out.drawn = ssrEl.style.height;
  actH = 824; out.grew = ssrEl.style.height;     // a photo lands (its slot is held; and if it weren't)
})();
resolveActs();
var p = Promise.resolve();
for (var i = 0; i < 12; i++) p = p.then(function () {});
p.then(function () {
  out.settled = released.length; frame();
  out.oneFrame = released.length; frame();
  out.release = released; frame(); out.after = released.length;
  print(JSON.stringify(out));
});
"""
def hand_off(lent):
    try:
        prog = (HAND.replace("PIN", pin.group(0)).replace("HAND", hand.group(0)).replace("SPANFN", span_fn.group(0))
                .replace("LENT_PX", str(lent)))
        r = subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30)
        return json.loads(r.stdout) if r.stdout.strip() else {"error": r.stderr[:300]}
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)}


h = hand_off(0) if pin and hand and span_fn else {}
h18 = hand_off(18) if pin and hand and span_fn else {}
results.append(ok(h.get("pinned") == [["1103px", "none"]],
                  "the crawler block's height is pinned and it leaves scroll anchoring before its words go (%s)" % h))
results.append(ok(h.get("room") == "1103px" and h.get("drawn") == "1103px" and h.get("grew") == "1103px",
                  "its room is its height, and what the activities do far above changes nothing in it (%s)"
                  % [h.get("room"), h.get("drawn"), h.get("grew")]))
results.append(ok(h18.get("pinned") == [["1103px", "none"]] and h18.get("room") == "1121px"
                  and h18.get("grew") == "1121px" and h18.get("release") == [[True, "1121px"]],
                  "the margins its words lent through its edges (18px) stay in the room: 1121px, the span under the "
                  "rule over it what it was with the words in (%s)" % [h18.get("room"), h18.get("release")]))
results.append(ok(h.get("settled") == 0 and h.get("oneFrame") == 0,
                  "nothing is released in the frame the activities settle in, nor the next one's callbacks"))
results.append(ok(h.get("release") == [[True, "1103px"]] and h.get("after") == 1,
                  "two frames on, releaseSsrRoom gets it once (%s)" % h.get("release")))

fn = re.search(r"^function releaseSsrRoom\(ssr\) \{.*?^\}\n", APP, re.M | re.S)
drop = re.search(r"^function dropSsrRoom\(ssr\) \{.*?^\}\n", APP, re.M | re.S)
results.append(ok(fn and drop, "found releaseSsrRoom and dropSsrRoom"))
# A page as releaseSsrRoom sees it, in one dimension: the reader's scroll,
# the room (its top in the page and its height) and the newsletter box under
# it (GAP px below the room); anchoring, where a case has it, keeps the box
# where it is on screen when the room changes. The scrolls it asks for are
# logged; an IntersectionObserver is handed back for the test to fire after
# the reader scrolls.
STUB = r"""
var calls, sy, RT, RH, GAP = 40, gone, ANCHOR, io, ioOpts, VH = 844;
var ssr = { style: {}, remove: function () { var b = RT + RH + GAP - sy; RH = 0; gone = true; if (ANCHOR) sy = RT + RH + GAP - b; },
  getBoundingClientRect: function () { return { top: RT - sy, bottom: RT + RH - sy }; } };
Object.defineProperty(ssr.style, "height", { set: function (v) { var b = RT + RH + GAP - sy; RH = parseFloat(v); if (ANCHOR) sy = RT + RH + GAP - b; },
  get: function () { return RH + "px"; } });
var sub = { getBoundingClientRect: function () { return { top: RT + RH + GAP - sy }; } };
var window = { innerHeight: VH, scrollBy: function (x, y) { calls.push(y); sy += y; } };
var document = { querySelector: function () { return null; } };
function IntersectionObserver(cb, opts) { io = { cb: cb, on: false, off: false }; ioOpts = opts;
  this.observe = function (el) { io.on = el === ssr; }; this.disconnect = function () { io.off = true; }; }
function $(id) { return id === "subscribe" ? sub : null; }
function run(c) { calls = []; gone = false; io = null; ioOpts = null; sy = c.sy; RT = c.rt; RH = c.rh; ANCHOR = !!c.anchor;
  releaseSsrRoom(ssr);
  var r = { gone: gone, scrolls: calls.slice(), kept: gone ? 0 : RH, box: Math.round(RT + RH + GAP - sy), watched: !!(io && io.on),
            margin: ioOpts && ioOpts.rootMargin };
  if (c.then != null && io && io.on) { sy = c.then; io.cb([]); r.thenGone = gone; r.thenScrolls = calls.slice(r.scrolls.length);
    r.thenBox = Math.round(RT + RH + GAP - sy); r.off = io.off; }
  return r; }
"""
CASES = [
    # (what, page {sy, rt, rh, anchor?, then: the reader's scroll later}, expected subset)
    ("the room wholly below the screen: it goes, nothing scrolls",
     {"sy": 0, "rt": 1000, "rh": 1200}, {"gone": True, "scrolls": []}),
    ("wholly above the screen, no anchoring: it goes, the box held by a scroll of its height",
     {"sy": 400, "rt": 0, "rh": 288}, {"gone": True, "scrolls": [-288], "box": -72}),
    ("wholly above, anchoring already held the box: no scroll",
     {"sy": 400, "rt": 0, "rh": 288, "anchor": 1}, {"gone": True, "scrolls": [], "box": -72}),
    ("starting on screen under what the reader is reading (at the stays; a month row a link opened): only the "
     "part below the screen goes, no scroll; the rest stays blank until it is off screen, then goes with no scroll "
     "(the reader scrolled back up)",
     {"sy": 1000, "rt": 1700, "rh": 1218, "then": 0},
     {"gone": False, "scrolls": [], "kept": 148, "box": 888, "watched": True, "margin": "0px 0px 4px 0px",
      "thenGone": True, "thenScrolls": [], "off": True}),
    ("… and when the reader scrolls on past it: it goes, the box held where it is on screen",
     {"sy": 1000, "rt": 1700, "rh": 1218, "then": 1900},
     {"gone": False, "scrolls": [], "kept": 148, "thenGone": True, "thenScrolls": [-148], "thenBox": -12}),
    ("the box would land with its border at the screen's foot and its shadow 2px into view (390, Portugal, "
     "scrolled 2000, a scroll of 1218px on round 15's first cut): the room keeps the screen's part, no scroll",
     {"sy": 1000, "rt": 1800, "rh": 1217.8}, {"gone": False, "scrolls": [], "kept": 48, "box": 888}),
    ("the room only peeking in at the screen's foot: its sliver stays, nothing scrolls",
     {"sy": 0, "rt": 830, "rh": 288}, {"gone": False, "scrolls": [], "kept": 18}),
    ("the reader's screen inside the room: the part above goes with a scroll of that much (what is on screen "
     "stays put), the part below goes, the screen's part stays",
     {"sy": 500, "rt": 0, "rh": 2000}, {"gone": False, "scrolls": [-500], "kept": 848, "box": 888}),
    ("the box on screen under the room's foot, the room starting above the screen, no anchoring: held by a "
     "scroll of the part above",
     {"sy": 500, "rt": 0, "rh": 1000}, {"gone": False, "scrolls": [-500], "kept": 500, "box": 540}),
    ("… with anchoring that already held it: no scroll",
     {"sy": 500, "rt": 0, "rh": 1000, "anchor": 1}, {"gone": False, "scrolls": [], "kept": 500, "box": 540}),
    ("guide tab hidden (all zeros): it goes, no scroll", {"sy": 0, "rt": 0, "rh": 0}, {"gone": True, "scrolls": []}),
]
prog = STUB + (fn.group(0) if fn else "") + (drop.group(0) if drop else "") + "\nprint(JSON.stringify([" + ",".join(
    "run(%s)" % json.dumps(c) for _w, c, _e in CASES) + "]));"
try:
    r = subprocess.run([JSC, "-e", prog], capture_output=True, text=True, timeout=30)
    out = json.loads(r.stdout)
except Exception:
    out = None
    print("        jsc:", (r.stderr or r.stdout)[:400] if "r" in dir() else "")
for k, (what, _c, exp) in enumerate(CASES):
    got = out[k] if out else None
    results.append(ok(got is not None and all(got.get(x) == v for x, v in exp.items()),
                      "%s (%s)" % (what, got)))
results.append(ok(fn is not None and "INK" in fn.group(0) and "window.scrollBy(0, y1 - y0)" not in fn.group(0),
                  "releaseSsrRoom never scrolls by the whole room to hold the box (only dropSsrRoom does, for a room "
                  "wholly off screen)"))

# guideFareRedraw (run under jsc with app.js's keepRoomInView): the fare
# column drawn again for the guide it shows, once settled (a first visit's
# From learned late, the fares landing, another month), keeps its height
# while its strip and FX line are fetched again, then takes its own, keeping
# the room on screen or above it. What sits under it moved with it: a late
# German answer took What's in season, under it then, 282px up and 105px
# down (Japan at 1000, at the stays, CLS 0.14; main 0); from 900px the month
# table sits under it now.
gfr = re.search(r"^let _fareHold = null;.*?^function guideFareRedraw\(iso, fx\) \{.*?^\}\n", APP, re.M | re.S)
krv = re.search(r"^function keepRoomInView\(host, r0\) \{.*?^\}\n", APP, re.M | re.S)
results.append(ok(gfr and krv and "guideFareRedraw(ccGuideIso, true)" in APP
                  and "renderGuideFx(ccGuideIso)" not in APP and APP.count("renderGuideFares(") == 4
                  and APP.count("renderGuideFx(") == 3,
                  "found guideFareRedraw; every later redraw of the guide's fare column goes through it (renderGuide's "
                  "first draw and the helper itself are the only direct calls)"))
FR = r"""
var window = { innerHeight: 900 }, ccGuideIso = "JP", NAT = 253, TOP = 300, res = [];
var fc = { dataset: { drawn: "JP" }, style: { minHeight: "" }, loading: false,
  classList: { contains: function (c) { return c === "loading" && fc.loading; } },
  get offsetHeight() { return NAT; },
  getBoundingClientRect: function () { var h = Math.max(NAT, parseFloat(fc.style.minHeight) || 0); return { top: TOP, bottom: TOP + h, height: h }; } };
var document = { querySelector: function (q) { return q === "#tab-guide .farecol" ? fc : null; } };
function renderGuideFares() { return new Promise(function (r) { res.push(r); }); }
function renderGuideFx() { return new Promise(function (r) { res.push(r); }); }
function settle() { var p = Promise.resolve(); for (var i = 0; i < 8; i++) p = p.then(function () {}); return p; }
KRV
GFR
var out = {};
(async function () {
  // on screen: pinned while fetched; the strip doesn't come (253 -> 86): the room stays
  guideFareRedraw("JP", true); out.pinned = fc.style.minHeight; out.jobs = res.length;
  NAT = 86; res.forEach(function (r) { r(); }); res = []; await settle(); out.kept = fc.style.minHeight;
  // below the screen: its own height
  fc.style.minHeight = ""; NAT = 253; TOP = 1000;
  guideFareRedraw("JP"); out.pinned2 = fc.style.minHeight; NAT = 86; res.forEach(function (r) { r(); }); res = []; await settle();
  out.below = fc.style.minHeight;
  // two redraws under way: let go once both have settled
  fc.style.minHeight = ""; NAT = 253; TOP = 300;
  guideFareRedraw("JP"); guideFareRedraw("JP", true); var first = res.shift(); NAT = 86; first(); await settle();
  out.mid = fc.style.minHeight; res.forEach(function (r) { r(); }); res = []; await settle(); out.both = fc.style.minHeight;
  // a column still loading (its first draw), or drawn for another guide: no hold
  fc.style.minHeight = ""; NAT = 253; fc.loading = true; guideFareRedraw("JP"); out.loading = fc.style.minHeight;
  res.forEach(function (r) { r(); }); res = []; fc.loading = false;
  fc.dataset.drawn = "FR"; guideFareRedraw("JP"); out.other = fc.style.minHeight; res.forEach(function (r) { r(); }); res = [];
  await settle();
  print(JSON.stringify(out));
})();
"""
try:
    r = subprocess.run([JSC, "-e", FR.replace("KRV", krv.group(0) if krv else "").replace("GFR", gfr.group(0) if gfr else "")],
                       capture_output=True, text=True, timeout=30)
    fr = json.loads(r.stdout)
except Exception:
    fr = {}
results.append(ok(fr.get("pinned") == "253px" and fr.get("jobs") == 2 and fr.get("kept") == "253px",
                  "on screen, the column keeps its 253px while its strip and FX line are fetched again, and keeps "
                  "that room when the strip doesn't come back (%s)" % fr))
results.append(ok(fr.get("pinned2") == "253px" and fr.get("below") == "",
                  "below the screen it takes its own height once settled"))
results.append(ok(fr.get("mid") == "253px" and fr.get("both") == "253px",
                  "two redraws under way: held until both have settled"))
results.append(ok(fr.get("loading") == "" and fr.get("other") == "",
                  "a column still in its first draw (.loading holds it), or drawn for another guide: no hold"))

print("%d/%d passed" % (sum(bool(r) for r in results), len(results)))
raise SystemExit(0 if all(results) else 1)
