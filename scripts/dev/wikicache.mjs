// wikicache.mjs — serve a page's Wikipedia/Wikimedia requests from a disk cache (for cdp.mjs scripts:
// enableWikiCache(send, on)), so repeated measurement loads don't hit Wikimedia: 2026-10-31 a few dozen
// cold guide loads got this machine 429s, and a 429'd hero collapses 320px — a shift that isn't the
// page's. A miss is fetched once, one at a time, with the dev User-Agent, and kept if it is a 200.
// WC_DIR (default <tmpdir>/wg-wikicache), WC_OFFLINE=1 (a miss answers 503 instead of fetching: warm the
// cache with one sequential run first, then run in parallel). Served responses skip the emulated slow
// link: photos arrive at local speed, the same for every tree compared.
//
// WC_FORM, the URL form the API's answers are served in:
//   new (the default): as Wikimedia answers today and as they were recorded. Since September 2026 every
//     thumb is on thumb.wikimedia.org (https://phabricator.wikimedia.org/T427465), originals stay on
//     upload.wikimedia.org, and every image URL carries a utm_source/utm_campaign/utm_content tail
//     ($wgTrackMediaRequestProvenance); pithumbsize=1600 comes back as a 1920px step, and an original no
//     wider than that step comes back unscaled (utm_content=thumbnail_unscaled). Nothing to re-record: the
//     cache holds only this form.
//   old: every /w/api.php answer is rewritten as it is served to the form before (thumbs on
//     upload.wikimedia.org, no query; the steps as they are, since a 1600px thumb is a 400 now), so a
//     check can prove the site still reads it. Old answers can no longer be recorded live.
// An image is found by its exact URL, else by its file path whatever its host and query (the CDN keys
// neither: the two hosts serve byte-identical objects, utm or not), so an image asked in the old form,
// or on the other host, is served from the cache and old mode needs no live request (stats.offline 0
// under WC_OFFLINE=1). cacheKey(url) is that lookup, for a harness that serves cached images itself
// (by key) instead of through enableWikiCache. stats.apiNew / stats.apiOld count the API answers served
// in each form (one with no image URL counts in neither); stats.norm the images found by file path, and
// stats.cross those of them found on the other host (a /thumb/ step only: an old-form upload.wikimedia.org
// step, or a step built from an unscaled original on thumb.wikimedia.org).
// An original (a path with no /thumb/) asked on thumb.wikimedia.org is answered as live answers it, a 301
// to Commons' front page (2026-12-01: the Juba bridge original there), so the page shows a broken image:
// never the cached upload.wikimedia.org copy, which would hide that break (stats.thumbOrig counts them;
// the front page it points to is a local stub, never fetched).
import fs from 'node:fs'; import crypto from 'node:crypto'; import os from 'node:os'; import path from 'node:path';
const DIR = (process.env.WC_DIR || path.join(os.tmpdir(), 'wg-wikicache')) + '/';
fs.mkdirSync(DIR, { recursive: true });
export const FORM = process.env.WC_FORM === 'old' ? 'old' : 'new';
const UA = 'WanderGrade-dev/1.0 (hello@wandergrade.com)';
const KEEP = ['content-type', 'access-control-allow-origin', 'cache-control', 'last-modified', 'etag'];
let chain = Promise.resolve();
export const stats = { hit: 0, miss: 0, fail: 0, offline: 0, norm: 0, cross: 0, thumbOrig: 0, apiNew: 0, apiOld: 0 };
const sha1 = (s) => crypto.createHash('sha1').update(s).digest('hex');
const have = (key) => fs.existsSync(DIR + key + '.json') && fs.existsSync(DIR + key + '.bin');
const IMG = /^https?:\/\/(?:upload|thumb)\.wikimedia\.org(\/[^?#]*)/;
// An image's file path, its host and query dropped ("/wikipedia/commons/thumb/9/96/X.jpg/960px-X.jpg"); null
// for anything else (an API call, a page).
export const imagePath = (url) => { const m = IMG.exec(url || ''); return m ? m[1] : null; };
// An original asked on thumb.wikimedia.org: live, a 301 to Commons' front page.
export const thumbHostOriginal = (url) => /^https?:\/\/thumb\.wikimedia\.org\//.test(url || '') && !/\/thumb\//.test(imagePath(url) || '');
const FRONT = 'https://commons.wikimedia.org/';
const MOVED = () => ({ status: 301, headers: [['location', FRONT], ['content-type', 'text/plain'], ['access-control-allow-origin', '*']], body: Buffer.alloc(0) });
const FRONT_PAGE = () => ({ status: 200, headers: [['content-type', 'text/html; charset=utf-8']], body: Buffer.from('<!doctype html><title>Wikimedia Commons</title>') });
const hostOf = (url) => (/^https?:\/\/([^/]+)/.exec(url || '') || [])[1] || '';
// The old form of an API answer's text: the utm tails dropped, thumb.wikimedia.org back to upload. The tail's
// characters only, never past a quote or a space (thumbattribs.srcset's " 2x" stays).
export const oldForm = (text) => text.replace(/\?utm_[A-Za-z0-9_=&.%-]*/g, '').split('https://thumb.wikimedia.org/').join('https://upload.wikimedia.org/');
// Which form an API answer's text is in: 'new' with any thumb.wikimedia.org URL or utm tail, 'old' with
// image URLs and neither, '' with no image URL.
export const formOf = (text) => /https:\/\/thumb\.wikimedia\.org\/|\?utm_(?:source|campaign|content)=/.test(text) ? 'new'
  : /https:\/\/upload\.wikimedia\.org\//.test(text) ? 'old' : '';
let index = null;   // image path -> the key of a cached copy, built once from the metas
function byPath() {
  if (index) return index;
  index = new Map();
  for (const f of fs.readdirSync(DIR)) {
    if (!f.endsWith('.json')) continue;
    const key = f.slice(0, -5);
    try { const p = imagePath(JSON.parse(fs.readFileSync(DIR + f, 'utf8')).url); if (p && !index.has(p) && have(key)) index.set(p, key); } catch {}
  }
  return index;
}
// The cache key a URL is served from: its own, else (an image) any cached copy of the same file path, else
// its own (a miss). An original on thumb.wikimedia.org has only its own (never cached: live 301s).
export function cacheKey(url) {
  const key = sha1(url);
  if (have(key) || thumbHostOriginal(url)) return key;
  const p = imagePath(url), alt = p && byPath().get(p);
  return alt && have(alt) ? alt : key;
}
const read = (key) => ({ ...JSON.parse(fs.readFileSync(DIR + key + '.json', 'utf8')), body: fs.readFileSync(DIR + key + '.bin') });
async function getEntry(url) {
  if (thumbHostOriginal(url)) { stats.thumbOrig++; return MOVED(); }
  if (url === FRONT) return FRONT_PAGE();
  const key = cacheKey(url);
  if (have(key)) {
    stats.hit++;
    const e = read(key);
    if (key !== sha1(url)) { stats.norm++; if (hostOf(e.url) !== hostOf(url)) stats.cross++; }
    return e;
  }
  if (process.env.WC_OFFLINE === '1') { stats.offline++; return { status: 503, headers: [['content-type', 'text/plain']], body: Buffer.from('offline') }; }
  const p = chain.then(async () => {
    if (have(key)) return read(key);
    stats.miss++;
    try {
      const r = await fetch(url, { headers: { 'User-Agent': UA, 'Api-User-Agent': UA }, signal: AbortSignal.timeout(15000) });
      const buf = Buffer.from(await r.arrayBuffer());
      const headers = [...r.headers].filter(([k]) => KEEP.includes(k.toLowerCase()));
      if (r.status === 200) {
        fs.writeFileSync(DIR + key + '.bin', buf); fs.writeFileSync(DIR + key + '.json', JSON.stringify({ url, status: 200, headers }));
        const ip = imagePath(url); if (ip && index && !index.has(ip)) index.set(ip, key);
      } else stats.fail++;
      return { status: r.status, headers, body: buf };
    } catch (e) { stats.fail++; return { status: 504, headers: [['content-type', 'text/plain']], body: Buffer.from(String(e)) }; }
  });
  chain = p.catch(() => {});
  return p;
}
// An entry as served: an API answer in WC_FORM's form (counted), anything else as stored.
export function served(url, e) {
  if (e.status !== 200 || !/\/w\/api\.php\?/.test(url)) return e;
  let text = e.body.toString('utf8');
  if (FORM === 'old') text = oldForm(text);
  const f = formOf(text);
  if (f === 'new') stats.apiNew++; else if (f === 'old') stats.apiOld++;
  return FORM === 'old' ? { ...e, body: Buffer.from(text, 'utf8') } : e;
}
// opts.patterns: more Fetch patterns to pause (a check's own, e.g. local /api/ requests to hold late), given to the
// one Fetch.enable this makes (a second Fetch.enable would replace the Wikimedia patterns); opts.other(d): called with
// each paused request that isn't Wikipedia/Wikimedia (it must continue or fulfil it); without it, such a request goes on.
const WIKI = /^https?:\/\/[^/]*\.(wikipedia|wikimedia)\.org\//;
export async function enableWikiCache(send, on, opts = {}) {
  // The by-path index is built here, before the page loads: built at the first lookup that needs it (an
  // unscaled original's thumb on the other host), its scan of the metas (~0.7 s for 6k entries) stalled
  // that load's every request.
  byPath();
  on(async (d) => {
    if (d.method !== 'Fetch.requestPaused') return;
    const { requestId, request } = d.params;
    if (!WIKI.test(request.url)) { if (opts.other) opts.other(d); else send('Fetch.continueRequest', { requestId }); return; }
    const e = served(request.url, await getEntry(request.url));
    const hs = e.headers.map(([name, value]) => ({ name, value }));
    if (!hs.some((h) => h.name.toLowerCase() === 'access-control-allow-origin')) hs.push({ name: 'Access-Control-Allow-Origin', value: '*' });
    await send('Fetch.fulfillRequest', { requestId, responseCode: e.status, responseHeaders: hs, body: e.body.toString('base64') });
  });
  await send('Fetch.enable', { patterns: [{ urlPattern: '*://*.wikipedia.org/*' }, { urlPattern: '*://*.wikimedia.org/*' }].concat(opts.patterns || []) });
}
