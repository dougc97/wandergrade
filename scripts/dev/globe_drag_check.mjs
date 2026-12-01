// globe_drag_check.mjs — a scripted drag on a hand-turned globe (round 23), recorded frame by frame: where the
// view's centre is, whether the place pressed on stays under the pointer, how long each moving paint takes, and
// what letting go does. Doug, 2026-12-01: "the globe doesnt let me drag properly in the direction i want it to go"
// (before round 23 a drag's up/down was held until the release, then the globe jumped).
//   GD_BASE=http://127.0.0.1:12200 GD_W=2000 GD_H=1240 GD_DY=-150 CDP_TIMEOUT=50 node cdp.mjs ./globe_drag_check.mjs
// Env (a LOCAL server only):
//   GD_GLOBE  wl (the Wander List globe, default: 34 Been + 3 Want, Globe view) | trip (the Trip route: KH TH VN
//             from the US; /api/trip-legs answered here)
//   GD_W GD_H GD_DSF   viewport and density (default 1280x900 @2); GD_PHONE=1 a touch phone (touch events)
//   GD_FS=1   wl: ⛶ full screen first
//   GD_PATH   diag (default) | vert | horiz | sidevert (sideways first, then down: a touch's way to tilt)
//   GD_DX GD_DY  the path's size in CSS px (default 200, 150; negative: left / up), centred on the box
//   GD_OY     moves the path down by this many CSS px (negative: up), e.g. a sideways row above the middle
//   GD_MS GD_STEPS  its duration and moves (default 2000 ms, 60 moves)
//   GD_CPU    Emulation.setCPUThrottlingRate for the drag (default 1)
//   GD_OUT    a folder for <tag>.json (every frame) ; GD_SHOTS a folder for a frame strip (4 frames + after release;
//             a white ring marks the pointer, an orange dot where the place pressed on is drawn)
//   GD_TAG    the run's name
// Prints box {...} and SUMMARY {frames, fps, latChanges (frames whose centre latitude moved during the drag), lat
// [start, last in drag, after release], jump (the centre's largest move between the last drag frame and after
// release), errMed/errP90/errMax (px between the place pressed on and the pointer: a sideways move never tilts it,
// and a circle of latitude draws as a curve, so a sideways stretch leaves the place a little above or below the
// pointer, which later up/down movement takes back in part; past the ±60° stop the place stays behind; a move that
// can't hold it, near a pole or the rim, takes the place then under the pointer instead), exMed/exMax (that
// distance sideways only), movePaint (ms per moving paint), relPaint [t, ms, ...] (the sharp
// frame on release), paintsPerS (moving paints a second: what the eye sees; GD_STEPS=120 moves the pointer at
// 60 Hz like a real mouse), frameIv (ms between frames), slowFrames (> 20 ms), scales (the moving paints' drawing
// scales), long (long tasks), backwards (frames whose centre turned against the pointer's sideways movement: drag
// right, the surface must go right), rateJumps (frames whose turn rate, against the old dx / r, changed over 2x
// from the frame before)}. Wikipedia/Wikimedia through wikicache.mjs; anything else off the machine refused.
import fs from 'node:fs';
import { enableWikiCache } from './wikicache.mjs';
const LIST = ["AR","AT","BS","BO","BA","BR","CA","CL","CN","CO","CZ","DO","GB-ENG","FR","DE","GR","GT","HU","IS","IT",
  "JP","MX","MA","PE","PL","PT","PR","SK","ES","SE","CH","TH","US","VN"];
