// guide_cols_check.mjs — the guide's two columns (round 25): from 900px the fares + FX right under the weather chart on
// the left, over the folded month table, and the stays then What's in season on the right, each column stacking on its
// own (a guide with no stays, data-nostay="1": the fare column in the right column, under any insurance line and above
// What's in season, as before round 25); below 900px every block where it was; and every server stand-in where its
// drawn block lands.
//   GC_BASE=http://127.0.0.1:12800 GC_CASE=place GC_W=1280 GC_GUIDES=japan,egypt CDP_TIMEOUT=50 node cdp.mjs ./guide_cols_check.mjs
// Cases (one width a run):
//   place    from 900px, settled: the fare column in the left column, as wide as the chart, right under it, and the month
//            table right under the fare column; the stays at the top of the right column and What's in season right
//            under them; every block in a column starting where the one before it ends, its own margins apart (no gap
//            the other column opened); with no stays (data-nostay="1") the month table right under the chart and, on the
//            right, the stays + insurance box, the fare column, then What's in season
//   standin  each grid block's box (from the grid's top) as the server paints it (app.js refused: the stand-ins and
//            holds alone) and once app.js has drawn and settled, within 0.5px; and the grid's own top and height
//   phone    below 900px (or from 900px for a guide with no stays, laid out as on the merge base), against GC_REF
//            (the merge base's server, the same data): every element in the grid and the
//            rule, crawler block, newsletter box and footer after it at the same place and size, settled (GC_OPEN=1:
//            the month table opened on both); the stays + insurance box (.staycol, which paints nothing) now holds
//            the stays' 20px top margin inside it (a flex item of .gtail), so only its foot and sides are compared (its
//            sides alone when it is empty: a Level 4 guide's, no height, sits 14px higher)
//   measure  appends one JSON line per guide to GC_OUT: the two columns' bottoms in the grid (lb, rb), the grid's height,
//            the fare column's height and which column each block is in
// Env: GC_GUIDES slugs (default japan), GC_DARK=1, GC_INAPP=ISO (place / phone / measure: the homepage, then the guide
//   tab for ISO, openGuideFor: no stand-ins), GC_SETTLE ms after load (default 4000; measure 2500)
// Local servers only; production hosts are refused; Wikipedia and Wikimedia go through wikicache.mjs. Prints PASS/FAIL
// lines and "RESULT passed/total"; keep a run under ~50 s (one Chrome at a time).
import fs from 'node:fs';
import { enableWikiCache } from './wikicache.mjs';

const E = process.env, BASE = E.GC_BASE, REF = E.GC_REF, CASE = E.GC_CASE || 'place';
const W = +E.GC_W || 1280, PHONE = W < 768, H = PHONE ? 844 : W < 900 ? 1024 : 900;
const GUIDES = (E.GC_GUIDES || 'japan').split(',').filter(Boolean);
const SETTLE = +E.GC_SETTLE || (CASE === 'measure' ? 2500 : 4000);
const TOL = 0.5;
const results = [];
const ok = (c, m) => { results.push(!!c); console.log((c ? '  PASS  ' : '  FAIL  ') + m); return !!c; };
const BLOCK = ['*://*.wandergrade.com/*', '*://wandergrade.com/*', '*://*.onrender.com/*', '*://*.cloudflareinsights.com/*'];

