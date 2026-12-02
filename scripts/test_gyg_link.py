#!/usr/bin/env python3
"""The guide's GetYourGuide button, beside Viator's under "Top things to do"
(Doug, 2026-12-01: "yes, add the GetYourGuide button"), in the deep-link
form GetYourGuide's partner help centre documents, without the network or a
server process (nothing here requests getyourguide.com: a request is a
visitor in the owner's stats).

    /usr/bin/python3 scripts/test_gyg_link.py

  * app.js GYG_PID is Doug's GetYourGuide partner ID, DXJ07XU;
  * app.js GYG_LOC gives each guide its GetYourGuide country page, picked
    from GetYourGuide's own country sitemap (scripts/gyg-country-pages.txt,
    the Wayback Machine's copy of 2026-05-01): the page whose slug is the
    guide's (public/slugs.json), else ALIASES below (GetYourGuide's own name
    for the country); nothing else, and nothing guessed for a guide whose
    country isn't in it (on a mismatch the test prints the list to paste);
    fxtracker/guide_sizers.GYG_ANY is exactly GYG_LOC's countries;
  * gygURL(iso) (run under jsc) returns that page in exactly the form
    Doug's own Partner Portal link builder writes for this account
    (2026-12-01, given /japan-l169034/ and the campaign guide-jp:
    ?partner_id=DXJ07XU&utm_medium=online_publisher&cmp=guide-jp, in that
    order, no placement parameter; cmp is the campaign GetYourGuide's
    Campaigns report splits by):
      https://www.getyourguide.com/<page>/?partner_id=DXJ07XU&utm_medium=online_publisher&cmp=guide-<iso, lower case>
    Japan byte for byte as the builder wrote it, Côte d'Ivoire, England
    and Türkiye typed out; no "placement" in gygURL, app.js or app.min.js;
    every GetYourGuide href over all guides (gygURL's and the drawn
    buttons') matches HREF_RE below; never the search
    (/s/?q=, which GetYourGuide's edge cache answers with one stored page
    whatever the q), plain ASCII with nothing to escape in an href; null
    for a guide with no page;
  * renderActivity (all of app.js under jsc, scripts/appjs_harness.js)
    draws the tours block as one lead-in, "🎟️ Book tours & activities in
    <Country>", then two buttons, Viator first, then GetYourGuide, each
    opened in a new tab with rel="sponsored nofollow noopener", a title
    like Viator's and an accessible name that says the country, the site
    and "(new tab)"; then "Affiliate links — …" (plural); where
    GetYourGuide has no page, Viator's button alone and "Affiliate link —
    …"; no logo, no price, and "affiliate", never "partner", in any words a
    reader sees or hears;
  * no tours block at all where guideNoBookings is true (any government's
    "do not travel": Afghanistan, Japan forced), and while it isn't known
    the block waits as before (data-wait), with its buttons inside it;
  * the served stand-in (fxtracker/guide_sizers.acts) has the same block
    with no href, title or label (nothing a script or crawler follows), the
    drawn one's markup less those, for every guide; none where the server
    knows "do not travel";
  * the Trip tab's and Top Picks' compact rows keep their one Viator pill
    (renderTripBook never calls gygURL);
  * no other GetYourGuide link anywhere: app.js outside gygURL, index.html,
    server.py, fxtracker/*.py (the newsletter and llms.txt included);
  * /privacy names GetYourGuide with the tours (render_privacy), and
    scripts/test_privacy.py looks for it;
  * styles.css: the two buttons have the old Viator button's look
    (.tourbtn), the row wraps (lead-in on its own line on a phone, balanced),
    the pair wraps too (one under the other when enlarged text can't fit
    both on a narrow phone; each button one line), no new class an ad-block
    list could take for an ad (no "ad…" class: EasyList hides classes such
    as .adv…);
  * no gmail address in any file this round touches.
"""
import glob
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from urllib.parse import parse_qsl, urlsplit, quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.pop("RENDER", None)
from fxtracker import guide_sizers, render_guide, render_privacy  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
load = lambda *a: json.load(open(P(*a), encoding="utf-8"))
APP = open(P("public", "app.js"), encoding="utf-8").read()
CSS = open(P("public", "styles.css"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()
NAMES = load("public", "country-names.json")
GUIDES = sorted(set(load("public", "slugs.json").values()))
PID = "DXJ07XU"


def js_fn(name):
    m = re.search(r"^function %s\(.*?^\}" % name, APP, re.M | re.S)
    return m.group(0) if m else ""


def js_const(name):
    m = re.search(r"^const %s = [^\n]*;$" % re.escape(name), APP, re.M)
    return m.group(0) if m else ""


def jsc(prog):
    with tempfile.TemporaryDirectory() as d:
        sp = os.path.join(d, "run.js")
        open(sp, "w", encoding="utf-8").write(prog)
        try:
            r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
        except Exception as e:
            return {"error": str(e)}
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout)[-500:]}


