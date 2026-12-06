// stay_globe_check.mjs — the guide's "Where to stay" map (round 17; B1-2: vector, the country zoomed in, two
// canvases: the base map and the pins over it): drawn, a chip tap redrawing only the pins, month clicks,
// world.geojson landing late, fast guide switching, the first reader after a restart, an in-app switch while a
// list is on its way, both themes, cold layout shift, memory over guide switches, a resize, the guide's map file
// failing, no map request on pages without the box (and, on a phone, none until the box is near), and a guide's
// file landing after another guide shows.
//   SG_BASE=http://127.0.0.1:11720 SG_CASE=draw SG_W=390 CDP_TIMEOUT=50 node cdp.mjs ./stay_globe_check.mjs
// Env:
//   SG_BASE    the local server (never production)
//   SG_CASE    draw | chip | month | late_world | stay_globe_switch_race | restart | inapp_pending | theme | cls | mem |
//              resize | slice_fail | no_requests_elsewhere | stay_switch_late_file
//   SG_W       viewport width (below 768: a phone, touch + a phone UA, 2x; up to 560 the box waits until it is near)
//   SG_GUIDES  draw / theme / slice_fail: guide slugs, comma list (draw: egypt,portugal,ethiopia; theme: portugal;
//              slice_fail: portugal,england)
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
const SLUG_ISO = { egypt: 'EG', portugal: 'PT', ethiopia: 'ET', japan: 'JP', russia: 'RU', singapore: 'SG', chile: 'CL', netherlands: 'NL',
  indonesia: 'ID', england: 'GB-ENG' };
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
  const st = { refused: [], third: [], adv: [], advN: 0, world: 0, doc: [], slice: [], sliceDone: [] };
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
    // a guide's map file (B1-2): failed (sliceFail: 404), or held (sliceDelay: {KEY: ms})
    const gm = /^\/geo\/g\/([A-Z-]+)\.json$/.exec(u.pathname);
    if (gm) {
      st.slice.push(gm[1]);
      if (opt.sliceFail) { st.sliceDone.push(gm[1] + ' 404'); return fulfill(id, 'not found', 'text/plain', 404); }
      if (opt.sliceDelay && opt.sliceDelay[gm[1]]) { await sleep(opt.sliceDelay[gm[1]]); st.sliceDone.push(gm[1] + ' late'); }
    }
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
// show, _sg's country and pins (each pin its spots' names joined by +, * on the chosen one; absent on a tree
// without the globe), data-sg, whether world.geojson is in, _sg's layer. Plus CLS with its shift sources, and
// every request for the vector map's files (/vendor/, /geo/, /vg.js) with its start time (window.__vgReq).
const RECORDER = `if (location.protocol.startsWith('http')) {
  const desc = (n) => { if (!n || n.nodeType !== 1) return '?'; let s = n.id ? '#' + n.id : n.tagName + (typeof n.className === 'string' && n.className ? '.' + n.className.trim().split(/\\s+/).slice(0, 2).join('.') : '');
    if (!n.id && n.parentElement) { const p = n.parentElement; s = (p.id ? '#' + p.id : p.tagName + (typeof p.className === 'string' && p.className ? '.' + p.className.trim().split(/\\s+/)[0] : '')) + '>' + s; } return s.slice(0, 60); };
  window.__cls = 0; window.__shifts = []; window.__rec = []; window.__scrolled = null; window.__vgReq = [];
  new PerformanceObserver((l) => { for (const e of l.getEntries()) { let p = ''; try { p = new URL(e.name).pathname; } catch (x) {}
    if (/^\\/vendor\\/|^\\/geo\\/|^\\/vg(\\.min)?\\.js$/.test(p)) window.__vgReq.push([Math.round(e.startTime), p, e.responseStatus || 0, e.deliveryType || '']); } }).observe({ type: 'resource', buffered: true });
  new PerformanceObserver((l) => { for (const e of l.getEntries()) { if (e.hadRecentInput) continue; window.__cls += e.value;
    window.__shifts.push({ t: Math.round(e.startTime), v: +e.value.toFixed(5), src: (e.sources || []).slice(0, 4).map((s) => [desc(s.node), Math.round(s.previousRect.y), Math.round(s.currentRect.y), Math.round(s.previousRect.height), Math.round(s.currentRect.height)]) }); } })
    .observe({ type: 'layout-shift', buffered: true });
  const SY = +(${JSON.stringify(process.env.SG_SCROLL || '0')});
  let last = '';
  const tick = () => {
    const st = document.getElementById('guideStay');
    if (st) {
      const b = st.querySelector('.stayglobe'), sz = st.querySelector('.gsizer');
      let g = null, sgi = null, pins = null, wl = null, ln = null;
      try { g = ccGuideIso; } catch (e) {}
      try { wl = !!worldGeo; } catch (e) {}
      try { sgi = _sg.iso; ln = _sg.layer ? _sg.layer.name : ''; pins = _sg.pins.map((p) => p.members.map((i) => (_sg.spots[i] || {}).n).join('+') + (p.on ? '*' : '')).join('|'); } catch (e) {}
      const r = [Math.round(st.getBoundingClientRect().height * 10) / 10,
        sz ? (sz.querySelector('.stayglobe') ? 'sizer+box' : 'sizer') : st.firstChild ? (b ? 'drawn+box' : 'drawn') : 'empty',
        st.hidden ? 'hidden' : '', st.style.minHeight || '', b ? Math.round(b.getBoundingClientRect().height * 10) / 10 : null,
        b ? (b.dataset.iso || '') : null, b ? (b.dataset.drawn || '') : null, g, sgi, pins, st.dataset.sg || '', wl, ln];
      const k = JSON.stringify(r);
      if (k !== last) { window.__rec.push([Math.round(performance.now())].concat(r)); last = k; }
    }
    const de = document.documentElement;
    if (SY && !window.__scrolled && de && de.scrollHeight >= SY + innerHeight) { scrollTo(0, SY); window.__scrolled = [Math.round(performance.now()), Math.round(scrollY)]; }
    if (performance.now() < 40000) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}`;

