"""The sizes the guide's photos are drawn at, without the network.

    /usr/bin/python3 scripts/test_photo_sizes.py

Doug, 2026-11-29: "for the travel guide tab, make sure the photos for both
the carousel and the top things to do are the highest quality. some of them
seem lower res when I click into them". The carousel and the photo viewer
stopped at 1920px and 2 device pixels per CSS pixel, and a carousel photo
whose original was 961-1920px wide was held at 960 or 1280 (heroThumb), so a
Retina laptop drew Luxor Temple (a 5650px original) from a 1920px file into
2316 device px. These checks run app.js's own functions under jsc:

  * wikiIconic and commonsPhoto keep the original file's width (ow), as well
    as w for a file the API handed back unscaled;
  * a photo is asked at its box's device pixels (up to 3 per CSS pixel), up
    to the original's width, at one of Wikimedia's thumbnail steps (500, 960,
    1280, 1920, 3840): a 4000px original gets 3840 where the box needs more
    than 1920 and 1920 where it doesn't; a 900px original gets the 960 step
    (Wikimedia serves a step above a file's width), never a width off the
    steps; a 2000px original stops at 1920 rather than a 3840 upscale;
  * no URL any of them builds, over a grid of originals, boxes and screens,
    carries a width outside the steps, or the original of a file wider than
    1920px;
  * the carousel's first request is the one the page made before (frozen
    below), so the first paint loads the same file; the sharp size follows
    once it has loaded, only where it holds more of the photo's pixels, and
    not at all with Save-Data on; the next slide is warmed at the first size;
  * the viewer opened from the carousel shows the carousel's copy, then the
    screen's size, and warms its two neighbours at the carousel's first
    size, not the viewer's;
  * the viewer opened from a things-to-do photo starts on the row's thumb
    and swaps to the screen's size; when that load fails it tries the API's
    own URL (the 1920 thumb, or a small original) instead of staying on the
    thumb; a photo is never drawn wider than its original (style max-width);
  * the things-to-do thumbs stay 330px, 500px for a panorama on a 3x
    screen; a TIFF's lossy-page1- thumbs resize like any other;
  * iconicPhotos keeps the API's URL (heroThumb is gone).

Review fixes (2026-11-29, round 19 review):
  * only the sharp URL is ever an upgrade: a fallback (an unscaled original)
    is asked only when that load fails, so the viewer never pulls a raw
    1916px original (Madagascar's lemur, 6.8 MB) where a step serves, and a
    failed load falls back to the held step, never a raw file past 960px;
  * a PNG or GIF stops at 1920 and is never scaled up (its thumbs are
    lossless: Helsinki Cathedral's 3840 is 11.8 MB);
  * the carousel's sharp copy waits for its first copy, 800ms on screen and
    the next slide's warm load; a slide change cancels it; it never runs
    behind the open viewer (closing it picks up); it runs only where the
    first copy is drawn past 1.15x (not a 3x phone's 960 in 1080 device px),
    never below 4G; a portrait or square stays 1920 past 12 MP;
  * 1920 within 10% of the need stays 1920 whatever the file's width (a
    Canada panorama on a 3x phone);
  * the viewer's box is sized for the sharp copy before it is drawn (width
    and aspect-ratio), so the 330px thumb never jumps to full size.

3x phones (Doug, 2026-11-30 00:05 ET, "Sharpen phones too first"): a 390@3
phone drew its carousel from 960px into 1080 device px (1.125x soft,
panoramas up to 1.45x). On a screen past 2 device px per CSS px:
  * the slide on show is drawn at its box's device pixels or all of its
    original (the smallest step at or above it): no 10% or 5% leeway (a
    360x220 box: 1280 for a 3:2, 1920 for a 2.4 panorama, 3840 for Peyto
    Lake's 2.98); a 726px box at 3x: 3840; a portrait past 12 MP and a PNG
    still stop at 1920 (decoded size, lossless bytes); past 3x (a 3.5x or
    4x phone) its own device pixels, up to 4 per CSS px (412px at 3.5x:
    1920, not 3x's 1280);
  * the first slide's first request is unchanged (the frozen one above);
    its sharp copy is asked only once that copy has loaded and decoded and
    the page is idle, decoded itself before it is swapped in (same <img>,
    same box); only then is the next slide warmed, at its sharp size, after
    idle again (no warm load beside the first paint);
  * a later slide asks its sharp size at once (one load: never its first
    size and then a second copy), and warms only the next one;
  * Save-Data or a 2G/3G connection: none of it, the carousel as before;
  * the viewer's own copy falls back to the API's URL when it fails, and a
    failed sharper copy leaves what is shown (never a broken image).

Review fixes (2026-11-30, round 19 phone review):
  * the next slide, the likeliest tap, is warmed BEFORE the slide on show's
    sharp copy (a tap 1s after the first photo loaded used to wait 1.3s on a
    1.6 Mbps link while that copy downloaded): load, decode, idle, the next
    slide, idle, then the sharp copy;
  * past 2x the sharp copy may be 5% short of the box (Peyto Lake at 3x:
    1920 for 1966 device px, not a 1.5 MB 3840; 3840 at 3.5x), and a PNG or
    GIF takes the first step within 15% (Helsinki Cathedral 960 in 1080, not
    a +1.4 MB 1280; a 2.05 PNG panorama 1280, not 1920);
  * an arrow in the open viewer has the carousel behind it ask the viewer's
    copy (one load for both), never a sharp copy nobody sees; closing the
    viewer sharpens it;
  * a size that failed in a warm load, in the carousel, in the viewer's
    neighbour warms or in the viewer's own sharp copy is never asked again.

Fixer, round 19 (2026-11-30):
  * held sideways (a box past 640 CSS px past 2x: 844@3's 802px) the sharp
    copy stops at 1920 (its 3840s were 3.6-3.8x main's photo bytes; Doug
    approved about +80-96%, measured on phones held upright); a box of 640
    or less, a phone held upright, and every screen at 2x or less, as built;
  * the next slide is warmed as soon as the first copy has LOADED, before it
    decodes or the page goes idle (Safari has no requestIdleCallback: 800ms
    more before a tap could be served from cache);
  * the carousel's alt, counter and credit, and the viewer's, move with the
    photo: only once the slide's copy is drawn (in at once from cache, or
    loaded and decoded, or failed for good), never over the slide before.

Re-pick on a bigger box (round 21, Doug 2026-11-30 "go with your
recommendations on both"): the carousel kept the size it picked at page
load, so a 390@3 phone turned sideways kept its 1280 in what became 2406
device px, and a window loaded narrow then widened kept 1280 in 1964. Now:
  * the carousel's box, and the open viewer, are watched for width (a
    ResizeObserver: its first call only notes the width, a height change
    is none, a storm settles once, 300ms after the last); grown wider than
    when it last settled, the slide on show asks again by the rules that
    picked it (desktop: past 1.15x short at up to 2x, 640 -> 982 @2: 1920;
    phone: 390 -> 802 @3: 1920 by the sideways cap, never 3840), swapped in
    when decoded; a narrower box asks nothing, nor does Save-Data or 3G;
  * a finished swap no longer blocks the next ask (img._swap stayed set
    and heroSharpen was a no-op for that slide forever); a smaller copy on
    its way is dropped for the bigger ask, one as big is left to land;
  * nothing is asked before the first copy has loaded (the first paint and
    its bytes as before); a slide change drops a re-pick on its way; a size
    that failed is never asked again; the viewer re-picks its own copy, the
    carousel behind it waits for it to close;
  * the next slide's copy warmed at the old size is shown on a tap (in
    already: one load, never asked twice, never traded for a smaller one),
    then sharpened by the usual rules where the new box needs more.

Wikimedia's new URL form (round 21, 2026-12-01): since September 2026 the
APIs hand every thumb back on thumb.wikimedia.org, originals on
upload.wikimedia.org, each with a utm_* tail (pithumbsize=1600 answers a
1920px step; an original no wider than that comes back unscaled, tagged
thumbnail_unscaled). The cases above use the old form (upload host, no
query) and stay; the live answers of 2026-11-30 (pageimages: a scaled JPEG,
a portrait, a 1024px and an 1800px original back unscaled, a PNG, a TIFF;
Commons imageinfo: a pinned JPEG, the PNG, the TIFF, the 1024px file; the
credits batch), in scripts/fixtures/wikimedia_api_2026-11-30, run through
wikiIconic, commonsPhoto, the credits, iconicPhotos' dedupe and every URL
builder, in that form and rewritten to the old one:
  * the same photo either way (w, ow, ar, file, fileKey), the same step and
    file path for every URL, the utm tail kept byte for byte and the host
    it came on, PHOTO_BAD false, no original asked on thumb.wikimedia.org
    (a 301 to Commons' front page), only thumbnail steps, and the first
    paint still the frozen one;
  * Commons' thumbwidth of 1600 for a 1024px file is capped by the file
    (accepted, w 1024); the credits read alike; a page's lead image and the
    same file pinned from Commons stay one photo;
  * a /thumb/ step built from an unscaled original (22.5% of guide lookups)
    goes on thumb.wikimedia.org, tail kept, as MediaWiki's own thumbs and
    the newsletter's covers do: upload.wikimedia.org's thumbs lost their
    rate-limit exception on 2026-11-23 and come from a colder cache there
    (same bytes); the frozen first paint is the same file and step on that
    host; an original itself stays on upload;
  * PHOTO_BAD reads the URL without its utm tail (a tail naming
    www.wikidata.org or a location_map campaign kept out good photos).

Review fixes (round 21 review, 2026-12-01):
  * the viewer's watch is on its photo (.lbimg, the box lbFit draws: min(94vw,
    90vh x its shape, its original)), not on #lightbox (the screen): a
    portrait turned upright (Elizabeth Tower 197 -> 367 CSS px: 960 -> 1280)
    and a desktop window made taller (a 3:2 photo 675 -> 1203: 1920 -> 3840)
    draw it wider on a screen no wider; the check stays width-only;
  * every re-pick case runs again on the new URL form (thumbs on
    thumb.wikimedia.org, originals and unscaled files on upload, utm tails),
    with the same picks; photoDetail is asserted on new-form URLs (misread,
    every sharpen and re-pick stops silently); a pinned file's full-size link
    is the original, not the thumb; a viewer size that failed is never asked
    again by its re-pick (the open's own list, the carousel's);
  * a box hidden within the re-pick's wait (a tab switched away) and shown
    again at its turned width still counts;
  * photoSwap never draws a copy holding less than the one on screen: the
    things-to-do viewer whose row thumb failed showed the API's 1920, then
    the 960 asked from the 330 landed over it.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUBLIC = os.path.join(ROOT, "public")
JSC = "/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc"
ok = lambda c, m: print(("  PASS  " if c else "  FAIL  ") + m) or c
results = []

APP = open(os.path.join(PUBLIC, "app.js"), encoding="utf-8").read()
HARNESS = open(os.path.join(ROOT, "scripts", "appjs_harness.js"), encoding="utf-8").read()
STEPS = {20, 40, 60, 120, 250, 330, 400, 500, 960, 1280, 1920, 3840}

# What the carousel asked for before (origin/main b3d99c4), frozen: its thumb
# held an unscaled original at the widest step below it, down to 960
# (heroThumb), and the box was asked at most 2 device pixels per CSS pixel
# and 1920px. The first paint must keep loading exactly this file.
OLD = r"""
function oldWm(url, w, origW) {
  const t = /^(.*\/thumb\/.+\/)(\d+)(px-[^/?]+(?:\?.*)?)$/.exec(url || "");
  if (t) return w < +t[2] ? t[1] + w + t[3] : url;
  const o = /^(https:\/\/(?:upload|thumb)\.wikimedia\.org\/wikipedia\/[^/]+\/)([0-9a-f]\/[0-9a-f]{2}\/)([^/?]+\.(?:jpe?g|png|gif|webp))(\?.*)?$/i.exec(url || "");
  if (!o || !(w > 0 && origW > w)) return url;
  return o[1] + "thumb/" + o[2] + o[3] + "/" + w + "px-" + o[3] + (o[4] || "");
}
function oldHero(p, cssW, dpr) {
  const thumb = p.w ? oldWm(p.thumb, [1280, 960].find((s) => s < p.w) || 0, p.w) : p.thumb;
  const need = (cssW || 0) * Math.min(dpr, 2);
  return oldWm(thumb, [500, 960, 1280, 1920].find((s) => s >= need) || 1920, p.w);
}
"""

DRIVER = OLD + r"""
// jsc has no TextEncoder: wmThumbAt only reads a name's byte length.
if (typeof TextEncoder === "undefined") this.TextEncoder = function () { this.encode = (s) => ({ length: unescape(encodeURIComponent(s)).length }); };
// An <img> / new Image() that keeps every src it is given and answers load
// or error (a URL in FAIL) when flush() runs, only if its src is still that.
// EV logs every ask, load, decode and idle callback in order ("ask Luxor@960").
var Q = [], LOADS = [], FAIL = {}, HOLD = {}, TIMERS = [], EV = [], IDLE = [], HELD = [], CACHE = null;
// A held load waits until release(url); with CACHE set, a URL that loaded once is complete the moment it is
// asked again (the browser's memory cache: img.complete at once, its load event still to come).
const release = (v) => { delete HOLD[v]; Q.push(...HELD.splice(0)); };
const tg = (u) => (u ? fileKey(u).replace(/\.[a-z]+$/i, "") + "@" + px(u) : "");
function mkImg() {
  var el = __mkEl(), src = "", loaded = false;
  Object.defineProperty(el, "src", { get: function () { return src; }, set: function (v) {
    src = v; loaded = !!(CACHE && v && CACHE[v] && !FAIL[v] && !HOLD[v]); LOADS.push(v); if (v) EV.push("ask " + tg(v));
    Q.push(function f() { if (src !== v) return; if (HOLD[v]) { HELD.push(f); return; } if (FAIL[v]) { EV.push("failed " + tg(v)); if (el.onerror) el.onerror(); } else { loaded = true; if (CACHE) CACHE[v] = 1; EV.push("loaded " + tg(v)); if (el.onload) el.onload(); } });
  } });
  Object.defineProperty(el, "complete", { get: function () { return loaded; } });
  var ga = el.getAttribute; el.getAttribute = function (k) { return k === "src" ? src : ga.call(el, k); };
  Object.defineProperty(el, "naturalWidth", { get: function () { return loaded ? 1 : 0; } });
  // decode(): settles on the next flush round, resolved only if that src loaded.
  el.decode = function () { var v = src; return { then: function (ok, bad) { Q.push(function () {
    if (loaded && src === v) { EV.push("decoded " + tg(v)); if (ok) ok(); } else if (bad) bad(new Error("EncodingError")); }); } }; };
  return el;
}
requestIdleCallback = function (f, o) { IDLE.push(o ? o.timeout : null); EV.push("idle?"); Q.push(function () { EV.push("idle"); f({ didTimeout: false, timeRemaining: function () { return 40; } }); }); return 1; };
const uniq = (a) => a.filter((u, i) => u && a.indexOf(u) === i);
// A frozen URL as asked now: a /thumb/ step built from an unscaled original (p.thumb not itself a thumb) moves from
// upload.wikimedia.org to thumb.wikimedia.org (same file, same step, same bytes: where MediaWiki has served every
// thumb since September 2026); a thumb the API handed back keeps its host; the rest as it was.
const moved = (u, p) => p.thumb.indexOf("/thumb/") >= 0 ? u : String(u).replace(/^https:\/\/upload\.wikimedia\.org\/(?=.*\/thumb\/)/, "https://thumb.wikimedia.org/");
Image = function () { return mkImg(); };
function flush() { for (var i = 0; i < 40 && Q.length; i++) Q.splice(0).forEach(function (f) { f(); }); }
function flush1() { Q.splice(0).forEach(function (f) { f(); }); }
// Timers run on the next flush round; their delays are kept.
var TID = 0, CLEARED = {};
setTimeout = function (f, ms) { var id = ++TID; TIMERS.push(ms); Q.push(function () { if (CLEARED[id]) return; EV.push("timer" + ms); f(); }); return id; };
clearTimeout = function (id) { CLEARED[id] = 1; };
// A ResizeObserver: its first call (the size at observe) on the next flush round, as a browser's next frame; then
// one whenever resized(el) says the element's box changed (the test sets el.clientWidth first).
var ROS = [];
ResizeObserver = function (cb) { var self = this, els = []; ROS.push({ cb: cb, els: els });
  this.observe = function (el) { els.push(el); Q.push(function () { if (els.indexOf(el) >= 0) cb([{ target: el }], self); }); };
  this.unobserve = function (el) { var i = els.indexOf(el); if (i >= 0) els.splice(i, 1); }; this.disconnect = function () { els.length = 0; }; };
