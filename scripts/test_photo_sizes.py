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
var Q = [], LOADS = [], FAIL = {}, HOLD = {}, TIMERS = [];
function mkImg() {
  var el = __mkEl(), src = "", loaded = false;
  Object.defineProperty(el, "src", { get: function () { return src; }, set: function (v) {
    src = v; loaded = false; LOADS.push(v);
    Q.push(function () { if (src !== v || HOLD[v]) return; if (FAIL[v]) { if (el.onerror) el.onerror(); } else { loaded = true; if (el.onload) el.onload(); } });
  } });
  Object.defineProperty(el, "complete", { get: function () { return loaded; } });
  Object.defineProperty(el, "naturalWidth", { get: function () { return loaded ? 1 : 0; } });
  return el;
}
Image = function () { return mkImg(); };
function flush() { for (var i = 0; i < 40 && Q.length; i++) Q.splice(0).forEach(function (f) { f(); }); }
function flush1() { Q.splice(0).forEach(function (f) { f(); }); }
// Timers run on the next flush round; their delays are kept.
setTimeout = function (f, ms) { TIMERS.push(ms); Q.push(f); return 0; };
countryName = function () { return "Egypt"; };
this.DOMParser = function () { this.parseFromString = (s) => ({ body: { textContent: String(s).replace(/<[^>]*>/g, "") } }); };
loadPhotoCredits = function () { return Promise.resolve(); };
const U = "https://upload.wikimedia.org/wikipedia/commons/";
const big = (n, ow, ar) => ({ thumb: U + "thumb/a/ab/" + n + "/1920px-" + n, full: U + "a/ab/" + n, file: n, ow: ow, ar: ar || 1.5 });
const small = (n, ow, ar) => ({ thumb: U + "a/ab/" + n, full: U + "a/ab/" + n, file: n, w: ow, ow: ow, ar: ar || 1.5 });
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
  }));

  // --- every URL, over a grid ---------------------------------------------------------
  T("grid", () => {
    const bad = [], firstDiff = [], lossless = [], heroBig = [];
    let n = 0;
    for (const ext of ["jpg", "png"]) for (const ow of [362, 640, 800, 900, 960, 1000, 1100, 1280, 1500, 1890, 1920, 2000, 2833, 3000, 3840, 4000, 5650, 10104])
      for (const ar of [0.66, 1, 1.5, 2.2, 4]) for (const dpr of [1, 1.5, 2, 3]) for (const cssW of [0, 84, 174, 360, 726, 1158, 1421, 1805]) {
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
        const nowF = photoAt(p, cssW, "first"), was = oldHero(p, cssW, dpr);
        if (nowF !== was) firstDiff.push(ow + "/" + cssW + "@" + dpr + " " + px(nowF) + " was " + px(was));
      }
    return { n, bad: bad.slice(0, 5), nbad: bad.length, firstDiff: firstDiff.slice(0, 5), nfirstDiff: firstDiff.length,
             lossless: lossless.slice(0, 5), nlossless: lossless.length, heroBig: heroBig.slice(0, 5), nheroBig: heroBig.length };
  });

  // --- the carousel: first paint, then sharp ---------------------------------------------
  const heroHost = document.getElementById("guideHero");
  document.getElementById("lightbox").hidden = true;      // the viewer is shut (a page has none until it opens)
  const heroImg = mkImg(); heroImg.clientHeight = 300;
  heroHost.querySelector = (q) => (q === ".heroimg" ? heroImg : null);
  scr(1512, 860, 2); heroHost.clientWidth = 1158;
  const s1 = big("Luxor.jpg", 5650), s2 = big("Giza.jpg", 10104, 3.2), s3 = small("Gate.jpg", 1920);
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
    scr(1920, 1000, 1); heroIdx = 0; heroImg._photo = null; LOADS.length = 0; showHero(); flush();
    return LOADS.map(px);
  });
  T("saveData", () => {
    scr(1512, 860, 2); navigator.connection = { saveData: true };
    heroIdx = 1; LOADS.length = 0; showHero(); flush();
    navigator.connection = undefined;
    return LOADS.map(px);
  });
  T("lean", () => {            // a connection the browser rates below 4G: no sharper copy either
    scr(1512, 860, 2); navigator.connection = { effectiveType: "3g" };
    heroIdx = 0; heroImg._photo = null; LOADS.length = 0; showHero(); flush();
    navigator.connection = undefined;
    return LOADS.map(px);
  });
  T("phone3x", () => {         // a 3x phone's 360x220 box: 960 in 1080 device px (1.125x) stays
    scr(390, 844, 3); heroHost.clientWidth = 360; heroImg.clientHeight = 220;
    heroIdx = 0; heroImg._photo = null; LOADS.length = 0; showHero(); flush();
    const r = LOADS.map(px);
    heroHost.clientWidth = 1158; heroImg.clientHeight = 300;
    return r;
  });
  T("phonePano", () => {       // a panorama on a 3x phone (Giza, ar 2.4: 528 CSS px, its 1280 in 1584 device px) stays too
    scr(390, 844, 3); heroHost.clientWidth = 360; heroImg.clientHeight = 220;
    const keep = heroUrls; heroUrls = [big("Pano.jpg", 10104, 2.4), s1];
    heroIdx = 0; heroImg._photo = null; LOADS.length = 0; showHero(); flush();
    const r = LOADS.map(px);
    heroUrls = keep; heroHost.clientWidth = 1158; heroImg.clientHeight = 300;
    return r;
  });
  T("heroWait", () => {        // the sharp copy waits for the first copy, 800ms and the next slide's warm load
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = null; LOADS.length = 0; TIMERS.length = 0;
    showHero();
    flush1();                  // the first copy and the warm load land; the 800ms timer is set
    const afterLoad = LOADS.slice(2).map(px);
    flush1();                  // the timer: now the sharp copy is asked
    const afterTimer = LOADS.slice(2).map(px), timers = TIMERS.slice();
    flush();
    heroIdx = 2; heroImg._photo = null; LOADS.length = 0;
    const warm = heroSrc(0, "first");
    HOLD[warm] = 1; showHero(); flush(); delete HOLD[warm];
    return { timers, afterLoad, afterTimer, held: LOADS.map(px) };
  });
  T("heroCancel", () => {      // a slide change drops the sharp load in flight
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = null; LOADS.length = 0;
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
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = null; showHero(); flush();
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
    scr(1512, 860, 2); heroIdx = 0; heroImg._photo = null;
    showHero(); openLightbox(); flush();
    const whileOpen = px(heroImg.src), viewer = px(lbImg.src);
    closeLightbox(); flush();
    return { whileOpen, viewer, afterClose: px(heroImg.src) };
  });
  T("viewerPortrait", () => {  // a portrait one arrow away: warmed and shown at the viewer's 960, not its 1920 cover crop
    const keep = heroUrls, tower = big("Dom.jpg", 3062, 0.62);
    scr(1280, 800, 2); heroUrls = [s1, tower, s3]; heroIdx = 0; heroImg._photo = null;
    showHero(); flush(); LOADS.length = 0; openLightbox();
    const warmed = LOADS.slice(-2).map(px);
    flush(); LOADS.length = 0; heroStep(1);           // the carousel behind starts its 1920; the viewer doesn't wait for it
    const shown = px(lbImg.src), carousel = px(heroImg.src);
    flush(); const after = px(lbImg.src);
    closeLightbox(); flush();
    heroUrls = keep; heroIdx = 0; heroImg._photo = null; scr(1512, 860, 2);
    return { warmed, shown, carousel, after };
  });
  T("noRaw", () => {           // an unscaled 1916px portrait (Madagascar's 6.8 MB lemur): the viewer never asks the file
    const lem = small("Lemur.jpg", 1916, 0.75), r = {};
    heroUrls = [lem, s1]; heroIdx = 0; heroImg._photo = null;
    scr(1920, 1000, 1); LOADS.length = 0; showHero(); flush(); openLightbox(); flush();
    r.x1 = { raw: LOADS.filter((u) => u === lem.thumb).length, shown: px(lbImg.src) };
    closeLightbox();
    scr(1512, 860, 2); heroIdx = 1; heroImg._photo = null; showHero(); flush(); openLightbox(); flush();
    LOADS.length = 0; heroStep(1); flush();
    r.arrow = { raw: LOADS.filter((u) => u === lem.thumb).length, shown: px(lbImg.src) };
    closeLightbox(); flush();
    r.hero = px(heroImg.src);
    heroUrls = [s1, s2, s3]; heroIdx = 0; heroImg._photo = null;
    return r;
  });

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
  photoSubjects = () => ["Luxor Temple", "Gouina Falls"];
  delete _heroCache.EG;
  const list = await iconicPhotos("EG");
  out.iconic = list.map((p) => p.thumb);
  print(JSON.stringify(out));
})().catch((e) => print(JSON.stringify({ error: String(e && e.stack || e) })));
"""

with tempfile.TemporaryDirectory() as d:
    sp = os.path.join(d, "run.js")
    open(sp, "w", encoding="utf-8").write(HARNESS + "\n" + APP + "\n"
                                          + DRIVER.replace("STEPS.has", "new Set(%s).has" % json.dumps(sorted(STEPS))))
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

k = g("kept")
results.append(ok(k.get("lux") == [5650, 0] and k.get("gou") == [1920, 1920] and k.get("pin") == [4608, 0],
                  "wikiIconic and commonsPhoto keep the original's width as ow (and w only for an unscaled file) (%s)" % k))

a = g("at")
results.append(ok(a.get("big1512") == 3840 and a.get("big768") == 1920 and a.get("bigPhone") == 1280 and a.get("big1x") == 1280,
                  "a 4000px original: 3840 for a 1158px box at 2x (2316 device px), 1920 at 768@2, 1280 on a 3x phone, 1280 at 1x (%s)"
                  % {x: a.get(x) for x in ("big1512", "big768", "bigPhone", "big1x")}))
results.append(ok(a.get("s900") == U + "thumb/a/ab/S.jpg/960px-S.jpg" and a.get("s900phone") == 500,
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
results.append(ok(a.get("canada") == 1920,
                  "a 11036px panorama on a 3x phone (1966 device px): 1920, within 10%%, not a 3840 (%s)" % a.get("canada")))

gr = g("grid")
results.append(ok(gr.get("n", 0) > 20000 and gr.get("nbad") == 0,
                  "%s URLs over JPEG and PNG x 18 originals x 5 shapes x 4 screens x 8 boxes: every width is a thumbnail step, no original past 1920px (%s)"
                  % (gr.get("n"), gr.get("bad"))))
results.append(ok(gr.get("nfirstDiff") == 0, "the carousel's first request is the file the page asked for before, in every case (%s)" % gr.get("firstDiff")))
results.append(ok(gr.get("nlossless") == 0, "a PNG is never asked past 1920px or past its own width, in any case (%s)" % gr.get("lossless")))
results.append(ok(gr.get("nheroBig") == 0, "the carousel's sharp copy is never a 3840px step past 12 MP (a portrait or square) (%s)" % gr.get("heroBig")))

h = g("hero")
results.append(ok(h.get("first") == 1920 and h.get("firstWas") == 1920 and h.get("sharp") == 3840 and h.get("warmed") == [1920, 1920]
                  and h.get("again") == 0,
                  "carousel at 1512@2: first paint 1920 as before, the next slide warmed at 1920, then 3840 once loaded; a redraw reloads nothing (%s)" % h))
hg = g("heroGate")
results.append(ok(hg.get("first") == 1280 and hg.get("firstWas") == 1280 and hg.get("sharp") == U + "thumb/a/ab/Gate.jpg/1920px-Gate.jpg",
                  "a 1920px original (Brandenburg Gate): first 1280 as before, then its 1920 step, not the 1280 cap (%s)" % hg))
results.append(ok(js.get("hero1x") == [1280, 1280],
                  "a 1x desktop asks the slide and the next once each (1280): nothing more (%s)" % js.get("hero1x")))
results.append(ok(js.get("saveData") == [1920, 1280], "Save-Data on: no sharper copy is fetched (%s)" % js.get("saveData")))
results.append(ok(js.get("lean") == [1920, 1920], "a connection rated below 4G: no sharper copy is fetched (%s)" % js.get("lean")))
results.append(ok(js.get("phone3x") == [960, 1920],
                  "a 3x phone's carousel keeps its 960 (1.125x of 1080 device px), the next slide warmed (a panorama, 1920): no second copy (%s)" % js.get("phone3x")))
vp = js.get("viewerPortrait") or {}
results.append(ok(vp.get("warmed") == [960, 1280] and vp.get("shown") == 960 and vp.get("carousel") == 1920 and vp.get("after") == 960,
                  "the viewer's neighbours: a portrait warmed at the viewer's 960 (not its 1920 cover crop), and an arrow onto it shows that 960 at once while the carousel behind loads its 1920 (%s)" % vp))
results.append(ok(js.get("phonePano") == [1280, 960],
                  "a panorama on a 3x phone keeps its first 1280 (1584 device px, 1.24x), the next slide warmed at 960: no second copy (%s)" % js.get("phonePano")))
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
results.append(ok(js.get("singleRow") is True, "the viewer starts on the row's thumb as drawn"))

t = g("thumbs")
results.append(ok(t.get("2x") == 330 and t.get("3x") == 330 and t.get("wide2x") == 330 and t.get("pano2x") == 500 and t.get("pano3x") == 500
                  and t.get("smallOrig") == U + "thumb/a/ab/Tara.jpg/330px-Tara.jpg",
                  "things-to-do thumbs (84x58): 330, 500 only where a panorama is drawn wider than 330 device px, a 362px original as its 330 (%s)" % t))
tf = g("tiff")
results.append(ok(tf.get("phone") == U + "thumb/a/ab/Beit.tif/lossy-page1-1280px-Beit.tif.jpg"
                  and tf.get("desk") == U + "thumb/a/ab/Beit.tif/lossy-page1-3840px-Beit.tif.jpg",
                  "a TIFF's lossy-page1- thumb resizes: 1280 on a 3x phone, 3840 at 1512@2 (%s)" % tf))
results.append(ok(js.get("iconic") == [U + "thumb/a/ab/Luxor_Temple.jpg/1920px-Luxor_Temple.jpg", U + "a/ab/Gouina.jpg"]
                  and "heroThumb" not in APP,
                  "iconicPhotos keeps the API's URLs; heroThumb is gone (%s)" % js.get("iconic")))
print("\n%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
