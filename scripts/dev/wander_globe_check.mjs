// wander_globe_check.mjs — the Wander List's Map | 🌍 Globe view in a real browser (round 20).
// Usage (a LOCAL server only; accounts on, so "Save this map" shows over the map from 561px):
//   /usr/bin/python3 scripts/mock_upstash.py 8931 &
//   UPSTASH_REDIS_REST_URL=http://127.0.0.1:8931 UPSTASH_REDIS_REST_TOKEN=mock RESEND_API_KEY=mock FX_PUBLIC=1 \
//     /usr/bin/python3 server.py 8950 &
//   WG_BASE=http://127.0.0.1:8950 WG_CASE=switch WG_W=390 CDP_TIMEOUT=50 node cdp.mjs ./wander_globe_check.mjs
// WG_W     viewport width (<=560 runs as a phone: touch, phone UA, 2x)     WG_DARK=1  dark theme (default light)
// WG_SHOT=1  switch: screenshots of Map and Globe view to scripts/dev/shots/wg-<view>-<W>-<theme>.png
// WG_SEED  JSON object of localStorage set before the first load (string values stored as they are,
//          anything else JSON.stringify'd); default: 34 been + 3 want to go (plus wg_wlview=globe in
//          prepaint and the globe cases; draw: Been FR, DE, JP + Want PE). Kept across this run's
//          reloads (seeded once per tab), except in prepaint, which is cold every load.
// WG_CASE
//   switch         press Globe: the box is min(width, 480) tall, the flat svg hidden, ⛶ and "Save this map" where
//                  they were, ＋/－ shown at every width (B1) with ⌂ under them (up to 760, B1-1b: ⌂ under ⛶ as in Map
//                  view, － ＋ a row in the bottom-right corner, off the disc), the stack inside the box,
//                  html[data-wlv] and wg_wlview set; reload: still Globe; press Map: today's box back, attribute and
//                  key gone.
//   switch_zoomed  a continent chip zooms the map, then Globe and Map are pressed with 4px of pointer
//                  movement between down and up: each press switches; then a pan of the zoomed flat map
//                  and a press on Globe: it still switches (a pan's leftover click guard can't eat it).
//   prepaint       wg_wlview=globe seeded, cold, a slow link (150 ms, 1.6 Mbps): the first paint (app.js
//                  blocked) has #visitedMap at its final height; no layout shift from the map box, and CLS
//                  not worse than WG_REF (the base tree's server) with the same seed (0 where the base's is 0).
//  The globe (Task 7; these seed wg_wlview=globe unless WG_SEED says otherwise):
//   draw           Been FR, DE, JP + Want PE: the box (role img) in the map, four canvases (halo, map, the light: CSS
//                  multiply, limb/gloss/rim),
//                  the map canvas round(box x min(dpr, 3)); sampled from their composite: Been G_HL and Want
//                  WISH_GLOBE_RGB as lit on the sphere and under the limb/gloss, within dE 12; the same pixels with
//                  html[data-theme] light and dark.
//   marks_change_zoomed  (B1) k 4 on the UK at 'mid', Wales marked from a Top Picks map card: repainted at 'mid' only (no
//                  'lo' frame), the whole UK green.
//   drag           (B1 Task 7) a diagonal mouse drag (touch on a phone: sideways, then sideways-then-up) turns it both
//                  ways while it moves (vgDragStep, north up: 1/r radians a px up and down, 1/(r cos lat) sideways,
//                  cos lat at least 0.2), a sideways drag never tilts
//                  it, letting go moves nothing; the spin stops, the last frame sharp; the page doesn't scroll.
//   drag_live_tilt (B1 Task 7) held, moved up then back down: every latitude reached is drawn while the pointer is
//                  down (moving frames, the picture changing each step); let go, one sharp frame.
//   touch_scroll   (B1 Task 7, Doug's Q1; touch at both widths) at k 1 on the page (host touch-action pan-y) a
//                  vertical swipe that starts on the globe scrolls the page and turns nothing; one that starts
//                  sideways turns it, then its up tilts it, the page staying; one whose first 9 px go sideways and
//                  then turn hard up (before the browser's own 15 px slop) stays the globe's, the page never scrolling
//                  (B1 pass 2: its touchmoves are prevented once it turned); in full screen (touch-action none) a
//                  vertical swipe tilts it.
//   touch_zoomed_turn (B1 Task 7; touch) at k 2 (.wlgzoom, touch-action none) a vertical swipe turns it (-80/r),
//                  the page stays.
//   pinch          (B1 Task 7; touch) pointer events dispatched in the page (two fingers 100 -> 200 px: k 2, the place
//                  under their midpoint held), then a CDP touch pinch (100 -> 180 px: k 1.8): never the page
//                  (visualViewport.scale 1, no scroll), sharp after.
//   resize_mid_gesture (B1 Task 7) a rotation (W x H -> H x W and back), ⛶ in and ⛶ out during a ＋ tween: it lands on
//                  its target k (1.6, 2.56, 4.096), no transform, canvas round(box x min(dpr, 3)); WG_PART=pinch: the
//                  same during a two-finger pinch (touch), which goes on and ends clean.
//   spin           6°/s ±30% over 5 s, at most 30 frames a second (WLG_SPIN_FPS); a drag stops it for good (sharp); a
//                  hidden page runs no spin frames and resumes; WG_RM=1 (reduced motion): no spin frame ever.
//   home           (B1) a chip zooms both maps, a drag turns the globe; ⌂ flies it back to the start view (the Been
//                  countries' middle, k 1) in 520 ms, sharp after; the flat map's zoom untouched; the spin stays off.
//   fs             ⛶ in Globe view: a bigger canvas at round(box x min(dpr, 3)) (round(box x 1.25) while the spin runs over
//                  2 MP), a round disc, canvas memory within 3 x box x dpr^2 (G10); ✕ and Esc back to the box.
//   isolation      (B1) a plain wheel over the globe scrolls the page and shows the "⌘ + scroll to zoom" hint, the
//                  globe unzoomed; after a continent chip, a drag on the globe leaves the flat map's zoom alone and
//                  marks nothing (B1-1c: a tap or click marks: the tap_* cases).
//  Zoom (B1 Task 6; the spin stopped first, so it moves nothing that is measured, except in lod_requests):
//   zoom_wheel     ⌘/Ctrl + wheel zooms x1.25 a notch toward the pointer (the place under it within 1 px), a burst
//                  of small deltas (a trackpad pinch) smoothly, every event the page received counted (CDP's
//                  deltaY reaches a 2x phone halved), out to k 1 and never under; never the page (no scroll, no
//                  page zoom, no hint); a plain wheel then scrolls the page and shows the hint.
//   zoom_buttons   ＋/－ shown and named at 390 and 1280 inside the box (1280: ⛶ ＋ － ⌂, 38 px apart; up to 760: ⛶ ⌂ 38 px
//                  apart, － ＋ a row in the bottom-right corner, B1-1b); ＋ k 1.6 about the
//                  centre (tweened, sharp after, touch-action none while zoomed), － back to 1 and no further, eight
//                  ＋ cap at 8; after a drag ⌂ flies back to the start view; the flat map's zoom never touched.
//   no_dbl_zoom    (B1-1c) a mouse double-click on France (and at 390 a touch double-tap) never zooms (no tween, k 1,
//                  the view unchanged) and toggles it twice, as on the flat map; a double-click on ＋ is its two clicks
//                  (x1.6 twice); no dblclick listener anywhere in #visitedMap (DOMDebugger), wlgDbl/wlgDblClick gone.
//   fs_zoom        ⛶: a plain wheel zooms toward the pointer (no hint, touch-action none); zoomed and turned,
//                  ✕ carries k and rotation back to the page (canvas round(box x min(dpr, 3))), ⛶ again too.
//   lod_requests   /geo/world-50m.json: none on a Globe load at k 1, the spin or a drag, nor for the flat map's
//                  own zoom in Map view; once at the first zoom-in, never again; a fresh load: the first chip in
//                  Globe view asks once, later chips never. WG_PART=fs: a 1280x800@2 full screen asks once (its
//                  globe reaches D 10 at k 1), ✕ and ⛶ again never.
//   cont           a chip in Globe view flies the globe to wlgContView in 520 ms (and the flat map zooms too, the
//                  chips narrow as before); another chip flies on; the same chip again flies back to the start
//                  view; a chip in Map view moves only the flat map, the globe staying where it was.
//   marks_change_elsewhere  turned by a drag, then marks change from a Top Picks map card, Bulk add, Clear all +
//                  Undo, an account merge: the globe repaints with them, its rotation and spin state kept, box and
//                  switch still in the map. WG_PART=shared: a cold ?v=FR,JP with the viewer's own Want PE.
//   resize_mid_drag  a mouse drag held through 390 -> 768 -> 1280; a touch drag through 390x844 -> 844x390 ended by
//                  touchCancel; ⛶ open/close mid spin: canvas round(box x min(dpr, 3)) (the moving full-screen 1.25x
//                  over 2 MP), no transform left, the disc round, the drag ends clean.
//   heavy_traveller  120 Been (20 tiny islands, England, Scotland), 4x CPU: p90 drag frame <= 33 ms (WG_DPR=2: a 2x
//                  desktop screen).
//  Tap to mark (B1-1c; Globe view, France, Spain and Italy unmarked, Germany and Malta Been; every toggleMapMark
//  call logged; 390 = CDP touch, 1280 = mouse; WG_DPR=3/2 sets the screen's density, WG_SHOT=1 the shots):
//   tap_mark       k 1 on Europe, spin off: a tap/click on France marks it Been through one toggleMapMark, painted
//                  green (lit, dE <= 12); centre, k and level unchanged, the box where it was on screen; each frame
//                  sampled at France (40 rAFs) opaque, old colour then new, never back; a second tap unmarks; the
//                  Atlantic marks nothing; Wales marks GB (the flat map's code), England green; again unmarks;
//                  France again, then Map: the flat map (not redrawn while hidden) drawn with it Been. (Review pass 1)
//                  the canvas after the tap (only where the mark changed it repainted: wlgPaintMarks) against a full
//                  repaint of the same frame (getImageData): every differing pixel on an antialiased edge (none where
//                  the full repaint is flat), <= 24 levels, and away from the repainted rects only where two full
//                  paints that differ in that mark differ too (Skia antialiases each path whole).
//                  WG_SHOT=1: wg-tap-before/after (Doug's 390@3 pair with WG_DPR=3).
//   tap_mark_fs    ⛶: a tap on France marks it, still full screen, the view and canvas size unchanged, frames clean;
//                  k 4 at 'mid' on Spain: a tap marks Spain, k and level kept; Esc keeps both marks. After each tap
//                  the canvas against a full repaint, as tap_mark (WG_DPR=2 at 1280: over 2 MP, spec 8's case).
//   tap_jitter     (review pass 1) a finger's tap that rolls 5 px (as real ones do) marks France once at k 1, at k 4
//                  and in full screen, nothing turned; one that goes 10 px sideways turns the globe and marks
//                  nothing (1280: touch emulation on). (Review pass 2) at k 1 on the page one that rolls 10 px
//                  straight down (the page's way, short of the browser's slop: no scroll) marks France once, the
//                  page and the globe still.
//   tap_mark_want  ★ Want to go: a tap adds Italy to Want only (the warm colour); Germany (Been) gains Want, Been
//                  kept; both off again; the view never moved.
//   tap_no_gesture a drag, a flick, ＋ － ⌂, the switch, ⛶ and ✕ mark nothing; touch (1280: touch emulation on):
//                  a vertical swipe at k 1 scrolls the page and marks nothing, sideways-then-down nothing, a pinch
//                  whose fingers lift one at a time nothing.
//   tap_tiny       Malta Been: a tap 5 px off its middle (inside its dot's radius + 6 px) takes it off; unmarked,
//                  the same tap marks nothing (search-only); marked again, a tap on the dot's middle toggles once.
//                  (B1-2 Task 13b) Caribbean Netherlands Been at k 1 ('lo', which has no BQ shape): its dot at
//                  countryCentroids' point (the flat map's), a tap on it takes it off; unmarked, the same tap
//                  marks nothing.
//   hover_title    1280: the mouse at rest over France: the box's title is the flat map's (wlMapLook), cursor
//                  pointer; ocean: no title, grab; a click updates the title at once; a drag: no title, grabbing,
//                  marks nothing. WG_SHOT=1 (with WG_DPR=2): wg-hover-title, the title drawn by the test (headless
//                  Chrome draws no native tooltip). 390: a tap marks and sets no title or pointer class.
//   share_enabled_after_tap  both lists empty: 📸 off, no "Save this map"; a tap on France marks it and turns 📸 on,
//                  the box staying where it was on screen (on phones "Save this map" appears on its own line above
//                  the box: the scroll compensated, as the flat map's click does); unmarked, both off again.
//  The lazy script (B1-2 Task 9a; Globe view, the default seed):
//   lazy_fail      /vg.js fails to load (blocked at the network: the script's error event fires, as for a 404): d3g loads,
//                  vgLazyOk and the moved code (vgPaintMap) never arrive, the box shows the d3-failure state (the sea disc:
//                  data-drawn "disc", no layer), nothing thrown by the page's own code (the only errors, if Chrome logs
//                  any, are the network's for /vg.js, checked and taken off the list); Map view still works (its svg shown, a tap marks a country);
//                  /vg.js let through again, Globe asks for it once more (counted from CDP's network events: the failed
//                  script element leaves the page) and not for /vendor/d3geo.js, and draws the globe.
//  The share image (Task 8):
//   share_image    Globe view: 📸 saves wandergrade-wander-list-story-globe.png, 4320x7680, globe pixels (sea, land,
//                  Been, Want) in the band y 3320-5400 at each globe's centre, the flags band as full as Map view's;
//                  Map view: wandergrade-wander-list-story.png as before, a Want-only place #fb923c.
//                  B1-3 Task 17 (vector, straight into the card): every globe globeDraw on the card from 'mid' at 4x, tiny
//                  "zoom"; no card pixel the globes changed lies beyond 1.2R + 2 px of a centre; Been and Want at their
//                  centroids (their own, clear of borders, the graticule and the gloss, within 0.9 R) within CIE76 dE 10
//                  of colour x the light (and the limb); then Been France + Want Tonga, Palau, the Marshalls, Cayman: Tonga's centroid pixel within dE 10
//                  of WISH_GLOBE_RGB (its dot), the other three dotted too; then a one-globe Europe list: across Portugal's
//                  west coast at 39.5N, ocean to land within 3 output px (the stretched raster was 8-10).
//   share_fail     (B1-3 review 2) Globe view with /vg.js refused (the globe on its sea disc): 📸 still saves a card, Map
//                  view's story (wandergrade-wander-list-story.png, "downloaded"), with no globe_image ping and nothing
//                  thrown by the page (the only errors the network's for /vg.js).
//  Accessibility (Task 10; Map by default):
//   a11y           Tab reaches the switch once, on its checked button (roving tabindex), and leaves it with the
//                  next Tab; arrows switch views and move focus, aria-checked following; the accessibility tree
//                  has the radiogroup "View" with radios "Map" and "Globe", in Globe view the img named
//                  wlgLabel(...) and no flat-map img; with focus on the switch an account-merge render keeps it
//                  there (no scroll) and renames the globe; ⌂ and ⛶ keep their names; both buttons >= 24x24.
//  The counts (Task 9):
//   counts         a cold Globe load sends one POST /api/count "globe_open" (no credentials, no referrer, 204);
//                  Map and back, a drag, ⛶ in and out: no second one; a globe story image sends "globe_image",
//                  Map view's image nothing; GET /api/count (no-store) shows today's two numbers up by one each.
// WG_SWCANVAS=1 (a diagnostic): every 2D canvas willReadFrequently (drawn in software).
// Prints PASS/FAIL lines; the cdp.mjs errors list must be empty too.
const LIST = ["AR","AT","BS","BO","BA","BR","CA","CL","CN","CO","CZ","DO","GB-ENG","FR","DE","GR","GT","HU","IS","IT",
  "JP","MX","MA","PE","PL","PT","PR","SK","ES","SE","CH","TH","US","VN"];