def js_block(name):
    """A multi-line `const NAME = (() => { ... })();` block."""
    m = re.search(r"^const %s = \(\(\) => \{.*?^\}\)\(\);$" % re.escape(name), APP, re.M | re.S)
    return m.group(0) if m else ""


QS = "partner_id=%s&utm_medium=online_publisher&cmp=guide-" % PID
# Every GetYourGuide href, over all guides: Doug's link-builder form exactly.
HREF_RE = re.compile(r"^https://www\.getyourguide\.com/[a-z0-9-]+-l\d+/\?partner_id=DXJ07XU&utm_medium=online_publisher&cmp=guide-[a-z-]+$")
# What Doug's Partner Portal link builder wrote, 2026-12-01, for
# https://www.getyourguide.com/japan-l169034/ and the campaign guide-jp.
BUILDER_JP = "https://www.getyourguide.com/japan-l169034/?partner_id=DXJ07XU&utm_medium=online_publisher&cmp=guide-jp"


def want(iso):
    page = LOC.get(iso)
    return "https://www.getyourguide.com/%s/?%s%s" % (page, QS, iso.lower()) if page else None


# --- the partner ID -------------------------------------------------------------------
results.append(ok(js_const("GYG_PID") == 'const GYG_PID = "%s";' % PID,
                  "app.js GYG_PID is %s (%s)" % (PID, js_const("GYG_PID") or "missing")))

# --- GYG_LOC: GetYourGuide's own country pages ------------------------------------------
# A guide whose slug isn't GetYourGuide's: GetYourGuide's own name for the same
# country, the same page under its sitemap's current slug.
ALIASES = {
    "TR": "turkiye",                            # its 2023 sitemap had turkey-l169039, the same page
    "KG": "kyrgyz-republic",                    # the guide's slug is kyrgyzstan
    "CD": "democratic-republic-of-the-congo",   # the guide's slug is dr-congo
}
PAGES = [ln.strip() for ln in open(P("scripts", "gyg-country-pages.txt"), encoding="utf-8")
         if ln.strip() and not ln.startswith("#")]
BY_SLUG = {re.sub(r"-l\d+$", "", pg): pg for pg in PAGES}
SLUGS = load("public", "slugs.json")
EXPECT = {}
for slug, iso in SLUGS.items():
    pg = BY_SLUG.get(ALIASES.get(iso, slug))
    if pg:
        EXPECT[iso] = pg
got = jsc(js_block("GYG_LOC") + "\nprint(JSON.stringify(GYG_LOC));")
LOC = got if isinstance(got, dict) and "error" not in got else {}
paste = " ".join("%s:%s" % (i, EXPECT[i]) for i in sorted(EXPECT))
results.append(ok(len(PAGES) == 216 and all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*-l\d+", pg) for pg in PAGES)
                  and len(BY_SLUG) == len(PAGES),
                  "scripts/gyg-country-pages.txt: GetYourGuide's %d country pages, one per slug" % len(PAGES)))
results.append(ok(LOC == EXPECT and all(pg in PAGES for pg in LOC.values()),
                  "app.js GYG_LOC is exactly the guides' pages in GetYourGuide's country sitemap, by slug or ALIASES "
                  "(%d of %d guides; none for %s)%s"
                  % (len(LOC), len(set(SLUGS.values())), " ".join(sorted(set(SLUGS.values()) - set(EXPECT))),
                     "" if LOC == EXPECT else "\n        paste into GYG_LOC (and guide_sizers.GYG_ANY):\n        " + paste
                     + ("" if LOC else "\n        " + str(got)[:300]))))
