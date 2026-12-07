// vglobe_perf.mjs — the vector globes' performance gates (B1, spec §5 G1-G10) in headless Chrome, which cdp.mjs runs
// with --disable-gpu (software raster: the pessimistic case recon D measured). Replaces the raster-only globe_perf.mjs.
//   VP_BASE=http://127.0.0.1:12500 VP_CASE=wander VP_BOX=684x480@2 VP_K=1 CDP_TIMEOUT=50 node cdp.mjs ./vglobe_perf.mjs
// One case at one box per command, a LOCAL server only (anything but 127.0.0.1/localhost is refused, and so is every
// request the page makes to any other host; Wikipedia/Wikimedia come from scripts/dev/wikicache.mjs).
// Env:
//   VP_BASE   the local server
//   VP_CASE   wander (G1) | zoomtween (G1, tweens) | zoom (G2) | rest (G3) | mem (G10) | lcp (G8) | requests (G8) | hit | tap |
//             flattap (B1-1c) | stay (G4, B1-2) | badge (G5, B1-3) | share (G6, B1-3) | trip (B1-3)
//   VP_BOX    WxH@dpr. The Wander List box: 684x480 (a 1280x900 desktop viewport) or 360x360 (a 390x844 phone: touch, a phone
//             UA); with VP_FS=1 it is the viewport itself (390x844@3, 1280x800@2) and ⛶ is opened first. lcp/requests: the
//             viewport's width picks 390 (phone) or 1280.
//   VP_K      the zoom k (1..8; default 1)          VP_CPU  CPU throttle for the timed part (default 4)
//   VP_DY     zoom: the burst's wheel deltaY (default -4, zooming in; +4 zooms out: run it from VP_K 1.8, where a
//             zoom-out's re-projections also rebuild the decoration)
//   VP_REF    lcp: the base tree's local server (the same page, the same seed), compared median to median
//   VP_PAGE   lcp/requests: landing | data | wander-map | wander-globe (default) | guide
//   VP_SEED   JSON localStorage set before every load (strings stored as they are); default: 40 Been including RU, US, BR
//             and AU, plus 3 Want (and wg_wlview=globe, except on the landing, data, wander-map and guide pages)
//   VP_N      lcp: cold loads per server; stay with VP_COLD: fresh pages (default 5)
//   VP_GUIDE  stay: the guide's key (any: EG, JP, ID, RU, CL, GB-ENG, SG, ...; default EG). stay's VP_BOX is the stays box: up to
//             400 wide a 390x844 phone (358x240), up to 480 a 768x1024 tablet (480x300), else a 1280x900 desktop (its right
//             column x 300); the box's own size is reported
//   VP_ISOS   badge: the countries drawn, in order (default JP,FR,BR,AU,MC,ZA; the first is the page's first badge). badge's
//             VP_BOX is the badge itself: 72x72 (a 390x844 phone's) or 104x104 (beside the words from 960px: a 1280x900
//             desktop), at the screen's dpr (globeBadge caps it at 2)
//   VP_BADGEX badge: global functions to time inside the page's first badge as well (comma list; inclusive ms: firstX; the
//             canvas's flush after it: firstFlush)
//   VP_COLD   stay: 1 = the reader's real first draw on VP_N fresh pages (B1-2 review 2; on file, no gate), not the warm redraws;
//             VP_COLDX: global functions to time inside it as well (comma list; medians, inclusive: x; x.flush: the two
//             canvases' flush after the paint)
//   VP_SHAREX share: global functions to time inside the page's first share as well (comma list; inclusive ms: firstX)
//   trip:     VP_ISOS the trip (default IS,NO,FI,CA,US,JP,NZ,FJ: over the pole and across the Pacific, Canada and the US among
//             them; TH,VN,KH a short one); VP_BOX the route's box: 360x260 (a 390x844 phone), 480x300 (768x1024), else
//             280x280 (1280x900), at the screen's dpr (tgPaint caps it at 3)
// Cases (each prints one JSON line, then a PASS/FAIL line against its gate):
//   wander    G1: 30 moving frames (wlgPaint(true), both axes turned 1.2° and 0.4° a frame, one frame per animation
//             frame) at k, each timed with a 1 px getImageData that flushes the canvas's deferred drawing; the level
//             each drew: {box, k, fs, dpr, levels, med, p90}; gate p90 <= 33 ms. Also on file, no gate: the
//             animation-frame intervals (raf: {med, p90}), which hold the compositor's work too (the light's multiply)
//   zoomtween G1 for tweens (B1-1 pass 2, the browser review's case): ＋ ＋ － － (the buttons, 1.1 s apart) from k VP_K
//             at VP_CPU with 'mid' in and the pacing fresh, every moving frame flushed: {moving, levels, med, p90, max,
//             midMax, ad}; gate p90 <= 33 ms and no 'mid' frame over 33 ms (a slow device is never taken for a fast one:
//             its zoom-out frames stay 'lo'). lockLo is on file, no gate: 4x 'lo' tween frames past 25 ms latch it, as
//             vgPace means them to. Then (B1-1b) ⌘-wheel notches (CDP ctrl+wheel, deltaY -100, until k 8) and, the pacing
//             kept, 30 moving frames there as in wander: {then8: {k, levels, p90}}; gate: every one 'mid' (a lock the tweens
//             learned is not k 8's) and p90 <= 33 ms
//   zoom      G2: a 2 s ⌘-wheel burst (CDP ctrl+wheel, 16 ms apart, deltaY VP_DY, -4: x1.02 an event, so k is still under
//             8 when it ends; +4: /1.02, down to k 1) at the box's centre once the page has wlgWheel (B1 Task 6); before that, the same burst
//             driven through wlgGestureFrame (k x1.05 a frame, the wheel path's own calls). Each frame that changed k
//             (wlgZoomBy's main-thread JS): rescale frames (no projection) and re-projection frames (wlgPaint,
//             flushed), each re-projection with the gesture's work ahead (wlgZoomAhead, wlgLowWarm: tasks of their own,
//             canvases flushed) that starts after it and before the next animation frame (B1-1b, the browser review: the
//             frame, not just the function): {p90Rescale, maxReproject, maxFrame, maxAhead, nReproject, n, how}; gates
//             p90Rescale <= 2, maxFrame <= 33, at most one re-projection per 200 ms
//   rest      G3: the sharp frame at rest (wlgPaint(false), flushed) 5 times at 4x: {med, max}; then at 1x one rest
//             frame in its own task under a longtask observer: {longest}; gates max <= 100 ms, longest <= 50 ms
//   mem       G10: canvasPx of the Wander List's canvases (halo, map(s), the light: the shared shade, limb/gloss/rim) at rest at k after a moving frame
//             (and after the next frame: a zoomed-in rest frame's low canvas), over box x dpr^2: {ratio, canvases}; gate <= 3
//   lcp       G8: LCP of VP_N cold loads of VP_PAGE here and at VP_REF: {tip, ref}; gate tip median <= ref median + 50 ms
//   requests  G8: every /vendor/, /geo/ and /vg.js (B1-2 Task 9a) request of a cold VP_PAGE load against loadEventEnd:
//             {reqs, loadEnd}; gate: none on the landing, data and wander-map pages; on wander-globe the first starts
//             after loadEventEnd, and /vg.js is asked for beside /vendor/d3geo.js (once each); on the guide (Japan: its
//             stays map, B1-2 Task 11) every one starts after loadEventEnd (on a phone, none until the box is near)
//   hit       B1-1c: wlgHit (a tap's hit test) at a 10 x 10 grid over the box, Europe in the middle, at k; the page's first
//             call timed on its own, 300 ms after the frame: {cold, med, p90, max}; gate max <= 2 ms at VP_CPU (cold on file:
//             it holds V8 compiling the functions on their first use, 1.4-2.2 ms at 4x)
//   tap       B1-1c: tap -> painted: 10 real presses on Germany (CDP touch on a phone box, else the mouse), 700 ms apart, each a
//             toggle: from the press's pointerup timeStamp to the second animation frame after toggleMapMark (the frame
//             showing it), sync = to the end of renderVisited: {med, p90, syncMed}; gate median <= 100 ms (VP_REFMS: and
//             <= that + 20, the flat map's median)
//   flattap   B1-1c: the same presses on the flat map's Germany (Map view; VP_FS: the flat map's own ⛶): the reference
//   share     G6 (B1-3 Task 17): the Wander List's story image's globes in Globe view (the seed's 40 Been and 3 Want: two
//             globes): wlgShareGlobes onto a 4320x7680 card (downloadVisitedImage's: scaled to story units by SHARE_SCALE,
//             its background filled first) with 'mid' in (asked for and awaited at 1x, as 📸 does), at VP_CPU, timed from the
//             call to the card flushed (a 1 px getImageData); toBlob not included. The page's first share (the light sized for
//             the card, the decoration at 4x, V8's first runs of the 4x drawing), then 2 more, 400 ms apart, each on a fresh
//             card: {first, all, max, n, lv}; gate every one <= 800 ms
//   trip      B1-3 review 1: 24 moving paints (tgPaint(true), the centre turned 2.5° and tilted 0.8° a paint, one per
//             animation frame) at VP_CPU, each timed to every canvas of the box flushed (a 1 px getImageData), then the
//             sharp one at rest: {isos, box, dpr, med, p90, max, rest}; gate p90 <= 33 ms (B1-3 review 2: the spec gives the
//             Trip route's globe no frame budget, so the Wander List's G1 figure is held for it: the 8-country default at
//             360x260@3 and 280x280@2)
import { readFileSync } from 'fs';
import { enableWikiCache } from './wikicache.mjs';

