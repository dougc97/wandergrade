// The vector globes' jsc harness (B1): working fakes on top of
// scripts/appjs_harness.js, whose stubs never draw, fetch, fire a timer or an
// event. scripts/vgtest.py runs, as one script:
//   appjs_harness.js + this file + (function(){<public/vendor/d3geo.js>;window.d3g=d3g;})();
//   + public/app.js + the test's driver + print(JSON.stringify(vgOut))
// so app.js's top-level names are in scope and window.d3g is the real library
// (vendor=False leaves it out). appjs_harness.js itself is not changed: other
// tests rely on its null contexts and silent timers.
//
// Recording canvases
//   vgRecCanvas(w, h) -> a stub element with width, height, style, id, ops and
//     getContext() (one recording 2D context, ctx.canvas = the canvas). Every
//     context call is logged in canvas.ops as name(args) and every property set
//     as name=value: numbers rounded to 0.01, strings verbatim, arrays [a,b],
//     a canvas or ImageData argument <o:WxH#id> (#id: a serial per object;
//     vgDrawn(ops) maps them back), a gradient <grad#id> (its addColorStop
//     logged as grad.addColorStop(...)), a pattern <pat#id>, a Path2D path[...].
//     measureText(s) = {width: 0.6 * px * s.length} (px from ctx.font).
//   ops is what is on the canvas: setting width or height (which also resets
//     the context state, as in a browser) starts a new, empty array; so does a
//     clearRect covering the whole canvas, whose new array begins with
//     reset(<the state that differs from the defaults>) and then the
//     clearRect. An array handed out earlier is left as it was.
//   Paths: geometry calls (moveTo, lineTo, arc, ...) build the current path.
//     The wrapped d3g.geoPath (see below) draws into a recording context
//     without logging each point: it records the drawn objects' ids (id, else
//     properties.iso) on the path instead, and fill()/stroke()/clip() of such a
//     path log as fill(path[ids=GB-ENG,GB-SCT]) (path[n=<commands>] when the
//     objects have no ids, e.g. a mesh). Direct geometry calls are logged as
//     usual. A Path2D records the same way and always logs as path[...].
//   vgPaths(ops) -> [{i, op, ids, cmds}] for every logged op that used a path
//     (cmds: [name, ...numbers] unrounded, CSS or device px as drawn);
//     vgStateAt(ops, i) -> the context state at a drawing op ({fillStyle,
//     strokeStyle, lineWidth, globalAlpha, globalCompositeOperation, font,
//     m: [a, b, c, d, e, f]}); vgDrawn(ops) -> the canvases/ImageData named in
//     ops, in order of first use.
//   vgRecDigest(cvs) -> FNV-1a 32 (8 hex) of the ops of a canvas, an ops array
//     or a list of them, joined by ";", with the #ids stripped.
//   vgRecOn(): document.createElement("canvas") -> vgRecCanvas(300, 150);
//     "script" -> a stub kept in vgScripts, settled by the driver with
//     vgScriptLoad(i) (sets window.d3g first if it is missing: the real
//     library when the vendor was loaded, else a stub {vgStub: true}) or
//     vgScriptFail(i); anything else __mkEl(). vgRecOff() undoes it.
//   window.d3g: set through an accessor that hands out a copy of the library
//     whose geoPath is wrapped as above (same keys). `delete window.d3g`
//     removes it; vgD3 keeps the real one. Test window.d3g, not "d3g" in window.
//
// Fetch
//   vgServeFiles({"/geo/": "/abs/dir/"}): a request whose path starts with the
//     prefix answers {ok: true, status: 200, json(), text()} from
//     read(dir + rest) (query dropped; a missing file answers ok false, 404).
//     A prefix without a trailing slash names one file:
//     {"/world.geojson": "/abs/public/world.geojson"}.
//     It also lifts a vgFailFetch on that prefix. Anything unrouted rejects.
//   vgFailFetch(prefix): rejects (a network error); vgHoldFetch(prefix) /
//     vgReleaseFetch(prefix): held until released, then settled by the rules in
//     force. vgFetched: every URL asked for, in order.
//
// Time and events
//   vgClock.t (ms, from 0) is performance.now(); Date.now() = the real time at
//     start + vgClock.t. setTimeout/setInterval are recorded with their delay
//     (vgTimers); vgRunTimers(ms) advances the clock, firing what falls due in
//     order; vgLastTimeout() -> {ms, due, id, done} of the last setTimeout.
//     requestAnimationFrame callbacks queue; vgFrames(n, ms = 16) runs n
//     frames, each advancing the clock by ms (firing due timers) first.
//   addEventListener on window, document and every stub element is recorded
//     (vgListeners(target, type)); vgFire(target, type, ev) calls them (and
//     target["on" + type]) with ev given type, target, currentTarget,
//     preventDefault (-> defaultPrevented), stopPropagation (-> stopped) and
//     returns ev. dispatchEvent(ev) = vgFire(el, ev.type, ev).
//   A timer or frame callback that throws is recorded in vgErrors (the rest
//     still run, as in a browser): tests that drive timers or frames check it.
//   vgRunTimers, vgFrames, vgReleaseFetch and vgScriptLoad/Fail end with
//     jsc's drainMicrotasks(); drivers call it themselves after starting
//     promises.
//
// Results
//   T(name, f) stores f() (or {error}) in vgOut.

