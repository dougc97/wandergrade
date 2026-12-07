// postcard_check.mjs — the Top Picks postcard (a country at a glance), headless, on a local server.
//   PC_BASE=http://127.0.0.1:8861 PC_CASE=rows PC_W=1280 node cdp.mjs ./postcard_check.mjs
// Env:
//   PC_BASE   the local server (never production)
//   PC_CASE   rows | keys | gems | served | filters | ratesdown | ratesslow | advdown | visa | photo | maps | maps2 | layout
//             | cut | shots | net | cls | globe | still | gap | monthsw | lategeo | trip | tripw | band | frompick | owed
//             | geohidden | xlate | wrapfix | visalab | no_prefetch
//             (PC_DROP=1 with visa: the late table has no entry for the country;
//             PC_BASELINE=1 with globe: a base tree without the badge, only the open's layout shift)
//   PC_DPR    the screen's density (default 1; a phone 2)
//   PC_SLOW_VISA  ms to hold /visa-passport.json back (still: a non-US reader's late visa table)
//   PC_URL    the page to open (default /; still with "/?vmf=1": the "Any time" rows)
//   PC_HOLD   still / lategeo: ms to watch each open (default 2500)
//   PC_ISOS   still / gap / monthsw / trip / band / frompick: these countries (gap: ANY = the first row, GEM = the first
//             Hidden gems row; lategeo: the first one named, its own row, e.g. EG, whose facts line is its widest)
//   PC_ROW    lategeo: the row to open by place (default 0; with PC_SERVED, among the served rows)
//   PC_GEO, PC_GEO_MS  /api/geo answers {country: PC_GEO} PC_GEO_MS after the page was asked for (default: {} at
//             once); lategeo: a first visit from abroad, the card opened before the answer (PC_SERVED=1: a served row)
//   PC_GEO_MANUAL  1: /api/geo is held until the case lets it answer (lategeo with PC_TAPGAP)
//   PC_TAPGAP lategeo: the reader taps (PC_TAP=card: the card's one line; key: a lone Shift) this many ms before the
//             held answer that changes something: /api/geo's, or with PC_SERVED + PC_ACT_MANUAL=1 (/activities.json
//             held too) the app's data replacing the served rows after /api/geo has answered
//   PC_MODE   owed: tab (another From, PC_TO, picked on the Flights tab, back by the tab: PC_BACK=1 by Back, script:
//             by the app with no input) | gem (a folded Hidden gems where the browser lays nothing out inside it; the
//             month switched, or with PC_TO the From)
//   PC_START  monthsw: any (default: open on "Any time", pick a month, then back) | month (the other way)
//   PC_WIDTHS band: the viewport widths, comma-separated (default 960 to 1100 by 10); wrapfix: default 960,1024,1280
//   PC_OUT    wrapfix: write every card's layout (line starts, cut, button rows, height) here as JSON, to compare trees
//   PC_XL     xlate: post (default: the card opens and paints in English, then the page is translated, then shown in the
//             original again) | pre (the page translated before the card opens, its words translated after it paints)
//   PC_WARM   1: a warm visit (the page loaded once first and its first four rows' postcards opened, so its
//             files and their photos are in the browser's cache), then loaded again for the case
//   PC_W, PC_H the viewport (below 700 wide: a phone, touch + a phone UA)
//   PC_ANYW   1: run round 24's desktop cases (gap, frompick, geohidden, lategeo, monthsw, owed, xlate) below 960px too
//   PC_SEED   localStorage to start from, JSON of strings ('{"fx_origin":"DE"}')
//   PC_FIX    recorded /api answers, <dir>/<sha1(path + query)>.json ({status, ct, body base64})
//   PC_PAR    scripts/parity/fixtures (non-USD rates, IN/GB/DE flights)
//   PC_NET    latency,kbps: a slow link, HTTP cache off (cls and globe: the cold load before the open)
//   PC_SHOTS  where the shots case saves its PNGs (default: shots/ beside cdp.mjs; gap: only with it set, the
//             card's clip); PC_PREFIX names them, PC_ONLY=1 takes just the Top Picks one, PC_SCHEME=light|dark
//             the colour scheme
// Production hosts are refused; Wikipedia and Wikimedia go through wikicache.mjs. Each case prints
// PASS/FAIL lines and "RESULT passed/total"; keep a case under ~50 s (one Chrome at a time).
import fs from 'node:fs'; import crypto from 'node:crypto'; import path from 'node:path';
import { enableWikiCache } from './wikicache.mjs';

const BASE = process.env.PC_BASE || 'http://127.0.0.1:8861';
const CASE = process.env.PC_CASE || 'rows';
const W = +process.env.PC_W || 1280, H = +process.env.PC_H || (W < 700 ? 844 : 900), PHONE = W < 700;
const FIX = process.env.PC_FIX ? process.env.PC_FIX.replace(/\/?$/, '/') : '';
const PAR = process.env.PC_PAR || '';
const CUR = { GB: 'GBP', IN: 'INR', DE: 'EUR' };
const key = (u) => crypto.createHash('sha1').update(u).digest('hex');
const results = [];
const ok = (c, m) => { results.push(!!c); console.log((c ? '  PASS  ' : '  FAIL  ') + m); return !!c; };
// Round 24: the gap after the words. pcPin keeps their width + PAD, and the card's gap is CARD_GAP, so the globe's box sits
// BOX after the end of their longest line (one more for the rounding up, two for the wider trip label); the drawn sphere's
// edge sits ~9-10px inside its canvas (its glow from ~6px in dark mode) and the last letter's ink ~1-2px short of its box,
// so the gap the eye sees (gap case: by pixels) is ~28-30px in light mode, ~25-27px to the glow in dark: held to 24-32px.
const PAD = 4, CARD_GAP = 14, BOX = PAD + CARD_GAP;
const GEO = process.env.PC_GEO || '', GEO_MS = +process.env.PC_GEO_MS || 0;
let navT = Date.now();
// Answers held until the case lets them go (PC_GEO_MANUAL, PC_ACT_MANUAL): name -> [resolve].
const HELD = {};
const hold = (name) => new Promise((r) => { (HELD[name] = HELD[name] || []).push(r); });
const letGo = (name) => { const n = (HELD[name] || []).length; for (const r of HELD[name] || []) r(); HELD[name] = []; return n; };