const resized = (el) => ROS.forEach((o) => { if (o.els.indexOf(el) >= 0) o.cb([{ target: el }]); });
countryName = function () { return "Egypt"; };
this.DOMParser = function () { this.parseFromString = (s) => ({ body: { textContent: String(s).replace(/<[^>]*>/g, "") } }); };
loadPhotoCredits = function () { return Promise.resolve(); };
const U = "https://upload.wikimedia.org/wikipedia/commons/";
const big = (n, ow, ar) => ({ thumb: U + "thumb/a/ab/" + n + "/1920px-" + n, full: U + "a/ab/" + n, file: n, ow: ow, ar: ar || 1.5 });
const small = (n, ow, ar) => ({ thumb: U + "a/ab/" + n, full: U + "a/ab/" + n, file: n, w: ow, ow: ow, ar: ar || 1.5 });
// The same photos in Wikimedia's new URL form (round 21): the API's thumb on thumb.wikimedia.org, an original (and a
// file handed back unscaled) on upload.wikimedia.org, each with its utm_* tail, as the live answers of 2026-11-30.
const NTH = "https://thumb.wikimedia.org/wikipedia/commons/", NQ = "?utm_source=en.wikipedia.org&utm_campaign=api&utm_content=";
const bigN = (n, ow, ar) => ({ ...big(n, ow, ar), thumb: NTH + "thumb/a/ab/" + n + "/1920px-" + n + NQ + "thumbnail", full: U + "a/ab/" + n + NQ + "original" });
const smallN = (n, ow, ar) => ({ ...small(n, ow, ar), thumb: U + "a/ab/" + n + NQ + "thumbnail_unscaled", full: U + "a/ab/" + n + NQ + "original" });
const px = (u) => { const m = /\/(?:[a-z]+-)?(?:page\d+-)?(\d+)px-[^/]*$/.exec(String(u).split("?")[0]); return m ? +m[1] : (u ? "orig" : null); };
const scr = (w, h, dpr) => { window.innerWidth = w; window.innerHeight = h; window.devicePixelRatio = dpr; };
const out = {};
function T(name, f) { try { out[name] = f(); } catch (e) { out[name] = { error: String(e && e.stack || e) }; } }

// --- what wikiIconic / commonsPhoto keep ------------------------------------------
var ANSWERS = {};
fetch = function (url) {
  if (url === "/photo-skip.json") return Promise.resolve({ ok: true, json: () => Promise.resolve({ files: [] }) });
  const t = decodeURIComponent((url.match(/[?&]titles=([^&]*)/) || [])[1] || "");
  return Promise.resolve({ ok: true, json: () => Promise.resolve(ANSWERS[t] || {}) });
};
ANSWERS["Luxor Temple"] = { query: { pages: { 1: { title: "Luxor Temple", pageimage: "Luxor_Temple.jpg",
  thumbnail: { source: U + "thumb/a/ab/Luxor_Temple.jpg/1920px-Luxor_Temple.jpg", width: 1600, height: 1070 },
  original: { source: U + "a/ab/Luxor_Temple.jpg", width: 5650, height: 3778 } } } } };
ANSWERS["Gouina Falls"] = { query: { pages: { 2: { title: "Gouina Falls", pageimage: "Gouina.jpg",
  thumbnail: { source: U + "a/ab/Gouina.jpg", width: 1920, height: 1280 },
  original: { source: U + "a/ab/Gouina.jpg", width: 1920, height: 1280 } } } } };
ANSWERS["File:Pinned beach.jpg"] = { query: { pages: { "-1": { title: "File:Pinned beach.jpg", imageinfo: [{
  thumburl: U + "thumb/c/cd/Pinned_beach.jpg/1920px-Pinned_beach.jpg", thumbwidth: 1600, thumbheight: 1067,
  url: U + "c/cd/Pinned_beach.jpg", width: 4608, height: 3072, descriptionurl: "",
  extmetadata: { LicenseShortName: { value: "CC BY-SA 4.0" }, License: { value: "cc-by-sa-4.0" } } }] } } } };