results.append(ok(guide_sizers.GYG_ANY == frozenset(EXPECT),
                  "fxtracker/guide_sizers.GYG_ANY is exactly GYG_LOC's countries (only there: %s; only in GYG_LOC: %s)"
                  % (sorted(guide_sizers.GYG_ANY - set(EXPECT)), sorted(set(EXPECT) - guide_sizers.GYG_ANY))))

# --- gygURL ---------------------------------------------------------------------------
got = jsc("\n".join([js_const("GYG_PID"), js_block("GYG_LOC"), js_fn("gygURL")]) + """
const C = %s;
print(JSON.stringify(C.map((i) => gygURL(i))));""" % json.dumps(GUIDES))
urls = got if isinstance(got, list) else []
err = "" if urls else " " + str(got.get("error"))
by = dict(zip(GUIDES, urls))
TYPED = {
    "JP": BUILDER_JP,
    "CI": "https://www.getyourguide.com/cote-d-ivoire-l169087/?partner_id=DXJ07XU&utm_medium=online_publisher&cmp=guide-ci",
    "GB-ENG": "https://www.getyourguide.com/england-l159651/?partner_id=DXJ07XU&utm_medium=online_publisher&cmp=guide-gb-eng",
    "TR": "https://www.getyourguide.com/turkiye-l169039/?partner_id=DXJ07XU&utm_medium=online_publisher&cmp=guide-tr",
}
results.append(ok(by.get("JP") == BUILDER_JP and by.get("JP", "").encode() == BUILDER_JP.encode(),
                  "Japan's link is byte for byte what Doug's link builder wrote: %s (got %s)" % (BUILDER_JP, by.get("JP"))))
results.append(ok(len(urls) == len(GUIDES) and all(by.get(i) == u for i, u in TYPED.items())
                  and by.get("BD") is None and by.get("CU") is None,
                  "Japan, Côte d'Ivoire, England and Türkiye exactly; none for Bangladesh or Cuba (%s%s)"
                  % ([by.get(i) for i in TYPED], err)))
bad = []
for iso, u in zip(GUIDES, urls):
    if u is None:
        if iso in LOC:
            bad.append((iso, u))
        continue
    s_ = urlsplit(u)
    q = parse_qsl(s_.query, keep_blank_values=True)
    if (u != want(iso) or s_.scheme != "https" or s_.netloc != "www.getyourguide.com" or s_.path != "/%s/" % LOC.get(iso)
            or "/s/" in u or "q=" in u
            or [k for k, _ in q] != ["partner_id", "utm_medium", "cmp"]
            or dict(q) != {"partner_id": PID, "utm_medium": "online_publisher", "cmp": "guide-" + iso.lower()}
            or not HREF_RE.match(u) or "placement" in u
            or not u.isascii() or html.unescape(u) != u or re.search(r"[\"'<>\s%]", u)
            or not re.fullmatch(r"guide-[a-z]{2}(-[a-z]{3})?", dict(q)["cmp"])):
        bad.append((iso, u))
results.append(ok(len(urls) == len(GUIDES) and not bad and sum(u is not None for u in urls) == len(LOC),
                  "every guide with a page: that page, then partner_id %s, utm_medium online_publisher, cmp "
                  "guide-<iso>, in that order and nothing else (no placement), matching HREF_RE, never the search, "
                  "plain ASCII with nothing to escape in an href; null for the rest (%d links; %s)"
                  % (PID, sum(u is not None for u in urls), bad[:3])))
MIN = open(P("public", "app.min.js"), encoding="utf-8").read()
results.append(ok(re.search(r"\bplacement\b", js_fn("gygURL") + APP + MIN) is None,
                  "no \"placement\" anywhere in gygURL, app.js or app.min.js (the builder writes none for this account)"))

