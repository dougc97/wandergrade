// boot_nav.mjs — where a reader ends up when they navigate while the page is still booting (init() waits for
// /api/rates and the rest before it opens the landing's tab), and what Back does then. Local servers only.
//   N_BASE=http://127.0.0.1:12890 N_PATH='/' N_FLOW=postcard N_LATE=rates N_DELAY=8000 N_W=1280 \
//   N_BACK=1 CDP_TIMEOUT=58 node cdp.mjs ./boot_nav.mjs
// N_FLOW, REAL input (CDP Input.dispatchMouseEvent at the element's centre, scrolled into view first) N_AT ms
//   (default 1500) after app.js has run, so before the held data lands:
//   postcard     a click on the first Top Picks row's name (#topCards a.destlink: it opens the row's postcard),
//                then on the postcard's "Full guide →" (a.pcguide)
//   tab:<name>   the #tabs button data-tab=<name> (value, guide, trip, visited, data)
//   dm:<mode>    the Data tab's sub-view button (#dataMode button data-dm=<mode>)
//   home         the masthead (.homelink)
//   none         no input: the landing as the boot draws it, for comparing trees
//   Several, comma-separated, N_GAP ms apart (default 900): tab:value,tab:guide = left and come back.
// N_LATE: a regex on local /api/ paths held N_DELAY ms (rates = /api/rates and ?base=; '.' = every /api/ call).
// N_FILES: the same for the local .json files (e.g. 'activities|visa-passport': what the guide's first build
//   waits for after the rates, so the boot's own open of a /guide/ page is still on its way at N_AT).
//   Wikipedia/Wikimedia come from wikicache.mjs (WC_DIR). N_SETTLE: ms to wait once the boot is done (appReady)
//   before the reading (default 2500).
// N_BACK=1: then history.back(), and the same reading 2.5 s later (location about:blank = Back left the site).
// One JSON line per run: tabs = every html[data-tab] value in order (the head script's first), hist = every
// history.pushState/replaceState the page made ([ms, push|replace, path+query]), and at the end (and after
// Back): the visible .tab, html[data-tab], the active tab button, location, history.length, document.title,
// the guide on show (ccGuideIso) and its 💰 line (#guideCost: live, or "[snapshot]", the dated line drawn while
// the rates were out), the Top Picks rows (#topCards tr[data-iso]), the guide's AI panel (ai: open with its
// prompt, wait: its room held unseen, off) and the layout shifts without recent input from the first click on (cls).
import { enableWikiCache } from './wikicache.mjs';
const E = process.env, BASE = E.N_BASE, PATH = E.N_PATH || '/', FLOW = E.N_FLOW || 'none';
const W = +E.N_W || 1280, PHONE = W < 768, H = PHONE ? 844 : W < 900 ? 1024 : 900;
const LATE = E.N_LATE ? new RegExp(E.N_LATE) : null, DELAY = +E.N_DELAY || 0, AT = +E.N_AT || 1500;
const FILES = E.N_FILES ? new RegExp(E.N_FILES) : null, GAP = +E.N_GAP || 900;
const SETTLE = +E.N_SETTLE || 2500, T0 = Date.now(), steps = [], log = (m) => { const t = ((Date.now() - T0) / 1000).toFixed(1); steps.push(m.split(' ')[0] + '@' + t); if (E.N_DEBUG) console.log(t + 's ' + m); };
export default async ({ send, on, evaluate, nav, sleep }) => {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(BASE || '')) { console.log('local servers only (N_BASE)'); return; }
  const held = [];
  await enableWikiCache(send, on, {
    patterns: [{ urlPattern: 'http://127.0.0.1:*/api/*' }].concat(FILES ? [{ urlPattern: 'http://127.0.0.1:*/*.json*' }] : []),
    other: (d) => { const id = d.params.requestId, u = new URL(d.params.request.url);
      const hold = /^\/api\//.test(u.pathname) ? LATE : FILES;
      if (hold && /^(127\.0\.0\.1|localhost)$/.test(u.hostname) && hold.test(u.pathname)) {
        held.push(u.pathname); setTimeout(() => send('Fetch.continueRequest', { requestId: id }), DELAY);
      } else send('Fetch.continueRequest', { requestId: id }); },
  });
  await send('Network.enable');
  await send('Network.setBlockedURLs', { urls: ['*://*.wandergrade.com/*', '*://wandergrade.com/*', '*://*.onrender.com/*', '*://*.cloudflareinsights.com/*'] });
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: PHONE ? 3 : 2, mobile: PHONE });
  await send('Emulation.setTouchEmulationEnabled', PHONE ? { enabled: true, maxTouchPoints: 5 } : { enabled: false });
  if (PHONE) await send('Emulation.setUserAgentOverride', { userAgent: 'Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0 Mobile Safari/537.36' });
  // Before any page script: the data-tab sequence (the head script sets the first), the history calls, the shifts.
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `if (location.protocol.startsWith('http')) {
    window.__nv = { tabs: [], hist: [], sh: [], t0: 0 };
    // On the document, not <html>: it doesn't exist yet when this runs.
    new MutationObserver(function () { var R = document.documentElement, t = R && R.getAttribute('data-tab'), a = window.__nv.tabs;
      if (t && a[a.length - 1] !== t) a.push(t); }).observe(document, { attributes: true, subtree: true, attributeFilter: ['data-tab'] });
    ['pushState', 'replaceState'].forEach(function (k) { var f = History.prototype[k];
      History.prototype[k] = function (s, u, url) { window.__nv.hist.push([Math.round(performance.now()), k === 'pushState' ? 'push' : 'replace', String(url || '').replace(location.origin, '')]);
        return f.apply(this, arguments); }; });
    new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { if (e.hadRecentInput) return;
      window.__nv.sh.push([Math.round(e.startTime), +e.value.toFixed(5)]); }); }).observe({ type: 'layout-shift', buffered: true }); }` });
  const read = `(function () { var R = document.documentElement, v = [].filter.call(document.querySelectorAll('.tab'), function (s) { return getComputedStyle(s).display !== 'none'; }).map(function (s) { return s.id; });
    var b = document.querySelector('#tabs button.active'), nv = window.__nv || { tabs: [], hist: [], sh: [] };
    var gi = null; try { gi = ccGuideIso; } catch (e) {}
    var rd = null; try { rd = appReady; } catch (e) {}
    var gc = document.getElementById('guideCost'), gt = gc && gc.querySelector('[data-tip]');
    var ap = document.getElementById('guideAIPanel');
    var ai = !ap ? null : ap.hasAttribute('data-wait') ? 'wait' : !ap.hidden && ap.querySelector('textarea') ? 'open' : 'off';
    var cost = gc && !gc.hidden ? gc.textContent.replace(/\s+/g, ' ').trim().slice(0, 60) + (gt && /didn't load/.test(gt.getAttribute('data-tip')) ? ' [snapshot]' : '') : null;
    return { visible: v.join(','), dataTab: R.getAttribute('data-tab'), dm: R.getAttribute('data-dm'), btn: b ? b.dataset.tab : null,
      loc: location.href.replace(location.origin, ''), hlen: history.length, title: document.title.slice(0, 60), guide: gi, ready: rd, cost: cost, ai: ai, rows: document.querySelectorAll('#topCards tr[data-iso]').length,
      tabs: nv.tabs.slice(), hist: nv.hist.slice(), cls: +nv.sh.filter(function (s) { return s[0] >= nv.t0; }).reduce(function (a, s) { return a + s[1]; }, 0).toFixed(4) }; })()`;
  // A real click: scrolled into view (block centre), then pressed and released at its centre.
  const click = async (sel) => {
    const r = await evaluate(`(function () { var e = document.querySelector(${JSON.stringify(sel)}); if (!e) return null;
      e.scrollIntoView({ block: 'center' }); var b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; })()`);
    if (!r || r.EXC) return false;
    await sleep(80);
    const p = { x: r.x, y: r.y, button: 'left', clickCount: 1 };
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: r.x, y: r.y });
    await send('Input.dispatchMouseEvent', { type: 'mousePressed', ...p });
    await send('Input.dispatchMouseEvent', { type: 'mouseReleased', ...p });
    return true;
  };
  await nav('about:blank', 50);
  held.length = 0;
  // No waiting for load: the boot is what is being raced. nav() returns at the load event, which with the rates
  // held comes long before appReady.
  log('nav');
  await nav(BASE + PATH, 0);
  log('loaded');
  for (let i = 0; i < 100; i++) { if (await evaluate(`typeof activateTab === 'function'`) === true) break; await sleep(50); }
  await sleep(AT);
  const before = await evaluate(read);
  log('acting');
  const did = [];
  await evaluate(`(function () { window.__nv.t0 = performance.now(); return 1; })()`);
  for (const [i, step] of FLOW.split(',').entries()) {
    if (i) await sleep(GAP);
    if (step === 'postcard') {
      did.push(['row', await click('#topCards a.destlink')]);
      await sleep(700);
      did.push(['full guide', await click('tr.pcrow a.pcguide')]);
    } else if (step.startsWith('tab:')) did.push([step, await click(`#tabs button[data-tab="${step.slice(4)}"]`)]);
    else if (step.startsWith('dm:')) did.push([step, await click(`#dataMode button[data-dm="${step.slice(3)}"]`)]);
    else if (step === 'home') did.push([step, await click('.homelink')]);
  }
  await sleep(300);
  const justAfter = await evaluate(read);
  log('acted');
  for (let i = 0; i < 300; i++) {
    if (await evaluate(`(function () { try { return appReady; } catch (e) { return false; } })()`) === true) break;
    if (E.N_DEBUG && i % 20 === 0) log('waiting ' + JSON.stringify(await evaluate(`[location.href, document.readyState]`)) + ' held ' + held.join(' '));
    await sleep(100);
  }
  await sleep(SETTLE);
  log('ready');
  const end = await evaluate(read);
  let back = null;
  if (E.N_BACK === '1') {
    await evaluate(`(function () { history.back(); return 1; })()`);
    await sleep(2500);
    back = await evaluate(read);
    if (back && back.EXC) back = { loc: await evaluate('location.href') };
  }
  const brief = (r) => r && { visible: r.visible, dataTab: r.dataTab, dm: r.dm, btn: r.btn, loc: r.loc, hlen: r.hlen, guide: r.guide, title: r.title, ready: r.ready, cls: r.cls, cost: r.cost, ai: r.ai, rows: r.rows };
  console.log(JSON.stringify({ base: BASE.slice(-5), path: PATH, flow: FLOW, w: W, late: E.N_LATE || '', files: E.N_FILES || '', delay: DELAY, did,
    held: [...new Set(held)], steps: steps.filter((x) => !/^waiting/.test(x)), before: brief(before), justAfter: brief(justAfter), end: brief(end), tabs: end && end.tabs, hist: end && end.hist, back: brief(back) }));
};