var vgOut = {};
function T(name, f) {
  try { vgOut[name] = f(); } catch (e) { vgOut[name] = { error: String(e) + (e && e.stack ? " @ " + String(e.stack).split("\n").slice(0, 6).join(" | ") : "") }; }
}
function __vgDrain() { if (typeof drainMicrotasks === "function") drainMicrotasks(); }
// A timer or frame callback that throws is recorded here and the rest still run, as in a browser.
var vgErrors = [];
function __vgGuard(where, f) { try { f(); } catch (e) { vgErrors.push(where + ": " + String(e) + (e && e.stack ? " @ " + String(e.stack).split("\n")[0] : "")); } }

// ---- objects named in ops ---------------------------------------------------------------
var __vgObjs = [null];
function __vgIdOf(o) {
  if (!Object.prototype.hasOwnProperty.call(o, "__vgId")) {
    Object.defineProperty(o, "__vgId", { value: __vgObjs.length, enumerable: false });
    __vgObjs.push(o);
  }
  return o.__vgId;
}
function __vgNum(a) { return String(Math.round(a * 100) / 100); }
function __vgFmt(a) {
  if (typeof a === "number") return __vgNum(a);
  if (typeof a === "string" || typeof a === "boolean" || a == null) return String(a);
  if (Array.isArray(a)) return "[" + a.map(__vgFmt).join(",") + "]";
  if (a instanceof Path2D) return __vgPathLabel(a);
  if (a.__vgKind === "grad" || a.__vgKind === "pat") return "<" + a.__vgKind + "#" + __vgIdOf(a) + ">";
  return "<o:" + (a.width | 0) + "x" + (a.height | 0) + "#" + __vgIdOf(a) + ">";
}
function __vgPathLabel(p) { return p.ids.length ? "path[ids=" + p.ids.join(",") + "]" : "path[n=" + p.cmds.length + "]"; }
function vgDrawn(ops) {
  const seen = new Set(), out = [];
  for (const op of ops) {
    const re = /<o:\d+x\d+#(\d+)>/g;
    let m;
    while ((m = re.exec(op))) { const id = +m[1]; if (!seen.has(id)) { seen.add(id); out.push(__vgObjs[id]); } }
  }
  return out;
}
function vgPaths(ops) {
  const refs = ops.refs || {}, out = [];
  for (const i of Object.keys(refs).map(Number).sort((a, b) => a - b)) {
    const p = refs[i].path;
    if (p) out.push({ i, op: ops[i], ids: p.ids.slice(), cmds: p.cmds });
  }
  return out;
}
function vgStateAt(ops, i) { const r = ops.refs && ops.refs[i]; return r && r.st ? r.st : null; }
function vgRecDigest(cvs) {
  const list = Array.isArray(cvs) && (cvs.length === 0 || typeof cvs[0] !== "string") ? cvs : [cvs];
  const s = list.map((c) => (Array.isArray(c) ? c : c.ops).join(";")).join(";").replace(/#\d+>/g, ">");
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return ("0000000" + h.toString(16)).slice(-8);
}

// ---- paths ------------------------------------------------------------------------------
var __VG_GEOM = ["moveTo", "lineTo", "arc", "arcTo", "closePath", "rect", "roundRect", "ellipse", "bezierCurveTo", "quadraticCurveTo"];
function __vgNewPath() { return { ids: [], cmds: [], geo: false }; }
function Path2D(src) {
  this.ids = []; this.cmds = []; this.geo = true; this.__depth = 0;
  if (src instanceof Path2D) { this.ids = src.ids.slice(); this.cmds = src.cmds.slice(); }
  else if (typeof src === "string") this.cmds.push(["svg", src]);
}
__VG_GEOM.forEach((k) => { Path2D.prototype[k] = function () { this.cmds.push([k].concat([].slice.call(arguments))); }; });
Path2D.prototype.addPath = function (p) { this.ids = this.ids.concat(p.ids); this.cmds = this.cmds.concat(p.cmds); };
Path2D.prototype.__vgGeo = function (on, ids) { if (on) { this.ids.push.apply(this.ids, ids); } };
function __vgIds(o) {
  if (!o || typeof o !== "object") return [];
  if (o.type === "FeatureCollection") return [].concat.apply([], (o.features || []).map(__vgIds));
  if (o.id != null) return [String(o.id)];
  if (o.properties && o.properties.iso != null) return [String(o.properties.iso)];
  if (o.type === "GeometryCollection") return [].concat.apply([], (o.geometries || []).map(__vgIds));
  return [];
}

// ---- the recording context --------------------------------------------------------------
var __VG_STATE = {
  fillStyle: "#000000", strokeStyle: "#000000", lineWidth: 1, lineCap: "butt", lineJoin: "miter", miterLimit: 10,
  lineDashOffset: 0, font: "10px sans-serif", textAlign: "start", textBaseline: "alphabetic", direction: "inherit",
  globalAlpha: 1, globalCompositeOperation: "source-over", imageSmoothingEnabled: true, imageSmoothingQuality: "low",
  shadowBlur: 0, shadowColor: "rgba(0, 0, 0, 0)", shadowOffsetX: 0, shadowOffsetY: 0, filter: "none",
  letterSpacing: "0px", wordSpacing: "0px", fontKerning: "auto", fontStretch: "normal", fontVariantCaps: "normal",
  textRendering: "auto",
};
function __vgDefaults() { const s = {}; for (const k in __VG_STATE) s[k] = __VG_STATE[k]; s.m = [1, 0, 0, 1, 0, 0]; s.dash = []; return s; }
function __vgMul(m, n) {   // m · n, both [a, b, c, d, e, f]
  return [m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1], m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
          m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5]];
}
function __vgCtx(canvas) {
  let st = __vgDefaults(), stack = [], path = __vgNewPath(), depth = 0;
  const ctx = {};
  const ops = () => canvas.ops;
  const log = (s, ref) => { const o = ops(); if (ref) { o.refs = o.refs || {}; o.refs[o.length] = ref; } o.push(s); };
  const snap = () => ({ fillStyle: st.fillStyle, strokeStyle: st.strokeStyle, lineWidth: st.lineWidth, globalAlpha: st.globalAlpha,
                        globalCompositeOperation: st.globalCompositeOperation, font: st.font, m: st.m.slice() });
  const call = (k, args, ref) => log(k + "(" + [].map.call(args, __vgFmt).join(",") + ")", ref);
  Object.defineProperty(ctx, "canvas", { get: () => canvas });
  Object.keys(__VG_STATE).forEach((k) => Object.defineProperty(ctx, k, {
    enumerable: true, get: () => st[k], set: (v) => { st[k] = v; log(k + "=" + __vgFmt(v)); } }));
  ctx.__vgReset = () => { st = __vgDefaults(); stack = []; path = __vgNewPath(); depth = 0; };
  ctx.__vgGeo = (on, ids) => { if (on) { depth++; path.geo = true; path.ids.push.apply(path.ids, ids); } else depth = Math.max(0, depth - 1); };
  __VG_GEOM.forEach((k) => { ctx[k] = function () { path.cmds.push([k].concat([].slice.call(arguments))); if (!depth) call(k, arguments); }; });
  ctx.beginPath = function () { path = __vgNewPath(); call("beginPath", arguments); };
  ["fill", "stroke", "clip"].forEach((k) => {
    ctx[k] = function () {
      const a = [].slice.call(arguments), p = a[0] instanceof Path2D ? a[0] : null;
      if (p) log(k + "(" + [__vgPathLabel(p)].concat(a.slice(1).map(__vgFmt)).join(",") + ")", { path: p, st: snap() });
      else if (path.geo) log(k + "(" + [__vgPathLabel(path)].concat(a.map(__vgFmt)).join(",") + ")", { path, st: snap() });
      else call(k, a, { path, st: snap() });
    };
  });
  ctx.isPointInPath = function () { call("isPointInPath", arguments); return false; };
  ctx.isPointInStroke = function () { call("isPointInStroke", arguments); return false; };
  ctx.save = function () { stack.push(Object.assign({}, st, { m: st.m.slice(), dash: st.dash.slice() })); call("save", arguments); };
  ctx.restore = function () { if (stack.length) st = stack.pop(); call("restore", arguments); };
  ctx.setTransform = function (a, b, c, d, e, f) {
    st.m = typeof a === "object" && a ? [a.a, a.b, a.c, a.d, a.e, a.f] : a === undefined ? [1, 0, 0, 1, 0, 0] : [a, b, c, d, e, f];
    call("setTransform", arguments);
  };
  ctx.resetTransform = function () { st.m = [1, 0, 0, 1, 0, 0]; call("resetTransform", arguments); };
  ctx.getTransform = function () { const m = st.m; return { a: m[0], b: m[1], c: m[2], d: m[3], e: m[4], f: m[5] }; };
  ctx.transform = function (a, b, c, d, e, f) { st.m = __vgMul(st.m, [a, b, c, d, e, f]); call("transform", arguments); };
  ctx.scale = function (x, y) { st.m = __vgMul(st.m, [x, 0, 0, y, 0, 0]); call("scale", arguments); };
  ctx.translate = function (x, y) { st.m = __vgMul(st.m, [1, 0, 0, 1, x, y]); call("translate", arguments); };
  ctx.rotate = function (t) { const c = Math.cos(t), s = Math.sin(t); st.m = __vgMul(st.m, [c, s, -s, c, 0, 0]); call("rotate", arguments); };
  ctx.setLineDash = function (d) { st.dash = (d || []).slice(); call("setLineDash", arguments); };
  ctx.getLineDash = function () { return st.dash.slice(); };
  const grad = (kind) => function () {
    call(kind, arguments);
    const g = { __vgKind: "grad", stops: [] };
    g.addColorStop = function (o, c) { g.stops.push([o, c]); log("grad.addColorStop(" + __vgFmt(o) + "," + __vgFmt(c) + ")"); };
    return g;
  };
  ctx.createLinearGradient = grad("createLinearGradient");
  ctx.createRadialGradient = grad("createRadialGradient");
  ctx.createConicGradient = grad("createConicGradient");
  ctx.createPattern = function () { call("createPattern", arguments); return { __vgKind: "pat", setTransform() {} }; };
  const imageData = (w, h) => ({ width: w, height: h, data: new Uint8ClampedArray(Math.max(0, w * h * 4)), colorSpace: "srgb" });
  ctx.createImageData = function (w, h) { call("createImageData", arguments); return typeof w === "object" ? imageData(w.width, w.height) : imageData(w | 0, h | 0); };
  ctx.getImageData = function (x, y, w, h) { call("getImageData", arguments); return imageData(w | 0, h | 0); };
  ["putImageData", "drawImage", "fillRect", "strokeRect", "fillText", "strokeText"].forEach((k) => {
    ctx[k] = function () { call(k, arguments, { st: snap() }); };
  });
  ctx.clearRect = function (x, y, w, h) {
    const m = st.m;
    if (m[1] === 0 && m[2] === 0) {
      const xs = [m[0] * x + m[4], m[0] * (x + w) + m[4]], ys = [m[3] * y + m[5], m[3] * (y + h) + m[5]];
      if (Math.min.apply(null, xs) <= 0 && Math.max.apply(null, xs) >= canvas.width && Math.min.apply(null, ys) <= 0 && Math.max.apply(null, ys) >= canvas.height) {
        const d = __vgDefaults(), diff = [];
        for (const k in __VG_STATE) if (st[k] !== d[k]) diff.push(k + "=" + __vgFmt(st[k]));
        if (st.m.join() !== d.m.join()) diff.unshift("m=" + st.m.map(__vgNum).join(","));
        if (st.dash.length) diff.push("dash=" + __vgFmt(st.dash));
        canvas.__vgNewOps();
        if (diff.length) log("reset(" + diff.join("|") + ")");
      }
    }
    call("clearRect", arguments, { st: snap() });
  };
  ctx.measureText = function (s) {
    call("measureText", arguments);
    const m = /(\d+(?:\.\d+)?)px/.exec(st.font), px = m ? +m[1] : 10, n = String(s).length;
    return { width: 0.6 * px * n, actualBoundingBoxAscent: 0.7 * px, actualBoundingBoxDescent: 0.2 * px, actualBoundingBoxLeft: 0, actualBoundingBoxRight: 0.6 * px * n };
  };
  ctx.drawFocusIfNeeded = function () { call("drawFocusIfNeeded", arguments); };
  ctx.reset = function () { canvas.__vgNewOps(); ctx.__vgReset(); };
  ctx.isContextLost = () => false;
  ctx.getContextAttributes = () => ({ alpha: true, desynchronized: false, colorSpace: "srgb", willReadFrequently: false });
  return ctx;
}
function vgRecCanvas(w, h) {
  const c = __mkEl();
  let W = w == null ? 300 : w, H = h == null ? 150 : h, ctx = null;
  c.tagName = "CANVAS"; c.nodeName = "CANVAS";
  c.__vgNewOps = () => { c.ops = []; };
  c.ops = [];
  __vgIdOf(c);
  Object.defineProperty(c, "width", { enumerable: true, get: () => W, set: (v) => { W = Math.max(0, v | 0); c.ops = []; if (ctx) ctx.__vgReset(); } });
  Object.defineProperty(c, "height", { enumerable: true, get: () => H, set: (v) => { H = Math.max(0, v | 0); c.ops = []; if (ctx) ctx.__vgReset(); } });
  c.getContext = function (type) { if (type && type !== "2d") return null; return ctx || (ctx = __vgCtx(c)); };
  c.toDataURL = () => "data:,";
  c.toBlob = (cb) => cb(null);
  return c;
}