# --- renderActivity under jsc -----------------------------------------------------------
DRIVER = r"""
(async () => {
  const F = JSON.parse(readFile(FIX_PATH));
  activities = F.acts; avoidMarks = F.marks;
  countryName = (i) => F.names[i] || i;
  isVisited = () => false;
  let NB = false, bk = [];
  guideNoBookings = () => NB;
  ensureBookingsKnown = () => new Promise((r) => bk.push(r));
  loadActivityThumbs = () => Promise.resolve("thumbs");
  const mk = () => ({ _h: "", dataset: {}, style: {}, get innerHTML() { return this._h; }, set innerHTML(v) { this._h = v; },
    querySelector: () => null, querySelectorAll: () => [] });
  const out = { drawn: {}, nob: {}, wait: {} };
  for (const iso of F.guides) {
    ccGuideIso = iso;
    NB = false; __els.actDetail = mk(); renderActivity(iso); out.drawn[iso] = __els.actDetail.innerHTML;
    NB = true; __els.actDetail = mk(); renderActivity(iso); out.nob[iso] = __els.actDetail.innerHTML;
    NB = null; __els.actDetail = mk(); renderActivity(iso); out.wait[iso] = __els.actDetail.innerHTML;
  }
  print(JSON.stringify(out));
})().catch((e) => print(JSON.stringify({ error: String(e && e.stack || e) })));
"""
with tempfile.TemporaryDirectory() as d:
    fp = os.path.join(d, "fix.json")
    json.dump({"acts": load("public", "activities.json"), "marks": load("public", "avoid-marks.json"),
               "names": NAMES, "guides": GUIDES}, open(fp, "w"))
    js = jsc(HARNESS + "\n" + APP + "\n" + DRIVER.replace("FIX_PATH", json.dumps(fp)))
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" in js:
    js = {"drawn": {}, "nob": {}, "wait": {}}


def tours(h):
    m = re.search(r'<div class="guidetours"[^>]*>.*?</p>\s*</div>', h, re.S)
    return m.group(0) if m else ""


def links(h):
    return [dict(re.findall(r'([a-z-]+)="([^"]*)"', a)) | {"text": re.sub(r"<[^>]+>", "", t)}
            for a, t in re.findall(r"<a ([^>]*)>(.*?)</a>", h, re.S)]


def heard(h):
    """The words a reader sees or hears: text, titles, accessible names."""
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))
    return t + " " + " ".join(re.findall(r'(?:title|aria-label|alt)="([^"]*)"', h))


name_in = render_guide.name_in_text
bad = []
for iso in GUIDES:
    t = tours(js["drawn"].get(iso, ""))
    ls = links(t)
    nt = name_in(iso)
    lead = re.search(r'<span class="tourlead">(.*?)</span>', t)
    sites = ("Viator", "GetYourGuide") if iso in LOC else ("Viator",)
    note = ("Affiliate links" if iso in LOC else "Affiliate link") + " — we may earn a commission, at no extra cost to you."
    ok_ = (len(ls) == len(sites) and lead is not None and html.unescape(lead.group(1)) == "🎟️ Book tours & activities in " + nt
           and [x.get("text").strip() for x in ls] == [x + " ↗" for x in sites]
           and ls[0].get("href", "").startswith("https://www.viator.com/searchResults/all?text=")
           and (len(ls) == 1 or html.unescape(ls[1].get("href", "")) == want(iso))
           and all(x.get("target") == "_blank" and x.get("rel") == "sponsored nofollow noopener" for x in ls)
           and [html.unescape(x.get("title", "")) for x in ls] == ["Browse bookable tours & experiences in %s on %s" % (nt, s) for s in sites]
           and [html.unescape(x.get("aria-label", "")) for x in ls]
               == ["Book tours & activities in %s on %s (new tab)" % (nt, s) for s in sites]
           and t.count('<p class="affnote">%s</p>' % note) == 1 and t.count("affnote") == 1
           and "on Viator</span>" not in t and ("getyourguide" in t.lower()) == (iso in LOC))
    if not ok_:
        bad.append((iso, t[:400]))
results.append(ok(len(js["drawn"]) == len(GUIDES) and not bad,
                  "every guide's tours block: the lead-in, then Viator and GetYourGuide (new tab, sponsored nofollow "
                  "noopener, titles, names with the country, the site and \"(new tab)\"), then the plural affiliate "
                  "note; Viator's alone and the singular note where GetYourGuide has no page (%d guides) (%s)"
                  % (len(GUIDES) - len(LOC), bad[:1])))
