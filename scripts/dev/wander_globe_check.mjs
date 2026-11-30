// wander_globe_check.mjs — the Wander List's Map | 🌍 Globe view in a real browser (round 20).
// Usage (a LOCAL server only; accounts on, so "Save this map" shows over the map from 561px):
//   /usr/bin/python3 scripts/mock_upstash.py 8931 &
//   UPSTASH_REDIS_REST_URL=http://127.0.0.1:8931 UPSTASH_REDIS_REST_TOKEN=mock RESEND_API_KEY=mock FX_PUBLIC=1 \
//     /usr/bin/python3 server.py 8950 &
//   WG_BASE=http://127.0.0.1:8950 WG_CASE=switch WG_W=390 CDP_TIMEOUT=50 node cdp.mjs ./wander_globe_check.mjs
// WG_W     viewport width (<=560 runs as a phone: touch, phone UA, 2x)     WG_DARK=1  dark theme (default light)
// WG_SHOT=1  switch: screenshots of Map and Globe view to scripts/dev/shots/wg-<view>-<W>-<theme>.png
// WG_SEED  JSON object of localStorage set before the first load (string values stored as they are,
//          anything else JSON.stringify'd); default: 34 been + 3 want to go. Kept across this run's
//          reloads (seeded once per tab), except in prepaint, which is cold every load.
// WG_CASE
//   switch         press Globe: the box is min(width, 480) tall, the flat svg and ＋/－ hidden, ⛶/⌂ and
//                  "Save this map" where they were, html[data-wlv] and wg_wlview set; reload: still Globe;
//                  press Map: today's box back, attribute and key gone.
//   switch_zoomed  a continent chip zooms the map, then Globe and Map are pressed with 4px of pointer
//                  movement between down and up: each press switches; then a pan of the zoomed flat map
//                  and a press on Globe: it still switches (a pan's leftover click guard can't eat it).
//   prepaint       wg_wlview=globe seeded, cold, a slow link (150 ms, 1.6 Mbps): the first paint (app.js
//                  blocked) has #visitedMap at its final height; no layout shift from the map box, and CLS
//                  not worse than WG_REF (the base tree's server) with the same seed (0 where the base's is 0).
// Prints PASS/FAIL lines; the cdp.mjs errors list must be empty too.
const LIST = ["AR","AT","BS","BO","BA","BR","CA","CL","CN","CO","CZ","DO","GB-ENG","FR","DE","GR","GT","HU","IS","IT",
  "JP","MX","MA","PE","PL","PT","PR","SK","ES","SE","CH","TH","US","VN"];
