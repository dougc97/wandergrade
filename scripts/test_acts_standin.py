"""The guide's "Things to do in X" block right under the photos, held from the
first paint (public/index.html #actDetail, public/app.js renderActivity /
loadActivityThumbs, fxtracker/guide_sizers.acts, server.py {{GUIDE_ACTS}},
public/styles.css). app.js runs under jsc (scripts/appjs_harness.js) on
public/activities.json and avoid-marks.json.

    /usr/bin/python3 scripts/test_acts_standin.py

The block moved from under the guide's two columns to right under the
photos (Doug, 2026-11-27: a reader first decides whether they want to go).
Up there, anything it gains as it fills moves the whole guide under it, so
it is its own height from the first paint. What it holds the code to:
  * the served stand-in (guide_sizers.acts) is the block renderActivity
    draws, word for word and tag for tag, on all 190 guides, less what
    can't change its size (link targets and titles, the photo subjects, the
    avoid-zone ⓘ's words; divs for its h2 and h3, as the other stand-ins
    have): the heading, the summary line, the profile chips, "🎒 Top things
    to do", every row with its emoji, label, ⓘ and one-line insight, and
    the tours button where it comes;
  * every row has its photo's slot at the photo's size from the first paint
    (thumb_slot_fixed): .actthumbslot is the .actthumb's width and height in
    every media range (84x58; 68x50 on a phone), a soft tint while empty,
    so a row with no photo, or one that fails, is as tall as one with it;
  * the tours button is held like the stays (tours_held_like_stays): the
    stand-in has it exactly where the server serves the stays' (no Level 4
    on the US list or the server's level, no government's "do not travel",
    no list whose fetch failed), and renderActivity, while bookings aren't
    known, keeps its room unseen (data-wait) where this guide's stand-in has
    it or there is no stand-in (a guide opened in the app), and takes none
    where the stand-in has none; once known it shows or goes;
  * from 900px the rows run in two columns (row order left to right, top to
    bottom), the stand-in the same markup;
  * index.html: #actDetail right after the photos, with the token; the
    homepage leaves it empty; every guide's page carries its stand-in there.
"""
import html, json, os, re, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.pop("RENDER", None)
import socket  # noqa: E402
OUTSIDE = []
_connect = socket.socket.connect


def _local_only(self, addr):
    if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "localhost", "::1"):
        OUTSIDE.append(addr[0])
        raise OSError("test: no outside connections")
    return _connect(self, addr)