// ---- d3g: the real library behind an accessor that wraps geoPath ------------------------
var vgD3 = null, __vgD3w;
function vgWrapD3(v) {
  if (!v || v.vgStub || v.vgWrapped || typeof v.geoPath !== "function") return v;
  const w = {};
  Object.keys(v).forEach((k) => { w[k] = v[k]; });
  w.geoPath = function () {
    const p = v.geoPath.apply(null, arguments);
    const wp = function (object) {
      const cx = p.context(), rec = cx && cx.__vgGeo;
      if (rec) cx.__vgGeo(1, __vgIds(object));
      try { return p.apply(this, arguments); } finally { if (rec) cx.__vgGeo(0); }
    };
    Object.keys(p).forEach((k) => { wp[k] = function () { const r = p[k].apply(p, arguments); return r === p ? wp : r; }; });
    return wp;
  };
  Object.defineProperty(w, "vgWrapped", { value: true, enumerable: false });
  return w;
}
Object.defineProperty(this, "d3g", {
  configurable: true, enumerable: false,
  get: function () { return __vgD3w; },
  set: function (v) { if (v && !v.vgStub && !v.vgWrapped && !vgD3) vgD3 = v; __vgD3w = vgWrapD3(v); },
});

// ---- createElement, scripts --------------------------------------------------------------
var vgScripts = [];
var __vgCreate0 = document.createElement;
function vgRecOn() {
  document.createElement = function (tag) {
    const t = String(tag).toLowerCase();
    if (t === "canvas") return vgRecCanvas(300, 150);
    const e = __mkEl();
    e.tagName = e.nodeName = t.toUpperCase();
    if (t === "script") vgScripts.push(e);
    return e;
  };
  if (window.d3g && !window.d3g.vgWrapped) window.d3g = vgWrapD3(window.d3g);
}
function vgRecOff() { document.createElement = __vgCreate0; }
function vgScriptLoad(i) {
  const s = vgScripts[i];
  if (!window.d3g) window.d3g = vgD3 ? vgWrapD3(vgD3) : { vgStub: true };
  vgFire(s, "load", {});
  __vgDrain();
  return s;
}
function vgScriptFail(i) { const s = vgScripts[i]; vgFire(s, "error", {}); __vgDrain(); return s; }