drawn_gyg = [html.unescape(x.get("href", "")) for iso in GUIDES for x in links(tours(js["drawn"].get(iso, "")))
             if "getyourguide" in x.get("href", "").lower()]
results.append(ok(len(drawn_gyg) == len(LOC) > 0 and all(HREF_RE.match(h) and "placement" not in h for h in drawn_gyg),
                  "every drawn GetYourGuide button's href, over all guides, matches the link builder's form "
                  "(%d hrefs; off: %s)" % (len(drawn_gyg), [h for h in drawn_gyg if not HREF_RE.match(h)][:3])))
jp = tours(js["drawn"].get("JP", ""))
results.append(ok(jp and re.search(r"<img|<svg|<picture|logo|\$|€|£|\bfrom\b|\d", re.sub(r'(href|title|aria-label)="[^"]*"', "", jp), re.I) is None
                  and "partner" not in heard(jp).lower() and "affiliate" in heard(jp).lower(),
                  "no logo, no price; \"affiliate\", never \"partner\", in what a reader sees or hears (%s)" % heard(jp)[:200]))
dnt = [iso for iso in GUIDES if "guidetours" in js["nob"].get(iso, "x") or "getyourguide" in js["nob"].get(iso, "x").lower()
       or "viator" in js["nob"].get(iso, "x").lower()]
results.append(ok(len(js["nob"]) == len(GUIDES) and not dnt and "guidetours" not in js["nob"].get("AF", "x"),
                  "where guideNoBookings is true (any government's \"do not travel\"; Afghanistan): no tours block, "
                  "no Viator or GetYourGuide link, on all %d guides %s" % (len(GUIDES), dnt[:4])))
wt = [iso for iso in GUIDES if not re.search(r'<div class="guidetours" data-wait>', js["wait"].get(iso, ""))
      or len(links(tours(js["wait"].get(iso, "")))) != (2 if iso in LOC else 1)]
results.append(ok(len(js["wait"]) == len(GUIDES) and not wt,
                  "while it isn't known: the block, its buttons inside, holds its room unseen (data-wait) %s" % wt[:4]))

# --- the stand-in -----------------------------------------------------------------------
def bare(h):
    h = re.sub(r"\s+", " ", h).strip()
    h = re.sub(r"\s*(</?(?:div|p)\b[^>]*>)\s*", r"\1", h)
    return re.sub(r' (?:href|target|rel|title|aria-label)="[^"]*"', "", h)


SZ = {iso: guide_sizers.acts(iso, name_in(iso), False) for iso in GUIDES}
SZ_NOB = {iso: guide_sizers.acts(iso, name_in(iso), True) for iso in GUIDES}
bad = [iso for iso in GUIDES if not tours(SZ[iso]) or bare(tours(SZ[iso])) != bare(re.sub(r" data-wait| hidden", "", tours(js["drawn"].get(iso, ""))))]
results.append(ok(not bad and all("href" not in tours(SZ[i]) and "aria-label" not in tours(SZ[i]) for i in GUIDES)
                  and all("guidetours" not in SZ_NOB[i] for i in GUIDES),
                  "the served stand-in's tours block is the drawn one less href, title and label, on all %d guides; "
                  "none under the server's do not travel %s" % (len(GUIDES), [(i, tours(SZ[i])[:300]) for i in bad[:1]])))
results.append(ok('<div class="guidetours"><div class="tourrow"><span class="tourlead">🎟️ Book tours &amp; activities in Japan</span>'
                  '<span class="tourbtns"><a class="tourbtn">Viator <span class="ext">↗</span></a>'
                  '<a class="tourbtn">GetYourGuide <span class="ext">↗</span></a></span></div>'
                  '<p class="affnote">Affiliate links — we may earn a commission, at no extra cost to you.</p></div>' in SZ["JP"]
                  and '<div class="guidetours"><div class="tourrow"><span class="tourlead">🎟️ Book tours &amp; activities in Bangladesh</span>'
                  '<span class="tourbtns"><a class="tourbtn">Viator <span class="ext">↗</span></a></span></div>'
                  '<p class="affnote">Affiliate link — we may earn a commission, at no extra cost to you.</p></div>' in SZ["BD"],
                  "Japan's and Bangladesh's (no GetYourGuide page) stand-ins, typed out"))