// Every grid block's box from the grid's top-left, and every element under the grid (keyed through the column
// wrappers, which are no box on a phone), what follows the grid, and each block's column from 900px.
const SNAP = `(function () {
  var grid = document.querySelector('.guidegrid'); if (!grid) return { error: 'no grid' };
  var G = grid.getBoundingClientRect(), sy = scrollY;
  var r = function (el) { if (!el) return null; var cs = getComputedStyle(el), b = el.getBoundingClientRect();
    return { x: b.left - G.left, y: b.top - G.top, w: b.width, h: b.height, ay: b.top + sy, d: cs.display,
      mt: parseFloat(cs.marginTop) || 0, mb: parseFloat(cs.marginBottom) || 0, sz: !!el.querySelector('.gsizer') }; };
  var Q = { visa: '#guideVisa', safety: '#guideSafety', chart: '#bestDetail', fold: '#when-to-go', season: '#guideSeason',
    farecol: '.guidegrid .farecol', fares: '#guideFares', fx: '#guideFx', irule: '.guidegrid hr', staycol: '.guidegrid .staycol',
    stay: '#guideStay', ins: '#guideInsurance', lcol: '.guidegrid .lcol', gcol: '.guidegrid .gcol', gtail: '.guidegrid .gtail',
    orule: '.guidegrid + hr', ssr: '.ssrguide', sub: '#subscribe', foot: 'footer' };
  var B = {}; for (var k in Q) B[k] = r(document.querySelector(Q[k]));
  var WRAP = /^(lcol|gcol|gtail)$/;
  var key = function (el) { if (el.id) return '#' + el.id; var parts = [], e = el;
    while (e && e !== grid && !e.id) { var p = e.parentElement, c0 = e.classList[0] || '';
      if (!WRAP.test(c0)) { var i = 0; for (var s of p.children) { if (s === e) break; if (s.tagName === e.tagName && (s.classList[0] || '') === c0) i++; }
        parts.unshift(e.tagName.toLowerCase() + (c0 ? '.' + c0 : '') + (i ? ':' + i : '')); }
      e = p; }
    return (e && e !== grid ? '#' + e.id : 'grid') + '>' + parts.join('>'); };
  var all = {};
  grid.querySelectorAll('*').forEach(function (el) { if (/^(SCRIPT|TEMPLATE|STYLE)$/.test(el.tagName) || WRAP.test(el.classList[0] || '')) return;
    if (getComputedStyle(el).display === 'none') return;
    var b = el.getBoundingClientRect(), k = key(el); while (all[k]) k += '+';
    all[k] = [b.left, b.top + sy, b.width, b.height]; });
  ['orule', 'ssr', 'sub', 'foot'].forEach(function (k) { if (B[k]) all['after>' + k] = [B[k].x + G.left, B[k].ay, B[k].w, B[k].h]; });
  var mid = G.width / 2, cols = { L: [], R: [] };
  ['visa', 'safety', 'chart', 'farecol', 'fold', 'stay', 'ins', 'season'].forEach(function (k) { var b = B[k];
    if (!b || b.d === 'none' || b.h <= 0) return; cols[b.x < mid - 1 ? 'L' : 'R'].push(k + ':' + Math.round(b.y + b.h)); });
  var side = function (k) { return cols.L.some(function (x) { return x.indexOf(k + ':') === 0; }) ? 'L' : 'R'; };
  var lb = 0, rb = 0; ['visa', 'safety', 'chart', 'farecol', 'fold', 'stay', 'ins', 'season'].forEach(function (k) { var b = B[k];
    if (!b || b.d === 'none' || b.h <= 0) return; if (side(k) === 'L') lb = Math.max(lb, b.y + b.h); else rb = Math.max(rb, b.y + b.h); });
  var sc = document.querySelector('.guidegrid .staycol'), scs = sc && getComputedStyle(sc);
  var stayPaint = scs ? [scs.backgroundColor, scs.backgroundImage, scs.borderTopWidth, scs.borderBottomWidth, scs.boxShadow, scs.outlineStyle].join(' ') : '';
  var g = document.getElementById('tab-guide');
  return { gridH: G.height, gridW: G.width, gridTop: G.top + sy, docH: document.documentElement.scrollHeight, B: B, all: all, cols: cols,
    stayPaint: stayPaint, lb: lb, rb: rb, level: g.getAttribute('data-level'), fm: g.getAttribute('data-fm'), nostay: g.getAttribute('data-nostay'),
    open: !!(document.getElementById('when-to-go') || {}).open };
})()`;