// ---- fetch -------------------------------------------------------------------------------
var vgFetched = [], __vgRoutes = [], __vgFails = [], __vgHolds = [], __vgHeld = [], __vgFiles = {};
function __vgPath(url) { return String(url).replace(/^[a-z]+:\/\/[^/]+/i, "").split("?")[0].split("#")[0]; }
function vgServeFiles(map) {
  for (const k in map) {
    __vgRoutes = __vgRoutes.filter((r) => r[0] !== k);
    __vgRoutes.push([k, /\/$/.test(k) ? String(map[k]).replace(/\/?$/, "/") : String(map[k])]);
    __vgFails = __vgFails.filter((p) => p !== k);
  }
}
function vgFailFetch(prefix) { if (__vgFails.indexOf(prefix) < 0) __vgFails.push(prefix); }
function vgHoldFetch(prefix) { if (__vgHolds.indexOf(prefix) < 0) __vgHolds.push(prefix); }
function vgReleaseFetch(prefix) {
  __vgHolds = __vgHolds.filter((p) => p !== prefix);
  const go = __vgHeld.filter((j) => j.path.indexOf(prefix) === 0);
  __vgHeld = __vgHeld.filter((j) => j.path.indexOf(prefix) !== 0);
  go.forEach(__vgSettle);
  __vgDrain();
}
function __vgSettle(j) {
  if (__vgFails.some((p) => j.path.indexOf(p) === 0)) { j.rej(new TypeError("vgFailFetch: " + j.url)); return; }
  const r = __vgRoutes.find((x) => j.path.indexOf(x[0]) === 0);
  if (!r) { j.rej(new TypeError("vgtest: no route for " + j.url)); return; }
  const file = r[1] + j.path.slice(r[0].length);
  let text = __vgFiles[file];
  if (text === undefined) { try { text = __vgFiles[file] = read(file); } catch (e) { text = null; } }
  if (text == null) {
    j.res({ ok: false, status: 404, url: j.url, headers: { get: () => null }, json: () => Promise.reject(new SyntaxError("404 " + j.url)), text: () => Promise.resolve("") });
    return;
  }
  j.res({ ok: true, status: 200, url: j.url, headers: { get: (h) => (/content-type/i.test(h) ? "application/json" : null) },
          json: () => Promise.resolve().then(() => JSON.parse(text)), text: () => Promise.resolve(text) });
}
fetch = function (url) {
  const u = String(url && url.url ? url.url : url);
  vgFetched.push(u);
  return new Promise((res, rej) => {
    const j = { url: u, path: __vgPath(u), res, rej };
    if (__vgHolds.some((p) => j.path.indexOf(p) === 0)) __vgHeld.push(j); else __vgSettle(j);
  });
};

