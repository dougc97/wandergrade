"""Canada's safety notes on the page when they are late, old or missing
(rounds 33 and 35): public/app.js run under jsc (scripts/appjs_harness.js) with a
clock and a fetch the test drives, and the server's stand-in
(fxtracker/guide_sizers.py). No network.

    /usr/bin/python3 scripts/test_watch_client.py

On 2026-12-23 Canada's per-country file hung for hours after a restart, for
some countries only. What it holds the code to:
  * the cap: What's in season, unseen from 900px while the advisory fills on
    the stylesheet's hold (styles.css, data-grow), waits SEASON_WAIT (4 s) at
    most, whichever of the notes, the health line and the advisories is late;
    the block keeps its held height (.filling) until they land, and then
    settles as before. In time, nothing changes and no timer is left;
  * another guide opened meanwhile clears the first one's timer and waits its
    own 4 s, and the first one's late answer doesn't end that wait;
  * when the late notes do land the block takes the height it takes in time:
    its own in the app, its hold's on the page's own guide (keepRoomInView);
  * a copy the server kept ("as_of") says so with its day after Canada's name,
    in the guide (both forms, and the closed fold under regional lines, which
    has no credit of its own), the Safety table's notes row and both AI
    prompts, never as a day later than the reader's own (as_of is the UTC
    day), and is read like a fresh one otherwise (marks, areas); an answer
    without it reads word for word as before;
  * while Canada's page hangs, a trip's notes are all in by the time its
    prompt is drawn (3 s): asked for together, and not behind the fares;
  * an answer that is the stand-in for a failure ("failed") is not kept for
    the visit, and the prompts ask again. The guide and the Safety table say
    so in one line, the same in both, with a link to Canada's own advisories
    (round 35: the guide said nothing, and the table "Could not load
    watchouts."), and so does a request that fails. The table asks again when
    the row is opened again, the guide when it is opened or shown again, and
    notes another reader on the page gets meanwhile replace the guide's line;
  * a country Canada has no page for says nothing in the guide and "No
    structured watchouts published for this country." in the table, asked for
    once; and says no more when its request fails (health.json, read from the
    same pages, lacks it too), unless that file isn't in hand;
  * the server's stand-in for the guide block reads as the block app.js draws,
    with as_of and without, this year's day and another's.
"""
import datetime, html, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
from fxtracker import watchouts as WO  # noqa: E402
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
CSS = open(P("public", "styles.css"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()
YEAR = datetime.date.today().year

NOTES = {   # as /api/watchouts answers (watchouts.from_feed)
    "source": "Global Affairs Canada", "link": "https://travel.gc.ca/destinations/x",
    "watchouts": [{"t": "Crime", "d": "Petty crime occurs."}, {"t": "Road safety", "d": "Roads are poor."}],
    "regional": [{"t": "Border with Y - Avoid all travel", "call": "Avoid all travel", "fp": "f1",
                  "line": "within 5 km of the border with Y", "full": "within 5 km of the border with Y",
                  "brief": "5 km from Y", "text": "Avoid all travel to within 5 km of the border with Y."}]}

# A clock the test moves (tick), /api/watchouts answered when it says, and the advisory block as an element that
# measures itself: 323px while .filling (its hold), 200px drawn, never under its min-height.
PRELUDE = r"""
var __now = 0, __tid = 0, __timers = {};
var setTimeout = function (f, ms) { __timers[++__tid] = { at: __now + (ms || 0), f: f }; return __tid; };
var clearTimeout = function (id) { delete __timers[id]; };
var __flush = async function () { for (var i = 0; i < 60; i++) await null; };
var tick = async function (ms) {
  var end = __now + ms;
  for (;;) {
    var id = Object.keys(__timers).filter(function (k) { return __timers[k].at <= end; })
      .sort(function (a, b) { return __timers[a].at - __timers[b].at || a - b; })[0];
    if (!id) break;
    var t = __timers[id]; delete __timers[id]; __now = Math.max(__now, t.at); t.f(); await __flush();
  }
  __now = end; await __flush();
};
"""

DRIVER = r"""
const N = __NOTES__, YEAR = __YEAR__;
const out = {};
const notes = (o) => Object.assign(JSON.parse(JSON.stringify(N)), o || {});
const none = (o) => Object.assign({ source: N.source, link: "", watchouts: [], regional: [] }, o || {});
let asked = [], answer = null;   // answer(iso): the reply, a promise of it, or a throw
getJSON = (u) => { const m = /^\/api\/watchouts\?iso=([A-Z-]+)$/.exec(u); if (!m) return new Promise(() => {});
  asked.push(m[1]); return Promise.resolve().then(() => answer(m[1])); };
const later = (w, ms) => new Promise((r) => setTimeout(() => r(w), ms));
const NEVER = new Promise(() => {});
advisories = { source: "us", items: [{ iso: "JO", level: 3, link: "https://travel.state.gov/x", summary: "Reconsider travel." },
  { iso: "PK", level: 3, link: "https://travel.state.gov/z", summary: "Reconsider travel." },
  { iso: "JP", level: 1, link: "https://travel.state.gov/y", summary: "Exercise normal precaution." }] };
ensureAdvisories = () => Promise.resolve(advisories);
const HEALTH = { c: { JO: { h: [], l: [] }, PK: { h: [], l: [] }, JP: { h: [], l: [] }, GB: { h: [], l: [] } }, w: {} };
health = HEALTH;
const realHealth = renderGuideHealth;
const fresh = () => { for (const k in _watchoutCache) delete _watchoutCache[k]; asked = []; for (const k in __timers) delete __timers[k]; };
// A guide's advisory block opened in the app (or the page's own with no stand-in: served).
const block = (iso, o) => {
  o = o || {};
  const h = __mkEl("guideSafety"); __els.guideSafety = h; __els.guideWatchouts = __mkEl("guideWatchouts");
  Object.defineProperty(h, "offsetHeight", { get: () => Math.max(parseFloat(h.style.minHeight) || 0,
    h.classList.contains("filling") ? 323 : 200) });
  h.getBoundingClientRect = () => { const x = h.offsetHeight; return { top: 300, bottom: 300 + x, height: x }; };
  h.firstChild = {}; window.__WGGC__ = o.served ? iso : "XX";
  return h;
};
const st = () => { const h = __els.guideSafety; return (h.dataset.grow ? "hidden" : "shown") + (h.classList.contains("filling") ? " held" : " settled"); };
const text = (s) => String(s).replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
(async () => {
  out.cap = typeof SEASON_WAIT === "number" ? SEASON_WAIT : null;
  // --- the cap -------------------------------------------------------------
  const watch = async (o) => {
    fresh(); block("JO", o); ccGuideIso = "JO"; answer = o.answer; const t0 = __now;
    renderGuideHealth = o.health || realHealth; ensureHealth = () => Promise.resolve(health);
    if (o.adv) ensureAdvisories = o.adv;
    if (o.noPage) health = { c: {}, w: {} };   // a country Canada has no page for
    const p = renderGuideSafety("JO"); let settled = false; if (p) p.then(() => { settled = true; });
    const seen = []; await __flush();
    for (const at of o.at) { await tick(t0 + at - __now); seen.push(at + " " + st()); }
    ensureAdvisories = () => Promise.resolve(advisories); renderGuideHealth = realHealth; health = HEALTH;
    return { seen, min: __els.guideSafety.style.minHeight || "", html: !__els.guideWatchouts.innerHTML ? "" : /couldn't be loaded/.test(__els.guideWatchouts.innerHTML) ? "line" : "notes",
      timers: Object.keys(__timers).length, settled };
  };
  out.watch = {
    inTime: await watch({ answer: () => later(notes(), 2000), at: [0, 1999, 2000, 4000, 9000] }),
    late: await watch({ answer: () => later(notes(), 8000), at: [0, 3999, 4000, 7999, 8000] }),
    never: await watch({ answer: () => NEVER, at: [0, 3999, 4000, 70000] }),
    failed: await watch({ answer: () => later(none({ failed: true }), 8000), at: [3999, 4000, 8000] }),
    failedServed: await watch({ answer: () => later(none({ failed: true }), 2000), served: 1, at: [1999, 2000, 9000] }),
    noPage: await watch({ answer: () => later(none({ failed: true }), 2000), noPage: 1, at: [1999, 2000] }),
    advisories: await watch({ answer: () => notes(), adv: () => NEVER, at: [3999, 4000, 70000] }),
    health: await watch({ answer: () => notes(), health: () => NEVER, at: [3999, 4000, 70000] }),
    served: await watch({ answer: () => later(notes(), 8000), served: 1, at: [3999, 4000, 7999, 8000] }),
  };
  // The block landing in less room than was held for it: 200px drawn in 323.
  const room = async (ms, served) => (await watch({ at: [ms], served, answer: () => later(notes(), ms) })).min;
  out.room = { inTime: await room(2000), late: await room(8000), servedInTime: await room(2000, 1), servedLate: await room(8000, 1) };
  // --- another guide opened meanwhile -----------------------------------------
  {
    fresh(); const seen = [];
    answer = (iso) => (iso === "JO" ? later(notes(), 5000) : NEVER);
    const t0 = __now, at = async (ms) => { await tick(t0 + ms - __now); seen.push(ms + " " + st() + " " + Object.keys(__timers).length); };
    block("JO"); ccGuideIso = "JO"; renderGuideSafety("JO"); await __flush(); await at(2000);
    block("PK"); ccGuideIso = "PK"; renderGuideSafety("PK"); await at(2001);
    await at(4000);   // Jordan's 4 s are up
    await at(5000);   // Jordan's notes land
    await at(5999); await at(6000);
    out.nav = { seen, painted: __els.guideWatchouts.innerHTML };
  }
  // --- the words: the guide block, both forms -----------------------------------
  const guide = async (iso, w) => { fresh(); block(iso); ccGuideIso = iso; answer = () => w; renderWatchouts(iso); await __flush();
    return __els.guideWatchouts.innerHTML; };
  const day = YEAR + "-01-01", old = (YEAR - 1) + "-12-30";
  out.guide = {};
  for (const [k, iso] of [["loud", "JO"], ["calm", "JP"]]) for (const [d, o] of [["fresh", {}], ["day", { as_of: day }], ["old", { as_of: old }]])
    out.guide[k + "." + d] = await guide(iso, notes(o));
  out.guide["fold.fresh"] = await guide("JP", notes({ regional: [] }));
  out.guide["fold.day"] = await guide("JP", notes({ regional: [], as_of: day }));
  out.guide.failed = await guide("JO", none({ failed: true })); out.guide.failedKept = "JO" in _watchoutCache;
  out.guide.failedMarks = zoneLive({ b: "x", fp: "y" }, _watchoutCache.JO);
  // --- the line for notes that didn't load --------------------------------------
  const put = () => __els.guideWatchouts.innerHTML, bad = () => none({ failed: true });
  const line = out.line = { calm: await guide("JP", bad()), link: await guide("JO", none({ failed: true, link: N.link })),
    england: await guide("GB-ENG", bad()), noPage: await guide("CA", bad()), empty: await guide("CA", none()) };
  const opened = async (iso, a) => { fresh(); block(iso); ccGuideIso = iso; answer = a; renderWatchouts(iso); await __flush(); return put(); };
  line.error = await opened("JO", () => { throw new Error("503"); });
  health = null; ensureHealth = () => Promise.resolve(null);
  line.unknown = await opened("CA", bad);
  ensureHealth = () => Promise.resolve(health = HEALTH);
  line.afterHealth = await opened("CA", bad);   // asked for before the line is drawn, not after
  ensureHealth = () => Promise.resolve(health);
  // Another reader on the page (a prompt, the table) gets them: they take the line's place, without a request of the guide's own.
  await opened("JO", bad); answer = () => notes(); await watchoutsFor("PK"); await __flush(); line.other = [put(), asked.length];
  await watchoutsFor("JO"); await __flush(); line.replaced = [put(), asked.length];
  // ... and an answer that there are none takes it away.
  await opened("JO", bad); answer = () => none(); await watchoutsFor("JO"); await __flush(); line.cleared = put();
  // The guide's own request failing after another reader's was answered: the notes stay.
  { let n = 0; fresh(); block("JO"); ccGuideIso = "JO"; answer = () => (n++ ? notes() : later(bad(), 500));
    renderWatchouts("JO"); await __flush(); await watchoutsFor("JO"); await tick(600); line.lateFail = [put(), asked.length]; }
  // The guide shown again (activateTab): asked for once more, the line up until the answer; not when it has them.
  await opened("JO", bad); retryWatchouts(); await __flush(); line.again = [put(), asked.length];
  answer = () => later(notes(), 500); retryWatchouts(); await __flush(); line.waiting = put(); await tick(600);
  line.back = put(); line.mark = __els.guideWatchouts.dataset.failed || ""; retryWatchouts(); await __flush(); line.askedBack = asked.length;
  // A kept copy's blocks carry their fingerprints: the avoid-zone marks are read against it as against a fresh one.
  await guide("JO", notes({ as_of: day })); const T0 = N.regional[0].t;
  out.marks = [["f1", T0], ["f2", T0], ["f1", "Another block"]].map(([fp, b]) => zoneLive({ b, fp }, _watchoutCache.JO));
  out.areas = avoidAreas(_watchoutCache.JO, 0);
  // The reader's own day, however far ahead the server's UTC one is.
  const n = new Date(), iso = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  const at = (k) => iso(new Date(n.getFullYear(), n.getMonth(), n.getDate() + k));
  out.days = { tomorrow: woAsOf({ as_of: at(1) }), today: woAsOf({ as_of: at(0) }), yesterday: woAsOf({ as_of: at(-1) }),
    want: [fmtDayShort(at(0)), fmtDayShort(at(-1))] };
  // --- the Safety table's notes row --------------------------------------------
  let click = null;
  __els.advRows = __mkEl("advRows"); __els.advRows.addEventListener = (t, f) => { if (t === "click") click = f; };
  wireWatchoutRows();
  const row = { nextElementSibling: null, insertAdjacentElement: (w, el) => { row.nextElementSibling = el; } };
  const btn = { dataset: { iso: "JO" }, closest: (q) => (q === "tr" ? row : btn), setAttribute: () => {} };
  const open = async () => { row.nextElementSibling = null; await click({ target: btn, stopPropagation: () => {} }); await __flush();
    return row.nextElementSibling.innerHTML; };
  const table = async (w) => { fresh(); answer = () => { if (w === "error") throw new Error("500"); return w; };
    const a = await open(), b = await open(); return { a, b, asked: asked.length, kept: "JO" in _watchoutCache }; };
  out.table = { fresh: await table(notes()), day: await table(notes({ as_of: day })), none: await table(none()),
    failed: await table(none({ failed: true })), error: await table("error") };
  btn.dataset.iso = "CA"; out.table.noPage = await table(none({ failed: true })); btn.dataset.iso = "JO";
  // The answer comes back: the row has it on the next open.
  fresh(); answer = () => none({ failed: true }); const was = await open(); answer = () => notes(); out.table.back = [was, await open()];
  // --- the AI prompts ------------------------------------------------------------
  const gather = async (map) => { fresh(); answer = (iso) => map[iso]; for (const iso in map) await watchoutsFor(iso).catch(() => {}); return asked.length; };
  const head = (p) => p.split("\n").filter((l) => /^AVOID-TRAVEL/.test(l)).join("\n");
  const trip = (isos) => { _trip = new Set(isos); return head(buildTripAIPrompt()); };
  out.ai = {};
  await gather({ JO: notes(), PK: notes() }); out.ai.fresh = [head(buildCountryAIPrompt("JO")), trip(["JO", "PK"])];
  const star = notes(); star.regional[0].full = star.regional[0].brief = "Z*";
  await gather({ JO: star }); out.ai.star = [head(buildCountryAIPrompt("JO")), trip(["JO"])];
  await gather({ JO: Object.assign(notes(star), { as_of: day }) }); out.ai.starDay = [head(buildCountryAIPrompt("JO")), trip(["JO"])];
  await gather({ JO: notes({ as_of: day }), PK: notes({ as_of: day }) }); out.ai.day = [head(buildCountryAIPrompt("JO")), trip(["JO", "PK"])];
  await gather({ JO: notes({ as_of: day }), PK: notes() }); out.ai.mixed = trip(["JO", "PK"]);
  await gather({ JO: notes({ as_of: day }), PK: notes({ as_of: old }) }); out.ai.two = trip(["JO", "PK"]);
  await gather({ JO: notes(), JP: none({ as_of: day }) }); out.ai.silent = trip(["JO", "JP"]);
  await gather({ JO: none({ failed: true }) }); out.ai.failed = [head(buildCountryAIPrompt("JO")), "JO" in _watchoutCache];
  await watchoutsFor("JO"); out.ai.failedAsked = asked.length;
  // A slow connection: each answer 2.5 s after it was asked for; the fares never come.
  { fresh(); answer = () => later(notes({ as_of: day }), 2500); const isos = ["PE", "PA", "KE", "MA", "ET", "JO"], t0 = __now;
    aiGather(isos); await __flush(); await tick(t0 + 2900 - __now); out.ai.hang = isos.filter((i) => _watchoutCache[i]); out.ai.hangHead = trip(isos); }
  print(JSON.stringify(out));
})().catch((e) => print(JSON.stringify({ error: String(e) + " " + String(e && e.stack) })));
"""
with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "run.js")
    open(sp, "w", encoding="utf-8").write(HARNESS + PRELUDE + APP + "\n"
                                         + DRIVER.replace("__NOTES__", json.dumps(NOTES)).replace("__YEAR__", str(YEAR))
                                         )
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-900:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" in js:
    print("\n%d/%d passed" % (sum(map(bool, results)), len(results)))
    sys.exit(1)

# --- the cap ------------------------------------------------------------------
W = js["watch"]
results.append(ok(js["cap"] == 4000 and '.guidegrid:has(#guideSafety[data-grow].filling) > #guideSeason { visibility: hidden; }' in CSS,
                  "What's in season waits for the advisory block at most 4 s (%s ms), by dropping the mark the stylesheet hides it by" % js["cap"]))
results.append(ok(APP.count("await capWait(all, 3000);") == 2 and WO.GIVE_UP * 1000 > js["cap"],
                  "the AI panels wait 3 s; only a country the server has no copy of can take longer (watchouts.GIVE_UP %s s)" % WO.GIVE_UP))
results.append(ok(W["inTime"] == {"seen": ["0 hidden held", "1999 hidden held", "2000 shown settled", "4000 shown settled", "9000 shown settled"],
                                  "min": "", "html": "notes", "timers": 0, "settled": True},
                  "notes in time: unseen until the block has filled, as before, and no timer left (%s)" % W["inTime"]))
results.append(ok(W["late"]["seen"] == ["0 hidden held", "3999 hidden held", "4000 shown held", "7999 shown held", "8000 shown settled"]
                  and W["late"]["html"] == "notes" and W["late"]["timers"] == 0,
                  "notes at 8 s: on show at 4 s with the block still held, and the block settles when they land (%s)" % W["late"]))
results.append(ok(W["never"]["seen"] == ["0 hidden held", "3999 hidden held", "4000 shown held", "70000 shown held"],
                  "notes that never land: on show at 4 s, the block's room held (%s)" % W["never"]["seen"]))
results.append(ok(W["failed"]["seen"] == ["3999 hidden held", "4000 shown held", "8000 shown settled"] and W["failed"]["html"] == "line"
                  and W["failed"]["min"] == "323px",
                  "a failed answer at 8 s: the same, the guide says so, and the room held for the notes stays (%s)" % W["failed"]))
results.append(ok(W["failedServed"]["seen"] == ["1999 hidden held", "2000 shown settled", "9000 shown settled"]
                  and W["failedServed"]["html"] == "line" and W["failedServed"]["min"] == "323px" and W["failedServed"]["settled"],
                  "a failed answer on the page's own guide: the same (%s)" % W["failedServed"]))
results.append(ok(W["noPage"] == {"seen": ["1999 hidden held", "2000 shown settled"], "min": "", "html": "", "timers": 0, "settled": True},
                  "a failed answer for a country Canada has no page for: no line, and no room left empty for one (%s)" % W["noPage"]))
results.append(ok(all(W[k]["seen"] == ["3999 hidden held", "4000 shown held", "70000 shown held"] for k in ("advisories", "health")),
                  "the advisories or the health line never landing: the same (%s, %s)" % (W["advisories"]["seen"], W["health"]["seen"])))
results.append(ok(W["served"]["seen"] == ["3999 hidden held", "4000 shown held", "7999 shown held", "8000 shown settled"] and W["served"]["settled"],
                  "the page's own guide served without its stand-in: the same, and the crawler block's room still waits "
                  "for the block (renderGuideSafety's promise) (%s)" % W["served"]))
R = js["room"]
results.append(ok(R == {"inTime": "", "late": "", "servedInTime": "323px", "servedLate": "323px"},
                  "late as in time, a guide opened in the app then takes its own height, and the page's own keeps its room (%s)" % R))
results.append(ok(js["nav"]["seen"] == ["2000 hidden held 2", "2001 hidden held 2", "4000 hidden held 2", "5000 hidden held 1",
                                        "5999 hidden held 1", "6000 shown held 0"] and not js["nav"]["painted"],
                  "another guide opened at 2 s: the first one's timer is cleared, its late notes neither show nor end the "
                  "wait, and the second waits its own 4 s (%s)" % js["nav"]["seen"]))

# --- the words -----------------------------------------------------------------
G = js["guide"]
LINK = '<a href="https://travel.gc.ca/destinations/x" target="_blank" rel="noopener">details ↗</a>'
note = lambda s: '<span class="muted">(per Global Affairs Canada%s — %s)</span>' % (s, LINK)
D, O = ", as of 1 Jan", ", as of 30 Dec %d" % (YEAR - 1)
results.append(ok(G["loud.fresh"].startswith('<span class="wohead">Safety notes ' + note("") + "</span><span class=\"wochips\">")
                  and G["calm.fresh"].startswith('<span class="wohead">Regional advice ' + note("") + '</span><span class="woreg">')
                  and G["fold.fresh"].startswith('<details class="wofold"><summary>🧭 Safety notes (2) ' + note("") + "</summary>"),
                  "the guide without as_of: Canada's source note as it was, in all three forms"))
FOLD = "<summary>🧭 Safety notes (2)%s</summary>"
results.append(ok(all(G[k + "." + d] == G[k + ".fresh"].replace(note(""), note(s)).replace(FOLD % "", FOLD % s)
                      for k in ("loud", "calm") for d, s in (("day", D), ("old", O))) and FOLD % "" in G["calm.fresh"] and FOLD % D in G["calm.day"]
                  and G["fold.day"] == G["fold.fresh"].replace(note(""), note(D)),
                  "with as_of: \"%s\" after Canada's name (the year only when it isn't this one: \"%s\") and on the fold under "
                  "regional lines, and nothing else changes" % (D, O)))
DAYS = js["days"]
results.append(ok([DAYS["tomorrow"], DAYS["today"], DAYS["yesterday"]] == [", as of " + DAYS["want"][i] for i in (0, 0, 1)],
                  "never a day later than the reader's own (%s)" % DAYS))
FAIL = ('<span class="advsrcnote">Canada\'s safety notes couldn\'t be loaded. Read them at '
        '<a href="%s" target="_blank" rel="noopener">travel.gc.ca ↗</a></span>')
MISSED = FAIL % "https://travel.gc.ca/travelling/advisories"
L = js["line"]
results.append(ok(G["failed"] == MISSED and G["failedKept"] is False and G["failedMarks"] is True,
                  "a failed answer: the guide says so in one line, nothing is kept, and the avoid-zone marks stay up (%s)" % G["failed"]))
results.append(ok(L["calm"] == L["error"] == L["england"] == MISSED and L["link"] == FAIL % NOTES["link"],
                  "the same at Level 1, for a request that fails and for England (the UK's page), and Canada's own page when the answer names it"))
results.append(ok(L["noPage"] == L["empty"] == L["afterHealth"] == "" and L["unknown"] == MISSED,
                  "a country Canada has no page for: nothing, answered or not; the line only while health.json isn't in hand to say so"))
results.append(ok(L["other"] == [MISSED, 2] and L["replaced"] == [G["loud.fresh"], 3] and L["cleared"] == "",
                  "notes another reader on the page gets take the line's place, another country's don't, and an answer without any clears it"))
results.append(ok(L["lateFail"] == [G["loud.fresh"], 2], "the guide's own request failing after that leaves the notes up"))
results.append(ok(L["again"] == [MISSED, 2] and L["waiting"] == MISSED and L["back"] == G["loud.fresh"] and L["mark"] == "" and L["askedBack"] == 3,
                  "the guide shown again asks once more, the line up until the notes land, and neither asks nor redraws once it has them"))
results.append(ok("{ syncGuideMonth(); retryWatchouts(); }" in APP, "activateTab asks when it shows a guide already drawn"))
results.append(ok(js["marks"] == [True, False, False]
                  and js["areas"] == [{"call": "Avoid all travel", "text": "within 5 km of the border with Y"}],
                  "a kept copy is read like a fresh one: the avoid-zone marks by its fingerprints, the prompts' areas (%s)" % js["marks"]))
T = js["table"]
cred = lambda s: ('<span class="advsrcnote">Per Global Affairs Canada%s — <a class="farelink" href="https://travel.gc.ca/destinations/x" '
                  'target="_blank" rel="noopener">details&nbsp;<span class="ext">↗</span></a></span></td>' % s)
NONE = '<span class="muted">No structured watchouts published for this country.</span></td>'
results.append(ok(T["fresh"]["a"].endswith(cred("")) and T["day"]["a"] == T["fresh"]["a"].replace(cred(""), cred(D))
                  and T["fresh"]["asked"] == 1 and T["fresh"]["b"] == T["fresh"]["a"] and T["day"]["kept"],
                  "the Safety table's notes row: the credit as it was, and with as_of \"Per Global Affairs Canada%s\"; asked once a visit" % D))
results.append(ok(T["failed"]["a"].endswith(MISSED + "</td>") and T["failed"]["asked"] == 2 and not T["failed"]["kept"]
                  and T["error"]["a"] == T["failed"]["a"] and T["error"]["asked"] == 2 and "Could not load watchouts" not in APP,
                  "a failed answer or request: the guide's line, word for word, not kept, and asked for again when the row is opened again (%s asked)"
                  % T["failed"]["asked"]))
results.append(ok(T["none"]["a"].endswith(NONE) and T["none"]["asked"] == 1 and T["noPage"]["a"].endswith(NONE),
                  "a country Canada has no page for: \"%s\", asked once, and the same when its request fails" % re.sub("<[^>]+>", "", NONE)))
results.append(ok(MISSED in T["back"][0] and "within 5 km of the border with Y" in T["back"][1],
                  "once Canada answers again, the row has its notes on the next open"))
A = js["ai"]
H = lambda s: "AVOID-TRAVEL AREAS (Global Affairs Canada%s):" % s
results.append(ok(A["fresh"] == [H(""), H("")] and A["star"] == [H("; * = parts excepted")] * 2,
                  "the AI prompts' heading without as_of, as it was (%s %s)" % (A["fresh"], A["star"])))
results.append(ok(A["day"] == [H(D), H(D)] and A["starDay"] == [H(D + "; * = parts excepted")] * 2,
                  "with as_of, both prompts say its day (%s %s)" % (A["day"], A["starDay"])))
results.append(ok(A["mixed"] == H("; as of 1 Jan for Jordan") and A["two"] == H("; as of 1 Jan for Jordan; as of 30 Dec %d for Pakistan" % (YEAR - 1)),
                  "a trip whose countries' notes differ in age names whose are old (%s | %s)" % (A["mixed"], A["two"])))
results.append(ok(A["silent"] == H(""), "a country with no avoid-travel areas adds no day to the heading (%s)" % A["silent"]))
results.append(ok(len(A["hang"]) == 6 and A["hangHead"] == H(D),
                  "Canada's page hanging: all six of a trip's countries have their notes before its prompt is drawn at 3 s (%s)" % " ".join(A["hang"])))
results.append(ok(A["failed"] == ["", False] and A["failedAsked"] == 2, "a failed answer isn't kept for the prompts either: asked for again (%s)" % A["failed"]))

# --- the server's stand-in ------------------------------------------------------
from fxtracker import guide_sizers as GS  # noqa: E402
plain = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()
seen = {}
for k, lvl, w in (("loud", 3, NOTES), ("calm", 1, NOTES), ("fold", 1, dict(NOTES, regional=[]))):
    for d, day in (("fresh", None), ("day", "%d-01-01" % YEAR), ("old", "%d-12-30" % (YEAR - 1))):
        if k + "." + d not in G:
            continue
        srv = GS._watchouts(dict(w, **({"as_of": day} if day else {})), lvl)
        drawn = re.sub(r'(</summary>).*', r"\1</details>", G[k + "." + d]) if k != "loud" else G[k + "." + d]
        seen[k + "." + d] = plain(srv) == plain(drawn) and plain(srv)
results.append(ok(len(seen) == 8 and all(seen.values()), "the server's stand-in reads as the block app.js draws, with as_of and without (%s)"
                  % {k: bool(v) for k, v in seen.items()}))
results.append(ok(", as of 1 Jan" in GS.safety("JO", {"JO": {"iso": "JO", "level": 3, "link": "x"}}, "U.S. State Department",
                                               dict(NOTES, as_of="%d-01-01" % YEAR), None, datetime.date(YEAR, 2, 4))
                  and ", as of 1 Jan %d" % YEAR in GS.safety("JO", {"JO": {"iso": "JO", "level": 3, "link": "x"}}, "U.S. State Department",
                                                            dict(NOTES, as_of="%d-01-01" % YEAR), None, datetime.date(YEAR + 1, 1, 4)),
                  "guide_sizers.safety dates it against the day it is rendered (the year once it isn't that one)"))

print("\n%d/%d passed" % (sum(bool(x) for x in results), len(results)))
sys.exit(0 if all(results) else 1)