// The stays block, drawn: the box (clientWidth/Height: what app.js sizes to), its canvases in DOM order (base,
// overlay), their pixels (opaque: of the canvases composited in DOM order; hlPx: the highlight green on the base
// alone, so the chosen pin's green never counts), and the pins ({x, y, members, on, n: the members' names}).
const STATE = `(() => {
  const st = document.getElementById('guideStay'), b = st && st.querySelector('.stayglobe'), cvs = b ? [...b.querySelectorAll('canvas')] : [], cv = cvs[0];
  const o = { stayH: st ? Math.round(st.getBoundingClientRect().height * 10) / 10 : null, hidden: st ? st.hidden : null, box: !!b };
  if (!b) return o;
  const r = b.getBoundingClientRect();
  Object.assign(o, { boxW: Math.round(r.width * 10) / 10, boxH: Math.round(r.height * 10) / 10, cw: b.clientWidth, ch: b.clientHeight, top: Math.round(r.top + scrollY),
    iso: b.dataset.iso || null, drawn: b.dataset.drawn || null, ncv: cvs.length, cvW: cv ? cv.width : null, cvH: cv ? cv.height : null,
    sizes: cvs.map((c) => [c.width, c.height, c.style.width, c.style.height]), on: cvs.map((c) => c.classList.contains('on')),
    dpr: Math.min(devicePixelRatio || 1, 3), cvAria: cvs.length > 0 && cvs.every((c) => c.getAttribute('aria-hidden') === 'true') });
  try { o.guide = ccGuideIso; o.sgIso = _sg.iso; o.layer = _sg.layer ? _sg.layer.name : null; const sp = _sg.spots || [];
    o.pins = (_sg.pins || []).map((p) => ({ x: +p.x.toFixed(2), y: +p.y.toFixed(2), members: p.members.slice(), on: !!p.on, n: p.members.map((i) => sp[i] && sp[i].n) }));
    o.sgSpots = sp.map((x) => x.n); o.spots = (_stayCoords && _stayCoords[ccGuideIso] || []).filter((x) => x && x.ll && x.n).map((x) => x.n);
    o.idx = _staySpotIdx; o.sgIdx = _sg.idx; } catch (e) { o.err = String(e); }
  if (cv && cv.width) {
    const c = document.createElement('canvas'); c.width = cv.width; c.height = cv.height; const x = c.getContext('2d');
    for (const k of cvs) x.drawImage(k, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height).data, bd = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data;
    let op = 0, hl = 0, n = d.length / 4;
    for (let i = 0; i < d.length; i += 4) { if (d[i + 3] === 255) op++; if (bd[i + 3] === 255 && bd[i] < 40 && bd[i + 1] > 60 && bd[i + 2] < 70 && bd[i + 1] > 2 * bd[i + 2]) hl++; }
    o.opaque = +(op / n).toFixed(3); o.hlPx = hl;
    let h = 0x811c9dc5; for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 0x01000193) >>> 0; } o.px = h.toString(16);
  }
  return o;
})()`;
// The pins as drawn against _sg's spots: every spot in exactly one pin, one chosen pin holding the chosen spot,
// every pin 8px inside the box (the fit keeps spots 18px in).
const pinCheck = (s) => {
  const pins = s.pins || [], m = pins.flatMap((p) => p.members).sort((a, b) => a - b), on = pins.filter((p) => p.on);
  return { every: !!s.sgSpots && m.length === s.sgSpots.length && m.every((v, i) => v === i),
    chosen: on.length === 1 && on[0].members.includes(s.idx) && s.sgIdx === s.idx,
    inside: pins.every((p) => p.x >= 8 && p.y >= 8 && p.x <= s.cw - 8 && p.y <= s.ch - 8),
    txt: JSON.stringify(pins.map((p) => p.n.join('+') + (p.on ? '*' : ''))) };
};
// Both canvases at the box's size in device px (dpr at most 3), styled to its CSS size (never stretched), aria-hidden.
const sized = (s) => s.ncv === 2 && s.cvAria && s.sizes.every(([cw, ch, sw, sh]) => cw === Math.round(s.cw * s.dpr) && ch === Math.round(s.ch * s.dpr) && sw === s.cw + 'px' && sh === s.ch + 'px');

