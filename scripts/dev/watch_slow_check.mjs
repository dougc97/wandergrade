// watch_slow_check.mjs — Canada's safety notes late, old or missing on a guide (round 33): when What's in season
// becomes visible, where the notes land, layout shift and console errors, a branch against main.
//   WS_BASE=http://127.0.0.1:13311 WS_TIP=http://127.0.0.1:13310 WS_W=1280 WS_MODE=inapp WS_CASES=2000,8000,never \
//     WC_DIR=.harness-backup/r33/wc CDP_TIMEOUT=300 node cdp.mjs ./watch_slow_check.mjs      (under the Chrome lock)
// The check answers /api/watchouts itself, after the case's delay, with WS_BASE's own answer for the country
// (fetched once): ms ("2000"), "never", and with "+asof" (as_of WS_ASOF, default 2 days ago) or "+failed" (the
// empty stand-in, failed: true). Nothing else is held.
// WS_MODE: inapp  the homepage once per server, then openGuideFor for each guide (no server stand-in: the
//                 advisory is held at its level's usual height, and from 900px What's in season waits for it)
//          cold   /guide/<slug> loaded directly, with the server's stand-in
//          bare   the same with the advisory's stand-in taken out of the HTML (a server without Canada's notes in hand)
//          coldasof  cold, the stand-in's source note dated as a kept copy's is (guide_sizers._watchouts)
// WS_GUIDES: slug:ISO,… (default Jordan and Pakistan, Level 3, Japan, Level 1, Uganda, Level 4). WS_SCROLL: top |
// chart (the weather chart at the top of the screen) | season (What's in season's foot at the screen's foot) | safety
// (the advisory at the top). WS_SHOTS=<prefix>: screenshots 5 s after the open and at the end (scripts/dev/shots).
// Checks, tip against base:
//   in time (under 4 s)  What's in season shows when the block has filled, and the same boxes at the end, the same
//                        layout shift and, without as_of, the same words
//   late or never        it shows 4 s after the block started to fill (900px up; under 900px it never waits); the shift
//                        when the notes land is no more than base's, and nothing on screen above the block moves then
// Shifts are held to 0.0005 where both servers' blocks land in one frame. The first guide of a visit asks for
// health.json only once the notes are in, so its health line can land a frame or more after them, in either server,
// and the two steps add up otherwise: 0.004 there (Pakistan at 1000: 0.0304 in one step; in two, 0.0272 on main,
// What's in season uncounted while unseen, and 0.0297 with it on show).
// One line a run, FAIL lines, and "RESULT passed/total". Local servers only; Wikimedia goes through wikicache.mjs.
import { enableWikiCache } from './wikicache.mjs';
const E = process.env, BASE = E.WS_BASE, TIP = E.WS_TIP, MODE = E.WS_MODE || 'inapp', SCROLL = E.WS_SCROLL || 'top';
const W = +E.WS_W || 1280, PHONE = W < 768, H = PHONE ? 844 : 800, CAP = 4000;
const GUIDES = (E.WS_GUIDES || 'jordan:JO,pakistan:PK,japan:JP,uganda:UG').split(',').map((x) => x.split(':'));
const CASES = (E.WS_CASES || '2000,8000,never').split(',').map((c) => { const [d, ...o] = c.split('+');
  return { name: c, delay: d === 'never' ? Infinity : +d, asof: o.includes('asof'), failed: o.includes('failed') }; });
const ASOF = E.WS_ASOF || new Date(Date.now() - 2 * 864e5).toISOString().slice(0, 10);
const LOCAL = /^http:\/\/127\.0\.0\.1:\d+$/;
let pass = 0, total = 0;
const ok = (c, m) => { total++; if (c) pass++; else console.log('  FAIL  ' + m); return c; };