const WANT = ["NZ", "KE", "PE"];
export default async ({ send, evaluate, setSize, scheme, nav, sleep, errs, shot }) => {
  const base = process.env.WG_BASE || 'http://127.0.0.1:8950', W = +(process.env.WG_W || 1280), phone = W <= 560;
  const kase = process.env.WG_CASE || 'switch', dark = process.env.WG_DARK === '1';
  const seedObj = process.env.WG_SEED ? JSON.parse(process.env.WG_SEED) : { fx_visited: LIST, fx_wishlist: WANT };
  const results = [];
  const ok = (c, m) => { results.push(!!c); console.log((c ? '  PASS  ' : '  FAIL  ') + m); };
  const url = (b = base) => b + '/?tab=visited&cb=' + Date.now();
  await setSize(W, phone ? 844 : 900, phone);
  await scheme(dark);
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  const seedJs = Object.entries(seedObj).map(([k, v]) =>
    `localStorage.setItem(${JSON.stringify(k)}, ${JSON.stringify(typeof v === 'string' ? v : JSON.stringify(v))});`).join(' ');
  const cold = kase === 'prepaint';
  await send('Page.addScriptToEvaluateOnNewDocument', { source: cold
    ? `try { localStorage.clear(); ${seedJs} } catch (e) {}`
    : `try { if (!sessionStorage.getItem('__wgseeded')) { localStorage.clear(); ${seedJs} sessionStorage.setItem('__wgseeded', '1'); } } catch (e) {}` });

  const ready = async () => {
    for (let i = 0; i < 60; i++) {
      const r = await evaluate(`(function(){ return !!(document.querySelector('#visitedMap > svg') && document.querySelector('#visitedMap .wlview')); })()`);
      if (r === true) return true;
      await sleep(200);
    }
    return false;
  };
  const geo = `(function(){ const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect();
      return { t: +b.top.toFixed(1), b: +b.bottom.toFixed(1), l: +b.left.toFixed(1), r: +b.right.toFixed(1), h: +b.height.toFixed(1), w: +b.width.toFixed(1) }; };
    const map = document.getElementById('visitedMap'), svg = map && map.querySelector(':scope > svg');
    const z = (k) => map && map.querySelector('.mapzoom [data-z="' + k + '"]');
    const ui = map && map.querySelector('.wlview'), bs = ui ? [...ui.querySelectorAll('[role="radio"]')] : [];
    let key = null; try { key = localStorage.getItem('wg_wlview'); } catch (e) {}
    return { map: r(map), svgDisp: svg && getComputedStyle(svg).display, zin: z('in') && getComputedStyle(z('in')).display,
      zout: z('out') && getComputedStyle(z('out')).display, fs: r(z('fs')), reset: r(z('reset')), zoom: r(map && map.querySelector('.mapzoom')),
      vsave: (function(){ const s = document.getElementById('visitedSaveRow'); return s && getComputedStyle(s).display !== 'none' ? r(s) : null; })(),
      wl: r(ui), inMap: !!ui && ui.parentElement === map, btns: bs.map((b) => ({ v: b.dataset.v, checked: b.getAttribute('aria-checked'), tab: b.getAttribute('tabindex'), r: r(b) })),
      attr: document.documentElement.getAttribute('data-wlv'), key, zoomed: !!map && map.classList.contains('zoomed'),
      zx: map && map._zoom ? +map._zoom.x.toFixed(1) : null, y: Math.round(scrollY) }; })()`;
  const same = (a, b) => (!a && !b) || (a && b && Math.abs(a.t - b.t) < 0.6 && Math.abs(a.l - b.l) < 0.6 && Math.abs(a.h - b.h) < 0.6 && Math.abs(a.w - b.w) < 0.6);
  const checked = (g) => ((g.btns || []).find((b) => b.checked === 'true') || {}).v;
  const centre = (g, v) => { const b = (g.btns || []).find((x) => x.v === v); return b ? [Math.round(b.r.l + b.r.w / 2), Math.round(b.r.t + b.r.h / 2)] : null; };
  // A real press: mouse at desktop widths, touch on a phone; dx px of movement between down and up.
  const press = async (x, y, dx = 0) => {
    if (phone) {
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
      if (dx) { await sleep(30); await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x + dx, y }] }); }
      await sleep(30);
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    } else {
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
      if (dx) await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: x + dx, y, button: 'left', buttons: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: x + dx, y, button: 'left', buttons: 0, clickCount: 1 });
    }
    await sleep(450);
  };
  // A drag across the map (a pan once it is zoomed).
  const drag = async (x, y, dx) => {
    const steps = 8;
    if (phone) {
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
      for (let i = 1; i <= steps; i++) { await sleep(16); await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x + dx * i / steps, y }] }); }
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    } else {
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
      for (let i = 1; i <= steps; i++) { await sleep(16); await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: x + dx * i / steps, y, button: 'left', buttons: 1 }); }
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: x + dx, y, button: 'left', buttons: 0, clickCount: 1 });
    }
    await sleep(450);
  };
  const mapInView = async () => { await evaluate(`(function(){ const m = document.getElementById('visitedMap'); window.scrollTo(0, Math.max(0, scrollY + m.getBoundingClientRect().top - 120)); return 1; })()`); await sleep(300); };
  const tag = `${kase}, ${W}px, ${dark ? 'dark' : 'light'}`;

  if (kase === 'switch') {
    await nav(url(), 2500);
    ok(await ready(), 'the map and its switch are drawn');
    await mapInView();
    const a = await evaluate(geo);
    if (!a || a.EXC) { ok(false, 'geometry ' + JSON.stringify(a)); return; }
    ok(a.attr === null && a.key === null && checked(a) === 'map' && a.inMap && a.svgDisp === 'block',
       `Map by default: no data-wlv, no wg_wlview, Map checked, the switch inside #visitedMap (${a.attr}, ${a.key}, ${checked(a)}, ${a.inMap})`);
    ok(a.btns.every((b) => b.r.h >= 24 && b.r.w >= 24), 'both buttons at least 24x24 ' + JSON.stringify(a.btns.map((b) => [b.r.w, b.r.h])));
    // where it sits: phones top right, just left of ⌂/⛶; from 561px at the bottom of the box
    if (phone) ok(Math.abs(a.wl.t - a.map.t - 10) < 0.6 && Math.abs(a.map.r - a.wl.r - 50) < 0.6 && a.wl.r <= a.zoom.l - 7.5,
                  `phone: top 10px, right 50px, 8px left of the zoom column (top +${(a.wl.t - a.map.t).toFixed(1)}, right ${(a.map.r - a.wl.r).toFixed(1)}, gap ${(a.zoom.l - a.wl.r).toFixed(1)})`);
    else ok(Math.abs(a.map.b - a.wl.b - 10) < 0.6 && Math.abs((a.wl.l + a.wl.r) / 2 - (a.map.l + 0.444 * a.map.w)) < 1
            && (!a.vsave || a.vsave.b <= a.wl.t || a.vsave.t >= a.wl.b),
            `from 561px: bottom 10px, centred at 44.4% of the box, clear of "Save this map" (bottom ${(a.map.b - a.wl.b).toFixed(1)}, centre ${((a.wl.l + a.wl.r) / 2 - a.map.l).toFixed(1)} of ${a.map.w})`);
    const th = dark ? 'dark' : 'light';
    if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-map-${W}-${th}`));
    const p = centre(a, 'globe');
    await press(p[0], p[1]);
    const b = await evaluate(geo);
    if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-globe-${W}-${th}`));
    ok(b.attr === 'globe' && b.key === 'globe' && checked(b) === 'globe' && b.btns.find((x) => x.v === 'globe').tab === '0',
       `pressed Globe: data-wlv ${b.attr}, wg_wlview ${b.key}, ${checked(b)} checked and the Tab stop`);
    ok(Math.abs(b.map.h - Math.min(b.map.w, 480)) < 0.6, `Globe box: ${b.map.h}px tall for ${b.map.w}px wide (want ${Math.min(b.map.w, 480)})`);
    ok(b.svgDisp === 'none' && b.zin === 'none' && b.zout === 'none', `the flat svg and ＋/－ hidden (${b.svgDisp}, ${b.zin}, ${b.zout})`);
    ok(same(a.fs, b.fs) && same(a.vsave, b.vsave) && Math.abs(a.map.t - b.map.t) < 0.6,
       `⛶ and "Save this map" where they were (fs ${JSON.stringify(a.fs)} -> ${JSON.stringify(b.fs)}, vsave ${JSON.stringify(a.vsave)} -> ${JSON.stringify(b.vsave)})`);
    // ⌂ stays, right under ⛶ (32px + the 6px gap): where it already was below 761px (＋/－ hidden there in
    // both views); from 761px it moves up into the slot ＋/－ leave, as on a phone.
    ok(b.reset && Math.abs(b.reset.t - b.fs.t - 38) < 0.6 && Math.abs(b.reset.l - b.fs.l) < 0.6 && (W > 760 || same(a.reset, b.reset)),
       `⌂ right under ⛶ (+${b.reset && (b.reset.t - b.fs.t).toFixed(1)}px; Map view +${a.reset && (a.reset.t - a.fs.t).toFixed(1)}px)`);
    if (!phone) ok(Math.abs(b.map.b - b.wl.b - 10) < 0.6, `Globe view: the switch still 10px above the box's bottom (${(b.map.b - b.wl.b).toFixed(1)})`);
    else ok(same(a.wl, b.wl), 'phone: the switch where it was (top right)');
    await nav(url(), 2500);
    ok(await ready(), 'reloaded');
    await mapInView();
    const c = await evaluate(geo);
    ok(c.attr === 'globe' && checked(c) === 'globe' && Math.abs(c.map.h - Math.min(c.map.w, 480)) < 0.6 && c.svgDisp === 'none',
       `reload: still Globe (${c.attr}, ${checked(c)} checked, ${c.map.h}px tall, svg ${c.svgDisp})`);
    const q = centre(c, 'map');
    await press(q[0], q[1]);
    const d = await evaluate(geo);
    ok(d.attr === null && d.key === null && checked(d) === 'map' && Math.abs(d.map.h - a.map.h) < 0.6 && d.svgDisp === 'block'
       && d.zin === a.zin && d.zout === a.zout,
       `pressed Map: today's box back (${d.map.h}px, was ${a.map.h}), svg ${d.svgDisp}, ＋/－ ${d.zin}/${d.zout}, data-wlv ${d.attr}, key ${d.key}`);
  } else if (kase === 'switch_zoomed') {
    await nav(url(), 2500);
    ok(await ready(), 'the map and its switch are drawn');
    // a continent chip zooms the flat map (Europe: 15 of the 34 marks)
    const chip = await evaluate(`(function(){ const c = document.querySelector('#visitedStats .contchip[data-cont="EU"]') || document.querySelector('#visitedStats .contchip:not(.clear)');
      if (!c) return null; c.click(); return c.dataset.cont; })()`);
    await sleep(900);
    await mapInView();
    const a = await evaluate(geo);
    ok(chip && a.zoomed, `a continent chip (${chip}) zoomed the flat map (zoomed ${a.zoomed})`);
    let p = centre(a, 'globe');
    await press(p[0], p[1], 4);
    const b = await evaluate(geo);
    ok(b.attr === 'globe' && checked(b) === 'globe', `zoomed: Globe pressed with 4px of movement switches (${b.attr}, ${checked(b)})`);
    p = centre(b, 'map');
    await press(p[0], p[1], 4);
    const c = await evaluate(geo);
    ok(c.attr === null && checked(c) === 'map' && c.zoomed, `zoomed: Map pressed the same way switches back (${c.attr}, ${checked(c)}), still zoomed`);
    // a pan of the zoomed flat map, then a plain press on Globe. WG_NORELEASE=1 takes wlgRelease off first,
    // to show it is what keeps that click (the last two lines then FAIL).
    if (process.env.WG_NORELEASE === '1') await evaluate(`(function(){ const m = document.getElementById('visitedMap');
      m.removeEventListener('pointerup', wlgRelease, true); m.removeEventListener('pointercancel', wlgRelease, true); return 1; })()`);
    const mx = Math.round(c.map.l + c.map.w * 0.5), my = Math.round(c.map.t + c.map.h * 0.55);
    await drag(mx, my, -60);
    const d = await evaluate(geo);
    ok(d.zx !== null && Math.abs(d.zx - c.zx) > 1, `the flat map panned (${c.zx} -> ${d.zx})`);
    p = centre(d, 'globe');
    await press(p[0], p[1]);
    const e = await evaluate(geo);
    ok(e.attr === 'globe' && checked(e) === 'globe', `after a pan, a press on Globe still switches (${e.attr}, ${checked(e)})`);
    p = centre(e, 'map');
    await press(p[0], p[1]);
    const f = await evaluate(geo);
    ok(f.attr === null && checked(f) === 'map', `and Map back (${f.attr}, ${checked(f)})`);
  } else if (kase === 'prepaint') {
    const ref = process.env.WG_REF;
    await send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 1600 * 1000 / 8, uploadThroughput: 1600 * 1000 / 8 });
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `window.__cls = 0; window.__shifts = []; new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) { window.__cls += e.value; window.__shifts.push({ t: Math.round(e.startTime), v: +e.value.toFixed(4), src: (e.sources || []).map((s) => (s.node && (s.node.id ? '#' + s.node.id : s.node.tagName + '.' + (s.node.className || ''))) || '?').slice(0, 3) }); } }).observe({ type: 'layout-shift', buffered: true });` });
    const mapH = `(function(){ const m = document.getElementById('visitedMap'); const b = m && m.getBoundingClientRect();
      return { h: b ? +b.height.toFixed(1) : null, w: b ? +b.width.toFixed(1) : null, t: b ? +b.top.toFixed(1) : null, attr: document.documentElement.getAttribute('data-wlv'),
               cls: +(window.__cls || 0).toFixed(4), shifts: window.__shifts || [], svg: !!(m && m.querySelector(':scope > svg')) }; })()`;
    // first paint: app.js blocked, so only the served page, its CSS and the head script
    await send('Network.setBlockedURLs', { urls: ['*/app.js*'] });
    await nav(url(), 1500);
    const first = await evaluate(mapH);
    await send('Network.setBlockedURLs', { urls: [] });
    await nav(url(), 4000);
    await ready();
    const fin = await evaluate(mapH);
    ok(first && first.attr === 'globe' && fin.attr === 'globe', `wg_wlview=globe: html[data-wlv] set at first paint (${first && first.attr})`);
    ok(first && Math.abs(first.h - fin.h) < 0.6 && Math.abs(fin.h - Math.min(fin.w, 480)) < 0.6 && fin.svg,
       `#visitedMap at first paint ${first && first.h}px = drawn ${fin.h}px (= min(${fin.w}, 480))`);
    let refCls = null;
    if (ref) {
      await nav(url(ref), 4000);
      await sleep(500);
      const r = await evaluate(mapH);
      refCls = r ? r.cls : null;
      console.log('  base: ' + JSON.stringify({ cls: r && r.cls, h: r && r.h, shifts: r && r.shifts }));
    }
    console.log('  tip: ' + JSON.stringify({ cls: fin.cls, shifts: fin.shifts }));
    // The globe box itself never shifts; what the base tree shifts (the stats and chips filling in under a
    // long list move #subscribe) may remain, never more than the base's.
    const own = fin.shifts.filter((x) => x.src.some((n) => /visitedMap|vmapwrap|vrow|visitedStats|tab-visited/.test(n)));
    ok(own.length === 0 && (refCls === null ? fin.cls === 0 : fin.cls <= refCls) && (refCls !== 0 || fin.cls === 0),
       `CLS ${fin.cls}, none from the map box (base with the same seed: ${refCls})`);
  } else {
    ok(false, 'unknown WG_CASE ' + kase);
  }
  const passed = results.filter(Boolean).length;
  console.log(`${passed}/${results.length} passed (${tag})${errs.length ? ' — console errors below' : ''}`);
};