const wait = async (evaluate, sleep, expr, ms = 15000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < ms) { if (await evaluate(expr)) return true; await sleep(150); }
  return false;
};
// A box not yet drawn and far from the viewport is brought near first (on a phone the map waits for that: stayNear).
const NEAR = `const near = (b) => { if (b && b.dataset.drawn !== 'globe') { const r = b.getBoundingClientRect(); if (r.top > innerHeight + 700 || r.bottom < -700) scrollTo(0, Math.max(0, r.top + scrollY - 120)); } };`;
const drawnGlobe = `(() => { ${NEAR} const b = document.querySelector('#guideStay .stayglobe'); near(b); return !!b && b.dataset.drawn === 'globe'; })()`;
const url = (slug) => `${BASE}/guide/${slug}?cb=${Date.now()}`;
// the map's vgPaintMap calls (a base drawn: vg.js vgComposite calls it through the global binding), counted from now on
const COUNT_PAINT = `(() => { window.__gr = 0; if (!window.__grWrapped) { const o = vgPaintMap; vgPaintMap = function () { window.__gr++; return o.apply(this, arguments); }; window.__grWrapped = 1; } return 1; })()`;
const CANVASES = `(() => { window.__cv = [...document.querySelectorAll('#guideStay .stayglobe canvas')]; return window.__cv.length; })()`;
const SAME_CANVASES = `(() => { const c = [...document.querySelectorAll('#guideStay .stayglobe canvas')]; return c.length === 2 && c.length === window.__cv.length && c.every((x, i) => x === window.__cv[i]); })()`;