const BASE = process.env.VP_BASE || 'http://127.0.0.1:12500';
const KASE = process.env.VP_CASE || 'wander';
const CPU = +process.env.VP_CPU || 4;
const K = Math.max(1, Math.min(8, +process.env.VP_K || 1));
const FS = process.env.VP_FS === '1';
const PAGE = process.env.VP_PAGE || 'wander-globe';
const N = Math.max(1, +process.env.VP_N || 5);
const COLD = process.env.VP_COLD === '1';
const DY = +process.env.VP_DY || -4;
const m = /^(\d+)x(\d+)@(\d+(?:\.\d+)?)$/.exec(process.env.VP_BOX || '684x480@2');
const BEEN = ['RU', 'US', 'BR', 'AU', 'CA', 'CN', 'IN', 'AR', 'MX', 'FR', 'DE', 'IT', 'ES', 'PT', 'GB-ENG', 'JP', 'TH', 'VN', 'ID', 'ZA',
  'EG', 'MA', 'KE', 'PE', 'CL', 'CO', 'NZ', 'NO', 'SE', 'FI', 'PL', 'GR', 'TR', 'IS', 'IE', 'NL', 'CH', 'AT', 'CZ', 'HU'];
const WANT = ['NA', 'MN', 'PH'];

export default async ({ send, on, evaluate, nav, sleep, errs }) => {
  const local = (u) => { const h = new URL(u).hostname; return h === '127.0.0.1' || h === 'localhost'; };
  if (!local(BASE) || (process.env.VP_REF && !local(process.env.VP_REF))) { console.log('VP_BASE / VP_REF must be local servers'); return; }
  if (!m) { console.log('VP_BOX must be WxH@dpr'); return; }
  const bw = +m[1], bh = +m[2], dpr = +m[3];
  // the viewport: the box's own (full screen), else the one whose Wander List box is that size
  const BADGE = KASE === 'badge', TRIP = KASE === 'trip';
  // trip: the route's box is 260 high on a phone, 300 on a tablet, 280 beside the list from 901px
  const phone = FS ? bw <= 560 : BADGE ? bw < 100 : TRIP ? bh <= 260 : bw <= 400;
  const STAY = KASE === 'stay', tablet = TRIP ? bh === 300 : STAY && !phone && bw <= 480;
  const vw = FS ? bw : phone ? 390 : tablet ? 768 : 1280, vh = FS ? bh : phone ? 844 : tablet ? 1024 : 900;
  if (['lcp', 'requests'].includes(KASE) && !FS && !phone && bw !== 684) console.log('(lcp/requests: viewport ' + vw + 'x' + vh + ')');

  // Only local servers answer; Wikipedia/Wikimedia from the disk cache; everything else refused.
  let wiki = null;
  await enableWikiCache((mm, p) => (mm === 'Fetch.enable' ? Promise.resolve() : send(mm, p)), (fn) => { wiki = fn; });
  const refused = new Set();
  let hold = null;   // stay, VP_COLD: takes the guide file's request, held
  on(async (d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const id = d.params.requestId, u = new URL(d.params.request.url);
    if (hold && u.pathname === '/geo/g/' + (process.env.VP_GUIDE || 'EG') + '.json') return hold(id);
    if (/wikipedia\.org$|wikimedia\.org$/.test(u.hostname)) return wiki(d);
    if (u.hostname !== '127.0.0.1' && u.hostname !== 'localhost') { refused.add(u.hostname); return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' }); }
    return send('Fetch.continueRequest', { requestId: id });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  await send('Emulation.setDeviceMetricsOverride', { width: vw, height: vh, deviceScaleFactor: dpr, mobile: phone });
  await send('Emulation.setTouchEmulationEnabled', { enabled: phone });
  if (phone) await send('Emulation.setUserAgentOverride', { userAgent: 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Mobile Safari/537.36' });
  // no idle spin under the timer (zoomtween: the tweens need motion; its setup stops the spin itself)
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: KASE === 'zoomtween' ? 'no-preference' : 'reduce' }] });
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });

  const onPage = KASE === 'lcp' || KASE === 'requests';
  const globePage = !BADGE && !TRIP && (!onPage || PAGE === 'wander-globe');
  const TRIPS = (process.env.VP_ISOS || 'IS,NO,FI,CA,US,JP,NZ,FJ').split(',').filter(Boolean);
  const GUIDE = process.env.VP_GUIDE || 'EG';
  // any guide: its slug from public/slugs.json
  const SLUG = Object.fromEntries(Object.entries(JSON.parse(readFileSync(new URL('../../public/slugs.json', import.meta.url), 'utf8'))).map(([s, iso]) => [iso, s]));
  const PATH = BADGE ? '/' : TRIP ? '/?tab=trip' : STAY ? '/guide/' + (SLUG[GUIDE] || 'egypt')
    : onPage ? ({ landing: '/', data: '/?tab=data', 'wander-map': '/?tab=visited', 'wander-globe': '/?tab=visited', guide: '/guide/japan' }[PAGE] || '/?tab=visited') : '/?tab=visited';
  const seed = process.env.VP_SEED ? JSON.parse(process.env.VP_SEED) : BADGE ? {}
    : TRIP ? { fx_origin: 'US', fx_homecur: 'USD', fx_homecur_manual: '0', fx_trip: JSON.stringify(TRIPS), fx_tripmonth: '0' }
    : Object.assign({ fx_visited: BEEN, fx_wishlist: WANT }, globePage ? { wg_wlview: 'globe' } : {});
  const seedJs = Object.entries(seed).map(([k, v]) => `localStorage.setItem(${JSON.stringify(k)}, ${JSON.stringify(typeof v === 'string' ? v : JSON.stringify(v))});`).join(' ');
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.clear(); ${seedJs} } catch (e) {}` });
  const pageUrl = (b) => b + PATH + (PATH.includes('?') ? '&' : '?') + 'cb=' + Date.now();
  const out = (o) => console.log(JSON.stringify(o));
  const gate = (c, msg) => console.log((c ? '  PASS  ' : '  FAIL  ') + msg);
  const p = (a, q) => { const b = a.slice().sort((x, y) => x - y); return b.length ? b[Math.min(b.length - 1, Math.ceil(q * b.length) - 1)] : null; };
  const r1 = (v) => (v == null ? null : +v.toFixed(1));

  if (KASE === 'lcp') {
    const one = async (b) => {
      await send('Page.addScriptToEvaluateOnNewDocument', { source: `window.__lcp = 0; new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true });` });
      const a = [];
      for (let i = 0; i < N; i++) { await nav(pageUrl(b), 1200); a.push(await evaluate(`(function(){ return window.__lcp; })()`)); }
      return a.filter((x) => typeof x === 'number');
    };
    const tip = await one(BASE), ref = process.env.VP_REF ? await one(process.env.VP_REF) : [];
    const med = (a) => p(a, 0.5);
    out({ case: 'lcp', page: PAGE, vw, tip: tip.map(r1), ref: ref.map(r1), tipMed: r1(med(tip)), refMed: r1(med(ref)) });
    gate(tip.length === N && (!ref.length || med(tip) <= med(ref) + 50), `G8 lcp: ${PAGE} at ${vw}: tip median ${r1(med(tip))} ms vs base ${r1(med(ref))} (+50 allowed)`);
    if (refused.size) console.log('refused: ' + [...refused].join(' '));
    return;
  }
  if (KASE === 'requests') {
    await nav(pageUrl(BASE), 4500);
    const r = await evaluate(`(function(){ const n = performance.getEntriesByType('navigation')[0];
      return { loadEnd: n ? +n.loadEventEnd.toFixed(1) : null, reqs: performance.getEntriesByType('resource').filter((e) => /^\\/(vendor|geo)\\/|^\\/vg\\.js$/.test(new URL(e.name).pathname))
        .map((e) => ({ path: new URL(e.name).pathname, start: +e.startTime.toFixed(1) })) }; })()`);
    out({ case: 'requests', page: PAGE, vw, ...r });
    const reqs = (r && r.reqs) || [];
    const one = (q) => reqs.filter((x) => x.path === q).length === 1;
    if (globePage) gate(reqs.length >= 2 && reqs.every((x) => x.start >= r.loadEnd) && one('/vg.js') && one('/vendor/d3geo.js'),
      `G8 requests: ${PAGE}: ${reqs.length} globe requests (${reqs.map((x) => x.path).join(' ')}), /vg.js beside /vendor/d3geo.js, the first at ${reqs.length ? Math.min(...reqs.map((x) => x.start)) : '-'} ms, loadEventEnd ${r && r.loadEnd} ms`);
    else if (PAGE === 'guide') gate(reqs.every((x) => x.start >= r.loadEnd) && (!phone || reqs.length === 0 || reqs.length >= 3),
      `G8 requests: guide: ${reqs.length} map requests (${reqs.map((x) => x.path).join(' ')}), every one after loadEventEnd ${r && r.loadEnd} ms (the first at ${reqs.length ? Math.min(...reqs.map((x) => x.start)) : '-'} ms)`);
    else gate(reqs.length === 0, `G8 requests: ${PAGE}: no /vendor/, /geo/ or /vg.js request (${reqs.length})`);
    if (refused.size) console.log('refused: ' + [...refused].join(' '));
    return;
  }
  if (STAY && COLD) {
    // G4 cold (B1-2 review 2): the reader's first draw, VP_N fresh pages (no HTTP cache, no service worker): the page
    // loads at 1x and its box is brought near; the guide file's request (asked for once d3 and vg.js are in) is held
    // while Response.json, vgBuildTopo and stayGlobePaint are wrapped and the CPU goes to VP_CPU, then let go. Timed:
    // parse (the file's r.json()), layer (vgBuildTopo) and paint (the stayGlobePaint that draws its base, both canvases
    // flushed after it), each in the page's own order with nothing compiled or cached by an earlier draw of this
    // page (the light and the corner globe are built at mount, each in a task of its own: shadeInPaint and
    // badgeInPaint count any built inside the paint);
    // wall = the file's r.json() to the flushed overlay, any other task between included. On file, no gate (the plan's
    // G4 is the warm case below; Appendix B 25): its line says whether parse + layer + paint stayed under 60 on every
    // load. A guide with no bookings has no box: nothing to time. Run it under cdp.mjs itself: a
    // driver that lets every local request through at once (the b1 harness's cdpg.mjs) takes the hold away.
    await send('Network.setBypassServiceWorker', { bypass: true });
    const runs = [];
    for (let i = 0; i < N; i++) {
      let held; const got = new Promise((res) => { held = res; });
      hold = (id) => { hold = null; held(id); };
      await send('Emulation.setCPUThrottlingRate', { rate: 1 });
      await nav(pageUrl(BASE), 1500);
      let id = null; const t0 = Date.now();
      while (!id && Date.now() - t0 < 20000) {
        const st = await evaluate(`(function(){ try { if (guideNoBookings(${JSON.stringify(GUIDE)}) === true) return 'dnt'; } catch (e) {}
          const b = document.querySelector('#guideStay .stayglobe'); if (!b) return 'none';
          const r = b.getBoundingClientRect(); if (r.top > innerHeight + 700 || r.bottom < -700) scrollTo(0, Math.max(0, r.top + scrollY - 120));
          return 'wait'; })()`);
        if (st === 'dnt') { hold = null; console.log(GUIDE + ': no bookings, no stays box: no first draw to time'); return; }
        id = await Promise.race([got, sleep(200).then(() => null)]);
      }
      if (!id) { hold = null; console.log('load ' + i + ': the guide file was never asked for'); return; }
      await evaluate(`(function(){ const K = ${JSON.stringify('g:' + GUIDE)}, c = window.__cold = {};
        const pj = Response.prototype.json;
        Response.prototype.json = function () { if (c.j0 || this.url.indexOf('/geo/g/') < 0) return pj.call(this);
          c.j0 = performance.now(); return pj.call(this).then((v) => { c.j1 = performance.now(); return v; }); };
        const bt = window.vgBuildTopo;
        window.vgBuildTopo = function (t, name) { if (name !== K || c.b1) return bt.apply(this, arguments);
          c.b0 = performance.now(); const l = bt.apply(this, arguments); c.b1 = performance.now(); return l; };
        const sp = window.stayGlobePaint;
        window.stayGlobePaint = function () { if (c.p1) return sp.apply(this, arguments);
          const k0 = _sg.baseKey, n0 = vgShadeBuilds, g0 = _gBadges.size, t = performance.now(), r = sp.apply(this, arguments);
          if (_sg.baseKey !== k0 && _sg.layer && _sg.layer.name === K) {
            const tf = performance.now(); _sg.base.getContext('2d').getImageData(0, 0, 1, 1); _sg.ov.getContext('2d').getImageData(0, 0, 1, 1);
            c.p0 = t; c.p1 = performance.now(); c.x.flush = c.p1 - tf; c.shadeInPaint = vgShadeBuilds - n0; c.badgeInPaint = _gBadges.size - g0;
            c.box = [_sg.box.clientWidth, _sg.box.clientHeight]; c.dpr = Math.min(devicePixelRatio || 1, VG_DPR_MAX); c.pins = _sg.pins.length; }
          return r; };
        c.x = {}; for (const f of ${JSON.stringify((process.env.VP_COLDX || '').split(',').filter(Boolean))}) { const o = window[f]; if (typeof o !== 'function') continue;
          window[f] = function () { if (c.p1) return o.apply(this, arguments); const t = performance.now(); try { return o.apply(this, arguments); } finally { c.x[f] = (c.x[f] || 0) + performance.now() - t; } }; }
        return 1; })()`);
      await send('Emulation.setCPUThrottlingRate', { rate: CPU });
      await send('Fetch.continueRequest', { requestId: id });
      let c = null;
      for (let k = 0; k < 150 && !(c && c.p1); k++) { await sleep(100); c = await evaluate(`(function(){ return window.__cold || null; })()`); }
      await send('Emulation.setCPUThrottlingRate', { rate: 1 });
      if (!c || !c.p1 || !c.j1 || !c.b1) { console.log('load ' + i + ': no first draw timed ' + JSON.stringify(c)); return; }
      runs.push(c);
    }
    hold = null;
    const parts = runs.map((c) => [c.j1 - c.j0, c.b1 - c.b0, c.p1 - c.p0]), sum = parts.map((x) => x[0] + x[1] + x[2]);
    const res = { case: 'stay', cold: true, guide: GUIDE, vw, box: runs[0].box.join('x'), want: bw + 'x' + bh, dpr: runs[0].dpr, pins: runs[0].pins, cpu: CPU,
      all: sum.map(r1), med: r1(p(sum, 0.5)), max: r1(Math.max(...sum)),
      split: { parse: r1(p(parts.map((x) => x[0]), 0.5)), layer: r1(p(parts.map((x) => x[1]), 0.5)), paint: r1(p(parts.map((x) => x[2]), 0.5)) },
      wall: runs.map((c) => r1(c.p1 - c.j0)), shadeInPaint: runs.map((c) => c.shadeInPaint), badgeInPaint: runs.map((c) => c.badgeInPaint),
      x: Object.fromEntries(Object.keys(runs[0].x).map((f) => [f, r1(p(runs.map((c) => c.x[f] || 0), 0.5))])) };
    out(res);
    console.log((runs.length === N && res.max <= 60 ? '  under ' : '  OVER  ') + `G4 cold, on file (no gate): ${GUIDE} ${res.box}@${res.dpr}: parse + layer + base + pins max ${res.max} ms (median ${res.med}) over ${N} fresh pages at ${CPU}x (60)`);
    if (refused.size) console.log('refused: ' + [...refused].join(' '));
    if (errs.length) console.log('(console errors: see below)');
    return;
  }
  if (STAY) {
    // G4 (B1-2): Where to stay's first draw = its file's JSON.parse + vgBuildTopo + the base (vgComposite) + the
    // overlay, through stayGlobePaint with a new layer object (nothing of the last one reused), both canvases flushed;
    // 5 times, at VP_CPU (split: the medians of parse, vgBuildTopo and the paint), after one more such draw at VP_CPU that is
    // timed but not gated (tierup, on file; B1-2 gate 1, as B1-1c's hit test records its cold call): the first throttled draw
    // carried V8's tier-up of the drawing code (Maglev/TurboFan jobs and their installs in a trace), 8-30 ms over the next
    // four on every guide (EG +8, ID +8 to +25, RU +12 to +33), and none when the page had been busy a little longer before.
    // The reader's own first draw is VP_COLD's. Then a chip tap's redraw = the overlay alone (stayGlobePaint, the base kept), the chosen
    // spot stepped each time, flushed; 12 times. {first, med, max, tap: {med, max}}; gates max <= 60 and tap max <= 8.
    // A guide with no bookings (do not travel: Russia for a US reader) has no stays box: its file and spots are timed in
    // Egypt's box instead (host EG), the same code on the same size, once its own mount's work is done (its pre-builds and
    // its first draw, untimed), as for a guide with a box.
    const drawnFrom = async (key, dntKey) => { let st = null;
      for (let i = 0; i < 75 && !st; i++) {
        st = await evaluate(`(function(){ try { if (${JSON.stringify(dntKey || '')} && guideNoBookings(${JSON.stringify(dntKey || '')}) === true) return 'dnt'; } catch (e) {}
          const b = document.querySelector('#guideStay .stayglobe'); if (!b) return null;
          if (b.dataset.drawn !== 'globe') { const r = b.getBoundingClientRect(); if (r.top > innerHeight + 700 || r.bottom < -700) scrollTo(0, Math.max(0, r.top + scrollY - 120)); }
          return b.dataset.drawn === 'globe' && !!_sg.layer && _sg.layer.name === ${JSON.stringify('g:' + key)} ? 'drawn' : null; })()`);
        if (!st) await sleep(200);
      }
      return st; };
    await nav(pageUrl(BASE), 1500);
    let host = GUIDE, st = await drawnFrom(GUIDE, GUIDE);
    if (st === 'dnt') { host = 'EG'; await nav(BASE + '/guide/egypt?cb=' + Date.now(), 1500); st = await drawnFrom('EG'); }
    if (st !== 'drawn') { console.log('the stays map never drew from ' + host + "'s file"); return; }
    await sleep(400);
    const prep = await evaluate(`(async function(){ window.__stTxt = await fetch('/geo/g/${GUIDE}.json?v=' + GEO_DATA_V).then((r) => r.text());
      if (${JSON.stringify(host)} !== ${JSON.stringify(GUIDE)}) { const s = _stayCoords[${JSON.stringify(GUIDE)}]; _sg.iso = ${JSON.stringify(GUIDE)}; _sg.idx = 0;
        _sg.spots = (Array.isArray(s) ? s : s ? [{ n: s.near, ll: s.ll }] : []).filter((x) => x && x.ll && x.n);
        // what a mount of this guide does before a guide with a box is timed (B1-2 gate 1): stayGlobeMount's own
        // tasks (the light at the box's size, the host's, the same; the guide's corner globe) and its first draw.
        // Without them Russia's timed first draw was the page's first of Russia: its corner globe, its labels'
        // shaping and glyphs, 20-30 ms at 4x that no other guide's timed draws hold (their mount drew them first).
        const bx = _sg.box; vgShade(wlgShadePx(bx.clientWidth, bx.clientHeight, Math.min(window.devicePixelRatio || 1, VG_DPR_MAX)));
        globeBadge(GUIDE_PARENT[${JSON.stringify(GUIDE)}] || ${JSON.stringify(GUIDE)}, stayPhone() ? 64 : 76);
        _sg.layer = vgBuildTopo(JSON.parse(window.__stTxt), ${JSON.stringify('g:' + GUIDE)}); _sg.baseKey = ''; _sg.viewKey = ''; stayGlobePaint(true);
        _sg.base.getContext('2d').getImageData(0, 0, 1, 1); _sg.ov.getContext('2d').getImageData(0, 0, 1, 1); }
      const b = _sg.box; return { box: [b.clientWidth, b.clientHeight], dpr: Math.min(devicePixelRatio || 1, VG_DPR_MAX), kb: Math.round(window.__stTxt.length / 1024), spots: _sg.spots.length }; })()`);
    if (host !== GUIDE) await sleep(400);   // as after a guide's own mount drew it
    await send('Emulation.setCPUThrottlingRate', { rate: CPU });
    const r = await evaluate(`(async function(){ const first = [], tap = [], flush = () => { _sg.base.getContext('2d').getImageData(0, 0, 1, 1); _sg.ov.getContext('2d').getImageData(0, 0, 1, 1); };
      const split = []; let tierup = 0;
      for (let i = -1; i < 5; i++) {
        await new Promise((res) => setTimeout(res, 60));
        const t = performance.now(), j = JSON.parse(window.__stTxt), t1 = performance.now();
        _sg.layer = vgBuildTopo(j, ${JSON.stringify('g:' + GUIDE)}); const t2 = performance.now(); _sg.baseKey = ''; _sg.viewKey = '';
        stayGlobePaint(true); flush(); const t3 = performance.now();
        if (i < 0) { tierup = t3 - t; continue; }
        first.push(t3 - t); split.push([t1 - t, t2 - t1, t3 - t2]);
      }
      const n = _sg.spots.length, i0 = _sg.idx;
      for (let i = 0; i < 12; i++) {
        await new Promise((res) => requestAnimationFrame(res));
        const t = performance.now(); _sg.idx = (i0 + i + 1) % n; stayGlobePaint(); _sg.ov.getContext('2d').getImageData(0, 0, 1, 1); tap.push(performance.now() - t);
      }
      _sg.idx = i0; stayGlobePaint();
      return { first, tierup, tap, split, base: _sg.baseKey.split('|').slice(0, 5).join('|'), pins: _sg.pins.length }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    if (!r || r.EXC) { console.log('run failed ' + JSON.stringify(r)); return; }
    const res = { case: 'stay', guide: GUIDE, host, vw, box: prep.box.join('x'), want: bw + 'x' + bh, dpr: prep.dpr, kb: prep.kb, spots: prep.spots, pins: r.pins, cpu: CPU,
      first: r1(r.first[0]), med: r1(p(r.first, 0.5)), max: r1(Math.max(...r.first)), all: r.first.map(r1), tierup: r1(r.tierup),
      split: { parse: r1(p(r.split.map((x) => x[0]), 0.5)), layer: r1(p(r.split.map((x) => x[1]), 0.5)), paint: r1(p(r.split.map((x) => x[2]), 0.5)) },
      tap: { med: r1(p(r.tap, 0.5)), p90: r1(p(r.tap, 0.9)), max: r1(Math.max(...r.tap)) }, base: r.base };
    out(res);
    gate(r.first.length === 5 && res.max <= 60, `G4 stay first draw: ${GUIDE}${host !== GUIDE ? ' (in ' + host + "'s box: no bookings)" : ''} ${res.box}@${res.dpr} (${res.kb} KB file): parse + layer + base + pins max ${res.max} ms (median ${res.med}) at ${CPU}x (<= 60; the throttled tier-up draw before them, on file: ${res.tierup})`);
    gate(r.tap.length === 12 && res.tap.max <= 8, `G4 stay tap redraw: ${GUIDE} ${res.box}@${res.dpr}: the pins alone max ${res.tap.max} ms (median ${res.tap.med}) at ${CPU}x (<= 8)`);
    if (refused.size) console.log('refused: ' + [...refused].join(' '));
    if (errs.length) console.log('(console errors: see below)');
    return;
  }

  if (BADGE) {
    // G5 (B1-3 Task 15): the postcard's globe badge, vector from 'lo'. A cold Top Picks landing (no marks, no trip:
    // nothing on the page has drawn a globe); 'lo' asked for at 1x and awaited, as the first postcard's open does (d3,
    // vg.js, vgBuildLo: the layer, not the badge); then at VP_CPU each badge of VP_ISOS (none drawn before on this page)
    // timed from the call to its canvas flushed (a 1 px getImageData), 60 ms apart. The first is the page's first badge:
    // the light (a 128 px one, vgGlobe), the decoration, the layer's first projection tables (vgFastOf) and V8's first
    // runs of the drawing code all in it. {first, rest, max}; gate first <= 20 ms (and every one).
    await nav(pageUrl(BASE), 1500);
    const isos = (process.env.VP_ISOS || 'JP,FR,BR,AU,MC,ZA').split(',').filter(Boolean), size = bw;
    const pre = await evaluate(`(async function(){ for (let i = 0; i < 100 && !(document.readyState === 'complete' && typeof globeBadge === 'function'); i++) await new Promise((r) => setTimeout(r, 100));
      if (typeof globeBadge !== 'function') return { EXC: 'no globeBadge' };
      const asked = !!vgLayerNow('lo'), t = performance.now(); await vgLayer('lo'); const lo = performance.now() - t;
      return { asked, lo: Math.round(lo), badges: _gBadges.size, shade: _vgShadeCv ? _vgShadeCv.width : 0, dpr: Math.min(devicePixelRatio || 1, 2) }; })()`);
    if (!pre || pre.EXC) { console.log('setup failed ' + JSON.stringify(pre)); return; }
    await sleep(400);
    await send('Emulation.setCPUThrottlingRate', { rate: CPU });
    const r = await evaluate(`(async function(){ const ms = [], x = {}, X = ${JSON.stringify((process.env.VP_BADGEX || '').split(',').filter(Boolean))};
      let on = true, flush = 0;
      for (const f of X) { const o = window[f]; if (typeof o !== 'function') continue;
        window[f] = function () { if (!on) return o.apply(this, arguments); const t = performance.now(); try { return o.apply(this, arguments); } finally { x[f] = (x[f] || 0) + performance.now() - t; } }; }
      for (const iso of ${JSON.stringify(isos)}) { await new Promise((res) => setTimeout(res, 60));
        const t = performance.now(), c = globeBadge(iso, ${size}), tf = performance.now(); c.getContext('2d').getImageData(0, 0, 1, 1); ms.push(performance.now() - t);
        if (on) flush = performance.now() - tf; on = false; }
      for (const f in x) x[f] = Math.round(x[f] * 10) / 10;
      return { ms, x, flush: Math.round(flush * 10) / 10, px: _gBadges.values().next().value.width, shade: _vgShadeCv ? _vgShadeCv.width : 0, decor: typeof vgDecorBuilds === 'number' ? vgDecorBuilds : null }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    if (!r || r.EXC) { console.log('run failed ' + JSON.stringify(r)); return; }
    const res = { case: 'badge', size, vw, dpr: pre.dpr, px: r.px, cpu: CPU, isos, first: r1(r.ms[0]), rest: r.ms.slice(1).map(r1), max: r1(Math.max(...r.ms)),
      loMs1x: pre.lo, loBefore: pre.asked, badgesBefore: pre.badges, shadeBefore: pre.shade, shade: r.shade, firstFlush: r.flush, ...(Object.keys(r.x).length ? { firstX: r.x } : {}) };
    out(res);
    gate(r.ms.length === isos.length && !pre.asked && pre.badges === 0 && res.max <= 20,
      `G5 badge: ${size}px at ${pre.dpr}x (${r.px} px canvas): the page's first badge ${res.first} ms, then ${res.rest.join(', ')} (max ${res.max}) at ${CPU}x (<= 20)`);
    if (refused.size) console.log('refused: ' + [...refused].join(' '));
    if (errs.length) console.log('(console errors: see below)');
    return;
  }
  if (TRIP) {
    await nav(pageUrl(BASE), 1500);
    let drawn = false;
    for (let i = 0; i < 80 && !drawn; i++) { drawn = await evaluate(`(function(){ const g = document.querySelector('#tripBar .tripglobe'); return !!(g && g.getAttribute('data-drawn') === 'route' && _tg.drawn); })()`) === true; if (!drawn) await sleep(200); }
    if (!drawn) { console.log('the Trip globe never drew its route'); return; }
    await evaluate(`(function(){ document.querySelector('#tripBar .tripglobe').scrollIntoView({ block: 'center', behavior: 'instant' }); return 1; })()`);
    await sleep(800);
    await send('Emulation.setCPUThrottlingRate', { rate: CPU });
    const r = await evaluate(`(async function(){ const out = [], c0 = Object.assign({}, _tg.ctr), el = _tg.el, flush = () => { for (const cv of el.querySelectorAll('canvas')) if (cv.width) cv.getContext('2d').getImageData(0, 0, 1, 1); };
      for (let i = 0; i < 24; i++) { _tg.ctr.lon = c0.lon + 2.5 * i; _tg.ctr.lat = Math.max(-60, Math.min(60, c0.lat + 0.8 * i));
        const t = performance.now(); tgPaint(true); flush(); out.push(performance.now() - t); await new Promise((res) => requestAnimationFrame(res)); }
      _tg.ctr.lon = c0.lon; _tg.ctr.lat = c0.lat; const t = performance.now(); tgPaint(false); flush(); const rest = performance.now() - t;
      return { ms: out, rest, box: [el.clientWidth, el.clientHeight], dpr: Math.min(devicePixelRatio || 1, VG_DPR_MAX), map: _tg.map ? [_tg.map.width, _tg.map.height] : null }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    if (!r || r.EXC) { console.log('run failed ' + JSON.stringify(r)); return; }
    const res = { case: 'trip', isos: TRIPS, box: r.box.join('x'), want: bw + 'x' + bh, dpr: r.dpr, map: r.map, cpu: CPU,
      med: r1(p(r.ms, 0.5)), p90: r1(p(r.ms, 0.9)), max: r1(Math.max(...r.ms)), rest: r1(r.rest) };
    out(res);
    gate(res.p90 <= 33, `Trip moving paint: ${TRIPS.length} countries, ${res.box}@${res.dpr}: p90 ${res.p90} <= 33 ms (median ${res.med}, max ${res.max}; at rest ${res.rest}) at ${CPU}x (B1-3 review 2: the Wander List's G1 figure, held for Trip too)`);
    if (refused.size) console.log('refused: ' + [...refused].join(' '));
    if (errs.length) console.log('(console errors: see below)');
    return;
  }
  // ---- the Wander List globe: load, full screen, zoom, 'mid' in ----
  await nav(pageUrl(BASE), 1500);
  let ok = false;
  for (let i = 0; i < 60 && !ok; i++) { ok = await evaluate(`(function(){ return !!(_wlg.box && _wlg.box.getAttribute('data-drawn') === 'globe'); })()`) === true; if (!ok) await sleep(200); }
  if (!ok) { console.log('the globe never drew'); return; }
  if (FS) {
    await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
    await sleep(800);
  }
  const setup = await evaluate(`(async function(){ _wlg.spin = false; _wlg.k = ${K}; wlgPaint(false);
    if (${K} > 1 || ${FS} || ${KASE === 'zoomtween'}) { wlgWantMid(); for (let i = 0; i < 60 && !vgLayerNow('mid'); i++) await new Promise((r) => setTimeout(r, 150)); }
    _wlg.ad = { ms: [], loMs: [], lockLo: false, fast: false }; wlgPaint(false);
    const b = _wlg.box; return { box: [b.clientWidth, b.clientHeight], dpr: Math.min(devicePixelRatio, 3), mid: !!vgLayerNow('mid'), lvl: _wlg.lvl, fs: wlgFs() }; })()`);
  if (!setup || setup.EXC) { console.log('setup failed ' + JSON.stringify(setup)); return; }
  const flush = `_wlg.cv.getContext('2d').getImageData(0, 0, 1, 1);`;
  const head = { box: setup.box.join('x'), want: bw + 'x' + bh, k: K, fs: setup.fs, dpr: setup.dpr, mid: setup.mid };

  if (KASE === 'share') {
    const pre = await evaluate(`(async function(){ const t = performance.now(); await Promise.all([vgLayer('lo'), vgLayer('mid')]);
      return { ms: Math.round(performance.now() - t), mid: !!vgLayerNow('mid'), shade: _vgShadeCv ? _vgShadeCv.width : 0 }; })()`);
    if (!pre || pre.EXC || !pre.mid) { console.log('setup failed ' + JSON.stringify(pre)); return; }
    await sleep(400);
    await send('Emulation.setCPUThrottlingRate', { rate: CPU });
    const r = await evaluate(`(async function(){ const ms = [], x = {}, X = ${JSON.stringify((process.env.VP_SHAREX || '').split(',').filter(Boolean))}, lv = [];
      let on = true; const gd = globeDraw;
      for (const f of X) { const o = window[f]; if (typeof o !== 'function') continue;
        window[f] = function () { if (!on) return o.apply(this, arguments); const t = performance.now(); try { return o.apply(this, arguments); } finally { x[f] = (x[f] || 0) + performance.now() - t; } }; }
      let n = 0;
      for (let i = 0; i < 3; i++) { await new Promise((res) => setTimeout(res, 400));
        const c = document.createElement('canvas'); c.width = 1080 * SHARE_SCALE; c.height = 1920 * SHARE_SCALE; const ctx = c.getContext('2d');
        ctx.scale(SHARE_SCALE, SHARE_SCALE); ctx.fillStyle = '#0b1424'; ctx.fillRect(0, 0, 1080, 1920); ctx.getImageData(0, 0, 1, 1);
        if (i === 0) globeDraw = function (cv, view, opts) { lv.push([opts && opts.level, opts && opts.scale, opts && opts.tiny]); return gd.apply(this, arguments); };
        const t = performance.now(); n = wlgShareGlobes(ctx); ctx.getImageData(0, 0, 1, 1); ms.push(performance.now() - t);
        globeDraw = gd; on = false; c.width = c.height = 0; }
      for (const f in x) x[f] = Math.round(x[f] * 10) / 10;
      return { ms, n, lv, x, shade: _vgShadeCv ? _vgShadeCv.width : 0 }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    if (!r || r.EXC) { console.log('run failed ' + JSON.stringify(r)); return; }
    const res = { case: 'share', ...head, cpu: CPU, n: r.n, lv: r.lv, first: r1(r.ms[0]), all: r.ms.map(r1), max: r1(Math.max(...r.ms)),
      midMs1x: pre.ms, shadeBefore: pre.shade, shade: r.shade, ...(Object.keys(r.x).length ? { firstX: r.x } : {}) };
    out(res);
    gate(r.ms.length === 3 && r.n >= 1 && r.lv.length === r.n && r.lv.every((v) => v[0] === 'mid' && v[1] === 4) && res.max <= 800,
      `G6 share: ${r.n} globe(s) from 'mid' onto the 4320x7680 card: the page's first ${res.first} ms, then ${res.all.slice(1).join(', ')} (max ${res.max}) at ${CPU}x, toBlob not included (<= 800)`);
    if (refused.size) console.log('refused: ' + [...refused].join(' '));
    if (errs.length) console.log('(console errors: see below)');
    return;
  }

  if (KASE === 'mem') {
    // after a moving frame (full screen keeps its moving frames' canvas, wlgMapCv)
    // (B1-1b: and after the frame, when a rest frame at k > 1 has the zoom frames' canvas made, where it fits: wlgLowWant)
    const r = await evaluate(`(async function(){ wlgPaint(true); wlgPaint(false); await new Promise((res) => requestAnimationFrame(res));
      await new Promise((res) => setTimeout(res, 50)); const b = _wlg.box, d = Math.min(devicePixelRatio, 3);
      const dom = [..._wlg.stack.children];
      return { ratio: +(canvasPx({ dom, slot: 'wlg' }) / (b.clientWidth * b.clientHeight * d * d)).toFixed(3), canvases: dom.length, lvl: _wlg.lvl }; })()`);
    out({ case: 'mem', ...head, ...r });
    gate(r && r.ratio <= 3, `G10 mem: ${head.box}@${setup.dpr} k ${K}${FS ? ' full screen' : ''}: ${r && r.ratio} x box x dpr^2 (<= 3)`);
    return;
  }

  await send('Emulation.setCPUThrottlingRate', { rate: CPU });
  if (KASE === 'wander') {
    const r = await evaluate(`(async function(){ const ts = [], lv = [], fr = [];
      for (let i = 0; i < 32; i++) {
        fr.push(await new Promise((res) => requestAnimationFrame(res)));
        _wlg.ctr.lon += 1.2; _wlg.ctr.lat = Math.max(-60, Math.min(60, _wlg.ctr.lat + 0.4));
        const t = performance.now(); wlgPaint(true); ${flush} const dt = performance.now() - t;
        if (i >= 2) { ts.push(dt); lv.push(_wlg.lvl); }
      }
      fr.push(await new Promise((res) => requestAnimationFrame(res)));
      const raf = []; for (let i = 3; i < fr.length; i++) raf.push(fr[i] - fr[i - 1]);
      await new Promise((res) => setTimeout(res, 0));
      const ad = _wlg.ad; return { ts, raf, levels: [...new Set(lv)], ad: { fast: ad.fast, lockLo: ad.lockLo, ms: ad.ms.map((x) => +x.toFixed(1)), lv } }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    if (!r || r.EXC) { console.log('run failed ' + JSON.stringify(r)); return; }
    const res = { case: 'wander', ...head, cpu: CPU, levels: r.levels, n: r.ts.length, med: r1(p(r.ts, 0.5)), p90: r1(p(r.ts, 0.9)), max: r1(Math.max(...r.ts)),
      raf: { med: r1(p(r.raf, 0.5)), p90: r1(p(r.raf, 0.9)), max: r1(Math.max(...r.raf)) }, pacing: r.ad };
    out(res);
    gate(res.n === 30 && res.p90 <= 33, `G1 wander: ${head.box}@${setup.dpr} k ${K}${FS ? ' full screen' : ''}: p90 ${res.p90} ms over ${res.n} moving frames at ${CPU}x (<= 33; levels ${res.levels})`);
  } else if (KASE === 'zoomtween') {
    // ＋ ＋ － － through the buttons (wlgZoomBtn), every paint flushed (its raster forced) and timed
    await evaluate(`(function(){ const R = window.__zt = []; const p0 = window.__zp0 = window.wlgPaint;
      window.wlgPaint = function (m) { const t = performance.now(), r = p0.apply(this, arguments); ${flush} R.push([m ? 1 : 0, _wlg.lvl, performance.now() - t]); return r; };
      _wlg.ad = { ms: [], loMs: [], lockLo: false, fast: false }; return 1; })()`);
    const steps = [];
    for (const z of ['in', 'in', 'out', 'out']) {
      await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="${z}"]').click(); return 1; })()`);
      await sleep(1100);
      steps.push(await evaluate(`(function(){ const a = _wlg.ad; return { z: ${JSON.stringify(z)}, k: +_wlg.k.toFixed(3), fast: a.fast, lockLo: a.lockLo }; })()`));
    }
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    const P = (await evaluate(`window.__zt`)) || [], mv = P.filter((x) => x[0]), ms = mv.map((x) => x[2]);
    const ad = await evaluate(`(function(){ const a = _wlg.ad; return { fast: a.fast, lockLo: a.lockLo, ms: a.ms.map((x) => +x.toFixed(1)), loMs: a.loMs.map((x) => +x.toFixed(1)) }; })()`);
    // then the wheel to k 8 (the pacing kept) and a drag there
    await send('Emulation.setCPUThrottlingRate', { rate: CPU });
    const g8 = await evaluate(`(function(){ const r = _wlg.box.getBoundingClientRect(); return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]; })()`);
    // notches until k 8 (at most 30): with phone emulation CDP's deltaY reaches the page scaled, so ten stopped at k 5.3 on 360x360@3
    for (let i = 0; i < 30 && (await evaluate(`_wlg.k`)) < 8; i++) { await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: g8[0], y: g8[1], deltaX: 0, deltaY: -100, modifiers: 2 }); await sleep(120); }
    await sleep(700);
    const t8 = await evaluate(`(async function(){ window.wlgPaint = window.__zp0 || window.wlgPaint; const ts = [], lv = [], k = _wlg.k, lock0 = _wlg.ad.lockLo;
      for (let i = 0; i < 32; i++) {
        await new Promise((res) => requestAnimationFrame(res));
        _wlg.ctr.lon += 0.15; _wlg.ctr.lat = Math.max(-60, Math.min(60, _wlg.ctr.lat + 0.05));
        const t = performance.now(); wlgPaint(true); ${flush} const dt = performance.now() - t;
        if (i >= 2) { ts.push(dt); lv.push(_wlg.lvl); }
      }
      await new Promise((res) => setTimeout(res, 0));
      return { k: +k.toFixed(3), lock0, lockLo: _wlg.ad.lockLo, ts, lv }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    const then8 = t8 && !t8.EXC ? { k: t8.k, lockBefore: t8.lock0, lockLo: t8.lockLo, levels: [...new Set(t8.lv)], nMid: t8.lv.filter((x) => x === 'mid').length, n: t8.ts.length,
      med: r1(p(t8.ts, 0.5)), p90: r1(p(t8.ts, 0.9)) } : { error: JSON.stringify(t8) };
    const res = { case: 'zoomtween', ...head, cpu: CPU, moving: mv.length, levels: [...new Set(mv.map((x) => x[1]))], nMid: mv.filter((x) => x[1] === 'mid').length,
      med: r1(p(ms, 0.5)), p90: r1(p(ms, 0.9)), max: r1(ms.length ? Math.max(...ms) : 0), midMax: r1(Math.max(0, ...mv.filter((x) => x[1] === 'mid').map((x) => x[2]))), steps, ad, then8 };
    out(res);
    gate(mv.length >= 20 && res.p90 <= 33 && res.midMax <= 33, `G1 zoomtween: ${head.box}@${setup.dpr}${FS ? ' full screen' : ''} ＋ ＋ － － from k ${K} at ${CPU}x: tween frames p90 ${res.p90} ms (<= 33) over ${res.moving}, levels ${res.levels} (${res.nMid} 'mid', at most ${res.midMax} ms: <= 33), lockLo ${ad && ad.lockLo}`);
    gate(then8.n === 30 && then8.k === 8 && then8.nMid === 30 && then8.p90 <= 33, `G1 zoomtween then k 8: a ⌘-wheel to k ${then8.k} and 30 moving frames there: ${then8.nMid} 'mid' (all 30), p90 ${then8.p90} ms (<= 33); lockLo before ${then8.lockBefore}, after ${then8.lockLo}`);
  } else if (KASE === 'rest') {
    const r = await evaluate(`(function(){ const ts = [];
      for (let i = 0; i < 6; i++) { _wlg.ctr.lon += 3; const t = performance.now(); wlgPaint(false); ${flush} if (i) ts.push(performance.now() - t); }
      return { ts, lvl: _wlg.lvl }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    const lt = await evaluate(`(async function(){ const tasks = []; const po = new PerformanceObserver((l) => { for (const e of l.getEntries()) tasks.push(e.duration); });
      po.observe({ type: 'longtask' }); await new Promise((res) => setTimeout(res, 300));
      setTimeout(() => { _wlg.ctr.lon += 3; wlgPaint(false); ${flush} }, 0); await new Promise((res) => setTimeout(res, 800)); po.disconnect();
      return { longest: tasks.length ? Math.max(...tasks) : 0, n: tasks.length }; })()`);
    const res = { case: 'rest', ...head, cpu: CPU, lvl: r && r.lvl, med: r1(p(r.ts, 0.5)), max: r1(Math.max(...r.ts)), longest1x: r1(lt && lt.longest) };
    out(res);
    gate(res.max <= 100 && res.longest1x <= 50, `G3 rest: ${head.box}@${setup.dpr} k ${K}${FS ? ' full screen' : ''}: the frame at rest max ${res.max} ms at ${CPU}x (<= 100), longest task at 1x ${res.longest1x} ms (<= 50)`);
  } else if (KASE === 'zoom') {
    const real = (await evaluate(`typeof wlgWheel === 'function' && typeof wlgZoomBy === 'function'`)) === true;
    const FN = real ? 'wlgZoomBy' : 'wlgGestureFrame';
    // a frame = one call of the gesture's entry (wlgZoomBy, else wlgGestureFrame), its wlgPaint (flushed) a re-projection;
    // paints outside a frame (the rest redraw after the burst) are not counted
    await evaluate(`(function(){ const R = window.__vz = { frames: [], cur: null };
      const f0 = window[${JSON.stringify(FN)}], p0 = window.wlgPaint;
      window[${JSON.stringify(FN)}] = function () { if (R.cur) return f0.apply(this, arguments);
        R.cur = { t: performance.now(), proj: false, k: _wlg.k };
        try { return f0.apply(this, arguments); } finally {
          if (R.cur.proj || _wlg.k !== R.cur.k) R.frames.push({ ms: performance.now() - R.cur.t, proj: R.cur.proj, at: R.cur.t });
          R.cur = null; } };
      window.wlgPaint = function () { const r = p0.apply(this, arguments); if (R.cur) { ${flush} R.cur.proj = true; } return r; };
      // the gesture's work ahead, timed (its canvases flushed), and the animation frames' times
      R.ahead = []; R.raf = []; R.rafOn = true;
      for (const n of ['wlgZoomAhead', 'wlgLowWarm']) { const a0 = window[n]; if (typeof a0 !== 'function') continue;
        window[n] = function () { if (R.inAhead) return a0.apply(this, arguments); R.inAhead = true; const t = performance.now();
          try { return a0.apply(this, arguments); } finally { try { for (const c of [_wlg.front, _wlg.cvLow]) if (c && c.width) c.getContext('2d').getImageData(0, 0, 1, 1); } catch (e) {}
            R.inAhead = false; R.ahead.push({ at: t, ms: performance.now() - t }); } }; }
      (function loop() { R.raf.push(performance.now()); if (R.rafOn) requestAnimationFrame(loop); })();
      return 1; })()`);
    const g = await evaluate(`(function(){ const r = _wlg.box.getBoundingClientRect(); return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]; })()`);
    if (real) {
      const t0 = Date.now();
      while (Date.now() - t0 < 2000) { await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: g[0], y: g[1], deltaX: 0, deltaY: DY, modifiers: 2 }); await sleep(16); }
    } else {
      await evaluate(`(async function(){ const t0 = performance.now(), b = _wlg.box;
        while (performance.now() - t0 < 2000) { await new Promise((res) => setTimeout(res, 16));
          const f = ${DY} > 0 ? Math.max(1 / 1.05, 1 / _wlg.k) : Math.min(1.05, 8 / _wlg.k); if (f === 1) break; _wlg.k *= f; wlgGestureFrame(f, b.clientWidth / 2, b.clientHeight / 2); }
        return 1; })()`);
    }
    await sleep(400);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    const fr = (await evaluate(`window.__vz.frames`)) || [];
    const X = (await evaluate(`(function(){ const R = window.__vz; R.rafOn = false; return { ahead: R.ahead, raf: R.raf }; })()`)) || {};
    const resc = fr.filter((f) => !f.proj).map((f) => f.ms), proj = fr.filter((f) => f.proj), ah = X.ahead || [], rf = X.raf || [];
    let tight = 0; for (let i = 1; i < proj.length; i++) if (proj[i].at - proj[i - 1].at < 200 - 1) tight++;
    // a re-projection's frame: it, and any work ahead that starts after it and before the next animation frame
    const frameMs = proj.map((f) => { const e = f.at + f.ms, next = rf.find((t) => t >= e);
      return f.ms + ah.filter((a) => a.at >= e - 0.5 && (next == null || a.at < next)).reduce((q, a) => q + a.ms, 0); });
    const res = { case: 'zoom', how: real ? 'ctrl+wheel' : 'wlgGestureFrame (no wheel zoom yet)', ...head, dy: DY, cpu: CPU, n: fr.length, nRescale: resc.length,
      p90Rescale: r1(p(resc, 0.9)), nReproject: proj.length, maxReproject: r1(proj.length ? Math.max(...proj.map((f) => f.ms)) : 0),
      maxFrame: r1(frameMs.length ? Math.max(...frameMs) : 0), maxAhead: r1(ah.length ? Math.max(...ah.map((a) => a.ms)) : 0), nAhead: ah.length, tight,
      firstIsReproject: fr.length ? !!fr[0].proj : null, reproject: proj.map((f) => r1(f.ms)), kEnd: r1(await evaluate(`_wlg.k`)) };
    out(res);
    gate(res.n > 20 && res.p90Rescale <= 2 && res.maxFrame <= 33 && tight === 0,
      `G2 zoom (${res.how}, ${DY < 0 ? 'in' : 'out'} from k ${K}): ${head.box}@${setup.dpr}: rescale frames p90 ${res.p90Rescale} ms (<= 2) over ${res.nRescale}, ${res.nReproject} re-projections at most ${res.maxReproject} ms, with the work ahead in their frames ${res.maxFrame} (<= 33), ${tight} closer than 200 ms`);
  } else if (KASE === 'hit') {
    // B1-1c: wlgHit (a tap's hit test) at 100 points of a 10 x 10 grid over the box, Europe in the middle, at k; the first
    // call on the page timed on its own (cold: 300 ms after the frame, as a first tap comes after it), then each point
    const r = await evaluate(`(async function(){ _wlg.ctr = { lon: 8, lat: 46 }; wlgPaint(false); await new Promise((res) => setTimeout(res, 300)); const b = _wlg.box, w = b.clientWidth, h = b.clientHeight, pts = [];
      for (let i = 0; i < 10; i++) for (let j = 0; j < 10; j++) pts.push([w * (i + 0.5) / 10, h * (j + 0.5) / 10]);
      let t = performance.now(); wlgHit(w / 2, h / 2); const cold = performance.now() - t;
      const ts = [], hits = new Set(); let land = 0;
      for (const q of pts) { t = performance.now(); const c = wlgHit(q[0], q[1]); ts.push(performance.now() - t); if (c) { hits.add(c); land++; } }
      return { cold, ts, codes: hits.size, land, lvl: _wlg.lvl }; })()`);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    if (!r || r.EXC) { console.log('run failed ' + JSON.stringify(r)); return; }
    const res = { case: 'hit', ...head, cpu: CPU, lvl: r.lvl, cold: r1(r.cold), med: +p(r.ts, 0.5).toFixed(2), p90: +p(r.ts, 0.9).toFixed(2), max: +Math.max(...r.ts).toFixed(2), n: r.ts.length, land: r.land, codes: r.codes };
    out(res);
    gate(res.n === 100 && res.max <= 2, `B1-1c hit test: ${head.box}@${setup.dpr} k ${K}${FS ? ' full screen' : ''} (level ${res.lvl}): max ${res.max} ms over 100 points (${res.land} on markable land, ${res.codes} codes) at ${CPU}x (<= 2); on file: the page's first call ${res.cold} ms (V8 compiling the functions it runs on their first use)`);
  } else if (KASE === 'tap' || KASE === 'flattap') {
    // B1-1c: tap -> painted. 10 real presses (CDP touch on a phone, else the mouse) on Germany, 700 ms apart (each one toggles
    // it): from the press's pointerup (its event timeStamp) to the second animation frame after the mark (the frame that
    // shows it, presented); sync = to the end of renderVisited. tap: Globe view at k (Europe in the middle); flattap: the
    // flat map's own click, the reference (Map view; VP_FS: its own ⛶)
    const flat = KASE === 'flattap';
    if (flat) {
      if (FS) { await evaluate(`(function(){ const c = document.querySelector('.mapfs-close'); if (c) c.click(); return 1; })()`); await sleep(1500); }
      await evaluate(`(function(){ setWlView('map'); return 1; })()`);
      await sleep(1500);
      if (FS) { await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`); await sleep(2000); }
    } else {
      await evaluate(`(function(){ _wlg.ctr = { lon: 8, lat: 46 }; wlgPaint(false); return 1; })()`);
      await sleep(600);
    }
    const pt = await evaluate(flat
      ? `(function(){ const ps = [...document.querySelectorAll('svg path[data-iso="DE"]')].filter((q) => q.getBoundingClientRect().width > 0);
          const q = ps[ps.length - 1]; if (!q) return null; const b = q.getBoundingClientRect(), x = b.left + b.width / 2, y = b.top + b.height / 2;
          return { x, y, hit: document.elementFromPoint(x, y) === q, w: +b.width.toFixed(1) }; })()`
      : `(function(){ const b = _wlg.box, r = b.getBoundingClientRect(), q = globeProject(10.4, 51.1, wlgView(b.clientWidth, b.clientHeight));
          return { x: r.left + q[0], y: r.top + q[1], hit: wlgHit(q[0], q[1]) === 'DE', view: wlView() }; })()`);
    if (!pt || !pt.hit) { console.log('Germany not under the point ' + JSON.stringify(pt)); return; }
    await evaluate(`(function(){ const R = window.__tp = { t0: null, done: [], sync: [], n: 0 };
      window.addEventListener('pointerup', (e) => { R.t0 = e.timeStamp; }, true);
      const tm0 = window.toggleMapMark, rv0 = window.renderVisited;
      window.toggleMapMark = function () { R.n++; R.pending = R.t0; const t0 = R.t0;
        requestAnimationFrame(() => requestAnimationFrame(() => R.done.push(performance.now() - t0))); return tm0.apply(this, arguments); };
      window.renderVisited = function () { const r = rv0.apply(this, arguments); if (R.pending != null) { R.sync.push(performance.now() - R.pending); R.pending = null; } return r; };
      return 1; })()`);
    for (let i = 0; i < 10; i++) {
      if (phone) {
        await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: pt.x, y: pt.y }] });
        await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      } else {
        await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pt.x, y: pt.y });
        await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: pt.x, y: pt.y, button: 'left', buttons: 1, clickCount: 1 });
        await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pt.x, y: pt.y, button: 'left', buttons: 0, clickCount: 1 });
      }
      await sleep(700);
    }
    await sleep(300);
    await send('Emulation.setCPUThrottlingRate', { rate: 1 });
    const R = await evaluate(`(function(){ const R = window.__tp; return { n: R.n, done: R.done, sync: R.sync, view: wlView(), fs: !!document.querySelector('.mapfs'),
      box: (function(){ const m = document.getElementById('visitedMap').getBoundingClientRect(); return [Math.round(m.width), Math.round(m.height)]; })(), lvl: _wlg.lvl, k: _wlg.k }; })()`);
    if (!R || R.EXC) { console.log('run failed ' + JSON.stringify(R)); return; }
    const res = { case: KASE, ...head, input: phone ? 'touch' : 'mouse', view: R.view, fs: R.fs, mapBox: R.box.join('x'), lvl: flat ? null : R.lvl, cpu: CPU, n: R.n,
      med: r1(p(R.done, 0.5)), p90: r1(p(R.done, 0.9)), max: r1(R.done.length ? Math.max(...R.done) : null), syncMed: r1(p(R.sync, 0.5)), syncMax: r1(R.sync.length ? Math.max(...R.sync) : null),
      all: R.done.map(r1) };
    out(res);
    const ref = process.env.VP_REFMS ? +process.env.VP_REFMS : null;
    gate(R.n === 10 && R.done.length === 10 && (flat || (res.med <= 100 && (ref == null || res.med <= ref + 20))),
      `B1-1c ${flat ? 'flat map click' : 'globe tap'} -> painted: ${head.box}@${setup.dpr}${FS ? ' full screen' : ''} (${res.input}, ${R.view}${flat ? '' : ', level ' + R.lvl}): median ${res.med} ms of ${R.done.length} (sync ${res.syncMed}), p90 ${res.p90}, at ${CPU}x${flat ? ' (the reference)' : ' (<= 100' + (ref != null ? '; flat map ' + ref + ' + 20' : '') + ')'}; ${R.n} toggles`);
  } else {
    console.log('unknown VP_CASE ' + KASE);
  }
  if (refused.size) console.log('refused: ' + [...refused].join(' '));
  if (errs.length) console.log('(console errors: see below)');
};