// ---- time --------------------------------------------------------------------------------
var vgClock = { t: 0 };
var __vgEpoch = Date.now();
performance.now = function () { return vgClock.t; };
Date.now = function () { return __vgEpoch + vgClock.t; };
var vgTimers = [], __vgTid = 0, __vgLastTimeout = null, __vgRaf = [], __vgRafId = 0;
function __vgAddTimer(f, ms, args, every) {
  const d = Math.max(0, +ms || 0);
  const t = { id: ++__vgTid, f, args, ms: +ms || 0, due: vgClock.t + d, every: every ? Math.max(1, d) : 0, done: false };
  vgTimers.push(t);
  return t;
}
setTimeout = function (f, ms) { const t = __vgAddTimer(f, ms, [].slice.call(arguments, 2), false); __vgLastTimeout = t; return t.id; };
setInterval = function (f, ms) { return __vgAddTimer(f, ms, [].slice.call(arguments, 2), true).id; };
clearTimeout = clearInterval = function (id) { const t = vgTimers.find((x) => x.id === id); if (t) t.done = true; };
function vgLastTimeout() { const t = __vgLastTimeout; return t ? { ms: t.ms, due: t.due, id: t.id, done: t.done } : null; }
function vgRunTimers(ms) {
  const end = vgClock.t + (+ms || 0);
  for (;;) {
    let next = null;
    for (const t of vgTimers) if (!t.done && t.due <= end && (!next || t.due < next.due || (t.due === next.due && t.id < next.id))) next = t;
    if (!next) break;
    vgClock.t = Math.max(vgClock.t, next.due);
    if (next.every) next.due += next.every; else next.done = true;
    if (typeof next.f === "function") __vgGuard("timer", () => next.f.apply(null, next.args));
    __vgDrain();
  }
  vgTimers = vgTimers.filter((t) => !t.done);
  vgClock.t = end;
  __vgDrain();
}
window.requestAnimationFrame = function (f) { __vgRaf.push({ id: ++__vgRafId, f }); return __vgRafId; };
window.cancelAnimationFrame = function (id) { __vgRaf = __vgRaf.filter((x) => x.id !== id); };
function vgFrames(n, ms) {
  for (let i = 0; i < (n == null ? 1 : n); i++) {
    vgRunTimers(ms == null ? 16 : ms);
    const q = __vgRaf;
    __vgRaf = [];
    q.forEach((x) => __vgGuard("frame", () => x.f(vgClock.t)));
    __vgDrain();
  }
}