export default async (ctx) => {
  const { send, evaluate, setSize, scheme, nav, sleep, errs } = ctx;
  await send('Page.addScriptToEvaluateOnNewDocument', { source: RECORDER });
  await send('Network.enable'); await send('Network.setCacheDisabled', { cacheDisabled: true });
  // past the service worker (sw.js answers ?v= files from its own fetches, which this page's Fetch interception never
  // sees: a failed or held map file would be fetched again behind its back)
  await send('Network.setBypassServiceWorker', { bypass: true });
  const tag = `${CASE}@${W}`;
  const opt = {};
  if (CASE === 'late_world') opt.worldDelay = 3000;
  if (CASE === 'stay_globe_switch_race') opt.worldDelay = 2000;
  if (CASE === 'slice_fail') opt.sliceFail = true;
  if (CASE === 'stay_switch_late_file') opt.sliceDelay = { JP: 2000 };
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
      // a guide with no bookings (a do-not-travel country: Russia for a US reader) has no stays block: nothing to draw
      const dnt = `(() => { try { return guideNoBookings(${JSON.stringify(iso)}) === true; } catch (e) { return false; } })()`;
      const done = await wait(evaluate, sleep, `(${dnt} || ${drawnGlobe})`);
      await sleep(400);
      if (await evaluate(dnt)) {
        const s = await evaluate(STATE), q = await evaluate('window.__vgReq');
        ok(!s.box && Array.isArray(q) && !q.some((r) => /^\/geo\/g\//.test(r[1])), `${tag} ${slug}: no bookings (do not travel): no stays box, no map file asked (${s.box}, ${JSON.stringify(q)})`);
        continue;
      }
      const s = await evaluate(STATE), rec = await evaluate('window.__rec');
      const sizer = (rec || []).filter((r) => r[2] === 'sizer+box').pop(), drawn = (rec || []).filter((r) => r[2] === 'drawn+box').pop();
      const wantBox = PHONE ? 240 : 300, pc = pinCheck(s);
      ok(done && s.drawn === 'globe' && s.iso === iso && s.sgIso === iso && s.layer === 'g:' + iso, `${tag} ${slug}: the box drawn, data-drawn globe, data-iso ${iso}, from its own file (${s.drawn}, ${s.iso}, ${s.layer})`);
      ok(s.boxH === wantBox && sized(s) && s.on.every(Boolean),
        `${tag} ${slug}: box ${s.cw}x${s.ch} (want height ${wantBox}), base + overlay ${JSON.stringify(s.sizes)} at ${s.dpr}x, aria-hidden, faded in (${s.on})`);
      ok(s.opaque > 0.25 && s.hlPx > 50, `${tag} ${slug}: opaque pixels ${s.opaque}, the highlight green on ${s.hlPx} px of the base`);
      ok(pc.every && pc.chosen, `${tag} ${slug}: every spot in one pin (${(s.sgSpots || []).length} spots), one chosen pin holding spot ${s.idx} (${pc.txt})`);
      ok(pc.inside, `${tag} ${slug}: every pin 8px inside the box`);
      ok(!!sizer && !!drawn && sizer[1] === drawn[1], `${tag} ${slug}: #guideStay stand-in ${sizer && sizer[1]}px == drawn ${drawn && drawn[1]}px`);
    }
  } else if (CASE === 'chip') {
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(400);
    await evaluate(COUNT_PAINT);
    const a = await evaluate(STATE);
    await evaluate(CANVASES);
    await evaluate(`(() => { document.querySelector('#guideStay .staychip[data-si="1"]').click(); return 1; })()`);
    await sleep(500);
    const b = await evaluate(STATE);
    const same = await evaluate(SAME_CANVASES);
    const gr = await evaluate('window.__gr');
    const pa = (a.pins || []).find((p) => p.on), pb = (b.pins || []).find((p) => p.on);
    const moved = pa && pb ? Math.hypot(pa.x - pb.x, pa.y - pb.y) : 0;
    ok(same, `${tag} PT: a chip tap keeps the same two canvas nodes`);
    ok(gr === 0 && a.px !== b.px, `${tag} PT: no base redrawn for a chip tap (vgPaintMap ${gr}), the pins redrawn`);
    ok(pb && pb.n.includes('Algarve') && moved >= 5 && pinCheck(b).chosen, `${tag} PT: the chosen pin moves to the Algarve, ${moved.toFixed(1)}px (from ${pa && pa.n})`);
    ok(a.stayH === b.stayH && b.iso === 'PT' && b.drawn === 'globe', `${tag} PT: the block keeps its height (${a.stayH} -> ${b.stayH}), data-iso PT`);
    // Singapore: four spots within 1.2 km, every chip tapped
    const e0 = errs.length;
    await nav(url('singapore'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(300);
    await evaluate(COUNT_PAINT);
    await evaluate(CANVASES);
    const h0 = (await evaluate(STATE)).stayH;
    for (const si of [1, 2, 3, 0]) { await evaluate(`(() => { const c = document.querySelector('#guideStay .staychip[data-si="${si}"]'); if (c) c.click(); return 1; })()`); await sleep(250); }
    const s = await evaluate(STATE), pc = pinCheck(s);
    const same2 = await evaluate(SAME_CANVASES);
    ok(errs.length === e0 && same2 && (await evaluate('window.__gr')) === 0 && s.stayH === h0 && pc.every && pc.chosen && s.idx === 0,
      `${tag} SG: four chip taps, 0 console errors, same canvases, no base redrawn, height kept, the chosen pin the last chip's (${pc.txt})`);
  } else if (CASE === 'month') {
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(400);
    await evaluate(COUNT_PAINT);
    const a = await evaluate(STATE);
    await evaluate(CANVASES);
    const picked = [];
    for (let k = 0; k < 2; k++) {
      const m = await evaluate(`(() => {
        const cols = [...document.querySelectorAll('#bestDetail .bars .col[data-mn]')]; const cur = travelMonth();
        const c = cols.find((x) => +x.dataset.mn !== cur && +x.dataset.mn !== ${picked[0] || 0}); if (!c) return null; c.click(); return +c.dataset.mn; })()`);
      picked.push(m);
      await sleep(600);
    }
    const b = await evaluate(STATE);
    const same = await evaluate(SAME_CANVASES);
    const gr = await evaluate('window.__gr'), tm = await evaluate('travelMonth()');
    ok(picked.every((m) => m >= 1 && m <= 12) && tm === picked[1], `${tag} PT: two month bars clicked (${picked}), the travel month now ${tm}`);
    ok(same && gr === 0, `${tag} PT: same canvas nodes, no base redrawn (vgPaintMap ${gr})`);
    ok(a.stayH === b.stayH && b.drawn === 'globe' && b.iso === 'PT', `${tag} PT: the block keeps its height (${a.stayH} -> ${b.stayH})`);
  } else if (CASE === 'late_world') {
    // world.geojson 3 s late: the map needs only d3 and the guide's own file, so it draws before world lands; 'lo'
    // landing later redraws the pins alone.
    await nav(url('portugal'), 1000);
    await wait(evaluate, sleep, drawnGlobe, 20000);
    await wait(evaluate, sleep, `(() => { try { return !!worldGeo; } catch (e) { return false; } })()`, 10000);
    await sleep(500);
    const rec = (await evaluate('window.__rec')) || [], s = await evaluate(STATE);
    const boxRec = rec.filter((r) => r[5] != null), drawnRec = boxRec.filter((r) => r[7] === 'globe');
    const early = drawnRec.filter((r) => r[12] === false), worldAt = (rec.find((r) => r[12] === true) || [])[0];
    const boxHs = [...new Set(boxRec.map((r) => r[5]))];
    const stayHs = [...new Set(rec.filter((r) => r[2] === 'drawn+box').map((r) => r[1]))];
    ok(st.world >= 1 && early.length > 0 && early[0][13] === 'g:PT', `${tag} PT: world.geojson 3 s late: the map drawn from Portugal's file first (at ${early[0] && early[0][0]} ms, world at ${worldAt} ms)`);
    ok(boxHs.length === 1 && boxHs[0] === (PHONE ? 240 : 300) && stayHs.length === 1, `${tag} PT: the box one height throughout (${boxHs}), the block too (${stayHs})`);
    ok(sized(s) && s.hlPx > 50 && pinCheck(s).every, `${tag} PT: drawn at the box's size (${s.cvW}x${s.cvH}, green ${s.hlPx}px), every spot pinned`);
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
    const names = (pins) => pins.split('|').flatMap((x) => x.replace(/\*$/, '').split('+'));
    const badPins = rec.filter((r) => r[7] && r[9] && r[10] && (r[9] !== r[6] || names(r[10]).some((n) => !(cc[r[9]] || []).includes(n))));
    console.log('steps ' + JSON.stringify(steps));
    ok(Array.isArray(steps) && steps.includes('back JP') && steps.includes('forward PT'), `${tag}: JP -> PT in-app, Back to JP, Forward to PT (${JSON.stringify(steps)})`);
    ok(boxFrames.length > 0 && !badIso.length, `${tag}: every frame's box is the guide shown (${boxFrames.length} frames; wrong: ${JSON.stringify(badIso.slice(0, 3))})`);
    ok(!badPins.length, `${tag}: the pins are always the box's country's spots (wrong: ${JSON.stringify(badPins.slice(0, 3))})`);
    ok(s.iso === 'PT' && s.guide === 'PT' && s.drawn === 'globe' && s.pins.every((p) => p.n.every((n) => cc.PT.includes(n))) && pinCheck(s).chosen
       && ((s.pins.find((p) => p.on) || {}).n || []).includes(cc.PT[s.idx]),
      `${tag}: ends on Portugal's map, its chosen pin the chip pressed (${s.iso}, ${s.drawn}, ${pinCheck(s).txt})`);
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
      // a phone draws the map only once the box is near (stayNear): scrolled there, then drawn, with no shift from it
      let s2 = s, c2 = r.cls;
      if (!BASELINE && s.box && s.drawn !== 'globe' && W <= 560) {
        await wait(evaluate, sleep, drawnGlobe, 12000); await sleep(400);
        s2 = await evaluate(STATE); c2 = await evaluate('+window.__cls.toFixed(5)');
        console.log('CLS_NEAR ' + JSON.stringify({ slug, w: W, far: s.top, cls: c2 }));
      }
      ok(BASELINE || !s2.box || (s2.drawn === 'globe' && c2 === r.cls), `${tag} ${slug}: the map drawn (${s2.drawn}${s2 !== s ? ' once near' : ''}), layout shift ${r.cls} -> ${c2}`);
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
    // Portugal, then in-app to Japan, Egypt, Chile and Singapore (2x): at most VG_GUIDES_KEPT guide layers held (the
    // least recently asked let go), the box's canvases + decoration + shared light within G10 (3 x its device px), the
    // stay decoration slot never kept, and the box let go when another country's comes.
    const step = async (iso) => { await evaluate(`(() => { const sel = document.getElementById('bestCountry'); fillGuideCountries(); sel.value = '${iso}'; sel.dispatchEvent(new Event('change')); return 1; })()`);
      await wait(evaluate, sleep, `(() => { ${NEAR} const b = document.querySelector('#guideStay .stayglobe'); near(b); return !!b && b.dataset.iso === '${iso}' && b.dataset.drawn === 'globe'; })()`, 12000); await sleep(300); };
    const M = `(() => { const b = document.querySelector('#guideStay .stayglobe'), dom = b ? [...b.querySelectorAll('canvas')] : [];
      return { layers: [..._vgLayerOk.keys()], px: b ? +(canvasPx({ dom, slot: 'stay' }) / (b.clientWidth * b.clientHeight * Math.pow(Math.min(devicePixelRatio || 1, 3), 2))).toFixed(3) : null,
        decor: _vgDecor.has('stay'), keep: !!_sg.keep, base: _sg.base ? [_sg.base.width, _sg.base.height] : null, heap: performance.memory ? +(performance.memory.usedJSHeapSize / 1048576).toFixed(1) : null }; })()`;
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(300);
    const m0 = await evaluate(M);
    for (const iso of ['JP', 'EG', 'CL', 'SG']) await step(iso);
    const m1 = await evaluate(M), s = await evaluate(STATE);
    const guides = m1.layers.filter((k) => k.indexOf('g:') === 0);
    console.log('MEM ' + JSON.stringify({ w: W, m0, m1 }));
    ok(s.iso === 'SG' && s.drawn === 'globe' && s.layer === 'g:SG' && sized(s), `${tag}: ends on Singapore's map at its box's size (${s.iso}, ${s.layer}, ${s.cvW}x${s.cvH})`);
    ok(guides.length <= 3 && guides.includes('g:SG') && !guides.includes('g:PT') && !m1.keep && !m1.decor && m0.px <= 3 && m1.px <= 3,
      `${tag}: after five guides ${guides.length} guide layers held (${guides}), no old box kept (${m1.keep}), no stay decoration kept (${m1.decor}), G10 ${m0.px} / ${m1.px} <= 3`);
  } else if (CASE === 'resize') {
    // The window dragged from W down in 16 steps of 20px (2x): the base is drawn again once, when the size holds,
    // not once a step; meanwhile both canvases keep their own size, centred (never stretched); it ends sharp at the
    // new size.
    await nav(url('portugal'), 1500);
    await wait(evaluate, sleep, drawnGlobe);
    await sleep(300);
    await evaluate(COUNT_PAINT);
    const frames = [];
    for (let k = 1; k <= 16; k++) {
      await send('Emulation.setDeviceMetricsOverride', { width: W - 20 * k, height: H, deviceScaleFactor: 2, mobile: PHONE });
      await sleep(40);
      frames.push(await evaluate(`(() => { const b = document.querySelector('#guideStay .stayglobe'), cvs = b ? [...b.querySelectorAll('canvas')] : [];
        return cvs.length ? [b.clientWidth].concat(cvs.map((c) => c.width === Math.round(parseFloat(c.style.width) * 2) && c.height === Math.round(parseFloat(c.style.height) * 2))) : null; })()`));
    }
    await sleep(600);
    const s = await evaluate(STATE), gr = await evaluate('window.__gr'), bk = await evaluate('_sg.baseKey.split("|").slice(2, 4).join("x")');
    console.log('RESIZE ' + JSON.stringify({ w: W, gr, frames, bk, box: [s.cw, s.ch], cv: [s.cvW, s.cvH] }));
    ok(gr <= 2, `${tag}: ${gr} base draw(s) for a 16-step drag (one when the size holds)`);
    ok(frames.every((f) => f && f.length === 3 && f[1] && f[2]), `${tag}: both canvases at their own CSS size x2 at every step (never stretched: ${JSON.stringify(frames.slice(0, 4))}...)`);
    ok(sized(s) && bk === `${s.cw}x${s.ch}` && s.drawn === 'globe' && pinCheck(s).every,
      `${tag}: ends sharp at the new size (base ${bk}, box ${s.cw}x${s.ch}, canvas ${s.cvW}x${s.cvH})`);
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
          // the box's canvases composited in DOM order (base, overlay), hashed
          const cvs = [...document.querySelectorAll('#guideStay .stayglobe canvas')], c = document.createElement('canvas'); c.width = cvs[0].width; c.height = cvs[0].height;
          const x = c.getContext('2d'); for (const k of cvs) x.drawImage(k, 0, 0);
          const d = x.getImageData(0, 0, c.width, c.height).data; let h = 0x811c9dc5;
          for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 0x01000193) >>> 0; }
          // the screenshot's clip is in the document's coordinates, not the viewport's
          return { x: e.left + scrollX, y: e.top + scrollY, w: e.width, h: e.height, bg: th, px: h.toString(16), n: cvs.length, dark: matchMedia('(prefers-color-scheme: dark)').matches }; })()`);
        const shot = await send('Page.captureScreenshot', { format: 'png', clip: { x: Math.max(0, r.x - 8), y: Math.max(0, r.y - 8), width: Math.min(W, r.w + 16), height: r.h + 16, scale: 1 } });
        const p = `${dir.replace(/\/$/, '')}/stayglobe-${slug}-${W}-${dark ? 'dark' : 'light'}.png`;
        fs.writeFileSync(p, Buffer.from(shot.result.data, 'base64'));
        console.log('SHOT ' + p + ' ' + JSON.stringify(r));
        px[dark ? 'dark' : 'light'] = r;
      }
      ok(px.light && px.dark && px.light.n === 2 && px.light.px === px.dark.px && px.light.bg !== px.dark.bg && px.dark.dark,
        `${tag} ${slug}: the map's pixels (base + pins) the same in both themes (${px.light && px.light.px}), the box on the theme's ground (${px.light && px.light.bg} / ${px.dark && px.dark.bg})`);
    }
  } else if (CASE === 'slice_fail') {
    // The guide's map file answers 404: the coarse world layer ('lo', world.geojson, loaded on guides anyway) at
    // the view fitted to stayCoreLo's core, the guide's country (the whole UK for a home nation) green, every spot
    // pinned; nothing thrown.
    for (const slug of (process.env.SG_GUIDES || 'portugal,england').split(',')) {
      const iso = SLUG_ISO[slug], hl = iso.indexOf('GB-') === 0 ? 'GB' : iso;
      await nav(url(slug), 1500);
      const done = await wait(evaluate, sleep, drawnGlobe);
      await sleep(400);
      const s = await evaluate(STATE), pc = pinCheck(s);
      console.log('SLICE ' + JSON.stringify(await evaluate(`(() => ({ req: window.__vgReq, ok: [..._vgLayerOk.keys()], p: [..._vgLayerP.keys()] }))()`)));
      const lit = await evaluate(`(() => { const l = _sg.layer; return l && l.units ? [...vgCodesFor(l, [GUIDE_PARENT[${JSON.stringify(iso)}] || ${JSON.stringify(iso)}])].sort() : null; })()`);
      ok(done && st.sliceDone.includes(iso + ' 404') && s.layer === 'lo' && s.drawn === 'globe' && s.iso === iso,
        `${tag} ${slug}: its file 404 (${st.sliceDone}): drawn from 'lo' (${s.layer}, ${s.drawn}, ${s.iso})`);
      ok(sized(s) && s.hlPx > 50 && JSON.stringify(lit) === JSON.stringify([hl]), `${tag} ${slug}: ${hl} green on ${s.hlPx} px (${JSON.stringify(lit)}), at the box's size`);
      ok(pc.every && pc.chosen && pc.inside, `${tag} ${slug}: every spot pinned, the chosen one green, 8px inside (${pc.txt})`);
    }
  } else if (CASE === 'no_requests_elsewhere') {
    // No page without the box asks for d3, vg.js or a map file (scrolled to the bottom and waited on); a stays guide
    // asks only after its load event, and on a phone (up to 560px) only once the box is within 800px of the viewport.
    for (const [label, path] of [['landing', '/'], ['Data tab', '/data'], ['AF', '/guide/afghanistan'], ['SA', '/guide/saudi-arabia']]) {
      await nav(`${BASE}${path}?cb=${Date.now()}`, 1500);
      await evaluate(`(() => { scrollTo(0, document.documentElement.scrollHeight); return 1; })()`);
      await sleep(2000);
      const q = await evaluate('window.__vgReq'), box = await evaluate(`!!document.querySelector('.stayglobe')`);
      ok(Array.isArray(q) && q.length === 0 && !box, `${tag} ${label}: no stays box, no /vendor/, /geo/ or /vg.js request (${JSON.stringify(q)})`);
    }
    await nav(url('portugal'), 600);
    await sleep(3000);
    const pos = await evaluate(`(() => { const b = document.querySelector('#guideStay .stayglobe'), r = b && b.getBoundingClientRect(); return { top: r ? Math.round(r.top) : null, ih: innerHeight, sy: Math.round(scrollY), drawn: b ? b.dataset.drawn || null : null }; })()`);
    const q1 = await evaluate('window.__vgReq'), load = await evaluate(`Math.round(performance.getEntriesByType('navigation')[0].loadEventEnd)`);
    const far = pos.top != null && pos.top > pos.ih + 800;
    if (W <= 560) {
      ok(far ? q1.length === 0 && !pos.drawn : true, `${tag} PT phone: the box ${pos.top}px from the top (viewport ${pos.ih} + 800${far ? '' : ': already near, not tested'}): nothing asked before it is near (${JSON.stringify(q1)})`);
    }
    const done = await wait(evaluate, sleep, drawnGlobe, 15000);
    await sleep(300);
    const q2 = await evaluate('window.__vgReq'), s = await evaluate(STATE);
    const want = ['/vendor/', '/vg', '/geo/g/PT.json'].every((w) => q2.some((r) => r[1].indexOf(w) === 0));
    ok(done && want && q2.every((r) => r[0] >= load), `${tag} PT: d3, vg.js and Portugal's file asked, all after loadEventEnd ${load} ms (${JSON.stringify(q2)})`);
    ok(s.drawn === 'globe' && s.layer === 'g:PT' && !q2.some((r) => /world-50m/.test(r[1])), `${tag} PT: drawn from its own file, no 'mid' asked (${s.layer})`);
  } else if (CASE === 'stay_switch_late_file') {
    // Japan's file held 2 s: once Japan's guide has asked for it, in-app to Portugal, Back to Japan, Forward to
    // Portugal before it lands. data-iso is always the guide on show; Japan's file landing changes nothing.
    await nav(url('japan'), 300);
    const t0 = Date.now();
    while (!st.slice.includes('JP') && Date.now() - t0 < 15000) {
      await evaluate(`(() => { ${NEAR} near(document.querySelector('#guideStay .stayglobe')); return 1; })()`);
      await sleep(50);
    }
    const asked = st.slice.includes('JP');
    const steps = await evaluate(`(async () => {
      const z = (ms) => new Promise((r) => setTimeout(r, ms)), log = [];
      const sel = document.getElementById('bestCountry');
      fillGuideCountries(); sel.value = 'PT'; if (sel.value !== 'PT') return ['no PT option'];
      sel.dispatchEvent(new Event('change')); log.push('to PT ' + ccGuideIso); await z(300);
      history.back(); await z(300); log.push('back ' + ccGuideIso);
      history.forward(); await z(300); log.push('forward ' + ccGuideIso);
      return log; })()`);
    await sleep(2500);
    await wait(evaluate, sleep, drawnGlobe, 10000);
    await sleep(400);
    const rec = (await evaluate('window.__rec')) || [], s = await evaluate(STATE);
    const boxFrames = rec.filter((r) => r[5] != null && r[6]), badIso = boxFrames.filter((r) => r[6] !== r[8]);
    const lateJP = rec.filter((r) => r[9] === 'JP' && r[13] === 'g:JP');
    console.log('steps ' + JSON.stringify(steps) + ' slice ' + JSON.stringify({ asked: st.slice, done: st.sliceDone }));
    ok(asked && Array.isArray(steps) && steps.includes('to PT PT') && steps.includes('back JP') && steps.includes('forward PT') && st.sliceDone.includes('JP late'),
      `${tag}: Japan's file asked and held 2 s; JP -> PT in-app, Back, Forward before it landed (${JSON.stringify(steps)}, ${st.sliceDone})`);
    ok(boxFrames.length > 0 && !badIso.length, `${tag}: every frame's box data-iso is the guide shown (${boxFrames.length} frames; wrong: ${JSON.stringify(badIso.slice(0, 3))})`);
    ok(!lateJP.length && s.iso === 'PT' && s.guide === 'PT' && s.sgIso === 'PT' && s.layer === 'g:PT' && s.drawn === 'globe' && pinCheck(s).every,
      `${tag}: ends on Portugal's map from its own file; Japan's never drawn (${s.iso}, ${s.layer}, ${lateJP.length})`);
  }
  // slice_fail's 404 is the browser's own log line for the file it was told to fail
  const errs2 = CASE === 'slice_fail' ? errs.filter((e) => !(/status of 404/.test(e) && /\/geo\/g\//.test(e))) : errs;
  ok(!st.refused.length && !st.third.length, `${tag}: no production or third-party host asked (${[...new Set(st.refused.concat(st.third))]})`);
  ok(!errs2.length, `${tag}: 0 console errors (${errs2.slice(0, 2)})`);
  console.log(`RESULT ${results.filter(Boolean).length}/${results.length}`);
};