// In the page, frame by frame: when What's in season can be seen, the block's box while it fills and as it lands,
// and the viewport tops of what is above it (and whether it is on screen); and every layout shift no input caused.
const PROBE = `if (location.protocol.startsWith('http')) (function () { window.__sh = []; window.__ws = null;
  var d = function (n) { if (!n) return '?'; if (n.nodeType !== 1) n = n.parentElement || n; if (n.id) return '#' + n.id; var c = (n.className && n.className.baseVal === undefined) ? String(n.className).split(' ')[0] : ''; return n.nodeName.toLowerCase() + (c ? '.' + c : ''); };
  new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { if (e.hadRecentInput) return;
    window.__sh.push([Math.round(e.startTime), +e.value.toFixed(5), (e.sources || []).slice(0, 4).map(function (s) { return d(s.node) + ' ' + Math.round(s.previousRect.top) + '>' + Math.round(s.currentRect.top); })]); }); })
    .observe({ type: 'layout-shift', buffered: true });
  var ABOVE = ['#guideH1', '#guideHero', '#actDetail', '#guideVisa'];
  window.__wsStart = function () { window.__ws = { t0: performance.now(), fill: null, shown: null, land: null, hid: false, b: null, a: null, seasTop: null }; };
  window.__wsStart();
  var topOf = function (q) { var e = document.querySelector(q), r = e && e.getBoundingClientRect(); return r ? [+r.top.toFixed(1), r.bottom > 0 && r.top < innerHeight] : null; };
  (function loop() { var w = window.__ws, h = document.getElementById('guideSafety'), s = document.getElementById('guideSeason'), t = performance.now();
    if (h && s && document.documentElement.getAttribute('data-tab') === 'guide') {
      var f = h.classList.contains('filling'), r = h.getBoundingClientRect(), sr = s.getBoundingClientRect();
      if (f && w.fill === null) w.fill = t;
      if (w.fill !== null && s.querySelector('.seasrow') && !s.querySelector('.gsizer') && sr.height > 0) {
        var v = getComputedStyle(s).visibility === 'visible';
        if (!v) w.hid = true; else if (w.shown === null) w.shown = t; }
      if (w.fill !== null && w.land === null) {
        if (!f) { w.land = t; w.a = { top: +r.top.toFixed(1), h: +r.height.toFixed(1), seas: +sr.top.toFixed(1), above: ABOVE.map(topOf), y: scrollY }; }
        else w.b = { top: +r.top.toFixed(1), h: +r.height.toFixed(1), seas: +sr.top.toFixed(1), above: ABOVE.map(topOf), y: scrollY }; } }
    requestAnimationFrame(loop); })(); })();`;
const BOXES = `(function () { var o = {}, g = document.querySelector('.guidegrid').getBoundingClientRect();
  ['#guideVisa', '#guideSafety', '#bestDetail', '#when-to-go', '#guideSeason', '#guideStay', '#guideInsurance', '.farecol', '.guidegrid + hr'].forEach(function (q) {
    var e = document.querySelector(q); if (!e) return; var r = e.getBoundingClientRect(); o[q] = [r.left - g.left, r.top - g.top, r.width, r.height].map(function (x) { return +x.toFixed(1); }); });
  return { o: o, html: document.getElementById('guideSafety').innerHTML, note: (function (e) { return e ? e.innerText.replace(/\\s+/g, ' ').trim() : ''; })(document.querySelector('#guideWatchouts .wohead, #guideWatchouts summary')) }; })()`;