export default async ({ send, on, evaluate, nav, sleep, errs, scheme }) => {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(BASE || '') || (REF && !/^http:\/\/127\.0\.0\.1:\d+$/.test(REF))) { console.log('local servers only (GC_BASE, GC_REF)'); return; }
  await enableWikiCache(send, on);
  await send('Network.enable');
  const foreign = {};
  on((d) => { if (d.method !== 'Network.requestWillBeSent') return; try { const u = new URL(d.params.request.url);
    if (/^https?:$/.test(u.protocol) && !/^(127\.0\.0\.1|localhost)$/.test(u.hostname) && !/(^|\.)(wikipedia|wikimedia)\.org$/.test(u.hostname)) foreign[u.hostname] = (foreign[u.hostname] || 0) + 1; } catch (e) {} });
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: PHONE ? 3 : 2, mobile: PHONE });
  await send('Emulation.setTouchEmulationEnabled', PHONE ? { enabled: true, maxTouchPoints: 5 } : { enabled: false });
  if (PHONE) await send('Emulation.setUserAgentOverride', { userAgent: 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Mobile Safari/537.36' });
  await scheme(E.GC_DARK === '1');
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `if (location.protocol.startsWith('http')) { window.__cls = 0;
    new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { if (!e.hadRecentInput) window.__cls += e.value; }); }).observe({ type: 'layout-shift', buffered: true }); }` });
  // One load of a guide (or of the homepage's guide tab), settled; nojs: app.js refused, the page as the server painted it.
  const load = async (base, slug, nojs) => {
    await send('Network.setBlockedURLs', { urls: nojs ? BLOCK.concat(['*/app.js*', '*/app.min.js*']) : BLOCK });
    await nav('about:blank', 50);
    if (E.GC_INAPP && !nojs) { await nav(base + '/', SETTLE); await evaluate(`(function () { openGuideFor(${JSON.stringify(E.GC_INAPP)}); return 1; })()`); }
    else await nav(base + '/guide/' + slug, nojs ? 1200 : SETTLE);
    if (!nojs) for (let i = 0; i < 40; i++) { if (!(await evaluate(`(function () { return !!document.querySelector('#tab-guide .farecol.loading, #guideSafety.filling, #guideStay:empty:not([hidden])'); })()`))) break; await sleep(250); }
    await evaluate(`(async function () { await document.fonts.ready; return 1; })()`);
    if (E.GC_OPEN === '1') { await evaluate(`(function () { var f = document.getElementById('when-to-go'); if (f) f.open = true; return 1; })()`); await sleep(300); }
    await sleep(250);
    const s = await evaluate(SNAP);
    s.cls = await evaluate(`(function () { return window.__cls || 0; })()`);
    return s;
  };
  const vis = (b) => b && b.d !== 'none' && b.h > 0;
  const near = (a, b) => Math.abs(a - b) <= TOL;
  const f1 = (x) => Math.round(x * 10) / 10;
  for (const slug of E.GC_INAPP ? [E.GC_INAPP] : GUIDES) {
    if (CASE === 'place') {
      const s = await load(BASE, slug); const B = s.B; if (s.error) { ok(false, `${slug} ${s.error}`); continue; }
      const under = (a, b) => near(B[b].y, B[a].y + B[a].h + B[a].mb + B[b].mt);
      const bad = [];
      if (!(near(B.lcol.x, 0) && near(B.lcol.y, 0))) bad.push('visa + safety not at the top left');
      if (!under('lcol', 'chart') || !near(B.chart.x, 0)) bad.push('chart not right under visa + safety');
      if (s.nostay === '1') {   // no stays: the right column's box is .gtail (.gcol none), the fare column under any insurance line
        const R = B.gtail, sc = B.staycol && B.staycol.d !== 'none';
        if (vis(B.fold) && !(near(B.fold.x, 0) && under('chart', 'fold'))) bad.push(`month table not right under the chart (${f1(B.fold.y)})`);
        if (!(R && R.x > s.gridW / 2 && near(R.w, B.chart.w) && near(R.y, 0))) bad.push(`right column not at the top right (${R ? f1(R.x) + ', ' + f1(R.y) : 'none'})`);
        if (sc && R && !near(B.staycol.y, R.y + B.staycol.mt)) bad.push('stays + insurance box not first on the right');
        if (!(B.farecol.x > s.gridW / 2 && near(B.farecol.w, B.chart.w) && (sc ? under('staycol', 'farecol') : R && near(B.farecol.y, R.y + B.farecol.mt)))) bad.push(`fare column not next on the right (x ${f1(B.farecol.x)} y ${f1(B.farecol.y)})`);
        if (vis(B.season) && !under('farecol', 'season')) bad.push(`What's in season not right under the fare column (${f1(B.season.y)})`);
      } else {
      if (!(near(B.farecol.x, 0) && near(B.farecol.w, B.chart.w) && under('chart', 'farecol'))) bad.push(`fare column not right under the chart (x ${f1(B.farecol.x)} y ${f1(B.farecol.y)} w ${f1(B.farecol.w)}; chart foot ${f1(B.chart.y + B.chart.h)})`);
      if (vis(B.fold) && !(near(B.fold.x, 0) && under('farecol', 'fold'))) bad.push(`month table not right under the fare column (${f1(B.fold.y)})`);
      if (!(B.gcol.x > s.gridW / 2 && near(B.gcol.w, B.chart.w) && near(B.gcol.y, 0))) bad.push(`right column not at the top right (${f1(B.gcol.x)}, ${f1(B.gcol.y)})`);
      if (vis(B.staycol) && !near(B.staycol.y, B.gcol.y + B.staycol.mt)) bad.push('stays not first on the right');
      if (vis(B.season) && !(vis(B.staycol) ? under('staycol', 'season') : near(B.season.y, B.gcol.y + B.season.mt))) bad.push(`What's in season not right under the stays (${f1(B.season.y)})`);
      }
      if (vis(B.irule)) bad.push('the phone rule shows');
      ok(!bad.length, `${slug} @${W} place${s.nostay ? ' (nostay ' + s.nostay + ')' : ''}: lb ${f1(s.lb)} rb ${f1(s.rb)} grid ${f1(s.gridH)} fares ${f1(B.farecol.h)}${bad.length ? ' — ' + bad.join('; ') : ''}`);
    } else if (CASE === 'standin') {
      const a = await load(BASE, slug, true), b = await load(BASE, slug, false);
      if (a.error || b.error) { ok(false, `${slug} ${a.error || b.error}`); continue; }
      const off = [];
      for (const k of ['visa', 'safety', 'chart', 'fold', 'farecol', 'fares', 'fx', 'stay', 'ins', 'season', 'irule', 'orule']) {
        const p = a.B[k], q = b.B[k];
        if (!vis(p) && !vis(q)) continue;
        if (!vis(p) || !vis(q) || !near(p.y, q.y) || !near(p.h, q.h) || !near(p.x, q.x)) off.push(`${k} ${vis(p) ? f1(p.y) + '+' + f1(p.h) : 'none'} -> ${vis(q) ? f1(q.y) + '+' + f1(q.h) : 'none'}`);
      }
      const gt = b.gridTop - a.gridTop, gh = b.gridH - a.gridH;
      ok(!off.length && Math.abs(gh) <= TOL, `${slug} @${W} standin: grid ${f1(a.gridH)} -> ${f1(b.gridH)} (top ${gt >= 0 ? '+' : ''}${f1(gt)}) cls ${b.cls.toFixed(4)}${off.length ? ' — ' + off.join('; ') : ''}`);
    } else if (CASE === 'phone') {
      if (!REF) { ok(false, 'phone needs GC_REF'); break; }
      const a = await load(REF, slug), b = await load(BASE, slug);
      if (a.error || b.error) { ok(false, `${slug} ${a.error || b.error}`); continue; }
      const diff = [], only = [];
      for (const k of Object.keys(a.all)) { if (!b.all[k]) { only.push('-' + k); continue; }
        const d = a.all[k].map((v, i) => b.all[k][i] - v);
        if (k === 'grid>div.staycol') d.splice(1, 3, a.all[k][3] || b.all[k][3] ? (b.all[k][1] + b.all[k][3]) - (a.all[k][1] + a.all[k][3]) : 0, d[2]);
        if (d.some((x) => Math.abs(x) > TOL)) diff.push(k + ' ' + d.map(f1).join('/')); }
      if (b.stayPaint && b.stayPaint !== 'rgba(0, 0, 0, 0) none 0px 0px none none') diff.push('.staycol paints: ' + b.stayPaint);
      for (const k of Object.keys(b.all)) if (!a.all[k]) only.push('+' + k);
      ok(!diff.length && !only.length && Math.abs(b.docH - a.docH) <= 1,
        `${slug} @${W} phone: ${Object.keys(a.all).length} boxes, page ${a.docH} -> ${b.docH}${a.open ? ' (opened)' : ''}${diff.length ? ' — moved: ' + diff.slice(0, 6).join('; ') + (diff.length > 6 ? ` (+${diff.length - 6})` : '') : ''}${only.length ? ' — only in one: ' + only.slice(0, 6).join(', ') : ''}`);
    } else if (CASE === 'measure') {
      const s = await load(BASE, slug); if (s.error) { console.log('  ERR ', slug, s.error); continue; }
      const line = { slug, w: W, inapp: E.GC_INAPP || null, lb: f1(s.lb), rb: f1(s.rb), gridH: f1(s.gridH), fareH: f1(s.B.farecol ? s.B.farecol.h : 0), cols: s.cols, level: s.level, fm: s.fm };
      if (E.GC_OUT) fs.appendFileSync(E.GC_OUT, JSON.stringify(line) + '\n');
      ok(s.lb > 0 && s.rb >= 0, `${slug} @${W} measure: lb ${line.lb} rb ${line.rb} grid ${line.gridH} fares ${line.fareH}`);
    }
  }
  ok(!Object.keys(foreign).length, `no request left for another host ${JSON.stringify(foreign)}`);
  console.log(`RESULT ${results.filter(Boolean).length}/${results.length}`);
};