# --- the rows keep their one pill; no other GetYourGuide link -----------------------------
results.append(ok("viatorURL(name)" in js_fn("renderTripBook") and "gygURL" not in js_fn("renderTripBook")
                  and APP.count("gygURL(") == 2 and "gygURL(iso)" in js_fn("renderActivity"),
                  "the Trip tab's and Top Picks' rows keep their one Viator pill; gygURL is called once, by renderActivity"))
LINK = re.compile(r"getyourguide\.com", re.I)
outside = APP.replace(js_fn("gygURL"), "").replace(js_block("GYG_LOC"), "")
others = ["public/app.js"] if LINK.search(outside) else []
for path in ["public/index.html", "server.py"] + sorted(glob.glob(P("fxtracker", "*.py"))):
    path = os.path.relpath(P(path), ROOT)
    if LINK.search(open(P(path), encoding="utf-8").read()):
        others.append(path)
results.append(ok(not others, "no other GetYourGuide link anywhere: app.js outside gygURL, index.html, server.py, "
                  "fxtracker/*.py (found in: %s)" % others))

# --- /privacy -------------------------------------------------------------------------------
body = render_privacy.privacy()["html"]
ptext = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
TP = open(P("scripts", "test_privacy.py"), encoding="utf-8").read()
results.append(ok("tours on Viator and GetYourGuide" in ptext and '"www.getyourguide.com": ["GetYourGuide"]' in TP
                  and '"gygURL"' in TP,
                  "/privacy lists the tours on Viator and GetYourGuide, and test_privacy.py looks for it"))

# --- styles.css -----------------------------------------------------------------------------
def rule(sel):
    m = re.search(r"^%s \{([^}]*)\}" % re.escape(sel), CSS, re.M)
    return re.sub(r"\s+", " ", m.group(1)).strip() if m else None


btn, row, pair = rule(".tourbtn"), rule(".tourrow"), rule(".tourbtns")
results.append(ok(btn is not None and all(k in btn for k in ("padding: 8px 14px", "border: 1px solid var(--line)", "border-radius: 10px",
                                                               "font-size: 13.5px", "font-weight: 600", "background: var(--card2)"))
                  and rule(".tourbtn:hover") == "border-color: var(--green); color: var(--green);"
                  and rule(".tourbtn .ext") == "font-size: 11px; opacity: .6;"
                  and "white-space: nowrap" in btn
                  and row is not None and "flex-wrap: wrap" in row and pair is not None and "flex-wrap: wrap" in pair
                  and "nowrap" not in pair and "text-wrap: balance" in (rule(".tourlead") or "")
                  and ".viatorbtn" not in CSS,
                  "styles.css: both buttons have the old Viator button's look and hover, each one line; the row and the "
                  "pair wrap (side by side wherever they fit, never past the card), the lead-in balanced "
                  "(%s | %s | %s | %s)" % (btn, row, pair, rule(".tourlead"))))
new = set(re.findall(r'class="([^"]+)"', tours(js["drawn"].get("JP", "")))) | set(re.findall(r'class="([^"]+)"', tours(SZ["JP"])))
cls = {c for v in new for c in v.split()}
results.append(ok(cls and not [c for c in cls if c.startswith("ad") or re.search(r"sponsor|affil|partner|banner|promo", c)],
                  "no class an ad-block list could take for an ad: %s" % sorted(cls)))

# --- no gmail -------------------------------------------------------------------------------
touched = ["public/app.js", "public/styles.css", "fxtracker/guide_sizers.py", "fxtracker/render_privacy.py",
           "scripts/test_gyg_link.py", "scripts/test_privacy.py", "scripts/test_acts_standin.py",
           "scripts/gyg-country-pages.txt"]
gm = [p for p in touched if re.search(r"[A-Za-z0-9._%+-]+@gmail\.com", open(P(p), encoding="utf-8").read(), re.I)]
results.append(ok(not gm, "no gmail address in the files this round touches (%s)" % gm))

print("\n%d/%d passed" % (sum(bool(r) for r in results), len(results)))
sys.exit(0 if all(results) else 1)