socket.socket.connect = _local_only
from fxtracker import guide_sizers, render_guide  # noqa: E402

ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
load = lambda *a: json.load(open(P(*a), encoding="utf-8"))
APP = open(P("public", "app.js"), encoding="utf-8").read()
CSS = open(P("public", "styles.css"), encoding="utf-8").read()
HTML = open(P("public", "index.html"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()
SLUGS = load("public", "slugs.json")
GUIDES = sorted(set(SLUGS.values()))
ACTS = load("public", "activities.json")

# --- renderActivity under jsc -------------------------------------------------------------
DRIVER = r"""
(async () => {
  const F = JSON.parse(readFile(FIX_PATH));
  activities = F.acts; avoidMarks = F.marks;
  countryName = (i) => F.names[i] || i;   // app.js's names == country-names.json (test_guide_meta)
  isVisited = () => false;
  let NB = false, bk = [];
  guideNoBookings = () => NB;
  ensureBookingsKnown = () => new Promise((r) => bk.push(r));
  loadActivityThumbs = () => Promise.resolve("thumbs");
  // #actDetail: keeps what is written; finds its stand-in (.gsizer, with its data-for and
  // whether it holds a tours block) and the drawn tours block, whose changes it records.
  const mkHost = (h) => ({ _h: h, dataset: {}, style: {}, hidden: false, did: [],
    get innerHTML() { return this._h; }, set innerHTML(v) { this._h = v; },
    querySelector(q) {
      const self = this;
      if (q === ".gsizer") {
        const m = /^<div class="gsizer"[^>]* data-for="([^"]*)"/.exec(this._h);
        return m ? { dataset: { for: m[1] }, querySelector: (k) => (k === ".guidetours" && /class="guidetours"/.test(self._h) ? {} : null) } : null;
      }
      if (q === ".guidetours") {
        if (!/class="guidetours"/.test(this._h)) return null;
        return { set hidden(v) { self.did.push("hidden=" + v); }, removeAttribute(k) { self.did.push("-" + k); },
                 remove() { self.did.push("remove"); } };
      }
      return null;
    },
    querySelectorAll() { return []; } });
  const settle = async () => { for (let k = 0; k < 20; k++) await null; };
  const out = { drawn: {}, nob: {}, ret: null, wait: {} };
  for (const iso of F.guides) {
    ccGuideIso = iso;
    NB = false; __els.actDetail = mkHost(""); const r = renderActivity(iso); out.drawn[iso] = __els.actDetail.innerHTML;
    if (iso === "JP") out.ret = await r;
    NB = true; __els.actDetail = mkHost(""); renderActivity(iso); out.nob[iso] = __els.actDetail.innerHTML;
  }
  // Bookings not known yet: the served stand-in with tours, without, none (a guide opened in
  // the app shows the last guide's block), then known one way or the other, or the reader gone.
  const run = async (name, iso, start, then) => {
    ccGuideIso = iso; NB = null; bk = []; const h = __els.actDetail = mkHost(start);
    renderActivity(iso);
    const drawn = h.innerHTML.match(/<div class="guidetours"[^>]*>/);
    if (then === "gone") ccGuideIso = "XX"; else NB = then;
    bk.forEach((f) => f()); await settle();
    out.wait[name] = { tag: drawn ? drawn[0] : null, asked: bk.length, did: h.did };
  };
  await run("withTours_ok", "TH", F.sz.TH_tours, false);
  await run("withTours_dnt", "TH", F.sz.TH_tours, true);
  await run("withTours_gone", "TH", F.sz.TH_tours, "gone");
  await run("noTours_ok", "TH", F.sz.TH_none, false);
  await run("noTours_dnt", "TH", F.sz.TH_none, true);
  await run("inApp_ok", "TH", F.sz.JP_drawn, false);
  await run("inApp_dnt", "TH", F.sz.JP_drawn, true);
  print(JSON.stringify(out));
})().catch((e) => print(JSON.stringify({ error: String(e && e.stack || e) })));
"""
name_in = render_guide.name_in_text
SZ = {iso: guide_sizers.acts(iso, name_in(iso), False) for iso in GUIDES}
SZ_NOB = {iso: guide_sizers.acts(iso, name_in(iso), True) for iso in GUIDES}
with tempfile.TemporaryDirectory() as d:
    fp, sp = os.path.join(d, "fix.json"), os.path.join(d, "run.js")
    json.dump({"acts": ACTS, "marks": load("public", "avoid-marks.json"), "names": load("public", "country-names.json"),
               "guides": GUIDES, "sz": {"TH_tours": SZ["TH"], "TH_none": SZ_NOB["TH"], "JP_drawn": "<div>Japan's block</div>"}},
              open(fp, "w"))
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n" + DRIVER.replace("FIX_PATH", json.dumps(fp)))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-500:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" in js:
    js = {"drawn": {}, "nob": {}, "wait": {}, "ret": None}

BLOCK = r"(?:div|ul|li|p|h2|h3)"


def layout(h):
    """Markup as far as its size goes: whitespace collapsed (and none at a
    block's edges), the attributes that size nothing dropped (link targets,
    titles, the photo subjects, the ⓘ's words and index), an ⓘ live or stale
    alike (both take its room), the h2 and h3 as the stand-in's divs."""
    h = re.sub(r"\s+", " ", h).strip()
    h = re.sub(r"\s*(</?%s\b[^>]*>)\s*" % BLOCK, r"\1", h)
    h = re.sub(r' (?:href|target|rel|title|data-subj|data-place|data-zm|data-tip|aria-hidden|tabindex)="[^"]*"', "", h)
    h = h.replace('class="muted zonemark stale"', 'class="muted zonemark"')
    h = re.sub(r"<h2>(.*?)</h2>", r'<div class="gh2">\1</div>', h)
    h = re.sub(r'<h3 class="acth3">(.*?)</h3>', r'<div class="acth3">\1</div>', h)
    return h


def unwrap(h):
    m = re.match(r'^<div class="gsizer" aria-hidden="true" data-nosnippet data-for="([^"]*)">(.*)</div>$', h, re.S)
    return (m.group(1), m.group(2)) if m else (None, "")


bad = [iso for iso in GUIDES if unwrap(SZ[iso])[0] != iso or layout(unwrap(SZ[iso])[1]) != layout(js["drawn"].get(iso, "-"))]
results.append(ok(len(js["drawn"]) == len(GUIDES) and not bad,
                  "the stand-in is the drawn block (bookings known fine) on all %d guides, less what sizes nothing %s"
                  % (len(GUIDES), [(i, layout(unwrap(SZ[i])[1])[:160], layout(js["drawn"].get(i, ""))[:160]) for i in bad[:1]])))
bad = [iso for iso in GUIDES if layout(unwrap(SZ_NOB[iso])[1]) != layout(js["nob"].get(iso, "-"))]
results.append(ok(len(js["nob"]) == len(GUIDES) and not bad,
                  "and with no bookings (do not travel): no tours block in either, on all %d guides %s" % (len(GUIDES), bad[:4])))
jp = js["drawn"].get("JP", "")
results.append(ok(all(len(re.findall(r'<span class="actthumbslot" data-subj="[^"]+" data-place="[^"]+"></span>', js["drawn"].get(i, ""))) == 4
                      for i in GUIDES)
                  and all(SZ[i].count('<span class="actthumbslot"></span>') == 4 for i in GUIDES)
                  and "data-subj" not in "".join(SZ.values()) and "data-tip" not in "".join(SZ.values())
                  and js.get("ret") == "thumbs",
                  "every row has its photo slot, in both (the drawn one names its subject for the photo loader, the "
                  "stand-in nothing a script could act on), and renderActivity hands back the photos' promise"))
results.append(ok(all('class="guidetours"' in SZ[i] and "guidetours" not in SZ_NOB[i] for i in GUIDES)
                  and "What's in season" not in jp and "seasrow" not in jp and "actgrid" not in jp
                  and "What's in season" not in "".join(SZ.values()),
                  "the block is the things to do alone: What's in season left it (it goes under the weather chart)"))
# The heading alone at the top, the rest in .actbody: from 900px the heading
# shares its line with the trip and AI buttons (.actwrap's grid), the body
# runs full width under them; the stand-in the same.
TOP = re.compile(r'^<div class="besthead"><(?:h2|div class="gh2")>.*?</(?:h2|div)></div><div class="actbody">.*</div>$', re.S)
results.append(ok(all(TOP.match(layout(js["drawn"].get(i, ""))) and TOP.match(layout(unwrap(SZ[i])[1])) for i in GUIDES),
                  "both are the heading, then the rest of the block in .actbody (summary, chips, list, tours), on "
                  "all %d guides" % len(GUIDES)))
et = layout(unwrap(SZ["ET"])[1])
results.append(ok(et.count('<span class="muted zonemark">&nbsp;ⓘ</span>') >= 1
                  and '<h2>' not in SZ["JP"] and '<h3' not in SZ["JP"]
                  and SZ["JP"].startswith('<div class="gsizer" aria-hidden="true" data-nosnippet data-for="JP"><div class="besthead"><div class="gh2">Things to do in Japan</div></div>'),
                  "Ethiopia's marked places keep their ⓘ's room in the stand-in (unseen, no words); no h2 or h3 in "
                  "the served outline for a block that isn't drawn yet"))

# --- the tours button while bookings aren't known ------------------------------------------
w = js["wait"]
TAG_WAIT, TAG_HID = '<div class="guidetours" data-wait>', '<div class="guidetours" hidden>'
results.append(ok(w.get("withTours_ok", {}).get("tag") == TAG_WAIT and w["withTours_ok"]["did"] == ["hidden=false", "-data-wait"]
                  and w.get("withTours_dnt", {}).get("did") == ["remove"] and w.get("withTours_gone", {}).get("did") == []
                  and w["withTours_ok"]["asked"] == 1,
                  "the stand-in holds the tours button: drawn holding its room unseen (data-wait) until bookings are "
                  "known, then shown, or gone under \"do not travel\"; nothing once the reader moved on (%s)"
                  % {k: w.get(k) for k in ("withTours_ok", "withTours_dnt", "withTours_gone")}))
results.append(ok(w.get("noTours_ok", {}).get("tag") == TAG_HID and w["noTours_ok"]["did"] == ["hidden=false", "-data-wait"]
                  and w.get("noTours_dnt", {}).get("did") == ["remove"],
                  "a stand-in without it (the server knew no bookings): drawn hidden, taking no room, as before (%s)"
                  % {k: w.get(k) for k in ("noTours_ok", "noTours_dnt")}))
results.append(ok(w.get("inApp_ok", {}).get("tag") == TAG_WAIT and w.get("inApp_dnt", {}).get("did") == ["remove"],
                  "a guide opened in the app (no stand-in): its room held unseen too (%s)" % {k: w.get(k) for k in ("inApp_ok", "inApp_dnt")}))
results.append(ok(re.search(r"^\.guidetours\[data-wait\] \{ visibility: hidden; \}$", CSS, re.M) is not None
                  and not re.search(r"\.guidetours[^{]*\{[^}]*display", CSS),
                  "styles.css: a waiting tours block keeps its room unseen; nothing gives .guidetours a display that "
                  "would beat [hidden]"))

# --- the server: where the tours block is served ---------------------------------------------
import server  # noqa: E402
server._warm_watchouts = lambda iso: None
server._warm_popularity = lambda: None
server.flights.is_configured = lambda: False
server.watchouts.cached = lambda iso: {"iso": iso, "source": "Global Affairs Canada", "watchouts": [], "regional": []}
now = time.time()
server._adv_cache["us"] = (now, {"source_name": "U.S. State Department", "items": [
    {"iso": "TH", "level": "1", "summary": "Exercise normal precautions."},
    {"iso": "VE", "level": "4", "summary": "Do not travel."}]})
cases = {}
for iso, level, nob in (("TH", 1, False), ("TH", 4, False), ("TH", 1, True), ("VE", 2, False), ("JP", None, False),
                        ("ET", 3, False), ("AQ", None, False)):
    s = server._guide_sizers(iso, level, nob)
    cases[(iso, level, nob)] = ("GUIDE_ACTS" in s and s["GUIDE_ACTS"].startswith('<div class="gsizer"'),
                                'class="guidetours"' in s.get("GUIDE_ACTS", ""), bool(s.get("GUIDE_STAY")))
want = {("TH", 1, False): (True, True, True), ("TH", 4, False): (True, False, False), ("TH", 1, True): (True, False, False),
        ("VE", 2, False): (True, False, False), ("JP", None, False): (True, True, True),
        # Ethiopia (Level 3: stays and tours); Antarctica: no stay spots at all, tours as usual.
        ("ET", 3, False): (True, True, True), ("AQ", None, False): (True, True, False)}
results.append(ok(cases == want,
                  "the server serves the stand-in on every guide, its tours button by the stays' rule (none under the "
                  "server's or the US list's Level 4 or any government's do not travel; there regardless of stay "
                  "spots) %s" % {k: v for k, v in cases.items() if want.get(k) != v}))
results.append(ok(server._HTML_DEFAULTS.get("GUIDE_ACTS") == "",
                  "the token is empty by default (the homepage, a render whose stand-ins failed)"))
home = server._render_index(None).decode("utf-8")
page = server._render_index("TH").decode("utf-8")
m = re.search(r'<div id="actDetail" class="bestdetail">(.*?)</div>\s*<div id="guideAI" class="guideai">', page, re.S)
results.append(ok('<div id="actDetail" class="bestdetail"></div>' in home and "{{GUIDE_ACTS}}" not in home + page
                  and m is not None and m.group(1) == server._guide_sizers("TH", 1, False)["GUIDE_ACTS"],
                  "Thailand's page carries its stand-in in #actDetail, right before the trip and AI buttons; the "
                  "homepage's is empty"))
results.append(ok(re.search(r'<div id="guideHero" class="guidehero loading"></div>\s*(?:<!--.*?-->\s*)*'
                            r'<div class="actwrap">\s*<div id="actDetail" class="bestdetail">\{\{GUIDE_ACTS\}\}</div>\s*'
                            r'<div id="guideAI" class="guideai">\{\{GUIDE_AI\}\}</div>\s*</div>', HTML, re.S) is not None,
                  "index.html: right after the photos, #actDetail holding its token, then the trip and AI buttons "
                  "(.actwrap)"))

# --- styles.css: the photo slot, the two columns -------------------------------------------
CSS_NC = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)   # comments out


def rules(sel):
    """[(media or "", {prop: value})] for every rule whose selector list is exactly sel."""
    out = []
    pos = 0
    for mm in re.finditer(r"@media([^{]*)\{((?:[^{}]|\{[^{}]*\})*)\}", CSS_NC):
        for r_ in re.finditer(r"(?:^|\n)\s*([^{}\n][^{}]*?)\s*\{([^{}]*)\}", mm.group(2)):
            if r_.group(1).strip() == sel:
                out.append((mm.group(1).strip(), dict(re.findall(r"([\w-]+)\s*:\s*([^;]+);", r_.group(2)))))
    flat = re.sub(r"@media[^{]*\{(?:[^{}]|\{[^{}]*\})*\}", "", CSS_NC)
    for r_ in re.finditer(r"(?:^|\n)([^{}\n][^{}]*?)\s*\{([^{}]*)\}", flat):
        if r_.group(1).strip() == sel:
            out.append(("", dict(re.findall(r"([\w-]+)\s*:\s*([^;]+);", r_.group(2)))))
    return out


def sizes(sel):
    return sorted((m_, d_.get("width"), d_.get("height")) for m_, d_ in rules(sel) if "width" in d_ or "height" in d_)


slot, thumb = sizes(".actthumbslot"), sizes(".actthumb")
results.append(ok(slot == thumb and ("", "84px", "58px") in slot and ("(max-width: 560px)", "68px", "50px") in slot,
                  "thumb_slot_fixed: the photo's slot is the photo's size in every media range (%s; the photo %s)" % (slot, thumb)))
base = dict(next((d_ for m_, d_ in rules(".actthumbslot") if not m_), {}))
results.append(ok(base.get("flex") == "none" and base.get("border-radius") == "8px"
                  and base.get("background") == "color-mix(in srgb, var(--green) 10%, var(--soft))",
                  "an empty slot is a soft tint box, the photo's corners (%s)" % base))
results.append(ok(re.search(r"^\.actthumb \{[^}]*opacity: 0;[^}]*transition: opacity", CSS, re.M) is not None
                  and ".actthumb.in { opacity: 1; }" in CSS and "img.onload" in APP and 'img.classList.add("in")' in APP,
                  "the photo fades in over the tint once loaded"))
cols = [d_ for m_, d_ in rules(".actlist") if m_ == "(min-width: 900px)"]
results.append(ok(cols and cols[0].get("display") == "grid" and cols[0].get("grid-template-columns") == "1fr 1fr"
                  and not [m_ for m_, d_ in rules(".actlist") if m_ and m_ != "(min-width: 900px)" and "display" in d_],
                  "from 900px the rows run in two columns, in row order (%s)" % cols))
results.append(ok(not OUTSIDE, "nothing tried to reach another host %s" % OUTSIDE))

print("%d/%d passed" % (sum(bool(r) for r in results), len(results)))
raise SystemExit(0 if all(results) else 1)