export default async ({ send, on, evaluate, nav, sleep, errs, shot }) => {
  if (!LOCAL.test(BASE || '') || !LOCAL.test(TIP || '')) { console.log('local servers only (WS_BASE, WS_TIP)'); return; }
  const notes = {};
  for (const [, iso] of GUIDES) notes[iso] = await (await fetch(BASE + '/api/watchouts?iso=' + iso)).json();
  let cur = null, asked = [];
  const answer = (id, iso) => {
    const w = cur.failed ? { iso, source: 'Global Affairs Canada', link: '', watchouts: [], regional: [], failed: true }
      : Object.assign({}, notes[iso] || {}, cur.asof ? { as_of: ASOF } : {});
    const go = () => send('Fetch.fulfillRequest', { requestId: id, responseCode: 200, body: Buffer.from(JSON.stringify(w)).toString('base64'),
      responseHeaders: [{ name: 'Content-Type', value: 'application/json' }, { name: 'Cache-Control', value: 'no-store' }] });
    if (cur.delay !== Infinity) setTimeout(go, cur.delay);
  };
  await enableWikiCache(send, on, {
    patterns: [{ urlPattern: 'http://127.0.0.1:*/api/watchouts*' }].concat(MODE === 'bare' || MODE === 'coldasof' ? [{ urlPattern: 'http://127.0.0.1:*/guide/*', resourceType: 'Document' }] : []),
    other: async (d) => { const id = d.params.requestId, u = new URL(d.params.request.url);
      if (u.pathname === '/api/watchouts') { const iso = u.searchParams.get('iso'); asked.push(iso); answer(id, iso); return; }
      if (/^\/guide\//.test(u.pathname)) {   // the page without its advisory stand-in, or with a dated one
        let s = await (await fetch(u.href)).text();
        const n0 = s.length;
        if (MODE === 'coldasof') s = s.replace(/\(per Global Affairs Canada( — <a>details)/g, (_, x) => '(per Global Affairs Canada, as of ' + dayShort(ASOF) + x);
        else s = s.replace(/<div class="gsizer"[^>]*>(?:(?!<div)[\s\S])*?🛡️[\s\S]*?(?:<div class="guidehealth">[\s\S]*?<\/div>)?<\/div>/g, '');
        cut.push(s.length - n0);
        send('Fetch.fulfillRequest', { requestId: id, responseCode: 200, body: Buffer.from(s).toString('base64'),
          responseHeaders: [{ name: 'Content-Type', value: 'text/html; charset=utf-8' }] }); return;
      }
      send('Fetch.continueRequest', { requestId: id }); },
  });
  const cut = [];
  const dayShort = (iso) => { const p = iso.split('-'); return +p[2] + ' ' + 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[+p[1] - 1] + (+p[0] === new Date().getFullYear() ? '' : ' ' + p[0]); };
  await send('Network.enable');
  await send('Network.setBlockedURLs', { urls: ['*://*.wandergrade.com/*', '*://wandergrade.com/*', '*://*.onrender.com/*', '*://*.cloudflareinsights.com/*', '*://fonts.googleapis.com/*', '*://fonts.gstatic.com/*'] });
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: PHONE });
  await send('Emulation.setTouchEmulationEnabled', PHONE ? { enabled: true, maxTouchPoints: 5 } : { enabled: false });
  await send('Page.addScriptToEvaluateOnNewDocument', { source: PROBE });
  const run = async (server, slug, iso, c, tag) => {
    cur = c; asked = []; const e0 = errs.length; let t0 = 0;
    if (MODE === 'inapp') {
      await evaluate(`(function () { scrollTo(0, 0); delete _watchoutCache[${JSON.stringify(iso)}]; return 1; })()`);
      t0 = await evaluate(`(function () { __wsStart(); openGuideFor(${JSON.stringify(iso)}); return __ws.t0; })()`);
    } else {
      await nav('about:blank', 30);
      await nav(server + '/guide/' + slug, 0);
    }
    // The advisory drawn and waiting for the notes, the reader where WS_SCROLL puts them.
    for (let i = 0; i < 60 && !(await evaluate(`(function () { return !!(__ws && __ws.fill !== null && document.querySelector('#guideSeason .seasrow') && !document.querySelector('#guideSeason .gsizer')); })()`)); i++) await sleep(50);
    await sleep(500);
    if (SCROLL !== 'top') await evaluate(`(function () { var q = ${JSON.stringify(SCROLL)}, e = document.querySelector(q === 'season' ? '#guideSeason' : q === 'chart' ? '#bestDetail' : '#guideSafety'), r = e.getBoundingClientRect();
      scrollTo(0, scrollY + (q === 'season' ? r.bottom - innerHeight + 10 : r.top - 8)); return 1; })()`);
    const until = (c.delay === Infinity ? 5200 : Math.max(c.delay, c.delay >= CAP ? 5200 : 0)) + 900;
    if (E.WS_SHOTS && until > 5000) { for (;;) { const w = await evaluate(`(function () { return performance.now() - __ws.fill; })()`); if (w >= 4900) break; await sleep(Math.min(300, 4900 - w)); }
      await shot([E.WS_SHOTS, tag, slug, W, c.name, 'at5s'].join('-')); }
    for (let i = 0; i < 400; i++) { const w = await evaluate(`(function () { return performance.now() - __ws.fill; })()`); if (typeof w !== 'number' || w >= until) break; await sleep(Math.max(40, Math.min(400, until - w))); }
    const r = await evaluate(`(function () { return { ws: __ws, sh: __sh, box: ${BOXES}, y: scrollY }; })()`);
    if (E.WS_SHOTS) await shot([E.WS_SHOTS, tag, slug, W, c.name, 'end'].join('-'));
    if (r.EXC) return { err: r.EXC };
    const w = r.ws, rel = (t) => (t === null ? null : Math.round(t - w.fill)), sh = r.sh.filter((s) => s[0] >= t0);
    const near = w.land === null ? [] : sh.filter((s) => s[0] >= w.land - 60 && s[0] <= w.land + 700);
    const sum = (l) => +l.reduce((a, s) => a + s[1], 0).toFixed(5);
    const onScreen = (b) => (b && w.a ? b.above.map((t, i) => (t && t[1] && w.a.above[i] ? Math.abs(w.a.above[i][0] - t[0]) : 0)) : [0]);
    return { hid: w.hid, shown: rel(w.shown), land: rel(w.land), b: w.b, a: w.a, cls: sum(sh), landCls: sum(near), near: near.map((s) => s[1] + ' ' + s[2].join(', ')),
      above: Math.max(...onScreen(w.b)), box: r.box, asked: asked.length, y: r.y,
      errs: errs.slice(e0).filter((e) => !/ERR_BLOCKED_BY_CLIENT|favicon|status of 503|status of 504/.test(e)) };
  };
  const got = {};
  for (const [tag, server] of [['base', BASE], ['tip', TIP]]) {
    if (MODE === 'inapp') { await nav('about:blank', 30); await nav(server + '/', 3000); await evaluate(`(async function () { await document.fonts.ready; return 1; })()`); }
    for (const c of CASES) for (const [slug, iso] of GUIDES) {
      const r = got[tag + slug + c.name] = await run(server, slug, iso, c, tag);
      console.log(`${tag} ${slug} @${W} ${MODE} ${SCROLL} notes ${c.name}: ` + (r.err ? 'ERR ' + r.err : `season ${r.hid ? 'waited, shown at ' + r.shown : 'never hidden'}; notes land ${r.land === null ? 'never' : r.land + ' (block ' + (r.b ? r.b.h : '?') + ' -> ' + r.a.h + ' px at y ' + r.a.top + ', season ' + (r.b ? r.b.seas : '?') + ' -> ' + r.a.seas + ')'}; shift ${r.cls} (landing ${r.landCls}${r.near.length ? ': ' + r.near.join(' | ') : ''}); asked ${r.asked}; errors ${r.errs.length}${r.box.note ? '; "' + r.box.note + '"' : ''}`));
    }
  }
  const tol = (a, b) => (a.near.length > 1 || b.near.length > 1 ? 0.004 : 0.0005);
  const near = (a, b, t) => a !== null && b !== null && Math.abs(a - b) <= t;
  for (const c of CASES) for (const [slug] of GUIDES) {
    const b = got['base' + slug + c.name], t = got['tip' + slug + c.name], n = `${slug} @${W} ${MODE} ${SCROLL} notes ${c.name}: `;
    if (!ok(b && t && !b.err && !t.err, n + 'ran')) continue;
    ok(c.delay === Infinity || (t.land !== null && b.land !== null), n + 'the notes never landed');
    ok(!t.errs.length, n + 'console errors ' + t.errs.slice(0, 3).join(' | '));
    ok(t.hid === b.hid, n + `What's in season ${t.hid ? 'waited' : 'was never hidden'}, on base ${b.hid ? 'it waited' : 'it was not'}`);
    const inTime = c.delay < CAP;
    if (inTime) {
      ok(!t.hid || near(t.shown, t.land, 40), n + `shown at ${t.shown}, the block filled at ${t.land}`);
      ok(near(t.land, b.land, 250), n + `the notes land at ${t.land} against ${b.land}`);
      if (!c.asof) {
        ok(JSON.stringify(t.box.o) === JSON.stringify(b.box.o), n + 'boxes differ at the end ' + JSON.stringify(t.box.o) + ' ' + JSON.stringify(b.box.o));
        ok(t.box.html === b.box.html, n + 'the block\'s HTML differs');
        ok(near(t.landCls, b.landCls, tol(t, b)), n + `landing shift ${t.landCls} against ${b.landCls}`);
      }
    } else {
      ok(!t.hid || (t.shown >= CAP - 60 && t.shown <= CAP + 350), n + `shown at ${t.shown}`);
      ok(!b.hid || b.shown === null || b.shown >= Math.min(c.delay, 1e9) - 60, n + `base shown at ${b.shown}`);
      ok(t.landCls <= b.landCls + tol(t, b), n + `landing shift ${t.landCls} against base's ${b.landCls}`);
      ok(t.above <= 0.5, n + `what is above the block moved ${t.above}px as the notes landed`);
    }
    if (c.asof) ok(t.box.note.includes(', as of ' + dayShort(ASOF)), n + 'no date in "' + t.box.note + '"');
  }
  if (cut.length) ok(cut.every((x) => (MODE === 'bare' ? x < 0 : x > 0)), 'the stand-in was changed in every page served ' + cut.join(','));
  console.log(`RESULT ${pass}/${total} @${W} ${MODE} ${SCROLL}`);
};
