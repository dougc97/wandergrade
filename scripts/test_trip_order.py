"""The Trip tab's route (round 16): public/app.js tripLegMatrix /
tripBestOrder / tripTotals / tripFallbackFit / tripLegsURL, run under jsc
(scripts/appjs_harness.js) with public/world.geojson loaded.

    /usr/bin/python3 scripts/test_trip_order.py

What it holds the code to:
  * the leg model (home = index 0): a real leg between trip countries is
    /api/trip-legs' round-trip fare halved with its own flight time; a
    reverse row counts the same; a missing pair is estimated from the
    distance between countryCentroids() with the regional fit, halved, never
    under USD 50 a round trip, minutes = km / 800 * 60 + 120; home legs come
    from the reader's own fares (homeFares); a real fare with no flight time
    keeps the fare and estimates the minutes; no fit at all prices no
    estimated leg (fareOk false);
  * England and the UK (GUIDE_PARENT) on one trip are no flight (0, 0), a
    microstate (Monaco) gets finite legs, every stop once
    (parent_and_tiny_stops);
  * the order: Cheapest and Quickest are the brute-force optimum on 200
    random asymmetric matrices (2-7 stops); Best overall minimises
    fare/bestFare + minutes/bestMinutes; a matrix where Cheapest and Quickest
    disagree gives two orders; one stop is [0], none []; ties keep the input
    order; no fit orders Cheapest by time;
  * big trips (big_trip_fast): 12 stops (nearest neighbour + 2-opt) and 10
    (exact) each order in under 50 ms under jsc in every mode, 40 and 60
    stops too (Best overall, 90 under 100 ms), and the heuristic stays within
    1% of the exact order on average on distance-like 12-stop trips; an
    order worked out is kept for the redraws that follow (memo: no solve
    again until the trip, mode or data change);
  * an emptied trip (Clear, the last x) drops "Your order": the next trip
    is put in the recommended order;
  * tripTotals sums home -> stops -> home and says when any of it is
    estimated; tripFallbackFit is the reader's long-haul fit (8+ rows);
    tripLegsURL asks for at most 12 countries, the same 12 whatever the order;
  * the Trip UI's pure parts (Task 5): the order modes and where they are
    kept (a shared trip's on screen only), a move by hand, the leg and
    totals wording (≈ once, the home flag, no flight inside one country),
    the switch / handle / leg markup, no reorder under a drag or in Your
    order, and index.html's stand-in and the styles that keep it all from
    shifting the page;
  * the route's globe (Task 6), its model and maths: tripGlobeUpdate turns
    the list as drawn into an arc per flight (home -> stops -> home, dashed
    where the leg is estimated) and a marker per place: England and the UK
    on one trip are one marker ("1,2") and no arc, Monaco a marker of its
    own, nothing NaN (Review Focus 1); tgFit centres the view on the places
    (a European trip from the UK zoomed in, a long haul the whole Earth);
    tgSpread parts overlapping markers and leaves home where it is; tgWrap
    keeps a turned longitude within -180..180; the stand-in and styles give
    the globe a fixed box (pan-y, never under a row's handle's own rule).
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
P = lambda *a: os.path.join(ROOT, *a)
APP = open(P("public", "app.js"), encoding="utf-8").read()
HARNESS = open(P("scripts", "appjs_harness.js"), encoding="utf-8").read()

DRIVER = r"""
worldGeo = JSON.parse(read(WORLD_PATH));
const out = {};
const T = (name, f) => { try { out[name] = f(); } catch (e) { out[name] = { error: String(e && e.stack || e) }; } };
let seed = 11;
const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
const perms = (k) => { const res = []; const a = [...Array(k).keys()];
  const go = (i) => { if (i === k) { res.push(a.slice()); return; }
    for (let j = i; j < k; j++) { [a[i], a[j]] = [a[j], a[i]]; go(i + 1); [a[i], a[j]] = [a[j], a[i]]; } };
  go(0); return res; };
const tot = (M, ord) => { let s = M[0][ord[0] + 1]; for (let i = 1; i < ord.length; i++) s += M[ord[i - 1] + 1][ord[i] + 1]; return s + M[ord[ord.length - 1] + 1][0]; };
const isPerm = (o, k) => Array.isArray(o) && o.length === k && new Set(o).size === k && o.every((x) => Number.isInteger(x) && x >= 0 && x < k);
const randM = (k) => { const n = k + 1, F = [], Mi = [], R = [];
  for (let i = 0; i < n; i++) { F.push([]); Mi.push([]); R.push([]);
    for (let j = 0; j < n; j++) { F[i].push(i === j ? 0 : Math.round(20 + rnd() * 600)); Mi[i].push(i === j ? 0 : Math.round(60 + rnd() * 900)); R[i].push(true); } }
  return { n, fare: F, min: Mi, real: R, realMin: R, fareOk: true }; };

