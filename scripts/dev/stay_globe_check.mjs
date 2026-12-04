// stay_globe_check.mjs — the guide's "Where to stay" globe (round 17): drawn, a chip tap moving only the pin,
// month clicks, world.geojson landing late, fast guide switching, the first reader after a restart, an in-app
// switch while a list is on its way, both themes, cold layout shift, memory over guide switches, and a resize.
//   SG_BASE=http://127.0.0.1:11720 SG_CASE=draw SG_W=390 CDP_TIMEOUT=50 node cdp.mjs ./stay_globe_check.mjs
// Env:
//   SG_BASE    the local server (never production)
//   SG_CASE    draw | chip | month | late_world | stay_globe_switch_race | restart | inapp_pending | theme | cls | mem | resize
//   SG_W       viewport width (below 768: a phone, touch + a phone UA, 2x)
//   SG_GUIDES  draw / theme: guide slugs, comma list (draw: egypt,portugal,ethiopia; theme: portugal)
//   SG_GUIDE   cls / restart: one guide slug (cls: egypt; restart: portugal)
//   SG_END     restart: allowed | dnt — the third /api/advisories answer is clean, or marks Portugal dnt ["ca"]
//   SG_TO      inapp_pending: the ISO switched to in-app (default SA: dnt ["de"] once the lists land; JP: stays)
//   SG_KEEPBOX=1  inapp_pending: the page as served with the box (an edge copy from before the restart), the
//              advisories alone saying a list is pending
//   SG_SCROLL  cls / restart: px to scroll to once the page is that tall ('' = stay at the top)
//   SG_BASELINE=1  a tree without the globe (the merge base): cls and restart only report, never fail on the box
//   SG_SHOTS   theme: the folder for the PNGs (default shots/ beside cdp.mjs)
// The guide document and /api/advisories go through the page's Fetch interception (restart rewrites them, as a
// server with a list on its way would serve them); production hosts are refused; Wikipedia and Wikimedia go
// through wikicache.mjs; /api/geo answers {}. Each case prints PASS/FAIL lines and "RESULT passed/total" (cls and
// restart also print "CLS {...}"); keep a case under ~50 s (one Chrome at a time).
import fs from 'node:fs'; import { fileURLToPath } from 'node:url';
import { enableWikiCache } from './wikicache.mjs';

const BASE = process.env.SG_BASE || 'http://127.0.0.1:11720';
const CASE = process.env.SG_CASE || 'draw';
const W = +process.env.SG_W || 1280, H = W < 768 ? 844 : 900, PHONE = W < 768;
const BASELINE = process.env.SG_BASELINE === '1';
const results = [];
const ok = (c, m) => { results.push(!!c); console.log((c ? '  PASS  ' : '  FAIL  ') + m); return !!c; };
const BOX = '<div class="stayglobe" aria-hidden="true"></div>';
const SLUG_ISO = { egypt: 'EG', portugal: 'PT', ethiopia: 'ET', japan: 'JP', russia: 'RU', singapore: 'SG', chile: 'CL', netherlands: 'NL' };
const PIN_GAP = 13;   // app.js SG_PIN_GAP: drawn pins at least this far apart
// A pending answer as a server with Canada's and Germany's lists still on their way gives it: dnt_pending, and
// none of their marks yet.
const PEND = ['ca', 'de'];
const pendingAnswer = (j) => {
  const o = JSON.parse(JSON.stringify(j));
  o.dnt_pending = PEND.slice(); delete o.dnt_failed;
  for (const it of o.items || []) if (Array.isArray(it.dnt)) { it.dnt = it.dnt.filter((s) => !PEND.includes(s)); if (!it.dnt.length) delete it.dnt; }
  const un = o.dnt_unlisted || {};
  for (const k of Object.keys(un)) { if (Array.isArray(un[k])) { un[k] = un[k].filter((s) => !PEND.includes(s)); if (!un[k].length) delete un[k]; } else delete un[k]; }
  return o;
};