function parityAnswer(u) {
  if (!PAR) return null;
  const o = u.searchParams.get('origin'), base = u.searchParams.get('base');
  const f = (c, name) => { const p = `${PAR}/${c}/${name}.json`; return fs.existsSync(p) ? fs.readFileSync(p) : null; };
  if (u.pathname === '/api/rates' && base && base !== 'USD') return f(base, 'rates');
  if (u.pathname === '/api/flights' && o && CUR[o]) return f(CUR[o], 'flights');
  if (u.pathname === '/api/flight-value' && o && CUR[o]) return f(CUR[o], 'flight_value');
  return null;
}
// opt.rates: 'ok' | 'net' (every /api/rates fails); opt.slow: [{ re, ms }] holds matching requests back.
async function intercept({ send, on, sleep }, opt = {}) {
  let wiki = null;
  await enableWikiCache((m, p) => (m === 'Fetch.enable' ? Promise.resolve() : send(m, p)), (fn) => { wiki = fn; });
  const st = { fix: 0, refused: [], local: [], slowed: [], wiki: [], all: [] };
  const json = (id, body, code = 200) => send('Fetch.fulfillRequest', { requestId: id, responseCode: code,
    responseHeaders: [{ name: 'Content-Type', value: 'application/json' }, { name: 'Cache-Control', value: 'no-store' }],
    body: Buffer.from(body).toString('base64') });
  on(async (d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const id = d.params.requestId, u = new URL(d.params.request.url);
    const slow = (opt.slow || []).find((s) => s.re.test(u.href));
    if (slow) { st.slowed.push(u.pathname); await sleep(slow.ms); }
    if (process.env.PC_ACT_MANUAL && u.hostname === '127.0.0.1' && u.pathname === '/activities.json') await hold('act');
    if (/(^|\.)wandergrade\.com$|onrender\.com$|cloudflareinsights|prf\.hn$|hostelworld|stay22|booking\.com|travelpayouts|aviasales/.test(u.hostname)) {
      st.refused.push(u.href); return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' });
    }
    st.all.push(u.hostname + u.pathname);
    if (/wikipedia\.org$|wikimedia\.org$/.test(u.hostname)) { st.wiki.push(u.href); return wiki(d); }
    if (u.hostname !== '127.0.0.1') return send('Fetch.continueRequest', { requestId: id });
    if (u.pathname === '/api/rates' && opt.rates === 'net') return send('Fetch.failRequest', { requestId: id, errorReason: 'Failed' });
    if (u.pathname.startsWith('/api/advisories') && opt.adv === 'net') return send('Fetch.failRequest', { requestId: id, errorReason: 'Failed' });
    if (u.pathname === '/api/geo') {
      if (!GEO) return json(id, '{}');
      if (process.env.PC_GEO_MANUAL) await hold('geo');
      else await sleep(Math.max(0, GEO_MS - (Date.now() - navT)));
      return json(id, JSON.stringify({ country: GEO }));
    }
    if (u.pathname.startsWith('/api/') && !u.pathname.startsWith('/api/advisories')) {
      const pb = parityAnswer(u);
      if (pb) return json(id, pb);
      const f = FIX && FIX + key(u.pathname + u.search) + '.json';
      if (f && fs.existsSync(f)) {
        const c = JSON.parse(fs.readFileSync(f, 'utf8')); st.fix++;
        return send('Fetch.fulfillRequest', { requestId: id, responseCode: c.status, responseHeaders: [{ name: 'Content-Type', value: c.ct }, { name: 'Cache-Control', value: 'no-store' }], body: c.body });
      }
      st.local.push(u.pathname + u.search);
    }
    return send('Fetch.continueRequest', { requestId: id });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  return st;
}

// Round 24's desktop cases check the globe's place right after the words (pcPin, --pcw), which the card lays out only
// from 960px; below that the globe sits on the photo and they fail the same on every tree. Below 960 they print a note
// and run nothing (B1-3 review 1); PC_ANYW=1 runs them anyway.
const DESK_ONLY = ['gap', 'frompick', 'geohidden', 'lategeo', 'monthsw', 'owed', 'xlate'];

export default async (ctx) => {
  const { send, on, evaluate, setSize, nav, shot, sleep, errs } = ctx;
  if (DESK_ONLY.includes(CASE) && W < 960 && !process.env.PC_ANYW) {
    console.log(`  SKIP  ${CASE}@${W}: round 24's layout (the globe right after the words) starts at 960px; below it the globe sits on the photo`);
    console.log(`RESULT 0/0 ${CASE}@${W} (desktop only: run at 960px or wider)`);
    return;
  }
  const seed = process.env.PC_SEED || '';
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `
    window.__cls = 0; window.__shifts = [];
    new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) { window.__cls += e.value;
      window.__shifts.push({ t: Math.round(e.startTime), v: +e.value.toFixed(5), src: (e.sources || []).map((s) => { const n = s.node, el = n && (n.nodeType === 1 ? n : n.parentElement);
        return n ? (el && el.closest && el.closest('tr.pcrow') ? 'PC:' : '') + (n.id ? '#' + n.id : (n.className || n.nodeName || '?')) : '?'; }).slice(0, 3) }); } })
      .observe({ type: 'layout-shift', buffered: true });
    ${seed ? `try { var s = ${seed}; for (var k in s) localStorage.setItem(k, s[k]); } catch (e) {}` : ''}` });
  const slow = [];
  if (CASE === 'visa') slow.push({ re: /\/visa-passport\.json/, ms: 2500 });
  else if (process.env.PC_SLOW_VISA) slow.push({ re: /\/visa-passport\.json/, ms: +process.env.PC_SLOW_VISA });
  if (CASE === 'ratesslow') slow.push({ re: /\/api\/rates(\?|$)/, ms: 6000 });
  if (CASE === 'photo') slow.push({ re: /(upload|thumb)\.wikimedia\.org|wikipedia\.org\/w\/api\.php/, ms: 2000 });
  const st = await intercept(ctx, { rates: CASE === 'ratesdown' ? 'net' : 'ok', adv: CASE === 'advdown' ? 'net' : 'ok', slow });
  await setSize(W, H, PHONE);
  if (process.env.PC_DPR) await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: +process.env.PC_DPR, mobile: PHONE });
  if (process.env.PC_SCHEME) await ctx.scheme(process.env.PC_SCHEME === 'dark');   // light | dark (default: the browser's)
  if (process.env.PC_NET) {
    const [lat, kbps] = process.env.PC_NET.split(',').map(Number);
    await send('Network.enable'); await send('Network.setCacheDisabled', { cacheDisabled: true });
    await send('Network.emulateNetworkConditions', { offline: false, latency: lat, downloadThroughput: kbps * 1000 / 8, uploadThroughput: kbps * 1000 / 8 });
  }

  const waitFor = async (expr, ms = 15000) => {
    const t0 = Date.now();
    while (Date.now() - t0 < ms) { const v = await evaluate(expr); if (v && !v.EXC) return v; await sleep(150); }
    return evaluate(expr);
  };
  // A real pointer click at an element's centre (scrolled into view first).
  const click = async (sel, mods = 0) => {
    // The first point of the element's box that hit-tests to it (a chip can overlap a name's box).
    const r = await evaluate(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (!el) return null;
      el.scrollIntoView({ block: 'center', behavior: 'instant' }); const b = el.getBoundingClientRect();
      for (const fy of [0.5, 0.3, 0.7]) for (const fx of [0.5, 0.15, 0.3, 0.7, 0.85]) {
        const x = b.left + b.width * fx, y = b.top + b.height * fy, hit = document.elementFromPoint(x, y);
        if (hit && el.contains(hit)) return { x, y }; }
      return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
    if (!r || r.EXC) return false;
    await sleep(60);
    for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased'])
      await send('Input.dispatchMouseEvent', { type, x: r.x, y: r.y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1, modifiers: mods });
    await sleep(250);
    return true;
  };
  const KEYS = { Enter: [13, '\r'], Escape: [27, ''], Tab: [9, ''], ArrowDown: [40, ''] };
  const press = async (k, shift = false) => {
    const [code, text] = KEYS[k];
    await send('Input.dispatchKeyEvent', { type: 'keyDown', key: k, code: k, windowsVirtualKeyCode: code, text, modifiers: shift ? 8 : 0 });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code: k, windowsVirtualKeyCode: code, modifiers: shift ? 8 : 0 });
    await sleep(200);
  };
  // What the page shows about postcards right now.
  const state = (host = '#topCards') => evaluate(`(() => {
    const host = document.querySelector(${JSON.stringify(host)});
    const pcs = [...document.querySelectorAll('tr.pcrow')];
    const pc = pcs[0], prev = pc && pc.previousElementSibling;
    const a = document.activeElement;
    const card = pc && pc.querySelector('.postcard');
    return { n: pcs.length, iso: pc ? pc.getAttribute('data-pc-iso') : null, after: prev && prev.getAttribute('data-iso'),
      inHost: !!(pc && host && host.contains(pc)), url: location.pathname + location.search, tabValue: !document.getElementById('tab-value').hidden,
      expanded: [...document.querySelectorAll('.gradetable a.destlink[aria-expanded="true"]')].map((x) => x.closest('tr').dataset.iso),
      controls: (document.querySelector('.gradetable a.destlink[aria-expanded="true"]') || { getAttribute: () => null }).getAttribute('aria-controls'),
      pcId: pc ? pc.id : null,
      active: a ? (a.className || a.tagName) + (a.closest && a.closest('tr[data-iso]') ? '@' + a.closest('tr[data-iso]').dataset.iso : '') : null,
      h: card ? Math.round(card.getBoundingClientRect().height * 10) / 10 : null,
      text: card ? card.innerText.replace(/\\s+/g, ' ').trim() : null,
      trip: (document.querySelector('#tripTabLabel .tripcount') || {}).textContent || '0',
      sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth };
  })()`);
  const rows = (host = '#topCards') => evaluate(`[...document.querySelectorAll('${host} table.gradetable:not(.skeleton) tbody tr[data-iso]')].map((t) => t.dataset.iso)`);
  const ready = `(() => { const h = document.getElementById('topCards'); return typeof loaded !== 'undefined' && loaded.value && h && !h.hasAttribute('data-ssr')
    && h.querySelectorAll('table.gradetable:not(.skeleton) tbody tr[data-iso]').length >= 5 && typeof togglePostcard === 'function'; })()`;
  const tag = `${CASE}@${W}`;
  // Round 24c: where the words' widest rendered line ends (page px): the one line's line boxes (a Range over .pcline, as
  // it wraps now), the facts row as it shows (each item's edge, the margin after it included, no further than the words'
  // box: cut short, the .pcfl's clipped edge), the buttons.
  const WIDEST = `((c) => { const b = c.querySelector('.pcbody'), B = b.getBoundingClientRect(), rg = document.createRange();
    rg.selectNodeContents(c.querySelector('.pcline')); let e = B.left; for (const q of rg.getClientRects()) e = Math.max(e, q.right);
    for (const row of c.querySelectorAll('.pcfacts, .pcbtns')) for (const k of row.children) { const r = k.getBoundingClientRect();
      if (r.width) e = Math.max(e, Math.min(r.right + (parseFloat(getComputedStyle(k).marginRight) || 0), B.right)); }
    return e; })`;
  // Round 24 fix pass. The open card as it is now (from 960px): the globe's place in the card, the words' box, the
  // width they need (their longest line, the trip label shown), the globe's box gap after that line, the spare room
  // right of the globe, the facts (cut short?) and which fact is last (months or days), --pcw and what it was taken for.
  const pcNow = `(() => { const t = document.querySelector('tr.pcrow'), c = t && t.querySelector('.postcard'); if (!c) return null;
    const b = c.querySelector('.pcbody'), fl = c.querySelector('.pcfl'), g = c.querySelector('canvas.pcglobe').getBoundingClientRect(), k = c.getBoundingClientRect(), cs = getComputedStyle(c);
    const br = b.getBoundingClientRect(); b.style.flex = 'none'; const need = b.getBoundingClientRect().width; b.style.flex = '';
    const last = c.querySelector('.pcfact.pclast'), r1 = (v) => Math.round(v * 10) / 10;
    const lh = parseFloat(getComputedStyle(c.querySelector('.pcline')).lineHeight);
    return { iso: t.getAttribute('data-pc-iso'), gx: r1(g.left - k.left), body: r1(br.width), need: r1(need), gap: r1(g.left - br.left - need),
      wgap: r1(g.left - ${WIDEST}(c)), lines: Math.round(c.querySelector('.pcline').getBoundingClientRect().height / lh),
      spare: r1(k.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth) - g.right), cut: fl.scrollWidth > fl.clientWidth + 1,
      facts: fl.textContent, kind: last ? last.getAttribute('data-k') : null, pend: c.querySelectorAll('.pcpend').length,
      pcw: t.style.getPropertyValue('--pcw'), key: t.getAttribute('data-pcw-for'), owed: !!t._pcOwed, h: r1(k.height), home: guidePassport() }; })()`;
  // The globe's place every frame (card-relative; 'none' with no card), and the reader's inputs (pointerdown, keydown,
  // click: capture phase), from watchOn to watchOff.
  const watchOn = () => evaluate(`(() => { window.__w = []; window.__wOn = true; window.__in = []; let last = '';
    if (!window.__inL) { window.__inL = true; for (const ty of ['pointerdown', 'keydown', 'click'])
      document.addEventListener(ty, (e) => { if (e.isTrusted && window.__in) window.__in.push(Math.round(performance.now() * 10) / 10); }, true); }
    const f = () => { const c = document.querySelector('tr.pcrow .postcard'), g = c && c.querySelector('canvas.pcglobe'), t = c && c.closest('tr.pcrow');
      const s = g ? (() => { const r = g.getBoundingClientRect(), k = c.getBoundingClientRect(); return Math.round((r.left - k.left) * 10) / 10 + ',' + Math.round((r.top - k.top) * 10) / 10 + ',' + Math.round(r.width); })() : 'none';
      if (s !== last) { window.__w.push([Math.round(performance.now() * 10) / 10, s, t ? t.getAttribute('data-pcw-for') : '', t ? t.style.getPropertyValue('--pcw') : '']); last = s; }
      if (window.__wOn) requestAnimationFrame(f); };
    requestAnimationFrame(f); return 1; })()`);
  const watchOff = () => evaluate(`(() => { window.__wOn = false; return { frames: window.__w, inputs: window.__in }; })()`);
  // The globe's places in each stretch between the reader's inputs from t0: one place a stretch, so it moved only in
  // the first frame after an input of theirs, never later on its own.
  const stretches = (w, t0) => {
    const cuts = w.inputs.filter((t) => t >= t0).sort((a, b) => a - b), segs = [];
    let prev = null;
    for (const f of w.frames) {
      if (f[0] < t0) { prev = f[1]; continue; }
      const i = cuts.filter((c) => c <= f[0]).length;
      (segs[i] = segs[i] || new Set()).add(f[1]);
    }
    if (prev !== null && !segs[0]) segs[0] = new Set([prev]);
    return segs.filter(Boolean).map((s) => [...s]);
  };
  const pcFrames = (w, t0) => w.frames.filter((f) => f[0] >= t0 - 50).map((f) => `${Math.round(f[0] - t0)}:${f[1]}${f[2] ? ' ' + f[2] : ''}${f[3] ? ' ' + f[3] : ''}`).join(' → ');
  const pcInputs = (w, t0) => w.inputs.filter((t) => t >= t0).map((t) => Math.round(t - t0)).join(',');

  if (CASE === 'advdown') {
    // Advisories down: Top Picks can't rank (as before), the served rows stay, and a click on one
    // opens its postcard (it reads no advisory) without an error of its own.
    await nav(BASE + '/', 0);
    const live = await waitFor(`(() => { const h = document.getElementById('topCards'); return typeof togglePostcard === 'function' && h && h.querySelector('tr[data-iso]') ? [...h.querySelectorAll('tr[data-iso]')].map((t) => t.dataset.iso) : null; })()`, 8000);
    if (!ok(Array.isArray(live), `${tag}: rows on screen with app.js running (${JSON.stringify(live)})`)) return finish();
    await sleep(3000);
    const iso = live[1];
    await click(`#topCards tr[data-iso="${iso}"] td.rank`);
    await sleep(2500);
    const s1 = await state();
    ok(s1.n === 1 && s1.iso === iso && /Full guide →/.test(s1.text || ''), `${tag}: a row opens its postcard (${(s1.text || '').slice(0, 140)})`);
    ok(!/…/.test(s1.text || ''), `${tag}: nothing left waiting (${(s1.text || '').slice(0, 140)})`);
    return finish();
  }
  if (CASE === 'served') {
    // A click on the served rows before app.js redraws them: the postcard opens, and stays on that
    // country through the redraw (or closes if the redraw drops it). Never two.
    await nav(BASE + '/', 0);
    const live = await waitFor(`(() => { const h = document.getElementById('topCards'); return typeof renderValue === 'function' && h && h.hasAttribute('data-ssr') && h.querySelector('tr[data-iso]') ? [...h.querySelectorAll('tr[data-iso]')].map((t) => t.dataset.iso) : null; })()`, 8000);
    if (!ok(Array.isArray(live), `${tag}: served rows on screen with app.js running (${JSON.stringify(live)})`)) return finish();
    // In-page, in one go: a pointer click can land after the app's redraw has moved the rows (these
    // fixtures rank them differently from the server's own data).
    const iso = live[1];
    const was = await evaluate(`(() => { const h = document.getElementById('topCards'); const ssr = h.hasAttribute('data-ssr');
      h.querySelector('tr[data-iso="${iso}"] td.rank').click(); return ssr; })()`);
    await sleep(250);
    const s1 = await state();
    ok(s1.n === 1 && s1.iso === iso && s1.after === iso, `${tag}: a ${was ? 'served' : '(already redrawn)'} row opens its postcard (${JSON.stringify(s1).slice(0, 200)})`);
    await waitFor(ready, 20000);
    const s2 = await state(), listed = (await rows()).includes(iso);
    ok(listed ? s2.n === 1 && s2.iso === iso && s2.after === iso : s2.n === 0,
       `${tag}: after the app's redraw it is ${listed ? 'still open under ' + iso : 'closed (' + iso + ' left the list)'} (${JSON.stringify(s2)})`);
    return finish();
  }

  if (CASE === 'net') {
    // What a cold homepage load fetches (any tree, main too): Wikimedia, and every request, in order.
    await nav(BASE + '/', 12000);
    console.log('WIKI ' + st.wiki.length + ' ' + JSON.stringify(st.wiki.map((u) => u.slice(0, 150))));
    console.log('ALL ' + st.all.length + ' ' + JSON.stringify([...new Set(st.all)]));
    ok(true, `${tag}: ${st.wiki.length} Wikimedia requests, ${st.all.length} in all`);
    return finish();
  }
  if (CASE === 'cls') {
    // A cold homepage load, no postcard involved: the page's own layout shift (any tree, main too).
    await nav(BASE + '/', 12000);
    const r = await evaluate(`({ cls: +window.__cls.toFixed(5), shifts: window.__shifts })`);
    console.log('CLS ' + JSON.stringify(r));
    ok(r && typeof r.cls === 'number', `${tag}: cls ${r && r.cls}`);
    return finish();
  }
  if (CASE === 'ratesslow') {
    // A map card opened while the first /api/rates is still on its way: its 💰 waits ("…") and fills
    // in when the rates land, instead of waiting for good. Straight to the Data tab: Top Picks never
    // loads, so its own start-up (setHomeCur) can't redraw the card by the way.
    await nav(BASE + '/?tab=data&dm=advisory', 0);
    const up = await waitFor(`typeof activateTab === 'function' && typeof setDataMode === 'function'`, 8000);
    if (!ok(up === true, `${tag}: app.js running`)) return finish();
    await evaluate(`(async () => { await activateTab('data', true); await setDataMode('advisory'); return 1; })()`);
    const iso = process.env.PC_ISO || 'JP';
    const drawn = await waitFor(`!!document.querySelector('#advMap svg path[data-iso="${iso}"]') && !lastRates`, 5000);
    if (!ok(drawn === true, `${tag}: the Safety map drawn before the rates (${drawn})`)) return finish();
    await evaluate(`document.querySelector('#advMap path[data-iso="${iso}"]').dispatchEvent(new MouseEvent('click', { bubbles: true }))`);
    await sleep(1200);
    const fact = () => evaluate(`(() => { const f = document.querySelector('.countrycard .pcfact[data-k="price"]'); return { t: f ? f.textContent : null, pend: f ? f.classList.contains('pcpend') : null, rates: !!lastRates }; })()`);
    const before = await fact();
    ok(before.t === '💰 …' && before.pend && !before.rates, `${tag}: before the rates, the price fact waits (${JSON.stringify(before)})`);
    await waitFor(`!!lastRates`, 12000);
    await sleep(600);
    const after = await fact();
    ok(after.rates && after.t && !after.pend && /cheaper|pricier|about the same/.test(after.t), `${tag}: once they land, it fills in (${JSON.stringify(after)})`);
    return finish();
  }
  if (CASE === 'ratesdown') {
    // Round 10's notice instead of the list (after the quiet retries): no postcard, no errors, and a
    // click where a row was opens nothing.
    await nav(BASE + '/', 500);
    const r = await waitFor(`(() => document.querySelector('#topCards .ratesdown') ? { btn: !!document.getElementById('ratesRetry'), pcs: document.querySelectorAll('tr.pcrow').length, rows: document.querySelectorAll('#topCards tr[data-iso]').length } : null)()`, 30000);
    ok(r && r.btn && r.pcs === 0 && r.rows === 0, `${tag}: rates down: the notice with Try again, no rows, no postcard (${JSON.stringify(r)})`);
    await click('#topCards .ratesdown p');
    const r2 = await evaluate(`document.querySelectorAll('tr.pcrow').length`);
    ok(r2 === 0, `${tag}: a click on the notice opens nothing`);
    return finish();
  }
  if (CASE === 'lategeo') {
    // Round 24 fix pass: a first visit from abroad. /api/geo answers (PC_GEO, e.g. DE) PC_GEO_MS after the page was
    // asked for, and seedGeoDefaults changes the From country under a card opened before that (PC_SERVED=1: a served
    // row, clicked before app.js redraws it): nobody touched anything, so the globe must not move. Every frame from
    // the open: one place; no layout shift; the width kept (what it was taken for moves on to the new From).
    // Without PC_GEO: the same open, watched for PC_HOLD ms (a served row's click on a slow link, say).
    const HOLD = +process.env.PC_HOLD || 3000;
    navT = Date.now();
    await nav(BASE + (process.env.PC_URL || '/'), 0);
    let iso;
    if (process.env.PC_SERVED) {
      const live = await waitFor(`(() => { const h = document.getElementById('topCards'); return typeof renderValue === 'function' && h && h.hasAttribute('data-ssr') && h.querySelector('tr[data-iso]') ? [...h.querySelectorAll('tr[data-iso]')].map((t) => t.dataset.iso) : null; })()`, 8000);
      if (!ok(Array.isArray(live), `${tag}: served rows on screen with app.js running (${JSON.stringify(live)})`)) return finish();
      iso = live[+process.env.PC_ROW || 0];
    } else {
      const r = await waitFor(ready, 25000);
      if (!ok(r === true, `${tag}: Top Picks drawn by the app`)) return finish();
      // PC_ISOS: that country's own row (a facts-led one like EG: its facts line is its widest, so a From change
      // would take a new width); default the first row.
      const want = (process.env.PC_ISOS || '').split(',')[0], listed = await rows();
      iso = want || listed[+process.env.PC_ROW || 0];
      if (!ok(listed.includes(iso), `${tag}: ${iso} listed (${listed.slice(0, 8).join(',')})`)) return finish();
    }
    const home0 = await evaluate('guidePassport()');
    const ssr = await evaluate(`document.getElementById('topCards').hasAttribute('data-ssr')`);
    await watchOn();
    const t0 = await evaluate('Math.round(performance.now() * 10) / 10');
    await click(`#topCards tr[data-iso="${iso}"] td.rank`);
    const s1 = await evaluate(pcNow);
    // Review pass 2: an unrelated tap (or keypress) PC_TAPGAP ms before the held answer that changes something. Without
    // the seeded From's own rule it fell inside pcPin's 400 ms input window and the globe moved, though the reader
    // changed nothing (the reviewer's rvgeorace: EG 642 → 669 at 1280).
    const TAPGAP = process.env.PC_TAPGAP ? +process.env.PC_TAPGAP : null, ACT = !!process.env.PC_ACT_MANUAL;
    const tap = async () => {
      tTap0 = await evaluate('Math.round(performance.now() * 10) / 10');
      if ((process.env.PC_TAP || 'card') === 'key') {
        await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Shift', code: 'ShiftLeft', windowsVirtualKeyCode: 16 });
        await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Shift', code: 'ShiftLeft', windowsVirtualKeyCode: 16 });
      } else {
        const pt = await evaluate(`(() => { const r = document.querySelector('tr.pcrow .pcline').getBoundingClientRect(); return { x: Math.round(r.left + Math.min(r.width / 2, 120)), y: Math.round(r.top + r.height / 2) }; })()`);
        for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased'])
          await send('Input.dispatchMouseEvent', { type, x: pt.x, y: pt.y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 });
      }
      return evaluate('Math.round(performance.now() * 10) / 10');
    };
    let tTap0 = null, tTap = null, tGo = null, geoAt = null;
    const waitGeo = () => waitFor(`guidePassport() === '${GEO}' ? Math.round(performance.now()) : null`, GEO_MS + 25000);
    if (TAPGAP !== null && GEO && process.env.PC_GEO_MANUAL) {
      await sleep(1200);
      if (ACT) {   // the seed lands first (no rows redrawn yet); when the app's rows replace the served ones, noted
        letGo('geo'); geoAt = await waitGeo(); await sleep(300);
        await evaluate(`(() => { const h = document.getElementById('topCards'); window.__ssrGone = null;
          new MutationObserver(() => { if (!h.hasAttribute('data-ssr') && !window.__ssrGone) window.__ssrGone = Math.round(performance.now() * 10) / 10; }).observe(h, { attributes: true }); return 1; })()`);
      }
      tTap = await tap();
      await sleep(TAPGAP);
      tGo = await evaluate('Math.round(performance.now() * 10) / 10');
      if (ACT) { letGo('act'); await waitFor(ready, 20000); } else { letGo('geo'); geoAt = await waitGeo(); }
    } else geoAt = GEO ? await waitGeo() : null;
    if (ACT) letGo('act');
    await sleep(HOLD);
    const w = await watchOff();
    const s2 = await evaluate(pcNow);
    const sh = await evaluate(`window.__shifts.filter((x) => x.t > ${t0} + 500)`);
    // The tap is no change of the reader's: the stretch after it counts like the rest.
    const lastIn = Math.max(t0, ...w.inputs.filter((t) => t >= t0 && (tTap0 === null || t < tTap0)));
    const ssrGone = ACT ? await evaluate('window.__ssrGone') : null;
    console.log('GEO ' + JSON.stringify({ tag, iso, ssr, home0, geoAt: geoAt - t0, tap: tTap && tTap - t0, released: tGo && tGo - t0, rowsReplaced: ssrGone && ssrGone - t0, s1, s2, frames: pcFrames(w, t0), inputs: pcInputs(w, t0) }));
    if (GEO) ok(home0 === 'US' && typeof geoAt === 'number' && geoAt > lastIn, `${tag}: the From country came from /api/geo ${Math.round(geoAt - lastIn)}ms after the open's last input (${home0} → ${GEO}; ${ssr ? 'a served row' : 'a drawn row'} opened)`);
    else ok(true, `${tag}: no /api/geo answer; ${ssr ? 'a served row' : 'a drawn row'} opened, watched ${HOLD}ms`);
    // Inside pcPin's 400 ms input window (PC_TAPGAP under 400), or outside it (a control: nothing recent to count).
    const inWin = TAPGAP !== null && TAPGAP < 400;
    if (tTap !== null) ok(tGo - tTap >= TAPGAP && (inWin ? tGo - tTap < 400 : true) && (ACT ? ssrGone > tTap && (inWin ? ssrGone - tTap < 400 : true) : geoAt > tTap),
      `${tag}: a ${process.env.PC_TAP || 'card'} tap ${Math.round(tGo - tTap)}ms before ${ACT ? "the app's data was let go, its rows replacing the served ones " + Math.round(ssrGone - tTap) + 'ms after the tap (/api/geo answered before it)' : '/api/geo answered'}${inWin ? '' : ' (outside the 400 ms window: a control)'}`);
    ok(s1 && s2 && s2.iso === s1.iso, `${tag}: the card still open on ${s1 && s1.iso} after the From change (${s2 && s2.iso})`);
    // The place shown when the open's last input came (the watch notes changes only) and every one after it.
    const base = w.frames.filter((f) => f[0] <= lastIn).pop();
    const after = [...new Set([...(base ? [base] : []), ...w.frames.filter((f) => f[0] > lastIn)].map((f) => f[1]).filter((p) => p !== 'none'))];
    ok(after.length === 1, `${tag}: ${iso}: the globe never moved after the card painted (${pcFrames(w, t0)})`);
    // Shifts from the card itself (a source inside tr.pcrow): none. The table's own redraw for the new From (its rows'
    // words, "than Germany") can register a ~0 shift of its own (origin/main too): listed, not the card's.
    const shPc = sh.filter((x) => x.src.some((n) => /^PC:/.test(n))), shSum = +sh.reduce((a, x) => a + x.v, 0).toFixed(5);
    ok(!shPc.length, `${tag}: no layout shift from the card after the open (${JSON.stringify(shPc).slice(0, 300)}; the page's own: ${sh.length ? JSON.stringify(sh).slice(0, 200) + ' sum ' + shSum : 'none'})`);
    ok(s1 && s2 && s2.key && s2.key.indexOf((GEO || 'US') + '|') === 0 && s2.pcw === s1.pcw, `${tag}: the width kept (${s1 && s1.pcw} → ${s2 && s2.pcw}), taken for ${s1 && s1.key} → ${s2 && s2.key}${s2 && s2.cut ? ' (the facts cut short until the next open: "' + s2.facts + '")' : ''}`);
    return finish();
  }
  if (CASE === 'geohidden') {
    // Round 24c (review-still-2's rvgeohidden): a first visit from abroad, a card open, the reader on another tab when
    // /api/geo answers (PC_GEO, held: PC_GEO_MANUAL=1), so the From is seeded while the card is off screen. The width is
    // owed, and taken when the reader's tab click shows the card again, before it paints: the facts whole (EG's "than
    // Germany" line is wider than its US one), one place for the globe from its first frame shown on.
    navT = Date.now();
    await nav(BASE + (process.env.PC_URL || '/'), 0);
    const r = await waitFor(ready, 25000);
    if (!ok(r === true, `${tag}: Top Picks drawn`)) return finish();
    const iso = (process.env.PC_ISOS || '').split(',')[0] || (await rows())[0];
    await watchOn();
    const sel = await evaluate(`(() => { const h = document.querySelector('#topCards'); let tr = h.querySelector('tr[data-iso="${iso}"]');
      if (!tr) { tr = h.querySelector('table.gradetable:not(.skeleton) tbody tr[data-iso]'); tr.dataset.iso = '${iso}'; tr.dataset.swapped = '1'; }
      return '#topCards tr[data-iso="${iso}"] td.rank'; })()`);
    await click(sel); await sleep(1200);
    const s0 = await evaluate(pcNow);
    await click('#tabs button[data-tab="' + (process.env.PC_TAB || 'data') + '"]'); await sleep(1200);
    const n = letGo('geo');
    await waitFor(`guidePassport() === '${GEO}'`, 10000); await sleep(3000);
    const mid = await evaluate(`(() => { const t = document.querySelector('tr.pcrow'); return t ? { key: t.getAttribute('data-pcw-for'), pcw: t.style.getPropertyValue('--pcw'), owed: !!t._pcOwed, w: t.getBoundingClientRect().width, home: guidePassport() } : null; })()`);
    const tShow = await evaluate('Math.round(performance.now() * 10) / 10');
    await click('#tabs button[data-tab="value"]'); await sleep(1500);
    const s1 = await evaluate(pcNow);
    await sleep(+process.env.PC_HOLD || 2500);
    const s2 = await evaluate(pcNow);
    const w = await watchOff();
    const shown = [...new Set(w.frames.filter((f) => f[0] > tShow && !/,0$/.test(f[1]) && f[1] !== 'none').map((f) => f[1]))];
    console.log('GEOHIDDEN ' + JSON.stringify({ tag, iso, released: n, s0, mid, s1, s2, frames: pcFrames(w, tShow) }));
    ok(s0 && s0.iso === iso && s0.home === 'US' && mid && mid.home === GEO && mid.w === 0 && mid.owed && mid.key && mid.key.indexOf(GEO + '|') === 0,
       `${tag}: ${iso}: opened for ${s0 && s0.key} (${s0 && s0.pcw}); /api/geo seeded ${GEO} while it was off screen: key ${mid && mid.key}, owed ${mid && mid.owed}`);
    ok(s1 && s1.key === mid.key && !s1.owed && !s1.cut && s1.pcw !== s0.pcw, `${tag}: ${iso}: shown again by the reader's tab click: measured for ${s1 && s1.key} (${s0 && s0.pcw} → ${s1 && s1.pcw}), the facts whole: "${s1 && s1.facts}"`);
    ok(shown.length === 1 && s2 && s2.gx === s1.gx, `${tag}: ${iso}: the globe in one place from its first frame shown on (${shown.join(' | ')}; ${pcFrames(w, tShow).slice(0, 300)})`);
    return finish();
  }
  if (process.env.PC_WARM) {
    navT = Date.now();
    await nav(BASE + (process.env.PC_URL || '/'), 500);
    if ((await waitFor(ready, 25000)) === true) for (const iso of (await rows()).slice(0, 4)) {
      await click(`#topCards tr[data-iso="${iso}"] td.rank`); await sleep(1500); await press('Escape'); await sleep(200); }
  }
  navT = Date.now();
  await nav(BASE + (process.env.PC_URL || '/'), 500);
  const r0 = await waitFor(ready, 25000);
  if (!ok(r0 === true, `${tag}: Top Picks drawn by the app`)) return finish();
  const list = await rows();

  if (CASE === 'rows') {
    const url0 = (await state()).url;
    const a = list[0], b = list[1], c = list[2];
    await click(`#topCards tr[data-iso="${a}"] td.rank`);
    let s = await state();
    ok(s.n === 1 && s.iso === a && s.after === a && s.inHost && s.url === url0 && s.tabValue,
       `${tag}: a click on row 1 opens one postcard right under it, URL and tab unchanged (${JSON.stringify({ n: s.n, iso: s.iso, after: s.after, url: s.url })})`);
    ok(/Full guide →/.test(s.text) && /Add to trip/.test(s.text), `${tag}: it reads "${(s.text || '').slice(0, 160)}"`);
    ok(s.expanded.join() === a && s.controls && s.controls === s.pcId, `${tag}: the name says expanded and what it controls (${s.expanded} ${s.controls} ${s.pcId})`);
    await click(`#topCards tr[data-iso="${a}"] td.rank`);
    s = await state();
    ok(s.n === 0 && !s.expanded.length, `${tag}: the same row again closes it`);
    await click(`#topCards tr[data-iso="${b}"] td.scell[data-go="afford"] .gr`);
    s = await state();
    ok(s.n === 1 && s.iso === b && s.after === b && s.url === url0 && s.tabValue, `${tag}: a grade badge opens its row's postcard, no jump (${JSON.stringify({ iso: s.iso, url: s.url })})`);
    await click(`#topCards tr[data-iso="${c}"] a.destlink`);
    s = await state();
    ok(s.n === 1 && s.iso === c && s.after === c && s.url === url0 && s.tabValue, `${tag}: the name opens it too and the first one moves (never two) (${JSON.stringify({ n: s.n, iso: s.iso, url: s.url })})`);
    // New tab / window: left to the browser (nothing prevented, no postcard). The window-level
    // listener runs after the page's own and cancels the navigation so this tab stays.
    const nt = await evaluate(`(() => { const out = {}; const a = document.querySelector('#topCards tr[data-iso="${a}"] a.destlink');
      document.querySelectorAll('tr.pcrow').forEach(() => {});
      for (const [k, init] of [['meta', { metaKey: true }], ['ctrl', { ctrlKey: true }], ['shift', { shiftKey: true }], ['middle', { button: 1 }]]) {
        let prevented = null; const rec = (e) => { prevented = e.defaultPrevented; e.preventDefault(); };
        const type = k === 'middle' ? 'auxclick' : 'click';
        window.addEventListener(type, rec, { once: true });
        a.dispatchEvent(new MouseEvent(type, Object.assign({ bubbles: true, cancelable: true, view: window }, init)));
        out[k] = { prevented, pc: document.querySelectorAll('tr.pcrow').length, open: (document.querySelector('tr.pcrow') || {}).getAttribute ? document.querySelector('tr.pcrow').getAttribute('data-pc-iso') : null };
      }
      out.href = a.getAttribute('href'); return out; })()`);
    ok(nt && ['meta', 'ctrl', 'shift', 'middle'].every((k) => nt[k] && nt[k].prevented === false && nt[k].open === c),
       `${tag}: cmd/ctrl/shift/middle-click on a name is the browser's (not prevented, no postcard for it) → ${nt && nt.href} (${JSON.stringify(nt)})`);
    ok(/^\/guide\/[a-z-]+$/.test(nt && nt.href), `${tag}: the name is still a real /guide/ link`);
    // Esc closes, focus to the name.
    await press('Escape');
    s = await state();
    ok(s.n === 0 && s.active === `destlink@${c}`, `${tag}: Esc closes it and the focus is on ${c}'s name (${s.active})`);
    // Add to trip flips in place.
    await click(`#topCards tr[data-iso="${b}"] td.rank`);
    const t0 = (await state()).trip;
    await click('tr.pcrow .pctrip');
    s = await state();
    ok(s.n === 1 && s.iso === b && /✓ On your trip/.test(s.text) && +s.trip === +t0 + 1,
       `${tag}: 🧳 Add to trip → ✓ On your trip, still open, Trip count ${t0} → ${s.trip}`);
    ok(s.active === 'pcbtn pctrip on@' + b || /pctrip/.test(s.active || ''), `${tag}: the focus stays on the trip button (${s.active})`);
    await click('tr.pcrow .pctrip');
    s = await state();
    ok(/🧳 Add to trip/.test(s.text) && +s.trip === +t0, `${tag}: and back (Trip count ${s.trip})`);
    // The open animation plays once: on open, not again when Add to trip redraws the card.
    const anim = await evaluate(`(() => { const r = document.querySelector('#topCards tr[data-iso="${c}"] td.rank'); r.click();
      const c = document.querySelector('tr.pcrow .postcard'); return c ? c.getAnimations().map((a) => a.animationName + ':' + a.playState) : null; })()`);
    await sleep(1000);
    const anim2 = await evaluate(`(() => { document.querySelector('tr.pcrow .pctrip').click(); const c = document.querySelector('tr.pcrow .postcard');
      const out = { anims: c.getAnimations().map((a) => a.animationName + ':' + a.playState), op: getComputedStyle(c).opacity, cls: document.querySelector('tr.pcrow').className };
      document.querySelector('tr.pcrow .pctrip').click(); return out; })()`);
    if (!process.env.PC_RM) ok(Array.isArray(anim) && anim.includes('pcin:running'), `${tag}: the open animation plays on open (${JSON.stringify(anim)})`);
    ok(anim2 && !anim2.anims.some((a) => /running/.test(a)) && anim2.op === '1', `${tag}: and not again on 🧳 Add to trip (${JSON.stringify(anim2)})`);
    await click(`#topCards tr[data-iso="${c}"] td.rank`);
    await click(`#topCards tr[data-iso="${b}"] td.rank`);
    // Full guide → on an "Any time" row: the guide on that row's month.
    const m = await evaluate(`(document.querySelector('#topCards tr[data-iso="${b}"]') || {}).dataset.m || ''`);
    await click('tr.pcrow .pcguide');
    await sleep(1500);
    const g = await evaluate(`(() => ({ guide: !document.getElementById('tab-guide').hidden, path: location.pathname, month: travelMonth(), box: document.getElementById('bestCountry').value }))()`);
    ok(g.guide && g.box === b && /^\/guide\//.test(g.path) && (!m || g.month === +m),
       `${tag}: Full guide → opens ${b}'s guide${m ? ' on its row month ' + m : ''} (${JSON.stringify(g)})`);
    return finish();
  }

  if (CASE === 'keys') {
    const a = list[1];
    await evaluate(`document.querySelector('#topCards tr[data-iso="${a}"] a.destlink').focus()`);
    await press('Enter');
    let s = await state();
    ok(s.n === 1 && s.iso === a && s.expanded.join() === a && s.active === `destlink@${a}`,
       `${tag}: Enter on a focused name opens its postcard, aria-expanded="true", focus stays on the name (${JSON.stringify({ n: s.n, exp: s.expanded, active: s.active })})`);
    const seen = [];
    for (let i = 0; i < 12; i++) { await press('Tab'); const x = (await state()).active || ''; seen.push(x); if (/pcclose/.test(x)) break; }
    ok(seen.some((x) => /pcguide/.test(x)) && seen.some((x) => /pctrip/.test(x)), `${tag}: Tab reaches Full guide → and Add to trip (${seen.join(' > ')})`);
    await press('Escape');
    s = await state();
    ok(s.n === 0 && s.active === `destlink@${a}` && !s.expanded.length, `${tag}: Esc from inside closes it, focus back on the name (${s.active})`);
    const ae = await evaluate(`document.querySelector('#topCards tr[data-iso="${a}"] a.destlink').getAttribute('aria-expanded')`);
    ok(ae === 'false', `${tag}: the name says collapsed again (${ae})`);
    await press('Enter');
    await press('Enter');
    s = await state();
    ok(s.n === 0, `${tag}: Enter twice: open, then closed`);
    // ✕ by keyboard: focus goes back to the name, not <body>.
    await press('Enter');
    await evaluate(`document.querySelector('tr.pcrow .pcclose').focus()`);
    await press('Enter');
    s = await state();
    ok(s.n === 0 && s.active === `destlink@${a}`, `${tag}: ✕ closes, focus on the name (${s.active})`);
    // Esc where the reader is not with the postcard (another row's name, a sort button) leaves it open.
    await press('Enter');
    const far = list[3];
    for (const sel of [`#topCards tr[data-iso="${far}"] a.destlink`, '#topCards th[data-sk="dest"] button']) {
      await evaluate(`document.querySelector(${JSON.stringify(sel)}).focus({ preventScroll: true })`);
      await press('Escape');
      s = await state();
      ok(s.n === 1 && s.iso === a, `${tag}: Esc with the focus on ${sel.replace('#topCards ', '')} leaves the postcard open (${JSON.stringify({ n: s.n, active: s.active })})`);
    }
    // A tip on screen takes the first Esc; the second closes the postcard.
    await evaluate(`(() => { _tipMarks(); document.querySelector('tr.pcrow .pcinfo').focus(); })()`);
    await sleep(200);
    const tip = () => evaluate(`(() => { const t = document.getElementById('wgtip'); return t && !t.hidden; })()`);
    const t1 = await tip();
    await press('Escape');
    s = await state();
    const t2 = await tip();
    ok(t1 === true && t2 === false && s.n === 1 && /pcinfo/.test(s.active || ''), `${tag}: Esc on the facts' ⓘ hides its tip, the postcard stays, focus stays (${JSON.stringify({ t1, t2, n: s.n, active: s.active })})`);
    await press('Escape');
    s = await state();
    ok(s.n === 0 && s.active === `destlink@${a}`, `${tag}: a second Esc closes it, focus on the name (${s.active})`);
    // A redraw of the table (a late flight-value answer: renderValue) keeps the focus on the ⓘs.
    await press('Enter');
    await waitFor(`!!document.querySelector('tr.pcrow img.pcimg.in')`, 8000);
    for (const sel of ['.pccredit', '.pcinfo']) {
      await evaluate(`(() => { _tipMarks(); const el = document.querySelector('tr.pcrow ${sel}'); el && el.focus(); })()`);
      const was = (await state()).active;
      await evaluate(`renderValue()`);
      await sleep(300);
      s = await state();
      ok(new RegExp(sel.slice(1)).test(was || '') && new RegExp(sel.slice(1)).test(s.active || '') && s.n === 1,
         `${tag}: a redraw with the focus on ${sel} keeps it there (${was} → ${s.active})`);
    }
    return finish();
  }

  if (CASE === 'filters') {
    // Sort, month, budget, region while a postcard is open: stays on the same country if it is still
    // listed, closes if not; never two.
    const a = list[2];
    await click(`#topCards tr[data-iso="${a}"] td.rank`);
    await click('#topCards th[data-sk="dest"] button');
    let s = await state(), l = await rows();
    ok(l.join() !== list.join() && s.n === 1 && s.iso === a && s.after === a, `${tag}: sorted A→Z, still open under ${a} (${l.join(' ')})`);
    await evaluate(`(() => { const s = document.getElementById('valueMonth'); s.value = '3'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
    await sleep(1500);
    s = await state(); l = await rows();
    ok(l.includes(a) ? s.n === 1 && s.iso === a && s.after === a : s.n === 0, `${tag}: March picked: ${l.includes(a) ? 'still open under ' + a : 'closed (' + a + ' left)'} (${JSON.stringify({ n: s.n, iso: s.iso, text: (s.text || '').slice(-60) })})`);
    if (s.n) ok(!/🧳 worth/.test(s.text) || /🗓️/.test(await evaluate(`document.querySelector('#topCards tr[data-iso="${a}"] td.dest').textContent`)),
                `${tag}: a month row without its own month tag shows 📅, not 🧳 days (${(s.text || '').slice(-50)})`);
    // A region without it.
    const reg = await evaluate(`(() => { const sel = document.getElementById('valueRegion'); return [...sel.options].map((o) => o.value).filter((v) => v && v !== 'all'); })()`);
    let closed = null;
    for (const r of reg || []) {
      await evaluate(`(() => { const s = document.getElementById('valueRegion'); s.value = ${JSON.stringify(r)}; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
      await sleep(900);
      l = await rows(); s = await state();
      if (!l.includes(a)) { closed = { r, n: s.n, expanded: s.expanded }; break; }
    }
    ok(closed && closed.n === 0 && !closed.expanded.length, `${tag}: a region without ${a} closes it (${JSON.stringify(closed)})`);
    await evaluate(`(() => { const s = document.getElementById('valueRegion'); s.value = 'all'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
    await sleep(900);
    l = await rows(); s = await state();
    ok(s.n === 0, `${tag}: and it stays closed when the region comes back (${s.n})`);
    // Budget: open the last row, then a budget that drops some countries.
    const z = l[l.length - 1];
    await click(`#topCards tr[data-iso="${z}"] td.rank`);
    await evaluate(`(() => { const i = document.getElementById('budgetTotal'); i.value = '900'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); })()`);
    await sleep(1500);
    l = await rows(); s = await state();
    ok((l.includes(z) ? s.n === 1 && s.iso === z && s.after === z : s.n === 0) && s.n <= 1,
       `${tag}: a budget: ${l.includes(z) ? 'still open under ' + z : 'closed (' + z + ' dropped)'} (${l.join(' ')})`);
    return finish();
  }

  if (CASE === 'gems') {
    await evaluate(`(() => { const d = document.getElementById('gemsBox'); d.open = true; d.dispatchEvent(new Event('toggle')); })()`);
    await sleep(800);
    const gl = await rows('#gemRows');
    if (!ok(gl.length >= 3, `${tag}: Hidden gems rows (${gl.join(' ')})`)) return finish();
    await click(`#gemRows tr[data-iso="${gl[1]}"] td.rank`);
    const s = await state('#gemRows');
    ok(s.n === 1 && s.iso === gl[1] && s.after === gl[1] && s.inHost && s.tabValue, `${tag}: a gem row opens its postcard in the gems table (${JSON.stringify({ iso: s.iso, inHost: s.inHost })})`);
    await click(`#topCards tr[data-iso="${list[0]}"] td.rank`);
    const s2 = await state();
    ok(s2.n === 1 && s2.iso === list[0] && s2.inHost, `${tag}: opening one in Top Picks closes the gem's (never two)`);
    return finish();
  }

  if (CASE === 'maps' || CASE === 'maps2') {
    // Every map's country card is the postcard, plus the fact its map is about (Currency 💱, Safety
    // 🛡️/⚠️); the Wander List's ✓ Been / ★ Want to go still mark; ✕ closes; the full-screen overlay
    // gets the same card.
    const which = CASE === 'maps'
      ? [['value', null, 'valueMap', ''], ['data', 'currency', 'map', 'currency'], ['data', 'advisory', 'advMap', 'safety']]
      : [['data', 'afford', 'affMap', ''], ['data', 'flights', 'flightMap', ''], ['value', null, 'valueMap', '', 'fs']];
    const iso = process.env.PC_ISO || 'JP';
    for (const [tab, mode, id, fact, fs] of which) {
      await evaluate(`(async () => { await activateTab('${tab}', true); ${mode ? `await setDataMode('${mode}');` : ''} return 1; })()`);
      const drawn = await waitFor(`!!document.querySelector('#${id} svg path[data-iso="${iso}"]')`, 15000);
      if (!ok(drawn === true, `${tag}: #${id} drawn`)) continue;
      if (fs) { await evaluate(`openMapFullscreen(document.getElementById('${id}'))`); await sleep(500); }
      await evaluate(`document.querySelector('#${id} path[data-iso="${iso}"]').dispatchEvent(new MouseEvent('click', { bubbles: true }))`);
      const c = await waitFor(`(() => { const c = document.querySelector('.countrycard'); if (!c || !c.querySelector('.postcard') || c.querySelector('.pcpend')) return null;
        const host = document.getElementById('${id}');
        return { after: host.nextElementSibling === c, fs: !!c.closest('.mapfs'), text: c.innerText.replace(/\s+/g, ' ').trim(),
          map: (c.querySelector('.pcfact[data-k="map"]') || {}).textContent || '', ks: [...c.querySelectorAll('.pcfact')].map((f) => f.dataset.k).join(),
          h: Math.round(c.getBoundingClientRect().height) }; })()`, 9000);
      if (!ok(c && c.text, `${tag}: #${id}${fs ? ' (full screen)' : ''}: ${iso}'s card is a postcard (${c && c.text.slice(0, 170)})`)) continue;
      ok(/Full guide →/.test(c.text) && /Add to trip/.test(c.text) && /✓ Been/.test(c.text) && /★ Want to go/.test(c.text),
         `${tag}: #${id}: Full guide →, Add to trip, ✓ Been, ★ Want to go`);
      ok(fs ? c.fs : c.after, `${tag}: #${id}: ${fs ? 'floats in the full-screen overlay' : 'right under its map'}`);
      // Nothing runs out of the card, and a card too narrow for the photo beside the words (two maps
      // abreast: a 320-490px column) stacks as on a phone.
      const fit = await evaluate(`(() => { const c = document.querySelector('.countrycard'), r = c.getBoundingClientRect();
        const out = [...c.querySelectorAll('*')].filter((e) => { const b = e.getBoundingClientRect(); return b.width && (b.right > r.right + 1 || b.left < r.left - 1); }).map((e) => e.className || e.tagName).slice(0, 4);
        const p = c.querySelector('.pcphoto').getBoundingClientRect(), bd = c.querySelector('.pcbody').getBoundingClientRect();
        return { w: Math.round(r.width), sw: c.scrollWidth, cw: c.clientWidth, out, stacked: p.bottom <= bd.top + 1, btnH: [...c.querySelectorAll('.pcbtn')].map((b) => Math.round(b.getBoundingClientRect().height)) }; })()`);
      ok(fit.sw <= fit.cw + 1 && !fit.out.length && fit.btnH.every((h) => h <= 36), `${tag}: #${id}: everything inside the card, buttons on one line (${JSON.stringify(fit)})`);
      if (!fs) ok(fit.w < 480 ? fit.stacked : !fit.stacked || W <= 600, `${tag}: #${id}: a ${fit.w}px card ${fit.w < 480 ? 'stacks' : 'keeps the photo beside the words'} (${fit.stacked ? 'stacked' : 'side by side'})`);
      ok(fact === 'currency' ? /^💱 /.test(c.map) : fact === 'safety' ? /^(🛡️|⚠️) /.test(c.map) : !c.map,
         `${tag}: #${id}: the map's own fact: ${c.map || '(none)'} [${c.ks}]`);
      if (id === 'valueMap' && !fs) {
        for (const [cc, fn] of [['visit', 'isVisited'], ['wish', 'loadWishlist().has']]) {
          await evaluate(`document.querySelector('.countrycard [data-cc="${cc}"]').click()`); await sleep(500);
          const on = await evaluate(`(() => ({ p: (document.querySelector('.countrycard [data-cc="${cc}"]') || {}).getAttribute && document.querySelector('.countrycard [data-cc="${cc}"]').getAttribute('aria-pressed'), m: ${fn}('${iso}') }))()`);
          await evaluate(`document.querySelector('.countrycard [data-cc="${cc}"]').click()`); await sleep(500);
          const off = await evaluate(`(() => ({ p: document.querySelector('.countrycard [data-cc="${cc}"]').getAttribute('aria-pressed'), m: ${fn}('${iso}') }))()`);
          ok(on.p === 'true' && on.m === true && off.p === 'false' && off.m === false, `${tag}: ${cc === 'visit' ? '✓ Been' : '★ Want to go'} marks and unmarks the Wander List (${JSON.stringify([on, off])})`);
        }
        const ph = await waitFor(`(() => { const i = document.querySelector('.countrycard img.pcimg'); return i && i.complete && i.naturalWidth ? { w: i.naturalWidth, src: i.currentSrc } : null; })()`, 8000);
        ok(ph && /\/(330|500)px-/.test(ph.src), `${tag}: the card's photo, a Wikimedia thumbnail step (${ph && ph.src.slice(-60)})`);
        await evaluate(`document.querySelector('.countrycard .pctrip').click()`); await sleep(400);
        const tr = await evaluate(`(() => ({ t: document.querySelector('.countrycard .pctrip').textContent, has: tripHas('${iso}') }))()`);
        ok(/✓ On your trip/.test(tr.t) && tr.has, `${tag}: the card's 🧳 Add to trip flips to ✓ On your trip`);
        await evaluate(`document.querySelector('.countrycard .pctrip').click()`); await sleep(300);
        // Another country on the same map reuses the card: never the last one's photo.
        const other = process.env.PC_ISO2 || 'TH';
        await evaluate(`document.querySelector('#${id} path[data-iso="${other}"]').dispatchEvent(new MouseEvent('click', { bubbles: true }))`);
        await sleep(80);
        const sw = await evaluate(`(() => { const c = document.querySelector('.countrycard .postcard'); const i = c && c.querySelector('img.pcimg');
          return { iso: c && c.getAttribute('data-iso'), src: i ? i.currentSrc || i.src : null, alt: i ? i.alt : null }; })()`);
        ok(sw.iso === other && (!sw.src || sw.src !== ph.src) && !/Japan/.test(sw.alt || ''), `${tag}: ${other} after ${iso}: not ${iso}'s photo (${JSON.stringify(sw).slice(0, 200)})`);
      }
      await evaluate(`document.querySelector('.countrycard .pcclose').click()`); await sleep(300);
      const gone = await evaluate(`!document.querySelector('.countrycard') && !ccCurrent`);
      ok(gone === true, `${tag}: #${id}: ✕ closes it`);
      if (fs) await evaluate(`closeMapFullscreen()`);
    }
    return finish();
  }

  if (CASE === 'visa' || CASE === 'photo') {
    // A late visa table (non-US reader) or a late photo: the card fills in place, its height and the
    // rows under it don't move, and no layout shift is recorded; the facts' ⓘ (visa) is held hidden while the
    // fact waits, then shows once, in its final place (a fact filling in before it would otherwise push it).
    const a = list[0], b = list[1];
    // PC_DROP: the late table turns out to have nothing for this country (the Faroes, Greenland, Jersey):
    // the fact shown waiting keeps its line, empty, instead of the card losing a line.
    if (process.env.PC_DROP) await evaluate(`(() => { const orig = visaInfo; visaInfo = (i, p) => (i === '${a}' ? null : orig(i, p)); })()`);
    // The facts' ⓘ, every frame: held hidden while a fact before it waits, so it shows once, where it ends up.
    // Round 24: and the globe (from 960px right after the words), every frame: it never moves.
    await evaluate(`(() => { window.__ix = []; window.__gx = []; window.__ixOn = true; let last = '', lastG = '';
      const f = () => { const i = document.querySelector('tr.pcrow .pcinfo'), g = document.querySelector('tr.pcrow canvas.pcglobe'), c = g && g.closest('.postcard');
        if (i) { const k = getComputedStyle(i).visibility + '@' + Math.round(i.getBoundingClientRect().left * 10) / 10; if (k !== last) { window.__ix.push(k); last = k; } }
        if (g) { const r = g.getBoundingClientRect(), q = c.getBoundingClientRect(), k = Math.round((r.left - q.left) * 10) / 10 + ',' + Math.round((r.top - q.top) * 10) / 10; if (k !== lastG) { window.__gx.push(k); lastG = k; } }
        if (window.__ixOn) requestAnimationFrame(f); };
      requestAnimationFrame(f); return 1; })()`);
    await click(`#topCards tr[data-iso="${a}"] td.rank`);
    const t0 = await evaluate('performance.now()');
    // the card's open slides the rows under it down: "before" is read once they stand still (3 frames alike, 1.2 s at
    // most), not mid-slide (B1-3 review 1: a slow first frame put a read 1/64 px short of the end)
    await evaluate(`(() => new Promise((res) => { let last = '', n = 0; const t = performance.now();
      const f = () => { const nx = document.querySelector('#topCards tr[data-iso="${b}"]'), c = document.querySelector('tr.pcrow .postcard');
        const k = (nx ? nx.getBoundingClientRect().top : 0) + '|' + (c ? c.getBoundingClientRect().height : 0);
        if (k === last) n++; else { n = 0; last = k; }
        if (n >= 3 || performance.now() - t > 1200) res(1); else requestAnimationFrame(f); };
      requestAnimationFrame(f); }))()`);
    const m = (q) => evaluate(`(() => { const c = document.querySelector('tr.pcrow .postcard'); const nx = document.querySelector('#topCards tr[data-iso="${b}"]');
      const v = c && c.querySelector('.pcfact[data-k="visa"]'); const i = c && c.querySelector('img.pcimg');
      return { h: c ? Math.round(c.getBoundingClientRect().height * 100) / 100 : null, next: nx ? Math.round(nx.getBoundingClientRect().top * 100) / 100 : null,
        visa: v ? v.textContent : null, pend: c ? c.querySelectorAll('.pcpend').length : null, hold: c ? [...c.querySelectorAll('.pchold')].map((x) => x.dataset.hold).join() : null, img: i ? (i.complete && i.naturalWidth > 0) + ':' + i.className : 'none',
        photoBox: c ? (() => { const r = c.querySelector('.pcphoto').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })() : null }; })()`);
    const before = await m();
    await sleep(CASE === 'photo' ? 5500 : 3500);   // the lookup and then the image, each held 2 s
    const after = await m();
    const sh = await evaluate(`window.__shifts.filter((x) => x.t > ${t0} + 400)`);
    const ix = await evaluate(`(() => { window.__ixOn = false; return window.__ix; })()`);
    const gx = await evaluate('window.__gx');
    if (CASE === 'visa') ok(gx.length === 1, `${tag}: the globe never moved as the visa fact filled in (${gx.join(' → ')})`);
    if (CASE === 'visa') {
      const shown = [...new Set(ix.filter((k) => k.startsWith('visible@')))];
      ok(ix.length && ix[0].startsWith('hidden@') && shown.length === 1 && ix[ix.length - 1].startsWith('visible@'),
         `${tag}: the facts' ⓘ held hidden while the visa fact waited, then shown once, in one place (${ix.join(' → ')})`);
    }
    if (CASE === 'visa' && process.env.PC_DROP) ok(/…/.test(before.visa || '') && before.pend > 0 && after.visa === null && after.pend === 0 && after.hold === 'visa',
                            `${tag}: the visa fact waited ("${before.visa}"), then had nothing to say: its line held empty (hold: ${after.hold})`);
    else if (CASE === 'visa') ok(/…/.test(before.visa || '') && before.pend > 0 && after.visa && !/…/.test(after.visa) && after.pend === 0,
                            `${tag}: the visa fact waited ("${before.visa}") and filled in place ("${after.visa}")`);
    else ok(before.img === 'none' || /false/.test(before.img), `${tag}: the photo was still on its way at open (${before.img})`) &&
         ok(/^true:.*\bin\b/.test(after.img), `${tag}: and then shown (${after.img})`);
    ok(before.h === after.h && before.next === after.next && JSON.stringify(before.photoBox) === JSON.stringify(after.photoBox),
       `${tag}: the card's height ${before.h} → ${after.h}, the next row ${before.next} → ${after.next}, photo box ${before.photoBox} → ${after.photoBox}`);
    ok(!sh.length, `${tag}: no layout shift after the open (${JSON.stringify(sh)})`);
    return finish();
  }

  if (CASE === 'cut') {
    // A fact cut short by the end of its line ("…") shows in full in a tip when the pointer comes to it;
    // one that fits gets none.
    await click(`#topCards tr[data-iso="${list[0]}"] td.rank`);
    await sleep(400);
    const hover = async (txt) => {
      const r = await evaluate(`(() => { const f = document.querySelector('tr.pcrow .pcfact'); f.textContent = ${JSON.stringify(txt)};
        f.scrollIntoView({ block: 'center' }); const b = f.getBoundingClientRect(); return { x: b.left + Math.min(20, b.width / 2), y: b.top + b.height / 2 }; })()`);
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 2, y: 2, button: 'none' });
      await sleep(350);
      // A phone has no hover: a tap on the fact.
      for (const type of PHONE ? ['mouseMoved', 'mousePressed', 'mouseReleased'] : ['mouseMoved'])
        await send('Input.dispatchMouseEvent', { type, x: r.x, y: r.y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 });
      await sleep(250);
      return evaluate(`(() => { const t = document.getElementById('wgtip'), f = document.querySelector('tr.pcrow .pcfact'), p = f.parentElement;
        const at = document.elementFromPoint(${r.x}, ${r.y});
        return { tip: t && !t.hidden ? t.textContent : null, on: f.hasAttribute('data-tip') ? 'fact' : p.hasAttribute('data-tip') ? 'line' : null,
          at: at ? at.className || at.tagName : null, line: [p.scrollWidth, p.clientWidth] }; })()`);
    };
    const long = '💰 ~64% cheaper than the Netherlands, and a great deal more words than any line can hold at this width, '
      + 'however wide the screen: the line on a desktop is over 900px long';
    const r1 = await hover(long);
    ok(r1.tip && r1.tip.includes('a great deal more words') && r1.on === (W <= 760 ? 'fact' : 'line'), `${tag}: a cut fact reads in full in a tip, on the ${r1.on} (${JSON.stringify(r1).slice(0, 160)})`);
    const r2 = await hover('💰 ~64% cheaper');
    ok(!r2.tip && !r2.on, `${tag}: a fact that fits gets no tip (${JSON.stringify(r2)})`);
    return finish();
  }

  if (CASE === 'layout') {
    // Columns don't move when a postcard opens; phones stack it (photo strip on top), wider screens put
    // the photo on the left; no sideways scroll with it open.
    const cols = () => evaluate(`[...document.querySelectorAll('#topCards table.gradetable thead th')].map((t) => Math.round(t.getBoundingClientRect().width * 10) / 10)`);
    const c0 = await cols();
    const a = list[0];
    await click(`#topCards tr[data-iso="${a}"] td.rank`);
    await sleep(600);
    const c1 = await cols();
    ok(c0.join() === c1.join(), `${tag}: column widths the same open and closed (${c0.join(' ')} | ${c1.join(' ')})`);
    const g = await evaluate(`(() => { const c = document.querySelector('tr.pcrow .postcard'); const p = c.querySelector('.pcphoto').getBoundingClientRect(), b = c.querySelector('.pcbody').getBoundingClientRect();
      const t = document.querySelector('#topCards table.gradetable').getBoundingClientRect(), r = c.getBoundingClientRect();
      return { photo: [p.left, p.top, p.width, p.height].map(Math.round), body: [b.left, b.top, b.width, b.height].map(Math.round), card: [r.left, r.right].map(Math.round), table: [t.left, t.right].map(Math.round),
        sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }; })()`);
    if (W < 600) ok(g.photo[1] + g.photo[3] <= g.body[1] + 1 && g.photo[2] >= g.body[2] - 2, `${tag}: stacked: the photo a strip on top (${JSON.stringify(g)})`);
    else ok(g.photo[0] + g.photo[2] <= g.body[0] + 1 && Math.abs(g.photo[1] - g.body[1]) < 40, `${tag}: the photo on the left (${JSON.stringify(g)})`);
    ok(g.card[0] >= g.table[0] - 1 && g.card[1] <= g.table[1] + 1, `${tag}: the card stays inside the table (${g.card} in ${g.table})`);
    ok(g.sw <= g.cw, `${tag}: no sideways scroll with it open (${g.sw} <= ${g.cw})`);
    // The facts' ⓘ (round 18): right after the last fact, on its line (one line each up to 760px), one
    // Tab stop named "More info", a touch target of 24px or more, clear of the last fact and the buttons;
    // none in the buttons row.
    await waitFor(`!document.querySelector('tr.pcrow .pcpend')`, 8000);
    await sleep(200);
    const i = await evaluate(`(() => { const c = document.querySelector('tr.pcrow .postcard'), i = c.querySelector('.pcinfo'); if (!i) return null;
      const fs = [...c.querySelectorAll('.pcfact')], last = fs[fs.length - 1].getBoundingClientRect(), r = i.getBoundingClientRect(), a = getComputedStyle(i, '::after');
      const ins = ['top', 'right', 'bottom', 'left'].map((k) => parseFloat(a[k]) || 0);
      const hr = { l: r.left + ins[3], t: r.top + ins[0], r: r.right - ins[1], b: r.bottom - ins[2] };
      const over = (q) => Math.min(hr.r, q.right) - Math.max(hr.l, q.left) > 0.05 && Math.min(hr.b, q.bottom) - Math.max(hr.t, q.top) > 0.05;
      return { n: c.querySelectorAll('.pcinfo').length, inFacts: !!i.closest('.pcfacts'), inBtns: !!i.closest('.pcbtns'), gap: Math.round(r.left - last.right),
        sameLine: Math.abs((r.top + r.bottom) / 2 - (last.top + last.bottom) / 2) <= 3, lines: new Set(fs.map((f) => Math.round(f.getBoundingClientRect().top))).size,
        tab: i.tabIndex, role: i.getAttribute('role'), label: i.getAttribute('aria-label'), hit: [Math.round(r.width - ins[1] - ins[3]), Math.round(r.height - ins[0] - ins[2])],
        overLast: over(last), overBtns: [...c.querySelectorAll('.pcbtns > *')].some((b) => over(b.getBoundingClientRect())),
        factsH: Math.round(c.querySelector('.pcfacts').getBoundingClientRect().height * 10) / 10, lineH: Math.round(parseFloat(getComputedStyle(c.querySelector('.pcfacts')).lineHeight) * 10) / 10 }; })()`);
    ok(i && i.n === 1 && i.inFacts && !i.inBtns && i.gap >= 0 && i.gap <= 8 && i.sameLine, `${tag}: the facts' ⓘ right after the last fact, on its line (${JSON.stringify(i)})`);
    ok(i && i.factsH <= (W <= 760 ? i.lines : 1) * i.lineH + 0.5, `${tag}: the ⓘ adds no line (${i && i.factsH}px for ${W <= 760 ? i && i.lines : 1} line(s) of ${i && i.lineH}px)`);
    ok(i && i.tab === 0 && i.role === 'button' && i.label === 'More info' && i.hit[0] >= 24 && i.hit[1] >= 24, `${tag}: a Tab stop, "More info", touch target ${i && i.hit.join('x')}`);
    ok(i && !i.overLast && !i.overBtns, `${tag}: its touch target clear of the last fact and the buttons (${i && JSON.stringify({ overLast: i.overLast, overBtns: i.overBtns })})`);
    return finish();
  }

  if (CASE === 'no_prefetch') {
    // B1-3 Task 15: the badge is vector, drawn from 'lo': d3 (/vendor/d3geo.js) and /vg.js are asked for when the first
    // postcard opens, never by a cold landing (no trip, no Wander List globe: nothing else on Top Picks draws a globe);
    // then the badge draws. Resource timing: every /vendor/, /geo/ and /vg.js request of this page view.
    const reqs = `performance.getEntriesByType('resource').map((e) => new URL(e.name).pathname).filter((p) => /^\\/(vendor|geo)\\/|^\\/vg\\.js$/.test(p))`;
    await sleep(2500);   // past the load event and the page's own idle work
    const before = await evaluate(reqs), load = await evaluate(`(() => { const n = performance.getEntriesByType('navigation')[0]; return n ? Math.round(n.loadEventEnd) : null; })()`);
    ok(Array.isArray(before) && before.length === 0 && load > 0, `${tag}: a cold landing asks for no /vendor/, /geo/ or /vg.js, 2.5 s after it is ready (load ${load} ms) (${JSON.stringify(before)})`);
    const a = list[0], PX = W >= 960 ? 104 : 72;
    await click(`#topCards tr[data-iso="${a}"] td.rank`);
    const d = await waitFor(`(() => { const c = document.querySelector('tr.pcrow canvas.pcglobe'); return c && c.getAttribute('data-drawn'); })()`, 10000);
    const after = await evaluate(reqs);
    ok(d === a + '|' + PX && after.filter((x) => x === '/vendor/d3geo.js').length === 1 && after.filter((x) => x === '/vg.js').length === 1,
       `${tag}: the first postcard (${a}) asks for /vendor/d3geo.js and /vg.js, once each, and draws its badge (${d}; ${JSON.stringify(after)})`);
    return finish();
  }
  if (CASE === 'globe') {
    // The globe badge (round 16; round 18 moved it, round 24 to right after the words): drawn (opaque
    // pixels, some the highlight green); from 960px a 104x104 box 24-32px after the words (the spare room
    // right of it, by the ✕; vertically centred, over no text), narrower 72x72 at 6px from the photo's bottom-left, under the
    // credit ⓘ (still what a tap there hits), the flag centred beside it from 601px (in the plain photo
    // from 960px); redrawn rows keep it; a map card has none; opening a postcard adds no layout shift.
    // PC_BASELINE=1 (a base tree): only the shift is measured.
    const a = list[0];
    // A non-US reader's visa table in first (no fact waiting at the open, so the gap is the plain one).
    await evaluate(`(async () => { if (guidePassport() !== 'US' && typeof ensureVisaMatrix === 'function') await ensureVisaMatrix(); return 1; })()`);
    const cls0 = await evaluate('window.__cls');
    await click(`#topCards tr[data-iso="${a}"] td.rank`);
    await sleep(1200);
    const cls1 = await evaluate('window.__cls');
    console.log('OPENCLS ' + JSON.stringify({ before: cls0, after: cls1, delta: +(cls1 - cls0).toFixed(5) }));
    ok(cls1 - cls0 === 0, `${tag}: opening a postcard adds no layout shift (${cls0} → ${cls1})`);
    if (process.env.PC_BASELINE) return finish();
    const BESIDE = W >= 960, PX = BESIDE ? 104 : 72;
    const badge = (sel) => `(() => { const c = document.querySelector('${sel} canvas.pcglobe'); if (!c || !c.getAttribute('data-drawn')) return null;
      const x = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let op = 0, hl = 0;
      for (let i = 0; i < x.length; i += 4) { if (x[i + 3] > 200) op++; if (x[i + 3] > 200 && x[i] < 40 && x[i + 1] > 70 && x[i + 1] < 160 && x[i + 2] < 70) hl++; }
      const card = c.closest('.postcard'), box = card.querySelector('.pcphoto'), p = box.getBoundingClientRect(), r = c.getBoundingClientRect(), f = box.querySelector('.pcflag').getBoundingClientRect();
      const k = card.getBoundingClientRect(), bo = card.querySelector('.pcbody'), b = bo.getBoundingClientRect(), xb = card.querySelector('.pcclose').getBoundingClientRect();
      bo.style.flex = 'none'; const need = bo.getBoundingClientRect().width; bo.style.flex = '';
      const over = (q) => q.width && r.left < q.right - 0.5 && q.left < r.right - 0.5 && r.top < q.bottom - 0.5 && q.top < r.bottom - 0.5;
      const texts = [...card.querySelectorAll('.pcline, .pcfl, .pcfact, .pcbtn, .pcinfo')].map((e) => e.getBoundingClientRect());
      return { n: document.querySelectorAll('${sel} canvas.pcglobe').length, drawn: c.getAttribute('data-drawn'), w: c.width, h: c.height, op, hl, px: c.width * c.height,
        inPhoto: !!c.closest('.pcphoto'), left: Math.round(r.left - p.left), bottom: Math.round(p.bottom - r.bottom), cw: Math.round(r.width), ch: Math.round(r.height),
        rightOfWords: Math.round((r.left - b.left - need) * 10) / 10, rightOfBody: Math.round(r.left - b.right), toX: Math.round(xb.left - r.right), mid: Math.round((r.top + r.bottom) / 2 - (k.top + k.bottom) / 2),
        overText: texts.some(over), overX: over(xb), overPhoto: over(p),
        flagC: Math.round((f.left + f.right) / 2 - p.left), boxW: Math.round(p.width), boxH: Math.round(p.height), aria: c.getAttribute('aria-hidden'),
        z: getComputedStyle(c).zIndex, pe: getComputedStyle(c).pointerEvents, dpr: devicePixelRatio }; })()`;
    const g = await waitFor(badge('tr.pcrow'), 10000);
    if (!ok(g && g.drawn === a + '|' + PX, `${tag}: ${a}'s postcard has its globe badge drawn at ${PX}px (${JSON.stringify(g)})`)) return finish();
    ok(g.n === 1 && g.aria === 'true' && !g.inPhoto && g.w === Math.round(PX * Math.min(g.dpr, 2)) && g.h === g.w, `${tag}: one badge, aria-hidden, outside .pcphoto, ${g.w}px backing for ${g.dpr}x (DPR capped at 2)`);
    ok(g.op > g.px * 0.35 && g.hl > 0, `${tag}: the badge has the globe's pixels (${g.op} of ${g.px} opaque) and the highlight green (${g.hl})`);
    if (BESIDE) ok(g.cw === 104 && g.ch === 104 && !g.overPhoto && g.rightOfWords >= BOX - 0.5 && g.rightOfWords <= BOX + 3 && g.rightOfBody === CARD_GAP
                   && g.toX >= 0 && Math.abs(g.mid) <= 1 && !g.overText && !g.overX,
                   `${tag}: 104x104 right after the words (box ${g.rightOfWords}px after their longest line, ${BOX}-${BOX + 3}; ${g.rightOfBody}px after their box), the spare room to its right (${g.toX}px to the ✕), centred (${g.mid}), over no text or ✕`);
    else ok(g.cw === 72 && g.ch === 72 && g.left === 6 && g.bottom === 6 && !g.overText && !g.overX, `${tag}: 72x72, 6px in from the photo's bottom-left (${g.cw}x${g.ch} at ${g.left},${g.bottom})`);
    ok(g.pe === 'none', `${tag}: the badge takes no taps (${g.pe})`);
    const wantFlag = W > 600 && !BESIDE ? 78 + (g.boxW - 78) / 2 : g.boxW / 2;
    ok(Math.abs(g.flagC - wantFlag) <= 2, `${tag}: the flag centres ${W > 600 && !BESIDE ? 'in the space right of the badge' : 'in the photo'} (${g.flagC} vs ${wantFlag})`);
    const ph = await waitFor(`(() => { const i = document.querySelector('tr.pcrow img.pcimg.in'), c = document.querySelector('tr.pcrow .pccredit'); if (!i || !c) return null;
      const r = c.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return { hit: !!(hit && hit.closest('.pccredit')), z: getComputedStyle(c).zIndex }; })()`, 9000);
    ok(ph && ph.hit && +ph.z > +g.z, `${tag}: with the photo in, a tap on the credit ⓘ still hits it (z ${ph && ph.z} over the badge's ${g.z}) (${JSON.stringify(ph)})`);
    // A redraw of the open card (Add to trip) keeps a drawn badge.
    await click('tr.pcrow .pctrip');
    const g2 = await evaluate(badge('tr.pcrow'));
    ok(g2 && g2.drawn === a + '|' + PX && g2.op === g.op, `${tag}: after 🧳 Add to trip redraws the card, the badge is still drawn (${g2 && g2.op} opaque)`);
    await click('tr.pcrow .pctrip');
    // Another row: its own country.
    const b = list[1];
    await click(`#topCards tr[data-iso="${b}"] td.rank`);
    const g3 = await waitFor(badge('tr.pcrow'), 8000);
    ok(g3 && g3.drawn === b + '|' + PX && g3.n === 1, `${tag}: ${b}'s postcard draws ${b} (${g3 && g3.drawn})`);
    await press('Escape');
    // Hidden gems rows too.
    await evaluate(`(() => { const d = document.getElementById('gemsBox'); if (d) { d.open = true; d.dispatchEvent(new Event('toggle')); } })()`);
    await sleep(800);
    const gl = await rows('#gemRows');
    if (gl.length) {
      await click(`#gemRows tr[data-iso="${gl[0]}"] td.rank`);
      const g4 = await waitFor(badge('#gemRows tr.pcrow'), 8000);
      ok(g4 && g4.drawn === gl[0] + '|' + PX, `${tag}: a Hidden gems row's postcard has the badge too (${g4 && g4.drawn})`);
      await press('Escape');
    }
    // A map card: none.
    const iso = process.env.PC_ISO || 'JP';
    await evaluate(`document.querySelector('#valueMap path[data-iso="${iso}"]').dispatchEvent(new MouseEvent('click', { bubbles: true }))`);
    const mc = await waitFor(`(() => { const c = document.querySelector('.countrycard .postcard'); return c ? { badges: c.querySelectorAll('canvas.pcglobe').length } : null; })()`, 8000);
    ok(mc && mc.badges === 0, `${tag}: a map card has no badge (${JSON.stringify(mc)})`);
    return finish();
  }

  if (CASE === 'shots') {
    // Proof screenshots: an open postcard in Top Picks ("Any time": the 🧳 days fact), Hidden gems, a
    // map card on the Top Picks map and on the Currency map. PC_SHOTS/<prefix>_<what>_<W>.png
    const dir = process.env.PC_SHOTS || path.join(path.dirname(new URL(import.meta.url).pathname), 'shots');
    fs.mkdirSync(dir, { recursive: true });
    const pre = process.env.PC_PREFIX || 'us';
    const snap = async (name, sel) => {
      await evaluate(`(() => { const el = document.querySelector(${JSON.stringify(sel)}); if (el) el.scrollIntoView({ block: 'center', behavior: 'instant' }); })()`);
      await sleep(1800);
      const r = await send('Page.captureScreenshot', { format: 'png' });
      const p = `${dir}/${pre}_${name}_${W}.png`; fs.writeFileSync(p, Buffer.from(r.result.data, 'base64'));
      const t = await evaluate(`(() => { const c = document.querySelector(${JSON.stringify(sel)}); return c ? c.innerText.replace(/\s+/g, ' ').trim().slice(0, 200) : null; })()`);
      ok(!!t, `${tag}: ${name}: ${p} — "${t}"`);
    };
    await click(`#topCards tr[data-iso="${list[0]}"] td.rank`);
    await waitFor(`(() => { const i = document.querySelector('tr.pcrow img.pcimg'); return i && i.complete; })()`, 8000);
    await snap('toppicks', 'tr.pcrow');
    if (!process.env.PC_ONLY) {
      await evaluate(`(() => { const d = document.getElementById('gemsBox'); d.open = true; d.dispatchEvent(new Event('toggle')); })()`);
      await sleep(600);
      const gl = await rows('#gemRows');
      await click(`#gemRows tr[data-iso="${gl[0]}"] td.rank`);
      await waitFor(`(() => { const i = document.querySelector('tr.pcrow img.pcimg'); return i && i.complete; })()`, 8000);
      await snap('gems', 'tr.pcrow');
      await press('Escape');
      const iso = process.env.PC_ISO || 'JP';
      await evaluate(`document.querySelector('#valueMap path[data-iso="${iso}"]').dispatchEvent(new MouseEvent('click', { bubbles: true }))`);
      await waitFor(`(() => { const i = document.querySelector('.countrycard img.pcimg'); return i && i.complete && !document.querySelector('.countrycard .pcpend'); })()`, 8000);
      await snap('map-toppicks', '.countrycard');
      await evaluate(`(async () => { await activateTab('data', true); await setDataMode('currency'); return 1; })()`);
      await waitFor(`!!document.querySelector('#map svg path[data-iso="${iso}"]')`, 15000);
      await evaluate(`document.querySelector('#map path[data-iso="${iso}"]').dispatchEvent(new MouseEvent('click', { bubbles: true }))`);
      await waitFor(`(() => { const i = document.querySelector('.countrycard img.pcimg'); return i && i.complete && !document.querySelector('.countrycard .pcpend'); })()`, 8000);
      await snap('map-currency', '.countrycard');
    }
    return finish();
  }

  if (CASE === 'still') {
    // Round 24: from 960px the globe sits right after the words (24-32px on, the spare room to its right)
    // and never moves once the card has painted: watched every frame from the click for PC_HOLD ms (a
    // late visa table with PC_SLOW_VISA and a non-US PC_SEED), no layout shift recorded after the open
    // (CLS 0), the facts not cut short where the words had room, no sideways scroll. The first Top Picks
    // rows (PC_ISOS: these countries instead), then the first Hidden gems row; the first open is the cold
    // one (the page just loaded), the rest warm.
    const HOLD = +process.env.PC_HOLD || 2500, BESIDE = W >= 960;
    const want = (process.env.PC_ISOS || '').split(',').filter(Boolean);
    const targets = [];
    if (want.length) for (const iso of want) targets.push(['#topCards', iso]);
    else { for (const iso of list.slice(0, 4)) targets.push(['#topCards', iso]);
      await evaluate(`(() => { const d = document.getElementById('gemsBox'); if (d && !d.open) { d.open = true; d.dispatchEvent(new Event('toggle')); } })()`);
      await sleep(800);
      const gl = await rows('#gemRows');
      if (gl.length) targets.push(['#gemRows', gl[0]]); }
    for (const [host, iso] of targets) {
      // A country not in the list (PC_ISOS): its card opened under the host's first row (the row's data-iso
      // swapped first), the same postcard as under its own row.
      const sel = await evaluate(`(() => { const h = document.querySelector('${host}'); let tr = h.querySelector('tr[data-iso="${iso}"]');
        if (!tr) { tr = h.querySelector('table.gradetable:not(.skeleton) tbody tr[data-iso]'); if (!tr) return null; tr.dataset.iso = '${iso}'; tr.dataset.swapped = '1'; }
        return '${host} tr[data-iso="${iso}"] td.rank'; })()`);
      if (!ok(!!sel, `${tag}: ${iso}'s row in ${host}`)) continue;
      // __vw: the visa fact was still waiting ("🛂 …") when the card first painted, its room held (a non-US reader's
      // first open, the table not in yet): the gap may then be wider than BOX + 3, never moving.
      await evaluate(`(() => { window.__gx = []; window.__gxOn = true; window.__vw = undefined; let last = '';
        const f = () => { const c = document.querySelector('tr.pcrow .postcard'), g = c && c.querySelector('canvas.pcglobe'), b = c && c.querySelector('.pcbody');
          if (c && window.__vw === undefined) window.__vw = !!c.querySelector('.pcfact.pcpend[data-k="visa"]');
          if (g) { const r = g.getBoundingClientRect(), k = c.getBoundingClientRect();
            const s = Math.round((r.left - k.left) * 10) / 10 + ',' + Math.round((r.top - k.top) * 10) / 10 + ',' + Math.round(r.width) + '|' + Math.round(b.getBoundingClientRect().width * 10) / 10 + '|' + Math.round(k.height * 10) / 10;
            if (s !== last) { window.__gx.push([Math.round(performance.now()), s]); last = s; } }
          if (window.__gxOn) requestAnimationFrame(f); };
        requestAnimationFrame(f); return 1; })()`);
      const c0 = await evaluate('window.__cls'), n0 = await evaluate('window.__shifts.length');
      await click(sel);
      await sleep(HOLD);
      const r = await evaluate(`(() => { window.__gxOn = false; const c = document.querySelector('tr.pcrow .postcard'); if (!c) return null;
        const g = c.querySelector('canvas.pcglobe').getBoundingClientRect(), b = c.querySelector('.pcbody'), br = b.getBoundingClientRect(), k = c.getBoundingClientRect();
        const fl = c.querySelector('.pcfl'), i = c.querySelector('.pcinfo'), x = c.querySelector('.pcclose').getBoundingClientRect();
        b.style.flex = 'none'; const need = b.getBoundingClientRect().width; b.style.flex = '';
        const tr = c.closest('tr.pcrow');
        const cs = getComputedStyle(c), spare = k.right - parseFloat(cs.paddingRight) - parseFloat(cs.borderRightWidth) - g.right;
        return { iso: tr.getAttribute('data-pc-iso'), frames: window.__gx, gap: Math.round((g.left - br.left - need) * 10) / 10, spare: Math.round(spare * 10) / 10, toX: Math.round(x.left - g.right),
          key: tr.getAttribute('data-pcw-for'), visaWaited: !!window.__vw,
          body: Math.round(br.width * 10) / 10, need: Math.round(need * 10) / 10, pcw: tr.style.getPropertyValue('--pcw'), card: Math.round(k.width),
          cut: fl.scrollWidth > fl.clientWidth + 1, info: i ? getComputedStyle(i).visibility : null, pend: c.querySelectorAll('.pcpend').length,
          mid: Math.round((g.top + g.bottom) / 2 - (k.top + k.bottom) / 2), h: Math.round(k.height * 10) / 10, facts: fl.textContent.slice(0, 90),
          sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth }; })()`);
      const c1 = await evaluate('window.__cls'), sh = await evaluate(`window.__shifts.slice(${n0})`);
      if (!ok(r && r.iso === iso, `${tag}: ${iso}'s postcard open (${r && r.iso})`)) continue;
      // Shifts from the card (a source inside tr.pcrow) apart from the page's own: on a slow cold load the table's late
      // marks (a row's pills: "pillwrap") can register a ~0 shift while the card is open, on origin/main too.
      const shPc = sh.filter((x) => x.src.some((n) => /^PC:/.test(n)));
      console.log('STILL ' + JSON.stringify({ tag, iso, host, ...r, cls: +(c1 - c0).toFixed(5), clsPc: +shPc.reduce((a, x) => a + x.v, 0).toFixed(5), nPc: shPc.length, pageShifts: sh.filter((x) => !shPc.includes(x)) }));
      const pos = [...new Set(r.frames.map((f) => f[1].split('|')[0]))], hs = [...new Set(r.frames.map((f) => f[1].split('|')[2]))];
      ok(pos.length === 1, `${tag}: ${iso}: the globe never moved after the card painted (${r.frames.map((f) => f[0] + ':' + f[1]).join(' → ')})`);
      ok(hs.length === 1, `${tag}: ${iso}: the card's height never changed (${hs.join(' → ')})`);
      ok(!shPc.length && (c1 - c0 === 0 || sh.every((x) => x.v < 0.0001)),
         `${tag}: ${iso}: no layout shift from the card after the open (CLS +${+(c1 - c0).toFixed(5)}${sh.length ? '; the page\'s own: ' + JSON.stringify(sh).slice(0, 200) : ''})`);
      if (BESIDE) {
        const roomShort = r.body < r.need - 0.5, full = r.spare < 1;
        // The globe's box BOX after the end of the words' longest line (the sphere ~28px as seen: the gap case);
        // more only where the visa fact waited at the first paint (its room held) or the words wrapped short of their box
        // (too little room: the globe then at the right, as before); less only with no spare room right of it (the
        // words had between their width and it + PAD), never under the card's own gap.
        ok((roomShort || (r.gap >= CARD_GAP - 0.5 && (r.gap >= BOX - 0.5 || full))) && (r.gap <= BOX + 3 || roomShort || r.visaWaited),
           `${tag}: ${iso}: the globe's box ${r.gap}px after the words (body ${r.body} of ${r.need} needed, --pcw ${r.pcw}, ${r.key}${r.visaWaited ? ', the visa fact waited at the first paint' : ''}${roomShort ? ', too little room' : ''}), ${r.spare}px of spare room to its right`);
        ok(Math.abs(r.mid) <= 1 && r.h <= 138.5, `${tag}: ${iso}: centred (${r.mid}), the card ${r.h}px tall`);
        ok(!r.cut || roomShort, `${tag}: ${iso}: the facts cut short only where the words had too little room (${r.cut ? 'cut' : 'whole'}: "${r.facts}")`);
      }
      ok(r.info === 'visible' && r.pend === 0, `${tag}: ${iso}: everything filled in, the facts' ⓘ shown (${r.info}, ${r.pend} waiting)`);
      ok(r.sw <= r.cw, `${tag}: ${iso}: no sideways scroll (${r.sw} <= ${r.cw})`);
      await press('Escape');
      await evaluate(`(() => { const t = document.querySelector('tr[data-swapped]'); if (t) { delete t.dataset.swapped; } return 1; })()`);
      await sleep(300);
    }
    return finish();
  }

  // Round 24 fix pass: a row in a host to open (PC_ISOS can name a country not listed: the host's first row is
  // swapped to it, the same postcard as under its own row).
  const rowSel = (host, iso) => evaluate(`(() => { const h = document.querySelector('${host}'); let tr = h && h.querySelector('tr[data-iso="${iso}"]');
    if (!tr) { tr = h && h.querySelector('table.gradetable:not(.skeleton) tbody tr[data-iso]'); if (!tr) return null; tr.dataset.iso = '${iso}'; tr.dataset.swapped = '1'; }
    return '${host} tr[data-iso="${iso}"] td.rank'; })()`);
  const openGems = async () => { await evaluate(`(() => { const d = document.getElementById('gemsBox'); if (d && !d.open) { d.open = true; d.dispatchEvent(new Event('toggle')); } return 1; })()`); await sleep(800); };

  if (CASE === 'gap') {
    // The gap Doug sees, from the end of the words' ink to the drawn sphere, by pixels: a clip of the open card
    // (photo in, globe drawn, nothing waiting), read back in the page: the card's own background beside the words,
    // then each pixel column across the words and the globe, ink wherever a pixel stands off that background. Held to
    // 24-32px wherever the words have room (spare room right of the globe). PC_SHOTS: the clips saved there.
    const dir = process.env.PC_SHOTS || '';
    if (dir) fs.mkdirSync(dir, { recursive: true });
    const pre = process.env.PC_PREFIX || 'gap', dpr = +process.env.PC_DPR || 1;
    for (const want of (process.env.PC_ISOS || 'EG,TW,PH,BA,GEM').split(',').filter(Boolean)) {
      let host = '#topCards', iso = want;
      if (want === 'ANY') iso = list[0];
      if (want === 'GEM') { await openGems(); host = '#gemRows'; iso = (await rows('#gemRows'))[0]; }
      const sel = await rowSel(host, iso);
      if (!ok(!!sel, `${tag}: ${want}'s row in ${host}`)) continue;
      await click(sel);
      await waitFor(`(() => { const c = document.querySelector('tr.pcrow .postcard'), i = c && c.querySelector('img.pcimg'), g = c && c.querySelector('canvas.pcglobe');
        return !!(c && i && i.complete && i.classList.contains('in') && g && g.getAttribute('data-drawn') && !c.querySelector('.pcpend')); })()`, 9000);
      await sleep(600);
      const r = await evaluate(`(() => { const c = document.querySelector('tr.pcrow .postcard'); c.scrollIntoView({ block: 'center', behavior: 'instant' });
        const k = c.getBoundingClientRect(), g = c.querySelector('canvas.pcglobe').getBoundingClientRect(), b = c.querySelector('.pcbody').getBoundingClientRect();
        return { x: k.left + scrollX, y: k.top + scrollY, w: k.width, h: k.height, bodyL: b.left - k.left, gL: g.left - k.left, gR: g.right - k.left, gT: g.top - k.top, gB: g.bottom - k.top }; })()`);
      const n = await evaluate(pcNow);
      await sleep(200);
      const cap = await send('Page.captureScreenshot', { format: 'png', clip: { x: r.x - 8, y: r.y - 8, width: r.w + 16, height: r.h + 16, scale: 1 } });
      const b64 = cap.result.data;
      const name = { ANY: 'anytime-' + iso, GEM: 'gem-' + iso }[want] || want;
      if (dir) fs.writeFileSync(`${dir}/${pre}_${name}_${W}${dpr > 1 ? '@' + dpr : ''}_${process.env.PC_SCHEME || 'light'}.png`, Buffer.from(b64, 'base64'));
      const v = await evaluate(`(async () => { const img = new Image(); img.src = 'data:image/png;base64,${b64}'; await img.decode();
        const cv = document.createElement('canvas'); cv.width = img.naturalWidth; cv.height = img.naturalHeight; const x = cv.getContext('2d'); x.drawImage(img, 0, 0);
        const d = x.getImageData(0, 0, cv.width, cv.height).data, s = cv.width / ${r.w + 16}, P = (css) => Math.round((css + 8) * s);
        const px = (X, Y) => { const i = (Y * cv.width + X) * 4; return [d[i], d[i + 1], d[i + 2]]; };
        const bg = px(P(${r.bodyL} - 7), P(${r.h / 2})), y0 = P(14), y1 = P(${r.h} - 14);
        const colMax = (X) => { let m = 0; for (let Y = y0; Y < y1; Y++) { const p = px(X, Y); m = Math.max(m, Math.abs(p[0] - bg[0]) + Math.abs(p[1] - bg[1]) + Math.abs(p[2] - bg[2])); } return m; };
        const out = {};
        for (const T of [48, 120]) {
          let textR = -1, sph = -1;
          for (let X = P(${r.bodyL}); X < P(${r.gL}); X++) if (colMax(X) > T) textR = X;
          for (let X = P(${r.gL}); X < P(${r.gR}); X++) if (colMax(X) > T) { sph = X; break; }
          out['t' + T] = textR >= 0 && sph >= 0 ? Math.round((sph - textR - 1) / s * 10) / 10 : null;
          if (T === 48) { out.inset = Math.round((sph - P(${r.gL})) / s * 10) / 10; out.inkEnd = Math.round((P(${r.gL}) - textR - 1) / s * 10) / 10; }
        }
        return { s, bg, ...out }; })()`);
      const room = n && !(n.body < n.need - 0.5) && n.spare >= 1;
      console.log('GAP ' + JSON.stringify({ tag, want, iso, scheme: process.env.PC_SCHEME || 'light', dpr, visible: v && v.t48, strong: v && v.t120, inset: v && v.inset, boxGapFromInk: v && v.inkEnd, n }));
      ok(v && typeof v.t48 === 'number' && (!room || (v.t48 >= 24 && v.t48 <= 32)),
         `${tag}: ${want}${want !== iso ? ' (' + iso + ')' : ''}: the gap seen from the words' ink to the sphere is ${v && v.t48}px (24-32 with room: ${room}; the sphere ${v && v.inset}px inside its box, the box ${v && v.inkEnd}px after the ink; ${n && n.spare}px spare)`);
      await press('Escape');
      await evaluate(`(() => { const t = document.querySelector('tr[data-swapped]'); if (t) delete t.dataset.swapped; return 1; })()`);
      await sleep(300);
    }
    return finish();
  }

  if (CASE === 'monthsw') {
    // The reader's own month change with a card open swaps its last fact (📅 the best months on a plain row, 🧳 the
    // days on an "Any time" row, which names its month): the words' width is taken again inside that pick, so the
    // globe moves only in the pick's own frame (CLS-exempt) and the facts are never cut short with room to spare.
    // PC_START=any (default): opened on "Any time", a month picked, then "Any time" again; month: the other way. Each
    // country in its own region's Top 20 or its Hidden gems (so it is listed both ways), on one of its best
    // months where it is listed.
    const START = process.env.PC_START || 'any';
    const mon = () => evaluate(`document.getElementById('valueMonth').value`);
    const setMonth = async (v) => { await evaluate(`(() => { const s = document.getElementById('valueMonth'); s.value = '${v}'; s.dispatchEvent(new Event('change')); return 1; })()`); await sleep(700); };
    // Where it is listed: Top Picks, else Hidden gems (opened), else nowhere (null).
    const listed = (iso) => evaluate(`(() => { const d = document.getElementById('gemsBox'); if (d && !d.open) { d.open = true; d.dispatchEvent(new Event('toggle')); }
      for (const h of ['#topCards', '#gemRows']) if (document.querySelector(h + ' table.gradetable:not(.skeleton) tbody tr[data-iso="${iso}"]')) return h; return null; })()`);
    // The reader's pick: a real click on the month box opens its list, a real press on the month picks it.
    const pick = async (v) => {
      await evaluate(`(() => { const a = document.activeElement; if (a && a.blur) a.blur(); return 1; })()`); await sleep(300);
      await click(`span.combo:has(> #valueMonth) input.combo-input`); await sleep(300);
      await click(`span.combo:has(> #valueMonth) li.combo-opt[data-val="${v}"]`); await sleep(150);
      return mon();
    };
    await evaluate(`(() => { const s = document.getElementById('pickCount'); s.value = '20'; s.dispatchEvent(new Event('change')); return 1; })()`); await sleep(800);
    for (const iso of (process.env.PC_ISOS || 'EG,MA,CA,KE,PT').split(',').filter(Boolean)) {
      // Set up with no card open (script changes, not the reader's): its region, then a month where it is listed.
      const best = await evaluate(`(() => { setRegion(regionOf('${iso}')); return ((climate['${iso}'] || {}).best || []).filter((m) => m >= 1 && m <= 12); })()`);
      await sleep(700);
      await setMonth('0');
      const onAny = await listed(iso);
      let m = null, hostM = null;
      for (const v of [...best, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]) { await setMonth(String(v)); if ((hostM = await listed(iso)) === onAny) { m = v; break; } }
      if (!ok(onAny && m, `${tag}: ${iso} listed on "Any time" (${onAny}) and on month ${m} (${hostM}: its region's Top 20 or Hidden gems)`)) continue;
      const a = START === 'any' ? '0' : String(m), b = START === 'any' ? String(m) : '0';
      await setMonth(a);
      await watchOn();
      const t0 = await evaluate('Math.round(performance.now() * 10) / 10');
      await click(`${onAny} tr[data-iso="${iso}"] td.rank`); await sleep(1500);
      const s0 = await evaluate(pcNow);
      const v1 = await pick(b); await sleep(1200);
      const s1 = await evaluate(pcNow);
      const v2 = await pick(a); await sleep(1200);
      const s2 = await evaluate(pcNow);
      const w = await watchOff();
      const sh = await evaluate(`window.__shifts.filter((x) => x.t > ${t0} + 500)`);
      const segs = stretches(w, t0);
      console.log('MONTHSW ' + JSON.stringify({ tag, iso, start: START, a, b, v1, v2, s0, s1, s2, frames: pcFrames(w, t0), inputs: pcInputs(w, t0) }));
      ok(s0 && s1 && s2 && s0.iso === iso && s1.iso === iso && s2.iso === iso && v1 === b && v2 === a,
         `${tag}: ${iso}: the card stayed open through the picks (${a} → ${v1} → ${v2})`);
      ok(s0 && s1 && s2 && s0.kind !== s1.kind && s2.kind === s0.kind, `${tag}: ${iso}: the last fact swapped (${s0 && s0.kind} → ${s1 && s1.kind} → ${s2 && s2.kind})`);
      for (const [s, what] of [[s0, 'opened'], [s1, 'after the pick'], [s2, 'after the pick back']]) {
        if (!s) continue;
        const short = s.body < s.need - 0.5;
        ok((!s.cut || short) && s.pend === 0, `${tag}: ${iso} ${what}: the facts ${s.cut ? 'CUT' : 'whole'} (body ${s.body} of ${s.need} needed, ${s.spare}px spare, --pcw ${s.pcw} for ${s.key}): "${s.facts}"`);
        ok((short || (s.gap >= CARD_GAP - 0.5 && (s.gap >= BOX - 0.5 || s.spare < 1))) && (s.gap <= BOX + 3 || short),
           `${tag}: ${iso} ${what}: the globe's box ${s.gap}px after the words (${BOX}-${BOX + 3})`);
      }
      ok(segs.every((x) => x.length <= 1), `${tag}: ${iso}: the globe moved only in the frame after the reader's input (${segs.map((x) => x.join('|')).join(' / ')}) (${pcFrames(w, t0)}; inputs ${pcInputs(w, t0)})`);
      ok(!sh.length, `${tag}: ${iso}: no layout shift without input (${JSON.stringify(sh).slice(0, 300)})`);
      await evaluate(`(() => { closePostcard(false); return 1; })()`); await sleep(200);
    }
    return finish();
  }

  if (CASE === 'owed') {
    // Review pass 2: a card measured while off screen (0 wide) keeps the width it has and owes the new one, taken when
    // the reader shows it, before it paints (pcPinOwed). PC_MODE=tab: a card open on Top Picks; another From picked on
    // the Flights tab (Top Picks hidden); back by the tab (PC_BACK=1: by Back; PC_BACK=script: activateTab with no
    // input at all); then that From's late loads. PC_MODE=gem: a Hidden gems card, the fold closed with nothing laid
    // out inside it (as browsers other than Chrome do: styles injected here), a month picked, the fold opened again,
    // watched, then 🧳 Add to trip. Every frame: one place for the globe from the first frame it shows on, through
    // late loads; the facts whole.
    const MODE = process.env.PC_MODE || 'tab', HOLD = +process.env.PC_HOLD || 5000;
    const shown = (w, t) => [...new Set(w.frames.filter((f) => f[0] > t && !/,0$/.test(f[1]) && f[1] !== 'none').map((f) => f[1]))];
    const pickCombo = async (box, text, val) => {
      await click(`span.combo:has(> #${box}) input.combo-input`); await sleep(300);
      if (text) { await send('Input.insertText', { text }); await sleep(400); }
      await click(`span.combo:has(> #${box}) li.combo-opt[data-val="${val}"]`); await sleep(600);
    };
    let iso, s0, mid, tShow, s1, s2, s3 = null;
    await watchOn();
    const t0 = await evaluate('Math.round(performance.now() * 10) / 10');
    if (MODE === 'gem') {
      await evaluate(`(() => { const st = document.createElement('style'); st.textContent = '#gemsBox:not([open]) #gemRows { display: none !important; }'; document.head.appendChild(st);
        document.getElementById('gemsBox').scrollIntoView({ block: 'start', behavior: 'instant' }); return 1; })()`);
      await click('#gemsBox > summary'); await sleep(900);
      const gl = await rows('#gemRows');
      if (!ok(gl.length > 0, `${tag}: gems listed (${gl.join(',')})`)) { await watchOff(); return finish(); }
      iso = (process.env.PC_ISOS || gl[0]).split(',')[0];
      const gm = await evaluate(`(document.querySelector('#gemRows tr[data-iso="${iso}"]') || {}).dataset.m || ''`);
      await click(`#gemRows tr[data-iso="${iso}"] td.rank`); await sleep(1500);
      s0 = await evaluate(pcNow);
      await click('#gemsBox > summary'); await sleep(600);          // folded: the card open, 0 wide
      // Any time <-> a month (the fact set changes), or with PC_TO another From (a row whose 🗓️ tag names a month
      // keeps its fact set either way).
      const m0 = await evaluate(`document.getElementById('valueMonth').value`), TO = process.env.PC_TO || '';
      const to = TO || (m0 === '0' ? (gm || '1') : '0');
      if (TO) await pickCombo('valueOrigin', { DE: 'Germ', GB: 'United K', IN: 'Indi', US: 'United S' }[TO] || TO, TO);
      else await pickCombo('valueMonth', '', to);
      mid = await evaluate(`(() => { const t = document.querySelector('tr.pcrow'); return t ? { iso: t.getAttribute('data-pc-iso'), w: t.getBoundingClientRect().width, key: t.getAttribute('data-pcw-for'), pcw: t.style.getPropertyValue('--pcw'), owed: !!t._pcOwed, month: document.getElementById('valueMonth').value } : null; })()`);
      if (!ok(mid && mid.iso === iso && mid.w === 0 && mid.owed && mid.key !== s0.key, `${tag}: ${iso}'s card folded away (0 wide), ${TO ? 'From → ' + TO : 'month ' + m0 + ' → ' + to}: the key moved on, the width owed (${JSON.stringify(mid)}; was ${s0 && s0.key} ${s0 && s0.pcw})`)) { await watchOff(); return finish(); }
      await evaluate(`(() => { document.getElementById('gemsBox').scrollIntoView({ block: 'start', behavior: 'instant' }); return 1; })()`); await sleep(200);
      tShow = await evaluate('Math.round(performance.now() * 10) / 10');
      await click('#gemsBox > summary');                             // the reader's unfold
    } else {
      iso = (process.env.PC_ISOS || list[0]).split(',')[0];
      const TO = process.env.PC_TO || 'DE';
      await click(`#topCards tr[data-iso="${iso}"] td.rank`); await sleep(1500);
      s0 = await evaluate(pcNow);
      await click('#tabs button[data-tab="data"]'); await sleep(1500);
      await evaluate(`(async () => { await setDataMode('flights'); return 1; })()`); await sleep(2500);
      await pickCombo('flightOrigin', { DE: 'Germ', GB: 'United K', IN: 'Indi' }[TO] || TO, TO);
      mid = await evaluate(`(() => { const t = document.querySelector('tr.pcrow'); return t ? { iso: t.getAttribute('data-pc-iso'), home: guidePassport(), w: t.getBoundingClientRect().width, key: t.getAttribute('data-pcw-for'), pcw: t.style.getPropertyValue('--pcw'), owed: !!t._pcOwed } : null; })()`);
      if (!ok(mid && mid.iso === iso && mid.home === TO && mid.w === 0 && mid.owed && mid.pcw === s0.pcw, `${tag}: ${iso}'s card hidden with its tab, From ${TO} picked on Flights: the width it had kept, the new one owed (${JSON.stringify(mid)})`)) { await watchOff(); return finish(); }
      tShow = await evaluate('Math.round(performance.now() * 10) / 10');
      const BACK = process.env.PC_BACK || '';
      if (BACK === 'script') await evaluate(`(async () => { activateTab('value', true); return 1; })()`);
      else if (BACK) await evaluate(`(() => { history.back(); return 1; })()`);
      else await click('#tabs button[data-tab="value"]');
    }
    await sleep(700);
    s1 = await evaluate(pcNow);
    await sleep(HOLD);
    s2 = await evaluate(pcNow);
    const tTrip = await evaluate('Math.round(performance.now() * 10) / 10');
    if (MODE === 'gem') { await click('tr.pcrow .pctrip'); await sleep(800); s3 = await evaluate(pcNow); }
    const w = await watchOff();
    console.log('OWED ' + JSON.stringify({ tag, mode: MODE, back: process.env.PC_BACK || '', iso, s0, mid, s1, s2, s3, frames: pcFrames(w, tShow), inputs: pcInputs(w, t0) }));
    const vis = shown(w, tShow);
    ok(vis.length === 1, `${tag}: ${iso}: shown again, the globe in one place from its first frame on (${vis.join(' | ')}; ${pcFrames(w, tShow).slice(0, 400)})`);
    ok(s1 && s2 && !s1.owed && s1.key === mid.key && s2.gx === s1.gx && !s1.cut && !s2.cut, `${tag}: ${iso}: measured for ${s1 && s1.key} when shown (${mid.pcw} → ${s1 && s1.pcw}), facts whole, still after ${HOLD}ms (${s1 && s1.gx} → ${s2 && s2.gx}) "${s2 && s2.facts}"`);
    if (s3) ok(s3.gx === s2.gx && s3.pcw === s2.pcw, `${tag}: ${iso}: 🧳 Add to trip didn't move it (${s2.gx} → ${s3.gx}, ${s2.pcw} → ${s3.pcw})`);
    if (s3) await click('tr.pcrow .pctrip');
    return finish();
  }

  if (CASE === 'trip') {
    // 🧳 Add to trip on an open card: the label swaps ("✓ On your trip"), and the buttons stay on one line, the card its
    // height and the globe its place (pcPin measured both labels). And back.
    for (const iso of (process.env.PC_ISOS || list.slice(0, 5).join(',')).split(',').filter(Boolean)) {
      const sel = await rowSel('#topCards', iso);
      if (!ok(!!sel, `${tag}: ${iso}'s row`)) continue;
      await click(sel); await sleep(1500);
      const m = () => evaluate(`(() => { const c = document.querySelector('tr.pcrow .postcard'); if (!c) return null; const g = c.querySelector('canvas.pcglobe').getBoundingClientRect(), k = c.getBoundingClientRect(), bt = c.querySelector('.pcbtns');
        return { gx: Math.round((g.left - k.left) * 10) / 10, h: Math.round(k.height * 10) / 10, lines: new Set([...bt.children].map((x) => Math.round(x.getBoundingClientRect().top))).size,
          label: c.querySelector('.pctrip').textContent, pcw: c.closest('tr.pcrow').style.getPropertyValue('--pcw') }; })()`);
      const m0 = await m();
      await click('tr.pcrow .pctrip'); await sleep(400);
      const m1 = await m();
      await click('tr.pcrow .pctrip'); await sleep(400);
      const m2 = await m();
      console.log('TRIP ' + JSON.stringify({ tag, iso, m0, m1, m2 }));
      ok(m0 && m1 && m2 && /On your trip/.test(m1.label) && /Add to trip/.test(m2.label) && m0.gx === m1.gx && m1.gx === m2.gx && m0.h === m1.h && m1.h === m2.h
         && m0.lines === 1 && m1.lines === 1 && m2.lines === 1 && m0.pcw === m1.pcw,
         `${tag}: ${iso}: 🧳 Add to trip → ✓ On your trip → back: one line of buttons, the card ${m0 && m0.h}px, the globe at ${m0 && m0.gx} (${JSON.stringify([m0, m1, m2])})`);
      await press('Escape');
      await evaluate(`(() => { const t = document.querySelector('tr[data-swapped]'); if (t) delete t.dataset.swapped; return 1; })()`); await sleep(300);
    }
    return finish();
  }

  if (CASE === 'tripw') {
    // Every country's one line against the buttons row with either trip label: the shortest one line is still the
    // wider, so the buttons are never the words' longest line (the gap reads from the words) and a toggle can't wrap.
    const r = await evaluate(`(() => {
      const host = document.querySelector('#topCards table.gradetable:not(.skeleton) tbody'), tr0 = host.querySelector('tr[data-iso]');
      const el = document.createElement('tr'); el.className = 'pcrow'; el.innerHTML = '<td colspan="' + tr0.children.length + '"></td>'; host.appendChild(el); const td = el.firstElementChild;
      const mc = (e) => { e.style.width = 'max-content'; const w = e.getBoundingClientRect().width; e.style.width = ''; return w; };
      let minLine = 1e9, minIso = null, maxBtn = 0, maxIso = null, n = 0;
      for (const iso of Object.keys(activities)) { if (!countryName(iso) || !activities[iso].summary) continue; n++;
        for (const inTrip of [false, true]) {
          td.innerHTML = postcardHTML(iso, { rowHasMonth: false, mapFact: null, photo: null, inTrip, secondary: false, settled: true });
          const l = mc(td.querySelector('.pcline')), bw = mc(td.querySelector('.pcbtns'));
          if (l < minLine) { minLine = l; minIso = iso; } if (bw > maxBtn) { maxBtn = bw; maxIso = iso + (inTrip ? ' on trip' : ''); } } }
      el.remove(); return { n, minLine: Math.round(minLine * 10) / 10, minIso, maxBtn: Math.round(maxBtn * 10) / 10, maxIso }; })()`);
    console.log('TRIPW ' + JSON.stringify({ tag, ...r }));
    ok(r && r.n > 150 && r.minLine > r.maxBtn, `${tag}: the shortest one line (${r && r.minIso}, ${r && r.minLine}px) is wider than the widest buttons row (${r && r.maxIso}, ${r && r.maxBtn}px) over ${r && r.n} countries (${r && Math.round((r.minLine - r.maxBtn) * 10) / 10}px to spare)`);
    return finish();
  }

  if (CASE === 'band') {
    // 960-1100px: where the words don't fit, they get exactly the room they had before round 24 (the same layout as
    // .pcbody flex: 1 with no margin on the globe, measured on the same card): no line wraps sooner, no fact is cut
    // sooner. Where they do fit, they keep their one line. The card opened at the first width, then the screen widened.
    const widths = (process.env.PC_WIDTHS || '960,970,980,990,1000,1010,1020,1030,1040,1050,1060,1070,1080,1090,1100').split(',').map(Number);
    const dpr = +process.env.PC_DPR || 1;
    for (const iso of (process.env.PC_ISOS || 'TH,IN,BA').split(',').filter(Boolean)) {
      await send('Emulation.setDeviceMetricsOverride', { width: widths[0], height: H, deviceScaleFactor: dpr, mobile: false }); await sleep(300);
      const sel = await rowSel('#topCards', iso);
      if (!ok(!!sel, `${tag}: ${iso}'s row`)) continue;
      await click(sel); await sleep(1500);
      const out = [];
      for (const w of widths) {
        await send('Emulation.setDeviceMetricsOverride', { width: w, height: H, deviceScaleFactor: dpr, mobile: false }); await sleep(250);
        const r = await evaluate(`(() => { const c = document.querySelector('tr.pcrow .postcard'); if (!c) return null; const b = c.querySelector('.pcbody'), l = c.querySelector('.pcline'), fl = c.querySelector('.pcfl');
          const lh = parseFloat(getComputedStyle(l).lineHeight), m = () => ({ body: Math.round(b.getBoundingClientRect().width * 10) / 10, lines: Math.round(l.getBoundingClientRect().height / lh), cut: fl.scrollWidth > fl.clientWidth + 1,
            gx: Math.round(c.querySelector('canvas.pcglobe').getBoundingClientRect().left - c.getBoundingClientRect().left),
            wgap: Math.round((c.querySelector('canvas.pcglobe').getBoundingClientRect().left - ${WIDEST}(c)) * 10) / 10 });
          const now = m(); b.style.flex = '1 1 0%'; const old = m(); b.style.flex = ''; return { w: innerWidth, now, old, pcw: c.closest('tr.pcrow').style.getPropertyValue('--pcw') }; })()`);
        out.push(r);
      }
      console.log('BAND ' + JSON.stringify({ tag, iso, dpr, out }));
      const bad = out.filter((r) => !r || r.now.lines !== r.old.lines || r.now.cut !== r.old.cut || r.now.body > r.old.body + 0.5);
      ok(!bad.length, `${tag}: ${iso}: 960-1100px, no line wraps or fact cuts sooner than with all the room (${out.map((r) => r && `${r.w}:${r.now.lines}/${r.old.lines}${r.now.cut ? 'c' : ''}${r.old.cut ? 'C' : ''} ${r.now.body}/${r.old.body}`).join(', ')})`);
      // Round 24c (decision B): the globe right after the words at every width, where the one line wraps too (pinned to
      // its widest line as wrapped there, taken again on each resize): its box BOX-BOX+1.5 after the widest line, or
      // CARD_GAP after facts cut short (all the room, as before).
      // At the room (the words just fit, or their widest line is within PAD of it): what that room leaves, CARD_GAP-BOX.
      const far = out.filter((r) => r && !(r.now.wgap >= (r.now.cut || r.now.body >= r.old.body - 0.5 ? CARD_GAP : BOX) - 0.5 && r.now.wgap <= BOX + 1.5));
      ok(!far.length, `${tag}: ${iso}: the globe's box ${BOX}-${BOX + 1.5}px after the widest line at every width, wrapped or not (${CARD_GAP}+ where that is all the room) (${out.map((r) => r && `${r.w}:${r.now.lines}L ${r.now.wgap}${r.now.body >= r.old.body - 0.5 ? 'r' : ''}`).join(', ')})`);
      await press('Escape');
      await evaluate(`(() => { const t = document.querySelector('tr[data-swapped]'); if (t) delete t.dataset.swapped; return 1; })()`); await sleep(300);
    }
    return finish();
  }

  if (CASE === 'frompick') {
    // The reader's own From pick with a card open (typed into the From box, picked with the keyboard): the facts say
    // "than Germany" now, so the width is taken again inside that pick: the globe moves only in the frame after it,
    // the facts are whole where there is room, what the width was taken for says the new From. PC_TO (default DE).
    const to = process.env.PC_TO || 'DE', name = await evaluate(`countryName('${to}')`);
    await evaluate(`(async () => { if (typeof ensureVisaMatrix === 'function') await ensureVisaMatrix(); return 1; })()`);
    // Top 20 (set up, not measured), so a country stays listed through the re-rank for the new From (a Top 5 row
    // can drop out, which closes its card).
    await evaluate(`(() => { const s = document.getElementById('pickCount'); s.value = '20'; s.dispatchEvent(new Event('change')); return 1; })()`); await sleep(800);
    for (const iso of (process.env.PC_ISOS || list.slice(0, 2).join(',')).split(',').filter(Boolean)) {
      const sel = await rowSel('#topCards', iso);
      if (!ok(!!sel, `${tag}: ${iso}'s row`)) continue;
      await watchOn();
      const t0 = await evaluate('Math.round(performance.now() * 10) / 10');
      await click(sel); await sleep(1500);
      const s0 = await evaluate(pcNow);
      await click(`span.combo:has(> #valueOrigin) input.combo-input`); await sleep(300);
      await send('Input.insertText', { text: name }); await sleep(300);
      await press('ArrowDown'); await press('Enter'); await sleep(1500);
      const s1 = await evaluate(pcNow);
      const w = await watchOff();
      const sh = await evaluate(`window.__shifts.filter((x) => x.t > ${t0} + 500)`);
      const segs = stretches(w, t0);
      console.log('FROMPICK ' + JSON.stringify({ tag, iso, to, s0, s1, frames: pcFrames(w, t0), inputs: pcInputs(w, t0) }));
      ok(s0 && s1 && s1.iso === s0.iso && s1.home === to && s1.key && s1.key.indexOf(to + '|') === 0, `${tag}: ${iso}: From ${s0 && s0.home} → ${s1 && s1.home}, the width taken for ${s1 && s1.key} (${s0 && s0.pcw} → ${s1 && s1.pcw})`);
      const short = s1 && s1.body < s1.need - 0.5;
      ok(s1 && (!s1.cut || short) && (short || (s1.gap >= CARD_GAP - 0.5 && (s1.gap >= BOX - 0.5 || s1.spare < 1))) && (s1.gap <= BOX + 3 || short),
         `${tag}: ${iso}: after the pick the facts ${s1 && s1.cut ? 'CUT' : 'whole'}, the globe's box ${s1 && s1.gap}px after the words: "${s1 && s1.facts}"`);
      ok(segs.every((x) => x.length <= 1), `${tag}: ${iso}: the globe moved only in the frame after the reader's input (${pcFrames(w, t0)}; inputs ${pcInputs(w, t0)})`);
      ok(!sh.length, `${tag}: ${iso}: no layout shift without input (${JSON.stringify(sh).slice(0, 300)})`);
      // Back to the US for the next one (set up, not measured).
      await evaluate(`(() => { closePostcard(false); const v = document.getElementById('valueOrigin'); v.value = 'US'; v.dispatchEvent(new Event('change')); return 1; })()`); await sleep(1200);
      await evaluate(`(() => { const t = document.querySelector('tr[data-swapped]'); if (t) delete t.dataset.swapped; return 1; })()`);
    }
    return finish();
  }

  if (CASE === 'xlate') {
    // Orchestrator's decision A (2026-12-01): a machine-translated page gets the layout before round 24 (--pcw 100%), so
    // nothing is cut and no line wraps sooner than there. Chrome's own translate imitated: html.translated-ltr + lang de,
    // each text node of the card wrapped in two <font>s holding the German. PC_XL=post (default): the card opens and paints
    // in English (its width taken), then the page is translated (the reader's act: the globe may move in that frame only),
    // then shown in the original again (back to the words' width, measured afresh). PC_XL=pre: translated before the card
    // opens (Chrome's "always translate"), its words translated after it paints: 100% from the first frame, one place.
    // Against the layout before round 24 on the same card (.pcbody flex: 1 1 0%): the one line's lines, the facts cut,
    // the button rows, the card's height and the globe's place. Any tree (main: its own layout; no --pcw).
    const XL = process.env.PC_XL || 'post';
    const DE = { EG: 'Pyramiden, Nilkreuzfahrten und Tauchen im Roten Meer.', TW: 'Nachtmärkte, Bergschluchten und heiße Quellen entlang einer einfachen Bahnrundreise.',
      PH: 'Inseln, Tauchen und Walhaie.', BA: 'Osmanische Brücken, Altstädte am Flussufer und die raue Landschaft der Dinarischen Alpen zu niedrigen Preisen.',
      SN: 'Dakars Musik und Märkte, Inselgeschichte und Surfen.', TH: 'Inselstrände und Tauchen im Süden, Tempel und Streetfood in Bangkok und im Norden.',
      IN: 'Festungen und Paläste, das Taj Mahal, der Himalaya, Strände in Goa und Tigersafaris.', VN: 'Halong-Bucht, Streetfood, Geschichte und Motorradrouten von Nord nach Süd.',
      MA: 'Medinas, die Sahara und das Atlasgebirge.', PT: 'Lissabon und Porto, Strände an der Algarve, Surfen und Portwein.' };
    await evaluate(`(() => { const de = ${JSON.stringify(DE)};
      const map = [[/cheaper than the US/, 'günstiger als in den USA'], [/pricier than the US/, 'teurer als in den USA'], [/On arrival/, 'Bei der Ankunft'], [/Visa-free/, 'Visumfrei'],
        [/eVisa/, 'E-Visum'], [/Visa req'd/, 'Visum erforderlich'], [/worth (\\d+)–(\\d+) days/, '$1–$2 Tage wert'], [/Full guide →/, 'Vollständiger Leitfaden →'], [/Add to trip/, 'Zur Reise hinzufügen'],
        [/On your trip/, 'Auf Ihrer Reise'], [/Oct/, 'Okt.'], [/Dec/, 'Dez.'], [/Mar/, 'März'], [/May/, 'Mai']];
      window.__xl = { done: [],
        page: (on) => { const h = document.documentElement; if (on) { h.classList.add('translated-ltr'); h.lang = 'de'; } else { h.classList.remove('translated-ltr'); h.lang = 'en'; } },
        words: (iso) => { const c = document.querySelector('tr.pcrow .postcard'), tw = document.createTreeWalker(c.querySelector('.pcbody'), NodeFilter.SHOW_TEXT), nodes = []; let n;
          while ((n = tw.nextNode())) nodes.push(n);
          for (const t of nodes) { if (!t.data.trim() || t.data.trim() === 'ⓘ' || t.data.trim() === '·') continue;
            let s = t.data; if (t.parentElement.closest('.pcline') && de[iso]) s = de[iso]; else for (const [re, to] of map) s = s.replace(re, to);
            if (s === t.data) continue;
            const f = document.createElement('font'), f2 = document.createElement('font'); f.style.verticalAlign = 'inherit'; f2.style.verticalAlign = 'inherit'; f2.textContent = s; f.appendChild(f2);
            t.replaceWith(f); window.__xl.done.push([f, t]); } },
        back: () => { for (const [f, t] of window.__xl.done) if (f.isConnected) f.replaceWith(t); window.__xl.done = []; } };
      return 1; })()`);
    const geo = `(() => { const c = document.querySelector('tr.pcrow .postcard'); if (!c) return null; const b = c.querySelector('.pcbody'), l = c.querySelector('.pcline'), fl = c.querySelector('.pcfl');
      const lh = parseFloat(getComputedStyle(l).lineHeight), R = (v) => Math.round(v * 10) / 10;
      const m = () => { const k = c.getBoundingClientRect(), g = c.querySelector('canvas.pcglobe').getBoundingClientRect();
        return { h: R(k.height), gx: R(g.left - k.left), gy: R(g.top - k.top), body: R(b.getBoundingClientRect().width), lines: Math.round(l.getBoundingClientRect().height / lh),
          cut: fl.scrollWidth > fl.clientWidth + 1, btnRows: new Set([...c.querySelectorAll('.pcbtns > *')].map((e) => Math.round(e.getBoundingClientRect().top))).size }; };
      const now = m(); b.style.flex = '1 1 0%'; const old = m(); b.style.flex = '';
      return { now, old, pcw: c.closest('tr.pcrow').style.getPropertyValue('--pcw'), hasPin: typeof pcPin === 'function', wgap: R(c.querySelector('canvas.pcglobe').getBoundingClientRect().left - ${WIDEST}(c)),
        line: l.textContent, facts: fl.textContent }; })()`;
    const same = (x) => x && ['lines', 'cut', 'btnRows', 'h', 'gx'].every((k) => x.now[k] === x.old[k]);
    // The places the globe took from a to b: each change noted (the watch notes changes only; one: it moved once, in
    // the frame after what happened at a), or with none, the place it already had at a.
    const segPos = (w, a, b) => { const ch = w.frames.filter((f) => f[0] >= a && f[0] < b), at = w.frames.filter((f) => f[0] < a).pop();
      return [...new Set((ch.length ? ch : at ? [at] : []).map((f) => f[1]).filter((p) => p !== 'none'))]; };
    const tNow = () => evaluate('Math.round(performance.now() * 10) / 10');
    for (const iso of (process.env.PC_ISOS || 'EG,PH,SN,MA,PT,TW,BA,IN').split(',').filter(Boolean)) {
      const sel = await rowSel('#topCards', iso);
      if (!ok(!!sel, `${tag}: ${iso}'s row`)) continue;
      await watchOn();
      if (XL === 'pre') await evaluate(`(() => { __xl.page(true); return 1; })()`);
      const t0 = await tNow();
      await click(sel);
      await waitFor(`(() => { const c = document.querySelector('tr.pcrow .postcard'); return !!(c && !c.querySelector('.pcpend')); })()`, 9000);
      await sleep(500);
      const before = await evaluate(geo);
      const tOn = await tNow();
      await evaluate(`(() => { ${XL === 'pre' ? '' : '__xl.page(true);'} __xl.words('${iso}'); return 1; })()`);
      await sleep(500);
      const after = await evaluate(geo);
      const tOff = await tNow();
      await evaluate(`(() => { __xl.back(); __xl.page(false); return 1; })()`);
      await sleep(500);
      const back = await evaluate(geo);
      const w = await watchOff();
      // Layout shifts while translated and back (informational: the reader's act is in the browser's own UI, not the page,
      // so a shift there counts; translating moves the whole page's words anyway, on main too).
      const sh = await evaluate(`(() => { const x = window.__shifts.filter((e) => e.t >= ${tOn} - 1); return { n: x.length, pc: +x.filter((e) => e.src.some((n) => /^PC:/.test(n))).reduce((a, e) => a + e.v, 0).toFixed(5), all: +x.reduce((a, e) => a + e.v, 0).toFixed(5) }; })()`);
      console.log('XLATE ' + JSON.stringify({ tag, iso, mode: XL, before, after, back, shifts: sh, frames: pcFrames(w, t0) }));
      const pin = after && after.hasPin;
      ok(after && same(after) && (!pin || after.pcw === '100%'),
         `${tag}: ${iso} translated (${XL}): the layout before round 24 (--pcw ${after && after.pcw}): ${after && after.now.lines} line(s) / ${after && after.old.lines}, cut ${after && after.now.cut} / ${after && after.old.cut}, button rows ${after && after.now.btnRows}, h ${after && after.now.h}, globe at ${after && after.now.gx} / ${after && after.old.gx}: "${after && after.line}" "${after && after.facts}"`);
      if (XL === 'pre') {
        ok(before && same(before) && (!pin || before.pcw === '100%'), `${tag}: ${iso}: opened on a translated page with all the room (--pcw ${before && before.pcw}, globe at ${before && before.now.gx} / ${before && before.old.gx})`);
        const p1 = segPos(w, t0, tOff);
        ok(p1.length === 1, `${tag}: ${iso}: the globe in one place from the first frame, through its words being translated (${p1.join(' | ')})`);
      } else {
        const p0 = segPos(w, t0, tOn), p1 = segPos(w, tOn, tOff);
        ok(p0.length === 1 && p1.length === 1, `${tag}: ${iso}: the globe moved only when the page was translated (${p0.join(' | ')} → ${p1.join(' | ')})`);
      }
      const p2 = segPos(w, tOff, 1e12);
      const atRoom = back && back.now.body >= back.old.body - 0.5;
      ok(back && p2.length === 1 && (!pin || /px$/.test(back.pcw)) && back.now.lines === back.old.lines && back.now.cut === back.old.cut
         && (!pin || back.now.cut || (back.wgap >= (atRoom ? CARD_GAP : BOX) - 0.5 && back.wgap <= BOX + 1.5)),
         `${tag}: ${iso}: shown in the original again: the words' width (--pcw ${back && back.pcw}), the globe's box ${back && back.wgap}px after the widest line, one place after (${p2.join(' | ')})`);
      await press('Escape');
      await evaluate(`(() => { __xl.page(false); const t = document.querySelector('tr[data-swapped]'); if (t) delete t.dataset.swapped; return 1; })()`);
      await sleep(300);
    }
    return finish();
  }

  if (CASE === 'wrapfix') {
    // Orchestrator's decision B (2026-12-01): every country's postcard, both fact sets, settled, drawn into the open card's
    // slot at each width (PC_WIDTHS, default 960,1024,1280; PC_DPR) and pinned (pcPin, forced), against the layout before
    // round 24 on the same card (.pcbody flex: 1 1 0%): the same line starts, facts cut, button rows and card height; and
    // the globe's box BOX-BOX+1.5 after the words' widest rendered line, wrapped or not (CARD_GAP or more after facts cut
    // short: all the room, as before). PC_OUT: every card's layout written there as JSON (main: its own), to compare trees.
    const widths = (process.env.PC_WIDTHS || '960,1024,1280').split(',').map(Number), dpr = +process.env.PC_DPR || 1;
    await click(`#topCards tr[data-iso="${list[1]}"] td.rank`); await sleep(2500);
    const dump = {};
    for (const wd of widths) {
      await send('Emulation.setDeviceMetricsOverride', { width: wd, height: H, deviceScaleFactor: dpr, mobile: false }); await sleep(500);
      const r = await evaluate(`(() => {
        const el = document.querySelector('tr.pcrow'); if (!el) return { err: 'no card' };
        const td = el.firstElementChild, rg = document.createRange(), R1 = (v) => Math.round(v * 10) / 10, hasPin = typeof pcPin === 'function';
        const starts = (l) => { const tw = document.createTreeWalker(l, NodeFilter.SHOW_TEXT); let n, wi = 0, lastTop = null; const s = [];
          while ((n = tw.nextNode())) { const re = /\\S+/g; let m; while ((m = re.exec(n.data))) { rg.setStart(n, m.index); rg.setEnd(n, m.index + 1); const rr = rg.getClientRects()[0]; if (rr && (lastTop === null || rr.top > lastTop + 4)) { s.push(wi); lastTop = rr.top; } wi++; } } return s.join('.'); };
        const geo = (c) => { const fl = c.querySelector('.pcfl'), g = c.querySelector('canvas.pcglobe').getBoundingClientRect(), k = c.getBoundingClientRect();
          return { st: starts(c.querySelector('.pcline')), cut: fl.scrollWidth > fl.clientWidth + 1, btnRows: new Set([...c.querySelectorAll('.pcbtns > *')].map((e) => Math.round(e.getBoundingClientRect().top))).size,
            h: R1(k.height), gx: R1(g.left - k.left), body: R1(c.querySelector('.pcbody').getBoundingClientRect().width), wgap: R1(g.left - ${WIDEST}(c)) }; };
        const out = { n: 0, wrapped: 0, pinnedWrapped: 0, cut: 0, diff: [], far: [], gapsWrapped: [], gapsFit: [], dump: {} };
        for (const kind of ['m', 'd']) for (const iso of Object.keys(activities).sort()) {
          td.innerHTML = postcardHTML(iso, { rowHasMonth: kind === 'd', mapFact: null, photo: null, inTrip: false, secondary: false, settled: true, hold: [] });
          if (hasPin) pcPin(el, true);
          out.n++;
          const c = td.querySelector('.postcard'), b = c.querySelector('.pcbody');
          const now = geo(c); b.style.flex = '1 1 0%'; const old = geo(c); b.style.flex = '';
          out.dump[kind + ':' + iso] = [now.st, now.cut, now.btnRows, now.h];
          const wrapped = old.st.indexOf('.') >= 0;
          if (now.cut) out.cut++;
          if (wrapped) { out.wrapped++; if (now.body < old.body - 0.5) out.pinnedWrapped++; }
          if (now.st !== old.st || now.cut !== old.cut || now.btnRows !== old.btnRows || Math.abs(now.h - old.h) > 0.2) out.diff.push([kind + ':' + iso, now.st, old.st, now.cut, old.cut, now.btnRows, old.btnRows, now.h, old.h]);
          // At the room (pinned no narrower than it: the words just fit, or their widest line is within PAD of it) the gap is
          // what that room leaves, CARD_GAP-BOX; pinned narrower, BOX (+ the rounding up).
          const atRoom = now.body >= old.body - 0.5;
          if (now.wgap < (now.cut || atRoom ? ${CARD_GAP} : ${BOX}) - 0.5 || now.wgap > ${BOX} + 1.5) out.far.push([kind + ':' + iso, now.wgap, wrapped ? 'wrapped' : 'fits', now.cut ? 'cut' : '', atRoom ? 'room' : 'pinned']);
          if (!now.cut) (wrapped ? out.gapsWrapped : out.gapsFit).push(now.wgap);
        }
        const q = (v) => { v = v.slice().sort((x, y) => x - y); return v.length ? [v[0], v[v.length >> 1], v[v.length - 1]] : null; };
        return { w: innerWidth, dpr: devicePixelRatio, hasPin, n: out.n, wrapped: out.wrapped, pinnedWrapped: out.pinnedWrapped, cut: out.cut, gapWrapped: q(out.gapsWrapped), gapFit: q(out.gapsFit),
          diffs: out.diff.length, ex: out.diff.slice(0, 4), far: out.far.length, farEx: out.far.slice(0, 6), dump: out.dump };
      })()`);
      if (!r || r.err || r.EXC) { ok(false, `${tag}: ${wd}: ${JSON.stringify(r).slice(0, 300)}`); continue; }
      dump[wd + '@' + dpr] = r.dump;
      console.log('WRAP ' + JSON.stringify({ ...r, dump: undefined }));
      ok(r.n > 300 && r.diffs === 0, `${tag}: ${wd}@${dpr}: ${r.n} cards: the same line starts, cuts, button rows and heights as the layout before round 24 (${r.diffs} differ ${JSON.stringify(r.ex).slice(0, 300)})`);
      if (r.hasPin) ok(r.far === 0, `${tag}: ${wd}@${dpr}: the globe's box ${BOX}-${BOX + 1.5}px after the widest line on every card pinned narrower than the room, ${CARD_GAP}-${BOX + 1.5}px at it (${r.wrapped} wrapped, ${r.pinnedWrapped} of them pinned narrower; gaps wrapped ${JSON.stringify(r.gapWrapped)}, fitting ${JSON.stringify(r.gapFit)}; ${r.cut} cut; ${r.far} far ${JSON.stringify(r.farEx)})`);
    }
    if (process.env.PC_OUT) fs.writeFileSync(process.env.PC_OUT, JSON.stringify(dump));
    return finish();
  }

  if (CASE === 'visalab') {
    // Round 24c (review-still-2's rvlab): each VISA_META label that can replace a waiting "🛂 …", its growth over "…" in
    // the open card's facts line, against the room a waiting ⓘ holds after it (.pcinfo.pcwait's computed margin-right,
    // 4.5em), in the font the page drew with and in each fallback of its stack (a cold first visit keeps system-ui under
    // font-display: optional; a family not installed measures as sans-serif). The widest is "Restricted" (~57px).
    const iso = (process.env.PC_ISOS || list[0]).split(',')[0];
    await click(`#topCards tr[data-iso="${iso}"] td.rank`); await sleep(1200);
    const r = await evaluate(`(() => { const c = document.querySelector('tr.pcrow .postcard'), fl = c.querySelector('.pcfl'), fx = c.querySelector('.pcfacts');
      const wi = document.createElement('span'); wi.className = 'muted pcinfo pcwait'; wi.textContent = 'ⓘ'; fx.appendChild(wi);
      const reserve = parseFloat(getComputedStyle(wi).marginRight); wi.remove();
      const sp = document.createElement('span'); sp.className = 'pcfact'; fl.appendChild(sp);
      const stack = getComputedStyle(fl).fontFamily, fams = [''].concat(stack.split(',').slice(1).map((f) => f.trim()));
      const out = {};
      for (const fam of fams) { sp.style.fontFamily = fam ? fam + ', sans-serif' : '';
        const Wd = (t) => { sp.textContent = t; return sp.getBoundingClientRect().width; }, base = Wd('🛂 …'), g = {};
        for (const m of Object.values(VISA_META)) g[m.label] = Math.round((Wd('🛂 ' + m.label) - base) * 10) / 10;
        out[fam || 'page'] = g; }
      sp.remove();
      return { reserve: Math.round(reserve * 10) / 10, stack, fontSize: getComputedStyle(fl).fontSize, out }; })()`);
    console.log('VISALAB ' + JSON.stringify({ tag, iso, ...r }));
    for (const [fam, g] of Object.entries((r && r.out) || {})) {
      const top = Object.entries(g).sort((a, b) => b[1] - a[1])[0];
      ok(top && Object.values(g).every((v) => v <= r.reserve), `${tag}: ${fam}: every visa label fits the ${r.reserve}px reserve (the widest "${top && top[0]}" grows ${top && top[1]}px over "…", ${top && Math.round((r.reserve - top[1]) * 10) / 10}px to spare)`);
    }
    return finish();
  }

  ok(false, `unknown case ${CASE}`);
  return finish();

  function finish() {
    const real = errs.filter((e) => !/favicon|BlockedByClient|ERR_BLOCKED_BY_CLIENT|net::ERR_FAILED.*\/api\/rates|Failed to load resource/.test(e));
    ok(!real.length, `${tag}: no console errors (${real.slice(0, 3).join(' | ')})`);
    ok(!st.refused.length, `${tag}: no production requests (${st.refused.slice(0, 2).join(' ')})`);
    if (st.slowed.length) console.log('SLOWED ' + st.slowed.length + ' ' + [...new Set(st.slowed)].slice(0, 4).join(' '));
    console.log(`RESULT ${results.filter(Boolean).length}/${results.length} ${tag}`);
  }
};