T("brute", () => {
  const bad = []; let cases = 0;
  for (let c = 0; c < 200; c++) {
    const k = 2 + (c % 6), m = randM(k), P = perms(k);
    for (const mode of ["cheap", "quick"]) {
      const M = mode === "cheap" ? m.fare : m.min, o = tripBestOrder(m, mode);
      const want = Math.min(...P.map((p) => tot(M, p)));
      cases++;
      if (!isPerm(o, k) || Math.abs(tot(M, o) - want) > 1e-6) bad.push({ k, mode, o, got: isPerm(o, k) ? tot(M, o) : null, want });
    }
    if (c % 4 === 0) {
      const bf = Math.min(...P.map((p) => tot(m.fare, p))), bm = Math.min(...P.map((p) => tot(m.min, p)));
      const sc = (p) => tot(m.fare, p) / bf + tot(m.min, p) / bm;
      const want = Math.min(...P.map(sc)), o = tripBestOrder(m, "best");
      cases++;
      if (!isPerm(o, k) || Math.abs(sc(o) - want) > 1e-9) bad.push({ k, mode: "best", o, got: isPerm(o, k) ? sc(o) : null, want });
    }
  }
  return { cases, bad: bad.slice(0, 3), nbad: bad.length };
});
T("three", () => {
  // home 0; stops 1,2,3. Cheap: 0->3->2->1->0 (a cheap but slow loop); quick: 0->1->2->3->0.
  const F = [[0, 300, 300, 100], [100, 0, 300, 300], [300, 100, 0, 300], [300, 300, 100, 0]];
  const Mi = [[0, 100, 900, 900], [900, 0, 100, 900], [900, 900, 0, 100], [100, 900, 900, 0]];
  const R = F.map((r) => r.map(() => true));
  const m = { n: 4, fare: F, min: Mi, real: R, realMin: R, fareOk: true };
  const P = perms(3);
  const bf = Math.min(...P.map((p) => tot(F, p))), bm = Math.min(...P.map((p) => tot(Mi, p)));
  const sc = (p) => tot(F, p) / bf + tot(Mi, p) / bm;
  const bestWant = P.filter((p) => Math.abs(sc(p) - Math.min(...P.map(sc))) < 1e-9);
  return { cheap: tripBestOrder(m, "cheap"), quick: tripBestOrder(m, "quick"), best: tripBestOrder(m, "best"),
           bestWant, cheapTot: tot(F, tripBestOrder(m, "cheap")), bf, quickTot: tot(Mi, tripBestOrder(m, "quick")), bm };
});
T("small", () => {
  const one = { n: 2, fare: [[0, 5], [5, 0]], min: [[0, 9], [9, 0]], real: [[true, true], [true, true]], realMin: [[true, true], [true, true]], fareOk: true };
  const none = { n: 1, fare: [[0]], min: [[0]], real: [[true]], realMin: [[true]], fareOk: true };
  return { one: ["best", "cheap", "quick"].map((md) => tripBestOrder(one, md)), none: tripBestOrder(none, "best") };
});
T("ties", () => {
  const k = 5, n = k + 1, eq = [...Array(n)].map((_, i) => [...Array(n)].map((_, j) => (i === j ? 0 : 100)));
  const R = eq.map((r) => r.map(() => true));
  const flat = { n, fare: eq, min: eq, real: R, realMin: R, fareOk: true };
  // symmetric: a route and its reverse cost the same; the input order (1,2,3 along a line) is optimal
  const pos = [0, 1, 2, 3];
  const S = pos.map((a) => pos.map((b) => Math.abs(a - b) * 70 + (a === b ? 0 : 10)));
  const R2 = S.map((r) => r.map(() => true));
  const line = { n: 4, fare: S, min: S, real: R2, realMin: R2, fareOk: true };
  // big symmetric (12 stops, heuristic path): a ring already in its best order stays as it is
  const kk = 12, ring = [...Array(kk + 1)].map((_, i) => [Math.cos(i / (kk + 1) * 2 * Math.PI), Math.sin(i / (kk + 1) * 2 * Math.PI)]);
  const D = ring.map((a) => ring.map((b) => Math.round(Math.hypot(a[0] - b[0], a[1] - b[1]) * 1000)));
  const R3 = D.map((r) => r.map(() => true));
  const big = { n: kk + 1, fare: D, min: D, real: R3, realMin: R3, fareOk: true };
  return { flat: ["best", "cheap", "quick"].map((md) => tripBestOrder(flat, md)), line: ["best", "cheap", "quick"].map((md) => tripBestOrder(line, md)),
           big: tripBestOrder(big, "cheap") };
});
const FIT = { a: -10.06, b: 0.1116, n: 40 };
T("matrix", () => {
  const C = countryCentroids();
  const legs = { legs: { TH: { VN: { fare: 120, basis: "month", dur: 95, stops: 0 } }, KH: { TH: { fare: 90, basis: "avg", dur: 70, stops: 0, rev: true } },
                         VN: { KH: { fare: 140, basis: "avg", dur: null, stops: 1 } } }, fit: FIT, pending: [] };
  const hf = { TH: { to: 300, back: 310, basis: "month", dur: 1100 }, VN: { to: 280, back: 280, basis: "avg", dur: null } };
  const m = tripLegMatrix(["TH", "VN", "KH"], "US", legs, hf);
  const km = (a, b) => distKm(C[a], C[b]);
  return { n: m.n, fare: m.fare, min: m.min, real: m.real, realMin: m.realMin, fareOk: m.fareOk,
           kmVNTH: km("VN", "TH"), kmUSKH: km("US", "KH"), kmKHVN: km("KH", "VN") };
});
T("floor", () => {
  const m = tripLegMatrix(["BE", "LU"], "US", { legs: {}, fit: FIT }, {});
  return { fare: m.fare[1][2], km: distKm(countryCentroids().BE, countryCentroids().LU), real: m.real[1][2] };
});
T("nofit", () => {
  const m = tripLegMatrix(["PT", "MA", "ES"], "US", { legs: {}, fit: { a: null, b: null, n: 3 } }, { PT: { to: 250, back: 250, basis: "avg", dur: 420 } });
  const finiteMin = m.min.every((r) => r.every((v) => Number.isFinite(v)));
  return { fareOk: m.fareOk, ptHome: [m.fare[0][1], m.fare[1][0]], est: m.fare[1][2], finiteMin,
           cheap: tripBestOrder(m, "cheap"), quick: tripBestOrder(m, "quick"), best: tripBestOrder(m, "best"),
           totals: tripTotals(m, [0, 1, 2]) };
});
T("badfit", () => {
  // a fit whose slope isn't positive is no fit
  const m = tripLegMatrix(["PT", "MA"], "US", { legs: {}, fit: { a: 300, b: -0.01, n: 50 } }, {});
  return m.fareOk;
});
T("parent_and_tiny_stops", () => {
  const isos = ["GB-ENG", "GB", "MC"];
  const m = tripLegMatrix(isos, "US", { legs: {}, fit: { a: 30, b: 0.09, n: 44 } }, {});
  const finite = [m.fare, m.min].every((M) => M.length === 4 && M.every((r) => r.length === 4 && r.every((v) => Number.isFinite(v))));
  const orders = ["best", "cheap", "quick"].map((md) => tripBestOrder(m, md));
  // the same with the UK as home (a UK reader with England on the trip)
  const m2 = tripLegMatrix(["GB-ENG", "FR"], "GB", { legs: {}, fit: { a: 30, b: 0.09, n: 44 } }, { FR: { to: 60, back: 60, basis: "avg", dur: 75 } });
  return { finite, engGb: [m.fare[1][2], m.min[1][2], m.fare[2][1], m.min[2][1]], mc: [m.fare[0][3], m.min[0][3], m.fare[3][1]],
           orders, perm: orders.every((o) => isPerm(o, 3)), home: [m2.fare[0][1], m2.min[0][1], m2.fare[1][0]],
           totals: tripTotals(m, orders[0]) };
});
T("unknown_place", () => {
  // a code with no shape on the map at all: finite legs all the same, every stop once
  const m = tripLegMatrix(["ZZ", "FR", "IT"], "US", { legs: {}, fit: FIT }, {});
  return { finite: [m.fare, m.min].every((M) => M.every((r) => r.every((v) => Number.isFinite(v)))), order: tripBestOrder(m, "best") };
});
T("big_trip_fast", () => {
  const res = {};
  for (const k of [10, 12]) {
    const m = randM(k), r = {};
    for (const mode of ["best", "cheap", "quick"]) {
      let worst = 0, o = null;
      for (let rep = 0; rep < 3; rep++) { const t0 = Date.now(); o = tripBestOrder(m, mode); worst = Math.max(worst, Date.now() - t0); }
      r[mode] = { ms: worst, perm: isPerm(o, k) };
    }
    res[k] = r;
  }
  // the wishlist seed can add dozens: 40, 60 and 90 stops, Best overall (three solves)
  for (const k of [40, 60, 90]) {
    const mk = randM(k);
    let worst = 0, o = null;
    for (let rep = 0; rep < 2; rep++) { const t0 = Date.now(); o = tripBestOrder(mk, "best"); worst = Math.max(worst, Date.now() - t0); }
    res[k] = { ms: worst, perm: isPerm(o, k) };
  }
  // the heuristic is no worse than nearest neighbour alone on the 12-stop trip
  const m12 = randM(12), nn = [];
  { const left = new Set([...Array(12).keys()]); let cur = 0;
    while (left.size) { let bj = -1; for (const j of left) if (bj < 0 || m12.fare[cur][j + 1] < m12.fare[cur][bj + 1]) bj = j; nn.push(bj); left.delete(bj); cur = bj + 1; } }
  res.vsNN = [tot(m12.fare, tripBestOrder(m12, "cheap")), tot(m12.fare, nn)];
  // against the exact optimum (the test's own DP) on 20 distance-like 12-stop trips
  const exact = (M, k) => { const full = (1 << k) - 1, g = new Float64Array((full + 1) * k);
    for (let j = 0; j < k; j++) g[j] = M[j + 1][0];
    for (let mask = 1; mask <= full; mask++) for (let j = 0; j < k; j++) { if (mask & (1 << j)) continue; let v = Infinity;
      for (let i = 0; i < k; i++) if (mask & (1 << i)) v = Math.min(v, M[j + 1][i + 1] + g[(mask ^ (1 << i)) * k + i]); g[mask * k + j] = v; }
    let b = Infinity; for (let j = 0; j < k; j++) b = Math.min(b, M[0][j + 1] + g[(full ^ (1 << j)) * k + j]); return b; };
  let gap = 0, worst = 0;
  for (let c = 0; c < 20; c++) {
    const pts = [...Array(13)].map(() => [rnd() * 3000, rnd() * 3000]);
    const M = pts.map((a, i) => pts.map((b, j) => (i === j ? 0 : Math.hypot(a[0] - b[0], a[1] - b[1]) * 0.06 + 40 + rnd() * 60)));
    const R = M.map((r) => r.map(() => true));
    const g = tot(M, tripBestOrder({ n: 13, fare: M, min: M, real: R, realMin: R, fareOk: true }, "cheap")) / exact(M, 12) - 1;
    gap += g / 20; worst = Math.max(worst, g);
  }
  res.gap = { avg: gap, worst };
  return res;
});
T("totals", () => {
  const F = [[0, 100, 100], [50, 0, 30], [70, 20, 0]], Mi = [[0, 600, 600], [600, 0, 60], [600, 50, 0]];
  const R = [[true, true, true], [true, true, false], [true, true, true]], RM = [[true, true, true], [true, true, true], [true, true, true]];
  const m = { n: 3, fare: F, min: Mi, real: R, realMin: RM, fareOk: true };
  return { a: tripTotals(m, [0, 1]), b: tripTotals(m, [1, 0]) };
});
T("fallback", () => {
  const C = countryCentroids();
  const rows = ["GB", "FR", "DE", "ES", "IT", "JP", "TH", "BR", "MX", "ZA", "AU"].map((iso, i) => ({ iso, avg: Math.round(200 + 0.06 * distKm(C.US, C[iso]) + (i % 3) * 20) }));
  flightsData = { configured: true, origin: "US", countries: rows, by_country: {} };
  const f = tripFallbackFit();
  flightsData = { configured: true, origin: "US", countries: rows.slice(0, 5), by_country: {} };
  const few = tripFallbackFit();
  flightsData = null;
  return { f, few, none: tripFallbackFit() };
});
T("url", () => {
  const twelve = ["TH", "VN", "KH", "LA", "MY", "SG", "ID", "PH", "JP", "KR", "TW", "HK", "CN", "MN"];
  const u1 = tripLegsURL("US", twelve, "2026-12"), u2 = tripLegsURL("US", twelve.slice().reverse(), "2026-12");
  const q = (u) => { const i = u.indexOf("?"); const o = {}; u.slice(i + 1).split("&").forEach((kv) => { const p = kv.split("="); o[p[0]] = decodeURIComponent(p[1]); }); return o; };
  return { u1, same: u1 === u2, isos: q(u1).isos.split(","), month: q(u1).month, path: u1.slice(0, u1.indexOf("?")),
           flex: tripLegsURL("GB", ["GB-ENG", "FR"], null) };
});
// ---- Task 5: the UI's pure parts ----
T("modes", () => {
  localStorage.clear(); _tripSharedSort = null;
  const r = { def: tripSortMode(), last: tripSortLast() };
  setTripSort("cheap"); r.cheap = [tripSortMode(), localStorage.getItem("fx_tripsort"), tripSortLast()];
  setTripSort("mine"); r.mine = [tripSortMode(), tripSortLast()];
  localStorage.setItem("fx_tripsort", "bogus"); r.bogus = tripSortMode();
  // a shared trip: its mode on screen only, until saved
  localStorage.setItem("fx_tripsort", "quick"); localStorage.setItem("fx_trip", '["FR","IT"]'); _trip = new Set(["KH", "TH", "VN"]);
  _tripSharedSort = "mine";
  r.shared = tripSortMode();
  setTripSort("cheap"); r.sharedPick = [tripSortMode(), localStorage.getItem("fx_tripsort"), localStorage.getItem("fx_trip")];
  saveTrip(); r.saved = [_tripSharedSort, tripSortMode(), localStorage.getItem("fx_tripsort"), localStorage.getItem("fx_trip")];
  // a drag makes it the reader's own order, saved
  _tripSharedSort = "mine"; renderTripBook = () => {}; refreshTripPrompt = () => {};
  tripMoveTo("VN", 0);
  r.moved = [[..._trip], localStorage.getItem("fx_trip"), localStorage.getItem("fx_tripsort"), _tripSharedSort, localStorage.getItem("fx_tripsortlast")];
  return r;
});
T("words", () => {
  const F = [[0, 300, 150], [310, 0, 0], [140, 0, 0]], Mi = [[0, 1100, 600], [1100, 0, 0], [600, 0, 0]];
  const R = [[true, true, false], [true, true, true], [false, true, true]], RM = [[true, true, false], [true, true, true], [true, true, true]];
  const m = { n: 3, fare: F, min: Mi, real: R, realMin: RM, fareOk: true };
  const names = [{ iso: "US", name: "the US" }, { iso: "GB-ENG", name: "England" }, { iso: "GB", name: "United Kingdom" }];
  const usd = { cur: "USD", conv: 1 }, eur = { cur: "EUR", conv: 0.9 };
  const m2 = { n: 2, fare: [[0, null], [null, 0]], min: [[0, 95], [95, 0]], real: [[true, false], [false, true]], realMin: [[true, false], [false, true]], fareOk: false };
  return { first: tripLegWords(m, 0, 1, usd, names), last: tripLegWords(m, 1, 0, usd, names), same: tripLegWords(m, 1, 2, usd, names),
           est: tripLegWords(m, 0, 2, usd, names), estEur: tripLegWords(m, 0, 2, eur, names), realEur: tripLegWords(m, 0, 1, eur, names),
           nofare: tripLegWords(m2, 0, 1, usd, [{ iso: "US", name: "the US" }, { iso: "TH", name: "Thailand" }]),
           tot: [tripTotalWords({ fare: 1240.4, minutes: 1265, estimated: true }, usd), tripTotalWords({ fare: 1240, minutes: 60, estimated: false }, usd),
                 tripTotalWords({ fare: 1000, minutes: 125, estimated: true }, eur), tripTotalWords({ fare: null, minutes: 45, estimated: true }, usd),
                 tripTotalWords({ fare: 1000, minutes: 125, estimated: false }, eur)],
           // the total as the leg lines add up: legs of 511.5 each way (a 1,023 round trip halved) show 512 + 512
           sum: (() => { const mm = { n: 2, fare: [[0, 511.5], [511.5, 0]], min: [[0, 1310], [1310, 0]], real: [[true, true], [true, true]], realMin: [[true, true], [true, true]], fareOk: true };
             const t3 = { n: 4, fare: [[0, 511.5, 501.5, 300], [499.5, 0, 101.5, 201.5], [250.5, 101.5, 0, 75.5], [301.5, 60.5, 33.5, 0]], min: mm.min, fareOk: true };
             return { legs: [tripLegWords(mm, 0, 1, usd, [{ iso: "US", name: "the US" }, { iso: "TH", name: "Thailand" }]).vis,
                             tripLegWords(mm, 1, 0, usd, [{ iso: "US", name: "the US" }, { iso: "TH", name: "Thailand" }]).vis],
                      one: tripShownFare(mm, [0], 1), three: [tripShownFare(t3, [0, 1, 2], 1), tripShownFare(t3, [2, 0, 1], 0.9)],
                      want3: [Math.round(511.5) + Math.round(101.5) + Math.round(75.5) + Math.round(301.5),
                              Math.round(300 * 0.9) + Math.round(60.5 * 0.9) + Math.round(101.5 * 0.9) + Math.round(250.5 * 0.9)],
                      none: tripShownFare({ n: 2, fare: [[0, null], [5, 0]] }, [0], 1) }; })() };
});
T("parts", () => {
  localStorage.clear(); _tripSharedSort = null;
  const host = document.getElementById("tripBook");
  const p3 = tripRouteParts(["TH", "VN", "KH"], host), p1 = tripRouteParts(["TH"], host), p0 = tripRouteParts([], host);
  setTripSort("mine");
  const pm = tripRouteParts(["TH", "VN"], host);
  return { sort3: p3.sort, handle: p3.handle("VN", "Vietnam", 1), leg: p3.leg("", "TH"), total: p3.total,
           sort1: p1.sort, handle1: p1.handle("TH", "Thailand", 0), leg1: p1.leg("TH", ""), leg0: p0.leg("", ""), total0: p0.total, sortMine: pm.sort };
});
T("guards", () => {
  // never reorder under a finger, nor a dragged ("Your order") trip
  localStorage.clear(); _tripSharedSort = null;
  document.documentElement.setAttribute("data-tab", "trip");
  _trip = new Set(["KH", "TH", "VN"]);
  _tripDragging = true;
  const dragging = tripRouteUpdate(true);
  _tripDragging = false;
  setTripSort("mine");
  flightsData = null; valueFlightsSettled = true;
  const url = tripLegsURL(originIso(), ["KH", "TH", "VN"], null);
  _tripLegsReq[url] = { at: Date.now(), state: "done", json: { legs: { TH: { VN: { fare: 20, dur: 600 } }, VN: { KH: { fare: 20, dur: 600 } } }, fit: { a: 40, b: 0.06, n: 35 }, pending: [] } };
  localStorage.setItem("fx_tripmonth", "0");
  const mine = tripRouteUpdate(true);
  return { dragging, mine, order: [..._trip], built: !!(_tripM && _tripM.m && _tripM.m.n === 4), sig: _tripM && _tripM.sig };
});
T("memo", () => {
  // the order is solved once per (trip, mode, data): the redraws after it, and
  // its own redraw in the new order, reuse it; new legs solve again
  localStorage.clear(); _tripSharedSort = null;
  document.documentElement.setAttribute("data-tab", "trip");
  flightsData = null; valueFlightsSettled = true;
  localStorage.setItem("fx_tripmonth", "0");
  _trip = new Set(["KH", "TH", "VN"]); _tripM = null; _tripOrd = null;
  const c0 = tripRouteCtx(), url = tripLegsURL(c0.origin, c0.isos, c0.key);
  _tripLegsReq[url] = { at: Date.now(), state: "done", v: 1, json: { legs: { TH: { VN: { fare: 20, dur: 60 }, KH: { fare: 900, dur: 900 } },
    VN: { KH: { fare: 20, dur: 60 }, TH: { fare: 900, dur: 900 } }, KH: { TH: { fare: 20, dur: 60 } } }, fit: { a: 40, b: 0.06, n: 35 }, pending: [] } };
  const real = tripBestOrder;
  let calls = 0;
  tripBestOrder = (m, md) => { calls++; return real(m, md); };
  const r = {};
  try {
    tripRouteUpdate(true); r.first = [calls, [..._trip].join()];
    tripRouteUpdate(false); tripRouteUpdate(false); r.again = [calls, [..._trip].join()];
    _tripLegsReq[url] = Object.assign({}, _tripLegsReq[url], { v: 2 });
    tripRouteUpdate(false); r.newData = calls;
    setTripSort("cheap"); tripRouteUpdate(true); r.newMode = calls;
  } finally { tripBestOrder = real; }
  return r;
});
T("clear", () => {
  // a drag, then Clear (or the last x), then a new trip: recommended again
  localStorage.clear(); _tripSharedSort = null;
  renderTripBook = () => {}; refreshTripPrompt = () => {};
  setTripSort("quick");
  _trip = new Set(["TH", "VN", "KH"]); saveTrip();
  tripMoveTo("KH", 0);
  const dragged = tripSortMode();
  loadTrip().clear(); saveTrip();
  for (const i of ["PT", "MA", "ES"]) { loadTrip().add(i); saveTrip(); }
  const afterClear = tripSortMode();
  tripMoveTo("ES", 0);
  loadTrip().delete("ES"); saveTrip();
  const notEmpty = tripSortMode();   // a country removed, others left: still the reader's own
  return { dragged, afterClear, notEmpty, last: tripSortLast() };
});
// ---- Task 6: the route's globe ----
// A stand-in Trip bar for tripGlobeUpdate: the globe box (a canvas inside), the rows in their order.
const fakeBar = (rows) => {
  const attrs = {}, box = { querySelector: (q) => (q === "canvas" ? { getContext: () => null, width: 0, height: 0 } : null),
    setAttribute: (k, v) => { attrs[k] = String(v); }, getAttribute: (k) => (k in attrs ? attrs[k] : null), attrs,
    addEventListener: () => {}, isConnected: true, clientWidth: 0, clientHeight: 0, classList: { add() {}, remove() {} } };
  document.querySelector = (q) => (q === "#tripBar .tripglobe" ? box : null);
  document.querySelectorAll = (q) => (q === "#tripBook .tbrow[data-iso]" ? rows.map((iso) => ({ dataset: { iso } })) : []);
  return box;
};
T("globe_route", () => {
  localStorage.clear(); _tripSharedSort = null; flightsData = null;
  const one = (isos, legsJson, hf) => {
    _trip = new Set(isos);
    const ctx = tripRouteCtx();
    _tripM = { sig: ctx.sig, nodes: [ctx.origin].concat(isos), m: tripLegMatrix(isos, ctx.origin, legsJson, hf) };
    const box = fakeBar(isos);
    tripGlobeUpdate();
    const r = _tg.route;
    return { legs: r && r.legs.map((L) => ({ a: L.a, b: L.b, dashed: L.dashed })), stops: r && r.stops.map((x) => ({ ll: x.ll, label: x.label })),
             hl: _tg.hl.slice(), home: _tg.home, aria: box.attrs["aria-label"],
             finite: !!r && r.legs.every((L) => L.a.concat(L.b).every(Number.isFinite)) && r.stops.every((x) => x.ll.every(Number.isFinite)) };
  };
  const C = countryCentroids();
  const fit = { fit: { a: 40, b: 0.06, n: 35 } };
  const sea = one(["TH", "VN", "KH"], { legs: { TH: { VN: { fare: 120, dur: 95 } } }, fit: fit.fit }, { TH: { to: 300, back: 310, basis: "avg", dur: 1100 } });
  const par = one(["GB-ENG", "GB", "MC"], fit, {});
  const solo = one(["JP"], fit, {});
  return { sea, par, solo, C: { US: C.US, TH: C.TH, VN: C.VN, KH: C.KH, GB: C.GB, MC: C.MC, JP: C.JP } };
});
T("globe_fit", () => {
  const C = countryCentroids();
  const far = tgFit([C.US, C.TH, C.VN, C.KH]), near = tgFit([C.GB, C.FR, C.ES]), none = tgFit([]);
  const ang = (c, p) => distKm([c.lon, c.lat], p) / 6371 / G_RAD;
  return { far, near, none, farMax: Math.max(...[C.US, C.TH, C.VN, C.KH].map((p) => ang(far, p))),
           nearMax: Math.max(...[C.GB, C.FR, C.ES].map((p) => ang(near, p))) };
});
T("globe_spread", () => {
  const mk = [{ x: 100, y: 100, x0: 100, y0: 100, rad: 8, half: 0, home: true }];
  for (let k = 0; k < 5; k++) mk.push({ x: 101 + k, y: 100 + (k % 2), x0: 101 + k, y0: 100 + (k % 2), rad: 7.5, half: k === 4 ? 6 : 0 });
  mk.push({ x: 2, y: 3, x0: 2, y0: 3, rad: 7.5, half: 0 });
  tgSpread(mk, 280, 280);
  let overlap = 0;
  for (let i = 0; i < mk.length; i++) for (let j = i + 1; j < mk.length; j++) if (Math.hypot(mk[i].x - mk[j].x, mk[i].y - mk[j].y) < mk[i].rad + mk[j].rad - 0.01) overlap++;
  return { overlap, home: [mk[0].x, mk[0].y], inBox: mk.every((m) => m.x - m.rad - m.half >= 0 && m.x + m.rad + m.half <= 280 && m.y - m.rad >= 0 && m.y + m.rad <= 280),
           apart: mk.slice(1).every((m) => Number.isFinite(m.x) && Number.isFinite(m.y)) };
});
T("globe_wrap", () => [tgWrap(-200), tgWrap(190), tgWrap(-180), tgWrap(180), tgWrap(-1000), tgWrap(1e6 + 0.5)]);
print(JSON.stringify(out));
"""

with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "run.js")
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n" + DRIVER.replace("WORLD_PATH", json.dumps(P("public", "world.geojson"))))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-800:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
if "error" in js:
    print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
    sys.exit(1)
errs = {k: v["error"] for k, v in js.items() if isinstance(v, dict) and "error" in v}
results.append(ok(not errs, "every case ran %s" % (json.dumps(errs)[:1200] if errs else "")))
G = lambda k: js.get(k) if not (isinstance(js.get(k), dict) and "error" in js.get(k)) else None
near = lambda a, b, e=1e-6: a is not None and b is not None and abs(a - b) <= e

b = G("brute") or {}
results.append(ok(b.get("cases", 0) >= 450 and b.get("nbad") == 0,
                  "Cheapest, Quickest and Best overall match brute force on 200 random asymmetric trips of 2-7 stops (%s)" % b))
t = G("three") or {}
results.append(ok(t.get("cheap") == [2, 1, 0] and t.get("quick") == [0, 1, 2] and near(t.get("cheapTot"), t.get("bf"))
                  and near(t.get("quickTot"), t.get("bm")),
                  "a trip where they disagree: Cheapest 3-2-1 (%s), Quickest 1-2-3 (%s)" % (t.get("cheap"), t.get("quick"))))
results.append(ok(t.get("best") in (t.get("bestWant") or []),
                  "Best overall is the minimiser of fare/bestFare + minutes/bestMinutes (%s in %s)" % (t.get("best"), t.get("bestWant"))))
s = G("small") or {}
results.append(ok(s.get("one") == [[0], [0], [0]] and s.get("none") == [], "one stop is [0] in every mode, none is [] (%s)" % s))
ti = G("ties") or {}
results.append(ok(ti.get("flat") == [[0, 1, 2, 3, 4]] * 3, "an all-equal trip keeps the input order in every mode (%s)" % ti.get("flat")))
results.append(ok(ti.get("line") == [[0, 1, 2]] * 3, "a route tied with its reverse keeps the input order (%s)" % ti.get("line")))
results.append(ok(ti.get("big") == list(range(12)), "12 stops (heuristic) already in their best order stay in it (%s)" % ti.get("big")))

m = G("matrix") or {}
F, Mi, R, RM = m.get("fare") or [], m.get("min") or [], m.get("real") or [], m.get("realMin") or []
# nodes: 0 US, 1 TH, 2 VN, 3 KH
gx = lambda M, i, j: M[i][j] if len(M) > max(i, j) and len(M[i]) > j else None
results.append(ok(m.get("n") == 4 and gx(F, 1, 2) == 60 and gx(Mi, 1, 2) == 95 and gx(R, 1, 2) is True and gx(RM, 1, 2) is True,
                  "a real leg: TH->VN is half the cached round trip (60) at its own flight time (95 min) (%s, %s)" % (gx(F, 1, 2), gx(Mi, 1, 2))))
results.append(ok(gx(F, 3, 1) == 45 and gx(Mi, 3, 1) == 70 and gx(R, 3, 1) is True, "a reverse row counts the same: KH->TH 45, 70 min (%s)" % gx(F, 3, 1)))
km = m.get("kmVNTH") or 0
want_f, want_m = max(50, -10.06 + 0.1116 * km) / 2, km / 800 * 60 + 120
results.append(ok(near(gx(F, 2, 1), want_f) and near(gx(Mi, 2, 1), want_m) and gx(R, 2, 1) is False and gx(RM, 2, 1) is False,
                  "a missing pair is estimated: VN->TH max(50, a + b*km)/2 = %.2f, km/800*60+120 = %.1f min, marked (%s, %s)"
                  % (want_f, want_m, gx(F, 2, 1), gx(Mi, 2, 1))))
kk = m.get("kmKHVN") or 0
results.append(ok(gx(F, 2, 3) == 70 and gx(R, 2, 3) is True and gx(RM, 2, 3) is False and near(gx(Mi, 2, 3), kk / 800 * 60 + 120),
                  "a real fare with no flight time: the fare stays (70), the minutes are estimated (%s, %s)" % (gx(F, 2, 3), gx(Mi, 2, 3))))
results.append(ok(gx(F, 0, 1) == 300 and gx(F, 1, 0) == 310 and gx(Mi, 0, 1) == 1100 and gx(Mi, 1, 0) == 1100 and gx(R, 0, 1) is True,
                  "home legs from the reader's own fares: US->TH 300, TH->US 310, 1100 min each way (%s)" % [gx(F, 0, 1), gx(F, 1, 0), gx(Mi, 0, 1)]))
results.append(ok(gx(F, 0, 2) == 280 and gx(R, 0, 2) is True and gx(RM, 0, 2) is False,
                  "a home fare with no flight time keeps the fare, estimates the time (%s)" % gx(F, 0, 2)))
ku = m.get("kmUSKH") or 0
results.append(ok(near(gx(F, 0, 3), max(50, -10.06 + 0.1116 * ku) / 2) and gx(R, 0, 3) is False and m.get("fareOk") is True,
                  "a home leg with no fare of its own is estimated like the rest (%s)" % gx(F, 0, 3)))
fl = G("floor") or {}
results.append(ok(fl.get("fare") == 25 and fl.get("real") is False and fl.get("km", 999) < 450,
                  "a short estimated leg never prices under USD 50 a round trip: Belgium->Luxembourg %s one way (%.0f km)" % (fl.get("fare"), fl.get("km") or 0)))
nf = G("nofit") or {}
results.append(ok(nf.get("fareOk") is False and nf.get("ptHome") == [250, 250] and nf.get("est") is None and nf.get("finiteMin") is True,
                  "no fit: estimated legs have no fare (null), real ones keep theirs, every time is finite (%s)" % {k: nf.get(k) for k in ("fareOk", "ptHome", "est")}))
results.append(ok(nf.get("cheap") == nf.get("quick") and nf.get("best") == nf.get("quick"),
                  "no fit: Cheapest and Best overall order by time (%s %s %s)" % (nf.get("cheap"), nf.get("best"), nf.get("quick"))))
nt = nf.get("totals") or {}
results.append(ok(nt.get("fare") is None and (nt.get("minutes") or 0) > 0 and nt.get("estimated") is True,
                  "no fit: the totals have no fare, still a time (%s)" % nt))
results.append(ok(G("badfit") is False, "a fit with a slope that isn't positive counts as none"))
pt = G("parent_and_tiny_stops") or {}
results.append(ok(pt.get("finite") is True and pt.get("perm") is True,
                  "parent_and_tiny_stops: England + the UK + Monaco: every leg finite, each stop once in every mode (%s)" % pt.get("orders")))
results.append(ok(pt.get("engGb") == [0, 0, 0, 0], "England <-> the UK is no flight: 0, 0 both ways (%s)" % pt.get("engGb")))
mc = pt.get("mc") or [0, 0, 0]
results.append(ok(mc[0] > 0 and mc[1] > 0 and mc[2] > 0, "Monaco (a microstate) gets real-looking estimates (%s)" % mc))
results.append(ok(pt.get("home") == [0, 0, 0], "a UK reader with England on the trip: home <-> England is no flight (%s)" % pt.get("home")))
up = G("unknown_place") or {}
results.append(ok(up.get("finite") is True and sorted(up.get("order") or []) == [0, 1, 2],
                  "a place with no shape on the map still gets finite legs and one stop (%s)" % up))
bt = G("big_trip_fast") or {}
fast = all((bt.get(str(k)) or {}).get(md, {}).get("ms", 999) < 50 and (bt.get(str(k)) or {}).get(md, {}).get("perm")
           for k in (10, 12) for md in ("best", "cheap", "quick"))
results.append(ok(fast, "big_trip_fast: 10 stops (exact) and 12 (heuristic) order in under 50 ms in every mode (%s)"
                  % {k: {md: (bt.get(str(k)) or {}).get(md, {}).get("ms") for md in ("best", "cheap", "quick")} for k in (10, 12)}))
bk = {k: bt.get(str(k)) or {} for k in (40, 60, 90)}
results.append(ok(all(bk[k].get("perm") is True and bk[k].get("ms", 9999) < 50 for k in (40, 60))
                  and bk[90].get("perm") is True and bk[90].get("ms", 9999) < 100,
                  "40 and 60 stops (Best overall): a permutation in under 50 ms, 90 in under 100 (%s)"
                  % {k: bk[k].get("ms") for k in (40, 60, 90)}))
vs = bt.get("vsNN") or [1, 0]
results.append(ok(vs[0] <= vs[1] + 1e-9, "the 12-stop heuristic is no worse than nearest neighbour alone (%s)" % vs))
gp = bt.get("gap") or {}
results.append(ok(gp.get("avg", 1) < 0.01 and gp.get("worst", 1) < 0.05,
                  "the 12-stop heuristic on 20 distance-like trips: %.2f%% above the exact order on average, %.2f%% at worst"
                  % (100 * gp.get("avg", 1), 100 * gp.get("worst", 1))))
to = G("totals") or {}
a_, b_ = to.get("a") or {}, to.get("b") or {}
results.append(ok(a_.get("fare") == 100 + 30 + 70 and a_.get("minutes") == 600 + 60 + 600 and a_.get("estimated") is True,
                  "tripTotals: home -> 1 -> 2 -> home = 200, 1260 min, estimated (the 1->2 fare is) (%s)" % a_))
results.append(ok(b_.get("fare") == 100 + 20 + 50 and b_.get("minutes") == 600 + 50 + 600 and b_.get("estimated") is False,
                  "the other way round: 170, 1250 min, all real (%s)" % b_))
fb = G("fallback") or {}
f = fb.get("f") or {}
results.append(ok(isinstance(f.get("a"), (int, float)) and 0.03 < (f.get("b") or 0) < 0.09 and fb.get("few") is None and fb.get("none") is None,
                  "tripFallbackFit: the reader's own fare-by-distance fit from 8+ rows, none from 5 or without fares (%s)" % fb))
u = G("url") or {}
results.append(ok(u.get("path") == "/api/trip-legs" and len(u.get("isos") or []) == 12 and u.get("same") is True and u.get("month") == "2026-12",
                  "tripLegsURL: at most 12 countries, the same 12 whatever the order, with the month (%s)" % u.get("u1")))
results.append(ok(u.get("flex") == "/api/trip-legs?origin=GB&isos=FR,GB-ENG", "no month when flexible (%s)" % u.get("flex")))

# ---- Task 5: the UI's pure parts ----
md = G("modes") or {}
results.append(ok(md.get("def") == "best" and md.get("last") == "best" and md.get("cheap") == ["cheap", "cheap", "cheap"]
                  and md.get("mine") == ["mine", "cheap"] and md.get("bogus") == "best",
                  "modes: Best overall by default; a pick is saved (fx_tripsort) and remembered for ↺ (fx_tripsortlast) (%s)"
                  % {k: md.get(k) for k in ("def", "cheap", "mine", "bogus")}))
results.append(ok(md.get("shared") == "mine" and md.get("sharedPick") == ["cheap", "quick", '["FR","IT"]'],
                  "a shared trip opens as Your order; a mode picked on it touches neither the saved mode nor the saved trip (%s)" % md.get("sharedPick")))
results.append(ok(md.get("saved") == [None, "cheap", "cheap", '["KH","TH","VN"]'],
                  "saving a shared trip makes it the reader's own, with the mode on screen (%s)" % md.get("saved")))
results.append(ok(md.get("moved") == [["VN", "KH", "TH"], '["VN","KH","TH"]', "mine", None, "cheap"],
                  "a move by hand: the row goes there, saved as Your order, ↺ still remembers Cheapest (%s)" % md.get("moved")))
w = G("words") or {}
v = lambda k: (w.get(k) or {}).get("vis")
results.append(ok(v("first") == "🇺🇸 ✈️ USD 300 · 18h 20m" and v("last") == "✈️ USD 310 · 18h 20m 🇺🇸",
                  "home legs carry the home flag, leaving and coming back (%s | %s)" % (v("first"), v("last"))))
results.append(ok(v("same") == "✈️ —" and "same country" in ((w.get("same") or {}).get("sr") or ""),
                  "England -> the UK: no flight (%s)" % w.get("same")))
results.append(ok(v("est") == "🇺🇸 ✈️ ≈USD 150 · ≈10h" and v("estEur") == "🇺🇸 ✈️ ≈EUR 135 · ≈10h" and v("realEur") == "🇺🇸 ✈️ ≈EUR 270 · 18h 20m",
                  "estimates say ≈, once (a converted fare's own ≈ is enough) (%s | %s | %s)" % (v("est"), v("estEur"), v("realEur"))))
results.append(ok(v("nofare") == "🇺🇸 ✈️ ≈1h 35m", "no fare known: the time alone (%s)" % v("nofare")))
sr = (w.get("est") or {}).get("sr") or ""
results.append(ok(sr == "Flight from the US to United Kingdom: about USD 150, 10h (estimated)", "screen readers get the leg in words (%s)" % sr))
results.append(ok(w.get("tot") == ["≈ USD 1,240 · 21h 5m flying", "USD 1,240 · 1h flying", "≈ EUR 900 · 2h 5m flying", "≈ 45m flying",
                                   "≈ EUR 900 · 2h 5m flying"],
                  "the totals line, one '≈ ' for an estimate or a converted fare alike (%s)" % w.get("tot")))
sm = w.get("sum") or {}
results.append(ok(sm.get("legs") == ["🇺🇸 ✈️ USD 512 · 21h 50m", "✈️ USD 512 · 21h 50m 🇺🇸"] and sm.get("one") == 1024
                  and sm.get("three") == sm.get("want3") and sm.get("none") is None,
                  "the total is the leg lines added up as shown (512 + 512 = %s, not 1,023; 3 stops %s = %s; a leg with no fare: %s)"
                  % (sm.get("one"), sm.get("three"), sm.get("want3"), sm.get("none"))))
me = G("memo") or {}
results.append(ok(me.get("first") and me["first"][0] >= 1 and me.get("again") and me["again"][0] == me["first"][0]
                  and me["again"][1] == me["first"][1] and me.get("newData") == me["first"][0] + 1 and me.get("newMode") == me["first"][0] + 2,
                  "the order is solved once per trip, mode and data: redraws reuse it, new legs or a new mode solve again (%s)" % me))
cl = G("clear") or {}
results.append(ok(cl.get("dragged") == "mine" and cl.get("afterClear") == "quick" and cl.get("notEmpty") == "mine" and cl.get("last") == "quick",
                  "Clear after a drag: the next trip is recommended again (its last mode), not 'Your order'; removing one of several keeps it (%s)" % cl))
pa = G("parts") or {}
s3 = pa.get("sort3") or ""
results.append(ok('data-ts="best" class="active" aria-pressed="true">Best overall' in s3 and 'data-ts="cheap" aria-pressed="false">Cheapest' in s3
                  and 'data-ts="quick" aria-pressed="false">Quickest' in s3 and "tsmine" not in s3 and 'data-tip="' in s3
                  and "≈" in s3 and "visas" in s3, "the switch: Best overall pressed, Cheapest, Quickest, one ⓘ (%s)" % s3[:160]))
sm = pa.get("sortMine") or ""
results.append(ok('class="tsmine">Your order' in sm and 'data-ts="rec">↺ Recommended' in sm and 'aria-pressed="true"' not in sm,
                  "after a drag: Your order and ↺ Recommended, no mode pressed"))
results.append(ok('class="tbdrag" data-iso="VN"' in (pa.get("handle") or "") and "stop 2 of 3" in (pa.get("handle") or "")
                  and "arrow keys" in (pa.get("handle") or ""), "a handle per row names its place and the keys (%s)" % pa.get("handle")))
results.append(ok(pa.get("leg") == '<div class="tbleg" data-from="" data-to="TH"><span aria-hidden="true">✈️ …</span></div>'
                  and pa.get("total") == '<div class="tbtotal"><span aria-hidden="true">…</span></div>',
                  "a leg line and the totals hold their line until the route is in (%s)" % pa.get("leg")))
results.append(ok(pa.get("sort1") == "" and pa.get("handle1") == "" and pa.get("leg1", "").startswith('<div class="tbleg" data-from="TH" data-to=""')
                  and pa.get("leg0") == "" and pa.get("total0") == "", "one country: no switch, no handle, still its legs; none: nothing"))
gd = G("guards") or {}
results.append(ok(gd.get("dragging") is False and gd.get("mine") is False and gd.get("order") == ["KH", "TH", "VN"] and gd.get("built") is True,
                  "never reorders under a drag or in Your order (the legs still build) (%s)" % gd))

# ---- Task 6: the route's globe ----
gr = G("globe_route") or {}
eq = lambda p, q: p is not None and q is not None and abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9
sea, Cc = gr.get("sea") or {}, gr.get("C") or {}
want = [Cc.get("US"), Cc.get("TH"), Cc.get("VN"), Cc.get("KH"), Cc.get("US")]
legs = sea.get("legs") or []
results.append(ok(len(legs) == 4 and all(eq(L["a"], want[k]) and eq(L["b"], want[k + 1]) for k, L in enumerate(legs)) and sea.get("finite"),
                  "the globe's route: an arc per flight, home -> TH -> VN -> KH -> home, in the list's order (%d)" % len(legs)))
results.append(ok([L["dashed"] for L in legs] == [False, False, True, True],
                  "dashed where the leg is estimated: home->TH and TH->VN real, VN->KH and KH->home estimated (%s)" % [L["dashed"] for L in legs]))
results.append(ok([x["label"] for x in sea.get("stops") or []] == ["1", "2", "3"] and eq(sea.get("home"), Cc.get("US"))
                  and sea.get("hl") == ["KH", "TH", "VN"] and "from the US to Thailand, Vietnam, Cambodia and back" in (sea.get("aria") or ""),
                  "numbered stops, home, the trip's countries highlighted, the box named (%s)" % sea.get("aria")))
par = gr.get("par") or {}
pl = par.get("legs") or []
results.append(ok(par.get("finite") is True and [x["label"] for x in par.get("stops") or []] == ["1,2", "3"]
                  and eq((par.get("stops") or [{}])[0].get("ll"), Cc.get("GB")) and eq((par.get("stops") or [{}, {}])[1].get("ll"), Cc.get("MC")),
                  "parent_and_tiny_stops on the globe: England and the UK one marker (1,2) at the UK, Monaco its own (3), nothing NaN (%s)" % par.get("stops")))
results.append(ok(len(pl) == 3 and not any(eq(L["a"], Cc.get("GB")) and eq(L["b"], Cc.get("GB")) for L in pl),
                  "no arc from England to the UK (no flight): home -> UK, UK -> Monaco, Monaco -> home (%d arcs)" % len(pl)))
so = gr.get("solo") or {}
results.append(ok([x["label"] for x in so.get("stops") or []] == [""] and len(so.get("legs") or []) == 2,
                  "one country: a plain marker (no number) and home -> it -> home (%s)" % so.get("stops")))
gf = G("globe_fit") or {}
far, near = gf.get("far") or {}, gf.get("near") or {}
results.append(ok(far.get("z") == 1 and gf.get("farMax", 99) < 80 and near.get("z", 0) > 1.3 and gf.get("nearMax", 99) < 10
                  and abs(near.get("lat", 0) - 46) < 8 and gf.get("none") == {"lon": 0, "lat": 20, "z": 1},
                  "tgFit: a long haul (US -> SE Asia) the whole Earth, every place within %.0f degrees of the centre; a UK/France/Spain trip "
                  "zoomed %.2fx on %s; none: a default view" % (gf.get("farMax", 0), near.get("z", 0), near)))
sp_ = G("globe_spread") or {}
results.append(ok(sp_.get("overlap") == 0 and sp_.get("home") == [100, 100] and sp_.get("inBox") and sp_.get("apart"),
                  "tgSpread: six markers on one spot parted, none overlapping, home left where it is, all inside the box (%s)" % sp_))
results.append(ok(G("globe_wrap") == [160, -170, -180, -180, 80, -79.5],
                  "tgWrap keeps a turned longitude within -180..180 (%s)" % G("globe_wrap")))
# The first-paint stand-in and the styles
HTML = open(P("public", "index.html"), encoding="utf-8").read()
CSS = open(P("public", "styles.css"), encoding="utf-8").read()
i = HTML.find('<div id="tripBar"')
stand = HTML[i:HTML.find("</script>", i)]
results.append(ok(all(x in stand for x in ('class="tripsort"', '<div class="windowtoggle">', ">Best overall<", ">Cheapest<", ">Quickest<",
                                            'class="tsmine">Your order', 'class="tsrec">↺ Recommended', 'class="tbdrag"',
                                            '<div class="tbleg"><span>✈️ …</span></div>', '<div class="tbtotal"><span>…</span></div>',
                                            'localStorage.getItem("fx_tripsort")==="mine"', 'get("tp")', "rows=leg", "rows+=row+leg")),
                  "index.html's Trip stand-in draws the switch (Your order when saved or shared), handles, n+1 legs and the totals"))
import re as _re
rule = lambda sel: (_re.search(r"(?m)^" + _re.escape(sel) + r" \{([^}]*)\}", CSS) or [None, ""])[1]
results.append(ok("height: 24px" in rule(".tbleg") and "height: 31px" in rule(".tbtotal")
                  and "contain: inline-size" in rule(".tbleg, .tbtotal") and "white-space: nowrap" in rule(".tbleg, .tbtotal"),
                  "leg lines and totals are fixed-height single lines that can't widen the grid"))
results.append(ok("touch-action: none" in rule(".tbdrag") and "transform" not in rule(".tbrow.tbdragging"),
                  "only the handle captures a touch drag (the page still scrolls elsewhere)"))
results.append(ok('<div class="triproute"><div class="tripglobe"></div><div class="tripbook">' in stand and '<span class="tbno">1</span>' in stand,
                  "index.html's Trip stand-in holds the globe's box and each row's stop number"))
g_ = rule(".tripglobe")
mq = lambda w: (_re.search(r"(?m)^@media \(min-width: %dpx\) \{\n(.*?)\n\}" % w, CSS, _re.S) or [None, ""])[1]
results.append(ok("height: 260px" in g_ and "touch-action: pan-y" in g_ and "contain: size layout paint" in g_
                  and "height: 300px" in mq(561) and "height: 280px" in mq(901) and "grid-template-columns: minmax(0, 1fr) 280px" in mq(901)
                  and "position: absolute" in rule(".tripglobe canvas"),
                  "the globe's box: 260px, 300px from 561, 280 beside the list from 901, size-contained, pan-y, the canvas laid over it"))
results.append(ok("@media (max-width: 1199px) {\n  .tripbook { grid-template-columns: minmax(0, 1fr) auto auto auto;" in CSS,
                  "with the globe beside it (901-1199) the list takes its two-line layout"))
# What holds a row's shape while its data comes (round 16 review): the fare
# column (the stand-in's fare cell carries a note, as the real one does once
# the month fares land) and the links line under 1200px (an invisible pill
# while the fares or advisories' marks are still coming), so neither the row
# nor the columns move when they land.
results.append(ok("<span class=\"tbfarenote\">'+(mset?'<b>Mar</b> USD 600':'')+'<span class=\"tblow\">'+(mset?' · ':'')+'low Aug USD 605</span></span>" in stand
                  and "const noteHold = '<span class=\"tbfarenote tbph\" aria-hidden=\"true\">'" in APP and "+ noteHold + \"</span>\"" in APP
                  and "links.push('<span class=\"triplink tbph\" aria-hidden=\"true\">" in APP
                  and "(!links.length && lvl < 4 && coming)" in APP
                  and "visibility: hidden" in rule(".tbph")
                  and _re.search(r"@media \(min-width: 1200px\) \{\n  \.triplink\.tbph \{ display: none; \}", CSS),
                  "the fare note's room is held (stand-in and first draw, month-aware), and an invisible pill (under 1200px) the links line, until their data lands"))
results.append(ok("display: flex" in rule(".tbrow:not(.tbhdr):not(.tbins) > .tbn") and "flex: none" in rule(".tbn > .tbdrag, .tbn > .tbno, .tbn > .hzmark")
                  and "min-width: 0" in rule(".tbn > .tbdest"),
                  "a row's handle, number, name and warning share one line; the name takes the ellipsis"))
new_classes = set(_re.findall(r"\.(trip[a-z]+|tb[a-z]+|ts[a-z]+)", CSS))
results.append(ok(not [c for c in new_classes if _re.match(r"(ad|adv|sponsor|banner|promo)", c)], "no class name an ad blocker hides"))

# B1-3 Task 15: the route's globe draws vector, from 'lo' (d3 and vg.js, asked for by its first paint with a size: a
# Trip box bound while its tab is hidden asks for nothing). trip_lo_wait (a run of its own, 'lo' not built yet): a box
# bound and painted before 'lo' is in shows the sea disc (data-drawn "disc"); when 'lo' lands it paints again, the
# globe ("globe": "route" means the globe with its route, only once 'lo' is in).
# B1-3 Task 16: the box holds the halo (vgDecor slot "trip", its back only), the map canvas and the overlay
# (renderTripBar's own canvas), in that order. tgPaint re-projects 'lo' on the map canvas on every moving paint (a
# drag's frame), at the screen's density up to VG_DPR_MAX, with the decoration's front (limb, gloss, rim:
# vgDecorFront) drawn over the map there; a still paint redraws the map only when its view, size or countries
# changed (the draw-in's frames redraw the overlay alone). The overlay: the trip's tiny places (vgPaintTiny
# "spans") and the route (tgOverlay). The drag: vgDragStep both ways live, the tilt within ±G_TILT_MAX; a mouse
# past VG_DEAD_PX, a finger by vgDirLock (Doug's Q1: sideways turns it and it then follows both ways; up or down is
# the page's, unless the browser kept it past its own slop and it went sideways), one paint a frame, a sharp one
# on release. G10: the box's canvases, the halo and the light (sized to the box) within 3 x box x dpr^2.
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from vgtest import jsc_json  # noqa: E402
import hashlib  # noqa: E402
TBOX = r"""
document.readyState = "complete"; worldGeo = JSON.parse(read(WORLD)); vgRecOn(); window.devicePixelRatio = 2; drainMicrotasks();
// a Trip box (.tripglobe) w x h with its overlay canvas inside: children in DOM order, insertBefore/removeChild as the
// DOM's, its pointer listeners recorded (vg_harness)
let __tg = null;
const tgEl = () => __tg;
function tgBox(w, h) { const kids = [], attrs = {}, cls = {};
  const box = __vgEvTarget({ clientWidth: w, clientHeight: h, isConnected: true, children: kids,
    querySelector: (q) => { const cs = kids.filter((c) => c.tagName === "CANVAS"); return q === "canvas" ? cs[0] || null : q === "canvas:last-of-type" ? cs[cs.length - 1] || null : null; },
    insertBefore(c, ref) { const i = kids.indexOf(c); if (i >= 0) kids.splice(i, 1); const j = ref ? kids.indexOf(ref) : -1; if (j >= 0) kids.splice(j, 0, c); else kids.push(c); c.parentNode = box; return c; },
    appendChild(c) { return box.insertBefore(c, null); },
    removeChild(c) { const i = kids.indexOf(c); if (i >= 0) kids.splice(i, 1); c.parentNode = null; return c; },
    setAttribute: (k, v) => { attrs[k] = String(v); }, getAttribute: (k) => (k in attrs ? attrs[k] : null),
    classList: { add(c) { cls[c] = 1; }, remove(c) { delete cls[c]; }, contains: (c) => !!cls[c] },
    getBoundingClientRect: () => ({ left: 0, top: 0, right: box.clientWidth, bottom: box.clientHeight, width: box.clientWidth, height: box.clientHeight }),
    setPointerCapture() {}, releasePointerCapture() {}, hasPointerCapture: () => false });
  box.appendChild(vgRecCanvas(10, 10));
  return box; }
