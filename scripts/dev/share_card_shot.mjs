// share_card_shot.mjs — the Wander List story card as 📸 Share makes it, saved as a PNG (round 29: the globe
// card's pins, before and after). Drives the page (Wander List tab, the view seeded), then calls
// downloadVisitedImage itself with the share sheet off and the download link caught, so the card is the real
// export's: the same SVG, the globes from 'lo' and 'mid' as the real one asks for them, the flags; the PNG Blob
// it makes is kept as it gets its URL (the page's CSP refuses fetch() of a blob: URL) and written out.
// Usage (a LOCAL server only; one Chrome at a time):
//   SC_BASE=http://127.0.0.1:12895 SC_VIEW=globe SC_OUT=/abs/card.png CDP_TIMEOUT=58 node cdp.mjs ./share_card_shot.mjs
//   SC_VIEW   globe | map (the Wander List's view when the card is made)       SC_ORIENT  story (default) | landscape
//   SC_BEEN   comma list of Been codes (default Doug's 34)                       SC_WANT    comma list of Want codes (default none)
//   SC_OUT    where the PNG goes (absolute)                                      WC_DIR     the Wikimedia disk cache (wikicache.mjs)
//   SC_GHOST=1  (globe) also <SC_OUT less .png>-ghost.png: the card with the pins wlgSharePins left off drawn on it
//             as the kept ones are (what a looser rule would show: the rim and far-side cases, round 29)
// Prints one JSON line: { file, name, w, h, bytes, been, want, view, refused, pins } — pins: wlgSharePins' answer
// when the page has it (each Been place's globe, its point and its angle from that globe's centre, whether it is
// its dot's or walked onto its own land, or why it has none). The card prints location.host at its foot, so two servers' cards differ there (the port's digits).
// Only 127.0.0.1 answers; Wikipedia/Wikimedia from the disk cache; any other host refused.
import fs from 'node:fs';
import { enableWikiCache } from './wikicache.mjs';
const DOUG = ['AR', 'AT', 'BS', 'BO', 'BA', 'BR', 'CA', 'CL', 'CN', 'CO', 'CZ', 'DO', 'GB-ENG', 'FR', 'DE', 'GR', 'GT', 'HU', 'IS', 'IT',
  'JP', 'MX', 'MA', 'PE', 'PL', 'PT', 'PR', 'SK', 'ES', 'SE', 'CH', 'TH', 'US', 'VN'];