async function intercept({ send, on, sleep }, opt = {}) {
  let wiki = null;
  await enableWikiCache((m, p) => (m === 'Fetch.enable' ? Promise.resolve() : send(m, p)), (fn) => { wiki = fn; });
  const st = { refused: [], third: [], adv: [], advN: 0, world: 0, doc: [] };
  const fulfill = (id, body, type, code = 200) => send('Fetch.fulfillRequest', { requestId: id, responseCode: code,
    responseHeaders: [{ name: 'Content-Type', value: type }, { name: 'Cache-Control', value: 'no-store' }],
    body: Buffer.from(body).toString('base64') });
  on(async (d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const id = d.params.requestId, u = new URL(d.params.request.url);
    if (/(^|\.)wandergrade\.com$|onrender\.com$|cloudflareinsights|prf\.hn$|hostelworld|stay22|booking\.com|travelpayouts|aviasales|tp\.media|gc\.ca$/.test(u.hostname)) {
      st.refused.push(u.hostname); return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' });
    }
    if (/wikipedia\.org$|wikimedia\.org$/.test(u.hostname)) return wiki(d);
    if (u.hostname !== '127.0.0.1') { st.third.push(u.hostname); return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' }); }
    if (u.pathname === '/api/geo') return fulfill(id, '{}', 'application/json');
    if (u.pathname === '/world.geojson') { st.world++; if (opt.worldDelay) await sleep(opt.worldDelay); }
    if (opt.doc && u.pathname.startsWith('/guide/') && d.params.resourceType === 'Document') {
      const r = await fetch(u.href); const t = await r.text(); const out = opt.doc(t);
      st.doc.push({ path: u.pathname, had: t.includes(BOX), has: out.includes(BOX) });
      return fulfill(id, out, 'text/html; charset=utf-8', r.status);
    }
    if (opt.adv && u.pathname === '/api/advisories') {
      const n = st.advN++; const r = await fetch(u.href); const j = await r.json();
      const out = opt.adv(j, n); st.adv.push({ q: u.search, pending: out.dnt_pending || null });
      return fulfill(id, JSON.stringify(out), 'application/json', r.status);
    }
    return send('Fetch.continueRequest', { requestId: id });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  return st;
}

// Per frame, on every change: #guideStay's height, what it holds (the stand-in, with or without the box; the
// drawn block; empty), hidden, its held min-height, the globe box's height / data-iso / data-drawn, the guide on
// show, _sg's country and pins (absent on a tree without the globe). Plus CLS with its shift sources.
const RECORDER = `if (location.protocol.startsWith('http')) {
  const desc = (n) => { if (!n || n.nodeType !== 1) return '?'; let s = n.id ? '#' + n.id : n.tagName + (typeof n.className === 'string' && n.className ? '.' + n.className.trim().split(/\\s+/).slice(0, 2).join('.') : '');
    if (!n.id && n.parentElement) { const p = n.parentElement; s = (p.id ? '#' + p.id : p.tagName + (typeof p.className === 'string' && p.className ? '.' + p.className.trim().split(/\\s+/)[0] : '')) + '>' + s; } return s.slice(0, 60); };
  window.__cls = 0; window.__shifts = []; window.__rec = []; window.__scrolled = null;
  new PerformanceObserver((l) => { for (const e of l.getEntries()) { if (e.hadRecentInput) continue; window.__cls += e.value;
    window.__shifts.push({ t: Math.round(e.startTime), v: +e.value.toFixed(5), src: (e.sources || []).slice(0, 4).map((s) => [desc(s.node), Math.round(s.previousRect.y), Math.round(s.currentRect.y), Math.round(s.previousRect.height), Math.round(s.currentRect.height)]) }); } })
    .observe({ type: 'layout-shift', buffered: true });
  const SY = +(${JSON.stringify(process.env.SG_SCROLL || '0')});
  let last = '';
  const tick = () => {
    const st = document.getElementById('guideStay');
    if (st) {
      const b = st.querySelector('.stayglobe'), sz = st.querySelector('.gsizer');
      let g = null, sgi = null, pins = null;
      try { g = ccGuideIso; } catch (e) {}
      try { sgi = _sg.iso; pins = _sg.pins.map((p) => p.n + (p.on ? '*' : '')).join('|'); } catch (e) {}
      const r = [Math.round(st.getBoundingClientRect().height * 10) / 10,
        sz ? (sz.querySelector('.stayglobe') ? 'sizer+box' : 'sizer') : st.firstChild ? (b ? 'drawn+box' : 'drawn') : 'empty',
        st.hidden ? 'hidden' : '', st.style.minHeight || '', b ? Math.round(b.getBoundingClientRect().height * 10) / 10 : null,
        b ? (b.dataset.iso || '') : null, b ? (b.dataset.drawn || '') : null, g, sgi, pins, st.dataset.sg || ''];
      const k = JSON.stringify(r);
      if (k !== last) { window.__rec.push([Math.round(performance.now())].concat(r)); last = k; }
    }
    const de = document.documentElement;
    if (SY && !window.__scrolled && de && de.scrollHeight >= SY + innerHeight) { scrollTo(0, SY); window.__scrolled = [Math.round(performance.now()), Math.round(scrollY)]; }
    if (performance.now() < 40000) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}`;

// The stays block, drawn: the box, its canvas, its pixels and the pins.
const STATE = `(() => {
  const st = document.getElementById('guideStay'), b = st && st.querySelector('.stayglobe'), cv = b && b.querySelector('canvas');
  const o = { stayH: st ? Math.round(st.getBoundingClientRect().height * 10) / 10 : null, hidden: st ? st.hidden : null, box: !!b };
  if (!b) return o;
  const r = b.getBoundingClientRect();
  Object.assign(o, { boxW: Math.round(r.width * 10) / 10, boxH: Math.round(r.height * 10) / 10, iso: b.dataset.iso || null, drawn: b.dataset.drawn || null,
    cvW: cv ? cv.width : null, cvH: cv ? cv.height : null, dpr: Math.min(devicePixelRatio || 1, 2), cvAria: cv ? cv.getAttribute('aria-hidden') : null });
  try { o.guide = ccGuideIso; o.sgIso = _sg.iso; o.pins = _sg.pins.map((p) => ({ n: p.n, on: p.on, x: +p.x.toFixed(2), y: +p.y.toFixed(2), ax: +p.ax.toFixed(2), ay: +p.ay.toFixed(2) }));
    o.gap = 1e9; for (const p of o.pins) for (const q of o.pins) if (p !== q) o.gap = Math.min(o.gap, +Math.hypot(p.x - q.x, p.y - q.y).toFixed(2));
    o.spots = (_stayCoords && _stayCoords[ccGuideIso] || []).filter((x) => x && x.ll && x.n).map((x) => x.n); o.idx = _staySpotIdx; } catch (e) { o.err = String(e); }
  if (cv && cv.width) {
    const d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data;
    let op = 0, hl = 0, n = d.length / 4;
    for (let i = 0; i < d.length; i += 4) { if (d[i + 3] === 255) op++; if (d[i + 3] === 255 && d[i] < 40 && d[i + 1] > 60 && d[i + 2] < 70 && d[i + 1] > 2 * d[i + 2]) hl++; }
    o.opaque = +(op / n).toFixed(3); o.hlPx = hl;
  }
  return o;
})()`;

const wait = async (evaluate, sleep, expr, ms = 15000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { if (await evaluate(expr)) return true; await sleep(150); }
  return false;
};
const drawnGlobe = `(() => { const b = document.querySelector('#guideStay .stayglobe'); return !!b && b.dataset.drawn === 'globe'; })()`;
const url = (slug) => `${BASE}/guide/${slug}?cb=${Date.now()}`;
// the guide's globeRaster calls, counted from now on (app.js calls it through the global binding)
const COUNT_RASTER = `(() => { window.__gr = 0; if (!window.__grWrapped) { const o = globeRaster; globeRaster = function () { window.__gr++; return o.apply(this, arguments); }; window.__grWrapped = 1; } return 1; })()`;

export default async (ctx) => {
  const { send, evaluate, setSize, scheme, nav, sleep, errs } = ctx;
  await send('Page.addScriptToEvaluateOnNewDocument', { source: RECORDER });
  await send('Network.enable'); await send('Network.setCacheDisabled', { cacheDisabled: true });
  const tag = `${CASE}@${W}`;
  const opt = {};
  if (CASE === 'late_world') opt.worldDelay = 3000;
  if (CASE === 'stay_globe_switch_race') opt.worldDelay = 2000;
  if (CASE === 'restart') {
    const END = process.env.SG_END || 'allowed';
    opt.doc = (t) => t.replace(BOX, '');
    opt.adv = (j, n) => {
      const o = JSON.parse(JSON.stringify(j));
      if (n < 2) return pendingAnswer(j);
      delete o.dnt_pending; delete o.dnt_failed;
      if (END === 'dnt') for (const it of o.items || []) if (it.iso === 'PT') it.dnt = ['ca'];
      return o;
    };
  }
  const TO = process.env.SG_TO || 'SA';
  if (CASE === 'inapp_pending') {
    if (process.env.SG_KEEPBOX !== '1') opt.doc = (t) => t.replace(BOX, '');
    opt.adv = (j, n) => {
      if (n < 2) return pendingAnswer(j);
      const o = JSON.parse(JSON.stringify(j));   // the lists in hand: Saudi Arabia dnt ["de"], Japan clear
      delete o.dnt_pending; delete o.dnt_failed;
      return o;
    };
  }
  const st = await intercept(ctx, opt);
  await setSize(W, H, PHONE);
  if (CASE === 'mem' || CASE === 'resize') await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 2, mobile: PHONE });

  if (CASE === 'draw') {
    for (const slug of (process.env.SG_GUIDES || 'egypt,portugal,ethiopia').split(',')) {
      const iso = SLUG_ISO[slug];
      await nav(url(slug), 1500);
      const done = await wait(evaluate, sleep, drawnGlobe);
      await sleep(400);
      const s = await evaluate(STATE), rec = await evaluate('window.__rec');
      const sizer = (rec || []).filter((r) => r[2] === 'sizer+box').pop(), drawn = (rec || []).filter((r) => r[2] === 'drawn+box').pop();
      const wantBox = PHONE ? 240 : 300;
      ok(done && s.drawn === 'globe' && s.iso === iso && s.sgIso === iso, `${tag} ${slug}: the box drawn, data-drawn globe, data-iso ${iso} (${s.drawn}, ${s.iso})`);
      ok(s.boxH === wantBox && s.cvW === Math.round(s.boxW * s.dpr) && s.cvH === Math.round(s.boxH * s.dpr) && s.cvAria === 'true',
        `${tag} ${slug}: box ${s.boxW}x${s.boxH} (want height ${wantBox}), canvas ${s.cvW}x${s.cvH} at ${s.dpr}x, aria-hidden`);
      ok(s.opaque > 0.3 && s.hlPx > 50, `${tag} ${slug}: opaque pixels ${s.opaque}, the highlight green on ${s.hlPx} px`);
      const chosen = (s.pins || []).filter((p) => p.on);
      ok(s.pins && s.pins.length === s.spots.length && chosen.length === 1 && chosen[0].n === s.spots[s.idx]
         && s.pins.every((p) => s.spots.includes(p.n)),
        `${tag} ${slug}: a pin per spot (${(s.pins || []).length}/${(s.spots || []).length}), the chosen one ${chosen.map((p) => p.n)}`);
      ok(s.pins && (s.pins.length < 2 || s.gap >= PIN_GAP) && s.pins.every((p) => p.x >= 8 && p.y >= 8 && p.x <= s.boxW - 8 && p.y <= s.boxH - 8),
        `${tag} ${slug}: every pin shows: the drawn pins at least ${PIN_GAP}px apart (closest ${s.gap}), 8px inside the box`);
      ok(!!sizer && !!drawn && sizer[1] === drawn[1], `${tag} ${slug}: #guideStay stand-in ${sizer && sizer[1]}px == drawn ${drawn && drawn[1]}px`);
    }
  } else if (CASE === 'chip') {
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(400);
    await evaluate(COUNT_RASTER);
    const a = await evaluate(STATE);
    await evaluate(`(() => { window.__cv = document.querySelector('#guideStay .stayglobe canvas'); return 1; })()`);
    await evaluate(`(() => { document.querySelector('#guideStay .staychip[data-si="1"]').click(); return 1; })()`);
    await sleep(500);
    const b = await evaluate(STATE);
    const same = await evaluate(`(() => document.querySelector('#guideStay .stayglobe canvas') === window.__cv)()`);
    const gr = await evaluate('window.__gr');
    const pa = (a.pins || []).find((p) => p.on), pb = (b.pins || []).find((p) => p.on);
    const moved = pa && pb ? Math.hypot(pa.x - pb.x, pa.y - pb.y) : 0;
    ok(same, `${tag} PT: a chip tap keeps the same canvas node`);
    ok(gr === 0, `${tag} PT: no globeRaster call for a chip tap (${gr})`);
    ok(pb && pb.n === 'Algarve' && moved >= 5, `${tag} PT: the chosen pin moves to the Algarve, ${moved.toFixed(1)}px (from ${pa && pa.n})`);
    ok(a.stayH === b.stayH && b.iso === 'PT' && b.drawn === 'globe', `${tag} PT: the block keeps its height (${a.stayH} -> ${b.stayH}), data-iso PT`);
    // Singapore: four spots within 1.2 km, every chip tapped
    const e0 = errs.length;
    await nav(url('singapore'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await evaluate(COUNT_RASTER);
    await evaluate(`(() => { window.__cv = document.querySelector('#guideStay .stayglobe canvas'); return 1; })()`);
    const h0 = (await evaluate(STATE)).stayH;
    for (const si of [1, 2, 3, 0]) { await evaluate(`(() => { const c = document.querySelector('#guideStay .staychip[data-si="${si}"]'); if (c) c.click(); return 1; })()`); await sleep(250); }
    const s = await evaluate(STATE);
    const same2 = await evaluate(`(() => document.querySelector('#guideStay .stayglobe canvas') === window.__cv)()`);
    ok(errs.length === e0 && same2 && (await evaluate('window.__gr')) === 0 && s.stayH === h0 && s.pins && s.pins.length === 4 && s.pins[3].on,
      `${tag} SG: four chip taps, 0 console errors, same canvas, no globeRaster, height kept, the chosen pin drawn last (${JSON.stringify((s.pins || []).map((p) => p.n + (p.on ? '*' : '')))})`);
  } else if (CASE === 'month') {
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(400);
    await evaluate(COUNT_RASTER);
    const a = await evaluate(STATE);
    await evaluate(`(() => { window.__cv = document.querySelector('#guideStay .stayglobe canvas'); return 1; })()`);
    const picked = [];
    for (let k = 0; k < 2; k++) {
      const m = await evaluate(`(() => {
        const cols = [...document.querySelectorAll('#bestDetail .bars .col[data-mn]')]; const cur = travelMonth();
        const c = cols.find((x) => +x.dataset.mn !== cur && +x.dataset.mn !== ${picked[0] || 0}); if (!c) return null; c.click(); return +c.dataset.mn; })()`);
      picked.push(m);
      await sleep(600);
    }
    const b = await evaluate(STATE);
    const same = await evaluate(`(() => document.querySelector('#guideStay .stayglobe canvas') === window.__cv)()`);
    const gr = await evaluate('window.__gr'), tm = await evaluate('travelMonth()');
    ok(picked.every((m) => m >= 1 && m <= 12) && tm === picked[1], `${tag} PT: two month bars clicked (${picked}), the travel month now ${tm}`);
    ok(same && gr === 0, `${tag} PT: same canvas node, no globeRaster call (${gr})`);
    ok(a.stayH === b.stayH && b.drawn === 'globe' && b.iso === 'PT', `${tag} PT: the block keeps its height (${a.stayH} -> ${b.stayH})`);
  } else if (CASE === 'late_world') {
    await nav(url('portugal'), 1000);
    await wait(evaluate, sleep, drawnGlobe, 20000);
    await sleep(500);
    const rec = (await evaluate('window.__rec')) || [], s = await evaluate(STATE);
    const states = rec.filter((r) => r[5] != null).map((r) => r[7]);
    const firstDisc = states.indexOf('disc'), firstGlobe = states.indexOf('globe');
    const boxHs = [...new Set(rec.filter((r) => r[5] != null).map((r) => r[5]))];
    const stayHs = [...new Set(rec.filter((r) => r[2] === 'drawn+box').map((r) => r[1]))];
    ok(st.world >= 1 && firstDisc >= 0 && firstGlobe > firstDisc, `${tag} PT: world.geojson 3 s late: disc first, then globe (${[...new Set(states)].join(' -> ')})`);
    ok(boxHs.length === 1 && boxHs[0] === (PHONE ? 240 : 300) && stayHs.length === 1, `${tag} PT: the box one height throughout (${boxHs}), the block too (${stayHs})`);
    ok(s.cvW === Math.round(s.boxW * s.dpr) && s.hlPx > 50, `${tag} PT: the globe drawn at the box's size once it lands (${s.cvW}x${s.cvH}, green ${s.hlPx}px)`);
  } else if (CASE === 'stay_globe_switch_race') {
    await nav(url('japan'), 300);
    await evaluate(`new Promise((res) => { const t0 = performance.now(); (function w() { const b = document.querySelector('#guideStay .stayglobe'); if ((b && b.dataset.iso) || performance.now() - t0 > 8000) return res(1); setTimeout(w, 30); })(); })`);
    const e0 = errs.length;
    const steps = await evaluate(`(async () => {
      const z = (ms) => new Promise((r) => setTimeout(r, ms)), log = [];
      const chip = (i) => { const c = document.querySelector('#guideStay .staychip[data-si="' + i + '"]'); if (c) c.click(); log.push('chip' + i + (c ? '' : '-none')); };
      const month = () => { const cols = [...document.querySelectorAll('#bestDetail .bars .col[data-mn]')]; const c = cols.find((x) => +x.dataset.mn !== travelMonth()); if (c) c.click(); log.push('month' + (c ? c.dataset.mn : '-none')); };
      // the box holds only the guide on show until it is opened (fillGuideCountries): a pick in it is the in-app switch
      const sel = document.getElementById('bestCountry');
      fillGuideCountries(); sel.value = 'PT'; if (sel.value !== 'PT') return ['no PT option'];
      sel.dispatchEvent(new Event('change')); log.push('to PT ' + ccGuideIso);
      await z(60); chip(1); await z(60); month(); await z(60); chip(2);
      history.back(); await z(250); log.push('back ' + ccGuideIso); chip(1);
      history.forward(); await z(250); log.push('forward ' + ccGuideIso); chip(3); await z(40); month();
      return log; })()`);
    await sleep(3500);
    await wait(evaluate, sleep, drawnGlobe, 8000);
    await sleep(300);
    const rec = (await evaluate('window.__rec')) || [], s = await evaluate(STATE);
    const cc = await evaluate(`(() => { const o = {}; for (const i of ['JP', 'PT']) o[i] = (_stayCoords[i] || []).filter((x) => x && x.ll && x.n).map((x) => x.n); return o; })()`);
    // every frame with a box: its data-iso is the guide on show; every painted frame: _sg's pins are that country's spots
    const boxFrames = rec.filter((r) => r[5] != null && r[6]);
    const badIso = boxFrames.filter((r) => r[6] !== r[8]);
    const badPins = rec.filter((r) => r[7] && r[9] && r[10] && (r[9] !== r[6] || r[10].split('|').some((n) => !(cc[r[9]] || []).includes(n.replace(/\*$/, '')))));
    console.log('steps ' + JSON.stringify(steps));
    ok(Array.isArray(steps) && steps.includes('back JP') && steps.includes('forward PT'), `${tag}: JP -> PT in-app, Back to JP, Forward to PT (${JSON.stringify(steps)})`);
    ok(boxFrames.length > 0 && !badIso.length, `${tag}: every frame's box is the guide shown (${boxFrames.length} frames; wrong: ${JSON.stringify(badIso.slice(0, 3))})`);
    ok(!badPins.length, `${tag}: the pins are always the box's country's spots (wrong: ${JSON.stringify(badPins.slice(0, 3))})`);
    ok(s.iso === 'PT' && s.guide === 'PT' && s.drawn === 'globe' && s.pins.every((p) => cc.PT.includes(p.n)) && (s.pins.find((p) => p.on) || {}).n === cc.PT[s.idx],
      `${tag}: ends on Portugal's globe, its chosen pin the chip pressed (${s.iso}, ${s.drawn}, ${JSON.stringify((s.pins || []).map((p) => p.n + (p.on ? '*' : '')))})`);
    ok(errs.length === e0, `${tag}: no console errors in the race (${errs.slice(e0, e0 + 2)})`);
  } else if (CASE === 'restart' || CASE === 'cls') {
    const slug = process.env.SG_GUIDE || (CASE === 'restart' ? 'portugal' : 'egypt');
    await nav(url(slug), CASE === 'restart' ? 11000 : 7000);
    const r = await evaluate(`(() => ({ cls: +window.__cls.toFixed(5), shifts: window.__shifts, sw: document.documentElement.scrollWidth, scrolled: window.__scrolled, sy: Math.round(scrollY) }))()`);
    const rec = (await evaluate('window.__rec')) || [], s = await evaluate(STATE);
    const fin = rec[rec.length - 1];
    const sizer = rec.filter((x) => x[2] === 'sizer' || x[2] === 'sizer+box').pop();   // as held when the block emptied
    console.log('CLS ' + JSON.stringify({ slug, w: W, cls: r.cls, n: r.shifts.length, scrolled: r.scrolled, sy: r.sy,
      standin: sizer ? [sizer[1], sizer[2]] : null, final: fin ? [fin[1], fin[2], fin[3]] : null, adv: st.adv, doc: st.doc }));
    console.log('SHIFTS ' + JSON.stringify(r.shifts));
    console.log('REC ' + JSON.stringify(rec.slice(0, 30)));
    ok(r.sw <= W, `${tag} ${slug}: no sideways scroll (${r.sw})`);
    if (CASE === 'restart') {
      const END = process.env.SG_END || 'allowed';
      ok(st.doc.length >= 1 && st.doc.every((x) => !x.has) && st.adv.length >= 3 && st.adv[0].pending && st.adv[1].pending && !st.adv[2].pending,
        `${tag} ${slug} ${END}: the stand-in served without the box (had it: ${st.doc.map((x) => x.had)}), two advisory answers pending, the third clean (${st.adv.length} asked)`);
      if (END === 'allowed') {
        ok(fin && fin[2] === 'drawn' && !s.box && sizer && fin[1] === sizer[1],
          `${tag} ${slug} allowed: drawn without the box at the stand-in's height (${sizer && sizer[1]} -> ${fin && fin[1]}, ${fin && fin[2]})`);
        const stayShift = r.shifts.filter((x) => x.src.some((q) => /guideStay|guideInsurance|staycol|gcol/.test(q[0])));
        ok(BASELINE || r.cls === 0 || !stayShift.length, `${tag} ${slug} allowed: layout shift ${r.cls} (from the stays: ${stayShift.length})`);
      } else {
        ok(fin && fin[3] === 'hidden', `${tag} ${slug} dnt: the block hidden (${fin && fin.slice(1, 5)})`);
      }
    } else {
      const drawn = rec.filter((x) => x[2] === 'drawn+box' || x[2] === 'drawn').pop();
      ok(!sizer || !drawn || sizer[1] === drawn[1], `${tag} ${slug}: #guideStay stand-in ${sizer && sizer[1]} == drawn ${drawn && drawn[1]}`);
      ok(BASELINE || !s.box || s.drawn === 'globe', `${tag} ${slug}: the globe drawn (${s.drawn})`);
    }
  } else if (CASE === 'inapp_pending') {
    // Portugal cold while Canada's and Germany's lists are on their way, then an in-app switch through the guide
    // picker to TO (Saudi Arabia: no stays once Germany's list lands): its block must be held as before the globe,
    // with no box, so when it drops it drops no more than on base (compare the CLS line with SG_BASELINE=1's).
    await nav(url('portugal'), 400);
    await wait(evaluate, sleep, `(() => { try { return !!(advisories && advisories.dnt_pending && advisories.dnt_pending.length) && ccGuideIso === 'PT'; } catch (e) { return false; } })()`, 8000);
    const sw = await evaluate(`(() => { const sel = document.getElementById('bestCountry'); fillGuideCountries(); sel.value = ${JSON.stringify(TO)};
      if (sel.value !== ${JSON.stringify(TO)}) return { err: 'no option' }; sel.dispatchEvent(new Event('change'));
      const st = document.getElementById('guideStay');
      return { t: Math.round(performance.now()), g: ccGuideIso, pending: !!(advisories && advisories.dnt_pending && advisories.dnt_pending.length),
        sg: st.dataset.sg || '', box: !!st.querySelector('.stayglobe'), h: Math.round(st.getBoundingClientRect().height * 10) / 10 }; })()`);
    await sleep(300);
    const sc = await evaluate(`(() => { const e = document.getElementById('guideStay'); scrollTo(0, e.getBoundingClientRect().top + scrollY - 120); return { t: Math.round(performance.now()), sy: Math.round(scrollY) }; })()`);
    let fin = null; const t0 = Date.now();
    while (Date.now() - t0 < 30000) {
      fin = await evaluate(`(() => { const st = document.getElementById('guideStay'); return { hidden: st.hidden || getComputedStyle(st).display === 'none', drawn: !!st.firstChild && !st.querySelector('.gsizer'), box: !!st.querySelector('.stayglobe'), h: Math.round(st.getBoundingClientRect().height * 10) / 10 }; })()`);
      if (fin.hidden || fin.drawn) break;
      await sleep(250);
    }
    await sleep(800);
    const shifts = (await evaluate('window.__shifts')) || [], rec = (await evaluate('window.__rec')) || [];
    const after = shifts.filter((x) => x.t > sc.t + 600), clsAfter = +after.reduce((a, x) => a + x.v, 0).toFixed(5);
    const toFrames = rec.filter((r) => r[0] > sw.t - 20 && r[8] === TO);
    console.log('INAPP ' + JSON.stringify({ to: TO, w: W, keepbox: process.env.SG_KEEPBOX === '1', sw, sc, fin, clsAfter, after: after.slice(0, 6), adv: st.adv, doc: st.doc, rec: toFrames.slice(0, 8) }));
    ok(sw && sw.g === TO && sw.pending, `${tag} PT -> ${TO} in-app while a list is on its way (${JSON.stringify(sw)})`);
    ok(st.adv.length >= 3 && st.adv[0].pending && st.adv[1].pending && !st.adv[st.adv.length - 1].pending, `${tag}: two answers pending, then clean (${st.adv.length} asked)`);
    const emptyTo = toFrames.filter((r) => r[2] === 'empty');
    if (TO === 'SA') ok(fin && fin.hidden, `${tag} ${TO}: the block hidden once Germany's list lands (${JSON.stringify(fin)})`);
    else ok(fin && fin.drawn && !fin.hidden, `${tag} ${TO}: the block drawn once the lists land (${JSON.stringify(fin)})`);
    if (!BASELINE) ok(emptyTo.length > 0 && emptyTo.every((r) => r[11] === '0') && !fin.box && !toFrames.some((r) => r[2] === 'drawn+box' || r[5] != null),
      `${tag} ${TO}: emptied with data-sg="0" (${emptyTo.map((r) => r[1] + '/' + r[11]).slice(0, 3)}), held as before the globe, never a box`);
    console.log('CLS ' + JSON.stringify({ case: CASE, to: TO, w: W, keepbox: process.env.SG_KEEPBOX === '1', clsAfter }));
  } else if (CASE === 'mem') {
    // Portugal, then in-app to Japan, Egypt, Chile and Singapore (2x): the small globes' shared geometry cache keeps
    // nothing of the stays globe's, and the box let go when another country's comes.
    const step = async (iso) => { await evaluate(`(() => { const sel = document.getElementById('bestCountry'); fillGuideCountries(); sel.value = '${iso}'; sel.dispatchEvent(new Event('change')); return 1; })()`);
      await wait(evaluate, sleep, `(() => { const b = document.querySelector('#guideStay .stayglobe'); return !!b && b.dataset.iso === '${iso}' && b.dataset.drawn === 'globe'; })()`, 12000); await sleep(300); };
    const M = `(() => { const geo = _gGeo.map((g) => g.key.split('|').slice(0, 2).join('x')); let mb = 0; for (const g of _gGeo) mb += (g.pix.byteLength + g.colf.byteLength + g.row.byteLength + g.lum.byteLength) / 1048576;
      return { geo, geoMB: +mb.toFixed(2), keep: !!_sg.keep, base: _sg.base ? [_sg.base.width, _sg.base.height] : null, heap: performance.memory ? +(performance.memory.usedJSHeapSize / 1048576).toFixed(1) : null }; })()`;
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(300);
    const m0 = await evaluate(M);
    for (const iso of ['JP', 'EG', 'CL', 'SG']) await step(iso);
    const m1 = await evaluate(M), s = await evaluate(STATE);
    console.log('MEM ' + JSON.stringify({ w: W, m0, m1 }));
    ok(s.iso === 'SG' && s.drawn === 'globe' && s.cvW === Math.round(s.boxW * 2), `${tag}: ends on Singapore's globe at 2x (${s.iso}, ${s.cvW}x${s.cvH})`);
    ok(JSON.stringify(m1.geo) === JSON.stringify(m0.geo) && !m1.keep,
      `${tag}: after five guides the shared geometry cache is as it was (${JSON.stringify(m0.geo)} -> ${JSON.stringify(m1.geo)}, ${m1.geoMB} MB) and no old box is kept (${m1.keep})`);
  } else if (CASE === 'resize') {
    // The window dragged from W down in 16 steps of 20px (2x): the globe is drawn again once, when the size holds,
    // not once a step; it ends sharp at the new size.
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(300);
    await evaluate(COUNT_RASTER);
    const frames = [];
    for (let k = 1; k <= 16; k++) {
      await send('Emulation.setDeviceMetricsOverride', { width: W - 20 * k, height: H, deviceScaleFactor: 2, mobile: PHONE });
      await sleep(40);
      frames.push(await evaluate(`(() => { const b = document.querySelector('#guideStay .stayglobe'), cv = b && b.querySelector('canvas'); return cv ? [Math.round(b.clientWidth), cv.width] : null; })()`));
    }
    await sleep(600);
    const s = await evaluate(STATE), gr = await evaluate('window.__gr'), bk = await evaluate('_sg.baseKey.split("|").slice(1, 3).join("x")');
    console.log('RESIZE ' + JSON.stringify({ w: W, gr, frames, bk, box: [s.boxW, s.boxH], cv: [s.cvW, s.cvH] }));
    ok(gr <= 2, `${tag}: ${gr} globe draw(s) for a 16-step drag (one when the size holds)`);
    ok(frames.every((f) => f && f[1] === f[0] * 2), `${tag}: the canvas matched the box at 2x at every step (never stretched: ${JSON.stringify(frames.slice(0, 4))}...)`);
    ok(s.cvW === Math.round(s.boxW * 2) && bk === `${Math.round(s.boxW)}x${Math.round(s.boxH)}` && s.drawn === 'globe' && s.pins.length === s.spots.length,
      `${tag}: ends sharp at the new size (base ${bk}, box ${s.boxW}x${s.boxH}, canvas ${s.cvW}x${s.cvH})`);
  } else if (CASE === 'theme') {
    const dir = process.env.SG_SHOTS || fileURLToPath(new URL('./shots/', import.meta.url));
    fs.mkdirSync(dir, { recursive: true });
    for (const slug of (process.env.SG_GUIDES || 'portugal').split(',')) {
      const px = {};
      for (const dark of [false, true]) {
        await scheme(dark);
        await nav(url(slug), 1500);
        await wait(evaluate, sleep, drawnGlobe);
        await evaluate(`(() => { const e = document.getElementById('guideStay'); scrollTo(0, e.getBoundingClientRect().top + scrollY - 60); return 1; })()`);
        await sleep(600);
        const r = await evaluate(`(() => { const e = document.getElementById('guideStay').getBoundingClientRect(); const th = getComputedStyle(document.querySelector('.stayglobe')).backgroundColor;
          const cv = document.querySelector('#guideStay .stayglobe canvas'); const d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data; let h = 0x811c9dc5;
          for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 0x01000193) >>> 0; }
          // the screenshot's clip is in the document's coordinates, not the viewport's
          return { x: e.left + scrollX, y: e.top + scrollY, w: e.width, h: e.height, bg: th, px: h.toString(16), dark: matchMedia('(prefers-color-scheme: dark)').matches }; })()`);
        const shot = await send('Page.captureScreenshot', { format: 'png', clip: { x: Math.max(0, r.x - 8), y: Math.max(0, r.y - 8), width: Math.min(W, r.w + 16), height: r.h + 16, scale: 1 } });
        const p = `${dir.replace(/\/$/, '')}/stayglobe-${slug}-${W}-${dark ? 'dark' : 'light'}.png`;
        fs.writeFileSync(p, Buffer.from(shot.result.data, 'base64'));
        console.log('SHOT ' + p + ' ' + JSON.stringify(r));
        px[dark ? 'dark' : 'light'] = r;
      }
      ok(px.light && px.dark && px.light.px === px.dark.px && px.light.bg !== px.dark.bg && px.dark.dark,
        `${tag} ${slug}: the globe's pixels the same in both themes (${px.light && px.light.px}), the box on the theme's ground (${px.light && px.light.bg} / ${px.dark && px.dark.bg})`);
    }
  }
  ok(!st.refused.length && !st.third.length, `${tag}: no production or third-party host asked (${[...new Set(st.refused.concat(st.third))]})`);
  ok(!errs.length, `${tag}: 0 console errors (${errs.slice(0, 2)})`);
  console.log(`RESULT ${results.filter(Boolean).length}/${results.length}`);
};