const spyCount = (name, f) => { const real = globalThis[name]; let n = 0; globalThis[name] = function () { n++; return real.apply(this, arguments); };
  try { f(); } finally { globalThis[name] = real; } return n; };
const hlFills = (ops) => vgPaths(ops).filter((p) => /^fill\(path\[/.test(p.op) && (vgStateAt(ops, p.i) || {}).fillStyle === "rgb(10,125,40)").flatMap((p) => p.ids).sort().join(",");
"""
TRIP_LO = TBOX + r"""
// a Trip box bound (tgBind) and painted at 280x280 for a trip with no route yet
function tgBindSync(o) { __tg = tgBox(280, 280); tgBind(__tg); _tg.ctr = { lon: 100, lat: 15, z: 1 }; _tg.hl = ["TH", "VN"]; _tg.route = o.route; _tg.drawn = false; tgPaint(false); }
T("trip_lo_wait", () => { tgBindSync({ route: null }); const a = tgEl().getAttribute("data-drawn"); drainMicrotasks(); return [a, tgEl().getAttribute("data-drawn")]; });
T("trip_lo_globe", () => hlFills(_tg.map.ops));
T("trip_hidden", () => { _vgLayerP.clear(); _vgLayerOk.clear(); vgFetched.length = 0; const n0 = vgScripts.length; _tg.el = null;
  __tg = tgBox(0, 0); tgBind(__tg); _tg.route = null; tgPaint(false); drainMicrotasks(); return [_vgLayerP.size, vgScripts.length - n0, tgEl().getAttribute("data-drawn")]; });
// before 'lo' is in: the map canvas holds the sea disc and the decoration's front, the halo its own canvas under it
T("trip_disc", () => { _tg.el = null; tgBindSync({ route: null }); const m = _tg.map.ops, k = tgEl().children;
  return [tgEl().getAttribute("data-drawn"), m.some((op, i) => op === "fill()" && (vgStateAt(m, i) || {}).fillStyle === VG_OCEAN),
          m.some((op) => op.startsWith("createRadialGradient")), m.includes("strokeStyle=rgba(195,228,255,.7)"), k.length, k[1] === _tg.map, k[2] === _tg.ov]; });
// B1-3 review 1: a route already in when the box first paints: "disc", then "route" once 'lo' lands
T("trip_lo_route", () => { _vgLayerP.clear(); _vgLayerOk.clear(); _tg.el = null; const C = countryCentroids();
  tgBindSync({ route: { legs: [{ a: C.TH, b: C.VN, dashed: false }], stops: [{ ll: C.TH, label: "1" }, { ll: C.VN, label: "2" }] } });
  const a = tgEl().getAttribute("data-drawn"); drainMicrotasks(); return [a, tgEl().getAttribute("data-drawn")]; });
// d3 and vg.js refused: ten frames (a drag's, the draw-in's) ask for them once, not once a frame; a new box (tgBind) or
// a press on the box asks once more; then let through, the globe draws
T("trip_lo_fail", () => { delete window.d3g; window.vgLazyOk = false; _vgReq = null; _vgLayerP.clear(); _vgLayerOk.clear(); _tg.el = null; _tg.lo = null;
  __tg = tgBox(280, 280); tgBind(__tg); _tg.ctr = { lon: 100, lat: 15, z: 1 }; _tg.hl = ["TH", "VN"]; _tg.route = null; _tg.drawn = false;
  const n0 = vgScripts.length, failAll = () => { for (let i = 0; i < vgScripts.length; i++) if (!vgScripts[i].__f) { vgScripts[i].__f = 1; vgScriptFail(i); } drainMicrotasks(); };
  const per = [];
  for (let f = 0; f < 10; f++) { tgPaint(true); drainMicrotasks(); failAll(); per.push(vgScripts.length - n0); }
  const sticky = _tg.lo;
  __tg = tgBox(280, 280); tgBind(__tg); tgPaint(false); drainMicrotasks(); failAll(); const again = vgScripts.length - n0;
  for (let f = 0; f < 5; f++) { tgPaint(true); drainMicrotasks(); failAll(); }
  const still = vgScripts.length - n0;
  vgFire(__tg, "pointerdown", { pointerId: 3, pointerType: "mouse", button: 0, buttons: 1, clientX: 140, clientY: 140 });
  vgFire(window, "pointerup", { pointerId: 3, pointerType: "mouse", button: 0, buttons: 0, clientX: 140, clientY: 140 });
  const armed = _tg.lo;
  tgPaint(false); drainMicrotasks();
  const k = vgScripts.length; for (let i = 0; i < vgScripts.length; i++) if (!vgScripts[i].__f) { vgScripts[i].__f = 1; window.vgLazyOk = true; vgScriptLoad(i); }
  drainMicrotasks();
  return { per, sticky, again, still, armed, asked: k - n0, drawn: tgEl().getAttribute("data-drawn") }; });
T("trip_errors", () => vgErrors.slice());
"""
tl = jsc_json(TRIP_LO, {"WORLD": P("public", "world.geojson")}, timeout=120)
results.append(ok(tl.get("trip_lo_wait") == ["disc", "globe"] and tl.get("trip_errors") == [],
                  "trip_lo_wait: painted before 'lo' is in, the sea disc (disc); when it lands, painted again (globe) (%s)"
                  % (tl.get("trip_lo_wait") or tl.get("error"))))
results.append(ok(tl.get("trip_lo_globe") == "TH,VN", "  ... the globe it paints then is vector, on the map canvas: the trip's countries one green fill (%s)" % tl.get("trip_lo_globe")))
results.append(ok(tl.get("trip_hidden") == [0, 0, None],
                  "a Trip box bound with no size (its tab hidden) asks for no map layer and no script, and paints nothing (%s)" % tl.get("trip_hidden")))
results.append(ok(tl.get("trip_lo_route") == ["disc", "route"],
                  "  ... with its route already in: the sea disc first (disc), then the globe with its route once 'lo' lands "
                  "(route), never \"route\" over a bare disc (%s)" % tl.get("trip_lo_route")))
tf = tl.get("trip_lo_fail") or {}
results.append(ok(tf.get("per") == [2] * 10 and tf.get("sticky") is False and tf.get("again") == 4 and tf.get("still") == 4
                  and tf.get("armed") is None and tf.get("asked") == 6 and tf.get("drawn") == "globe",
                  "trip_lo_fail: d3 and vg.js refused, ten moving paints ask for them once (scripts injected after each frame: "
                  "%s), not once a frame; a new box asks once more (%s) and the frames after it do not (%s); a press "
                  "on the box re-arms it (%s); let through, the globe draws (%s, %s)"
                  % (tf.get("per"), tf.get("again"), tf.get("still"), tf.get("armed"), tf.get("asked"), tf.get("drawn") or tl.get("error"))))
results.append(ok(tl.get("trip_disc") == ["disc", True, True, True, 3, True, True],
                  "trip_disc: before 'lo', the map canvas holds the sea disc and the limb and rim over it; halo, map, overlay (%s)" % tl.get("trip_disc")))

TRIP16 = TBOX + r"""
vgLayer("lo"); drainMicrotasks();
const pe = (type, id, x, y, extra) => Object.assign({ pointerId: id, pointerType: type, button: 0, buttons: 1, clientX: x, clientY: y }, extra || {});
function tgOn(w, h, o) { o = o || {}; _tg.el = null; _tg.drag = null; __tg = tgBox(w, h); tgBind(__tg); _tg.ctr = { lon: 100, lat: o.lat == null ? 15 : o.lat, z: o.z || 1 };
  _tg.hl = o.hl || ["TH", "VN"]; _tg.route = o.route || null; _tg.drawn = true; tgPaint(false); return __tg; }
// pressed at the box's centre, moved by each [dx, dy] in turn (an animation frame after each), then lifted (end)
function tripDrag(moves, type, end) {
  const t = type || "mouse", lons = [], lats = [], dragging = []; let x = 140, y = 140;
  vgFire(__tg, "pointerdown", pe(t, 7, x, y));
  for (const [dx, dy] of moves) { x += dx; y += dy; vgFire(window, "pointermove", pe(t, 7, x, y)); vgFrames(1);
    lons.push(_tg.ctr.lon); lats.push(_tg.ctr.lat); dragging.push(__tg.classList.contains("tgdragging")); }
  const was = [_tg.ctr.lon, _tg.ctr.lat];
  const rest = spyCount("vgPaintMap", () => vgFire(window, end || "pointerup", pe(t, 7, x, y, { buttons: 0 })));
  const left = ["pointermove", "pointerup", "pointercancel"].reduce((n, k) => n + vgListeners(window, k).length, 0) + vgListeners(__tg, "lostpointercapture").length;
  return { lons, lats, dragging, rest, still: _tg.ctr.lon === was[0] && _tg.ctr.lat === was[1], after: __tg.classList.contains("tgdragging"), left, drag: _tg.drag }; }
// a finger's swipe (each [dx, dy] a move): whether it turned the globe
function tripTouch(moves) { _tg.ctr = { lon: 100, lat: 15, z: 1 }; const r = tripDrag(moves, "touch"); return { turned: r.lons.concat(r.lats).some((v, i) => v !== (i < r.lons.length ? 100 : 15)) }; }
tgOn(280, 280);
T("trip_live", () => tripDrag([[10, 0], [10, 10], [10, 20]]));
T("trip_clamp", () => { tgOn(280, 280); return tripDrag([[0, 3000]]).lats.pop(); });
T("trip_clamp_up", () => { tgOn(280, 280); return tripDrag([[0, -3000]]).lats.pop(); });
T("trip_q1", () => [tripTouch([[3, 8], [3, 40]]), tripTouch([[9, 1], [9, 30]])]);
// the page's by its first 8 px, yet still ours past the browser's slop and gone sideways: the globe's after all
T("trip_q1_slop", () => [tripTouch([[3, 8], [14, 0]]), tripTouch([[2, 3]]), tripDrag([[2, 2]]).lons.concat([_tg.ctr.lon]), tripDrag([[0, 4]]).lats]);
T("trip_per_frame", () => { tgOn(280, 280); return spyCount("vgPaintMap", () => { for (let i = 0; i < 5; i++) tgPaint(true); }); });
// three moves in one frame: no paint in the moves, one in the frame
T("trip_one_frame", () => { tgOn(280, 280); vgFire(__tg, "pointerdown", pe("mouse", 9, 140, 140));
  const a = spyCount("vgPaintMap", () => { for (let k = 1; k <= 3; k++) vgFire(window, "pointermove", pe("mouse", 9, 140 + 5 * k, 140 + 4 * k)); });
  const b = spyCount("vgPaintMap", () => vgFrames(1)), c = spyCount("vgPaintMap", () => vgFrames(2));
  vgFire(window, "pointerup", pe("mouse", 9, 155, 152, { buttons: 0 })); return [a, b, c]; });
// B1-3 review 1: a moving paint draws at VG_MOVE_PRECISION with hairlines (the Wander List's moving frame), a still one
// at the defaults; a drag while the draw-in runs paints once a frame (the draw-in's frame, moving), never twice
const optSpy = (f) => { const seen = [], real = vgPaintMap; vgPaintMap = function (c, v, l, o) { seen.push([o.precision || null, o.lines || null]); return real.apply(this, arguments); };
  try { f(); } finally { vgPaintMap = real; } return seen; };
T("trip_move_opts", () => { tgOn(280, 280); return [VG_MOVE_PRECISION, optSpy(() => { tgPaint(true); _tg.ctr.lon += 1; tgPaint(false); })]; });
T("trip_drag_drawin", () => { const C = countryCentroids();
  tgOn(280, 280, { route: { legs: [{ a: C.TH, b: C.VN, dashed: false }], stops: [{ ll: C.TH, label: "1" }, { ll: C.VN, label: "2" }] } });
  _tg.drawn = false; _tg.t = 0; _tg.vis = true; tgDrawIn(); const pending = !!_tg.raf, f0 = _tg.frames;
  vgFire(__tg, "pointerdown", pe("mouse", 11, 140, 140));
  const seen = optSpy(() => { for (let k = 1; k <= 3; k++) { vgFire(window, "pointermove", pe("mouse", 11, 140 + 6 * k, 140 + 3 * k)); vgFrames(1); } });
  const dragRaf = _tg.dragRaf; vgFire(window, "pointerup", pe("mouse", 11, 158, 149, { buttons: 0 }));
  if (_tg.raf) { cancelAnimationFrame(_tg.raf); _tg.raf = 0; } _tg.drawn = true;
  return [pending, seen.map((o) => (o[1] === "hair" ? "moving" : "still")), dragRaf, _tg.frames - f0]; });
// B1-3 review 2: a press held still while the route draws in is not a drag yet: the draw-in's frames paint still (the
// map drawn once, sharp, not re-projected each frame at the moving quality), and letting go paints nothing more
T("trip_press_still", () => { const C = countryCentroids();
  tgOn(280, 280, { route: { legs: [{ a: C.TH, b: C.VN, dashed: false }], stops: [{ ll: C.TH, label: "1" }, { ll: C.VN, label: "2" }] } });
  _tg.drawn = false; _tg.t = 0; _tg.vis = true; tgDrawIn(); const f0 = _tg.frames;
  const held = optSpy(() => { vgFire(__tg, "pointerdown", pe("mouse", 13, 140, 140)); for (let i = 0; i < 160 && !_tg.drawn; i++) vgFrames(1); });
  const frames = _tg.frames - f0, after = optSpy(() => { vgFire(window, "pointerup", pe("mouse", 13, 140, 140, { buttons: 0 })); vgFrames(2); });
  if (_tg.raf) { cancelAnimationFrame(_tg.raf); _tg.raf = 0; } _tg.drawn = true;
  return [frames > 10, held.length, after.length, _tg.mapKey !== "", _tg.drag]; });
// a still paint redraws the map only for a new view, size or countries (the overlay every time)
T("trip_still", () => { tgOn(280, 280); const o0 = _tg.ov.ops;
  const a = spyCount("vgPaintMap", () => { tgPaint(false); tgPaint(false); }), ov = _tg.ov.ops !== o0;
  _tg.hl = ["JP"]; const b = spyCount("vgPaintMap", () => tgPaint(false));
  _tg.ctr.lon += 1; const c = spyCount("vgPaintMap", () => tgPaint(false)); return [a, ov, b, c]; });
T("trip_stack", () => { window.devicePixelRatio = 2; const b = tgOn(280, 280), k = b.children, e = _vgDecor.get("trip");
  return { n: k.length, back: k[0] === e.back, map: k[1] === _tg.map, ov: k[2] === _tg.ov, front: e.front, sizes: k.map((c) => [c.width, c.height]),
           backCss: [k[0].style.left, k[0].style.top, k[0].style.width, k[0].style.height], hidden: [k[0].getAttribute("aria-hidden"), k[1].getAttribute("aria-hidden")] }; });
T("trip_dpr", () => [1, 2, 3, 3.5].map((d) => { window.devicePixelRatio = d; tgOn(280, 280); return [_tg.map.width, _tg.ov.width]; }));
// the map canvas: the trip's countries in green, the decoration's front over them (limb gradient, then the rim last);
// the overlay: the tiny places' rings (Singapore) and the route, none of which the map canvas holds
T("trip_layers", () => { window.devicePixelRatio = 2; const C = countryCentroids();
  tgOn(280, 280, { hl: ["SG", "TH"], route: { legs: [{ a: C.TH, b: C.SG, dashed: false }], stops: [{ ll: C.TH, label: "1" }, { ll: C.SG, label: "2" }] }, lat: 5 });
  _tg.home = C.TH; tgPaint(false);
  const m = _tg.map.ops, o = _tg.ov.ops, lastFill = m.reduce((a, op, i) => (/^fill\(path\[/.test(op) ? i : a), -1);
  const grad = m.findIndex((op) => op.startsWith("createRadialGradient")), rim = m.lastIndexOf("strokeStyle=rgba(195,228,255,.7)");
  const ring = (ops) => ops.some((op, i) => op === "stroke()" && (vgStateAt(ops, i) || {}).strokeStyle === "rgba(6,26,52,.4)" && (vgStateAt(ops, i) || {}).lineWidth === 3.4);
  return { hl: hlFills(m), front: lastFill >= 0 && grad > lastFill && rim > grad, shade: m.some((op) => op === "globalCompositeOperation=multiply"),
           ringOv: ring(o), ringMap: ring(m), routeOv: o.some((op, i) => op === "stroke()" && (vgStateAt(o, i) || {}).strokeStyle === "#fff" && (vgStateAt(o, i) || {}).lineWidth === 2),
           marks: _tg.marks.length, routeMap: m.some((op, i) => op === "stroke()" && (vgStateAt(m, i) || {}).strokeStyle === "#fff" && (vgStateAt(m, i) || {}).lineWidth === 2) }; });
// G10: canvasPx of the box's canvases, the halo slot and the light over box x dpr^2, with a 512 px light built first
T("trip_g10", () => { const out = []; for (const [w, h] of [[280, 280], [480, 300], [358, 260]]) for (const d of [1, 1.5, 2, 2.625, 3]) for (const z of [1, 1.45]) {
  vgShade(512); window.devicePixelRatio = d; tgOn(w, h, { z }); const dd = Math.min(d, VG_DPR_MAX);
  out.push([w + "x" + h + "@" + d + " z" + z, Math.round(canvasPx({ dom: __tg.children, slot: "trip" }) / (w * h * dd * dd) * 1000) / 1000]); }
  window.devicePixelRatio = 2; return out; });
T("trip_errors", () => vgErrors.slice());
"""
t16 = jsc_json(TRIP16, {"WORLD": P("public", "world.geojson")}, timeout=180)
if t16.get("error"):
    print("jsc (Task 16):", t16["error"][-1200:])
R_ = 280 / 2 * 0.86
step = lambda c, dx, dy, lm=60: ((((c[0] - dx / (R_ * max(0.2, __import__("math").cos(c[1] * 3.141592653589793 / 180))) / (3.141592653589793 / 180)) % 360) + 540) % 360 - 180,
                                  max(-lm, min(lm, c[1] + dy / R_ / (3.141592653589793 / 180))))
want, c_ = [], (100, 15)
for d_ in [(10, 0), (10, 10), (10, 20)]:
    c_ = step(c_, *d_)
    want.append(c_)
tv = t16.get("trip_live") or {}
lons, lats = tv.get("lons") or [], tv.get("lats") or []
results.append(ok(len(lons) == 3 and all(abs(lons[i] - want[i][0]) < 1e-9 and abs(lats[i] - want[i][1]) < 1e-9 for i in range(3))
                  and lons[0] < 100 and lons[1] < lons[0] and lons[2] < lons[1] and lats[0] == 15 and 15 < lats[1] < lats[2],
                  "trip_live: a mouse drag turns it both ways live (vgDragStep, r %.1f): the longitude on every move (%s), the latitude "
                  "on the 2nd and 3rd (%s), north still up (drag right: the surface goes right; drag down: north comes into view)"
                  % (R_, [round(v, 3) for v in lons], [round(v, 3) for v in lats])))
results.append(ok(tv.get("dragging") == [True, True, True] and tv.get("after") is False and tv.get("rest") == 1 and tv.get("still") is True
                  and tv.get("left") == 0 and tv.get("drag") is None,
                  "  ... grabbing while it moves; letting go moves nothing and draws it once at rest; the listeners gone (%s)"
                  % {k: tv.get(k) for k in ("dragging", "after", "rest", "still", "left")}))
results.append(ok(t16.get("trip_clamp") == 60 and t16.get("trip_clamp_up") == -60, "trip_clamp: the tilt stops at ±60° (G_TILT_MAX) (%s, %s)"
                  % (t16.get("trip_clamp"), t16.get("trip_clamp_up"))))
results.append(ok(t16.get("trip_q1") == [{"turned": False}, {"turned": True}],
                  "trip_q1 (Doug's Q1): a finger's swipe that starts up or down is the page's (pan-y), one that starts sideways turns "
                  "it and then tilts it too (%s)" % t16.get("trip_q1")))
qs = t16.get("trip_q1_slop") or []
results.append(ok(len(qs) == 4 and qs[0] == {"turned": True} and qs[1] == {"turned": False} and qs[2] == [100, 100]
                  and isinstance(qs[3], list) and len(qs[3]) == 1 and abs(qs[3][0] - (15 + 4 / R_ / (3.141592653589793 / 180))) < 1e-9,
                  "  ... the page's by its first 8 px, still ours past 16 and gone sideways: the globe's; a finger under 8 px or a "
                  "mouse under 3 px turns nothing; a mouse 4 px straight down tilts it (any way) (%s)" % qs))
results.append(ok(t16.get("trip_per_frame") == 5, "trip_per_frame: every moving paint re-projects 'lo' (no cached base): %s of 5" % t16.get("trip_per_frame")))
results.append(ok(t16.get("trip_one_frame") == [0, 1, 0], "one paint per animation frame, however many moves came in it ([moves, frame, frames after] %s)"
                  % t16.get("trip_one_frame")))
results.append(ok(t16.get("trip_move_opts") == [1, [[1, "hair"], [None, None]]],
                  "a moving paint draws the map at VG_MOVE_PRECISION with hairline borders and graticule (the Wander List's "
                  "moving frame), the sharp one at rest at the defaults ([VG_MOVE_PRECISION, [moving, still]] %s)" % t16.get("trip_move_opts")))
results.append(ok(t16.get("trip_drag_drawin") == [True, ["moving"] * 3, 0, 3],
                  "a drag while the route draws in: one paint a frame (the draw-in's, moving), the drag scheduling none of its own "
                  "([draw-in pending, paints over 3 frames, drag frame, draw-in frames] %s)" % t16.get("trip_drag_drawin")))
results.append(ok(t16.get("trip_press_still") == [True, 0, 0, True, None],
                  "a press held still through the route's draw-in: no paint re-projects the map (it stays sharp, drawn once), and "
                  "letting go paints nothing more ([draw-in ran, map paints held, map paints after, map at rest, drag] %s)"
                  % t16.get("trip_press_still")))
results.append(ok(t16.get("trip_still") == [0, True, 1, 1],
                  "a still paint (the draw-in's frames, a resize to the same size) redraws the overlay alone; new countries or a new "
                  "view redraw the map ([same, overlay drawn, countries, view] %s)" % t16.get("trip_still")))
ts = t16.get("trip_stack") or {}
results.append(ok(ts.get("n") == 3 and ts.get("back") and ts.get("map") and ts.get("ov") and ts.get("front") is None
                  and ts.get("sizes") == [[280, 280], [560, 560], [560, 560]] and ts.get("backCss") == ["0px", "0px", "280px", "280px"]
                  and ts.get("hidden") == ["true", "true"],
                  "the box at 280x280@2: the halo (slot \"trip\", no front canvas) at its rect, the map canvas and the overlay at 2x (%s)" % ts))
results.append(ok(t16.get("trip_dpr") == [[280, 280], [560, 560], [840, 840], [840, 840]],
                  "the map and overlay canvases at the screen's density up to VG_DPR_MAX (3) (%s)" % t16.get("trip_dpr")))
tl_ = t16.get("trip_layers") or {}
results.append(ok(tl_.get("hl") == "SG,TH" and tl_.get("front") and tl_.get("shade") and tl_.get("ringOv") and not tl_.get("ringMap")
                  and tl_.get("routeOv") and not tl_.get("routeMap") and tl_.get("marks", 0) >= 2,
                  "the map canvas: the trip's countries, lit, the limb and rim drawn over them; the overlay: the tiny places' rings "
                  "and the route above it all (%s)" % tl_))
g10 = t16.get("trip_g10") or []
results.append(ok(len(g10) == 30 and all(r[1] <= 3 for r in g10),
                  "G10: the Trip box's canvases, its halo and the light within 3 x box x dpr^2 at 280x280, 480x300 and 358x260, "
                  "1x-3x, the whole Earth and zoomed (worst %s)" % (max(g10, key=lambda r: r[1]) if g10 else None)))
results.append(ok(t16.get("trip_errors") == [], "no timer or frame threw (%s)" % t16.get("trip_errors")))

def fn_src(name):
    i = APP.find("\nfunction " + name + "(")
    if i < 0:
        return None
    j, depth = APP.find("{", i), 0
    for k in range(j, len(APP)):
        depth += {"{": 1, "}": -1}.get(APP[k], 0)
        if depth == 0:
            return APP[i + 1:k + 1]
    return None
kept = [hashlib.sha256((fn_src(n) or "").encode()).hexdigest()[:16] for n in ("tgProj", "tgArc", "tgOverlay", "tgFit")]
results.append(ok(kept == ["e9b171f18e1edd19", "971c04530c70944a", "95c7cd44c66edcf5", "36a37a95568457f9"],
                  "kept_src: tgProj, tgArc, tgOverlay and tgFit as at 3044ba0 (%s)" % kept))
gone = [n for n in ("globeTurn", "globeRebase", "globeAt", "globeSettle", "G_HOLD", "G_LET_GO", "G_FLICK", "G_CATCH_UP")
        if __import__("re").search(r"\b%s\b" % n, APP)]
results.append(ok(not gone and not os.path.exists(P("scripts", "dev", "globe_drag_check.mjs")) and "const G_TILT_MAX = 60;" in APP,
                  "round 23's raster turn is gone (globeTurn, globeRebase, globeAt, globeSettle, G_HOLD, G_LET_GO, G_FLICK, "
                  "G_CATCH_UP; globe_drag_check.mjs); G_TILT_MAX stays (%s)" % gone))
tgD = fn_src("tgDragStart") or ""
results.append(ok("vgDragStep(" in tgD and "vgDirLock(" in tgD and "G_TILT_MAX" in tgD and "VG_DEAD_PX" in tgD,
                  "tgDragStart turns it by vgDragStep (±G_TILT_MAX), a mouse past VG_DEAD_PX, a finger by vgDirLock"))

print("\n%d/%d passed" % (sum(1 for x in results if x), len(results)))
sys.exit(0 if all(results) else 1)
