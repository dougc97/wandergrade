// pjs_widths.mjs — one headless run (B1-2 Task 12): the advance at 100 px of every character in the stay spots'
// names (public/stay-coords.json) plus " ·+…0123456789", in Plus Jakarta Sans 800 (the site's own self-hosted
// faces, /fonts/jakarta.css), written to scripts/geo/pjs800_widths.json. Tests only: test_stay_globe measures the
// labels with it (the page measures its own canvas text). Run again after stay-coords.json gains a new character.
//   PJS_BASE=http://127.0.0.1:12550 CDP_TIMEOUT=50 node cdp.mjs ./pjs_widths.mjs
// Only the local server answers (every other host refused and listed).
import fs from 'node:fs'; import { fileURLToPath } from 'node:url';

const BASE = process.env.PJS_BASE || 'http://127.0.0.1:11720';
const ROOT = fileURLToPath(new URL('../../', import.meta.url));
const OUT = ROOT + 'scripts/geo/pjs800_widths.json';
const FONT = '800 100px "Plus Jakarta Sans"';

export default async ({ send, on, evaluate, nav, errs }) => {
  const refused = new Set();
  on((d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const id = d.params.requestId, u = new URL(d.params.request.url);
    if (u.hostname === '127.0.0.1' || u.hostname === 'localhost') return send('Fetch.continueRequest', { requestId: id });
    refused.add(u.hostname); return send('Fetch.failRequest', { requestId: id, errorReason: 'BlockedByClient' });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const sc = JSON.parse(fs.readFileSync(ROOT + 'public/stay-coords.json', 'utf8'));
  const names = Object.values(sc).flatMap((v) => (Array.isArray(v) ? v : [])).map((s) => s && s.n || '').join('');
  const chars = [...new Set([...names, ...' ·+…0123456789'])].sort();
  await nav(`${BASE}/?cb=${Date.now()}`, 500);
  const r = await evaluate(`(async () => {
    const F = ${JSON.stringify(FONT)}, T = ${JSON.stringify(chars.join(''))};
    const faces = await document.fonts.load(F, T);
    const x = document.createElement('canvas').getContext('2d');
    x.font = F; const w = {}; for (const ch of T) w[ch] = +x.measureText(ch).width.toFixed(3);
    const all = x.measureText(T).width;
    x.font = '800 100px serif'; const serif = x.measureText(T).width;
    return { faces: faces.length, check: document.fonts.check(F, T), w, all, serif };
  })()`);
  const ok = r && r.w && r.check && r.faces > 0 && chars.every((c) => r.w[c] > 0) && Math.abs(r.all - r.serif) > 50;
  console.log(`chars ${chars.length}, faces ${r && r.faces}, check ${r && r.check}, all ${r && r.all && r.all.toFixed(1)} vs serif ${r && r.serif && r.serif.toFixed(1)}`);
  if (ok) {
    const w = {}; for (const c of chars) w[c] = r.w[c];
    fs.writeFileSync(OUT, JSON.stringify({ font: FONT, px: 100, chars: chars.length, w }, null, 1) + '\n');
    console.log('wrote ' + OUT);
  }
  console.log(`${ok ? 'PASS' : 'FAIL'} the face loaded and every character measured; refused hosts: ${[...refused].join(' ') || 'none'}; errors: ${errs.length}`);
};
