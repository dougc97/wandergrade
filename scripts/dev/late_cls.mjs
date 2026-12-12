// late_cls.mjs — layout shift when a guide's data arrives late (an API answer slower than the rest: the server's
// own cold or filling cache). Local servers only.
//   L_BASE=http://127.0.0.1:12880 L_SLUG=japan L_ISO=JP L_MODE=inapp|cold L_W=1280 \
//   L_LATE='flight-value|flights|flight-months' L_DELAY=4000 L_RUNS=2 CDP_TIMEOUT=58 node cdp.mjs ./late_cls.mjs
// inapp: the homepage (L_QS appended to its URL), settled, then openGuideFor(L_ISO): no server stand-ins for that
//   guide, and a homepage boot's own fetches (flight-value...) are held too, as a reader who opens a guide quickly
//   meets them. cold: /guide/<slug><L_QS> loaded directly.
// Every local /api/ request whose path matches the L_LATE regex is held L_DELAY ms before it goes on; the rest go
// straight through. Wikipedia/Wikimedia come from wikicache.mjs (one Fetch.enable for both: a second one replaced
// the photo patterns, and the cache then answered the /api/ requests itself, so nothing was held).
// L_SCROLL=chart: once the guide is open, the reader scrolls so the Best time chart is at the top of the screen
//   (what is under it is then on screen when late data lands). L_SEED='{"fx_origin":"GB"}': localStorage items set
//   before each run, as raw strings. L_DARK=1. L_SETTLE: ms to wait after the open (default L_DELAY + 3500).
// L_PRE (inapp): a JS expression run on the settled homepage just before the open, e.g. a wrong or stale
//   per-origin strip list (server.py _fare_strips, the #fareStrips block app.js reads on the first guide it draws):
//   L_PRE='(function(e){var j=JSON.parse(e.textContent);j.US+="PA";e.textContent=JSON.stringify(j)})(document.getElementById("fareStrips"))'
// Counted: layout shifts (no recent input) from the open (inapp) or the start (cold), with time, value and first
// sources, the grid foot's top (.guidegrid + hr) and #guideFx's top just after the open and at the end, and which
// requests were held. One JSON line per run, then SUMMARY with the median.
import { enableWikiCache } from './wikicache.mjs';
const E = process.env, BASE = E.L_BASE, SLUG = E.L_SLUG || 'japan', ISO = E.L_ISO || 'JP', MODE = E.L_MODE || 'inapp';
const W = +E.L_W || 1280, PHONE = W < 768, H = PHONE ? 844 : W < 900 ? 1024 : 900;
const LATE = E.L_LATE ? new RegExp(E.L_LATE) : null, DELAY = +E.L_DELAY || 0, RUNS = +E.L_RUNS || 2;
const SETTLE = +E.L_SETTLE || DELAY + 3500, QS = E.L_QS || '';
const SEED = E.L_SEED ? JSON.parse(E.L_SEED) : null;
export default async ({ send, on, evaluate, nav, sleep, scheme }) => {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(BASE || '')) { console.log('local servers only (L_BASE)'); return; }
  const held = [];
  await enableWikiCache(send, on, {
    patterns: [{ urlPattern: 'http://127.0.0.1:*/api/*' }],
    other: (d) => { const id = d.params.requestId, u = new URL(d.params.request.url);
      if (LATE && /^(127\.0\.0\.1|localhost)$/.test(u.hostname) && LATE.test(u.pathname)) {
        held.push(u.pathname); setTimeout(() => send('Fetch.continueRequest', { requestId: id }), DELAY);
      } else send('Fetch.continueRequest', { requestId: id }); },
  });
  await send('Network.enable');
  await send('Network.setBlockedURLs', { urls: ['*://*.wandergrade.com/*', '*://wandergrade.com/*', '*://*.onrender.com/*', '*://*.cloudflareinsights.com/*'] });
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: PHONE ? 3 : 2, mobile: PHONE });
  await send('Emulation.setTouchEmulationEnabled', PHONE ? { enabled: true, maxTouchPoints: 5 } : { enabled: false });
  if (PHONE) await send('Emulation.setUserAgentOverride', { userAgent: 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Mobile Safari/537.36' });
  await scheme(E.L_DARK === '1');
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `if (location.protocol.startsWith('http')) { window.__sh = [];
    var d = function (n) { if (!n) return '?'; if (n.id) return '#' + n.id; var c = (n.className && n.className.baseVal === undefined) ? String(n.className).split(' ')[0] : ''; return n.nodeName.toLowerCase() + (c ? '.' + c : ''); };
    new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { if (e.hadRecentInput) return;
      window.__sh.push([Math.round(e.startTime), +e.value.toFixed(5), (e.sources || []).slice(0, 3).map(function (s) { return d(s.node) + ' ' + Math.round(s.previousRect.top) + '>' + Math.round(s.currentRect.top); })]); }); })
      .observe({ type: 'layout-shift', buffered: true }); }` });
  const tops = `(function () { var t = function (q) { var e = document.querySelector(q); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null; };
    return { foot: t('.guidegrid + hr'), fx: t('#guideFx'), fares: t('#guideFares'), fm: (document.getElementById('tab-guide') || { getAttribute: function () {} }).getAttribute('data-fm') }; })()`;
  const vals = [];
  for (let run = 0; run < RUNS; run++) {
    held.length = 0;
    await nav('about:blank', 50);
    let t0 = 0;
    const first = MODE === 'inapp' ? BASE + '/' + QS : BASE + '/guide/' + SLUG + QS;
    if (SEED) {   // localStorage is per origin: open the origin once, seed, then the real load
      await nav(BASE + '/robots.txt', 50);
      await evaluate(`(function () { localStorage.clear(); var s = ${JSON.stringify(SEED)}; for (var k in s) localStorage.setItem(k, s[k]); return 1; })()`);
    }
    if (MODE === 'inapp') {
      await nav(first, 3500);
      await evaluate(`(async function () { await document.fonts.ready; return 1; })()`);
      if (E.L_PRE) await evaluate(`(function () { ${E.L_PRE}; return 1; })()`);
      t0 = await evaluate(`(function () { var t = performance.now(); openGuideFor(${JSON.stringify(ISO)}); return t; })()`);
    } else await nav(first, 0);
    await sleep(300);
    if (E.L_SCROLL === 'chart') {
      await evaluate(`(function () { var b = document.getElementById('bestDetail'); if (b) scrollTo(0, b.getBoundingClientRect().top + scrollY - 8); return 1; })()`);
      await sleep(120);
    }
    const a = await evaluate(tops);
    await sleep(SETTLE);
    const z = await evaluate(tops);
    const r = await evaluate(`(function () { return { sh: window.__sh, url: location.pathname }; })()`);
    const after = (r.sh || []).filter((s) => s[0] >= t0);
    const cls = +after.reduce((s, x) => s + x[1], 0).toFixed(5);
    vals.push(cls);
    console.log(JSON.stringify({ slug: SLUG, mode: MODE, w: W, late: E.L_LATE || '', delay: DELAY, scroll: E.L_SCROLL || '', run, cls,
      n: after.length, at: a, end: z, held: [...new Set(held)], url: r.url, shifts: after.slice(0, 6).map((s) => [s[0] - Math.round(t0), s[1], s[2]]) }));
  }
  vals.sort((x, y) => x - y);
  console.log(`SUMMARY ${BASE.slice(-5)} ${SLUG} ${MODE} @${W} late=${E.L_LATE || '-'}/${DELAY} scroll=${E.L_SCROLL || '-'} median ${vals[Math.floor(vals.length / 2)]} runs ${vals.join(',')}`);
};