(async () => {
  const lux = await wikiIconic("Luxor Temple"), gou = await wikiIconic("Gouina Falls");
  const pin = await wikiIconic({ file: "Pinned beach.jpg", label: "Beach" });
  out.kept = { lux: [lux.ow, lux.w || 0], gou: [gou.ow, gou.w], pin: [pin.ow, pin.w || 0] };

  // --- photoAt: the step a box is asked at ----------------------------------------
  scr(1512, 860, 2);
  T("at", () => ({
    big1512: px(photoAt(big("A.jpg", 4000), 1158)), big768: (scr(768, 1024, 2), px(photoAt(big("A.jpg", 4000), 726))),
    bigPhone: (scr(390, 844, 3), px(photoAt(big("A.jpg", 4000), 360))),
    big1x: (scr(1920, 1000, 1), px(photoAt(big("A.jpg", 4000), 1158))),
    s900: (scr(1512, 860, 2), photoAt(small("S.jpg", 900), 1158)),
    s900phone: (scr(390, 844, 3), px(photoAt(small("S.jpg", 900), 100))),
    two: (scr(1512, 860, 2), px(photoAt(big("B.jpg", 2000), 1158))),
    three: px(photoAt(big("C.jpg", 3000), 1158)),
    near: [px(photoAt(big("D.jpg", 2196), 1056)), px(photoAt(big("D.jpg", 2196), 1082)), px(photoAt(big("E.jpg", 2112), 1158))],
    g1920: px(photoAt(small("G.jpg", 1920), 1158)),
    luxor: px(photoAt(lux, 1158)), pin: px(photoAt(pin, 1158)),
    noOW: px(photoAt({ thumb: U + "thumb/a/ab/N.jpg/1920px-N.jpg", ar: 1.5 }, 1158)),
    viewer: px(viewerSrc(big("A.jpg", 5650))), viewerSmall: px(viewerSrc(small("S.jpg", 800, 800 / 530))),
    fiHero: px(photoAt(big("Kirkko3.png", 3772), 1158, "hero")), fiViewer: px(viewerSrc(big("Kirkko3.png", 3772))),
    nlViewer: px(viewerSrc(big("Canals.png", 2480))), arViewer: viewerSrc(small("Mendoza.png", 720, 720 / 405)),
    gifViewer: viewerSrc(small("Rw.gif", 1500)),
    tower: px(photoAt(big("Tower.jpg", 6000, 0.56), 1158, "hero")), fourThree: px(photoAt(big("Q.jpg", 5000, 4 / 3), 1158, "hero")),
    towerViewer: px(viewerSrc(big("Tower.jpg", 6000, 0.56))),
    canada: (scr(390, 844, 3), px(photoAt(big("Peyto.jpg", 11036, 2.98), 220 * 2.98, "hero"))),
    canada35: (scr(412, 915, 3.5), px(photoAt(big("Peyto.jpg", 11036, 2.98), 220 * 2.98, "hero"))),
  }));
  // --- held sideways: a box past 640 CSS px past 2x stops at 1920; upright phones and 2x screens as built ---
  T("wide", () => ({
    l802: (scr(844, 390, 3), px(photoAt(big("A.jpg", 4000), 802, "hero", 802))),
    l802first: px(photoAt(big("A.jpg", 4000), 802, "first", 802)), l802was: px(oldHero(big("A.jpg", 4000), 802, 3)),
    l802viewer: px(viewerSrc(big("A.jpg", 4000))),
    p640: px(photoAt(big("Pano.jpg", 10104, 3.2), 704, "hero", 640)), p641: px(photoAt(big("Pano.jpg", 10104, 3.2), 704, "hero", 641)),
    peyto35: (scr(412, 915, 3.5), px(photoAt(big("Peyto.jpg", 11036, 2.98), 220 * 2.98, "hero", 412))),
    fold: (scr(690, 829, 2.625), px(photoAt(big("A.jpg", 4000), 650, "hero", 650))),
    desk2x: (scr(1512, 860, 2), px(photoAt(big("A.jpg", 4000), 1158, "hero", 1158))),
    zoom: (scr(1210, 688, 2.5), px(photoAt(big("A.jpg", 4000), 926, "hero", 926))),
  }));
  // --- photoAt at 3x: the phone carousel's sharp size, a 360x220 box and a 726x300 one ---
  T("at3x", () => {
    scr(390, 844, 3);
    const box = (p, w, h) => Math.max(w, h * (p.ar || 0));
    const r = {}, under = [];
    const c360 = { a: big("A.jpg", 4000), pano: big("Pano.jpg", 10104, 2.4), peyto: big("Peyto.jpg", 11036, 2.98),
      vr: big("Vr.jpg", 2584, 2.97), lemur: small("Lemur.jpg", 1916, 0.67), isalo: small("Isalo.jpg", 1200, 1.5),
      s800: small("S.jpg", 800), png: big("Kirkko3.png", 3772), png205: big("Alula.png", 4898, 2.05), png15: big("Abidjan.png", 4272, 1.5) };
    const c726 = { a: big("A.jpg", 4000), two: big("B.jpg", 2000), g1920: small("G.jpg", 1920),
      tower: big("Tower.jpg", 6000, 0.56), png: big("Kirkko3.png", 3772) };
    for (const [W, H, set] of [[360, 220, c360], [726, 300, c726]]) for (const k in set) {
      const p = set[k], w = box(p, W, H), u = photoAt(p, w, "hero");
      r[W + k] = px(u);
      // short of the box past the leeway: 5% for a JPEG, 15% for a PNG
      if (photoDetail(p, u) * (photoLossless(p) ? 1.15 : 1.05) < Math.min(w * 3, photoOW(p))) under.push(W + k);
    }
    r.under = under;
    r.desk = { peyto: (scr(1512, 860, 2), px(photoAt(big("Peyto.jpg", 11036, 2.98), 655.6, "hero"))), two: px(photoAt(big("B.jpg", 2000), 1158, "hero")) };
    // past 3x (a 3.5x or 4x phone): its own device pixels, not 3x's (412 CSS px at 3.5x = 1442, 360 at 4x = 1440);
    // the viewer's size and the first paint stay as they were
    const a = big("A.jpg", 4000);
    r.over3 = { x35: (scr(412, 915, 3.5), px(photoAt(a, 412, "hero"))), x35first: px(photoAt(a, 412, "first")),
                x4: (scr(360, 780, 4), px(photoAt(a, 360, "hero"))), x4viewer: px(photoAt(a, 360)), x4first: px(photoAt(a, 360, "first")) };
    scr(390, 844, 3);
    return r;
  });

  // --- every URL, over a grid ---------------------------------------------------------
  T("grid", () => {
    const bad = [], firstDiff = [], lossless = [], heroBig = [], under3 = [], belowFirst = [], wideOver = [], wideOff = [];
    let n = 0;
    for (const ext of ["jpg", "png"]) for (const ow of [362, 640, 800, 900, 960, 1000, 1100, 1280, 1500, 1890, 1920, 2000, 2833, 3000, 3840, 4000, 5650, 10104])
      for (const ar of [0.66, 1, 1.5, 2.2, 4]) for (const dpr of [1, 1.5, 2, 2.625, 3, 3.5, 4]) for (const cssW of [0, 84, 174, 360, 640, 726, 802, 982, 1158, 1421, 1805]) {
        window.devicePixelRatio = dpr;
        const p = ow > 1920 ? big("F." + ext, ow, ar) : small("F." + ext, ow, ar);
        for (const u of [photoAt(p, cssW), photoAt(p, cssW, "first"), photoAt(p, cssW, "hero"), wmThumbAt(p.thumb, 330, p.w)]) {
          n++;
          const w = px(u);
          if (w === "orig" ? ow > 1920 : !STEPS.has(w)) bad.push(ow + "/" + cssW + "@" + dpr + " " + u);
          // a PNG: never 3840, never a step past its own width
          if (ext === "png" && w !== "orig" && (w > 1920 || w > ow)) lossless.push(ow + "/" + cssW + "@" + dpr + " " + u);
        }
        const h = px(photoAt(p, cssW, "hero"));
        if (h === 3840 && 3840 * 3840 / ar > 12e6) heroBig.push(ow + "/" + ar + "/" + cssW + "@" + dpr);
        // past 2x (2.625, 3, 3.5, 4): the sharp size holds the box's device pixels at that ratio or all of
        // the file, or the largest step (3840) (a PNG and a portrait past 12 MP excepted: 1920)
        // (a JPEG within 5%, a PNG within 15%), and never less than the first size
        if (dpr > 2) { const t = Math.min(cssW * dpr, ow, 3840), d = photoDetail(p, photoAt(p, cssW, "hero"));
          const capped = t > 1920 && (ext === "png" || 3840 * 3840 / ar > 12e6);
          if (d * (ext === "png" ? 1.15 : 1.05) < t && !(capped && d >= 1920)) under3.push(ow + "/" + ar + "/" + cssW + "@" + dpr + " " + d);
          if (d < photoDetail(p, photoAt(p, cssW, "first"))) belowFirst.push(ow + "/" + ar + "/" + cssW + "@" + dpr + " " + d); }
        // a wide box (802 CSS px) past 2x: never past 1920, never below the first size; at 640 or less, or at 2x or
        // less, the box changes nothing
        const w8 = photoAt(p, cssW, "hero", 802), w6 = photoAt(p, cssW, "hero", 640), w0 = photoAt(p, cssW, "hero");
        if (dpr > 2 && (px(w8) > 1920 || photoDetail(p, w8) < photoDetail(p, photoAt(p, cssW, "first")))) wideOver.push(ow + "/" + ar + "/" + cssW + "@" + dpr + " " + px(w8));
        if (w6 !== w0 || (dpr <= 2 && w8 !== w0)) wideOff.push(ow + "/" + ar + "/" + cssW + "@" + dpr);
        const nowF = photoAt(p, cssW, "first"), was = moved(oldHero(p, cssW, dpr), p);
        if (nowF !== was) firstDiff.push(ow + "/" + cssW + "@" + dpr + " " + px(nowF) + " was " + px(was));
      }
    return { n, bad: bad.slice(0, 5), nbad: bad.length, firstDiff: firstDiff.slice(0, 5), nfirstDiff: firstDiff.length,
             lossless: lossless.slice(0, 5), nlossless: lossless.length, heroBig: heroBig.slice(0, 5), nheroBig: heroBig.length,
             under3: under3.slice(0, 5), nunder3: under3.length, belowFirst: belowFirst.slice(0, 5), nbelowFirst: belowFirst.length,
             wideOver: wideOver.slice(0, 5), nwideOver: wideOver.length, wideOff: wideOff.slice(0, 5), nwideOff: wideOff.length };
  });

  // --- the carousel: first paint, then sharp ---------------------------------------------
  const heroHost = document.getElementById("guideHero");
  document.getElementById("lightbox").hidden = true;      // the viewer is shut (a page has none until it opens)
  const heroImg = mkImg(); heroImg.clientHeight = 300;
  const heroParts = {};
  heroHost.querySelector = (q) => (q === ".heroimg" ? heroImg : (heroParts[q] || (heroParts[q] = __mkEl())));
  scr(1512, 860, 2); heroHost.clientWidth = 1158;
  let s1 = big("Luxor.jpg", 5650), s2 = big("Giza.jpg", 10104, 3.2), s3 = small("Gate.jpg", 1920);
  heroUrls = [s1, s2, s3]; heroIdx = 0; ccGuideIso = "EG";
  T("hero", () => {
    LOADS.length = 0; showHero();
    const first = heroImg.src, warmed = LOADS.slice();
    flush();
    const sharp = heroImg.src;
    LOADS.length = 0; showHero();         // the credits landing redraw the slide: no reload
    const again = LOADS.slice();
    return { first: px(first), firstWas: px(oldHero(s1, 1158, 2)), warmed: warmed.map(px), sharp: px(sharp), again: again.length };
  });
  T("heroGate", () => {
    heroIdx = 2; LOADS.length = 0; showHero(); const first = heroImg.src; flush();
    return { first: px(first), firstWas: px(oldHero(s3, 1158, 2)), sharp: heroImg.src };
  });
  T("hero1x", () => {           // a 1x desktop: the first size is already sharp, nothing more is asked
    scr(1920, 1000, 1); heroIdx = 0; heroImg._photo = heroImg._pre = null; LOADS.length = 0; showHero(); flush();
    return LOADS.map(px);
  });
  T("saveData", () => {
    scr(1512, 860, 2); navigator.connection = { saveData: true };
    heroImg._pre = null;       // nothing warmed at another screen's size (hero1x's 1x copy): the slide's first size at 2x
    heroIdx = 1; LOADS.length = 0; showHero(); flush();
    navigator.connection = undefined;
    return LOADS.map(px);
  });
  T("lean", () => {            // a connection the browser rates below 4G: no sharper copy either
    scr(1512, 860, 2); navigator.connection = { effectiveType: "3g" };
    heroIdx = 0; heroImg._photo = heroImg._pre = null; LOADS.length = 0; showHero(); flush();
    navigator.connection = undefined;
    return LOADS.map(px);
  });
  T("heroWait", () => {        // the sharp copy waits for the first copy, 800ms and the next slide's warm load
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = heroImg._pre = null; LOADS.length = 0; TIMERS.length = 0;
    showHero();
    flush1();                  // the first copy and the warm load land; the 800ms timer is set
    const afterLoad = LOADS.slice(2).map(px);
    flush1();                  // the timer: now the sharp copy is asked
    const afterTimer = LOADS.slice(2).map(px), timers = TIMERS.slice();
    flush();
    heroIdx = 2; heroImg._photo = heroImg._pre = null; LOADS.length = 0;
    const warm = heroSrc(0, "first");
    HOLD[warm] = 1; showHero(); flush(); delete HOLD[warm];
    return { timers, afterLoad, afterTimer, held: LOADS.map(px) };
  });
  T("heroCancel", () => {      // a slide change drops the sharp load in flight
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = heroImg._pre = null; LOADS.length = 0;
    showHero(); flush1(); flush1();
    const sharp = LOADS[LOADS.length - 1];
    heroStep(1);
    const cancelled = LOADS.indexOf("") >= 0;
    flush();
    return { sharp: px(sharp), cancelled, once: LOADS.filter((u) => u === sharp).length, giza: heroImg.src.indexOf("Giza") >= 0 };
  });

  // --- the viewer from the carousel ----------------------------------------------------
  const lb = document.getElementById("lightbox"), lbImg = mkImg(), parts = {};
  lb.querySelector = (q) => (q === ".lbimg" ? lbImg : (parts[q] || (parts[q] = __mkEl())));
  lb.querySelectorAll = () => [];
  lb.hidden = true;
  T("viewer", () => {
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = heroImg._pre = null; showHero(); flush();
    LOADS.length = 0; openLightbox();
    const have = lbImg.src, asked = LOADS.slice();
    flush();
    return { have: px(have), asked: asked.map(px), shown: px(lbImg.src), maxW: lbImg.style.maxWidth };
  });
  T("viewerFail", () => {      // Gate.jpg, a 1920px original: its 1920 step fails; the carousel's 1280 stays, never the raw file
    LOADS.length = 0; FAIL[viewerSrc(s3)] = 1; heroStep(-1); flush();
    const shown = lbImg.src; delete FAIL[viewerSrc(s3)];
    closeLightbox();
    return { px: px(shown), raw: LOADS.filter((u) => u === s3.thumb).length };
  });
  T("behindViewer", () => {    // the carousel doesn't sharpen behind the open viewer; closing it picks up
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = heroImg._pre = null;
    showHero(); openLightbox(); flush();
    const whileOpen = px(heroImg.src), viewer = px(lbImg.src);
    closeLightbox(); flush();
    return { whileOpen, viewer, afterClose: px(heroImg.src) };
  });
  T("viewerPortrait", () => {  // a portrait one arrow away: warmed and shown at the viewer's 960, not its 1920 cover crop
    const keep = heroUrls, tower = big("Dom.jpg", 3062, 0.62);
    scr(1280, 800, 2); heroUrls = [s1, tower, s3]; heroIdx = 0; heroImg._photo = heroImg._pre = null;
    showHero(); flush(); LOADS.length = 0; openLightbox();
    const warmed = LOADS.slice(-2).map(px);
    flush(); LOADS.length = 0; heroStep(1);           // the carousel behind starts its 1920; the viewer doesn't wait for it
    const shown = px(lbImg.src), carousel = px(heroImg.src);
    flush(); const after = px(lbImg.src);
    closeLightbox(); flush();
    heroUrls = keep; heroIdx = 0; heroImg._photo = heroImg._pre = null; scr(1512, 860, 2);
    return { warmed, shown, carousel, after };
  });
  T("noRaw", () => {           // an unscaled 1916px portrait (Madagascar's 6.8 MB lemur): the viewer never asks the file
    const lem = small("Lemur.jpg", 1916, 0.75), r = {};
    heroUrls = [lem, s1]; heroIdx = 0; heroImg._photo = heroImg._pre = null;
    scr(1920, 1000, 1); LOADS.length = 0; showHero(); flush(); openLightbox(); flush();
    r.x1 = { raw: LOADS.filter((u) => u === lem.thumb).length, shown: px(lbImg.src) };
    closeLightbox();
    scr(1512, 860, 2); heroIdx = 1; heroImg._photo = heroImg._pre = null; showHero(); flush(); openLightbox(); flush();
    LOADS.length = 0; heroStep(1); flush();
    r.arrow = { raw: LOADS.filter((u) => u === lem.thumb).length, shown: px(lbImg.src) };
    closeLightbox(); flush();
    r.hero = px(heroImg.src);
    heroUrls = [s1, s2, s3]; heroIdx = 0; heroImg._photo = heroImg._pre = null;
    return r;
  });

  // --- 3x phones: the first paint as before, then the sharp copy, then the next slide ---------
  const PH = [];               // every URL the phone cases ask
  const phone = (w, h, urls, sw, sh) => {        // a new carousel on a 3x phone (box w x h; the screen 390x844, or sw x sh)
    scr(sw || 390, sh || 844, 3); heroHost.clientWidth = w; heroImg.clientHeight = h;
    heroCancel(heroImg); heroImg._photo = heroImg._pre = null; heroImg._shown = false; heroImg._bad = null;
    heroUrls = urls; heroIdx = 0; LOADS.length = 0; EV.length = 0; IDLE.length = 0;
  };
  const desk = () => { heroUrls = [s1, s2, s3]; heroIdx = 0; heroImg._photo = heroImg._pre = null; heroHost.clientWidth = 1158; heroImg.clientHeight = 300; scr(1512, 860, 2); };
  T("phoneFlow", () => {       // Luxor (5650px, 3:2) then Giza (a 3.2 panorama) in a 360x220 box
    phone(360, 220, [s1, s2, s3]);
    showHero();
    const first = heroImg.src, before = LOADS.map(tg);
    flush(); PH.push(...LOADS);
    const at = (e) => EV.indexOf(e), last = (e) => EV.lastIndexOf(e);
    return { first: tg(first), frozen: first === oldHero(s1, 360, 3), before, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src),
      // load, then at once the next slide (Giza), before the first copy decodes or the page goes idle; once
      // Giza is in, the first copy decoded and the page idle (after Giza landed), the sharp copy, decoded before the swap
      order: at("loaded Luxor@960") < at("ask Giza@3840") && EV.indexOf("loaded Luxor@960") === EV.indexOf("ask Giza@3840") - 1
        && at("ask Giza@3840") < at("decoded Luxor@960") && at("ask Giza@3840") < at("idle?")
        && at("loaded Giza@3840") < at("ask Luxor@1280") && at("decoded Luxor@960") < at("ask Luxor@1280")
        && EV.indexOf("idle", at("loaded Giza@3840")) > 0 && EV.indexOf("idle", at("loaded Giza@3840")) < at("ask Luxor@1280")
        && at("decoded Luxor@1280") < last("ask Luxor@1280"),
      idle: IDLE.slice(), ev: EV.slice(0, 16) };
  });
  T("phoneSafari", () => {     // no requestIdleCallback (Safari): the next slide is asked at the load, not after the 800ms wait
    const ric = requestIdleCallback; requestIdleCallback = undefined;
    phone(360, 220, [s1, s2, s3]); TIMERS.length = 0;
    showHero(); flush(); PH.push(...LOADS);
    requestIdleCallback = ric;
    const at = (e) => EV.indexOf(e);
    return { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src), timers: TIMERS.slice(),
             warmFirst: at("ask Giza@3840") > 0 && at("ask Giza@3840") < at("timer800"),
             sharpAfter: at("timer800") < at("ask Luxor@1280") && at("loaded Giza@3840") < at("ask Luxor@1280") };
  });
  T("phoneLater", () => {      // an arrow: Giza's sharp size at once (the one warmed), then Gate's warmed; then Gate, Luxor
    LOADS.length = 0; EV.length = 0;
    heroStep(1); const now = LOADS.map(tg); flush(); PH.push(...LOADS);
    const one = { now, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; heroStep(1); const now2 = LOADS.map(tg); flush(); PH.push(...LOADS);
    return { one, two: { now: now2, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) } };
  });
  T("phoneBack", () => {       // back to the first slide: its sharp copy, already in, is all that is asked
    LOADS.length = 0; heroIdx = 1; heroStep(-1); const now = LOADS.map(tg); flush(); PH.push(...LOADS);
    return { now, shown: tg(heroImg.src) };
  });
  T("phonePano", () => {       // a panorama first (ar 2.4: 528 CSS px, 1584 device px): its first 1280, then 1920
    phone(360, 220, [big("Pano.jpg", 10104, 2.4), s1]);
    showHero(); const before = LOADS.map(tg); flush(); PH.push(...LOADS);
    return { before, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
  });
  T("phone726", () => {        // a 726x300 box at 3x (past 640): the first 1920 as before, and nothing sharper (1920 at most)
    phone(726, 300, [s1, s2, s3]);
    showHero(); const first = heroImg.src; flush(); PH.push(...LOADS);
    return { first: tg(first), frozen: first === oldHero(s1, 726, 3), asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
  });
  T("phoneWide", () => {       // held sideways (844x390@3, an 802x300 box): 1920 at most, a tap and the viewer too
    phone(802, 300, [s1, s2, s3], 844, 390);
    showHero(); const first = heroImg.src, before = LOADS.map(tg); flush(); PH.push(...LOADS);
    const one = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; heroStep(1); flush(); PH.push(...LOADS);
    const two = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; heroStep(1); flush(); PH.push(...LOADS);
    const three = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    return { first: tg(first), frozen: first === oldHero(s1, 802, 3), before, one, two, three };
  });
  T("phoneLean", () => {       // Save-Data or a 2G/3G link: the carousel as before (first sizes, the next warmed at once)
    const r = {};
    for (const [k, c] of [["save", { saveData: true }], ["3g", { effectiveType: "3g" }], ["2g", { effectiveType: "2g" }],
                          ["slow", { effectiveType: "slow-2g" }], ["4g", { effectiveType: "4g" }]]) {
      phone(360, 220, [s1, s2, s3]); navigator.connection = c;
      showHero(); const before = LOADS.map(tg); flush(); const asked = uniq(LOADS).map(tg);
      LOADS.length = 0; heroStep(1); flush();
      r[k] = { before, asked, arrow: uniq(LOADS).map(tg) };
      navigator.connection = undefined;
    }
    return r;
  });
  T("phoneViewer", () => {     // the viewer over the phone carousel: an arrow's copy that fails shows the API's URL
    phone(360, 220, [s1, s2, s3]); showHero(); flush();
    openLightbox(); const have = tg(lbImg.src); flush();
    LOADS.length = 0; const q = lbQuick(1); FAIL[q] = 1;
    heroStep(1); const arrow = tg(lbImg.src); flush(); delete FAIL[q];
    const r = { have, quick: tg(q), arrow, shown: tg(lbImg.src), broken: !lbImg.src };
    closeLightbox(); flush(); PH.push(...LOADS);
    return r;
  });
  T("phoneSteps", () => PH.filter((u) => u && !STEPS.has(px(u))).map(tg));
  T("phoneSharpFail", () => {  // the sharp copy fails: the API's own 1920 instead; an arrow back never asks the failed one twice
    phone(360, 220, [s1, s2]); const sharp = photoAt(s1, 360, "hero"); FAIL[sharp] = 1;
    showHero(); flush(); const shown = tg(heroImg.src);
    heroStep(1); flush(); LOADS.length = 0; heroStep(-1); flush(); delete FAIL[sharp];
    return { shown, back: tg(heroImg.src), asked: LOADS.map(tg), broken: !heroImg.src };
  });
  T("phoneAllFail", () => {   // every sharper copy fails: the first copy stays on screen, the next slide still warms
    phone(360, 220, [s1, s2]); const sharp = photoAt(s1, 360, "hero"); FAIL[sharp] = 1; FAIL[s1.thumb] = 1;
    showHero(); flush(); delete FAIL[sharp]; delete FAIL[s1.thumb];
    return { shown: tg(heroImg.src), asked: uniq(LOADS).map(tg) };
  });
  T("phoneTap", () => {        // a tap once the next slide's warm load is in: it shows that copy, and the slide on show's sharp copy never raced it
    phone(360, 220, [s1, s2, s3]);
    showHero();
    for (let i = 0; i < 30 && EV.indexOf("loaded Giza@3840") < 0; i++) flush1();
    const before = EV.slice(), warm = LOADS.filter((u) => /Giza/.test(u));
    LOADS.length = 0; heroStep(1); const now = LOADS.slice();
    flush(); PH.push(...LOADS);
    return { sharpBefore: before.indexOf("ask Luxor@1280") >= 0, warm: warm.map(tg), now: now.map(tg), same: now[0] === warm[0], shown: tg(heroImg.src) };
  });
  T("phoneTapHeld", () => {    // the next slide's warm load still in flight: the slide on show waits; a tap asks that same URL (one load)
    phone(360, 220, [s1, s2, s3]); const w = photoAt(s2, 220 * 3.2, "hero"); HOLD[w] = 1;
    showHero(); flush(); const asked = uniq(LOADS).map(tg);
    LOADS.length = 0; heroStep(1); const now = LOADS.map(tg);
    delete HOLD[w]; flush(); PH.push(...LOADS);
    return { asked, now, shown: tg(heroImg.src) };
  });
  T("phoneBehind", () => {     // an arrow in the open viewer onto a panorama: the carousel behind asks the viewer's copy, nothing sharper
    phone(360, 220, [s1, s2, s3]); showHero(); flush();
    openLightbox(); flush();
    LOADS.length = 0; heroStep(1); const now = uniq(LOADS).map(tg), same = heroImg.src === lbImg.src;
    flush(); const open = uniq(LOADS).map(tg);
    LOADS.length = 0; closeLightbox(); flush(); PH.push(...LOADS);
    return { now, same, open, quick: tg(lbQuick(1)), closed: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
  });
  T("phoneBadOnce", () => {    // a warm load that fails (Giza's 3840) and a viewer neighbour's that fails (Gate's 1280): each asked once
    phone(360, 220, [s1, s2, s3]); const w = photoAt(s2, 220 * 3.2, "hero"), q = lbQuick(2); FAIL[w] = 1; FAIL[q] = 1;
    showHero(); flush(); heroStep(1); flush(); const shown = tg(heroImg.src);
    openLightbox(); flush(); closeLightbox(); flush(); openLightbox(); flush(); closeLightbox(); flush();
    delete FAIL[w]; delete FAIL[q];
    return { w: tg(w), q: tg(q), nw: LOADS.filter((u) => u === w).length, nq: LOADS.filter((u) => u === q).length, shown, bad: (heroImg._bad || []).map(tg) };
  });
  T("phoneViewerBad", () => {  // the carousel's sharp copies fail (Luxor's 1280 and the API's 1920): the viewer opened on it never asks them again
    phone(360, 220, [s1, s2, s3]); const a = photoAt(s1, 360, "hero"), b = s1.thumb; FAIL[a] = 1; FAIL[b] = 1;
    showHero(); flush(); openLightbox(); flush(); const shown = tg(lbImg.src); closeLightbox(); flush();
    delete FAIL[a]; delete FAIL[b];
    return { a: tg(a), na: LOADS.filter((u) => u === a).length, nb: LOADS.filter((u) => u === b).length, shown, broken: !lbImg.src };
  });
  T("heroTextSync", () => {    // alt, counter and credit move with the photo: from cache at once, a slide still loading waits, failed for good moves
    const t1 = Object.assign({}, s1, { place: "Karnak" }), t2 = Object.assign({}, s2, { place: "Giza Plateau" }), t3 = Object.assign({}, s3, { place: "Cairo Gate" });
    phone(360, 220, [t1, t2, t3]); CACHE = {}; heroImg._drawn = null;
    const hc = heroHost.querySelector(".herocount"), cr = heroHost.querySelector(".herocredit"), st = () => [hc.textContent, heroImg.alt.split(",")[0], /Giza|Gate|Luxor/.exec(cr.innerHTML) + ""];
    hc.textContent = ""; cr.innerHTML = ""; heroImg.alt = "";
    showHero(); const r = { start: st() };
    flush(); r.loaded = st();
    const gw = heroSrc(2); HOLD[gw] = 1;
    heroStep(1); r.tapWarm = st();                   // Giza's sharp copy warmed: in at once
    flush();
    heroStep(1); r.tapHeld = st();                   // Gate's warm still in flight
    flush(); r.stillHeld = st();
    release(gw); flush(); r.landed = st();
    heroStep(1); r.backCached = st(); flush();       // back to Karnak, cached
    const f2 = [heroSrc(1, "hero"), photoHeld(t2), heroSrc(1, "first")]; f2.forEach((u) => { FAIL[u] = 1; delete CACHE[u]; });
    heroStep(1); r.failNow = st(); flush(); r.failed = st();
    f2.forEach((u) => { delete FAIL[u]; });
    CACHE = null;
    return r;
  });
  T("viewerTextSync", () => {  // the viewer: an arrow onto a copy still loading keeps the count, credit and alt with the photo shown
    phone(360, 220, [s1, s2, s3]); CACHE = {};
    showHero(); flush(); openLightbox(); flush();
    const lc = lb.querySelector(".lbcount"), lcr = lb.querySelector(".lbcredit"), st = () => [lc.textContent, /Giza|Gate|Luxor/.exec(lcr.innerHTML) + ""];
    const r = { open: st() };
    const q = lbQuick(1); delete CACHE[q]; HOLD[q] = 1;
    heroStep(1); r.arrow = st(); flush(); r.held = st();
    release(q); flush(); r.landed = st();
    closeLightbox(); flush(); CACHE = null;
    return r;
  });
  T("phoneDeskIdle", () => {   // a desktop after the phone cases: as before (first sizes, the next slide at once, 800ms)
    desk(); heroImg._shown = false; LOADS.length = 0; TIMERS.length = 0; IDLE.length = 0;
    showHero(); const before = LOADS.map(tg); flush();
    return { before, asked: uniq(LOADS).map(tg), idle: IDLE.length, timer: TIMERS.indexOf(800) >= 0 };
  });

  // --- re-pick on a bigger box (round 21): a phone turned sideways, a window widened ---------------------
  const RPS = {};              // every URL the re-pick cases ask, by pass ("" the old form, "N" the new)
  const settle = (el, w) => { el.clientWidth = w; resized(el); flush(); };    // the observer notes the width
  T("watchWidth", () => {      // the watcher itself: its first call notes the width, a height change is none, a storm settles once
    const el = __mkEl(), hits = [], f = () => hits.push(el.clientWidth);
    el.clientWidth = 600; TIMERS.length = 0; watchWidth(el, f); flush();
    const first = hits.length;
    el.clientHeight = 500; resized(el); flush(); const height = hits.length;
    EV.length = 0;
    el.clientWidth = 700; resized(el); el.clientWidth = 650; resized(el); el.clientWidth = 900; resized(el); flush();
    const storm = hits.slice(), timers = EV.filter((e) => /^timer/.test(e));
    el.clientWidth = 500; resized(el); flush(); const shrink = hits.length;
    el.clientWidth = 0; resized(el); flush(); el.clientWidth = 800; resized(el); flush();         // hidden, back wider than it was
    const back = hits.slice();
    el.clientWidth = 1200; resized(el); el.clientWidth = 800; resized(el); flush();              // wider and back within the wait: nothing
    watchWidth(el, f); flush();                                                                   // a second call adds no second observer
    const there = hits.length;
    // a turn hidden within the wait (its tab switched away), shown again at the turned width: it counts, once
    el.clientWidth = 360; resized(el); flush(); const pre = hits.length;
    el.clientWidth = 802; resized(el); el.clientWidth = 0; resized(el); flush();                 // the wait ends while it is hidden
    el.clientWidth = 802; resized(el); flush(); el.clientHeight = 300; resized(el); flush();
    return { first, height, storm, timers, shrink, back, there, twice: ROS.filter((o) => o.els.indexOf(el) >= 0).length, hidden: hits.slice(pre) };
  });
  // The viewer's photo as lbFit draws it on this screen, min(94vw, 90vh x its shape, its original): .lbimg's width,
  // what the viewer's watch sees (0 once the viewer is shut: display: none).
  const lbDraw = () => { const p = lbSingle || heroUrls[heroIdx], ow = photoOW(p);
    return lb.hidden ? 0 : Math.round(Math.min(window.innerWidth * 0.94, p.ar ? window.innerHeight * 0.9 * p.ar : Infinity, ow || Infinity)); };
  const lbTurn = () => { lbImg.clientWidth = lbDraw(); resized(lbImg); };
  // The re-pick cases, run on the old URL form (sfx "", big/small) and again on the new one (sfx "N", bigN/smallN:
  // s1-s3 swapped for their new-form twins): the same picks either way.
  const repickCases = (sfx, B) => {
  const RP = RPS[sfx] = [];
  T("repickDesk" + sfx, () => {      // a desktop window loaded narrow (a 640px box at 2x) then widened
    desk(); heroUrls = [s1, s3, s2]; heroImg._shown = false; heroImg._bad = null; scr(1280, 800, 2);
    settle(heroHost, 640); heroImg._photo = heroImg._pre = null; LOADS.length = 0;
    showHero(); flush(); RP.push(...LOADS);
    const before = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; heroHost.clientWidth = 982; resized(heroHost); const early = LOADS.length;
    flush(); RP.push(...LOADS);
    const grown = { early, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; heroHost.clientWidth = 640; resized(heroHost); flush(); const shrink = LOADS.length;
    LOADS.length = 0; scr(1512, 860, 2); heroHost.clientWidth = 1158; resized(heroHost); flush(); RP.push(...LOADS);
    const again = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; heroStep(1); const tapNow = LOADS.map(tg); flush(); RP.push(...LOADS);
    return { before, grown, shrink, again, tap: { now: tapNow, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) } };
  });
  T("repickPhone" + sfx, () => {     // a 3x phone turned sideways (390x844 -> 844x390: a 360x220 box -> 802x300) and back
    phone(360, 220, [s1, s2, s3]); settle(heroHost, 360);
    showHero(); flush(); RP.push(...LOADS);
    const before = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; TIMERS.length = 0;
    scr(844, 390, 3); heroHost.clientWidth = 802; heroImg.clientHeight = 300; resized(heroHost);
    const early = LOADS.length; flush(); RP.push(...LOADS);
    const turned = { early, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src), wait: TIMERS.slice() };
    // a tap: slide 2's warm copy (its upright 3840) is shown as it is, nothing asked for it again
    LOADS.length = 0; heroStep(1); const tapNow = LOADS.map(tg); flush(); RP.push(...LOADS);
    const tap = { now: tapNow, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    // upright again: a shrink asks nothing (Giza would want 3840 upright; it has it)
    LOADS.length = 0; scr(390, 844, 3); heroHost.clientWidth = 360; heroImg.clientHeight = 220; resized(heroHost); flush();
    return { before, turned, tap, back: LOADS.map(tg) };
  });
  T("repickWarm" + sfx, () => {      // the next slide warmed upright at a size too small sideways: shown at once on a tap, then sharpened
    phone(360, 220, [s2, s1, s3]); settle(heroHost, 360);
    showHero(); flush(); RP.push(...LOADS);
    const before = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; scr(844, 390, 3); heroHost.clientWidth = 802; heroImg.clientHeight = 300; resized(heroHost); flush(); RP.push(...LOADS);
    const turned = { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src) };
    LOADS.length = 0; EV.length = 0; heroStep(1); const tapNow = LOADS.map(tg); flush(); RP.push(...LOADS);
    const at = (e) => EV.indexOf(e);
    return { before, turned, tap: { now: tapNow, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src),
             order: at("ask Gate@1920") > 0 && at("ask Gate@1920") < at("ask Luxor@1920") } };
  });
  T("repickStorm" + sfx, () => {     // a rotation storm (several widths before it settles): one wait, one request
    phone(360, 220, [s1, s2, s3]); settle(heroHost, 360);
    showHero(); flush(); LOADS.length = 0; EV.length = 0;
    scr(844, 390, 3); heroImg.clientHeight = 300;
    for (const w of [500, 640, 760, 700, 802]) { heroHost.clientWidth = w; resized(heroHost); }
    flush(); RP.push(...LOADS);
    return { asked: uniq(LOADS).map(tg), shown: tg(heroImg.src), fired: EV.filter((e) => /^timer/.test(e)) };
  });
  T("repickEarly" + sfx, () => {     // turned sideways before the first copy is in: nothing more is asked until it has loaded
    phone(360, 220, [s1, s2, s3]); settle(heroHost, 360);
    const f = photoAt(s1, 360, "first"); HOLD[f] = 1;
    showHero(); flush();
    scr(844, 390, 3); heroHost.clientWidth = 802; heroImg.clientHeight = 300; resized(heroHost); flush();
    const held = uniq(LOADS).map(tg);
    release(f); flush(); RP.push(...LOADS);
    return { held, asked: uniq(LOADS).map(tg), shown: tg(heroImg.src), first: tg(f), frozen: f === oldHero(s1, 360, 3) };
  });
  T("repickMidSlide" + sfx, () => {  // a slide change while the re-pick's copy is on its way: dropped, never drawn on the next slide
    phone(360, 220, [s1, s2, s3]); settle(heroHost, 360); showHero(); flush();
    scr(844, 390, 3); heroImg.clientHeight = 300;
    const want = (heroHost.clientWidth = 802, heroSrc(0)); HOLD[want] = 1;
    LOADS.length = 0; resized(heroHost); flush();
    const asked = LOADS.map(tg);
    heroStep(1); const cancelled = LOADS.indexOf("") >= 0;
    release(want); delete HOLD[want]; flush(); RP.push(...LOADS);
    return { asked, cancelled, shown: tg(heroImg.src), luxorOn: /Luxor/.test(heroImg.src) };
  });
  T("repickInFlight" + sfx, () => {  // a sharper copy on its way when the box grows: a smaller one is dropped for the bigger ask, one as big is left to land
    phone(360, 220, [s1, s2, s3]); settle(heroHost, 360);
    const up = photoAt(s1, 360, "hero"); HOLD[up] = 1;           // the upright sharp copy (1280), still loading
    showHero(); flush();
    const before = uniq(LOADS).map(tg); LOADS.length = 0;
    scr(844, 390, 3); heroHost.clientWidth = 802; heroImg.clientHeight = 300; resized(heroHost); flush();
    const turned = { asked: LOADS.map(tg), shown: tg(heroImg.src) };
    release(up); delete HOLD[up]; flush();
    const r = { before, turned, after: tg(heroImg.src) };
    desk(); heroImg._bad = null; settle(heroHost, 1158); heroImg._photo = heroImg._pre = null;
    const sharp = photoAt(s1, 1158, "hero"); HOLD[sharp] = 1;    // the desktop's 3840, still loading
    showHero(); flush(); LOADS.length = 0;
    heroHost.clientWidth = 1240; resized(heroHost); flush();     // wider, and 3840 still holds what it needs
    r.desk = { asked: LOADS.map(tg) };
    release(sharp); delete HOLD[sharp]; flush(); r.desk.shown = tg(heroImg.src);
    return r;
  });
  T("repickFail" + sfx, () => {      // the re-pick's size fails: what is shown stays, and that size is never asked again
    phone(360, 220, [s1, s2, s3]); settle(heroHost, 360); showHero(); flush();
    scr(844, 390, 3); heroImg.clientHeight = 300; heroHost.clientWidth = 802;
    const want = heroSrc(0); FAIL[want] = 1; LOADS.length = 0;
    resized(heroHost); flush();
    const shown = tg(heroImg.src);
    scr(390, 844, 3); heroHost.clientWidth = 360; heroImg.clientHeight = 220; resized(heroHost); flush();
    scr(844, 390, 3); heroHost.clientWidth = 802; heroImg.clientHeight = 300; resized(heroHost); flush();
    delete FAIL[want];
    return { want: tg(want), n: LOADS.filter((u) => u === want).length, shown, after: tg(heroImg.src), broken: !heroImg.src };
  });
  T("repickLean" + sfx, () => {      // Save-Data or a 3G link: turning or widening asks nothing
    const r = {};
    for (const [k, c] of [["save", { saveData: true }], ["3g", { effectiveType: "3g" }]]) {
      phone(360, 220, [s1, s2, s3]); settle(heroHost, 360); navigator.connection = c;
      showHero(); flush(); LOADS.length = 0;
      scr(844, 390, 3); heroHost.clientWidth = 802; heroImg.clientHeight = 300; resized(heroHost); flush();
      const phoneAsk = LOADS.map(tg);
      desk(); heroImg._bad = null; scr(1280, 800, 2); settle(heroHost, 640); heroImg._photo = heroImg._pre = null; showHero(); flush(); LOADS.length = 0;
      heroHost.clientWidth = 982; resized(heroHost); flush();
      const deskAsk = LOADS.map(tg);
      phone(360, 220, [s1, s2, s3]); settle(heroHost, 360); showHero(); flush();
      openLightbox(); lbTurn(); flush(); LOADS.length = 0;
      scr(844, 390, 3); lbTurn(); flush();
      r[k] = { phone: phoneAsk, desk: deskAsk, viewer: LOADS.map(tg) };
      closeLightbox(); flush(); lbTurn();
      navigator.connection = undefined;
    }
    return r;
  });
  T("repickViewer" + sfx, () => {    // the viewer open while the phone turns: the viewer asks its bigger copy, the carousel waits for it to close
    phone(360, 220, [s1, s2, s3]); settle(heroHost, 360); showHero(); flush();
    openLightbox(); lbTurn(); flush();
    const open = tg(lbImg.src);
    LOADS.length = 0;
    scr(844, 390, 3); lbTurn(); heroHost.clientWidth = 802; heroImg.clientHeight = 300; resized(heroHost); flush(); RP.push(...LOADS);
    const turned = { asked: uniq(LOADS).map(tg), viewer: tg(lbImg.src), carousel: tg(heroImg.src) };
    LOADS.length = 0; closeLightbox(); flush(); RP.push(...LOADS);
    const closed = { asked: uniq(LOADS).map(tg), carousel: tg(heroImg.src) };
    // the things-to-do viewer turned too: up to the screen's size, once
    scr(390, 844, 3); lbTurn();
    const act = B("Sphinx.jpg", 3872); openLightboxSingle(act); lbTurn(); flush();
    const single0 = tg(lbImg.src);
    LOADS.length = 0; scr(844, 390, 3); lbTurn(); flush(); RP.push(...LOADS);
    const single = { start: single0, asked: uniq(LOADS).map(tg), shown: tg(lbImg.src) };
    closeLightbox(); flush(); lbTurn();
    return { open, turned, closed, single };
  });
  T("repickViewerTall" + sfx, () => {   // the viewer's photo drawn wider on a screen no wider: a portrait turned upright, a window made taller
    const r = {}, tower = B("Tower.jpg", 4347, 0.56), torii = B("Torii.jpg", 5765, 1.5);
    // Elizabeth Tower (its height holds it in the viewer): 197 CSS px across at 844x390@3 (its 960), 367 upright (1280)
    phone(802, 300, [s1, s2, s3], 844, 390); settle(heroHost, 802); showHero(); flush();
    openLightboxSingle(tower); lbTurn(); flush();
    const start = { w: lbImg.clientWidth, shown: tg(lbImg.src) }; LOADS.length = 0;
    scr(390, 844, 3); lbTurn(); flush(); RP.push(...LOADS);
    r.upright = { start, w: lbImg.clientWidth, asked: uniq(LOADS).map(tg), shown: tg(lbImg.src) };
    closeLightbox(); flush(); lbTurn();
    // a desktop window made taller, 1280x500 -> 1280x1000 at 2x: a 3:2 photo from 675 CSS px (its 1920) to 1203 (3840)
    desk(); scr(1280, 500, 2); settle(heroHost, 1158); showHero(); flush();
    openLightboxSingle(torii); lbTurn(); flush();
    const start2 = { w: lbImg.clientWidth, shown: tg(lbImg.src) }; LOADS.length = 0;
    scr(1280, 1000, 2); lbTurn(); flush(); RP.push(...LOADS);
    r.taller = { start: start2, w: lbImg.clientWidth, asked: uniq(LOADS).map(tg), shown: tg(lbImg.src) };
    LOADS.length = 0; scr(1280, 500, 2); lbTurn(); flush(); r.shorter = LOADS.map(tg);
    closeLightbox(); flush(); lbTurn();
    return r;
  });
  T("repickViewerBad" + sfx, () => {    // the viewer's bigger copy and the API's own URL fail: each asked once, what is shown stays
    const r = {}, tower = B("Tower.jpg", 4347, 0.56);
    // a things-to-do photo (the open's own list, lb._sbad): upright, sideways, upright again
    phone(802, 300, [s1, s2, s3], 844, 390); settle(heroHost, 802); showHero(); flush();
    openLightboxSingle(tower); lbTurn(); flush();
    scr(390, 844, 3); const want = viewerSrc(tower), held = photoHeld(tower); FAIL[want] = FAIL[held] = 1; LOADS.length = 0;
    lbTurn(); flush(); scr(844, 390, 3); lbTurn(); flush(); scr(390, 844, 3); lbTurn(); flush();
    r.single = { want: tg(want), n: LOADS.filter((u) => u === want).length, nHeld: LOADS.filter((u) => u === held).length, shown: tg(lbImg.src) };
    delete FAIL[want]; delete FAIL[held]; closeLightbox(); flush(); lbTurn();
    // the carousel's viewer (the carousel's list, img._bad): a window widened, 640 -> 1280 at 2x, narrowed, widened again
    desk(); heroImg._bad = null; scr(640, 800, 2); settle(heroHost, 598); heroImg._photo = heroImg._pre = null; showHero(); flush();
    openLightbox(); lbTurn(); flush();
    scr(1280, 800, 2); const w2 = viewerSrc(s1), h2 = photoHeld(s1); FAIL[w2] = FAIL[h2] = 1; LOADS.length = 0;
    lbTurn(); flush(); scr(640, 800, 2); lbTurn(); flush(); scr(1280, 800, 2); lbTurn(); flush();
    r.carousel = { want: tg(w2), n: LOADS.filter((u) => u === w2).length, nHeld: LOADS.filter((u) => u === h2).length, shown: tg(lbImg.src) };
    delete FAIL[w2]; delete FAIL[h2]; closeLightbox(); flush(); lbTurn();
    return r;
  });
  T("repickSteps" + sfx, () => RP.filter((u) => u && !STEPS.has(px(u))).map(tg));
  };
  repickCases("", big);
  // the new form: thumbs on thumb.wikimedia.org, originals on upload, utm tails on both
  const olds = [s1, s2, s3];
  s1 = bigN("Luxor.jpg", 5650); s2 = bigN("Giza.jpg", 10104, 3.2); s3 = smallN("Gate.jpg", 1920);
  repickCases("N", bigN);
  [s1, s2, s3] = olds;
  // every URL the new-form pass asks: a /thumb/ step on thumb.wikimedia.org, an original on upload, each with its tail
  T("repickFormN", () => RPS.N.filter((u) => u && (!/[?]utm_source=en\.wikipedia\.org&utm_campaign=api&utm_content=[a-z_]+$/.test(u)
    || (/\/thumb\//.test(u) ? !/^https:\/\/thumb\.wikimedia\.org\//.test(u) : !/^https:\/\/upload\.wikimedia\.org\//.test(u)))).map((u) => u.slice(0, 120)));
  T("repickFormNn", () => RPS.N.filter((u) => u).length);
  scr(1512, 860, 2); settle(heroHost, 1158);
  desk();

  // --- the viewer from a things-to-do photo ----------------------------------------------
  scr(1512, 860, 2);
  const act = big("Sphinx.jpg", 3872), hotel = small("LuxorHotels.jpg", 800, 800 / 530);
  T("single", () => {
    LOADS.length = 0; openLightboxSingle(act);
    const start = lbImg.src, w = lbImg.style.width, ar = lbImg.style.aspectRatio; flush(); const end = lbImg.src; closeLightbox();
    return { start: px(start), end: px(end), maxW: lbImg.style.maxWidth, w, ar };
  });
  T("singleFail", () => {
    FAIL[viewerSrc(act)] = 1; openLightboxSingle(act); flush();
    const end = lbImg.src; delete FAIL[viewerSrc(act)]; closeLightbox();
    return { end: end === act.thumb, px: px(end) };
  });
  T("singleSmall", () => {
    openLightboxSingle(hotel); const start = lbImg.src; flush(); const end = lbImg.src; const maxW = lbImg.style.maxWidth; closeLightbox();
    return { start: px(start), end: px(end), maxW };
  });
  T("singleSmallFail", () => {
    FAIL[viewerSrc(hotel)] = 1; openLightboxSingle(hotel); flush();
    const end = lbImg.src; delete FAIL[viewerSrc(hotel)]; closeLightbox();
    return end === hotel.full;
  });
  T("singleBroken", () => {    // the row's copy and the sharp one both fail: the API's 1920 thumb, never a broken image
    const sm = wmThumbAt(act.thumb, 330, act.w); FAIL[sm] = 1; FAIL[viewerSrc(act)] = 1;
    openLightboxSingle(act); flush(); const end = lbImg.src; delete FAIL[sm]; delete FAIL[viewerSrc(act)]; closeLightbox();
    return { px: px(end), held: end === act.thumb };
  });
  T("singleStay", () => {      // every sharper copy fails: the thumb on screen stays
    const sm = wmThumbAt(act.thumb, 330, act.w); FAIL[viewerSrc(act)] = 1; FAIL[act.thumb] = 1;
    openLightboxSingle(act); flush(); const end = lbImg.src; delete FAIL[viewerSrc(act)]; delete FAIL[act.thumb]; closeLightbox();
    return { stays: end === sm, px: px(end) };
  });
  T("singleHeldFirst", () => {   // the row's 330 fails: the API's 1920 shown in its place is never traded for the 960 on its way
    scr(844, 390, 3); const tower = big("Tower.jpg", 4347, 0.56), sm = wmThumbAt(tower.thumb, 330, tower.w);
    FAIL[sm] = 1; LOADS.length = 0; openLightboxSingle(tower); flush();
    const r = { asked: LOADS.map(tg), shown: tg(lbImg.src) };
    delete FAIL[sm]; closeLightbox(); flush(); scr(1512, 860, 2);
    return r;
  });
  T("singleRow", () => {   // the row's own thumb, as drawn, is the one shown first
    const row = U + "thumb/a/ab/Sphinx.jpg/500px-Sphinx.jpg";
    openLightboxSingle(act, row); const start = lbImg.src; closeLightbox(); flush();
    return start === row;
  });

  // --- things-to-do thumbs, a TIFF ------------------------------------------------------
  T("thumbs", () => {
    const r = {};
    for (const [k, dpr, ar] of [["2x", 2, 1.5], ["3x", 3, 1.5], ["wide2x", 2, 2], ["pano2x", 2, 3], ["pano3x", 3, 3]]) {
      window.devicePixelRatio = dpr; r[k] = px(actThumbSrc(big("T.jpg", 3000, ar)));
    }
    window.devicePixelRatio = 3; r.smallOrig = actThumbSrc(small("Tara.jpg", 362, 362 / 549));
    return r;
  });
  T("tiff", () => {
    const t = { thumb: U + "thumb/a/ab/Beit.tif/lossy-page1-1920px-Beit.tif.jpg", full: U + "a/ab/Beit.tif", ow: 2833, ar: 1.5 };
    scr(390, 844, 3); const phone = photoAt(t, 360);
    scr(1512, 860, 2); const desk = photoAt(t, 1158);
    return { phone, desk };
  });
  // --- Wikimedia's new URL form: the live answers of 2026-11-30, and the same answers in the old form ------
  // LIVE (scripts/fixtures/wikimedia_api_2026-11-30): each body as the API answered it, thumbs on
  // thumb.wikimedia.org (1920px for the 1600 asked), originals on upload.wikimedia.org, utm_* tails on
  // both; an original no wider than 1920 back unscaled (thumbnail_unscaled). oldForm: the form every case
  // above uses (upload.wikimedia.org, no query), as scripts/dev/wikicache.mjs serves it with WC_FORM=old.
  const oldForm = (s) => s.replace(/\?utm_[A-Za-z0-9_=&.%-]*/g, "").split("https://thumb.wikimedia.org/").join("https://upload.wikimedia.org/");
  const LIVE = LIVE_JSON, FORM = { new: {}, old: {} }, CRED = {};
  try {
    for (const form of ["new", "old"]) {
      for (const k in LIVE) ANSWERS[LIVE[k].ask] = JSON.parse(form === "new" ? LIVE[k].body : oldForm(LIVE[k].body));
      for (const k in LIVE) if (LIVE[k].subject) FORM[form][k] = await wikiIconic(LIVE[k].subject);
      // the credits batch (one imageinfo call for the files on show) and the Commons dedupe (fileKey)
      for (const f in _photoCredit) delete _photoCredit[f];
      await _fetchPhotoCredits(["Pyramids_of_the_Giza_Necropolis.jpg", "Sudan_Juba_bridge.jpg"]);
      CRED[form] = { giza: _photoCredit["Pyramids_of_the_Giza_Necropolis.jpg"], juba: _photoCredit["Sudan_Juba_bridge.jpg"],
                     html: photoCreditHTML(FORM[form].giza || {}) };
      photoSubjects = () => ["Helsinki Cathedral", { file: "Kirkko3.png", label: "Cathedral" }, "Juba Bridge", { file: "Sudan_Juba_bridge.jpg", label: "Bridge" }];
      delete _heroCache.FI;
      CRED[form].iconic = (await iconicPhotos("FI")).map((p) => fileKey(p.full));
    }
    // PHOTO_BAD reads the file, not the utm tail: a tail naming www.wikidata.org or a "location_map" campaign keeps
    // the photo (they matched /wikidata|location|map/); a file named for a map is still left out.
    const tail = (t) => t.replace(/utm_source=[a-z.]+/g, "utm_source=www.wikidata.org").replace(/utm_campaign=[a-z]+/g, "utm_campaign=location_map");
    ANSWERS["Giza tail"] = JSON.parse(tail(LIVE.giza.body)); ANSWERS["Juba tail"] = JSON.parse(tail(LIVE.juba.body));
    ANSWERS["File:Kubu tail.jpg"] = JSON.parse(tail(LIVE.kubu.body).replace(/"title":"File:Baobabs on Kubu island, Botswana.jpg"/, '"title":"File:Kubu tail.jpg"'));
    ANSWERS["Egypt map"] = JSON.parse(LIVE.giza.body.replace(/Pyramids_of_the_Giza_Necropolis/g, "Egypt_location_map"));
    const wd = { giza: await wikiIconic("Giza tail"), juba: await wikiIconic("Juba tail"), kubu: await wikiIconic({ file: "Kubu tail.jpg", label: "x" }),
                 map: await wikiIconic("Egypt map") };
    CRED.tail = { giza: !!(wd.giza && /wikidata/.test(wd.giza.thumb)), juba: !!(wd.juba && /location_map/.test(wd.juba.full)),
                  kubu: !!(wd.kubu && /wikidata/.test(wd.kubu.full) && wd.kubu.full !== wd.kubu.thumb && /utm_content=original$/.test(wd.kubu.full)),
                  fullKept: !!(wd.giza && wd.giza.full !== wd.giza.thumb), map: wd.map };
    ["Giza tail", "Juba tail", "File:Kubu tail.jpg", "Egypt map"].forEach((t) => { delete ANSWERS[t]; });
  } catch (e) { out.forms = { error: String(e && e.stack || e) }; }
  T("forms", () => {
    if (out.forms) return out.forms;
    const q = (u) => (String(u).split("?")[1] || ""), host = (u) => (/^https:\/\/([^/]+)/.exec(u) || [])[1];
    const path = (u) => String(u).split("?")[0].replace(/^https:\/\/[^/]+\//, "");
    const battery = (p) => {
      const u = {};
      for (const [w, h, d] of [[390, 844, 3], [844, 390, 3], [412, 915, 3.5], [768, 1024, 2], [1280, 800, 2], [1512, 860, 2], [1920, 1000, 1]]) {
        scr(w, h, d);
        for (const c of [84, 174, 360, 726, 802, 1158, 1805]) {
          u["at " + c + "@" + d] = photoAt(p, c); u["first " + c + "@" + d] = photoAt(p, c, "first");
          u["hero " + c + "@" + d] = photoAt(p, c, "hero"); u["heroWide " + c + "@" + d] = photoAt(p, c, "hero", 802);
          u["was " + c + "@" + d] = oldHero(p, c, d);
        }
        u["viewer " + w + "x" + h + "@" + d] = viewerSrc(p); u["act " + w + "@" + d] = actThumbSrc(p);
      }
      u.held = photoHeld(p); u.pc330 = wmThumbAt(p.thumb, 330, p.w); u.pc500 = wmThumbAt(p.thumb, 500, p.w); u.thumb = p.thumb; u.full = p.full;
      return u;
    };
    const r = { n: 0, fields: [], step: [], rest: [], query: [], oldQuery: [], hostKept: [], bad: [], thumbOrig: [], offStep: [], frozen: [], missing: [] };
    for (const k in LIVE) {
      if (!LIVE[k].subject) continue;
      const a = FORM.new[k], b = FORM.old[k];
      if (!a || !b) { r.missing.push(k); continue; }
      for (const f of ["w", "ow", "ar", "file"]) if (a[f] !== b[f]) r.fields.push(k + " " + f + " " + a[f] + " vs " + b[f]);
      if (fileKey(a.full) !== fileKey(b.full) || fileKey(a.thumb) !== fileKey(b.thumb) || fileKey(a.full) !== fileKey(a.thumb)) r.fields.push(k + " fileKey");
      const A = battery(a), B = battery(b);
      for (const x in A) {
        r.n++;
        const nu = A[x], ou = B[x], src = x === "full" ? a.full : a.thumb;
        if (px(nu) !== px(ou)) r.step.push(k + " " + x + " " + px(nu) + " vs " + px(ou));
        if (path(nu) !== path(ou)) r.rest.push(k + " " + x + " " + nu + " vs " + ou);
        if (q(nu) !== q(src) || !/^utm_source=[a-z.]+&utm_campaign=[a-z]+&utm_content=[a-z_]+$/.test(q(nu))) r.query.push(k + " " + x + " " + nu);
        if (ou.indexOf("?") >= 0 || host(ou) !== (/^was /.test(x) || x === "thumb" || x === "full" || !b.w || ou.indexOf("/thumb/") < 0 ? "upload.wikimedia.org" : "thumb.wikimedia.org"))
          r.oldQuery.push(k + " " + x + " " + ou);
        // a /thumb/ step on thumb.wikimedia.org (built from an unscaled original too); an original where it came
        if (!/^was /.test(x) && host(nu) !== (nu.indexOf("/thumb/") >= 0 ? "thumb.wikimedia.org" : host(src))) r.hostKept.push(k + " " + x + " " + nu);
        for (const v of [nu, ou]) {
          if (PHOTO_BAD.test(v)) r.bad.push(k + " " + x + " " + v);
          if (/^https:\/\/thumb\.wikimedia\.org\//.test(v) && v.indexOf("/thumb/") < 0) r.thumbOrig.push(k + " " + x + " " + v);
          const w = px(v);
          if (w === "orig" ? photoOW(a) > 1920 && x !== "full" : !STEPS.has(w)) r.offStep.push(k + " " + x + " " + v);
        }
        // (a TIFF's first size moved on purpose in round 19: its lossy-page1- thumbs resize now, oldWm left them at 1920)
        const m = !/lossy-page/.test(a.thumb) && /^first (\d+)@([\d.]+)$/.exec(x);
        if (m && (nu !== moved(A["was " + m[1] + "@" + m[2]], a) || ou !== moved(B["was " + m[1] + "@" + m[2]], b))) r.frozen.push(k + " " + x + " " + px(nu) + " was " + px(A["was " + m[1] + "@" + m[2]]));
      }
    }
    for (const x in r) if (Array.isArray(r[x])) r[x] = r[x].slice(0, 4).concat(r[x].length > 4 ? ["+" + (r[x].length - 4)] : []);
    const g = FORM.new;
    scr(1512, 860, 2); const gizaHero = photoAt(g.giza, 1158, "hero"), juHeld = photoHeld(g.juba), viHeld = photoHeld(g.vilnius);
    const fiHero = photoAt(g.helsinki, 1158, "hero"), kubuHero = photoAt(g.kubu, 1158, "hero");
    scr(390, 844, 3); const tiffAt = photoAt(g.tiff, 360), cJubaAt = photoAt(g.cjuba, 360, "hero");
    scr(1512, 860, 2);
    r.kept = {};
    for (const k in g) r.kept[k] = [g[k].w || 0, g[k].ow || 0, Math.round((g[k].ar || 0) * 1000) / 1000, g[k].file, host(g[k].thumb), host(g[k].full)];
    r.picks = { gizaHero, juHeld, viHeld, fiHero, kubuHero, tiffAt, cJubaAt };
    // photoDetail past the utm tail: the step a URL holds (capped by the original), the original's width for an original
    r.detail = { gizaThumb: photoDetail(g.giza, g.giza.thumb), giza3840: photoDetail(g.giza, gizaHero), gizaFull: photoDetail(g.giza, g.giza.full),
                 juba: photoDetail(g.juba, g.juba.thumb), juHeld: photoDetail(g.juba, juHeld), viHeld: photoDetail(g.vilnius, viHeld),
                 kubu: photoDetail(g.kubu, kubuHero), tiff: photoDetail(g.tiff, tiffAt), cJuba: photoDetail(g.cjuba, cJubaAt),
                 old: photoDetail(FORM.old.giza, FORM.old.giza.thumb) };
    r.cred = { same: JSON.stringify(CRED.new) === JSON.stringify(CRED.old), giza: CRED.new.giza, html: CRED.new.html, iconic: CRED.new.iconic, iconicOld: CRED.old.iconic };
    r.tail = CRED.tail;
    return r;
  });
  for (const k in LIVE) delete ANSWERS[LIVE[k].ask];
  scr(1512, 860, 2);

  photoSubjects = () => ["Luxor Temple", "Gouina Falls"];
  delete _heroCache.EG;
  const list = await iconicPhotos("EG");
  out.iconic = list.map((p) => p.thumb);
  print(JSON.stringify(out));
})().catch((e) => print(JSON.stringify({ error: String(e && e.stack || e) })));
"""

# Live API answers of 2026-11-30 (Wikimedia's new URL form), as the page asks them: each fixture's title as
# asked (the fetch stub answers by titles=) and the subject wikiIconic is handed (a page title, or a pinned
# Commons file); the credits batch is asked by _fetchPhotoCredits itself.
LIVE_DIR = os.path.join(ROOT, "scripts", "fixtures", "wikimedia_api_2026-11-30")
LIVE_ASKS = {
    "giza": ("pageimages_giza", "Giza pyramid complex", "Giza pyramid complex"),
    "tower": ("pageimages_elizabeth_tower_portrait", "Elizabeth Tower", "Elizabeth Tower"),
    "juba": ("pageimages_juba_bridge_small", "Juba Bridge", "Juba Bridge"),
    "helsinki": ("pageimages_helsinki_cathedral_png", "Helsinki Cathedral", "Helsinki Cathedral"),
    "vilnius": ("pageimages_vilnius_1800", "Vilnius", "Vilnius"),
    "tiff": ("pageimages_beit_al_quran_tiff", "Beit Al Quran", "Beit Al Quran"),
    "kubu": ("commons_pinned_jpeg_kubu", "File:Baobabs on Kubu island, Botswana.jpg", {"file": "Baobabs on Kubu island, Botswana.jpg", "label": "Kubu"}),
    "ckirkko": ("commons_png_kirkko3", "File:Kirkko3.png", {"file": "Kirkko3.png", "label": "Cathedral"}),
    "ctiff": ("commons_tiff_beit_al_quran", "File:Beit_Al_Quran_001.tiff", {"file": "Beit_Al_Quran_001.tiff", "label": "Beit"}),
    "cjuba": ("commons_small_jpeg_juba", "File:Sudan_Juba_bridge.jpg", {"file": "Sudan_Juba_bridge.jpg", "label": "Bridge"}),
    "credits": ("credits_batch_en", "File:Pyramids of the Giza Necropolis.jpg|File:Sudan Juba bridge.jpg", None),
}
LIVE = {k: {"ask": ask, "subject": subj, "body": open(os.path.join(LIVE_DIR, f + ".json"), encoding="utf-8").read().strip()}
        for k, (f, ask, subj) in LIVE_ASKS.items()}

with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "run.js")
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n"
                                          + DRIVER.replace("STEPS.has", "new Set(%s).has" % json.dumps(sorted(STEPS)))
                                          .replace("LIVE_JSON", json.dumps(LIVE)))
    r = subprocess.run([JSC, sp], capture_output=True, text=True, timeout=120)
try:
    js = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    js = {"error": (r.stderr or r.stdout)[-800:]}
results.append(ok("error" not in js, "app.js ran under jsc %s" % js.get("error", "")))
errs = {k: v["error"] for k, v in js.items() if isinstance(v, dict) and "error" in v}
results.append(ok(not errs, "every case ran %s" % (json.dumps(errs)[:900] if errs else "")))
g = lambda k: js.get(k) if isinstance(js.get(k), dict) else {}
U = "https://upload.wikimedia.org/wikipedia/commons/"
TH = "https://thumb.wikimedia.org/wikipedia/commons/"

k = g("kept")
results.append(ok(k.get("lux") == [5650, 0] and k.get("gou") == [1920, 1920] and k.get("pin") == [4608, 0],
                  "wikiIconic and commonsPhoto keep the original's width as ow (and w only for an unscaled file) (%s)" % k))

a = g("at")
results.append(ok(a.get("big1512") == 3840 and a.get("big768") == 1920 and a.get("bigPhone") == 1280 and a.get("big1x") == 1280,
                  "a 4000px original: 3840 for a 1158px box at 2x (2316 device px), 1920 at 768@2, 1280 on a 3x phone, 1280 at 1x (%s)"
                  % {x: a.get(x) for x in ("big1512", "big768", "bigPhone", "big1x")}))
results.append(ok(a.get("s900") == TH + "thumb/a/ab/S.jpg/960px-S.jpg" and a.get("s900phone") == 500,
                  "a 900px original: its 960 step where the box wants more (never the original, never 900px), 500 for a small box (%s, %s)"
                  % (a.get("s900"), a.get("s900phone"))))
results.append(ok(a.get("two") == 1920 and a.get("three") == 3840 and a.get("g1920") == 1920,
                  "a 2000px original stops at 1920 (all but 4%% of it: not a 3840 upscale), a 3000px one gets 3840, a 1920px one 1920 (%s)"
                  % [a.get("two"), a.get("three"), a.get("g1920")]))
results.append(ok(a.get("near") == [1920, 3840, 3840],
                  "a 2196px original: 1920 where the box needs 2112 device px (1.1x), its 3840 step for 2164 (1920 would be 1.13x); "
                  "a 2112px one in a 2316px box: 3840 (1920 would be 1.21x where the file has 1.1x) (%s)" % a.get("near")))
results.append(ok(a.get("luxor") == 3840 and a.get("pin") == 3840 and a.get("noOW") == 1920,
                  "Luxor Temple (5650px) and a pinned 4608px file draw 3840 at 1512@2; no known original never grows past the API's thumb (%s)"
                  % [a.get("luxor"), a.get("pin"), a.get("noOW")]))
results.append(ok(a.get("viewer") == 3840 and a.get("viewerSmall") == 960,
                  "the viewer at 1512x860@2: 3840 for a 5650px original, the 960 step for an 800px one (%s)" % [a.get("viewer"), a.get("viewerSmall")]))
results.append(ok(a.get("fiHero") == 1920 and a.get("fiViewer") == 1920 and a.get("nlViewer") == 1920
                  and a.get("arViewer") == U + "a/ab/Mendoza.png" and a.get("gifViewer") == U + "a/ab/Rw.gif",
                  "a PNG or GIF stops at 1920 and is never scaled up: Helsinki Cathedral (3772px PNG) 1920 in the carousel and viewer, "
                  "a 2480px PNG 1920 (not an 18 MB 3840), a 720px PNG and a 1500px GIF as themselves (%s)"
                  % [a.get(x) for x in ("fiHero", "fiViewer", "nlViewer", "arViewer", "gifViewer")]))
results.append(ok(a.get("tower") == 1920 and a.get("fourThree") == 3840 and a.get("towerViewer") == 960,
                  "the carousel's sharp copy of a portrait stays 1920 (3840 would be 26 MP for a 300px strip), a 4:3 gets 3840; "
                  "the viewer asks the portrait's own size (%s)" % [a.get("tower"), a.get("fourThree"), a.get("towerViewer")]))
results.append(ok(a.get("canada") == 1920 and a.get("canada35") == 3840,
                  "Peyto Lake (a 11036px panorama) on a 3x phone (1966 device px): 1920, 2.4%% short (3840 was +1.1 MB for nothing visible); "
                  "at 3.5x (2293): 3840 (%s)" % [a.get("canada"), a.get("canada35")]))
wd = g("wide")
results.append(ok(wd == {"l802": 1920, "l802first": 1920, "l802was": 1920, "l802viewer": 1920, "p640": 3840, "p641": 1920, "peyto35": 3840,
                         "fold": 1920, "desk2x": 3840, "zoom": 1920},
                  "held sideways (844x390@3, an 802px box: 2406 device px) the sharp copy stops at 1920, its first size and the viewer's as before; "
                  "a panorama in a box of 640 still gets 3840, of 641 1920; Peyto Lake upright at 3.5x (a 412px box, drawn 656 wide) 3840; "
                  "a 2x desktop 3840 as built; a browser zoomed past 2x with a box past 640 1920 (%s)" % wd))
a3 = g("at3x")
results.append(ok([a3.get(k) for k in ("360a", "360pano", "360peyto", "360vr", "360lemur", "360isalo", "360s800", "360png", "360png205", "360png15")]
                  == [1280, 1920, 1920, 1920, 1280, 1280, 960, 960, 1280, 960],
                  "a 360x220 box at 3x: 1280 for a 3:2 (1080 device px), 1920 for a 2.4 panorama (1584) and for Peyto Lake and a 2584px "
                  "panorama (1966, 1960: within 5%%, not 3840), 1280 for a 1916px portrait and a 1200px file (all of it), 960 for an 800px one; "
                  "a PNG 960 (within 15%% of 1080: Helsinki Cathedral, Abidjan), a 2.05 PNG panorama (1353) 1280, not 1920 (%s)" % a3))
results.append(ok([a3.get(k) for k in ("726a", "726two", "726g1920", "726tower", "726png")] == [3840, 1920, 1920, 1920, 1920]
                  and a3.get("under") == ["726tower"],
                  "a 726x300 box at 3x (2178 device px): 3840 for a 4000px file, 1920 for a 2000px one (all but 4%% of it) and a 1920px one; "
                  "a PNG 1920 (within 15%%); only a portrait past 12 MP is held further short (1920) (%s)" % a3))
results.append(ok((a3.get("over3") or {}) == {"x35": 1920, "x35first": 960, "x4": 1920, "x4viewer": 1280, "x4first": 960},
                  "a 3.5x phone's 412px box (1442 device px) and a 4x phone's 360px one (1440): 1920, their own device pixels, not 3x's 1280; "
                  "the viewer's size (3x at most) and the first paint (2x) as before (%s)" % a3.get("over3")))
results.append(ok((a3.get("desk") or {}) == {"peyto": 1920, "two": 1920},
                  "at 2x the desktop rule stands: 1920 within 10%% of the need, a 2000px file at 1920 (%s)" % a3.get("desk")))

gr = g("grid")
results.append(ok(gr.get("n", 0) > 40000 and gr.get("nbad") == 0,
                  "%s URLs over JPEG and PNG x 18 originals x 5 shapes x 7 screens (1x to 4x) x 11 boxes (640, 802 and 982 among them: a phone turned, "
                  "a window widened): every width is a thumbnail step, no original past 1920px (%s)"
                  % (gr.get("n"), gr.get("bad"))))
results.append(ok(gr.get("nfirstDiff") == 0, "the carousel's first request is the file the page asked for before (its /thumb/ steps on "
                  "thumb.wikimedia.org), in every case (%s)" % gr.get("firstDiff")))
results.append(ok(gr.get("nlossless") == 0, "a PNG is never asked past 1920px or past its own width, in any case (%s)" % gr.get("lossless")))
results.append(ok(gr.get("nheroBig") == 0, "the carousel's sharp copy is never a 3840px step past 12 MP (a portrait or square) (%s)" % gr.get("heroBig")))
results.append(ok(gr.get("nunder3") == 0,
                  "past 2x (2.625x, 3x, 3.5x, 4x) the carousel's sharp size holds the box's device pixels at that ratio or all of the file, "
                  "within 5%% (a PNG within 15%%), in every case but a PNG or a portrait past 12 MP (1920) (%s)" % gr.get("under3")))
results.append(ok(gr.get("nbelowFirst") == 0,
                  "past 2x the sharp size never holds less of the photo than the first size, in any case (a later slide asks it straight away) (%s)" % gr.get("belowFirst")))

results.append(ok(gr.get("nwideOver") == 0 and gr.get("nwideOff") == 0,
                  "every case: a box past 640 CSS px past 2x never asks the sharp copy past 1920 nor below the first size; a box of 640 or less, "
                  "or any screen at 2x or less, asks what it did (%s)" % [gr.get("wideOver"), gr.get("wideOff")]))

h = g("hero")
results.append(ok(h.get("first") == 1920 and h.get("firstWas") == 1920 and h.get("sharp") == 3840 and h.get("warmed") == [1920, 1920]
                  and h.get("again") == 0,
                  "carousel at 1512@2: first paint 1920 as before, the next slide warmed at 1920, then 3840 once loaded; a redraw reloads nothing (%s)" % h))
hg = g("heroGate")
results.append(ok(hg.get("first") == 1280 and hg.get("firstWas") == 1280 and hg.get("sharp") == TH + "thumb/a/ab/Gate.jpg/1920px-Gate.jpg",
                  "a 1920px original (Brandenburg Gate): first 1280 as before, then its 1920 step, not the 1280 cap (%s)" % hg))
results.append(ok(js.get("hero1x") == [1280, 1280],
                  "a 1x desktop asks the slide and the next once each (1280): nothing more (%s)" % js.get("hero1x")))
results.append(ok(js.get("saveData") == [1920, 1280], "Save-Data on: no sharper copy is fetched (%s)" % js.get("saveData")))
results.append(ok(js.get("lean") == [1920, 1920], "a connection rated below 4G: no sharper copy is fetched (%s)" % js.get("lean")))
pf = g("phoneFlow")
results.append(ok(pf.get("first") == "Luxor@960" and pf.get("frozen") is True and pf.get("before") == ["Luxor@960"],
                  "3x phone, first paint: the first slide's first request is the one it always was (960), and nothing else is asked beside it (%s)"
                  % {k: pf.get(k) for k in ("first", "frozen", "before")}))
results.append(ok(pf.get("asked") == ["Luxor@960", "Giza@3840", "Luxor@1280"] and pf.get("shown") == "Luxor@1280"
                  and pf.get("order") is True and 2000 in (pf.get("idle") or []),
                  "then, the moment it has loaded (before it decodes or the page goes idle): the next slide, the likeliest tap, at its sharp size "
                  "(a 3.2 panorama: 3840); once that is in, the first copy decoded and the page idle, its own sharp 1280 (1080 device px), "
                  "decoded before the swap (%s)" % pf))
sa = g("phoneSafari")
results.append(ok(sa.get("asked") == ["Luxor@960", "Giza@3840", "Luxor@1280"] and sa.get("shown") == "Luxor@1280"
                  and sa.get("warmFirst") is True and sa.get("sharpAfter") is True and 800 in (sa.get("timers") or []),
                  "no requestIdleCallback (Safari): the next slide is asked at the first copy's load, not after the 800ms wait; the sharp copy "
                  "after both (%s)" % sa))
tp = g("phoneTap")
results.append(ok(tp.get("sharpBefore") is False and tp.get("warm") == ["Giza@3840"] and tp.get("now") == ["Giza@3840"]
                  and tp.get("same") is True and tp.get("shown") == "Giza@3840",
                  "a tap once slide 2 is warmed shows that very copy (from cache), and slide 1's sharp copy had not started: nothing to cancel, "
                  "nothing ahead of slide 2 on a slow link (%s)" % tp))
th = g("phoneTapHeld")
results.append(ok(th.get("asked") == ["Luxor@960", "Giza@3840"] and th.get("now") == ["Giza@3840"] and th.get("shown") == "Giza@3840",
                  "slide 2's warm load still in flight: slide 1 waits for it (no sharp copy competing), and a tap asks that same URL, "
                  "one load (%s)" % th))
bh = g("phoneBehind")
results.append(ok(bh.get("now") == ["Giza@1280", "Gate@1280", "Luxor@1280"] and bh.get("same") is True and bh.get("quick") == "Giza@1280"
                  and bh.get("open") == bh.get("now") and bh.get("closed") == ["Gate@1280", "Giza@3840"] and bh.get("shown") == "Giza@3840",
                  "an arrow in the open viewer onto a panorama: the carousel behind asks the viewer's copy (one URL for both, beside the viewer's "
                  "two neighbours; its 3840 never behind the viewer); closing the viewer warms the next slide, then sharpens it (%s)" % bh))
bo = g("phoneBadOnce")
results.append(ok(bo.get("nw") == 1 and bo.get("nq") == 1 and bo.get("shown") == "Giza@1920",
                  "a size that failed in a warm load or a viewer neighbour's warm is never asked again (carousel, warms, viewer); "
                  "Giza shows the API's 1920 (%s)" % bo))
pl = g("phoneLater")
results.append(ok(pl.get("one") == {"now": ["Giza@3840"], "asked": ["Giza@3840", "Gate@1280"], "shown": "Giza@3840"}
                  and pl.get("two") == {"now": ["Gate@1280"], "asked": ["Gate@1280", "Luxor@1280"], "shown": "Gate@1280"},
                  "an arrow asks the slide's sharp size at once (the copy warmed), never its first size and a second copy, "
                  "then warms only the next slide at its sharp size (%s)" % pl))
pa = g("phoneAllFail")
results.append(ok(pa.get("shown") == "Luxor@960" and pa.get("asked") == ["Luxor@960", "Giza@3840", "Luxor@1280", "Luxor@1920"],
                  "every sharper copy failing (its 1280, the API's 1920): the first copy stays on screen, never a broken image; the next slide warmed first (%s)" % pa))
ts = g("heroTextSync")
results.append(ok(ts.get("start") == ["", "", "null"] and ts.get("loaded") == ["1 / 3", "Karnak", "Luxor"]
                  and ts.get("tapWarm") == ["2 / 3", "Giza Plateau", "Giza"],
                  "the carousel's counter, alt and credit appear with the first photo, not before it; a tap onto a warmed slide moves them at once (%s)"
                  % {k: ts.get(k) for k in ("start", "loaded", "tapWarm")}))
results.append(ok(ts.get("tapHeld") == ["2 / 3", "Giza Plateau", "Giza"] and ts.get("stillHeld") == ["2 / 3", "Giza Plateau", "Giza"]
                  and ts.get("landed") == ["3 / 3", "Cairo Gate", "Gate"] and ts.get("backCached") == ["1 / 3", "Karnak", "Luxor"],
                  "a tap onto a slide still loading keeps the counter, alt and credit on the photo shown until the new one is drawn (%s)"
                  % {k: ts.get(k) for k in ("tapHeld", "stillHeld", "landed", "backCached")}))
results.append(ok(ts.get("failNow") == ["1 / 3", "Karnak", "Luxor"] and ts.get("failed") == ["2 / 3", "Giza Plateau", "Giza"],
                  "a slide whose every copy fails moves them once it has failed for good, never stuck on the slide before (%s)"
                  % {k: ts.get(k) for k in ("failNow", "failed")}))
vt = g("viewerTextSync")
results.append(ok(vt == {"open": ["1 / 3", "Luxor"], "arrow": ["1 / 3", "Luxor"], "held": ["1 / 3", "Luxor"], "landed": ["2 / 3", "Giza"]},
                  "the viewer: an arrow onto a copy still loading keeps its count and credit with the photo shown, then moves them with the new one (%s)" % vt))
pd = g("phoneDeskIdle")
results.append(ok(pd.get("before") == ["Luxor@1920", "Giza@1920"] and pd.get("asked") == ["Luxor@1920", "Giza@1920", "Luxor@3840"]
                  and pd.get("idle") == 0 and pd.get("timer") is True,
                  "a 2x desktop is as it was: the first 1920 and the next slide's at once, the sharp 3840 after 800ms, no idle wait (%s)" % pd))
pb = g("phoneBack")
results.append(ok(pb.get("now") == ["Luxor@1280"] and pb.get("shown") == "Luxor@1280",
                  "back to the first slide: its sharp copy, never the first size again (%s)" % pb))
vp = js.get("viewerPortrait") or {}
results.append(ok(vp.get("warmed") == [960, 1280] and vp.get("shown") == 960 and vp.get("carousel") == 1920 and vp.get("after") == 960,
                  "the viewer's neighbours: a portrait warmed at the viewer's 960 (not its 1920 cover crop), and an arrow onto it shows that 960 at once while the carousel behind loads its 1920 (%s)" % vp))
pp = g("phonePano")
results.append(ok(pp.get("before") == ["Pano@1280"] and pp.get("asked") == ["Pano@1280", "Luxor@1280", "Pano@1920"] and pp.get("shown") == "Pano@1920",
                  "a panorama first on a 3x phone: its first 1280 as before, Luxor warmed at 1280, then its 1920 (1584 device px) (%s)" % pp))
p7 = g("phone726")
results.append(ok(p7.get("first") == "Luxor@1920" and p7.get("frozen") is True
                  and p7.get("asked") == ["Luxor@1920", "Giza@1920"] and p7.get("shown") == "Luxor@1920",
                  "a 726x300 box at 3x (past 640): the first 1920 as before, the next slide warmed at 1920, nothing sharper (it was 3840s) (%s)" % p7))
pw = g("phoneWide")
results.append(ok(pw.get("first") == "Luxor@1920" and pw.get("frozen") is True and pw.get("before") == ["Luxor@1920"]
                  and pw.get("one") == {"asked": ["Luxor@1920", "Giza@1920"], "shown": "Luxor@1920"}
                  and pw.get("two") == {"asked": ["Giza@1920", "Gate@1920"], "shown": "Giza@1920"}
                  and pw.get("three") == {"asked": ["Gate@1920", "Luxor@1920"], "shown": "Gate@1920"},
                  "a phone held sideways (844x390@3): the first 1920 as before, then 1920s only: the next slide, a tap, the one after; "
                  "no 3840 anywhere (%s)" % pw))
ln = g("phoneLean")
lean_ok = all((ln.get(k) or {}) == {"before": ["Luxor@960", "Giza@1920"], "asked": ["Luxor@960", "Giza@1920"], "arrow": ["Giza@1920", "Gate@960"]}
              for k in ("save", "3g", "2g", "slow"))
results.append(ok(lean_ok and "Luxor@1280" in (ln.get("4g") or {}).get("asked", []),
                  "Save-Data, 3G, 2G or slow-2G on a 3x phone: the carousel as before (first sizes, the next slide warmed at once, no sharp copy); "
                  "4G sharpens (%s)" % ln))
pv = g("phoneViewer")
results.append(ok(pv.get("have") == "Luxor@1280" and pv.get("quick") == "Giza@1280" and pv.get("arrow") == "Giza@1280"
                  and pv.get("shown") == "Giza@1920" and pv.get("broken") is False,
                  "the viewer over the phone carousel shows its sharp copy; an arrow's copy that fails falls back to the API's own 1920, never broken (%s)" % pv))
results.append(ok(js.get("phoneSteps") == [], "every URL the phone cases ask is a thumbnail step (%s)" % js.get("phoneSteps")))
vb = g("phoneViewerBad")
results.append(ok(vb.get("na") == 1 and vb.get("nb") == 1 and vb.get("shown") == "Luxor@960" and vb.get("broken") is False,
                  "the carousel's failed sizes (its sharp 1280, the API's 1920) are never asked again by the viewer opened on it, "
                  "which shows the carousel's 960 (%s)" % vb))
sx = g("phoneSharpFail")
results.append(ok(sx.get("shown") == "Luxor@1920" and sx.get("back") == "Luxor@1920" and sx.get("broken") is False
                  and sx.get("asked") == ["Luxor@1920", "Giza@3840"],
                  "a sharp copy that fails: the next one up that is always served (the API's 1920) instead; an arrow back shows that at once "
                  "and never asks the failed size again (%s)" % sx))
hw = g("heroWait")
results.append(ok(hw.get("afterLoad") == [] and hw.get("afterTimer") == [3840] and 800 in (hw.get("timers") or [])
                  and hw.get("held") == [1280, 1920],
                  "the sharp copy is asked only once the first copy is in, 800ms later, and the next slide warmed (%s)" % hw))
hc = g("heroCancel")
results.append(ok(hc.get("sharp") == 3840 and hc.get("cancelled") is True and hc.get("once") == 1 and hc.get("giza") is True,
                  "a slide change cancels the sharp load in flight; it never lands on the next slide (%s)" % hc))

v = g("viewer")
results.append(ok(v.get("have") == 3840 and v.get("shown") == 3840 and v.get("asked") == [3840, 1920, 1280] and v.get("maxW") == "min(94vw, 5650px)",
                  "the viewer from the carousel: the carousel's (sharp) copy, its neighbours warmed at the carousel's first sizes (1920, 1280), not 3840 (%s)" % v))
vf = g("viewerFail")
results.append(ok(vf.get("px") == 1280 and vf.get("raw") == 0,
                  "a viewer load that fails (a 1920px original's 1920 step) keeps the carousel's 1280; the raw file is never asked (%s)" % vf))
bv = g("behindViewer")
results.append(ok(bv.get("whileOpen") == 1920 and bv.get("viewer") == 3840 and bv.get("afterClose") == 3840,
                  "the carousel doesn't sharpen behind the open viewer; closing the viewer picks it up (%s)" % bv))
nr = g("noRaw")
results.append(ok(nr.get("x1") == {"raw": 0, "shown": 1280} and nr.get("arrow") == {"raw": 0, "shown": 1280} and nr.get("hero") == 1920,
                  "an unscaled 1916px portrait: the viewer at 1920@1 and by arrow at 1512@2 stays on the carousel's 1280 and never asks "
                  "the 6.8 MB file; the carousel then sharpens to its 1920 step (%s)" % nr))

s = g("single")
results.append(ok(s.get("start") == 330 and s.get("end") == 3840 and s.get("maxW") == "min(94vw, 3872px)"
                  and s.get("w") == "min(94vw, 135.000vh, 3872px)" and s.get("ar") == "1.5",
                  "the viewer from a things-to-do photo: the 330 thumb in the sharp copy's box (width, aspect-ratio: no jump), "
                  "then 3840 for a 3872px original (%s)" % s))
sf = g("singleFail")
results.append(ok(sf.get("end") is True and sf.get("px") == 1920,
                  "if the sharp load fails it tries the API's 1920 thumb instead of staying on 330 (%s)" % sf))
ss = g("singleSmall")
results.append(ok(ss.get("start") == 330 and ss.get("end") == 960 and ss.get("maxW") == "min(94vw, 800px)",
                  "an 800px original: 330, then its 960 step, drawn no wider than its own 800px (%s)" % ss))
results.append(ok(js.get("singleSmallFail") is True, "its 960 step failing, the original itself shows (an 800px file)"))
sb = g("singleBroken")
results.append(ok(sb.get("held") is True and sb.get("px") == 1920,
                  "the row's copy and the sharp one both failing: the API's own 1920 thumb, never a broken image (%s)" % sb))
st = g("singleStay")
results.append(ok(st.get("stays") is True, "every sharper copy failing: the 330 thumb on screen stays (%s)" % st))
results.append(ok(js.get("singleRow") is True, "the viewer starts on the row's thumb as drawn"))

t = g("thumbs")
results.append(ok(t.get("2x") == 330 and t.get("3x") == 330 and t.get("wide2x") == 330 and t.get("pano2x") == 500 and t.get("pano3x") == 500
                  and t.get("smallOrig") == TH + "thumb/a/ab/Tara.jpg/330px-Tara.jpg",
                  "things-to-do thumbs (84x58): 330, 500 only where a panorama is drawn wider than 330 device px, a 362px original as its 330 (%s)" % t))
tf = g("tiff")
results.append(ok(tf.get("phone") == U + "thumb/a/ab/Beit.tif/lossy-page1-1280px-Beit.tif.jpg"
                  and tf.get("desk") == U + "thumb/a/ab/Beit.tif/lossy-page1-3840px-Beit.tif.jpg",
                  "a TIFF's lossy-page1- thumb resizes: 1280 on a 3x phone, 3840 at 1512@2 (%s)" % tf))
results.append(ok(js.get("iconic") == [U + "thumb/a/ab/Luxor_Temple.jpg/1920px-Luxor_Temple.jpg", U + "a/ab/Gouina.jpg"]
                  and "heroThumb" not in APP,
                  "iconicPhotos keeps the API's URLs; heroThumb is gone (%s)" % js.get("iconic")))
# --- re-pick on a bigger box (round 21) ---------------------------------------------------------------------
ww = g("watchWidth")
results.append(ok(ww == {"first": 0, "height": 0, "storm": [900], "timers": ["timer300"], "shrink": 1, "back": [900, 800], "there": 2, "twice": 1,
                        "hidden": [802]},
                  "the width watcher: its first call only notes the width, a height change (iOS's URL bar) is none, a storm of widths "
                  "settles once (300ms after the last) at the width it ends on, a shrink is nothing, a box hidden and back wider counts, "
                  "wider and back within the wait is nothing, one observer per element; a turn hidden within the wait (a tab switched "
                  "away) still counts once shown, once (%s)" % ww))
rd = g("repickDesk")
results.append(ok(rd.get("before") == {"asked": ["Luxor@1280", "Gate@1280"], "shown": "Luxor@1280"}
                  and rd.get("grown") == {"early": 0, "asked": ["Luxor@1920"], "shown": "Luxor@1920"} and rd.get("shrink") == 0
                  and rd.get("again") == {"asked": ["Luxor@3840"], "shown": "Luxor@3840"},
                  "a desktop window loaded narrow (a 640px box at 2x: 1280, sharp enough) then widened to 982px (1964 device px): "
                  "once the width settles, 1920 swapped in; narrower again asks nothing; widened to 1158px, 3840 (a finished swap "
                  "never blocks the next) (%s)" % {k: rd.get(k) for k in ("before", "grown", "shrink", "again")}))
results.append(ok(rd.get("tap") == {"now": ["Gate@1280", "Giza@1920"], "asked": ["Gate@1280", "Giza@1920", "Gate@1920"], "shown": "Gate@1920"},
                  "then a tap: the next slide's copy warmed at the narrow box is shown (no second ask for it), then sharpened by the "
                  "desktop's rule (%s)" % rd.get("tap")))
rp = g("repickPhone")
results.append(ok(rp.get("before") == {"asked": ["Luxor@960", "Giza@3840", "Luxor@1280"], "shown": "Luxor@1280"}
                  and rp.get("turned") == {"early": 0, "asked": ["Luxor@1920"], "shown": "Luxor@1920", "wait": [300]},
                  "a 3x phone turned sideways (a 360x220 box to 802x300: 2406 device px): nothing until the width settles, then "
                  "the slide on show's 1920 (held sideways at 1920, never 3840), swapped in (%s)" % {k: rp.get(k) for k in ("before", "turned")}))
results.append(ok(rp.get("tap") == {"now": ["Giza@3840"], "asked": ["Giza@3840", "Gate@1920"], "shown": "Giza@3840"} and rp.get("back") == [],
                  "a tap then shows slide 2's copy warmed upright (its 3840, already in) as it is, never asked again nor traded for "
                  "a smaller one, and warms the next at the sideways size; upright again asks nothing (%s)" % {k: rp.get(k) for k in ("tap", "back")}))
rw = g("repickWarm")
results.append(ok(rw.get("before") == {"asked": ["Giza@1920", "Luxor@1280", "Giza@3840"], "shown": "Giza@3840"}
                  and rw.get("turned") == {"asked": [], "shown": "Giza@3840"}
                  and (rw.get("tap") or {}).get("now") == ["Luxor@1280"] and (rw.get("tap") or {}).get("asked") == ["Luxor@1280", "Gate@1920", "Luxor@1920"]
                  and (rw.get("tap") or {}).get("shown") == "Luxor@1920" and (rw.get("tap") or {}).get("order") is True,
                  "the next slide warmed upright at a size too small sideways (Luxor's 1280): a tap shows it at once (from cache, "
                  "not wasted), warms the next slide, then sharpens it to its sideways 1920; a panorama already past what sideways "
                  "needs asks nothing (%s)" % rw))
rs = g("repickStorm")
results.append(ok(rs == {"asked": ["Luxor@1920"], "shown": "Luxor@1920", "fired": ["timer300"]},
                  "a rotation storm (five widths before it settles): one wait, one request (%s)" % rs))
re_ = g("repickEarly")
results.append(ok(re_.get("held") == ["Luxor@960"] and re_.get("asked") == ["Luxor@960", "Giza@1920", "Luxor@1920"]
                  and re_.get("shown") == "Luxor@1920" and re_.get("frozen") is True,
                  "turned before the first copy is in: nothing more is asked until it has loaded (the first paint and its bytes as "
                  "before); then the next slide and the sharp copy at the sideways box (%s)" % re_))
rm = g("repickMidSlide")
results.append(ok(rm.get("asked") == ["Luxor@1920"] and rm.get("cancelled") is True and rm.get("luxorOn") is False and rm.get("shown") == "Giza@3840",
                  "a slide change while the re-pick's copy is on its way drops it; it never lands on the next slide (%s)" % rm))
rf = g("repickFail")
results.append(ok(rf.get("n") == 1 and rf.get("shown") == "Luxor@1280" and rf.get("after") == "Luxor@1280" and rf.get("broken") is False,
                  "the re-pick's size failing leaves what is shown, and turning again never asks it twice (%s)" % rf))
rl = g("repickLean")
results.append(ok(rl == {"save": {"phone": [], "desk": [], "viewer": []}, "3g": {"phone": [], "desk": [], "viewer": []}},
                  "Save-Data or a 3G link: turning a phone or widening a window asks nothing, the carousel's or the viewer's (%s)" % rl))
ri = g("repickInFlight")
results.append(ok(ri.get("before") == ["Luxor@960", "Giza@3840", "Luxor@1280"]
                  and ri.get("turned") == {"asked": ["", "Luxor@1920", "Luxor@1920"], "shown": "Luxor@1920"} and ri.get("after") == "Luxor@1920"
                  and ri.get("desk") == {"asked": [], "shown": "Luxor@3840"},
                  "the box grows while a sharper copy is on its way: an upright 1280 is dropped (its load cancelled, never drawn, "
                  "even once it lands) for the sideways 1920, swapped in; a desktop's 3840 that still holds what a wider box needs is left to land, nothing asked beside it (%s)" % ri))
hf = g("singleHeldFirst")
results.append(ok(hf == {"asked": ["Tower@330", "Tower@960", "Tower@1920"], "shown": "Tower@1920"},
                  "the things-to-do viewer whose row thumb fails: the API's 1920 drawn in its place stays, the 960 asked from the "
                  "330 lands on nothing smaller (photoSwap never draws a copy holding less than the one shown: it used to go 330, "
                  "1920, then 960) (%s)" % hf))
rv = g("repickViewer")
results.append(ok(rv.get("open") == "Luxor@1280" and rv.get("turned") == {"asked": ["Luxor@1920"], "viewer": "Luxor@1920", "carousel": "Luxor@1280"}
                  and rv.get("closed") == {"asked": ["Luxor@1920"], "carousel": "Luxor@1920"},
                  "the viewer open while the phone turns: the viewer asks its sideways size (1920 for 526x351 CSS px) and swaps it in; "
                  "the carousel behind waits, and closing the viewer gives it the same copy (%s)" % rv))
results.append(ok(rv.get("single") == {"start": "Sphinx@1280", "asked": ["Sphinx@1920"], "shown": "Sphinx@1920"},
                  "a things-to-do photo's viewer turned too: its sideways size, once (%s)" % rv.get("single")))
vt = g("repickViewerTall")
results.append(ok(vt.get("upright") == {"start": {"w": 197, "shown": "Tower@960"}, "w": 367, "asked": ["Tower@1280"], "shown": "Tower@1280"},
                  "a portrait in the things-to-do viewer, the phone turned upright (Elizabeth Tower, ar 0.56: 197 CSS px across "
                  "sideways, 367 upright, the screen narrower): the viewer's photo is drawn wider, so it asks its 1280 for 1100 "
                  "device px and swaps it in (the watch is on .lbimg, lbFit's box; on #lightbox, the screen, it asked nothing) (%s)"
                  % vt.get("upright")))
results.append(ok(vt.get("taller") == {"start": {"w": 675, "shown": "Torii@1920"}, "w": 1203, "asked": ["Torii@3840"], "shown": "Torii@3840"}
                  and vt.get("shorter") == [],
                  "a desktop window made taller (1280x500 -> 1280x1000 at 2x, the same width): a 3:2 photo its height held grows "
                  "from 675 CSS px to 1203, so its 3840 for 2406 device px; shorter again asks nothing (%s)"
                  % {k: vt.get(k) for k in ("taller", "shorter")}))
vb = g("repickViewerBad")
results.append(ok(vb.get("single") == {"want": "Tower@1280", "n": 1, "nHeld": 1, "shown": "Tower@960"}
                  and vb.get("carousel") == {"want": "Luxor@3840", "n": 1, "nHeld": 1, "shown": "Luxor@1280"},
                  "the viewer's bigger copy and the API's own URL failing (a things-to-do photo turned upright, sideways, upright "
                  "again; the carousel's viewer widened, narrowed, widened again): each asked once, never again (the open's own "
                  "list, the carousel's), what is shown stays (%s)" % vb))
SUITE = ("repickDesk", "repickPhone", "repickWarm", "repickStorm", "repickEarly", "repickMidSlide", "repickInFlight", "repickFail",
         "repickLean", "repickViewer", "repickViewerTall", "repickViewerBad")
diff = {k: (js.get(k), js.get(k + "N")) for k in SUITE if js.get(k) != js.get(k + "N") or not js.get(k)}
results.append(ok(not diff,
                  "every re-pick case run again on Wikimedia's new URL form (thumbs on thumb.wikimedia.org, originals and files "
                  "handed back unscaled on upload, utm tails on both): the same copies asked, swapped in and drawn, case by case "
                  "(photoDetail reads a step past a utm tail: misread, the sharp copy and every re-pick would stop) (%s)"
                  % json.dumps(diff)[:900]))
results.append(ok(js.get("repickFormN") == [] and (js.get("repickFormNn") or 0) > 20,
                  "and every one of its %s URLs keeps its tail, a /thumb/ step on thumb.wikimedia.org, an original on upload "
                  "(%s)" % (js.get("repickFormNn"), js.get("repickFormN"))))
results.append(ok(js.get("repickSteps") == [] and js.get("repickStepsN") == [],
                  "every URL the re-pick cases ask is a thumbnail step (%s)" % [js.get("repickSteps"), js.get("repickStepsN")]))

# --- Wikimedia's new URL form (the live answers of 2026-11-30) and the old form -------------------------------
fm = g("forms")
UPL = U
UTM_API, UTM_II = "?utm_source=en.wikipedia.org&utm_campaign=api&utm_content=", "?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content="
results.append(ok(fm.get("missing") == [] and fm.get("fields") == [] and fm.get("n", 0) > 1500,
                  "the 10 live answers (pageimages and Commons imageinfo: a scaled JPEG, a portrait, a 1024px and an 1800px "
                  "original back unscaled, a PNG, a TIFF) give the same photo in the new form and the old: w, ow, ar, file and "
                  "fileKey alike; %s URLs compared (%s)" % (fm.get("n"), {x: fm.get(x) for x in ("missing", "fields")})))
results.append(ok(fm.get("step") == [] and fm.get("rest") == [],
                  "every URL the site builds from them (photoAt in every mode, the first paint, the sharp copy held "
                  "sideways, the viewer, photoHeld, the things-to-do and postcard thumbs, at 1x to 3.5x) asks the same "
                  "step and the same file path in both forms (%s)" % {x: fm.get(x) for x in ("step", "rest")}))
results.append(ok(fm.get("query") == [] and fm.get("oldQuery") == [] and fm.get("hostKept") == [],
                  "the new form's utm_* tail is kept byte for byte on every URL built from it; every /thumb/ step is on "
                  "thumb.wikimedia.org (an unscaled original's too), an original stays on upload.wikimedia.org; the old "
                  "form's URLs carry no query (%s)" % {x: fm.get(x) for x in ("query", "oldQuery", "hostKept")}))
results.append(ok(fm.get("bad") == [] and fm.get("thumbOrig") == [] and fm.get("offStep") == [],
                  "PHOTO_BAD passes every one of them, none is an original on thumb.wikimedia.org (a 301 to Commons' "
                  "front page), every width is a thumbnail step (%s)" % {x: fm.get(x) for x in ("bad", "thumbOrig", "offStep")}))
results.append(ok(fm.get("frozen") == [],
                  "the carousel's first request from a new-form answer is still the frozen one (the same file and step; a "
                  "/thumb/ step on thumb.wikimedia.org), in every case but a TIFF's (%s)" % fm.get("frozen")))
tl = fm.get("tail") or {}
results.append(ok(tl == {"giza": True, "juba": True, "kubu": True, "fullKept": True, "map": None},
                  "PHOTO_BAD reads the URL without its utm tail: a tail naming www.wikidata.org or a location_map campaign "
                  "keeps the photo (a pageimages thumb, an unscaled original, a pinned Commons file, and its full-size link); "
                  "a file named for a map is still left out (%s)" % tl))
kp = fm.get("kept") or {}
results.append(ok(kp.get("giza") == [0, 10104, 2.399, "Pyramids_of_the_Giza_Necropolis.jpg", "thumb.wikimedia.org", "upload.wikimedia.org"]
                  and kp.get("tower") == [0, 4347, 0.563, "Elizabeth_Tower_and_the_north_front_of_the_Palace_of_Westminster,_London.jpg",
                                          "thumb.wikimedia.org", "upload.wikimedia.org"]
                  and kp.get("juba") == [1024, 1024, 1.333, "Sudan_Juba_bridge.jpg", "upload.wikimedia.org", "upload.wikimedia.org"]
                  and kp.get("vilnius") == [1800, 1800, 1.5, "Vilnius_old_town_by_Augustas_Didzgalvis.jpg", "upload.wikimedia.org", "upload.wikimedia.org"]
                  and kp.get("tiff") == [0, 2833, 1.475, "Beit_Al_Quran_001.tiff", "thumb.wikimedia.org", "upload.wikimedia.org"]
                  and kp.get("kubu") == [0, 2399, 1.505, "Baobabs_on_Kubu_island,_Botswana.jpg", "thumb.wikimedia.org", "upload.wikimedia.org"]
                  and kp.get("ctiff") == [0, 2833, 1.474, "Beit_Al_Quran_001.tiff", "thumb.wikimedia.org", "upload.wikimedia.org"]
                  and kp.get("cjuba") == [1024, 1024, 1.333, "Sudan_Juba_bridge.jpg", "upload.wikimedia.org", "upload.wikimedia.org"],
                  "wikiIconic and commonsPhoto read the new form: the 1920px thumb asked as 1600 is scaled (no w), a 1024px or "
                  "1800px original back unscaled keeps its width as w, Commons' thumbwidth of 1600 for a 1024px file is capped "
                  "by the original (accepted, w 1024), the TIFF's file name is the File: page's (%s)" % kp))
pk = fm.get("picks") or {}
results.append(ok(pk.get("gizaHero") == TH + "thumb/9/96/Pyramids_of_the_Giza_Necropolis.jpg/3840px-Pyramids_of_the_Giza_Necropolis.jpg" + UTM_API + "thumbnail"
                  and pk.get("juHeld") == TH + "thumb/9/9c/Sudan_Juba_bridge.jpg/960px-Sudan_Juba_bridge.jpg" + UTM_API + "thumbnail_unscaled"
                  and pk.get("viHeld") == TH + "thumb/2/2a/Vilnius_old_town_by_Augustas_Didzgalvis.jpg/1280px-Vilnius_old_town_by_Augustas_Didzgalvis.jpg" + UTM_API + "thumbnail_unscaled"
                  and pk.get("fiHero") == TH + "thumb/7/7d/Kirkko3.png/1920px-Kirkko3.png" + UTM_API + "thumbnail"
                  and pk.get("kubuHero") == TH + "thumb/d/dd/Baobabs_on_Kubu_island%2C_Botswana.jpg/3840px-Baobabs_on_Kubu_island%2C_Botswana.jpg" + UTM_II + "thumbnail"
                  and pk.get("tiffAt") == TH + "thumb/a/aa/Beit_Al_Quran_001.tiff/lossy-page1-1280px-Beit_Al_Quran_001.tiff.jpg" + UTM_API + "thumbnail"
                  and pk.get("cJubaAt") == TH + "thumb/9/9c/Sudan_Juba_bridge.jpg/1280px-Sudan_Juba_bridge.jpg" + UTM_II + "thumbnail_unscaled",
                  "new-form picks: Giza's sharp 3840 at 1512@2 on thumb.wikimedia.org with its tail; Juba's (1024px) held 960 and "
                  "Vilnius's (1800px) 1280, /thumb/ steps of the unscaled originals on thumb.wikimedia.org (upload's thumbs lost "
                  "their rate-limit exception on 2026-11-23, and its cache for them is a colder one), their thumbnail_unscaled tail kept; Helsinki Cathedral's PNG 1920; a pinned Commons "
                  "JPEG's 3840; the TIFF's lossy-page1-1280 on a 3x phone; Commons' unscaled Juba at its 1280 step (%s)" % pk))
dt = fm.get("detail") or {}
results.append(ok(dt == {"gizaThumb": 1920, "giza3840": 3840, "gizaFull": 10104, "juba": 1024, "juHeld": 960, "viHeld": 1280,
                         "kubu": 2399, "tiff": 1280, "cJuba": 1024, "old": 1920},
                  "photoDetail reads a new-form URL's step past its utm tail (Giza's 1920 thumb 1920, its 3840 3840, its original "
                  "10104; Juba's unscaled original 1024, its 960 step 960; a pinned Commons 3840 capped by its 2399px file; the "
                  "TIFF's lossy-page1-1280 1280), as the old form's: the sharp copy and every re-pick decide on it (%s)" % dt))
cr = fm.get("cred") or {}
results.append(ok(cr.get("same") is True and (cr.get("giza") or {}).get("page") == "https://commons.wikimedia.org/wiki/File:Pyramids_of_the_Giza_Necropolis.jpg"
                  and (cr.get("giza") or {}).get("artist") == "KennyOMG" and (cr.get("giza") or {}).get("lic") == "CC BY-SA 4.0"
                  and "KennyOMG" in (cr.get("html") or "")
                  and cr.get("iconic") == ["Kirkko3.png", "Sudan_Juba_bridge.jpg"] and cr.get("iconicOld") == cr.get("iconic"),
                  "the credits batch reads the same author, licence and file page from either form, and a page's lead image "
                  "and the same file pinned from Commons (utm_source=en.wikipedia.org vs commons.wikimedia.org) are one photo (%s)" % cr))

print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
