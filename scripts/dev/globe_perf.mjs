// globe_perf.mjs — how long one small-globe frame takes (globeDraw, app.js's small-globes section) at the
// Wander List globe's sizes and the Where to stay box, under CPU throttle: the perf spike behind the
// Wander List globe's move scale and idle-spin density (rounds 17 + 20 plan, Task 0; again in Tasks 7, 11).
//   GP_BOX=726x480 GP_BASE=http://127.0.0.1:11720 CDP_TIMEOUT=50 node cdp.mjs ./globe_perf.mjs
// Env:
//   GP_BASE   the local server (never production: anything but 127.0.0.1/localhost is refused)
//   GP_BOX    one box per run (CSS px): 360x360 | 726x480 | 684x480 | 1280x800 (r 0.43·min(w,h), lon 0, lat 20)
//             | 565x300 (the stays box: r 260, lon 2.35, lat 46.6, highlight FR in both modes)
//   GP_CPU    Emulation.setCPUThrottlingRate (default 4), set after the page and world.geojson are in
//   GP_MODE   highlight (default: {highlight: the 34 countries below}) | colors (after Task 1: {colors: the same 34,
//             every 4th the Want orange [249,115,22], the rest the Been green [10,125,40]})
//   GP_S      scales to run (comma list; default 2,1.5,1,0.75). MOVE_SCALE / SPIN_SHARP need all four.
// Per scale s: a canvas of round(w·s) x round(h·s) device px, 2 warm-up frames, 30 frames turning lon by 1°, then one
// frame tilting lat by 5° (globeGeo rebuilds: latFrame). A frame is globeDraw plus a 1px getImageData, which flushes
// the canvas's deferred drawing (the drawImage and the gradients would otherwise land after the timer stops).
// Prints one JSON line per scale {box, s, med, p90, latFrame} (ms), then for 726x480 MOVE_SCALE=<largest s whose
// p90 <= 33 ms | NONE>, and for 360x360 and 726x480 SPIN_SHARP=<s=2 p90 <= 29 ms: half the 58.6 ms between 0.352°
// spin steps at 6°/s, so the spin never holds more than half the main thread>.
import { enableWikiCache } from './wikicache.mjs';

const BASE = process.env.GP_BASE || 'http://127.0.0.1:11720';
const CPU = +process.env.GP_CPU || 4;
const MODE = process.env.GP_MODE === 'colors' ? 'colors' : 'highlight';
const BOX = process.env.GP_BOX || '726x480';
const SCALES = (process.env.GP_S || '2,1.5,1,0.75').split(',').map(Number).filter((s) => s > 0);
const BOXES = {
  '360x360': { w: 360, h: 360 }, '726x480': { w: 726, h: 480 }, '684x480': { w: 684, h: 480 }, '1280x800': { w: 1280, h: 800 },
  '565x300': { w: 565, h: 300, r: 260, lon: 2.35, lat: 46.6, hl: 'FR' },
};
const H34 = 'US,CA,MX,BR,AR,CL,PE,CO,GB,FR,DE,IT,ES,PT,NL,BE,CH,AT,GR,TR,EG,MA,ZA,KE,IN,TH,VN,KH,JP,KR,CN,AU,NZ,SG'.split(',');