const WANT = ["NZ", "KE", "PE"];
export default async ({ send, on, evaluate, setSize, scheme, nav, sleep, errs, shot }) => {
  const base = process.env.WG_BASE || 'http://127.0.0.1:8950', W = +(process.env.WG_W || 1280), phone = W <= 560;
  const kase = process.env.WG_CASE || 'switch', dark = process.env.WG_DARK === '1';
  const GLOBE = ['draw', 'drag', 'touch_scroll', 'spin', 'home', 'fs', 'isolation', 'marks_change_elsewhere', 'resize_mid_drag', 'heavy_traveller',
    'share_image', 'counts', 'marks_change_zoomed', 'zoom_wheel', 'zoom_buttons', 'no_dbl_zoom', 'fs_zoom', 'lod_requests', 'cont',
    'drag_live_tilt', 'touch_zoomed_turn', 'pinch', 'resize_mid_gesture', 'lazy_fail', 'share_fail'];
  // B1-1c: tap to mark (Globe view; France, Spain and Italy unmarked, Germany and Malta Been)
  const TAP = ['tap_mark', 'tap_mark_fs', 'tap_mark_want', 'tap_no_gesture', 'tap_tiny', 'hover_title', 'share_enabled_after_tap', 'tap_jitter'];
  GLOBE.push(...TAP);
  const seedObj = process.env.WG_SEED ? JSON.parse(process.env.WG_SEED)
    : kase === 'draw' || kase === 'marks_change_zoomed' ? { fx_visited: ['FR', 'DE', 'JP'], fx_wishlist: ['PE'], wg_wlview: 'globe' }
    : kase === 'share_enabled_after_tap' ? { fx_visited: [], fx_wishlist: [], wg_wlview: 'globe' }
    : TAP.includes(kase) ? { fx_visited: ['DE', 'JP', 'MT'], fx_wishlist: ['PE'], wg_wlview: 'globe' }
    : Object.assign({ fx_visited: LIST, fx_wishlist: WANT }, GLOBE.includes(kase) || kase === 'prepaint' ? { wg_wlview: 'globe' } : {});
  const rm = process.env.WG_RM === '1';
  const results = [];
  const ok = (c, m) => { results.push(!!c); console.log((c ? '  PASS  ' : '  FAIL  ') + m); };
  const url = (b = base) => b + '/?tab=visited&cb=' + Date.now();
  await setSize(W, phone ? 844 : 900, phone);
  const media = (rmOn) => send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: dark ? 'dark' : 'light' },
    { name: 'prefers-reduced-motion', value: rmOn ? 'reduce' : 'no-preference' }] });
  await scheme(dark);
  await media(rm);
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  const seedJs = Object.entries(seedObj).map(([k, v]) =>
    `localStorage.setItem(${JSON.stringify(k)}, ${JSON.stringify(typeof v === 'string' ? v : JSON.stringify(v))});`).join(' ');
  const cold = kase === 'prepaint';
  // WG_SWCANVAS=1 (a diagnostic): every 2D canvas made willReadFrequently (Chrome draws it in software, not on the GPU)
  if (process.env.WG_SWCANVAS === '1') await send('Page.addScriptToEvaluateOnNewDocument', { source: `(function () { const g0 = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (t, o) { return t === '2d' ? g0.call(this, t, Object.assign({}, o || {}, { willReadFrequently: true })) : g0.apply(this, arguments); }; })();` });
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
      zout: z('out') && getComputedStyle(z('out')).display, fs: r(z('fs')), reset: r(z('reset')), zinR: r(z('in')), zoutR: r(z('out')), zoom: r(map && map.querySelector('.mapzoom')),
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
  // The same press, without the wait after it (to look at a tween on its way).
  const tap = async (x, y) => {
    if (phone) {
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    } else {
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1 });
    }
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
    // where it sits: top left at every width (phones: its two icons), clear of ⌂/⛶ and "Save this map"
    const clear = (g) => g.wl.r <= g.zoom.l - 8 && (!g.vsave || g.vsave.b <= g.wl.t || g.vsave.t >= g.wl.b || g.vsave.r <= g.wl.l || g.vsave.l >= g.wl.r);
    ok(Math.abs(a.wl.t - a.map.t - 10) < 0.6 && Math.abs(a.wl.l - a.map.l - 10) < 0.6 && (!phone || a.wl.w <= 80) && clear(a),
       `top 10px, left 10px${phone ? ', its icons only' : ''} (top +${(a.wl.t - a.map.t).toFixed(1)}, left +${(a.wl.l - a.map.l).toFixed(1)}, ${a.wl.w}x${a.wl.h}), clear of the zoom column and "Save this map"`);
    // what it covers on the flat map: no country whose whole shape lies under it (a tap there can't reach it)
    const hid = await evaluate(`(function(){ const ui = document.querySelector('#visitedMap .wlview').getBoundingClientRect(), out = [];
      for (const p of document.querySelectorAll('#visitedMap > svg path[data-iso]')) { const b = p.getBoundingClientRect();
        if (b.width && b.left >= ui.left && b.right <= ui.right && b.top >= ui.top && b.bottom <= ui.bottom) out.push(p.getAttribute('data-iso')); }
      return out; })()`);
    ok(Array.isArray(hid) && hid.length === 0, `Map view: no country wholly under the switch (${JSON.stringify(hid)})`);
    const th = dark ? 'dark' : 'light';
    if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-map-${W}-${th}`));
    const p = centre(a, 'globe');
    await press(p[0], p[1]);
    const b = await evaluate(geo);
    if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-globe-${W}-${th}`));
    ok(b.attr === 'globe' && b.key === 'globe' && checked(b) === 'globe' && b.btns.find((x) => x.v === 'globe').tab === '0',
       `pressed Globe: data-wlv ${b.attr}, wg_wlview ${b.key}, ${checked(b)} checked and the Tab stop`);
    ok(Math.abs(b.map.h - Math.min(b.map.w, 480)) < 0.6, `Globe box: ${b.map.h}px tall for ${b.map.w}px wide (want ${Math.min(b.map.w, 480)})`);
    ok(b.svgDisp === 'none' && b.zin === 'block' && b.zout === 'block', `the flat svg hidden, ＋/－ shown: they zoom the globe (${b.svgDisp}, ${b.zin}, ${b.zout})`);
    ok(same(a.fs, b.fs) && same(a.vsave, b.vsave) && Math.abs(a.map.t - b.map.t) < 0.6,
       `⛶ and "Save this map" where they were (fs ${JSON.stringify(a.fs)} -> ${JSON.stringify(b.fs)}, vsave ${JSON.stringify(a.vsave)} -> ${JSON.stringify(b.vsave)})`);
    // B1: from 761px ⌂ under ＋ and － (32px buttons, 6px gaps: 3 x 38 below ⛶), where it already was; up to 760
    // (B1-1b: the column ran over a phone's globe) ⌂ stays right under ⛶ as in Map view, and － ＋ sit in a row in the
    // box's bottom-right corner (＋ in ⛶'s column, 6px up; － 36px left of it), off the disc (0.43 x the box from its
    // middle); everything inside the globe box
    const offDisc = (q) => { const cx = b.map.l + b.map.w / 2, cy = b.map.t + b.map.h / 2, R = 0.43 * Math.min(b.map.w, b.map.h);
      return !!q && Math.hypot(Math.max(q.l, Math.min(cx, q.r)) - cx, Math.max(q.t, Math.min(cy, q.b)) - cy) >= R - 0.5; };
    const inBox = (q) => !!q && q.t >= b.map.t - 0.5 && q.b <= b.map.b + 0.5 && q.l >= b.map.l - 0.5 && q.r <= b.map.r + 0.5;
    ok(b.reset && Math.abs(b.reset.l - b.fs.l) < 0.6 && [b.fs, b.reset, b.zinR, b.zoutR].every(inBox)
       && (W <= 760 ? same(a.reset, b.reset) && Math.abs(b.reset.t - b.fs.t - 38) < 0.6 && Math.abs(b.zinR.l - b.fs.l) < 0.6
           && Math.abs(b.map.b - b.zinR.b - 6) < 0.6 && Math.abs(b.zinR.t - b.zoutR.t) < 0.6 && Math.abs(b.zinR.l - b.zoutR.l - 36) < 0.6
           && offDisc(b.zinR) && offDisc(b.zoutR)
         : same(a.reset, b.reset) && Math.abs(b.reset.t - b.fs.t - 114) < 0.6),
       W <= 760 ? `⌂ right under ⛶ as in Map view (+${b.reset && (b.reset.t - b.fs.t).toFixed(1)}px; Map view +${a.reset && (a.reset.t - a.fs.t).toFixed(1)}px); － ＋ in a row in the bottom-right corner, off the disc (＋ ${JSON.stringify(b.zinR)}, － ${JSON.stringify(b.zoutR)}, box ${JSON.stringify(b.map)})`
         : `⌂ under ＋/－ (+${b.reset && (b.reset.t - b.fs.t).toFixed(1)}px; Map view +${a.reset && (a.reset.t - a.fs.t).toFixed(1)}px), the stack inside the box (⌂ ends ${b.reset && b.reset.b}, box ${b.map.b})`);
    ok(same(a.wl, b.wl) && clear(b), `the switch where it was, under the pointer that pressed it (${JSON.stringify(a.wl)} -> ${JSON.stringify(b.wl)})`);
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
  } else if (kase === 'a11y') {
    await nav(url(), 2500);
    ok(await ready(), 'the map and its switch are drawn');
    await mapInView();
    await send('Accessibility.enable');
    const key = async (k, code, vk, mods = 0) => {
      await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: k, code, windowsVirtualKeyCode: vk, modifiers: mods });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code, windowsVirtualKeyCode: vk, modifiers: mods });
      await sleep(250);
    };
    const st = `(function(){ const a = document.activeElement, b = _wlg.btns, map = document.getElementById('visitedMap');
      const tabbable = [...map.querySelectorAll('button, a[href], input, select, textarea, [tabindex]')]
        .filter((e) => e.tabIndex >= 0 && !e.disabled && e.getClientRects().length);
      const rect = (e) => { const r = e.getBoundingClientRect(); return [+r.width.toFixed(1), +r.height.toFixed(1)]; };
      const nm = (e) => e ? (e.getAttribute('aria-label') || e.getAttribute('title') || '') : null;
      return { view: wlView(), focus: a === b.map ? 'map' : a === b.globe ? 'globe' : (a && a.closest && a.closest('#visitedMap') ? 'map-other' : (a ? a.tagName : null)),
        checked: [b.map.getAttribute('aria-checked'), b.globe.getAttribute('aria-checked')], tabs: [b.map.tabIndex, b.globe.tabIndex],
        inTab: tabbable.filter((e) => e === b.map || e === b.globe).map((e) => e.dataset.v), sizes: [rect(b.map), rect(b.globe)],
        home: nm(map.querySelector('.mapzoom [data-z="reset"]')), full: nm(map.querySelector('.mapzoom [data-z="fs"]')),
        label: _wlg.box ? _wlg.box.getAttribute('aria-label') : null, want: typeof wlgLabel === 'function' ? wlgLabel(visited.size, wishlist.size) : 'wlgLabel missing', y: Math.round(scrollY),
        prev: (function(){ const i = tabbable.indexOf(b[wlView()]); return i > 0 ? i - 1 : -1; })() }; })()`;
    // the accessibility tree: the switch, its radios, the images, and the buttons' names (ignored nodes left out)
    const ax = async () => { const r = await send('Accessibility.getFullAXTree'); const nodes = (r.result && r.result.nodes) || [];
      const live = nodes.filter((n) => !n.ignored), byId = new Map(nodes.map((n) => [n.nodeId, n]));
      const role = (n) => n.role && n.role.value, name = (n) => (n.name && n.name.value) || '';
      const prop = (n, k) => ((n.properties || []).find((p) => p.name === k) || { value: {} }).value.value;
      const group = live.find((n) => role(n) === 'radiogroup' && name(n) === 'View');
      const under = (n, acc = []) => { for (const c of n.childIds || []) { const x = byId.get(c); if (x) { if (!x.ignored) acc.push(x); under(x, acc); } } return acc; };
      const radios = group ? under(group).filter((n) => role(n) === 'radio').map((n) => [name(n), String(prop(n, 'checked'))]) : null;
      return { group: !!group, radios, imgs: live.filter((n) => role(n) === 'image' || role(n) === 'img').map(name),
        buttons: live.filter((n) => role(n) === 'button').map(name) }; };
    let a = await evaluate(st);
    ok(a.view === 'map' && a.checked.join() === 'true,false' && a.tabs.join() === '0,-1' && a.inTab.join() === 'map',
       `Map view: Map checked, the switch's one Tab stop is Map ${JSON.stringify({ checked: a.checked, tabs: a.tabs, inTab: a.inTab })}`);
    ok(a.sizes.every(([w, h]) => w >= 24 && h >= 24), `both switch buttons at least 24x24 ${JSON.stringify(a.sizes)}`);
    const t0 = await ax();
    ok(t0.group && JSON.stringify(t0.radios) === JSON.stringify([['Map', 'true'], ['Globe', 'false']]) && t0.imgs.includes('Your travel map'),
       `the tree: radiogroup "View" with radios ${JSON.stringify(t0.radios)}; the flat map's img ${JSON.stringify(t0.imgs)}`);
    const names0 = [a.home, a.full];
    ok(a.home && a.full && t0.buttons.includes(a.home) && t0.buttons.includes(a.full), `⌂ "${a.home}" and ⛶ "${a.full}" named in the tree`);
    // Tab into the switch from the stop before it, through it in one Tab, and Shift+Tab back
    // (the stop before it in the page: the switch is the map's first, before ⛶/⌂)
    await evaluate(`(function(){
      const t = [...document.querySelectorAll('button, a[href], input, select, textarea, [tabindex]')].filter((e) => e.tabIndex >= 0 && !e.disabled && e.getClientRects().length);
      const i = t.indexOf(_wlg.btns[wlView()]); (t[i - 1] || document.body).focus({ preventScroll: true }); return i; })()`);
    await key('Tab', 'Tab', 9);
    const f1 = (await evaluate(st)).focus;
    await key('Tab', 'Tab', 9);
    const f2 = (await evaluate(st)).focus;
    await key('Tab', 'Tab', 9, 8);
    const f3 = (await evaluate(st)).focus;
    ok(f1 === 'map' && f2 !== 'globe' && f2 !== 'map' && f3 === 'map', `Tab lands on Map, the next Tab leaves the switch (${f2}), Shift+Tab comes back (${f1}, ${f3})`);
    // arrows: select and focus the other option
    await key('ArrowRight', 'ArrowRight', 39);
    a = await evaluate(st);
    const right = [a.view, a.focus, a.checked.join(), a.tabs.join()];
    await key('ArrowLeft', 'ArrowLeft', 37);
    a = await evaluate(st);
    const left = [a.view, a.focus, a.checked.join(), a.tabs.join()];
    await key('ArrowDown', 'ArrowDown', 40);
    await sleep(500);
    a = await evaluate(st);
    const down = [a.view, a.focus, a.checked.join(), a.tabs.join()];
    ok(right.join('|') === 'globe|globe|false,true|-1,0' && left.join('|') === 'map|map|true,false|0,-1' && down.join('|') === 'globe|globe|false,true|-1,0',
       `arrows switch and move focus: → ${right}, ← ${left}, ↓ ${down}`);
    const t1 = await ax();
    ok(JSON.stringify(t1.radios) === JSON.stringify([['Map', 'false'], ['Globe', 'true']]) && t1.imgs.includes(a.want) && a.label === a.want
       && !t1.imgs.includes('Your travel map'),
       `Globe view: radios ${JSON.stringify(t1.radios)}; the img "${a.label}" and no flat-map img ${JSON.stringify(t1.imgs)}`);
    ok(a.home === names0[0] && a.full === names0[1] && t1.buttons.includes(a.home) && t1.buttons.includes(a.full),
       `⌂ and ⛶ keep their names in Globe view ("${a.home}", "${a.full}")`);
    // an account merge lands while the switch has focus: the map is redrawn, focus stays, the globe is renamed
    const iso = await evaluate(`(function(){ return ['FI', 'EE', 'LT', 'LV', 'IE', 'EG', 'JO', 'OM'].find((i) => !visited.has(i) && !wishlist.has(i)); })()`);
    const y0 = a.y;
    await evaluate(`(async function(){ await acctMergeDown({ visited: [...ownVisited()], wishlist: [...loadWishlist(), ${JSON.stringify(iso)}] }); return 1; })()`);
    await sleep(500);
    const b = await evaluate(st);
    ok(b.focus === 'globe' && b.label === b.want && b.label !== a.label && b.y === y0 && (await evaluate(`wishlist.has(${JSON.stringify(iso)})`)) === true,
       `an account merge adding Want ${iso}: focus still on Globe (${b.focus}), no scroll (${y0} -> ${b.y}), renamed "${b.label}"`);
    // the same on Map: a merge render keeps focus on the Map button. Another addition: signed out there's
    // no sync base, so a merge only ever adds (a removal would render nothing and POST /api/auth/sync)
    await key('ArrowLeft', 'ArrowLeft', 37);
    const iso2 = await evaluate(`(function(){ return ['FI', 'EE', 'LT', 'LV', 'IE', 'EG', 'JO', 'OM'].find((i) => !visited.has(i) && !wishlist.has(i)); })()`);
    const y1 = (await evaluate(st)).y;
    await evaluate(`(async function(){ await acctMergeDown({ visited: [...ownVisited()], wishlist: [...loadWishlist(), ${JSON.stringify(iso2)}] }); return 1; })()`);
    await sleep(400);
    const c = await evaluate(st);
    ok(c.view === 'map' && c.focus === 'map' && c.y === y1 && c.label === c.want && c.label !== b.label
       && (await evaluate(`wishlist.has(${JSON.stringify(iso2)})`)) === true,
       `Map view, a merge adding Want ${iso2}: focus still on Map (${c.focus}), no scroll (${y1} -> ${c.y}), the globe renamed "${c.label}"`);
  } else if (GLOBE.includes(kase)) {
    // ---- the globe (Task 7) ----
    // spin frames counted from the first script on (requestAnimationFrame(wlgSpin) calls)
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `window.__spinRaf = 0; (function () { const r0 = window.requestAnimationFrame;
      window.requestAnimationFrame = function (f) { if (typeof wlgSpin === 'function' && f === wlgSpin) window.__spinRaf++; return r0.call(window, f); }; })();` });
    // (B1: rest = the map canvas at box x min(dpr, 3); moving = the last frame moved, its rest redraw pending; lvl = the layer drawn)
    const gst = `(function(){ const m = document.getElementById('visitedMap'), b = _wlg.box, cv = _wlg.cv;
      const r = b && b.getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 3);
      return { view: wlView(), drawn: b && b.getAttribute('data-drawn'), role: b && b.getAttribute('role'),
        ctr: _wlg.ctr && { lon: +_wlg.ctr.lon.toFixed(3), lat: +_wlg.ctr.lat.toFixed(3) }, spin: _wlg.spin, raf: !!_wlg.raf,
        drag: !!_wlg.drag, cv: cv && [cv.width, cv.height], box: b && [b.clientWidth, b.clientHeight], dpr,
        k: _wlg.k, lvl: _wlg.lvl, moving: !!_wlg.settle, zg: !!_wlg.zg, transform: _wlg.stack ? _wlg.stack.style.transform : null, tw: !!_wlg.tw,
        zoomcls: !!m && m.classList.contains('wlgzoom'),
        rest: !!(b && cv) && cv.width === Math.round(b.clientWidth * dpr) && cv.height === Math.round(b.clientHeight * dpr),
        canvases: b ? b.querySelectorAll('canvas').length : 0,
        shade: !!b && !!b.querySelector('canvas.wlgshade') && getComputedStyle(b.querySelector('canvas.wlgshade')).mixBlendMode,
        mem: b && typeof canvasPx === 'function' ? +(canvasPx({ dom: [...b.querySelectorAll('canvas')], slot: 'wlg' }) / (b.clientWidth * b.clientHeight * dpr * dpr)).toFixed(3) : null,
        boxIn: !!b && b.parentElement === m, uiIn: !!_wlg.ui && _wlg.ui.parentElement === m, touch: m && getComputedStyle(m).touchAction,
        zoom: m && m._zoom ? JSON.stringify(m._zoom) : null, zoomed: !!m && m.classList.contains('zoomed'), fs: !!document.querySelector('.mapfs'),
        visited: [...visited].sort().join(','), wishlist: [...wishlist].sort().join(','), y: Math.round(scrollY), frames: window.__spinRaf,
        rect: r && { l: r.left, t: r.top, w: r.width, h: r.height, cx: Math.round(r.left + r.width / 2), cy: Math.round(r.top + r.height / 2) } }; })()`;
    // B1: what is on screen is four canvases (halo, map, the light, limb/gloss/rim): every canvas of the box drawn in DOM
    // order, at its place on screen, with its CSS mix-blend-mode (the light's multiply), into one offscreen canvas at the
    // map canvas's density (a hidden one skipped: full screen's other map canvas, wlgMapCv)
    const COMP = `const __comp = () => { const b = _wlg.box, br = b.getBoundingClientRect(), s = _wlg.cv.width / b.clientWidth;
      const c = document.createElement('canvas'); c.width = _wlg.cv.width; c.height = _wlg.cv.height; const g = c.getContext('2d');
      for (const k of b.querySelectorAll('canvas')) { const q = k.getBoundingClientRect(); if (!q.width || !k.width || getComputedStyle(k).visibility === 'hidden') continue;
        g.globalCompositeOperation = getComputedStyle(k).mixBlendMode === 'multiply' ? 'multiply' : 'source-over';
        g.drawImage(k, (q.left - br.left) * s, (q.top - br.top) * s, q.width * s, q.height * s); }
      g.globalCompositeOperation = 'source-over'; return { c, g, s }; };`;
    // the globe's pixel (3x3 mean) at a place's centroid, or null on the far side; d = its distance from the centre in radii
    // (B1: on the composite; want = rgb, if given: what that colour looks like there, lit (vgShade's Lambert grey), then under the
    // front decoration's limb and gloss; dE = CIE76 between the two)
    // (iso: its centroid; or a [lon, lat] point)
    const pxAt = (iso, rgb) => evaluate(`(function(){ ${COMP} const at = ${JSON.stringify(iso)}, C = Array.isArray(at) ? at : countryCentroids()[GUIDE_PARENT[at] || at];
      const b = _wlg.box; if (!C || !b) return null; const v = wlgView(b.clientWidth, b.clientHeight), q = globeProject(C[0], C[1], v);
      if (!q[2]) return null; const { g, s } = __comp(), x = Math.round(q[0] * s), y = Math.round(q[1] * s);
      const d = g.getImageData(x - 1, y - 1, 3, 3).data; const o = [0, 0, 0];
      for (let i = 0; i < 9; i++) { o[0] += d[i * 4]; o[1] += d[i * 4 + 1]; o[2] += d[i * 4 + 2]; }
      const c = o.map((k) => Math.round(k / 9)), out = { c, d: +(Math.hypot(q[0] - v.cx, q[1] - v.cy) / v.r).toFixed(2) };
      const rgb = ${JSON.stringify(rgb || null)};
      if (rgb) {
        const nx = (q[0] - v.cx) / v.r, ny = (v.cy - q[1]) / v.r, nz = Math.sqrt(Math.max(0, 1 - nx * nx - ny * ny)), lm = Math.hypot(-0.42, 0.55, 0.72);
        const lum = Math.min(1, 0.62 + 0.42 * Math.max(0, (-0.42 * nx + 0.55 * ny + 0.72 * nz) / lm)), dd = out.d;
        const la = dd <= 0.55 ? 0 : dd <= 0.91 ? 0.06 * (dd - 0.55) / 0.36 : 0.06 + 0.44 * (dd - 0.91) / 0.09;
        const ex = (q[0] - (v.cx - 0.38 * v.r)) / v.r, ey = (q[1] - (v.cy - 0.48 * v.r)) / v.r, ca = Math.cos(0.5), sa = Math.sin(0.5);
        const gx = ex * ca - ey * sa, gy = ex * sa + ey * ca, gl = (gx / 0.42) ** 2 + (gy / 0.2) ** 2 <= 1 ? 0.15 : 0;
        const want = rgb.map((k, i) => { let u = k * lum; u = u * (1 - la) + [2, 16, 38][i] * la; return u * (1 - gl) + 255 * gl; });
        const lab = (p) => { const f = (u) => { u /= 255; return u <= 0.04045 ? u / 12.92 : ((u + 0.055) / 1.055) ** 2.4; };
          const [R, G, B] = p.map(f), X = (0.4124 * R + 0.3576 * G + 0.1805 * B) / 0.95047, Y = 0.2126 * R + 0.7152 * G + 0.0722 * B, Z = (0.0193 * R + 0.1192 * G + 0.9505 * B) / 1.08883;
          const h = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116); return [116 * h(Y) - 16, 500 * (h(X) - h(Y)), 200 * (h(Y) - h(Z))]; };
        const A = lab(c), B2 = lab(want); out.want = want.map(Math.round); out.dE = +Math.hypot(A[0] - B2[0], A[1] - B2[1], A[2] - B2[2]).toFixed(1);
      }
      return out; })()`);
    const isBeen = (c) => !!c && c[1] > 40 && c[0] < c[1] * 0.2 && c[2] < c[1] * 0.6;
    const isWant = (c) => !!c && c[0] > 100 && c[1] < c[0] * 0.65 && c[2] < c[1] * 0.5;
    // the composite's opaque extent (the disc), device px
    const disc = `(function(){ ${COMP} const { c: cv, g } = __comp(), W = cv.width, H = cv.height, d = g.getImageData(0, 0, W, H).data;
      let x0 = 1e9, x1 = -1, y0 = 1e9, y1 = -1;
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (d[(y * W + x) * 4 + 3] >= 250) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
      return { w: x1 - x0 + 1, h: y1 - y0 + 1 }; })()`;
    const hash = `(function(){ ${COMP} const { c: cv, g } = __comp(), d = g.getImageData(0, 0, cv.width, cv.height).data; let h = 0x811c9dc5;
      for (let i = 0; i < d.length; i += 7) { h ^= d[i]; h = Math.imul(h, 0x01000193) >>> 0; } return h.toString(16); })()`;
    const globeReady = async () => {
      for (let i = 0; i < 60; i++) {
        const r = await evaluate(`(function(){ return !!(_wlg.box && _wlg.box.isConnected && _wlg.box.getAttribute('data-drawn') === 'globe' && _wlg.cv.width > 0); })()`);
        if (r === true) return true;
        await sleep(200);
      }
      return false;
    };
    // the map canvas: round(box x min(dpr, 3)); a moving full-screen frame over 2 MP at 1.25x (VG_ZOOM_DPR, B1-1b) where its
    // second canvas fits G10 (wlgLowFits, ported), and so is a zoom gesture's re-projection there (zg: a gesture in progress;
    // a zoom-in's first frames only CSS-scale the one at rest)
    const lowFits = (w, h, d) => { const px = (s) => (Math.ceil(w * s) + 1) * (Math.ceil(h * s) + 1);
      return d > 1.25 && 2 * px(d) + px(1) + px(1.25) + 512 * 512 <= 3 * w * h * d * d; };
    const sizeOK = (g) => { if (!g.cv) return false; const at = (d) => g.cv[0] === Math.round(g.box[0] * d) && g.cv[1] === Math.round(g.box[1] * d);
      const big = g.moving && g.fs && g.box[0] * g.box[1] * g.dpr * g.dpr > 2e6 && lowFits(g.box[0], g.box[1], g.dpr), low = Math.min(g.dpr, 1.25);
      return big ? at(low) || (g.zg && at(g.dpr)) : at(g.dpr) || (g.moving && g.zg && at(low)); };
    const wrapLon = (d) => ((d % 360) + 540) % 360 - 180;
    const load = async (u = url()) => { await nav(u, 2500); ok(await ready() && await globeReady(), 'the map, its switch and the globe are drawn'); await mapInView(); };
    const tchSwipe = async (pts) => {
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: pts[0][0], y: pts[0][1] }] });
      for (const p of pts.slice(1)) { await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: p[0], y: p[1] }] }); await sleep(16); }
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      await sleep(500);
    };
    const mouse = (type, x, y, buttons = 1) => send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' && !buttons ? 'none' : 'left', buttons, clickCount: 1 });
    // (B1 Task 7) touches through CDP (one or two points), a swipe (a frame between moves), a touch screen at a desktop
    // width (a tablet or touch laptop: touch on, no phone UA), the globe's radius now, the page's scroll and pinch
    const touch = (type, pts) => send('Input.dispatchTouchEvent', { type, touchPoints: pts.map((p, i) => ({ x: p[0], y: p[1], id: i })) });
    const swipe = async (pts) => { await touch('touchStart', [pts[0]]); for (const p of pts.slice(1)) { await touch('touchMove', [p]); await sleep(16); } await touch('touchEnd', []); await sleep(500); };
    const touchOn = () => send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
    const rNow = `(function(){ return wlgView(_wlg.box.clientWidth, _wlg.box.clientHeight).r; })()`;
    const page = `(function(){ return { y: Math.round(scrollY), vv: window.visualViewport ? +visualViewport.scale.toFixed(3) : 1 }; })()`;

    if (kase === 'draw') {
      await media(true);                    // reduced motion: no spin, so the two themes' frames are the same view
      await load();
      let g = await evaluate(gst);
      ok(g.view === 'globe' && g.role === 'img' && g.boxIn && g.uiIn && sizeOK(g) && g.lvl === 'lo' && g.canvases === 4 && g.shade === 'multiply',
         `the globe box (role ${g.role}) inside #visitedMap with the switch, ${g.canvases} canvases (the light ${g.shade}), the map canvas ${g.cv} = round(box ${g.box} x ${g.dpr}), level ${g.lvl}`);
      // B1: a mark's colour as lit on the sphere and under the front decoration's limb and gloss (pxAt's want), within dE 12
      const fr = await pxAt('FR', [10, 125, 40]), de = await pxAt('DE', [10, 125, 40]);
      ok(isBeen(fr && fr.c) && isBeen(de && de.c) && fr.dE <= 12 && de.dE <= 12,
         `Been in the site green, lit: FR ${JSON.stringify(fr)}, DE ${JSON.stringify(de)} (dE <= 12)`);
      // turn to Peru to see the Want colour (a view change, painted sharp)
      await evaluate(`(function(){ const c = countryCentroids().PE; _wlg.ctr = { lon: c[0], lat: c[1] }; wlgPaint(false); return 1; })()`);
      const pe = await pxAt('PE', [249, 115, 22]);
      ok(isWant(pe && pe.c) && pe.dE <= 12, `Want only in the warm colour, lit: PE ${JSON.stringify(pe)} (WISH_GLOBE_RGB; dE <= 12)`);
      const h1 = await evaluate(hash);
      await evaluate(`(function(){ document.documentElement.setAttribute('data-theme', ${JSON.stringify(dark ? 'light' : 'dark')}); wlgPaint(false); return 1; })()`);
      const h2 = await evaluate(hash);
      ok(h1 === h2, `the same pixels in the other theme (${h1} vs ${h2})`);
      if (process.env.WG_SHOT === '1') { await evaluate(`(function(){ document.documentElement.setAttribute('data-theme', ${JSON.stringify(dark ? 'dark' : 'light')}); return 1; })()`);
        console.log('  shot ' + await shot(`wg-globe-draw-${W}-${dark ? 'dark' : 'light'}`)); }
    } else if (kase === 'marks_change_zoomed') {
      // B1 (Review Focus 5): zoomed in to k 4 on the UK at 'mid', Wales marked Been from a Top Picks map card: the globe
      // repaints at 'mid' with the whole UK (the four nations) green, and no frame in between draws 'lo'
      await media(true);
      await load();
      await evaluate(`(function(){ _wlg.spin = false; _wlg.k = 4; _wlg.ctr = { lon: -3, lat: 54 }; wlgWantMid(); wlgPaint(false); return 1; })()`);
      let lv = null;
      for (let i = 0; i < 40 && lv !== 'mid'; i++) { await sleep(150); lv = await evaluate(`_wlg.lvl`); }
      const WALES = [-3.75, 52.3], NATIONS = { WLS: WALES, ENG: [-1.5, 52.8], SCT: [-4.2, 56.8], NIR: [-7.3, 54.6] };
      const before = await pxAt(WALES);
      ok(lv === 'mid' && !isBeen(before && before.c), `k 4 on the UK: 'mid' drawn (${lv}), Wales unmarked ${JSON.stringify(before)}`);
      await evaluate(`(function(){ window.__lv = []; const p0 = wlgPaint; window.wlgPaint = function (m) { p0(m); window.__lv.push([!!m, _wlg.lvl]); }; return 1; })()`);
      await send('Network.setBlockedURLs', { urls: ['*wikimedia.org*', '*wikipedia.org*'] });
      const card = await evaluate(`(async function(){ await activateTab('value'); for (let i = 0; i < 50 && !document.querySelector('#valueMap svg'); i++) await new Promise((r) => setTimeout(r, 200));
        showCountryCard('GB-WLS', document.getElementById('valueMap')); let b = null;
        for (let i = 0; i < 50 && !(b = document.querySelector('.countrycard [data-cc="visit"]')); i++) await new Promise((r) => setTimeout(r, 100));
        if (b) b.click(); const marked = visited.has('GB-WLS'); await activateTab('visited'); return { button: !!b, marked }; })()`);
      ok(card && card.button && card.marked, `the Top Picks map card's ✓ marked Wales ${JSON.stringify(card)}`);
      await mapInView();
      await sleep(600);
      const lvs = await evaluate(`window.__lv`), g1 = await evaluate(gst);
      const px = {}; for (const n of Object.keys(NATIONS)) px[n] = await pxAt(NATIONS[n], [10, 125, 40]);
      ok(Array.isArray(lvs) && lvs.length >= 1 && lvs.every((x) => x[1] === 'mid') && g1.k === 4 && g1.lvl === 'mid',
         `repainted at 'mid' only, never a 'lo' frame (${JSON.stringify(lvs)}), k ${g1.k}`);
      ok(Object.keys(NATIONS).every((n) => isBeen(px[n] && px[n].c) && px[n].dE <= 12),
         `the whole UK green at 'mid' (Wales, England, Scotland, Northern Ireland, lit: dE <= 12): ${JSON.stringify(px)}`);
      if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-globe-zoomed-uk-${W}-${dark ? 'dark' : 'light'}`));
    } else if (kase === 'drag') {
      // (B1 Task 7: vgDragStep: both axes live, 1/r radians a px up and down, 1/(r cos lat) sideways, north up; letting
      // go moves nothing)
      await load();
      const g00 = await evaluate(gst), x = g00.rect.cx, y = g00.rect.cy, r = await evaluate(rNow), deg = (px) => px / r * 180 / Math.PI;
      const side = (px, lat) => deg(px) / Math.max(0.2, Math.cos(lat * Math.PI / 180));   // px sideways at lat (the step's own start)
      if (!phone) {
        await mouse('mouseMoved', x + 60, y, 0); await mouse('mousePressed', x + 60, y);
        await sleep(60);
        const g0 = await evaluate(gst), rows = [];
        for (let k = 1; k <= 8; k++) { await mouse('mouseMoved', x + 60 - 15 * k, y - 5 * k); await sleep(30); const g = await evaluate(gst); rows.push([g.ctr.lon, g.ctr.lat, g.drag]); }
        await sleep(120);
        const mid = await evaluate(gst);
        await mouse('mouseReleased', x - 60, y - 40, 0);
        await sleep(400);
        const g1 = await evaluate(gst);
        const dLon = wrapLon(mid.ctr.lon - g0.ctr.lon), dLat = mid.ctr.lat - g0.ctr.lat;
        const wantLon = rows.reduce((a, v, i) => a + side(15, i ? rows[i - 1][1] : g0.ctr.lat), 0);
        ok(rows.every((v, i) => wrapLon(v[0] - (i ? rows[i - 1][0] : g0.ctr.lon)) > 0 && v[1] < (i ? rows[i - 1][1] : g0.ctr.lat) && v[2])
           && Math.abs(dLon - wantLon) < 0.01 && Math.abs(dLat + deg(40)) < 0.01,
           `a mouse drag left and up turns it east and tilts it as it moves (lon +${dLon.toFixed(3)}° = 8 x 15/(r cos lat) = ${wantLon.toFixed(3)}, lat ${dLat.toFixed(3)}° = -40/r; lat ${rows.map((v) => v[1].toFixed(1)).join(' ')})`);
        ok(mid.drag && !g1.drag && g1.ctr.lat === mid.ctr.lat && g1.ctr.lon === mid.ctr.lon, `letting go moves nothing (${JSON.stringify(mid.ctr)} -> ${JSON.stringify(g1.ctr)})`);
        ok(g1.rest && sizeOK(mid) && g1.spin === false && !g1.raf && !g1.transform, `sharp after (canvas ${g1.cv} = round(box ${g1.box} x ${g1.dpr})); the spin stopped`);
        ok(g1.y === g0.y && g1.visited === g0.visited && g1.wishlist === g0.wishlist, 'the page did not scroll; nothing marked');
        // straight sideways: it turns, the tilt never moves
        const s0 = await evaluate(gst), sl = [];
        await mouse('mouseMoved', x - 80, y + 20, 0); await mouse('mousePressed', x - 80, y + 20);
        for (let k = 1; k <= 10; k++) { await mouse('mouseMoved', x - 80 + 16 * k, y + 20); await sleep(20); sl.push((await evaluate(gst)).ctr.lat); }
        await mouse('mouseReleased', x + 80, y + 20, 0); await sleep(300);
        const s1 = await evaluate(gst);
        ok(sl.every((v) => v === s0.ctr.lat) && s1.ctr.lat === s0.ctr.lat && Math.abs(wrapLon(s1.ctr.lon - s0.ctr.lon) + side(160, s0.ctr.lat)) < 0.01,
           `a straight sideways drag right turns it ${wrapLon(s1.ctr.lon - s0.ctr.lon).toFixed(2)}° (-160/(r cos lat)) and never tilts it (lat ${s0.ctr.lat} -> ${[...new Set(sl)].join(' ')})`);
      } else {
        // a sideways touch drag (Q1: its first 8 px are sideways, so the globe's): it turns by 120/(r cos lat), never tilts
        await touch('touchStart', [[x + 60, y]]);
        await sleep(60);
        const g0 = await evaluate(gst);
        for (let k = 1; k <= 10; k++) { await touch('touchMove', [[x + 60 - 12 * k, y]]); await sleep(16); }
        await touch('touchEnd', []);
        await sleep(500);
        const g1 = await evaluate(gst), turned = wrapLon(g1.ctr.lon - g0.ctr.lon);
        ok(Math.abs(turned - side(120, g0.ctr.lat)) < 0.01 && g1.ctr.lat === g0.ctr.lat && !g1.drag && g1.spin === false && g1.rest,
           `a sideways touch drag turns it ${turned.toFixed(3)}° (120/(r cos lat)), never tilts it (${g0.ctr.lat} -> ${g1.ctr.lat}), sharp after (${g1.cv}), spin stopped`);
        ok(Math.abs(g1.y - g0.y) <= 1 && g1.visited === g0.visited, `the page stays (${g0.y} -> ${g1.y}); nothing marked`);
        // sideways first, then up: once the drag is the globe's, its up/down tilts it as it goes (south comes up)
        await touch('touchStart', [[x + 40, y]]);
        for (let k = 1; k <= 6; k++) { await touch('touchMove', [[x + 40 - 10 * k, y]]); await sleep(16); }
        const lats = [];
        for (let k = 1; k <= 6; k++) { await touch('touchMove', [[x - 20, y - 12 * k]]); await sleep(40); lats.push((await evaluate(gst)).ctr.lat); }
        const mid = await evaluate(gst);
        await touch('touchEnd', []);
        await sleep(500);
        const g2 = await evaluate(gst);
        ok(lats.every((v, i) => !i || v < lats[i - 1]) && Math.abs(mid.ctr.lat - g1.ctr.lat + deg(72)) < 0.01 && Math.abs(wrapLon(mid.ctr.lon - g1.ctr.lon) - side(60, g1.ctr.lat)) < 0.01
           && g2.ctr.lat === mid.ctr.lat && Math.abs(g2.y - g1.y) <= 1 && !g2.drag,
           `a sideways-then-up touch drag tilts it live (lat ${lats.map((v) => v.toFixed(2)).join(' ')}: -72/r, lon +60/(r cos lat)), nothing on release; the page stays (${g1.y} -> ${g2.y})`);
      }
    } else if (kase === 'drag_live_tilt') {
      // (B1 Task 7) held, moved up and down: every frame is drawn at the latitude reached, while the pointer is down
      await load();
      await evaluate(`(function(){ window.__pl = []; const p0 = wlgPaint; window.wlgPaint = function (m) { p0(m); window.__pl.push([m, +_wlg.ctr.lat.toFixed(4), !!_wlg.drag]); }; return 1; })()`);
      const g0 = await evaluate(gst), x = g0.rect.cx, y = g0.rect.cy, r = await evaluate(rNow), deg = (px) => px / r * 180 / Math.PI;
      if (phone) { await touch('touchStart', [[x + 30, y]]); for (let k = 1; k <= 3; k++) { await touch('touchMove', [[x + 30 - 10 * k, y]]); await sleep(20); } }
      else { await mouse('mouseMoved', x, y, 0); await mouse('mousePressed', x, y); }
      await sleep(80);
      const st = [], hs = [];
      const at = (dy) => (phone ? touch('touchMove', [[x, y + dy]]) : mouse('mouseMoved', x, y + dy));
      for (const dy of [-15, -30, -45, -60, -40, -20]) { await at(dy); await sleep(60); st.push(await evaluate(gst)); hs.push(await evaluate(hash)); }
      const log = await evaluate(`window.__pl.slice()`);
      if (phone) await touch('touchEnd', []); else await mouse('mouseReleased', x, y - 20, 0);
      await sleep(400);
      const g1 = await evaluate(gst), log2 = await evaluate(`window.__pl.slice()`);
      const lats = st.map((g) => g.ctr.lat);
      ok(st.every((g) => g.drag) && lats[1] < lats[0] && lats[2] < lats[1] && lats[3] < lats[2] && lats[4] > lats[3] && lats[5] > lats[4]
         && Math.abs(lats[3] - lats[0] + deg(45)) < 0.01 && Math.abs(lats[5] - lats[3] - deg(40)) < 0.01,
         `held: up 60 px then back down 40 tilts it live each way (lat ${lats.map((v) => v.toFixed(2)).join(' ')}; 15 px = ${deg(15).toFixed(2)}°)`);
      const moving = log.filter((e) => e[0] && e[2]), drawn = st.map((g) => moving.some((e) => Math.abs(e[1] - g.ctr.lat) < 0.002));
      ok(drawn.every(Boolean) && new Set(hs).size === hs.length,
         `each latitude reached was drawn while held (moving frames ${moving.length}, every step drawn: ${drawn.every(Boolean)}), the picture changing every step (${new Set(hs).size}/${hs.length} distinct)`);
      const after = log2.slice(log.length);
      ok(!g1.drag && g1.ctr.lat === st[5].ctr.lat && after.length >= 1 && after.every((e) => !e[0]) && g1.rest && !g1.transform,
         `let go: nothing moves (${st[5].ctr.lat} -> ${g1.ctr.lat}), one sharp frame (${JSON.stringify(after)})`);
    } else if (kase === 'touch_scroll') {
      // (B1 Task 7, Doug's Q1) on a whole globe on the page: a swipe that starts up or down scrolls the page, the
      // globe stays; one that starts sideways turns it, then any way; in full screen a finger turns it any way
      if (!phone) await touchOn();
      await load();
      let g = await evaluate(gst);
      // a short sideways drag first: the spin stops, so the longitude only moves for a turn
      await swipe([[g.rect.cx + 30, g.rect.cy], [g.rect.cx + 20, g.rect.cy], [g.rect.cx + 10, g.rect.cy], [g.rect.cx, g.rect.cy]]);
      const g0 = await evaluate(gst);
      ok(g0.k === 1 && g0.touch === 'pan-y' && g0.spin === false && !g0.zoomcls, `k ${g0.k} on the page: the host's computed touch-action is ${g0.touch}; a sideways drag stopped the spin`);
      const vs = []; for (let k = 0; k <= 12; k++) vs.push([g0.rect.cx, g0.rect.cy + 60 - 10 * k]);
      await swipe(vs);
      const g1 = await evaluate(gst);
      ok(g1.y > g0.y + 20, `a vertical swipe starting on the globe scrolls the page (${g0.y} -> ${g1.y})`);
      ok(g1.ctr.lon === g0.ctr.lon && g1.ctr.lat === g0.ctr.lat && !g1.drag, `and turns nothing (${JSON.stringify(g0.ctr)} -> ${JSON.stringify(g1.ctr)})`);
      await mapInView();
      const h0 = await evaluate(gst), hp = [];
      for (let k = 0; k <= 4; k++) hp.push([h0.rect.cx + 40 - 10 * k, h0.rect.cy]);
      for (let k = 1; k <= 6; k++) hp.push([h0.rect.cx, h0.rect.cy - 12 * k]);
      await swipe(hp);
      const h1 = await evaluate(gst);
      ok(wrapLon(h1.ctr.lon - h0.ctr.lon) > 1 && h1.ctr.lat < h0.ctr.lat - 1 && Math.abs(h1.y - h0.y) <= 1 && !h1.drag,
         `a swipe that starts sideways turns it, then its up tilts it (lon ${h0.ctr.lon} -> ${h1.ctr.lon}, lat ${h0.ctr.lat} -> ${h1.ctr.lat}); the page stays (${h0.y} -> ${h1.y})`);
      // the hook (browser review B1-1 pass 2): 9 px sideways, then hard up before the browser's 15 px slop
      await mapInView();
      const k0 = await evaluate(gst), kp = [[k0.rect.cx, k0.rect.cy]];
      for (const [dx, dy] of [[3, 0], [6, 1], [9, 2], [11, 12], [12, 24], [13, 40], [14, 60], [15, 80]]) kp.push([k0.rect.cx + dx, k0.rect.cy - dy]);
      await swipe(kp);
      const k1 = await evaluate(gst);
      ok(Math.abs(k1.y - k0.y) <= 1 && wrapLon(k1.ctr.lon - k0.ctr.lon) < -0.5 && k1.ctr.lat < k0.ctr.lat - 1 && !k1.drag,
         `a swipe whose first 9 px go sideways and then turn hard up stays the globe's: it turns (lon ${k0.ctr.lon} -> ${k1.ctr.lon}) and tilts (lat ${k0.ctr.lat} -> ${k1.ctr.lat}); the page never scrolls (${k0.y} -> ${k1.y})`);
      // full screen: the globe's, any way
      await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
      await sleep(700);
      const f0 = await evaluate(gst);
      const fv = []; for (let k = 0; k <= 8; k++) fv.push([f0.rect.cx, f0.rect.cy + 40 - 10 * k]);
      await swipe(fv);
      const f1 = await evaluate(gst);
      ok(f0.fs && f0.touch === 'none' && f1.ctr.lat < f0.ctr.lat - 1 && f1.ctr.lon === f0.ctr.lon && !f1.drag && sizeOK(f1),
         `in full screen (touch-action ${f0.touch}) a vertical swipe tilts it (lat ${f0.ctr.lat} -> ${f1.ctr.lat}), sharp after`);
      await evaluate(`(function(){ const c = document.querySelector('.mapfs-close'); if (c) c.click(); return 1; })()`);
      await sleep(400);
    } else if (kase === 'touch_zoomed_turn') {
      // (B1 Task 7) zoomed in (k 2): touch-action none, so a vertical swipe turns the globe and the page stays
      if (!phone) await touchOn();
      await load();
      await evaluate(`(function(){ const b = _wlg.box; wlgZoomBy(2, b.clientWidth / 2, b.clientHeight / 2, true); return 1; })()`);
      await sleep(900);
      const g0 = await evaluate(gst), r = await evaluate(rNow), deg = (px) => px / r * 180 / Math.PI;
      ok(g0.k === 2 && g0.zoomcls && g0.touch === 'none' && g0.spin === false, `k ${g0.k}: .wlgzoom on, the host's touch-action ${g0.touch}`);
      const vs = []; for (let k = 0; k <= 8; k++) vs.push([g0.rect.cx, g0.rect.cy + 40 - 10 * k]);
      await swipe(vs);
      const g1 = await evaluate(gst);
      ok(Math.abs(g1.ctr.lat - g0.ctr.lat + deg(80)) < 0.01 && g1.ctr.lon === g0.ctr.lon && g1.y === g0.y && !g1.drag && g1.rest,
         `a vertical swipe turns it (lat ${g0.ctr.lat} -> ${g1.ctr.lat}: -80/r), the page stays (${g0.y} -> ${g1.y}), sharp after (${g1.cv})`);
    } else if (kase === 'pinch') {
      // (B1 Task 7) two fingers pinch the globe about their midpoint, never the page: pointer events dispatched in the
      // page, then a CDP touch pinch (Input.dispatchTouchEvent, two points)
      if (!phone) await touchOn();
      await load();
      const g0 = await evaluate(gst), p0 = await evaluate(page);
      // raw pointer events at the map canvas: ids 101/102, one finger moving at a time, 100 -> 200 px apart
      const raw = await evaluate(`(function(){ const cv = _wlg.cv, b = cv.getBoundingClientRect(), cx = b.left + b.width / 2, cy = b.top + b.height / 2;
        const fire = (type, id, x) => cv.dispatchEvent(new PointerEvent(type, { pointerId: id, pointerType: 'touch', isPrimary: id === 101, bubbles: true, cancelable: true, composed: true,
          clientX: x, clientY: cy, button: type === 'pointermove' ? -1 : 0, buttons: type === 'pointerup' ? 0 : 1 }));
        const v0 = wlgView(_wlg.box.clientWidth, _wlg.box.clientHeight), bb = _wlg.box.getBoundingClientRect(), g = globeInverse(cx - bb.left, cy - bb.top, v0);
        fire('pointerdown', 101, cx - 50); fire('pointerdown', 102, cx + 50); const pinching = !!(_wlg.drag && _wlg.drag.pinch);
        for (let i = 1; i <= 10; i++) { fire('pointermove', 101, cx - 50 - 5 * i); fire('pointermove', 102, cx + 50 + 5 * i); }
        fire('pointerup', 101, cx - 100); fire('pointerup', 102, cx + 100);
        const q = globeProject(g[0], g[1], wlgView(_wlg.box.clientWidth, _wlg.box.clientHeight));
        return { pinching, k: +_wlg.k.toFixed(4), drift: +Math.hypot(q[0] - (cx - bb.left), q[1] - (cy - bb.top)).toFixed(3), spin: _wlg.spin, left: _wlg.ptrs.size, drag: !!_wlg.drag }; })()`);
      await sleep(500);
      const g1 = await evaluate(gst), p1 = await evaluate(page);
      ok(raw.pinching && Math.abs(raw.k - 2) < 0.02 && raw.drift <= 1 && raw.spin === false && raw.left === 0 && !raw.drag,
         `pointer events, two fingers 100 -> 200 px apart: k ${raw.k}, the place under their midpoint within ${raw.drift} px, the spin stopped, nothing left pressed`);
      ok(p1.vv === 1 && p1.y === p0.y && !g1.transform && g1.rest && g1.zoomcls, `the page not zoomed or scrolled (scale ${p1.vv}, y ${p0.y} -> ${p1.y}); sharp after, touch class on`);
      // back to k 1, then a CDP touch pinch: 100 -> 180 px apart, both fingers moving each step
      await evaluate(`(function(){ wlgSnap(); _wlg.k = 1; wlgPaint(false); wlgTouchMode(); return 1; })()`);
      await sleep(300);
      const c0 = await evaluate(gst), cx = c0.rect.cx, cy = c0.rect.cy;
      await touch('touchStart', [[cx - 50, cy], [cx + 50, cy]]);
      for (let i = 1; i <= 10; i++) { await touch('touchMove', [[cx - 50 - 4 * i, cy], [cx + 50 + 4 * i, cy]]); await sleep(20); }
      const mid = await evaluate(gst);
      await touch('touchEnd', []);
      await sleep(600);
      const c1 = await evaluate(gst), p2 = await evaluate(page);
      ok(mid.drag && Math.abs(c1.k - 1.8) < 0.03 && p2.vv === 1 && Math.abs(p2.y - p1.y) <= 1,
         `a CDP touch pinch 100 -> 180 px: k ${c1.k.toFixed(3)} (1.8), the page's scale ${p2.vv}, no scroll (${p1.y} -> ${p2.y})`);
      ok(!c1.drag && !c1.transform && c1.rest && sizeOK(c1) && c1.lvl, `ended clean: no transform, sharp (${c1.cv}, level ${c1.lvl})`);
    } else if (kase === 'resize_mid_gesture') {
      // (B1 Task 7, review focus 2) a rotation, ⛶ in and ⛶ out during a tween and during a pinch: the tween lands on its
      // target, no transform left, the canvas round(box x min(dpr, 3))
      const H0 = phone ? 844 : 800;
      await setSize(W, H0, phone);
      if (!phone) await touchOn();
      await load();
      // (zoomed in, the disc is bigger than the box: its opaque extent is the disc clipped to the box, min(2r, w) x min(2r, h))
      const check = async (label, extra) => {
        await sleep(600);
        const g = await evaluate(gst), d = await evaluate(disc);
        const want = await evaluate(`(function(){ const b = _wlg.box, v = wlgView(b.clientWidth, b.clientHeight), s = _wlg.cv.width / b.clientWidth;
          return [Math.round(Math.min(2 * v.r, b.clientWidth) * s), Math.round(Math.min(2 * v.r, b.clientHeight) * s)]; })()`);
        ok(sizeOK(g) && !g.moving && !g.transform && !g.tw && Math.abs(d.w - want[0]) <= 3 && Math.abs(d.h - want[1]) <= 3 && g.boxIn && (!extra || extra(g)),
           `${label}: k ${g.k.toFixed(3)}, canvas ${g.cv} = round(box ${g.box} x ${g.dpr}), no transform, no tween, the disc ${d.w}x${d.h} (the disc in the box: ${want.join('x')})`);
        return g;
      };
      const plusAt = async () => { const b = await evaluate(`(function(){ const b = document.querySelector('#visitedMap .mapzoom [data-z="in"]').getBoundingClientRect(); return [Math.round(b.left + b.width / 2), Math.round(b.top + b.height / 2)]; })()`); await tap(b[0], b[1]); await sleep(90); };
      const fsBtn = (sel) => evaluate(`(function(){ const b = document.querySelector('${sel}'); if (b) b.click(); return !!b; })()`);
      if (process.env.WG_PART === 'pinch') {
        const pinch = async (label, mid) => {
          const g = await evaluate(gst), cx = g.rect.cx, cy = g.rect.cy, k0 = g.k;
          await touch('touchStart', [[cx - 40, cy], [cx + 40, cy]]);
          for (let i = 1; i <= 3; i++) { await touch('touchMove', [[cx - 40 - 6 * i, cy], [cx + 40 + 6 * i, cy]]); await sleep(20); }
          const during = await evaluate(gst);
          await mid();
          await sleep(300);
          const after = await evaluate(gst);
          ok(during.drag && !after.transform && sizeOK(after), `${label} mid pinch: the transform gone (${JSON.stringify(after.transform)}), canvas ${after.cv} for box ${after.box}, the pinch held (${after.drag})`);
          const c = (await evaluate(gst)).rect;
          for (let i = 1; i <= 3; i++) { await touch('touchMove', [[c.cx - 58 - 6 * i, c.cy], [c.cx + 58 + 6 * i, c.cy]]); await sleep(20); }
          await touch('touchEnd', []);
          return check(`${label}: the pinch ended`, (q) => !q.drag && q.k > k0);
        };
        await pinch(`rotated ${W}x${H0} -> ${H0}x${W}`, () => setSize(H0, W, phone));
        await pinch(`turned back`, () => setSize(W, H0, phone));
        await pinch('⛶ opened', () => fsBtn('#visitedMap .mapzoom [data-z="fs"]'));
        await pinch('⛶ closed', () => fsBtn('.mapfs-close'));
      } else {
        await plusAt();
        ok((await evaluate(gst)).tw, 'a ＋ tween running');
        await setSize(H0, W, phone);
        await check(`rotated ${W}x${H0} -> ${H0}x${W} mid tween`, (g) => Math.abs(g.k - 1.6) < 1e-9);
        await setSize(W, H0, phone);
        await check('turned back');
        await plusAt();
        await fsBtn('#visitedMap .mapzoom [data-z="fs"]');
        await check('⛶ opened mid tween', (g) => g.fs && Math.abs(g.k - 2.56) < 1e-9);
        await plusAt();
        await fsBtn('.mapfs-close');
        await check('⛶ closed mid tween', (g) => !g.fs && Math.abs(g.k - 4.096) < 1e-9);
      }
    } else if (kase === 'spin') {
      await load();
      // the spin's frames: moving paints while nothing is pressed and no tween runs
      await evaluate(`(function(){ window.__sp = 0; const p0 = wlgPaint; window.wlgPaint = function (m) { if (m && !_wlg.drag && !_wlg.tw) window.__sp++; return p0(m); }; return 1; })()`);
      const sp = () => evaluate('window.__sp');
      if (rm) {
        await sleep(2500);
        const g = await evaluate(gst);
        ok(g.frames === 0 && !g.raf && g.drawn === 'globe' && g.rest && !g.moving && (await sp()) === 0, `reduced motion: drawn (sharp, ${g.cv}), and no spin frame ever (${g.frames})`);
      } else {
        await sleep(600);
        const a = await evaluate(gst), na = await sp();
        await sleep(5000);
        const b = await evaluate(gst), nb = await sp();
        const d = wrapLon(b.ctr.lon - a.ctr.lon), fps = (nb - na) / 5;
        ok(d < -21 && d > -39, `it spins westward ${d.toFixed(1)}° in 5 s (6°/s ±30%: -21..-39)`);
        ok(fps <= 31 && fps >= 12, `smoothly, at most 30 frames a second: ${fps.toFixed(1)} painted a second (rAF ${((b.frames - a.frames) / 5).toFixed(1)})`);
        ok(b.raf && b.moving && sizeOK(b) && b.k === 1, `spinning (moving frames, level ${b.lvl}), canvas ${b.cv} for box ${b.box} at ${b.dpr}x`);
        // a hidden page: no spin frames; shown again, it resumes
        const hide = (on) => evaluate(`(function(){ Object.defineProperty(document, 'hidden', { configurable: true, get: () => ${on} });
          document.dispatchEvent(new Event('visibilitychange')); return document.hidden; })()`);
        await hide(true);
        const h0 = await evaluate(gst), s0 = await sp();
        await sleep(1500);
        const h1 = await evaluate(gst), s1 = await sp();
        ok(h1.frames === h0.frames && !h1.raf && h1.ctr.lon === h0.ctr.lon && s1 === s0, `hidden: no spin frames (${h0.frames} -> ${h1.frames})`);
        await hide(false);
        await sleep(800);
        const h2 = await evaluate(gst);
        ok(h2.frames > h1.frames + 10 && h2.ctr.lon !== h1.ctr.lon && (await sp()) > s1 + 5, `shown again: it resumes (${h1.frames} -> ${h2.frames} frames)`);
        // one drag stops it for good, sharp
        const x = h2.rect.cx, y = h2.rect.cy;
        if (phone) await swipe([[x + 30, y], [x + 20, y], [x + 10, y], [x, y], [x - 10, y]]);
        else { await mouse('mouseMoved', x, y, 0); await mouse('mousePressed', x, y); for (let k = 1; k <= 5; k++) { await mouse('mouseMoved', x - 10 * k, y); await sleep(20); } await mouse('mouseReleased', x - 50, y, 0); await sleep(300); }
        const s2 = await evaluate(gst), n2 = await sp();
        await sleep(5000);
        const s3 = await evaluate(gst), n3 = await sp();
        ok(s2.spin === false && s3.ctr.lon === s2.ctr.lon && s3.frames === s2.frames && n3 === n2 && s3.rest && !s3.moving,
           `after one drag: no spin for 5 s (${s2.ctr.lon} -> ${s3.ctr.lon}, frames ${s2.frames} -> ${s3.frames}), sharp (${s3.cv})`);
      }
    } else if (kase === 'home') {
      await load();
      // a continent chip first: the flat map's own ⌂ would have something to reset, and (B1) the globe flies to Europe
      await evaluate(`(function(){ const c = document.querySelector('#visitedStats .contchip[data-cont="EU"]') || document.querySelector('#visitedStats .contchip:not(.clear)'); if (c) c.click(); return 1; })()`);
      await sleep(900);
      await mapInView();
      const g0 = await evaluate(gst);
      const x = g0.rect.cx, y = g0.rect.cy;
      // to the right: the same way the spin turned it, so it ends well away from the start
      if (phone) { const pts = []; for (let k = 0; k <= 8; k++) pts.push([x - 40 + 12 * k, y]); await tchSwipe(pts); }
      else { await mouse('mouseMoved', x, y, 0); await mouse('mousePressed', x, y); for (let k = 1; k <= 8; k++) { await mouse('mouseMoved', x + 12 * k, y + 4 * k); await sleep(20); } await mouse('mouseReleased', x + 96, y + 32, 0); }
      await sleep(400);
      const g1 = await evaluate(gst);
      const want = await evaluate(`(function(){ const c = wlgStartView(); return { lon: +c.lon.toFixed(3), lat: +c.lat.toFixed(3), k: c.k }; })()`);
      ok(Math.abs(wrapLon(g1.ctr.lon - want.lon)) > 5 && g1.k > 1, `zoomed by the chip (k ${g1.k.toFixed(2)}) and turned away from the start (${g1.ctr.lon} vs ${want.lon})`);
      const hb = await evaluate(`(function(){ const b = document.querySelector('#visitedMap .mapzoom [data-z="reset"]').getBoundingClientRect(); return [Math.round(b.left + b.width / 2), Math.round(b.top + b.height / 2)]; })()`);
      await tap(hb[0], hb[1]);
      await sleep(150);
      const mid = await evaluate(gst);
      await sleep(700);
      const g2 = await evaluate(gst);
      ok(mid.tw && mid.k < g1.k && mid.k > 1, `⌂ flies back, not a jump (k ${mid.k.toFixed(2)} on the way, a tween running: ${mid.tw})`);
      ok(g2.k === 1 && g2.ctr.lon === want.lon && g2.ctr.lat === want.lat && !g2.moving && !g2.tw && !g2.transform && !g2.zoomcls && sizeOK(g2),
         `⌂: the start view, k ${g2.k} at the Been countries' middle (${JSON.stringify(g2.ctr)} = ${JSON.stringify(want)}), sharp, touch class off`);
      ok(g1.zoomed && g2.zoom === g1.zoom && g2.zoomed && g2.spin === false && !g2.raf, `the flat map's zoom (a continent's) untouched (${g2.zoom}); the spin stays stopped`);
    } else if (kase === 'fs') {
      await load();
      const g0 = await evaluate(gst);
      await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
      await sleep(800);
      const g1 = await evaluate(gst), d1 = await evaluate(disc);
      ok(g1.fs && g1.cv[0] * g1.cv[1] > g0.cv[0] * g0.cv[1] && sizeOK(g1) && Math.abs(d1.w - d1.h) <= 2 && g1.boxIn && g1.uiIn,
         `⛶: a bigger globe (${g0.cv} -> ${g1.cv}, box ${g1.box}), the disc round (${d1.w}x${d1.h}), box and switch in the map`);
      // B1: the canvas round(box x min(dpr, 3)) at rest, round(box x 1.25) while the spin runs over 2 MP (sizeOK); G10: the
      // surface's canvases (map, halo, limb/gloss/rim, the shared shade) within 3 x box x dpr^2
      ok(g1.mem !== null && g1.mem <= 3 && g1.canvases === 4, `full screen: ${g1.canvases} canvases, canvasPx ${g1.mem} x box x dpr^2 (<= 3), level ${g1.lvl}, ${g1.moving ? 'moving' : 'at rest'}`);
      if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-globe-fs-${W}-${dark ? 'dark' : 'light'}`));
      await evaluate(`(function(){ document.querySelector('.mapfs-close').click(); return 1; })()`);
      await sleep(600);
      const g2 = await evaluate(gst);
      ok(!g2.fs && g2.cv[0] === g0.cv[0] && g2.cv[1] === g0.cv[1] && sizeOK(g2), `✕: back to the box (${g2.cv})`);
      await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
      await sleep(700);
      await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
      await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
      await sleep(600);
      const g3 = await evaluate(gst);
      ok(!g3.fs && g3.cv[0] === g0.cv[0] && sizeOK(g3), `Esc: back to the box too (${g3.cv})`);
    } else if (kase === 'isolation') {
      await load();
      const g0 = await evaluate(gst);
      await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: g0.rect.cx, y: g0.rect.cy, deltaX: 0, deltaY: 300 });
      await sleep(500);
      const g1 = await evaluate(gst), hint = await evaluate(`!!document.querySelector('#visitedMap .maphint.show')`);
      ok(hint && g1.y > g0.y && g1.k === 1 && g1.zoom === g0.zoom,
         `a plain wheel over the globe scrolls the page (${g0.y} -> ${g1.y}) and shows the "⌘ + scroll to zoom" hint (${hint}); the globe stays at k ${g1.k}, the flat map unzoomed`);
      await evaluate(`(function(){ const c = document.querySelector('#visitedStats .contchip[data-cont="EU"]') || document.querySelector('#visitedStats .contchip:not(.clear)'); if (c) c.click(); return 1; })()`);
      await sleep(900);
      await mapInView();
      const g2 = await evaluate(gst);
      await drag(g2.rect.cx, g2.rect.cy, -80);
      const g3 = await evaluate(gst);
      ok(g2.zoomed && g3.zoom === g2.zoom && Math.abs(wrapLon(g3.ctr.lon - g2.ctr.lon)) > 5,
         `after a continent chip, a ${phone ? 'touch' : 'mouse'} drag on the globe turns it (${g2.ctr.lon} -> ${g3.ctr.lon}) and leaves the flat map's zoom (${g3.zoom === g2.zoom})`);
      ok(g3.visited === g0.visited && g3.wishlist === g0.wishlist, `the drag marks nothing (B1-1c: a tap or click marks, see tap_mark)`);
    } else if (TAP.includes(kase)) {
      // ---- tap to mark (B1-1c) ----
      // WG_DPR: the screen's density (3: Doug's 390@3 shots; 2: the 1280@2 hover shot)
      if (process.env.WG_DPR) await send('Emulation.setDeviceMetricsOverride', { width: W, height: phone ? 844 : 900, deviceScaleFactor: +process.env.WG_DPR, mobile: phone });
      await load();
      const th = dark ? 'dark' : 'light', SHOT = process.env.WG_SHOT === '1';
      // the spin off, turned to (lon, lat) at k, painted at rest (k > 1: 'mid' waited for where the box reaches D 10)
      const toView = async (lon, lat, k = 1) => {
        await evaluate(`(function(){ _wlg.spin = false; wlgSpinGo(); _wlg.k = ${k}; _wlg.ctr = { lon: ${lon}, lat: ${lat} }; ${k > 1 ? 'wlgWantMid();' : ''} wlgPaint(false); wlgTouchMode(); return 1; })()`);
        if (k > 1) for (let i = 0; i < 40 && (await evaluate(`_wlg.lvl`)) !== 'mid'; i++) await sleep(150);
        await sleep(150);
      };
      // a place's point on screen (client px) on the view drawn now, or null on the far side
      const at = (ll) => evaluate(`(function(){ const b = _wlg.box, r = b.getBoundingClientRect(), q = globeProject(${ll[0]}, ${ll[1]}, wlgView(b.clientWidth, b.clientHeight));
        return q[2] ? [+(r.left + q[0]).toFixed(1), +(r.top + q[1]).toFixed(1)] : null; })()`);
      // every toggleMapMark call, logged (one tap: exactly one)
      await evaluate(`(function(){ window.__tm = []; const t0 = toggleMapMark; window.toggleMapMark = function (iso) { window.__tm.push(iso); return t0.apply(this, arguments); }; return 1; })()`);
      // (review pass 1) the map canvas's partial clears in device px since its last whole clear: a tap's repaint rects
      await evaluate(`(function(){ window.__clr = []; const c0 = CanvasRenderingContext2D.prototype.clearRect;
        CanvasRenderingContext2D.prototype.clearRect = function (x, y, w, h) { if (this.canvas === _wlg.cv) { const t = this.getTransform();
          if (t.a === 1 && t.d === 1 && !t.e && !t.f) { if (x <= 0 && y <= 0 && x + w >= this.canvas.width && y + h >= this.canvas.height) window.__clr = []; else window.__clr.push([x, y, x + w, y + h]); } }
          return c0.apply(this, arguments); }; return 1; })()`);
      const tm = async () => { const v = await evaluate(`window.__tm.splice(0)`); return Array.isArray(v) ? v : ['?']; };
      // the map canvas's own pixel (RGBA) at a place, each animation frame for 40 frames from now
      const sample = (ll) => evaluate(`(function(){ window.__fr = []; const b = _wlg.box; let n = 0;
        const f = () => { const cv = _wlg.cv, q = globeProject(${ll[0]}, ${ll[1]}, wlgView(b.clientWidth, b.clientHeight)), s = cv.width / b.clientWidth;
          const d = cv.getContext('2d').getImageData(Math.round(q[0] * s), Math.round(q[1] * s), 1, 1).data;
          window.__fr.push([d[0], d[1], d[2], d[3]]); if (++n < 40) requestAnimationFrame(f); };
        requestAnimationFrame(f); return 1; })()`);
      // the frames: opaque land each one, the old colour then the new, never anything else and never back
      const frames = async () => { const fr = await evaluate(`window.__fr.slice()`) || [], near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) <= 2);
        const a = fr[0], z = fr[fr.length - 1]; let back = false, seenNew = false;
        for (const p of fr) { if (near(p, z)) seenNew = true; else if (seenNew) back = true; }
        return { n: fr.length, opaque: fr.every((p) => p[3] >= 250), two: fr.every((p) => near(p, a) || near(p, z)), back, from: a, to: z }; };
      const mapTop = `(function(){ return +document.getElementById('visitedMap').getBoundingClientRect().top.toFixed(1); })()`;
      const FR = [2.5, 46.5], ES = [-3.7, 40.2], IT = [12.5, 42.8], WALES = [-3.75, 52.3], SEA = [-30, 40];
      // (review pass 1) the map canvas as a tap left it against a full repaint of the same frame (wlgPaint(false)):
      // the pixels that differ (any channel), by how much at most, and where: outside the tap's repaint rects (a
      // change it missed), on their 2 px rim, or inside; and the rects (__clr)
      const exactPx = async (iso) => evaluate(`(function(){ const cv = _wlg.cv, x = cv.getContext('2d'), w = cv.width, h = cv.height, a = x.getImageData(0, 0, w, h).data;
        const rs = window.__clr.slice(); wlgPaint(false); if (_wlg.cv !== cv || cv.width !== w || cv.height !== h) return { swapped: true };
        const b = x.getImageData(0, 0, w, h).data, o = { w, h, rects: rs.length, area: 0, n: 0, max: 0, out: 0, outFar: 0, rim: 0, inner: 0, maxInner: 0, flat: 0 };
        for (const r of rs) o.area += (r[2] - r[0]) * (r[3] - r[1]);
        // flat: the full repaint's pixel the same as its 8 neighbours (no edge there to antialias)
        const flatAt = (j) => { const X = j % w, Y = (j - X) / w; if (X < 1 || Y < 1 || X >= w - 1 || Y >= h - 1) return false;
          for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const k = 4 * (j + dy * w + dx); for (let c = 0; c < 4; c++) if (b[k + c] !== b[4 * j + c]) return false; } return true; };
        for (let i = 0; i < a.length; i += 4) { const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]), Math.abs(a[i + 3] - b[i + 3]));
          if (!d) continue; o.n++; o.max = Math.max(o.max, d); if (flatAt(i / 4)) o.flat++; const px = (i / 4) % w + 0.5, py = Math.floor(i / 4 / w) + 0.5;
          const r = rs.find((q) => px > q[0] && px < q[2] && py > q[1] && py < q[3]);
          if (!r) { o.out++; if (!rs.some((q) => px > q[0] - 3 && px < q[2] + 3 && py > q[1] - 3 && py < q[3] + 3)) o.outFar++; }
          else if (Math.min(px - r[0], r[2] - px, py - r[1], r[3] - py) < 2) o.rim++; else { o.inner++; o.maxInner = Math.max(o.maxInner, d); } }
        // the control: two full paints that differ only in the tapped place's mark, compared outside the rects (what
        // Skia's per-path antialiasing alone changes there)
        const m0 = _wlg.marks, m1 = new Map(m0); m1.delete(${JSON.stringify(iso || '')}); _wlg.marks = m1; wlgPaint(false);
        const c = x.getImageData(0, 0, w, h).data; _wlg.marks = m0; wlgPaint(false); o.ctl = { n: 0, max: 0, flat: 0 };
        for (let i = 0; i < c.length; i += 4) { const px = (i / 4) % w + 0.5, py = Math.floor(i / 4 / w) + 0.5;
          if (rs.some((q) => px > q[0] - 3 && px < q[2] + 3 && py > q[1] - 3 && py < q[3] + 3)) continue;
          const d = Math.max(Math.abs(c[i] - b[i]), Math.abs(c[i + 1] - b[i + 1]), Math.abs(c[i + 2] - b[i + 2]), Math.abs(c[i + 3] - b[i + 3]));
          if (d) { o.ctl.n++; o.ctl.max = Math.max(o.ctl.max, d); if (flatAt(i / 4)) o.ctl.flat++; } }
        return o; })()`);
      // what holds: every pixel that differs is on an antialiased edge (none where the full repaint is flat: no wrong
      // or missing colour), by 24 levels at most, and away from the rects only where two full paints that differ in
      // that mark differ too (Skia antialiases a path as a whole: the clipped repaint's smaller paths, and a colour's
      // path with one more country, shift an edge pixel by a few levels; jsc's tap_exact holds the geometry exactly)
      const exactOK = (e) => !!e && !e.swapped && e.rects >= 1 && e.flat === 0 && e.max <= 24 && !!e.ctl && e.outFar === e.ctl.n;

      if (kase === 'tap_mark') {
        await toView(8, 46);
        const g0 = await evaluate(gst), p = await at(FR), b0 = await pxAt(FR), t0 = await evaluate(mapTop);
        if (SHOT) console.log('  shot ' + await shot(`wg-tap-before-${W}-${th}`));
        await sample(FR);
        await press(p[0], p[1]);
        await sleep(300);
        const g1 = await evaluate(gst), n1 = await tm(), b1 = await pxAt(FR, [10, 125, 40]), f1 = await frames(), t1 = await evaluate(mapTop);
        if (SHOT) console.log('  shot ' + await shot(`wg-tap-after-${W}-${th}`));
        ok(n1.length === 1 && n1[0] === 'FR' && g1.visited === g0.visited.split(',').concat('FR').filter(Boolean).sort().join(',') && g1.wishlist === g0.wishlist,
           `a ${phone ? 'tap' : 'click'} on France marks it Been, through toggleMapMark once (${JSON.stringify(n1)}); Want untouched`);
        ok(!isBeen(b0 && b0.c) && isBeen(b1 && b1.c) && b1.dE <= 12, `France painted in the site green, lit (${JSON.stringify(b0)} -> ${JSON.stringify(b1)})`);
        ok(g1.ctr.lon === g0.ctr.lon && g1.ctr.lat === g0.ctr.lat && g1.k === g0.k && g1.lvl === g0.lvl && !g1.tw && !g1.transform && sizeOK(g1) && Math.abs(t1 - t0) <= 1,
           `the view stays put: centre ${JSON.stringify(g1.ctr)}, k ${g1.k}, level ${g1.lvl}, sharp (${g1.cv}); the box on screen at ${t0} -> ${t1}`);
        ok(f1.n >= 20 && f1.opaque && f1.two && !f1.back, `no blank or half-drawn frame: ${f1.n} frames at France, each opaque, ${JSON.stringify(f1.from)} then ${JSON.stringify(f1.to)}, never back`);
        const e1 = await exactPx('FR');
        ok(exactOK(e1), `the canvas the tap left (France repainted where it changed) is a full repaint's but for antialiasing: edges only, <= 24 levels (${JSON.stringify(e1)})`);
        // again: unmarked (two taps toggle twice, as on the flat map)
        await press(p[0], p[1]);
        const g2 = await evaluate(gst), n2 = await tm();
        ok(n2.length === 1 && g2.visited === g0.visited && g2.ctr.lon === g0.ctr.lon, `a second ${phone ? 'tap' : 'click'} unmarks it (${JSON.stringify(n2)})`);
        // ocean as drawn never marks; Wales marks the UK as the flat map's GB
        const q = await at(SEA);
        await press(q[0], q[1]);
        const g3 = await evaluate(gst), n3 = await tm();
        ok(n3.length === 0 && g3.visited === g0.visited && g3.wishlist === g0.wishlist, `the Atlantic marks nothing (${JSON.stringify(n3)})`);
        const w = await at(WALES);
        await press(w[0], w[1]);
        const g4 = await evaluate(gst), n4 = await tm(), uk = await pxAt([-1.5, 52.8], [10, 125, 40]);
        ok(n4.length === 1 && n4[0] === 'GB' && g4.visited.split(',').includes('GB') && isBeen(uk && uk.c), `Wales marks the UK as the flat map does (${JSON.stringify(n4)}; England green ${JSON.stringify(uk)})`);
        await press(w[0], w[1]);
        const g5 = await evaluate(gst);
        ok((await tm()).length === 1 && g5.visited === g0.visited, 'and unmarks it');
        // France marked again, then Map: the hidden flat map (left as drawn while Globe showed) drawn again as the marks stand
        await press(p[0], p[1]);
        const mb = await evaluate(`(function(){ const b = document.querySelector('#visitedMap .wlview [data-v="map"]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()`);
        await press(mb[0], mb[1]);
        const fl = await evaluate(`(function(){ const q = document.querySelector('#visitedMap > svg path[data-iso="FR"]'), d = document.querySelector('#visitedMap > svg path[data-iso="DE"]');
          return { view: wlView(), fr: q && q.getAttribute('fill'), de: d && d.getAttribute('fill'), been: VISITED_COLOR, focus: (wlgBtnOf(document.activeElement) || { dataset: {} }).dataset.v || null }; })()`);
        ok((await tm()).length === 1 && fl.view === 'map' && fl.fr === fl.been && fl.de === fl.been,
           `France marked on the globe, then Map: the flat map shows it Been (FR ${fl.fr}, DE ${fl.de}; focus on ${fl.focus})`);
      } else if (kase === 'tap_mark_fs') {
        await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
        await sleep(800);
        await toView(8, 46);
        const g0 = await evaluate(gst), p = await at(FR);
        await sample(FR);
        await press(p[0], p[1]);
        await sleep(300);
        const g1 = await evaluate(gst), n1 = await tm(), f1 = await frames();
        ok(g0.fs && g1.fs && n1.length === 1 && n1[0] === 'FR' && g1.visited.split(',').includes('FR'), `full screen (box ${g1.box}): a ${phone ? 'tap' : 'click'} marks France (${JSON.stringify(n1)}), still full screen`);
        ok(g1.ctr.lon === g0.ctr.lon && g1.ctr.lat === g0.ctr.lat && g1.k === 1 && g1.lvl === g0.lvl && sizeOK(g1) && f1.opaque && f1.two && !f1.back,
           `the view stays put (level ${g1.lvl}, canvas ${g1.cv}), every frame opaque, old colour then new (${f1.n} frames)`);
        const e1 = await exactPx('FR');
        ok(exactOK(e1), `full screen: the canvas the tap left is a full repaint's but for antialiasing: edges only, <= 24 levels (${JSON.stringify(e1)})`);
        await toView(ES[0], ES[1], 4);
        const g2 = await evaluate(gst), s = await at([-4.5, 41]);
        await press(s[0], s[1]);
        await sleep(300);
        const g3 = await evaluate(gst), n3 = await tm(), es = await pxAt([-4.5, 41], [10, 125, 40]);
        ok(g2.k === 4 && g2.lvl === 'mid' && n3.length === 1 && n3[0] === 'ES' && isBeen(es && es.c) && g3.k === 4 && g3.lvl === 'mid'
           && g3.ctr.lon === g2.ctr.lon && g3.ctr.lat === g2.ctr.lat && sizeOK(g3),
           `k 4 at 'mid': a ${phone ? 'tap' : 'click'} marks Spain (${JSON.stringify(n3)}), green ${JSON.stringify(es)}; k ${g3.k}, level ${g3.lvl}, centre unchanged`);
        const e3 = await exactPx('ES');
        ok(exactOK(e3), `k 4: the canvas the tap left is a full repaint's but for antialiasing: edges only, <= 24 levels (${JSON.stringify(e3)})`);
        await send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
        await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
        await sleep(600);
        const g4 = await evaluate(gst);
        ok(!g4.fs && ['FR', 'ES'].every((i) => g4.visited.split(',').includes(i)) && sizeOK(g4), `Esc: back on the page, France and Spain still Been (${g4.visited})`);
      } else if (kase === 'tap_mark_want') {
        await evaluate(`(function(){ document.querySelector('#visitedMode [data-vm="wishlist"]').click(); return 1; })()`);
        await sleep(300);
        await mapInView();
        await toView(8, 46);
        const g0 = await evaluate(gst), p = await at(IT), d = await at([10.4, 51.1]);
        await press(p[0], p[1]);
        const g1 = await evaluate(gst), n1 = await tm(), it = await pxAt(IT, [249, 115, 22]);
        ok(n1.length === 1 && n1[0] === 'IT' && g1.wishlist.split(',').includes('IT') && g1.visited === g0.visited && isWant(it && it.c) && it.dE <= 12,
           `★ Want to go on: a ${phone ? 'tap' : 'click'} adds Italy to Want only (${JSON.stringify(n1)}), in the warm colour ${JSON.stringify(it)}`);
        await press(d[0], d[1]);
        const g2 = await evaluate(gst), n2 = await tm();
        ok(n2.length === 1 && n2[0] === 'DE' && g2.wishlist.split(',').includes('DE') && g2.visited === g0.visited, `Germany (Been) added to Want, Been kept (${JSON.stringify(n2)})`);
        await press(p[0], p[1]); await press(d[0], d[1]);
        const g3 = await evaluate(gst);
        ok((await tm()).length === 2 && g3.wishlist === g0.wishlist && g3.visited === g0.visited && g3.ctr.lon === g0.ctr.lon && g3.k === g0.k,
           `and both taken off Want again; the view never moved`);
      } else if (kase === 'tap_no_gesture') {
        await toView(8, 46);
        const g0 = await evaluate(gst), p = await at(FR), y0 = g0.y;
        const none = async (what) => { const n = await tm(), g = await evaluate(gst);
          ok(n.length === 0 && g.visited === g0.visited && g.wishlist === g0.wishlist, `${what} marks nothing (${JSON.stringify(n)})`); return g; };
        await drag(p[0], p[1], -80);
        await none(`a ${phone ? 'touch' : 'mouse'} drag from France`);
        // a flick: 3 fast moves of 40 px, let go at once
        await toView(8, 46);
        if (phone) { await touch('touchStart', [p]); for (let k = 1; k <= 3; k++) await touch('touchMove', [[p[0] - 40 * k, p[1]]]); await touch('touchEnd', []); }
        else { await mouse('mouseMoved', p[0], p[1], 0); await mouse('mousePressed', p[0], p[1]); for (let k = 1; k <= 3; k++) await mouse('mouseMoved', p[0] - 40 * k, p[1]); await mouse('mouseReleased', p[0] - 120, p[1], 0); }
        await sleep(500);
        await none('a flick');
        // ＋ － ⌂ ⛶ ✕ and the switch
        await toView(8, 46);
        for (const z of ['in', 'out', 'reset']) { const b = await evaluate(`(function(){ const b = document.querySelector('#visitedMap .mapzoom [data-z="${z}"]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()`); await press(b[0], b[1]); }
        const sw = await evaluate(`(function(){ const b = document.querySelector('#visitedMap .wlview [data-v="globe"]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()`);
        await press(sw[0], sw[1]);
        const fsb = await evaluate(`(function(){ const b = document.querySelector('#visitedMap .mapzoom [data-z="fs"]').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()`);
        await press(fsb[0], fsb[1]); await sleep(500);
        const cl = await evaluate(`(function(){ const c = document.querySelector('.mapfs-close'); if (!c) return null; const b = c.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()`);
        if (cl) { await press(cl[0], cl[1]); await sleep(500); }
        await none(`＋, －, ⌂, the switch, ⛶ and ✕ (full screen ${cl ? 'opened and closed' : 'NOT OPENED'})`);
        await mapInView();
        // touch from here on (1280: a touch screen at a desktop width)
        if (!phone) await touchOn();
        await toView(8, 46);
        const q = await at(FR);
        // a vertical swipe at k 1 on the page: the page's scroll
        const yA = (await evaluate(gst)).y, vs = []; for (let k = 0; k <= 10; k++) vs.push([q[0], q[1] + 50 - 10 * k]);
        await swipe(vs);
        const gv = await none('a vertical swipe starting on France at k 1');
        ok(gv.y > yA + 20, `(it scrolled the page: ${yA} -> ${gv.y})`);
        await mapInView(); await toView(8, 46);
        const q2 = await at(FR), sd = [];
        for (let k = 0; k <= 4; k++) sd.push([q2[0] + 40 - 10 * k, q2[1]]);
        for (let k = 1; k <= 5; k++) sd.push([q2[0], q2[1] + 12 * k]);
        await swipe(sd);
        await none('a sideways-then-down swipe');
        // a pinch (100 -> 180 px), the fingers lifted one at a time (the last lift is no tap)
        await toView(8, 46);
        const q3 = await at(FR);
        await touch('touchStart', [[q3[0] - 50, q3[1]], [q3[0] + 50, q3[1]]]);
        for (let i = 1; i <= 8; i++) { await touch('touchMove', [[q3[0] - 50 - 5 * i, q3[1]], [q3[0] + 50 + 5 * i, q3[1]]]); await sleep(16); }
        await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: q3[0] + 90, y: q3[1], id: 1 }] });   // finger 0 lifts (CDP: a point left out is released)
        await sleep(120);
        await touch('touchEnd', []);
        await sleep(500);
        const gp = await none('a pinch, its fingers lifted one at a time');
        ok(gp.k > 1.3, `(it zoomed: k ${gp.k})`);
      } else if (kase === 'tap_tiny') {
        // Malta, Been: its dot (vgPaintTiny) taken off by a tap 5 px from its middle; unmarked, the same tap marks nothing
        await toView(14.4, 35.9);
        const g0 = await evaluate(gst), mt = await evaluate(`(function(){ const c = countryCentroids().MT; return c; })()`), c = await at(mt);
        const dot0 = await pxAt(mt);
        await press(c[0] + 5, c[1]);
        const g1 = await evaluate(gst), n1 = await tm(), dot1 = await pxAt(mt);
        ok(g0.visited.split(',').includes('MT') && isBeen(dot0 && dot0.c) && n1.length === 1 && n1[0] === 'MT' && !g1.visited.split(',').includes('MT') && !isBeen(dot1 && dot1.c),
           `a ${phone ? 'tap' : 'click'} 5 px off Malta's middle takes its Been dot off (${JSON.stringify(n1)}; ${JSON.stringify(dot0)} -> ${JSON.stringify(dot1)})`);
        await press(c[0] + 5, c[1]);
        const g2 = await evaluate(gst), n2 = await tm();
        ok(n2.length === 0 && g2.visited === g1.visited, `unmarked, no dot: the same ${phone ? 'tap' : 'click'} marks nothing (search-only, as on the flat map) (${JSON.stringify(n2)})`);
        await evaluate(`(function(){ toggleMapMark('MT'); renderVisited(); window.__tm.splice(0); return 1; })()`);
        await sleep(300);
        await press(c[0], c[1]);
        const n3 = await tm(), g3 = await evaluate(gst);
        ok(n3.length === 1 && n3[0] === 'MT' && !g3.visited.split(',').includes('MT'), `marked again: a ${phone ? 'tap' : 'click'} on the dot's middle toggles it once (${JSON.stringify(n3)})`);
        // (B1-2 Task 13b) Caribbean Netherlands, Been, at k 1 on 'lo' (world.geojson has no BQ shape): its dot at
        // countryCentroids' point, the flat map's; a tap on it takes it off; unmarked, the same tap marks nothing
        await evaluate(`(function(){ if (!visited.has('BQ')) toggleMapMark('BQ'); renderVisited(); window.__tm.splice(0); return 1; })()`);
        const bq = await evaluate(`(function(){ return countryCentroids().BQ; })()`);
        await toView(bq[0] + 6, bq[1] + 4);
        const bl = await evaluate(`(function(){ return [_wlg.lvl, vgLayerNow('lo').units.has('BQ'), visited.has('BQ')]; })()`), bp = await at(bq), bd0 = await pxAt('BQ');
        await sleep(900);
        await press(bp[0], bp[1]);
        const nb = await tm(), gb = await evaluate(gst), bd1 = await pxAt('BQ');
        ok(bl[0] === 'lo' && bl[1] === false && bl[2] === true && isBeen(bd0 && bd0.c) && nb.length === 1 && nb[0] === 'BQ' && !gb.visited.split(',').includes('BQ') && !isBeen(bd1 && bd1.c),
           `k 1 ('lo', no BQ shape: ${JSON.stringify(bl)}): a Been Caribbean Netherlands has its dot at the flat map's point, and a ${phone ? 'tap' : 'click'} on it takes it off (${JSON.stringify(nb)}; ${JSON.stringify(bd0)} -> ${JSON.stringify(bd1)})`);
        await press(bp[0], bp[1]);
        const nb2 = await tm(), gb2 = await evaluate(gst);
        ok(nb2.length === 0 && gb2.visited === gb.visited, `unmarked, no BQ dot: the same ${phone ? 'tap' : 'click'} marks nothing (${JSON.stringify(nb2)})`);
      } else if (kase === 'hover_title') {
        await toView(8, 46);
        const p = await at(FR), s = await at(SEA);
        const look = `(function(){ const b = _wlg.box; return { title: b.getAttribute('title'), hot: b.classList.contains('wlghot'), cursor: getComputedStyle(b).cursor,
          want: wlMapLook(worldGeo.features.find((f) => f.properties.iso === 'FR')).title }; })()`;
        if (phone) {
          await press(p[0], p[1]);
          const a = await evaluate(look), n = await tm();
          ok(n.length === 1 && a.title === null && !a.hot, `touch: a tap marks (${JSON.stringify(n)}) and never sets a title or the pointer class (${JSON.stringify(a)})`);
          await press(p[0], p[1]); await tm();
        } else {
          await mouse('mouseMoved', p[0], p[1], 0); await sleep(120);
          const a = await evaluate(look);
          ok(a.title === a.want && /^France/.test(a.title || '') && a.hot && a.cursor === 'pointer', `the mouse at rest over France: the flat map's title "${a.title}", cursor ${a.cursor}`);
          if (SHOT) {
            await evaluate(`(function(){ const d = document.createElement('div'); d.id = '__tip'; d.textContent = _wlg.box.getAttribute('title');
              d.style.cssText = 'position:fixed;left:${p[0] + 12}px;top:${p[1] + 18}px;z-index:99999;font:12px system-ui;background:#ffffe1;color:#000;border:1px solid #767676;padding:2px 5px;pointer-events:none;';
              document.body.appendChild(d); return 1; })()`);
            console.log('  shot ' + await shot(`wg-hover-title-${W}-${th}`) + ' (the title drawn by the test: headless Chrome draws no native tooltip; cursor ' + a.cursor + ')');
            await evaluate(`(function(){ const d = document.getElementById('__tip'); if (d) d.remove(); return 1; })()`);
          }
          await mouse('mouseMoved', s[0], s[1], 0); await sleep(120);
          const b = await evaluate(look);
          ok(b.title === null && !b.hot && b.cursor === 'grab', `over the ocean: no title, the drag cursor (${b.cursor})`);
          await mouse('mouseMoved', p[0], p[1], 0); await sleep(120);
          await mouse('mousePressed', p[0], p[1]); await mouse('mouseReleased', p[0], p[1], 0); await sleep(200);
          const c = await evaluate(look), n = await tm();
          ok(n.length === 1 && c.title === c.want && /been/.test(c.title) && c.title !== a.title && c.hot, `a click marks France and the title follows at once: "${c.title}"`);
          await mouse('mousePressed', p[0], p[1]); await mouse('mouseMoved', p[0] - 20, p[1]); await sleep(60); await mouse('mouseMoved', p[0] - 40, p[1]); await sleep(120);
          const d = await evaluate(look);
          await mouse('mouseReleased', p[0] - 40, p[1], 0); await sleep(300);
          ok(d.title === null && !d.hot && d.cursor === 'grabbing' && (await tm()).length === 0, `during a drag: no title, cursor ${d.cursor}; the drag marks nothing`);
          await evaluate(`(function(){ toggleMapMark('FR'); renderVisited(); window.__tm.splice(0); return 1; })()`);
        }
      } else if (kase === 'tap_jitter') {
        // (review pass 1) a finger's tap rolls a few px: 5 px marks once at k 1, k 4 and in full screen; 10 px sideways
        // turns the globe and marks nothing
        if (!phone) await touchOn();
        const wob = async (p, ds) => { await touch('touchStart', [p]); for (const d of ds) { await sleep(16); await touch('touchMove', [[p[0] + d[0], p[1] + d[1]]]); }
          await sleep(30); await touch('touchEnd', []); await sleep(450); };
        const ROLL = [[2, 1], [4, 3], [5, 1], [3, -2]], GO = [[4, 0], [7, 0], [10, 0]];
        const off = () => evaluate(`(function(){ if (visited.has('FR')) toggleMapMark('FR'); renderVisited(); window.__tm.splice(0); return 1; })()`);
        const both = async (name, setup) => {
          await setup(); const g0 = await evaluate(gst), p = await at(FR);
          await wob(p, ROLL);
          const n1 = await tm(), g1 = await evaluate(gst);
          ok(n1.length === 1 && n1[0] === 'FR' && g1.visited.split(',').includes('FR') && g1.ctr.lon === g0.ctr.lon && g1.ctr.lat === g0.ctr.lat,
             `${name}: a tap that rolls 5 px marks France once (${JSON.stringify(n1)}), nothing turned (${JSON.stringify(g0.ctr)} -> ${JSON.stringify(g1.ctr)})`);
          await off(); await setup();
          const g2 = await evaluate(gst), q = await at(FR);
          await wob(q, GO);
          const n2 = await tm(), g3 = await evaluate(gst);
          ok(n2.length === 0 && g3.visited === g2.visited && g3.ctr.lon !== g2.ctr.lon,
             `${name}: one that goes 10 px sideways turns the globe (${g2.ctr.lon} -> ${g3.ctr.lon}) and marks nothing (${JSON.stringify(n2)})`);
        };
        await both('k 1', () => toView(8, 46));
        // (review pass 2) k 1 on the page: 10 px straight down is the page's way (past VG_LOCK_PX) yet short of the
        // browser's own slop, so the page never scrolls and the browser still sends the click: a tap, as on the flat map
        await off(); await toView(8, 46);
        // (the map's top on screen: a first mark's "Save this map" line scrolls the page by what it moved the map)
        { const g0 = await evaluate(gst), p = await at(FR), t0 = await evaluate(mapTop);
          await wob(p, [[0, 3], [0, 6], [0, 10]]);
          const n = await tm(), g1 = await evaluate(gst), t1 = await evaluate(mapTop);
          ok(n.length === 1 && n[0] === 'FR' && g1.visited.split(',').includes('FR') && Math.abs(t1 - t0) <= 1 && g1.ctr.lon === g0.ctr.lon && g1.ctr.lat === g0.ctr.lat,
             `k 1: a tap that rolls 10 px straight down marks France once (${JSON.stringify(n)}), the page (map top ${t0} -> ${t1}) and the globe (${JSON.stringify(g0.ctr)} -> ${JSON.stringify(g1.ctr)}) still`);
          await off(); }
        await both('k 4', () => toView(2.5, 46.5, 4));
        await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
        await sleep(800);
        const gf = await evaluate(gst);
        ok(gf.fs, `full screen open (box ${gf.box})`);
        await both('full screen', () => toView(8, 46));
      } else if (kase === 'share_enabled_after_tap') {
        // nothing marked: 📸 off, no "Save this map"; a tap on the globe marks the first and turns it on (the flat map's renderVisited)
        await toView(8, 46);
        const sh = `(function(){ const b = document.getElementById('visitedImage'), s = document.getElementById('visitedSaveRow');
          return { dis: b.disabled, title: b.title, save: !!s && getComputedStyle(s).display !== 'none' && s.getBoundingClientRect().height > 0 }; })()`;
        const s0 = await evaluate(sh), g0 = await evaluate(gst), p = await at(FR), t0 = await evaluate(mapTop);
        await press(p[0], p[1]);
        const s1 = await evaluate(sh), g1 = await evaluate(gst), t1 = await evaluate(mapTop), n1 = await tm();
        ok(g0.visited === '' && s0.dis && n1.length === 1 && g1.visited === 'FR' && !s1.dis,
           `no Been: 📸 off ("${s0.title}"); a ${phone ? 'tap' : 'click'} on France marks it and 📸 is on (${s0.dis} -> ${s1.dis})`);
        ok(Math.abs(t1 - t0) <= 1 && g1.ctr.lon === g0.ctr.lon && g1.k === g0.k && !s0.save && s1.save && (!phone || g1.y > g0.y),
           `the globe stays under the finger: box top ${t0} -> ${t1}, "Save this map" ${s0.save} -> ${s1.save}${phone ? ` on its own line above it, the page scrolled ${g0.y} -> ${g1.y} to compensate` : ' (over the box\'s corner)'}`);
        await press(p[0], p[1]);
        const s2 = await evaluate(sh), t2 = await evaluate(mapTop);
        ok((await tm()).length === 1 && s2.dis && !s2.save && Math.abs(t2 - t0) <= 1, `unmarked: 📸 off and "Save this map" gone again, the box still at ${t2}`);
      }
    } else if (['zoom_wheel', 'zoom_buttons', 'no_dbl_zoom', 'fs_zoom', 'cont'].includes(kase)) {
      // ---- zoom (B1 Task 6) ----
      await load();
      // the spin stopped (as any zoom does), so it moves nothing measured; every wheel event the page receives, logged
      await evaluate(`(function(){ _wlg.spin = false; wlgSpinGo(); window.__wd = [];
        window.addEventListener('wheel', (e) => { if (e.ctrlKey || e.metaKey || wlgFs()) window.__wd.push([e.deltaY, e.deltaMode]); }, { capture: true, passive: true }); return 1; })()`);
      // the place under a client point, kept; held: how far it is drawn from that point now (box px)
      const mark = (x, y) => evaluate(`(function(){ const b = _wlg.box, r = b.getBoundingClientRect(), X = ${x} - r.left, Y = ${y} - r.top;
        window.__held = { X, Y, g: globeInverse(X, Y, wlgView(b.clientWidth, b.clientHeight)) }; return !!window.__held.g; })()`);
      const held = `(function(){ const H = window.__held, b = _wlg.box, q = globeProject(H.g[0], H.g[1], wlgView(b.clientWidth, b.clientHeight));
        return q[2] ? +Math.hypot(q[0] - H.X, q[1] - H.Y).toFixed(3) : 999; })()`;
      const page = `(function(){ return { y: Math.round(scrollY), vv: window.visualViewport ? +visualViewport.scale.toFixed(3) : 1, dpr: devicePixelRatio,
        hint: !!document.querySelector('#visitedMap .maphint.show') }; })()`;
      const wheel = (x, y, dy, mods = 0) => send('Input.dispatchMouseEvent', { type: 'mouseWheel', x, y, deltaX: 0, deltaY: dy, modifiers: mods });
      const btn = (z) => evaluate(`(function(){ const b = document.querySelector('#visitedMap .mapzoom [data-z="${z}"]').getBoundingClientRect(); return [Math.round(b.left + b.width / 2), Math.round(b.top + b.height / 2)]; })()`);
      const dbl = async (x, y) => { await mouse('mouseMoved', x, y, 0);
        for (const c of [1, 2]) { await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: c });
          await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: c }); } };
      const g0 = await evaluate(gst);
      if (kase === 'zoom_wheel') {
        const px = g0.rect.cx + Math.round(g0.rect.w * 0.12), py = g0.rect.cy - Math.round(g0.rect.h * 0.1), p0 = await evaluate(page);
        ok(await mark(px, py), `a place under the pointer (${px}, ${py})`);
        await mouse('mouseMoved', px, py, 0);
        await wheel(px, py, -100, 2);
        await sleep(400);
        const g1 = await evaluate(gst), h1 = await evaluate(held), p1 = await evaluate(page);
        ok(Math.abs(g1.k - 1.25) < 1e-9 && h1 <= 1 && !g1.moving && !g1.transform && sizeOK(g1) && g1.zoomcls,
           `⌘/Ctrl + wheel, one notch: k ${g1.k} toward the pointer (the place under it within ${h1} px), sharp after (${g1.cv}, level ${g1.lvl}), touch class on`);
        ok(p1.y === p0.y && p1.vv === 1 && p1.dpr === p0.dpr && !p1.hint, `never the page: no scroll (${p0.y} -> ${p1.y}), no page zoom (scale ${p1.vv}, dpr ${p0.dpr} -> ${p1.dpr}), no hint`);
        for (let i = 0; i < 8; i++) { await wheel(px, py, -30, 2); await sleep(16); }
        await sleep(400);
        // what the page received (a 2x phone gets CDP's deltaY halved): k = the product of their factors
        const wd = await evaluate(`(function(){ const d = window.__wd.slice(); return { n: d.length, dy: [...new Set(d.map((x) => x[0]))],
          k: d.reduce((k, x) => Math.max(1, Math.min(8, k * vgWheelFactor(x[0], x[1]))), 1) }; })()`);
        const g2 = await evaluate(gst), h2 = await evaluate(held);
        ok(wd.n === 9 && Math.abs(g2.k - wd.k) < 1e-6 && g2.k > 1.25 * 1.5 && h2 <= 1 && !g2.moving && !g2.transform && g2.spin === false,
           `a burst of small ctrl-wheel deltas (a trackpad pinch) zooms smoothly: k ${g2.k.toFixed(4)} (want ${wd.k.toFixed(4)}: all ${wd.n} events, deltaY ${wd.dy}), the place within ${h2} px, sharp after`);
        for (let i = 0; i < 12; i++) { await wheel(px, py, 100, 2); await sleep(30); }
        await sleep(400);
        const g3 = await evaluate(gst);
        ok(g3.k === 1 && !g3.moving && !g3.transform && !g3.zoomcls && sizeOK(g3), `twelve notches out: k ${g3.k}, never under 1; the touch class off`);
        const p2 = await evaluate(page);
        await wheel(px, py, 300, 0);
        await sleep(500);
        const g4 = await evaluate(gst), p3 = await evaluate(page);
        ok(p3.y > p2.y && p3.hint && g4.k === 1, `a plain wheel scrolls the page (${p2.y} -> ${p3.y}) and shows the "⌘ + scroll to zoom" hint (${p3.hint}); k ${g4.k}`);
      } else if (kase === 'zoom_buttons') {
        const zb = await evaluate(`(function(){ const m = document.getElementById('visitedMap'), box = m.getBoundingClientRect(), out = {};
          for (const k of ['fs', 'in', 'out', 'reset']) { const b = m.querySelector('.mapzoom [data-z="' + k + '"]'), r = b.getBoundingClientRect();
            out[k] = { disp: getComputedStyle(b).display, t: +r.top.toFixed(1), w: r.width, h: r.height, name: b.getAttribute('aria-label'),
              inside: r.top >= box.top - 0.5 && r.bottom <= box.bottom + 0.5 && r.left >= box.left - 0.5 && r.right <= box.right + 0.5 }; }
          return out; })()`);
        ok(zb.in.disp === 'block' && zb.out.disp === 'block' && ['fs', 'in', 'out', 'reset'].every((k) => zb[k].inside && zb[k].w >= 24 && zb[k].h >= 24)
           && zb.in.name === 'Zoom in' && zb.out.name === 'Zoom out'
           && (W <= 760 ? Math.abs(zb.reset.t - zb.fs.t - 38) < 0.6 && Math.abs(zb.in.t - zb.out.t) < 0.6 && zb.in.t > zb.reset.t + 38
             : Math.abs(zb.in.t - zb.fs.t - 38) < 0.6 && Math.abs(zb.reset.t - zb.fs.t - 114) < 0.6),
           `＋/－ shown at ${W}px ("${zb.in.name}", "${zb.out.name}"), ${W <= 760 ? '⛶ ⌂ 38 px apart, － ＋ a row at the bottom' : '⛶ ＋ － ⌂ 38 px apart'}, all inside the box ${JSON.stringify(Object.fromEntries(Object.entries(zb).map(([k, v]) => [k, [v.disp, v.t, v.inside]])))}`);
        let b = await btn('in');
        await press(b[0], b[1]);
        await sleep(300);
        const g1 = await evaluate(gst);
        ok(Math.abs(g1.k - 1.6) < 1e-9 && g1.ctr.lon === g0.ctr.lon && g1.ctr.lat === g0.ctr.lat && !g1.moving && !g1.transform && sizeOK(g1)
           && g1.zoomcls && g1.touch === 'none' && g1.zoom === g0.zoom,
           `＋: k ${g1.k} about the centre (${JSON.stringify(g1.ctr)}), sharp after (level ${g1.lvl}), touch-action ${g1.touch}; the flat map's zoom untouched`);
        b = await btn('out');
        await press(b[0], b[1]);
        await sleep(300);
        const g2 = await evaluate(gst);
        await press(b[0], b[1]);
        await sleep(300);
        const g3 = await evaluate(gst);
        ok(g2.k === 1 && g3.k === 1 && !g3.zoomcls && g3.touch !== 'none' && g3.zoom === g0.zoom, `－: back to k ${g2.k}, and no further (${g3.k}); touch-action ${g3.touch}`);
        b = await btn('in');
        for (let i = 0; i < 8; i++) await press(b[0], b[1]);
        await sleep(300);
        const g4 = await evaluate(gst);
        ok(g4.k === 8 && !g4.moving && sizeOK(g4), `eight ＋ cap at k ${g4.k} (level ${g4.lvl})`);
        // turned by a drag, then ⌂: the start view
        const x = g4.rect.cx, y = g4.rect.cy;
        if (phone) { const pts = []; for (let k = 0; k <= 6; k++) pts.push([x + 30 - 10 * k, y]); await tchSwipe(pts); }
        else { await mouse('mouseMoved', x, y, 0); await mouse('mousePressed', x, y); for (let k = 1; k <= 6; k++) { await mouse('mouseMoved', x - 10 * k, y + 3 * k); await sleep(20); } await mouse('mouseReleased', x - 60, y + 18, 0); }
        await sleep(300);
        const want = await evaluate(`(function(){ const c = wlgStartView(); return { lon: +c.lon.toFixed(3), lat: +c.lat.toFixed(3) }; })()`);
        b = await btn('reset');
        await press(b[0], b[1]);
        await sleep(400);
        const g5 = await evaluate(gst);
        ok(g5.k === 1 && g5.ctr.lon === want.lon && g5.ctr.lat === want.lat && !g5.moving && !g5.zoomcls && g5.zoom === g0.zoom && g5.visited === g0.visited,
           `⌂ after a drag at k 8: the start view (k ${g5.k}, ${JSON.stringify(g5.ctr)} = ${JSON.stringify(want)}); the flat map's zoom untouched; nothing marked`);
        if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-zoom-buttons-${W}-${dark ? 'dark' : 'light'}`));
      } else if (kase === 'no_dbl_zoom') {
        // B1-1c: no double-click or double-tap zoom on the globe (a tap marks): two quick clicks or taps on a country
        // toggle it twice, as on the flat map, and never zoom; no dblclick listener anywhere in #visitedMap
        await evaluate(`(function(){ _wlg.ctr = { lon: 8, lat: 46 }; wlgPaint(false); window.__tm = []; const t0 = toggleMapMark;
          window.toggleMapMark = function (iso) { window.__tm.push(iso); return t0.apply(this, arguments); }; return 1; })()`);
        const fr = await evaluate(`(function(){ const b = _wlg.box, r = b.getBoundingClientRect(), q = globeProject(2.5, 46.5, wlgView(b.clientWidth, b.clientHeight)); return [r.left + q[0], r.top + q[1]]; })()`);
        const a0 = await evaluate(gst);
        await dbl(fr[0], fr[1]);
        await sleep(150);
        const mid = await evaluate(gst);
        await sleep(650);
        const g1 = await evaluate(gst), n1 = await evaluate(`window.__tm.splice(0)`);
        ok(!mid.tw && mid.k === 1 && g1.k === 1 && g1.ctr.lon === a0.ctr.lon && g1.ctr.lat === a0.ctr.lat && !g1.transform && sizeOK(g1),
           `a mouse double-click on France never zooms (k ${mid.k} at 150 ms, ${g1.k} after, no tween), the view unchanged`);
        ok(JSON.stringify(n1) === '["FR","FR"]' && g1.visited === a0.visited && g1.y === a0.y, `its two clicks toggle France twice, as on the flat map (${JSON.stringify(n1)}): back as it was`);
        if (phone) {
          await tap(fr[0], fr[1]); await sleep(90); await tap(fr[0], fr[1]);
          await sleep(150);
          const tmid = await evaluate(gst);
          await sleep(650);
          const g2 = await evaluate(gst), n2 = await evaluate(`window.__tm.splice(0)`);
          ok(!tmid.tw && tmid.k === 1 && g2.k === 1 && JSON.stringify(n2) === '["FR","FR"]' && g2.visited === a0.visited && g2.ctr.lon === a0.ctr.lon,
             `a double-tap: k ${g2.k}, no tween; France toggled twice (${JSON.stringify(n2)})`);
        }
        const b = await btn('in');
        await dbl(b[0], b[1]);
        await sleep(900);
        const g3 = await evaluate(gst);
        ok(Math.abs(g3.k - 2.56) < 1e-9 && (await evaluate(`window.__tm.length`)) === 0, `a double-click on ＋ is its two clicks: k ${g3.k.toFixed(4)} (1.6 x 1.6); nothing marked`);
        const root = await send('Runtime.evaluate', { expression: `document.getElementById('visitedMap')` });
        const ls = await send('DOMDebugger.getEventListeners', { objectId: root.result.result.objectId, depth: -1, pierce: true });
        const types = ((ls.result && ls.result.listeners) || []).map((l) => l.type);
        ok(types.length > 0 && !types.includes('dblclick') && (await evaluate(`typeof wlgDbl + typeof wlgDblClick`)) === 'undefinedundefined',
           `no dblclick listener in #visitedMap (${types.length} listeners: ${[...new Set(types)].sort().join(' ')}); wlgDbl and wlgDblClick gone`);
      } else if (kase === 'fs_zoom') {
        await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
        await sleep(800);
        const f0 = await evaluate(gst), q0 = await evaluate(page), px = f0.rect.cx + 30, py = f0.rect.cy - 20;
        await mark(px, py);
        await mouse('mouseMoved', px, py, 0);
        await wheel(px, py, -100, 0);
        await sleep(400);
        const f1 = await evaluate(gst), h1 = await evaluate(held), q1 = await evaluate(page);
        ok(f0.fs && Math.abs(f1.k - 1.25) < 1e-9 && h1 <= 1 && !q1.hint && q1.vv === 1 && !f1.moving && sizeOK(f1) && f1.touch === 'none',
           `⛶: a plain wheel zooms the globe toward the pointer (k ${f1.k}, the place within ${h1} px), no hint, touch-action ${f1.touch}, sharp (${f1.cv})`);
        await wheel(px, py, -100, 0); await sleep(40); await wheel(px, py, -100, 0);
        await sleep(300);
        const x = f1.rect.cx, y = f1.rect.cy;
        if (phone) { const pts = []; for (let k = 0; k <= 6; k++) pts.push([x + 30 - 10 * k, y]); await tchSwipe(pts); }
        else { await mouse('mouseMoved', x, y, 0); await mouse('mousePressed', x, y); for (let k = 1; k <= 6; k++) { await mouse('mouseMoved', x - 10 * k, y + 4 * k); await sleep(20); } await mouse('mouseReleased', x - 60, y + 24, 0); }
        await sleep(400);
        const f2 = await evaluate(gst);
        ok(Math.abs(f2.k - 1.25 ** 3) < 1e-9 && Math.abs(wrapLon(f2.ctr.lon - f1.ctr.lon)) > 1, `zoomed on (k ${f2.k}) and turned (${f1.ctr.lon} -> ${f2.ctr.lon}) in full screen`);
        await evaluate(`(function(){ document.querySelector('.mapfs-close').click(); return 1; })()`);
        await sleep(700);
        const p = await evaluate(gst);
        ok(!p.fs && p.k === f2.k && p.ctr.lon === f2.ctr.lon && p.ctr.lat === f2.ctr.lat && sizeOK(p) && !p.transform && !p.moving,
           `✕: k ${p.k} and the rotation (${JSON.stringify(p.ctr)}) carry back to the page, canvas ${p.cv} for box ${p.box}`);
        await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
        await sleep(800);
        const f3 = await evaluate(gst);
        ok(f3.fs && f3.k === p.k && f3.ctr.lon === p.ctr.lon && f3.ctr.lat === p.ctr.lat && sizeOK(f3), `⛶ again: the same k ${f3.k} and rotation (${f3.cv})`);
        if (process.env.WG_SHOT === '1') console.log('  shot ' + await shot(`wg-globe-fs-zoom-${W}-${dark ? 'dark' : 'light'}`));
        await evaluate(`(function(){ document.querySelector('.mapfs-close').click(); return 1; })()`);
        await sleep(500);
      } else if (kase === 'cont') {
        const chip = (c) => evaluate(`(function(){ const el = document.querySelector('#visitedStats .contchip[data-cont="${c}"]'); if (!el) return null; el.click(); return el.dataset.cont; })()`);
        const want = (c) => evaluate(`(function(){ const b = _wlg.box, v = ${c ? `wlgContView(${JSON.stringify(c)}, b.clientWidth, b.clientHeight)` : 'wlgStartView()'};
          return { lon: +v.lon.toFixed(3), lat: +v.lat.toFixed(3), k: v.k }; })()`);
        const at = (g, w) => Math.abs(g.k - w.k) < 1e-9 && g.ctr.lon === w.lon && g.ctr.lat === w.lat && !g.moving && !g.tw && !g.transform;
        const c1 = await chip('EU');
        await sleep(150);
        const mid = await evaluate(gst);
        await sleep(700);
        const g1 = await evaluate(gst), w1 = await want('EU');
        const narrowed = await evaluate(`(function(){ const shown = [...document.querySelectorAll('#visitedChips .rm')].map((b) => b.dataset.iso).sort();
          const want = [...new Set([...visited, ...wishlist])].filter((i) => continentOf(i) === 'EU').sort(); return shown.join() === want.join() && shown.length > 0; })()`);
        ok(c1 === 'EU' && mid.tw && mid.k > 1 && mid.k < w1.k && at(g1, w1) && g1.zoomcls,
           `the EU chip in Globe view flies the globe to Europe in 520 ms (k ${mid.k.toFixed(2)} on the way; then k ${g1.k.toFixed(3)} at ${JSON.stringify(g1.ctr)} = ${JSON.stringify(w1)}), sharp`);
        ok(g1.zoomed && g1.zoom !== g0.zoom && narrowed, `the flat map zoomed to Europe too and the chips narrowed as before (${narrowed})`);
        await chip('AS');
        await sleep(850);
        const g2 = await evaluate(gst), w2 = await want('AS');
        ok(at(g2, w2), `another chip (Asia) flies on: k ${g2.k.toFixed(3)} at ${JSON.stringify(g2.ctr)} = ${JSON.stringify(w2)}`);
        await chip('AS');
        await sleep(850);
        const g3 = await evaluate(gst), w3 = await want(null);
        ok(at(g3, w3) && g3.k === 1 && !g3.zoomcls && !g3.zoomed, `the same chip again: back to the start view (k ${g3.k}, ${JSON.stringify(g3.ctr)} = ${JSON.stringify(w3)}), the flat map back to the world`);
        if (process.env.WG_SHOT === '1') { await chip('EU'); await sleep(900); console.log('  shot ' + await shot(`wg-globe-cont-eu-${W}-${dark ? 'dark' : 'light'}`)); await chip('EU'); await sleep(900); }
        await evaluate(`(function(){ setWlView('map'); return 1; })()`);
        await sleep(300);
        await chip('AF');
        await sleep(800);
        await evaluate(`(function(){ setWlView('globe'); return 1; })()`);
        await sleep(400);
        const g4 = await evaluate(gst);
        ok(g4.k === g3.k && g4.ctr.lon === g3.ctr.lon && g4.ctr.lat === g3.ctr.lat && g4.zoomed,
           `a chip in Map view zooms only the flat map (zoomed ${g4.zoomed}); the globe where it was (k ${g4.k}, ${JSON.stringify(g4.ctr)})`);
      }
    } else if (kase === 'lod_requests') {
      // every /geo/world-50m.json request the page makes (CDP, so nothing in the page is wrapped)
      const reqs = [];
      on((d) => { if (d.method === 'Network.requestWillBeSent' && /\/geo\/world-50m\.json/.test(d.params.request.url)) reqs.push(d.params.request.url); });
      const midIn = `(function(){ return !!vgLayerNow('mid'); })()`;
      if (process.env.WG_PART === 'fs') {
        await send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 2, mobile: false });
        await load();
        await sleep(800);
        const n0 = reqs.length;
        await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
        await sleep(1500);
        const g = await evaluate(gst), D = await evaluate(`(function(){ const b = _wlg.box; return +vgD(wlgView(b.clientWidth, b.clientHeight).r, Math.min(devicePixelRatio, 3)).toFixed(2); })()`);
        const n1 = reqs.length, m1 = await evaluate(midIn);
        await evaluate(`(function(){ document.querySelector('.mapfs-close').click(); return 1; })()`);
        await sleep(500);
        await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
        await sleep(800);
        await evaluate(`(function(){ document.querySelector('.mapfs-close').click(); return 1; })()`);
        await sleep(400);
        ok(n0 === 0 && n1 === 1 && m1 && g.fs && g.k === 1 && D >= 10 && reqs.length === 1,
           `1280x800@2 full screen at k 1 (box ${g.box}, D ${D}): 'mid' asked once (${n0} before ⛶, ${n1} after, loaded ${m1}); ✕ and ⛶ again: ${reqs.length} in all`);
      } else {
        await load();
        await sleep(1500);
        const n0 = reqs.length, g0 = await evaluate(gst);
        const x = g0.rect.cx, y = g0.rect.cy;
        if (phone) { const pts = []; for (let k = 0; k <= 6; k++) pts.push([x + 30 - 10 * k, y]); await tchSwipe(pts); }
        else { await mouse('mouseMoved', x, y, 0); await mouse('mousePressed', x, y); for (let k = 1; k <= 6; k++) { await mouse('mouseMoved', x - 10 * k, y); await sleep(20); } await mouse('mouseReleased', x - 60, y, 0); }
        await sleep(600);
        const n1 = reqs.length, g1 = await evaluate(gst);
        ok(g0.k === 1 && g0.raf && n0 === 0 && g1.spin === false && n1 === 0, `k 1: no 'mid' request on load, while it spins (${n0}) or after a drag (${n1})`);
        await evaluate(`(function(){ setWlView('map'); return 1; })()`);
        await sleep(300);
        const m = await evaluate(`(function(){ const r = document.querySelector('#visitedMap > svg').getBoundingClientRect(); return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]; })()`);
        await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: m[0], y: m[1], deltaX: 0, deltaY: -100, modifiers: 2 });
        await sleep(500);
        const n2 = reqs.length, z2 = await evaluate(gst);
        ok(z2.view === 'map' && z2.zoomed && n2 === 0, `Map view: the flat map's own ⌘-wheel zoom (zoomed ${z2.zoomed}) asks for nothing (${n2})`);
        await evaluate(`(function(){ setWlView('globe'); return 1; })()`);
        await sleep(400);
        const g2 = await evaluate(gst);
        await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: g2.rect.cx, y: g2.rect.cy, deltaX: 0, deltaY: -100, modifiers: 2 });
        await sleep(1500);
        const n3 = reqs.length, m3 = await evaluate(midIn);
        const b = await evaluate(`(function(){ const r = document.querySelector('#visitedMap .mapzoom [data-z="in"]').getBoundingClientRect(); return [Math.round(r.left + r.width / 2), Math.round(r.top + r.height / 2)]; })()`);
        await press(b[0], b[1]); await press(b[0], b[1]);
        await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: g2.rect.cx, y: g2.rect.cy, deltaX: 0, deltaY: -100, modifiers: 2 });
        await sleep(600);
        const n4 = reqs.length, g4 = await evaluate(gst);
        ok(n3 === 1 && m3 && n4 === 1 && g4.k > 2, `the first zoom-in asks for 'mid' once (${n3}, loaded ${m3}); zooming on (k ${g4.k.toFixed(2)}, level ${g4.lvl}) never again (${n4})`);
        // a fresh load: the first chip in Globe view
        await load();
        await sleep(600);
        const c0 = reqs.length;
        const chip = (c) => evaluate(`(function(){ const el = document.querySelector('#visitedStats .contchip[data-cont="${c}"]'); if (!el) return null; el.click(); return el.dataset.cont; })()`);
        await chip('EU');
        await sleep(1500);
        const c1 = reqs.length;
        await chip('EU'); await sleep(700); await chip('AS'); await sleep(900);
        const c2 = reqs.length;
        ok(c1 - c0 === 1 && c2 - c0 === 1, `a fresh load: the first chip in Globe view asks for 'mid' once (${c1 - c0}); off and another chip, never again (${c2 - c0})`);
      }
    } else if (kase === 'marks_change_elsewhere') {
      if (process.env.WG_PART === 'shared') {
        await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { if (!sessionStorage.getItem('__wgshared')) { localStorage.clear(); localStorage.setItem('fx_wishlist', '["PE"]'); localStorage.setItem('wg_wlview', 'globe'); sessionStorage.setItem('__wgshared', '1'); } } catch (e) {}` });
        await load(base + '/?tab=visited&v=FR,JP&cb=' + Date.now());
        const out = {};
        for (const iso of ['FR', 'JP', 'PE']) {
          await evaluate(`(function(){ const c = countryCentroids()[${JSON.stringify(iso)}]; _wlg.ctr = { lon: c[0], lat: Math.max(-45, Math.min(45, c[1])) }; wlgPaint(false); return 1; })()`);
          out[iso] = await pxAt(iso);
        }
        const g = await evaluate(gst);
        ok(g.visited === 'FR,JP' && g.wishlist === 'PE', `a shared ?v=FR,JP: visited ${g.visited}, the viewer's own Want ${g.wishlist}`);
        ok(isBeen(out.FR && out.FR.c) && isBeen(out.JP && out.JP.c) && isWant(out.PE && out.PE.c), `FR and JP in the Been green, PE warm ${JSON.stringify(out)}`);
      } else {
        await load();
        let g = await evaluate(gst);
        const x = g.rect.cx, y = g.rect.cy;
        if (phone) { const pts = []; for (let k = 0; k <= 8; k++) pts.push([x + 40 - 12 * k, y]); await tchSwipe(pts); }
        else { await mouse('mouseMoved', x, y, 0); await mouse('mousePressed', x, y); for (let k = 1; k <= 8; k++) { await mouse('mouseMoved', x - 12 * k, y); await sleep(20); } await mouse('mouseReleased', x - 96, y, 0); }
        await sleep(400);
        const g0 = await evaluate(gst);
        ok(g0.spin === false, 'turned by a drag: the spin stopped');
        // a country near the view's centre, not marked yet, big enough to fill
        const pick = () => evaluate(`(function(){ const C = countryCentroids(), sp = placeSpans(), b = _wlg.box, v = wlgView(b.clientWidth, b.clientHeight);
          const M = wlgMarks(); let best = null; for (const iso in C) { if (iso === '-99' || iso === 'AQ' || M.has(iso) || !(sp[iso] >= 3)) continue;
            const q = globeProject(C[iso][0], C[iso][1], v); if (!q[2]) continue; const d = Math.hypot(q[0] - v.cx, q[1] - v.cy) / v.r;
            if (!best || d < best.d) best = { iso, d }; } return best && best.iso; })()`);
        const after = async (label, iso, wantBeen) => {
          await sleep(500);
          const s = await evaluate(gst), p = iso ? await pxAt(iso) : null;
          await sleep(700);
          const s2 = await evaluate(gst);
          ok(s.ctr.lon === g0.ctr.lon && s.ctr.lat === g0.ctr.lat && s.boxIn && s.uiIn && s2.ctr.lon === s.ctr.lon && s.spin === false && !s2.raf,
             `${label}: rotation kept (${s.ctr.lon}), box and switch in the map, the spin still stopped`);
          if (iso) ok(wantBeen === null ? (!isBeen(p && p.c) && !isWant(p && p.c)) : wantBeen ? isBeen(p && p.c) : isWant(p && p.c),
                      `${label}: the globe shows ${iso} ${wantBeen === null ? 'unmarked' : wantBeen ? 'Been' : 'Want'} ${JSON.stringify(p)}`);
        };
        // 1. a Top Picks map card's ✓ (the card's own mark(): toggleMark, then renderVisited)
        // (the card's photo comes from Wikimedia: blocked, no request leaves this machine)
        await send('Network.setBlockedURLs', { urls: ['*wikimedia.org*', '*wikipedia.org*'] });
        let iso = await pick();
        const card = await evaluate(`(async function(){ await activateTab('value'); for (let i = 0; i < 50 && !document.querySelector('#valueMap svg'); i++) await new Promise((r) => setTimeout(r, 200));
          showCountryCard(${JSON.stringify(iso)}, document.getElementById('valueMap')); let b = null;
          for (let i = 0; i < 50 && !(b = document.querySelector('.countrycard [data-cc="visit"]')); i++) await new Promise((r) => setTimeout(r, 100));
          if (b) b.click();
          const marked = visited.has(${JSON.stringify(iso)}); await activateTab('visited'); return { button: !!b, marked }; })()`);
        ok(card && card.button && card.marked, `the Top Picks map card's ✓ marked ${iso} ${JSON.stringify(card)}`);
        await mapInView();
        await after('a Top Picks map card ✓ ' + iso, iso, true);
        // 2. Bulk add (one chip, Done)
        iso = await pick();
        await evaluate(`(async function(){ document.getElementById('visitedBulk').click(); await new Promise((r) => setTimeout(r, 300));
          const c = document.querySelector('.bulkchip[data-iso=${JSON.stringify(iso)}]'); if (c) c.click(); document.querySelector('.bulkdone').click(); return !!c; })()`);
        await after('Bulk add ' + iso, iso, true);
        // 3. Clear all, then Undo
        await evaluate(`(function(){ window.confirm = () => true; document.getElementById('visitedClear').click(); return 1; })()`);
        await after('Clear all', iso, null);
        await evaluate(`(function(){ const u = [...document.querySelectorAll('#status .linkbtn')].find((b) => b.textContent === 'Undo'); if (u) u.click(); return !!u; })()`);
        await after('Undo', iso, true);
        // 4. an account merge landing after load (acctMergeDown: the cloud has one more Want)
        iso = await pick();
        await evaluate(`(async function(){ await acctMergeDown({ visited: [...ownVisited()], wishlist: [...loadWishlist(), ${JSON.stringify(iso)}] }); return 1; })()`);
        await after('an account merge adding Want ' + iso, iso, false);
      }
    } else if (kase === 'resize_mid_drag') {
      // (B1: the map canvas round(box x min(dpr, 3)), mid-drag too; a moving full-screen frame over 2 MP at 1.25x)
      const check = async (label) => {
        await sleep(500);
        const g = await evaluate(gst), d = await evaluate(disc);
        ok(sizeOK(g) && Math.abs(d.w - d.h) <= 2 && g.boxIn && !g.transform, `${label}: canvas ${g.cv} = round(box ${g.box} x ${g.moving && g.fs ? 'the moving density' : g.dpr}), the disc round (${d.w}x${d.h})`);
        return g;
      };
      if (process.env.WG_PART === 'touch') {
        await setSize(390, 844, true);
        await load();
        let g = await evaluate(gst);
        await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: g.rect.cx, y: g.rect.cy }] });
        for (let k = 1; k <= 4; k++) { await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: g.rect.cx - 10 * k, y: g.rect.cy }] }); await sleep(20); }
        await sleep(100);
        ok((await evaluate(gst)).drag, 'a touch drag in progress');
        await setSize(844, 390, true);
        await check('rotated 390x844 -> 844x390 mid-drag');
        await send('Input.dispatchTouchEvent', { type: 'touchCancel', touchPoints: [] });
        await sleep(400);
        g = await evaluate(gst);
        ok(!g.drag && g.rest, `touchCancel (pointercancel) ends the drag, sharp after (${g.cv})`);
      } else if (process.env.WG_PART === 'fs') {
        await load();
        let g = await evaluate(gst);
        ok(g.raf && g.spin, 'idle spin running');
        await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
        g = await check('⛶ opened mid-spin');
        ok(g.fs && g.raf, 'still spinning in full screen');
        await evaluate(`(function(){ document.querySelector('.mapfs-close').click(); return 1; })()`);
        g = await check('⛶ closed mid-spin');
        ok(!g.fs, 'back on the page');
      } else {
        await setSize(390, 844, false);
        await load();
        let g = await evaluate(gst);
        await mouse('mouseMoved', g.rect.cx, g.rect.cy, 0); await mouse('mousePressed', g.rect.cx, g.rect.cy);
        for (let k = 1; k <= 4; k++) { await mouse('mouseMoved', g.rect.cx - 10 * k, g.rect.cy); await sleep(20); }
        await sleep(100);
        ok((await evaluate(gst)).drag, 'a mouse drag in progress at 390');
        await setSize(768, 1024, false);
        await check('390 -> 768 mid-drag');
        await setSize(1280, 900, false);
        g = await check('768 -> 1280 mid-drag');
        await mouse('mouseMoved', g.rect.cx - 80, g.rect.cy);
        await sleep(200);
        const g2 = await evaluate(gst);
        await mouse('mouseReleased', g.rect.cx - 80, g.rect.cy, 0);
        await sleep(400);
        const g3 = await evaluate(gst);
        ok(g2.drag && !g3.drag && g3.rest && sizeOK(g3), `the drag goes on through the resizes and ends clean (sharp ${g3.cv})`);
      }
    } else if (kase === 'heavy_traveller') {
      // WG_DPR=2: a 2x desktop screen (the 726x480 box then moves at 1.5x, Task 0's worst case)
      if (process.env.WG_DPR) await send('Emulation.setDeviceMetricsOverride', { width: W, height: phone ? 844 : 900, deviceScaleFactor: +process.env.WG_DPR, mobile: phone });
      // 120 Been: 20 tiny islands, England and Scotland, 98 more
      await nav(url(), 2500);
      await ready();
      await evaluate(`(function(){ const sp = placeSpans(), C = countryCentroids(), all = Object.keys(C).filter((i) => i !== '-99' && i !== 'AQ' && i !== 'GB');
        const tiny = all.filter((i) => sp[i] < 1.5).slice(0, 20), rest = all.filter((i) => !(sp[i] < 1.5)).slice(0, 98);
        localStorage.setItem('fx_visited', JSON.stringify(tiny.concat(['GB-ENG', 'GB-SCT'], rest))); return tiny.length + rest.length + 2; })()`);
      await load();
      const n = await evaluate('visited.size');
      await send('Emulation.setCPUThrottlingRate', { rate: 4 });
      await evaluate(`(function(){ window.__dt = []; const p0 = wlgPaint; window.wlgPaint = function (m) { const t = performance.now(); p0(m); if (m) window.__dt.push(performance.now() - t); }; return 1; })()`);
      const g = await evaluate(gst);
      const x = g.rect.cx, y = g.rect.cy;
      if (phone) {
        await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x + 80, y }] });
        for (let k = 1; k <= 32; k++) { await send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x + 80 - 5 * k, y }] }); await sleep(40); }
        await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
      } else {
        await mouse('mouseMoved', x + 80, y, 0); await mouse('mousePressed', x + 80, y);
        for (let k = 1; k <= 32; k++) { await mouse('mouseMoved', x + 80 - 5 * k, y); await sleep(40); }
        await mouse('mouseReleased', x - 80, y, 0);
      }
      await sleep(600);
      await send('Emulation.setCPUThrottlingRate', { rate: 1 });
      const dt = await evaluate(`window.__dt.slice().sort((a, b) => a - b)`);
      const p90 = dt.length ? dt[Math.min(dt.length - 1, Math.floor(dt.length * 0.9))] : null, med = dt.length ? dt[Math.floor(dt.length / 2)] : null;
      console.log('  heavy: ' + JSON.stringify({ n, frames: dt.length, med: med && +med.toFixed(1), p90: p90 && +p90.toFixed(1), box: g.box, lvl: g.lvl }));
      ok(n === 120 && dt.length >= 10 && p90 <= 33, `120 Been at 4x CPU: p90 drag frame ${p90 && p90.toFixed(1)} ms over ${dt.length} frames (<= 33)`);
    } else if (kase === 'share_image') {
      const t00 = Date.now(), lap = [];
      await load();
      // the saved file, caught at the download link (no share sheet), and read back
      // (the page's CSP refuses fetch() of a blob: URL, so the PNG Blob itself is kept as it gets its URL)
      const make = async () => { const t = Date.now(); const r = await evaluate(`(async function(){ navigator.canShare = () => false; window.__dl = null; window.__png = null;
        if (!window.__c0) { window.__c0 = URL.createObjectURL; URL.createObjectURL = function (b) { if (b && b.type === 'image/png') window.__png = b; return window.__c0.call(URL, b); }; }
        HTMLAnchorElement.prototype.click = function () { if (this.download) window.__dl = { name: this.download, href: this.href }; };
        await downloadVisitedImage('story'); return window.__dl && window.__png && window.__dl.name; })()`); lap.push(Date.now() - t); return r; };
      // classes of pixels in [x0, x1) x [y0, y1) of the saved image: sea blue, land/Been green, Want orange, the dark card
      const read = (boxes) => evaluate(`(async function(){ const bmp = await createImageBitmap(window.__png);
        const out = { w: bmp.width, h: bmp.height, boxes: [] };
        for (const [x0, y0, x1, y1] of ${JSON.stringify(boxes)}) {
          const c = document.createElement('canvas'); c.width = x1 - x0; c.height = y1 - y0; const g = c.getContext('2d');
          g.drawImage(bmp, x0, y0, x1 - x0, y1 - y0, 0, 0, x1 - x0, y1 - y0);
          const d = g.getImageData(0, 0, c.width, c.height).data, k = { blue: 0, green: 0, orange: 0, dark: 0, lit: 0, n: d.length / 4, mean: [0, 0, 0] };
          for (let i = 0; i < d.length; i += 4) { const r = d[i], gg = d[i + 1], bb = d[i + 2];
            k.mean[0] += r; k.mean[1] += gg; k.mean[2] += bb;
            if (r + gg + bb < 60) k.dark++;
            if (Math.max(r, gg, bb) > 120) k.lit++;          // bright: a flag, never the globes' faint halo
            if (bb > r + 30 && bb > gg) k.blue++; else if (gg > r + 30 && gg > bb) k.green++; else if (r > gg + 40 && r > bb + 60) k.orange++; }
          k.mean = k.mean.map((v) => Math.round(v / k.n)); out.boxes.push(k); }
        bmp.close(); return out; })()`);
      // B1-3 Task 17: the saved image's own pixels at points and along rows ([x0, x1) at y), output px
      const pix = (rows) => evaluate(`(async function(){ const bmp = await createImageBitmap(window.__png), out = [];
        for (const [x0, x1, y] of ${JSON.stringify(rows)}) { const c = document.createElement('canvas'); c.width = x1 - x0; c.height = 1; const g = c.getContext('2d');
          g.drawImage(bmp, x0, y, x1 - x0, 1, 0, 0, x1 - x0, 1); const d = g.getImageData(0, 0, x1 - x0, 1).data, r = [];
          for (let i = 0; i < d.length; i += 4) r.push([d[i], d[i + 1], d[i + 2]]); out.push(r); }
        bmp.close(); return out; })()`);
      // B1-3 Task 17: the globes' own pass, watched. wlgShareGlobes (and the globeDraw calls in it) wrapped: the layout, each
      // globe's level, every pixel of the card the globes changed in the band y 3000-5700 (before and after them) and how far
      // past 1.2R of the nearest centre it lies; and, on the layer drawn, the marks' sample points: each shape's centroid that
      // is its own (vgUnitAt), 0.5 deg clear of its borders and of the 30 deg graticule, within 0.9 R and off the gloss,
      // with its colour x the light there (vgShade's lum, quantised as its canvas is, under the limb's darkening); each mark drawn as
      // a dot (vgTinyDots' rule: 2 big R < 4), its centre. Output px.
      const hook = () => evaluate(`(function(){ if (window.__wsgReal) return 1; const real = window.__wsgReal = wlgShareGlobes, gd = globeDraw;
        wlgShareGlobes = function (ctx) {
          const c = ctx.canvas, x = c.getContext('2d'), Y0 = 3000, Y1 = 5700, S = c.width / 1080, before = x.getImageData(0, Y0, c.width, Y1 - Y0).data, lv = [];
          globeDraw = function (cv, view, opts) { lv.push([opts && opts.level, opts && opts.scale, opts && opts.tiny, cv === c]); return gd.apply(this, arguments); };
          let n; const t0 = performance.now(); try { n = real.apply(this, arguments); } finally { globeDraw = gd; } const ms = performance.now() - t0;
          const after = x.getImageData(0, Y0, c.width, Y1 - Y0).data;
          let cs = wlgShareSplit(); if (!cs.length) cs = [wlgCentre([], travelOrigin())]; const lay = wlgShareLayout(cs);
          let changed = 0, worst = -1e9, worstAt = null;
          for (let i = 0, W = c.width; i < after.length; i += 4) {
            if (after[i] === before[i] && after[i + 1] === before[i + 1] && after[i + 2] === before[i + 2] && after[i + 3] === before[i + 3]) continue;
            changed++; const p = i / 4, px = p % W + 0.5, py = Y0 + Math.floor(p / W) + 0.5;
            let e = 1e9; for (const g of lay) e = Math.min(e, Math.hypot(px - g.cx * S, py - g.cy * S) - 1.2 * g.R * S);
            if (e > worst) { worst = e; worstAt = [Math.round(px), Math.round(py)]; } }
          const layer = vgLayerNow(lv[0] && lv[0][0]) || vgLayerNow('lo'), marks = vgColorsFor(layer, wlgMarks()), samples = [], dots = [], skip = {};
          const lm = Math.hypot(-0.42, 0.55, 0.72), L = [-0.42 / lm, 0.55 / lm, 0.72 / lm], ca = Math.cos(0.5), sa = Math.sin(0.5);
          const offGrat = (v, k) => Math.abs(v / 30 - Math.round(v / 30)) * 30 * k >= 0.5;
          lay.forEach((g, gi) => { const view = { lon: g.lon, lat: g.lat, r: g.R, cx: g.cx, cy: g.cy, w: 1080, h: 1920 };
            for (const [code, col] of marks) { const u = layer.units.get(code); if (!u || !u.c) continue;
              const q = globeProject(u.c[0], u.c[1], view); if (!q[2]) { skip[code + gi] = 'far'; continue; }
              if (2 * u.big * g.R < 4) { dots.push({ iso: code, g: gi, x: q[0] * S, y: q[1] * S, col }); continue; }
              const cc = u.c, k0 = Math.cos(cc[1] * Math.PI / 180) || 1;
              if (vgUnitAt(layer, cc) !== u) { skip[code + gi] = 'not its own'; continue; }
              if ([[0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]].some(([a, b]) => vgUnitAt(layer, [cc[0] + a / k0, cc[1] + b]) !== u)) { skip[code + gi] = 'border'; continue; }
              if (!offGrat(cc[0], k0) || (Math.abs(cc[1]) <= 60.5 && !offGrat(cc[1], 1))) { skip[code + gi] = 'graticule'; continue; }
              const X = (q[0] - g.cx) / g.R, Y = (g.cy - q[1]) / g.R, d = Math.hypot(X, Y); if (d > 0.9) { skip[code + gi] = 'limb'; continue; }
              const ex = q[0] - (g.cx - 0.38 * g.R), ey = q[1] - (g.cy - 0.48 * g.R), ux = ex * ca - ey * sa, uy = ex * sa + ey * ca;
              if ((ux / (0.42 * g.R * 1.2)) ** 2 + (uy / (0.2 * g.R * 1.2 + 3)) ** 2 <= 1) { skip[code + gi] = 'gloss'; continue; }
              const Z = Math.sqrt(Math.max(0, 1 - d * d)), lum = Math.min(1, 0.62 + 0.42 * Math.max(0, L[0] * X + L[1] * Y + L[2] * Z)), gr = Math.round(255 * lum);
              // the limb's darkening over it (vgDecorFront: rgba(2,16,38, a), a 0 at 0.55 R, .06 at 0.8 of the way to R, .5 at R)
              const t = Math.max(0, (d - 0.55) / 0.45), al = t < 0.8 ? 0.06 * t / 0.8 : 0.06 + 0.44 * (t - 0.8) / 0.2, LIMB = [2, 16, 38];
              samples.push({ iso: code, g: gi, x: q[0] * S, y: q[1] * S, col, exp: col.map((v, k) => (v * gr / 255) * (1 - al) + LIMB[k] * al), d: +d.toFixed(2) }); } });
          window.__share = { n, ms: Math.round(ms), lv, lay, S, changed, worst: +worst.toFixed(2), worstAt, samples, dots, skip, been: G_HL, want: WISH_GLOBE_RGB };
          return n; };
        return 1; })()`);
      const share = () => evaluate(`(function(){ return window.__share; })()`);
      const marksTo = (v, w) => evaluate(`(function(){ visited = new Set(${JSON.stringify(v)}); wishlist = new Set(${JSON.stringify(w)}); setWlView('globe'); return [visited.size, wishlist.size, wlView()]; })()`);
      // CIE76 dE between two sRGB colours (D65)
      const lab = (c) => { const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
        const [r, g, b] = c.map(f), X = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, Y = 0.2126 * r + 0.7152 * g + 0.0722 * b, Z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883;
        const h = (t) => (t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116);
        return [116 * h(Y) - 16, 500 * (h(X) - h(Y)), 200 * (h(Y) - h(Z))]; };
      const dE = (a, b) => { const p = lab(a), q = lab(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); };
      await hook();
      const lay = await evaluate(`(function(){ let cs = wlgSplit(wlgSharePoints()); if (!cs.length) cs = [wlgCentre([], travelOrigin())]; return wlgShareLayout(cs); })()`);
      const nameG = await make();
      const sh = await share();
      const flagsBox = [240, (1352 - 46) * 4, 4080, (1352 + 150) * 4];
      const gBoxes = lay.map((g) => [Math.round((g.cx - 0.9 * g.R) * 4), 3320, Math.round((g.cx + 0.9 * g.R) * 4), 5400].map((v, i) => i % 2 ? v : Math.max(0, Math.min(4320, v))));
      const G = await read(gBoxes.concat([flagsBox]));
      console.log('  globe image: ' + JSON.stringify({ name: nameG, w: G.w, h: G.h, globes: lay.length, boxes: G.boxes.map((k) => [k.blue, k.green, k.orange, k.dark, k.lit]) }));
      ok(nameG === 'wandergrade-wander-list-story-globe.png' && G.w === 4320 && G.h === 7680, `Globe view saves ${nameG}, ${G.w}x${G.h}`);
      const gk = G.boxes.slice(0, lay.length);
      ok(gk.every((k) => k.blue > k.n * 0.15 && k.green > k.n * 0.03) && gk.some((k) => k.orange > 50),
         `${lay.length} globe(s) in the band y 3320-5400: sea, land and Been green, Want orange ${JSON.stringify(gk.map((k) => [k.blue, k.green, k.orange]))}`);
      // B1-3 Task 17: drawn straight into the card, in vector, from 'mid', at 4x, tiny "zoom"
      ok(sh && sh.n === lay.length && sh.lv.length === lay.length && sh.lv.every((v) => v[0] === 'mid' && v[1] === 4 && v[2] === 'zoom' && v[3] === true),
         `each globe drawn by globeDraw on the card itself, from 'mid' at 4x, tiny "zoom" ${JSON.stringify(sh && sh.lv)} (${sh && sh.ms} ms)`);
      ok(sh && sh.changed > 0 && sh.worst <= 2, `no globe pixel beyond 1.2R + 2 px of a centre: ${sh && sh.changed} card px changed, the farthest ${sh && sh.worst} px past 1.2R ${JSON.stringify(sh && sh.worstAt)}`);
      if (sh) {
        const P = await pix(sh.samples.map((q) => [Math.floor(q.x), Math.floor(q.x) + 1, Math.floor(q.y)]));
        const de = sh.samples.map((q, i) => ({ iso: q.iso, kind: q.col.join() === sh.been.join() ? 'been' : 'want', d: q.d, got: P[i][0], exp: q.exp.map(Math.round), dE: +dE(P[i][0], q.exp).toFixed(1) }));
        const been = de.filter((q) => q.kind === 'been'), want = de.filter((q) => q.kind === 'want'), worstDE = Math.max(...de.map((q) => q.dE));
        console.log('  marks at their centroids: ' + JSON.stringify({ n: de.length, been: been.length, want: want.length, worst: worstDE, list: de.map((q) => q.iso + ':' + q.dE), skipped: sh.skip }));
        ok(been.length >= 5 && want.length >= 1 && de.every((q) => q.dE <= 10),
           `Been (${been.length}) and Want (${want.length}) at their centroids within CIE76 dE 10 of colour x shade (worst ${worstDE}: ${JSON.stringify(de.filter((q) => q.dE === worstDE))})`);
      }
      if (process.env.WG_SHOT === '1') {
        const p = await evaluate(`(async function(){ const b = window.__png; const r = new FileReader();
          return await new Promise((res) => { r.onload = () => res(r.result.split(',')[1]); r.readAsDataURL(b); }); })()`);
        const fs = await import('node:fs'); const path = await import('node:path'); const { fileURLToPath } = await import('node:url');
        const out = path.dirname(fileURLToPath(import.meta.url)) + `/shots/wg-share-globe-${W}.png`; fs.writeFileSync(out, Buffer.from(p, 'base64')); console.log('  shot ' + out);
      }
      // Map view: the flat story as before
      await evaluate(`(function(){ setWlView('map'); return 1; })()`);
      await sleep(300);
      const nameM = await make();
      if (process.env.WG_SHOT === '1') {
        const p = await evaluate(`(async function(){ const b = window.__png; const r = new FileReader();
          return await new Promise((res) => { r.onload = () => res(r.result.split(',')[1]); r.readAsDataURL(b); }); })()`);
        const fs = await import('node:fs'); const path = await import('node:path'); const { fileURLToPath } = await import('node:url');
        const out = path.dirname(fileURLToPath(import.meta.url)) + `/shots/wg-share-map-${W}.png`; fs.writeFileSync(out, Buffer.from(p, 'base64')); console.log('  shot ' + out);
      }
      const ke =await evaluate(`(function(){ const c = countryCentroids().KE; return [Math.round((20 + (c[0] + 180) / 360 * 1040) * 4), Math.round((900 + (80 - c[1]) / 136 * 393) * 4)]; })()`);
      const M = await read([flagsBox, [ke[0] - 2, ke[1] - 2, ke[0] + 3, ke[1] + 3]]);
      const fG = G.boxes[G.boxes.length - 1], fM = M.boxes[0], kp = M.boxes[1].mean;
      console.log('  map image: ' + JSON.stringify({ name: nameM, w: M.w, h: M.h, flags: [fG.lit, fM.lit], KE: kp }));
      ok(nameM === 'wandergrade-wander-list-story.png' && M.w === 4320 && M.h === 7680, `Map view saves ${nameM} as before`);
      ok(fM.lit > 2000 && Math.abs(fG.lit - fM.lit) <= fM.lit * 0.05, `the flags band as full in the globe image as in Map view's (${fG.lit} vs ${fM.lit} bright px)`);
      if (seedObj.fx_wishlist && seedObj.fx_wishlist.includes('KE') && !(seedObj.fx_visited || []).includes('KE'))
        ok(Math.abs(kp[0] - 251) <= 14 && Math.abs(kp[1] - 146) <= 14 && Math.abs(kp[2] - 60) <= 14, `Map view: Kenya (Want only) in #fb923c ${JSON.stringify(kp)}`);
      // B1-3 Task 17: the archipelagos (Been France; Want Tonga, Palau, the Marshalls, Cayman: each spans 1.5 deg or more,
      // under 4 story px drawn): Tonga's centroid pixel is the Want colour (its dot's centre)
      await marksTo(['FR'], ['TO', 'PW', 'MH', 'KY']);
      await make();
      const st = await share();
      if (st) {
        const P = await pix(st.dots.map((q) => [Math.floor(q.x), Math.floor(q.x) + 1, Math.floor(q.y)]));
        const dd = st.dots.map((q, i) => ({ iso: q.iso, got: P[i][0], dE: +dE(P[i][0], q.col).toFixed(1) })), to = dd.filter((q) => q.iso === 'TO');
        console.log('  dots: ' + JSON.stringify({ globes: st.n, lv: st.lv.map((v) => v[0]), dots: dd }));
        ok(to.length >= 1 && to.every((q) => q.dE <= 10) && ['PW', 'MH', 'KY'].every((i) => dd.some((q) => q.iso === i && q.dE <= 10)),
           `Tonga's centroid pixel within dE 10 of WISH_GLOBE_RGB (${JSON.stringify(to)}); Palau, the Marshalls and Cayman dotted too`);
      } else ok(false, 'the archipelago story drew no globes');
      // B1-3 Task 17: crisp coasts. A one-globe Europe list: across Portugal's west coast at 39.5N (where 'mid' turns from
      // sea to Portugal along the parallel), the change from ocean to land completes within 3 output px (the 10%/90% points
      // of the way from the sea's colour 12-20 px west to the land's 12-20 px east)
      await marksTo(['FR', 'DE', 'IT', 'ES', 'PT'], []);
      await make();
      const ce = await share();
      const coast = await evaluate(`(function(){ const s = window.__share, layer = vgLayerNow(s.lv[0][0]) || vgLayerNow('mid') || vgLayerNow('lo'), g = s.lay[0];
        const at = (lon) => { const u = vgUnitAt(layer, [lon, 39.5]); return u ? u.code : null; };
        let lo = -10.5, hi = null; for (let x = -10.5; x <= -8; x += 0.01) { if (at(x) === 'PT') { hi = x; break; } lo = x; }
        if (hi == null) return null; for (let i = 0; i < 30; i++) { const m = (lo + hi) / 2; if (at(m) === 'PT') hi = m; else lo = m; }
        const q = globeProject(hi, 39.5, { lon: g.lon, lat: g.lat, r: g.R, cx: g.cx, cy: g.cy, w: 1080, h: 1920 });
        return { n: s.n, lon: +hi.toFixed(4), x: q[0] * s.S, y: q[1] * s.S }; })()`);
      if (coast && coast.n === 1) {
        const x0 = Math.round(coast.x) - 20, y = Math.floor(coast.y), row = (await pix([[x0, x0 + 41, y]]))[0];
        const avg = (a) => [0, 1, 2].map((k) => a.reduce((s, p) => s + p[k], 0) / a.length);
        const sea = avg(row.slice(0, 9)), land = avg(row.slice(32)), v = land.map((c, k) => c - sea[k]), vv = v.reduce((s, c) => s + c * c, 0);
        const t = row.map((p) => p.reduce((s, c, k) => s + (c - sea[k]) * v[k], 0) / vv);
        let a10 = -1, a90 = -1; for (let i = 0; i < t.length; i++) { if (t[i] <= 0.1) a10 = i; if (t[i] >= 0.9 && a10 >= 0 && a90 < 0 && i > a10) a90 = i; }
        const width = a90 - a10;
        console.log('  coast: ' + JSON.stringify({ lon: coast.lon, x: +coast.x.toFixed(1), y, lv: ce && ce.lv.map((q) => q[0]), sea: sea.map(Math.round), land: land.map(Math.round), t: t.map((q) => +q.toFixed(2)) }));
        ok(vv > 2000 && a10 >= 0 && a90 > a10 && width <= 3, `Portugal's west coast at 39.5N (${coast.lon}): ocean to land in ${width} output px (<= 3)`);
      } else ok(false, `the Europe list's one globe and Portugal's coast ${JSON.stringify(coast)}`);
      console.log('  share_image times: ' + JSON.stringify({ makes: lap, all: Date.now() - t00 }));
    } else if (kase === 'lazy_fail') {
      // B1-2 Task 9a: the vg code that runs only once d3 has loaded comes from /vg.js, beside /vendor/d3geo.js. It fails to
      // load: the globe takes the d3-failure path (vgReady rejects: the sea disc, no layer), and nothing else breaks.
      await media(true);
      await send('Network.setBlockedURLs', { urls: ['*/vg.js*'] });
      // every request for /vg.js and /vendor/d3geo.js the page makes, and each the block failed (the failed script element
      // leaves the page, vgScript's onerror, so the DOM alone cannot count the asks)
      const asks = { vg: [], d3: [], blocked: [] };
      const offAsks = on((d) => {
        if (d.method === 'Network.requestWillBeSent') {
          const u = d.params.request.url;
          if (/\/vg\.js\?v=/.test(u)) asks.vg.push(d.params.requestId);
          else if (/\/vendor\/d3geo\.js\?v=/.test(u)) asks.d3.push(d.params.requestId);
        } else if (d.method === 'Network.loadingFailed' && d.params.blockedReason && asks.vg.includes(d.params.requestId)) asks.blocked.push(d.params.blockedReason);
      });
      const e0 = errs.length;
      await nav(url(), 2500);
      ok(await ready(), 'the map and its switch are drawn');
      await mapInView();
      await sleep(1200);
      const st = `(function(){ const b = _wlg.box; return { drawn: b && b.getAttribute('data-drawn'), d3: !!window.d3g, lazy: typeof vgLazyOk,
        paint: typeof vgPaintMap, layer: !!vgLayerNow('lo'), view: wlView(), asked: _vgReq !== null,
        scripts: [...document.querySelectorAll('script[src]')].map((x) => new URL(x.src, location.href).pathname).filter((x) => /^\\/(vendor|geo)\\/|^\\/vg\\.js$/.test(x)) }; })()`;
      const a = await evaluate(st);
      const a0 = { vg: asks.vg.length, d3: asks.d3.length, blocked: asks.blocked.slice() };
      ok(a && a.view === 'globe' && a.drawn === 'disc' && a.d3 === true && a.lazy === 'undefined' && a.paint === 'undefined' && a.layer === false && a.asked === false
         && a0.vg === 1 && a0.d3 === 1 && a0.blocked.length === 1 && a.scripts.join() === '/vendor/d3geo.js',
         `/vg.js asked for once beside /vendor/d3geo.js and blocked (${JSON.stringify(a0)}): d3g in, vgLazyOk and vgPaintMap never arrive, the box shows the sea disc (data-drawn ${a && a.drawn}), no layer, the failed script gone, the slot cleared for a retry ${JSON.stringify(a)}`);
      // the page's own code threw nothing: the only errors (if Chrome logs any for a blocked request) are the network's for
      // /vg.js (taken off the list once checked)
      const mine = errs.slice(e0), net = mine.filter((x) => /^log /.test(x) && /\/vg\.js\?v=/.test(x));
      ok(net.length === mine.length, `nothing thrown by the page: the only errors are the network's for /vg.js (${net.length} of ${mine.length}) ${JSON.stringify(mine.slice(0, 4))}`);
      errs.splice(e0, net.length === mine.length ? mine.length : 0);
      // Map view still works: its svg, and a tap marks a country (the first of these whose middle is its own)
      let g = await evaluate(geo);
      let p = centre(g, 'map');
      await press(p[0], p[1]);
      g = await evaluate(geo);
      const spot = await evaluate(`(function(){ for (const iso of ['PL', 'TD', 'KZ', 'MN', 'DZ']) { if (visited.has(iso)) continue;
        const el = document.querySelector('#visitedMap > svg path[data-iso="' + iso + '"]'); if (!el) continue; const b = el.getBoundingClientRect();
        const x = Math.round(b.left + b.width / 2), y = Math.round(b.top + b.height / 2), at = document.elementFromPoint(x, y);
        if (at && at.getAttribute && at.getAttribute('data-iso') === iso) return { iso, x, y }; } return null; })()`);
      if (spot) await press(spot.x, spot.y);
      const marked = spot && await evaluate(`visited.has(${JSON.stringify(spot.iso)})`);
      ok(g.attr === null && checked(g) === 'map' && g.svgDisp === 'block' && marked === true,
         `Map view still works: data-wlv ${g.attr}, svg ${g.svgDisp}, a tap on ${spot && spot.iso} marked it (${marked})`);
      // /vg.js let through again: Globe asks for it once more and draws the globe
      await send('Network.setBlockedURLs', { urls: [] });
      g = await evaluate(geo);
      p = centre(g, 'globe');
      await press(p[0], p[1]);
      const drew = await globeReady();
      const b = await evaluate(st);
      offAsks();
      const a1 = { vg: asks.vg.length, d3: asks.d3.length, blocked: asks.blocked.length };
      ok(drew && b.drawn === 'globe' && b.lazy === 'boolean' && b.paint === 'function' && b.layer === true
         && a1.vg === 2 && a1.d3 === 1 && a1.blocked === 1 && b.scripts.join() === '/vendor/d3geo.js,/vg.js',
         `the next draw asks for /vg.js again (d3geo.js not again: ${JSON.stringify(a1)}) and draws the globe ${JSON.stringify(b)}`);
    } else if (kase === 'share_fail') {
      // B1-3 review 2: Globe view's story needs d3 and vg.js ('lo', then 'mid'); with /vg.js refused, 📸 saves Map view's
      // story instead of an error (downloadVisitedImage, B1-3 review 1)
      await media(true);
      await send('Network.setBlockedURLs', { urls: ['*/vg.js*'] });
      await send('Page.addScriptToEvaluateOnNewDocument', { source: `window.__counts = []; (function () { const f = window.fetch;
        window.fetch = function (u, o) { if (String(u).indexOf('/api/count') >= 0) window.__counts.push(o && o.body); return f.apply(this, arguments); }; })();` });
      const e0 = errs.length;
      await nav(url(), 2500);
      ok(await ready(), 'the map and its switch are drawn');
      await mapInView();
      await sleep(1200);
      const pre = await evaluate(`(function(){ return { view: wlView(), drawn: _wlg.box && _wlg.box.getAttribute('data-drawn'), lazy: typeof vgLazyOk,
        btn: !!document.getElementById('visitedImage') && !document.getElementById('visitedImage').disabled }; })()`);
      await evaluate(`(function(){ navigator.canShare = () => false; window.__dl = [];
        HTMLAnchorElement.prototype.click = function () { if (this.download) window.__dl.push(this.download); };
        document.getElementById('visitedImage').click(); return 1; })()`);
      let r = null;
      for (let i = 0; i < 100 && !r; i++) {
        r = await evaluate(`(function(){ const s = document.getElementById('status'); const t = s ? s.textContent.trim() : '';
          return window.__dl.length || /share image/i.test(t) ? { dl: window.__dl.slice(), st: t.slice(0, 120), counts: window.__counts.slice() } : null; })()`);
        if (!r) await sleep(200);
      }
      ok(pre && pre.view === 'globe' && pre.drawn === 'disc' && pre.lazy === 'undefined' && pre.btn,
         `Globe view on its sea disc with /vg.js refused, 📸 on ${JSON.stringify(pre)}`);
      ok(r && r.dl.length === 1 && r.dl[0] === 'wandergrade-wander-list-story.png' && /downloaded/i.test(r.st) && !/could not/i.test(r.st),
         `📸 still saves a card: Map view's story ${JSON.stringify(r && { dl: r.dl, st: r.st })}`);
      ok(r && !r.counts.includes('globe_image'), `no globe_image ping for Map view's story ${JSON.stringify(r && r.counts)}`);
      const mine = errs.slice(e0), net = mine.filter((x) => /^log /.test(x) && /\/vg\.js\?v=/.test(x));
      ok(net.length === mine.length, `nothing thrown by the page: the only errors are the network's for /vg.js (${net.length} of ${mine.length}) ${JSON.stringify(mine.slice(0, 4))}`);
      errs.splice(e0, net.length === mine.length ? mine.length : 0);
    } else if (kase === 'counts') {
      // every /api/count call the page makes, from before its first script, with its answer's status
      await send('Page.addScriptToEvaluateOnNewDocument', { source: `window.__counts = []; (function () { const f = window.fetch;
        window.fetch = function (u, o) { const p = f.apply(this, arguments);
          if (String(u).indexOf('/api/count') >= 0) { const rec = { u: String(u), method: o && o.method, body: o && o.body, cred: o && o.credentials,
              keep: o && o.keepalive, ref: o && o.referrerPolicy, st: null };
            window.__counts.push(rec); p.then((r) => { rec.st = r.status; }, (e) => { rec.st = 'err ' + e; }); }
          return p; }; })();` });
      const today = new Date().toISOString().slice(0, 10);
      const report = async () => { const r = await fetch(base + '/api/count'); const j = await r.json();
        const d = (j.days || []).find((x) => x.d === today) || {};
        return { st: r.status, cc: r.headers.get('cache-control'), n: [d.globe_open || 0, d.globe_image || 0], days: (j.days || []).length }; };
      const counts = () => evaluate(`JSON.parse(JSON.stringify(window.__counts))`);
      const r0 = await report();
      await load();
      await sleep(800);
      let c = await counts();
      ok(c.length === 1 && c[0].u === '/api/count' && c[0].method === 'POST' && c[0].body === 'globe_open' && c[0].cred === 'omit'
         && c[0].keep === true && c[0].ref === 'no-referrer' && c[0].st === 204,
         `a Globe load: one globe_open ping, no credentials, no referrer, answered 204 ${JSON.stringify(c)}`);
      await evaluate(`(function(){ setWlView('map'); return 1; })()`);
      await sleep(300);
      await evaluate(`(function(){ setWlView('globe'); return 1; })()`);
      await sleep(400);
      const g = await evaluate(gst);
      if (!phone) {
        await mouse('mouseMoved', g.rect.cx, g.rect.cy, 0); await mouse('mousePressed', g.rect.cx, g.rect.cy);
        for (let i = 1; i <= 6; i++) { await mouse('mouseMoved', g.rect.cx + 10 * i, g.rect.cy); await sleep(16); }
        await mouse('mouseReleased', g.rect.cx + 60, g.rect.cy, 0);
      } else await tchSwipe([[g.rect.cx, g.rect.cy], [g.rect.cx + 30, g.rect.cy], [g.rect.cx + 60, g.rect.cy]]);
      await evaluate(`(function(){ document.querySelector('#visitedMap .mapzoom [data-z="fs"]').click(); return 1; })()`);
      await sleep(500);
      await evaluate(`(function(){ document.querySelector('.mapfs-close').click(); return 1; })()`);
      await sleep(500);
      c = await counts();
      ok(c.length === 1, `Map and back, a drag, ⛶ in and out: still one ping (${c.length})`);
      await sleep(300);
      const r1 = await report();
      ok(r1.st === 200 && r1.cc === 'no-store' && r1.days === 30 && r1.n[0] === r0.n[0] + 1 && r1.n[1] === r0.n[1],
         `GET /api/count: no-store, 30 days, today's globe opens ${r0.n[0]} -> ${r1.n[0]}, images ${r0.n[1]} -> ${r1.n[1]}`);
      const make = () => evaluate(`(async function(){ navigator.canShare = () => false; window.__dl = null;
        HTMLAnchorElement.prototype.click = function () { if (this.download) window.__dl = this.download; };
        await downloadVisitedImage('story'); return window.__dl; })()`);
      const n1 = await make();
      await sleep(500);
      c = await counts();
      ok(n1 === 'wandergrade-wander-list-story-globe.png' && c.length === 2 && c[1].body === 'globe_image' && c[1].cred === 'omit'
         && c[1].ref === 'no-referrer' && c[1].st === 204, `a globe story image (${n1}): one globe_image ping ${JSON.stringify(c[1])}`);
      await evaluate(`(function(){ setWlView('map'); return 1; })()`);
      await sleep(300);
      const n2 = await make();
      await sleep(500);
      c = await counts();
      ok(n2 === 'wandergrade-wander-list-story.png' && c.length === 2, `Map view's story image (${n2}): no ping (${c.length})`);
      const r2 = await report();
      ok(r2.n[0] === r0.n[0] + 1 && r2.n[1] === r0.n[1] + 1, `today's counts: opens ${r0.n[0]} -> ${r2.n[0]}, images ${r0.n[1]} -> ${r2.n[1]}`);
    }
  } else {
    ok(false, 'unknown WG_CASE ' + kase);
  }
  const passed = results.filter(Boolean).length;
  console.log(`${passed}/${results.length} passed (${tag})${errs.length ? ' — console errors below' : ''}`);
};