const list = (s, d) => (s === undefined ? d : s.split(',').map((x) => x.trim()).filter(Boolean));
export default async ({ send, on, evaluate, nav, sleep, errs }) => {
  const base = process.env.SC_BASE, out = process.env.SC_OUT, view = process.env.SC_VIEW || 'globe', orient = process.env.SC_ORIENT || 'story';
  if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base) || !out) { console.log('SC_BASE (a 127.0.0.1 server) and SC_OUT are required'); return; }
  const been = list(process.env.SC_BEEN, DOUG), want = list(process.env.SC_WANT, []);
  let wiki = null;
  await enableWikiCache((m, p) => (m === 'Fetch.enable' ? Promise.resolve() : send(m, p)), (fn) => { wiki = fn; });
  const refused = new Set();
  on(async (d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const id = d.params.requestId, u = new URL(d.params.request.url);
    if (/wikipedia\.org$|wikimedia\.org$/.test(u.hostname)) return wiki(d);
    if (u.hostname !== '127.0.0.1') { refused.add(u.hostname); return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' }); }
    return send('Fetch.continueRequest', { requestId: id });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
  const seed = { fx_visited: JSON.stringify(been), fx_wishlist: JSON.stringify(want) };
  if (view === 'globe') seed.wg_wlview = 'globe';
  const seedJs = Object.entries(seed).map(([k, v]) => `localStorage.setItem(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join(' ');
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.clear(); ${seedJs} } catch (e) {}` });
  await nav(base + '/?tab=visited&cb=' + Date.now(), 1500);
  for (let i = 0; i < 75; i++) {
    const r = await evaluate(`(function(){ return !!(document.querySelector('#visitedMap > svg') && document.querySelector('#visitedMap .wlview')) && typeof downloadVisitedImage === 'function'; })()`);
    if (r === true) break;
    await sleep(200);
  }
  const made = await evaluate(`(async function(){ navigator.canShare = () => false; window.__dl = null; window.__png = null;
    if (!window.__c0) { window.__c0 = URL.createObjectURL; URL.createObjectURL = function (b) { if (b && b.type === 'image/png') window.__png = b; return window.__c0.call(URL, b); }; }
    HTMLAnchorElement.prototype.click = function () { if (this.download) window.__dl = { name: this.download }; };
    await downloadVisitedImage(${JSON.stringify(orient)});
    return { name: window.__dl && window.__dl.name, view: typeof wlView === 'function' ? wlView() : null, been: visited.size, want: wishlist.size }; })()`);
  if (!made || made.EXC || !made.name) { console.log(JSON.stringify({ error: 'no card', made, refused: [...refused] })); return; }
  // the PNG back in pieces (one evaluate's answer kept under ~8 MB of base64)
  const size = await evaluate(`window.__png.size`), CH = 6 << 20, parts = [];
  for (let o = 0; o < size; o += CH) {
    const b64 = await evaluate(`(async function(){ const ab = await window.__png.slice(${o}, ${o + CH}).arrayBuffer(), u = new Uint8Array(ab);
      let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); })()`);
    parts.push(Buffer.from(b64, 'base64'));
  }
  const buf = Buffer.concat(parts);
  fs.writeFileSync(out, buf);
  const dim = await evaluate(`(async function(){ const b = await createImageBitmap(window.__png), r = [b.width, b.height]; b.close(); return r; })()`);
  const pins = await evaluate(`(function(){ if (typeof wlgSharePins !== 'function' || ${JSON.stringify(made.name)}.indexOf('-globe') < 0) return null;
    let cs = wlgShareSplit(); if (!cs.length) cs = [wlgCentre([], travelOrigin())]; return wlgSharePins(wlgShareLayout(cs)); })()`);
  if (process.env.SC_GHOST === '1' && pins) {
    const g64 = await evaluate(`(async function(){ const bmp = await createImageBitmap(window.__png), c = document.createElement('canvas');
      c.width = bmp.width; c.height = bmp.height; const x = c.getContext('2d'); x.drawImage(bmp, 0, 0); bmp.close(); x.scale(SHARE_SCALE, SHARE_SCALE);
      let cs = wlgShareSplit(); if (!cs.length) cs = [wlgCentre([], travelOrigin())];
      const body = new Path2D(SHARE_PIN_D);
      for (const p of wlgSharePins(wlgShareLayout(cs))) { if (!p.drop || p.x == null) continue;
        x.save(); x.translate(p.x, p.y); x.fillStyle = '#ff4d57'; x.fill(body); x.lineWidth = 0.8; x.miterLimit = 4; x.strokeStyle = '#0a0c10'; x.stroke(body);
        x.beginPath(); x.arc(0, -SHARE_PIN_HEAD, 2.6, 0, Math.PI * 2); x.fillStyle = '#fff'; x.fill(); x.restore(); }
      const b = await new Promise((r) => c.toBlob(r, 'image/png')); window.__ghost = b; return b.size; })()`);
    const gp = [];
    for (let o = 0; o < g64; o += 6 << 20) {
      const b64 = await evaluate(`(async function(){ const u = new Uint8Array(await window.__ghost.slice(${o}, ${o + (6 << 20)}).arrayBuffer());
        let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); })()`);
      gp.push(Buffer.from(b64, 'base64'));
    }
    fs.writeFileSync(out.replace(/\.png$/, '') + '-ghost.png', Buffer.concat(gp));
  }
  console.log(JSON.stringify({ file: out, name: made.name, w: dim[0], h: dim[1], bytes: buf.length, been: made.been, want: made.want, view: made.view, refused: [...refused], pins }));
};