export default async ({ send, on, evaluate, nav, sleep, errs }) => {
  const host = new URL(BASE).hostname;
  if (host !== '127.0.0.1' && host !== 'localhost') { console.log('GP_BASE must be a local server, not ' + host); return; }
  const B = BOXES[BOX];
  if (!B) { console.log('GP_BOX must be one of ' + Object.keys(BOXES).join(' ')); return; }
  const box = { name: BOX, w: B.w, h: B.h, r: B.r || 0.43 * Math.min(B.w, B.h), lon: B.lon || 0, lat: B.lat != null ? B.lat : 20, hl: B.hl || null };

  // Only the local server answers; Wikipedia/Wikimedia from the disk cache; everything else refused.
  let wiki = null;
  await enableWikiCache((m, p) => (m === 'Fetch.enable' ? Promise.resolve() : send(m, p)), (fn) => { wiki = fn; });
  const refused = new Set();
  on(async (d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const id = d.params.requestId, u = new URL(d.params.request.url);
    if (/wikipedia\.org$|wikimedia\.org$/.test(u.hostname)) return wiki(d);
    if (u.hostname !== '127.0.0.1' && u.hostname !== 'localhost') { refused.add(u.hostname); return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' }); }
    return send('Fetch.continueRequest', { requestId: id });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });

  await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 2, mobile: false });
  await nav(`${BASE}/?tab=visited&cb=${Date.now()}`, 1500);
  const ready = await evaluate(`(async () => { await ensureWorld(); return !!globeMask() && typeof globeDraw === 'function'; })()`);
  if (ready !== true) { console.log('page not ready: ' + JSON.stringify(ready)); return; }
  await send('Emulation.setCPUThrottlingRate', { rate: CPU });

  const rows = {};
  for (const s of SCALES) {
    // Set up, then run frames in slices (each evaluate is capped at 20 s by cdp.mjs).
    const setup = await evaluate(`(() => {
      const B = ${JSON.stringify(box)}, s = ${s}, H34 = ${JSON.stringify(H34)};
      const opts = B.hl ? { highlight: new Set([B.hl]) }
        : ${JSON.stringify(MODE)} === 'colors' ? { colors: new Map(H34.map((i, k) => [i, k % 4 ? [10, 125, 40] : [249, 115, 22]])) }
        : { highlight: new Set(H34) };
      const cv = document.createElement('canvas');
      cv.width = Math.round(B.w * s); cv.height = Math.round(B.h * s);
      const ctx = cv.getContext('2d');
      const view = { lon: B.lon, lat: B.lat, r: B.r, cx: B.w / 2, cy: B.h / 2, w: B.w, h: B.h };
      const frame = () => { const t = performance.now(); globeDraw(cv, view, opts); ctx.getImageData(0, 0, 1, 1); return performance.now() - t; };
      window.__gp = { frame, view, ts: [], warm: 0, lat: null };
      return [cv.width, cv.height];
    })()`);
    if (!Array.isArray(setup)) { console.log('setup failed: ' + JSON.stringify(setup)); return; }
    let st = null;
    for (let k = 0; k < 40; k++) {
      st = await evaluate(`(() => {
        const g = window.__gp, t0 = performance.now();
        while (performance.now() - t0 < 6000) {
          if (g.warm < 2) { g.view.lon += 1; g.frame(); g.warm++; continue; }
          if (g.ts.length < 30) { g.view.lon += 1; g.ts.push(g.frame()); continue; }
          if (g.lat == null) { g.view.lat += 5; g.lat = g.frame(); }
          break;
        }
        return { done: g.lat != null, n: g.ts.length };
      })()`);
      if (!st || st.EXC || st.done) break;
    }
    if (!st || st.EXC || !st.done) { console.log('run failed at s=' + s + ': ' + JSON.stringify(st)); return; }
    const r = await evaluate(`(() => {
      const g = window.__gp, ts = g.ts.slice().sort((a, b) => a - b);
      const med = (ts[14] + ts[15]) / 2, p90 = ts[Math.ceil(0.9 * ts.length) - 1];
      return { box: ${JSON.stringify(BOX)}, s: ${s}, med: +med.toFixed(1), p90: +p90.toFixed(1), latFrame: +g.lat.toFixed(1) };
    })()`);
    rows[s] = r;
    console.log(JSON.stringify(r));
  }
  await send('Emulation.setCPUThrottlingRate', { rate: 1 });
  const all = [2, 1.5, 1, 0.75].every((s) => rows[s] && typeof rows[s].p90 === 'number');
  if (BOX === '726x480') {
    const ok = all ? [2, 1.5, 1, 0.75].filter((s) => rows[s].p90 <= 33) : [];
    console.log(all ? 'MOVE_SCALE=' + (ok.length ? ok[0] : 'NONE') : 'MOVE_SCALE needs all four scales');
  }
  if (BOX === '360x360' || BOX === '726x480') console.log(rows[2] ? 'SPIN_SHARP=' + (rows[2].p90 <= 29) : 'SPIN_SHARP needs s=2');
  console.log(`mode=${MODE} cpu=${CPU}x` + (refused.size ? ' refused: ' + [...refused].join(' ') : ''));
};