// ---- events ------------------------------------------------------------------------------
function __vgOpts(o) { return typeof o === "object" && o ? { capture: !!o.capture, once: !!o.once, passive: !!o.passive } : { capture: !!o, once: false, passive: false }; }
function __vgEvTarget(o) {
  o.addEventListener = function (type, fn, opt) {
    if (!fn) return;
    const L = o.__vgL || (o.__vgL = []), op = __vgOpts(opt);
    if (L.some((l) => l.type === type && l.fn === fn && l.capture === op.capture)) return;
    L.push({ type, fn, capture: op.capture, once: op.once, passive: op.passive });
  };
  o.removeEventListener = function (type, fn, opt) {
    const c = __vgOpts(opt).capture;
    if (o.__vgL) o.__vgL = o.__vgL.filter((l) => !(l.type === type && l.fn === fn && l.capture === c));
  };
  o.dispatchEvent = function (ev) { vgFire(o, ev.type, ev); return !ev.defaultPrevented; };
  return o;
}
function vgListeners(target, type) { return (target.__vgL || []).filter((l) => type == null || l.type === type); }
function vgFire(target, type, ev) {
  ev = ev || {};
  ev.type = type;
  if (ev.target == null) ev.target = target;
  ev.currentTarget = target;
  if (ev.defaultPrevented == null) ev.defaultPrevented = false;
  if (ev.cancelable == null) ev.cancelable = true;
  if (!ev.preventDefault) ev.preventDefault = function () { if (ev.cancelable && !ev.__passive) ev.defaultPrevented = true; };
  if (!ev.stopPropagation) ev.stopPropagation = function () { ev.stopped = true; };
  if (!ev.stopImmediatePropagation) ev.stopImmediatePropagation = function () { ev.stopped = true; ev.__stopNow = true; };
  for (const l of vgListeners(target, type).slice()) {
    if (ev.__stopNow) break;
    if (l.once) target.removeEventListener(type, l.fn, { capture: l.capture });
    ev.__passive = l.passive;
    if (typeof l.fn === "function") l.fn.call(target, ev); else if (l.fn && l.fn.handleEvent) l.fn.handleEvent(ev);
    ev.__passive = false;
  }
  if (!ev.__stopNow && typeof target["on" + type] === "function") target["on" + type].call(target, ev);
  return ev;
}
var __vgMkEl0 = __mkEl;
__mkEl = function (id) { return __vgEvTarget(__vgMkEl0(id)); };
__vgEvTarget(window);
__vgEvTarget(document);
[document.documentElement, document.body, document.head].forEach(__vgEvTarget);
Object.keys(__els).forEach((k) => __vgEvTarget(__els[k]));