export default async ({ send, on, evaluate, nav, sleep }) => {
  const E = process.env, base = E.GD_BASE || 'http://127.0.0.1:12200', W = +(E.GD_W || 1280), H = +(E.GD_H || 900);
  const dsf = +(E.GD_DSF || 2), phone = E.GD_PHONE === '1', tag = E.GD_TAG || 'run', TRIP = E.GD_GLOBE === 'trip';
  const DX = +(E.GD_DX || 200), DY = +(E.GD_DY || 150), MS = +(E.GD_MS || 2000), STEPS = +(E.GD_STEPS || 60), PATH = E.GD_PATH || 'diag';
  if (!/^http:\/\/(127\.0\.0\.1|localhost):/.test(base)) { console.log('GD_BASE must be a local server'); return; }
  let wiki = null;
  await enableWikiCache((m, p) => (m === 'Fetch.enable' ? Promise.resolve() : send(m, p)), (fn) => { wiki = fn; });
  on(async (d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const id = d.params.requestId, u = new URL(d.params.request.url);
    if (/wikipedia\.org$|wikimedia\.org$/.test(u.hostname)) return wiki(d);
    if (u.hostname !== '127.0.0.1' && u.hostname !== 'localhost') return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' });
    if (u.pathname === '/api/trip-legs') {
      const isos = (u.searchParams.get('isos') || '').split(',').filter(Boolean), legs = {};
      for (const a of isos) for (const b of isos) if (a !== b) (legs[a] = legs[a] || {})[b] = { fare: 300, basis: 'avg', dur: 120, stops: 0 };
      const body = JSON.stringify({ configured: true, origin: u.searchParams.get('origin'), month: u.searchParams.get('month'), legs, fit: { a: 40, b: 0.06, n: 35 }, pending: [] });
      return send('Fetch.fulfillRequest', { requestId: id, responseCode: 200, responseHeaders: [{ name: 'Content-Type', value: 'application/json' }], body: Buffer.from(body).toString('base64') });
    }
    return send('Fetch.continueRequest', { requestId: id });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: dsf, mobile: phone });
  await send('Emulation.setTouchEmulationEnabled', { enabled: phone });
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });
  const seed = TRIP ? { fx_origin: 'US', fx_homecur: 'USD', fx_homecur_manual: '0', fx_trip: JSON.stringify(['KH', 'TH', 'VN']), fx_tripmonth: '0' }
    : { fx_visited: JSON.stringify(LIST), fx_wishlist: JSON.stringify(['NZ', 'KE', 'PE']), wg_wlview: 'globe' };
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { if (!sessionStorage.getItem('__s')) { localStorage.clear();
    ${Object.entries(seed).map(([k, v]) => `localStorage.setItem(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join(' ')}
    sessionStorage.setItem('__s', '1'); } } catch (e) {}` });
  await nav(base + (TRIP ? '/?tab=trip&cb=' : '/?tab=visited&cb=') + Date.now(), 2500);
  for (let i = 0; i < 80; i++) {
    const r = await evaluate(TRIP ? `(function(){ return !!(_tg.el && _tg.drawn && _tg.el.getAttribute('data-drawn') === 'route'); })()`
      : `(function(){ return !!(_wlg.box && _wlg.box.isConnected && _wlg.box.getAttribute('data-drawn') === 'globe' && _wlg.cv.width > 0); })()`);
    if (r === true) break;
    await sleep(200);
  }
  // one shape for both globes
  await evaluate(`(function(){ window.__G = ${TRIP} ? { box: () => _tg.el, view: (w, h) => tgView(w, h), ctr: () => _tg.ctr, drag: () => _tg.drag, sc: (m) => (m ? 1 : Math.min(devicePixelRatio, 2)), paint: 'tgPaint' }
    : { box: () => _wlg.box, view: (w, h) => wlgView(w, h), ctr: () => _wlg.ctr, drag: () => _wlg.drag, sc: () => _wlg.scale || 0, paint: 'wlgPaint' }; return 1; })()`);
  if (!TRIP && E.GD_FS === '1') { await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`); await sleep(900); }
  await evaluate(`(function(){ __G.box().scrollIntoView({ block: 'center' }); return 1; })()`);
  await sleep(600);
  // the recorder: a row per animation frame [t, lon, lat, dragging, px from the place pressed on to the pointer, pointer]
  await evaluate(`(function(){
    const R = window.__rec = { rows: [], ptr: null, P: null, paints: [], long: [] }, box = __G.box();
    const loc = (e) => { const b = box.getBoundingClientRect(); return [e.clientX - b.left, e.clientY - b.top]; };
    window.addEventListener('pointerdown', (e) => { const q = loc(e); R.ptr = q; R.P = globeInverse(q[0], q[1], __G.view(box.clientWidth, box.clientHeight)); R.t0 = performance.now(); }, true);
    window.addEventListener('pointermove', (e) => { R.ptr = loc(e); }, true);
    const p0 = window[__G.paint];
    window[__G.paint] = function (m) { const t = performance.now(); p0(m); R.paints.push([+(t - (R.t0 || t)).toFixed(1), +(performance.now() - t).toFixed(2), m ? 1 : 0, +__G.ctr().lat.toFixed(3), +__G.sc(m).toFixed(3)]); };
    try { new PerformanceObserver((l) => { for (const e of l.getEntries()) R.long.push([+(e.startTime - (R.t0 || 0)).toFixed(0), +e.duration.toFixed(0)]); }).observe({ type: 'longtask', buffered: false }); } catch (e) {}
    const step = (now) => {
      const v = __G.view(box.clientWidth, box.clientHeight), c = __G.ctr(); let err = null, ex = null;
      if (R.P && R.ptr) { const q = globeProject(R.P[0], R.P[1], v); err = q[2] ? +Math.hypot(q[0] - R.ptr[0], q[1] - R.ptr[1]).toFixed(1) : -1; ex = q[2] ? +Math.abs(q[0] - R.ptr[0]).toFixed(1) : -1; }
      R.rows.push([+(now - (R.t0 || now)).toFixed(1), +c.lon.toFixed(3), +c.lat.toFixed(3), __G.drag() ? 1 : 0, err, R.ptr ? R.ptr.map(Math.round) : null, ex]);
      if (R.rows.length < 4000) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
    return 1; })()`);
  const g = await evaluate(`(function(){ const el = __G.box(), b = el.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, w: b.width, h: b.height,
    r: __G.view(el.clientWidth, el.clientHeight).r, ctr: __G.ctr(), rect: [b.left, b.top, b.width, b.height], sx: scrollX, sy: scrollY }; })()`);
  console.log('box ' + JSON.stringify(g));
  if (E.GD_CPU) await send('Emulation.setCPUThrottlingRate', { rate: +E.GD_CPU });
  const sx = g.x - (PATH === 'vert' ? 0 : DX / 2), sy = g.y - (PATH === 'horiz' ? 0 : DY / 2) + (+(E.GD_OY || 0));
  const at = (k) => {
    const t = k / STEPS;
    if (PATH === 'vert') return [sx, sy + DY * t];
    if (PATH === 'horiz') return [sx + DX * t, sy];
    if (PATH === 'sidevert') return t < 0.3 ? [sx + DX * t / 0.3, sy] : [sx + DX, sy + DY * (t - 0.3) / 0.7];
    return [sx + DX * t, sy + DY * t];
  };
  const shots = E.GD_SHOTS ? new Set([1, Math.round(STEPS / 3), Math.round(2 * STEPS / 3), STEPS]) : new Set();
  if (E.GD_SHOTS) fs.mkdirSync(E.GD_SHOTS, { recursive: true });
  const clip = { x: g.rect[0] + g.sx, y: g.rect[1] + g.sy, width: g.rect[2], height: g.rect[3], scale: 1 };   // page coordinates
  // each frame marks the pointer (a white ring) and where the place pressed on is drawn now (an orange dot): together
  // while it follows, apart where it doesn't; page-level marks over the box, gone again after the capture
  const snap = async (name, ptr) => {
    if (ptr) await evaluate(`(function(){ const R = window.__rec, box = __G.box(), b = box.getBoundingClientRect(), v = __G.view(box.clientWidth, box.clientHeight);
      const q = R.P ? globeProject(R.P[0], R.P[1], v) : null, mk = (x, y, css) => { const d = document.createElement('div'); d.className = '__gdmark';
        d.style.cssText = 'position:fixed;z-index:99999;pointer-events:none;border-radius:50%;box-sizing:border-box;left:' + x + 'px;top:' + y + 'px;' + css; document.body.appendChild(d); };
      mk(${ptr[0]} - 11, ${ptr[1]} - 11, 'width:22px;height:22px;border:3px solid #fff;box-shadow:0 0 0 1.5px #000');
      if (q && q[2]) mk(b.left + q[0] - 5, b.top + q[1] - 5, 'width:10px;height:10px;background:#ff8a00;box-shadow:0 0 0 1.5px #000');
      return 1; })()`);
    const r = await send('Page.captureScreenshot', { format: 'png', clip });
    if (ptr) await evaluate(`(function(){ document.querySelectorAll('.__gdmark').forEach((d) => d.remove()); return 1; })()`);
    fs.writeFileSync(E.GD_SHOTS + '/' + tag + '-' + name + '.png', Buffer.from(r.result.data, 'base64')); };
  if (phone) await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: sx, y: sy }] });
  else {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: sx, y: sy, button: 'none', buttons: 0 });
    await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: sx, y: sy, button: 'left', buttons: 1, clickCount: 1 });
  }
  const T0 = Date.now(), dt = MS / STEPS;
  for (let k = 1; k <= STEPS; k++) {
    const [x, y] = at(k);
    if (phone) await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y }] });
    else await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'left', buttons: 1 });
    const wait = T0 + k * dt - Date.now();
    if (wait > 0) await sleep(wait);
    if (shots.has(k)) { await sleep(60); await snap('k' + String(k).padStart(3, '0'), [x, y]); }
  }
  await sleep(120);
  const [ex, ey] = at(STEPS);
  if (phone) await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  else await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: ex, y: ey, button: 'left', buttons: 0, clickCount: 1 });
  await sleep(500);
  if (shots.size) await snap('rel', [ex, ey]);
  if (E.GD_CPU) await send('Emulation.setCPUThrottlingRate', { rate: 1 });
  const R = await evaluate(`(function(){ const R = window.__rec; return { rows: R.rows, paints: R.paints, long: R.long, P: R.P }; })()`);
  if (E.GD_OUT) { fs.mkdirSync(E.GD_OUT, { recursive: true }); fs.writeFileSync(E.GD_OUT + '/' + tag + '.json', JSON.stringify({ g, ...R })); }
  const rows = R.rows.filter((r) => r[0] >= 0), drag = rows.filter((r) => r[3]), after = rows.filter((r) => !r[3] && r[0] > 0);
  const d0 = drag[0], dN = drag[drag.length - 1], aN = after[after.length - 1];
  const errs = drag.map((r) => r[4]).filter((v) => v != null && v >= 0).sort((a, b) => a - b);
  const exs = drag.map((r) => r[6]).filter((v) => v != null && v >= 0).sort((a, b) => a - b);
  const mp = R.paints.filter((p) => p[2] === 1).map((p) => p[1]).sort((a, b) => a - b);
  const q = (a, f) => (a.length ? a[Math.min(a.length - 1, Math.floor(a.length * f))] : null);
  const ivs = []; for (let i = 1; i < drag.length; i++) ivs.push(drag[i][0] - drag[i - 1][0]);
  ivs.sort((a, b) => a - b);
  const durS = drag.length > 1 ? (dN[0] - d0[0]) / 1000 : 0;
  const wrap = (v) => ((v % 360) + 540) % 360 - 180;
  let backwards = 0, rateJumps = 0, prevRate = null;
  for (let i = 1; i < drag.length; i++) {
    const a = drag[i - 1], b = drag[i], dx = a[5] && b[5] ? b[5][0] - a[5][0] : 0, dl = wrap(b[1] - a[1]);
    if (!dx) { if (dl) prevRate = null; continue; }
    if (dl * dx > 1e-9) backwards++;
    const rate = -dl / (dx / g.r * 180 / Math.PI);
    if (prevRate != null && prevRate > 0.05 && rate > 0.05 && (rate / prevRate > 2 || prevRate / rate > 2)) rateJumps++;
    prevRate = rate;
  }
  console.log('SUMMARY ' + JSON.stringify({ tag, cpu: +(E.GD_CPU || 1), frames: drag.length, fps: durS ? +(drag.length / durS).toFixed(1) : null,
    latChanges: drag.filter((r, i) => i && r[2] !== drag[i - 1][2]).length, lat: [d0 && d0[2], dN && dN[2], aN && aN[2]],
    jump: dN && aN ? +Math.max(Math.abs(wrap(aN[1] - dN[1])), Math.abs(aN[2] - dN[2])).toFixed(3) : null,
    errMed: q(errs, 0.5), errP90: q(errs, 0.9), errMax: errs[errs.length - 1], exMed: q(exs, 0.5), exMax: exs[exs.length - 1],
    movePaint: { n: mp.length, med: q(mp, 0.5), p90: q(mp, 0.9), max: mp[mp.length - 1] },
    paintsPerS: durS && d0 ? +(R.paints.filter((p) => p[2] === 1 && p[0] >= d0[0] && p[0] <= dN[0]).length / durS).toFixed(1) : null, relPaint: R.paints.filter((p) => p[2] === 0).slice(-1)[0],
    frameIv: { med: q(ivs, 0.5), p90: q(ivs, 0.9), max: ivs[ivs.length - 1] }, slowFrames: ivs.filter((v) => v > 20).length,
    scales: [...new Set(R.paints.filter((p) => p[2] === 1).map((p) => p[4]))],
    long: R.long.length, longMax: R.long.reduce((m, l) => Math.max(m, l[1]), 0), backwards, rateJumps }));
};
