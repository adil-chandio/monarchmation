#!/usr/bin/env node
/**
 * huashu-run.js — run the *unmodified* huashu-art-motion engine in a plain Node process.
 *
 * The upstream renderer (render.py) drives headless Chromium through Playwright:
 *   clip.html -> window.renderFrame(t) -> canvas pixels -> ffmpeg
 * This file keeps the same contract but replaces the browser with:
 *   • skia-canvas   (Canvas2D implementation, native Skia, understands WOFF fonts)
 *   • tiny shims for document / location / Image / FontFace / URLSearchParams
 *   • the upstream JS files are eval'ed in global scope, in clip.html order
 *
 * Usage
 *   node huashu-run.js --spec examples/t3_finance_chart.json --out ../out/finance.mp4
 *   node huashu-run.js --spec ... --gif ../out/finance.gif [--fps 12] [--width 960]
 *   node huashu-run.js --film demos/y1_kurzgesagt --out ../out/y1.mp4
 *   node huashu-run.js --solo 09_postimp --stills 0.3,1.2 --out ../out/stills
 *   node huashu-run.js --spec ... --png 1.5,3      # just stills
 *
 * Needs:  npm i skia-canvas        (and any ffmpeg binary for mp4/gif)
 */
'use strict';
const fs = require('fs');
const path = require('path');
const { spawn, spawnSync } = require('child_process');

const ENGINE = __dirname;
const argv = process.argv.slice(2);
const opt = (name, def) => { const i = argv.indexOf('--' + name); return i < 0 ? def : (argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[i + 1] : true); };
const has = name => argv.includes('--' + name);

let skia;
try { skia = require('skia-canvas'); }
catch (e) {
  // fall back to the huashu/ package folder (run from scripts/engine without NODE_PATH)
  try { skia = require(require('path').resolve(__dirname, '../../node_modules/skia-canvas')); } catch (e2) {}
  console.error('missing dependency: skia-canvas\n  cd ' + path.resolve(ENGINE, '../..') + ' && npm i');
  process.exit(3);
}
const { Canvas, FontLibrary, Path2D: SkPath2D } = skia;

// ---------------------------------------------------------------- canvas registry
// document.createElement('canvas') in the libs must return something getContext works on.
const canvases = [];
function makeCanvas(w = 300, h = 150) {
  const cv = new Canvas(w, h);
  cv._ctx = cv.getContext('2d');
  // libs use cv.width / cv.height setters freely — skia-canvas supports that.
  canvases.push(cv);
  return cv;
}

// ---------------------------------------------------------------- shims
global.window = global;
global.self = global;
global.document = {
  createElement(tag) { if (tag === 'canvas') return makeCanvas(); return { style: {}, appendChild() {}, setAttribute() {} }; },
  createElementNS(_ns, tag) { return this.createElement(tag); },
  getElementById(id) { return docs[id] || (docs[id] = { style: {}, width: 1920, height: 1080, getContext() { return null; }, addEventListener() {}, appendChild() {} }); },
  body: { classList: { add() {}, remove() {} }, appendChild() {} },
  addEventListener() {}, removeEventListener() {},
  fonts: { ready: Promise.resolve(), add() {}, delete() {}, has: () => false, load: () => Promise.resolve([]) },
  querySelector() { return null; }, querySelectorAll() { return []; },
};
const docs = {};
function setCanvas(id, cv) { const el = docs[id] || (docs[id] = {}); Object.assign(el, { width: cv.width, height: cv.height, getContext: () => cv.getContext('2d') }); }

global.location = { search: '', href: 'http://localhost/clip.html', origin: 'http://localhost' };
try { global.navigator = { userAgent: 'node-skia', language: 'en' }; } catch (e) { /* node >=21: getter-only */ }
global.performance = global.performance || { now: () => Date.now() };
global.requestAnimationFrame = cb => setTimeout(() => cb(Date.now()), 16);
global.cancelAnimationFrame = id => clearTimeout(id);

global.FontFace = class FontFace {
  constructor(family, url) { this.family = family; this.url = String(url).replace(/^url\((.*)\)$/, '$1'); this.status = 'unloaded'; }
  async load() {
    const abs = path.resolve(ENGINE, this.url);
    try { FontLibrary.use(this.family, [abs]); this.status = 'loaded'; } catch (e) { this.status = 'error'; }
    return this;
  }
};
global.Path2D = SkPath2D;
global.DOMMatrix = skia.DOMMatrix;
global.DOMPoint = skia.DOMPoint;
global.DOMRect = skia.DOMRect;
global.ImageData = skia.ImageData;
global.HTMLVideoElement = class HTMLVideoElement {};
global.HTMLImageElement = class HTMLImageElement {};
global.HTMLCanvasElement = class HTMLCanvasElement {};
global.CanvasPattern = skia.CanvasPattern;

const pendingImages = [];
global.Image = class Image {
  constructor() { this._src = ''; this.width = 0; this.height = 0; this.complete = false;
    this.onload = null; this.onerror = null;
    this._p = new Promise((res, rej) => { this._res = res; this._rej = rej; });
    pendingImages.push(this._p.catch(() => {})); }
  set src(v) {
    this._src = v;
    const abs = /^(data:|https?:|file:)/.test(v) ? v : path.resolve(ENGINE, v);
    const im = new Canvas(1, 1);
    skia.loadImage(abs).then(img => {
      this._img = img; this.width = img.width; this.height = img.height; this.complete = true;
      this._res(this); if (this.onload) this.onload();
    }).catch(e => { this._rej(e); if (this.onerror) this.onerror(e); });
  }
  get src() { return this._src; }
  // drawImage(this) must work: proxy the decoded skia picture through a canvas of the same size
  get _drawable() { if (!this._dc) { const c = new Canvas(this._img.width, this._img.height); c.getContext('2d').drawImage(this._img, 0, 0); this._dc = c; } return this._dc; }
  decode() { return this._p; }
};

// cmap 解码：Node 的 Response/Blob/DecompressionStream 组合在这条路径上不稳，直接给一个能用的流
global.URLSearchParams = global.URLSearchParams || require('url').URLSearchParams;
global.XMLHttpRequest = class XMLHttpRequest {
  open(_m, url) { this.url = url; }
  send() { this.responseText = fs.readFileSync(path.resolve(ENGINE, this.url), 'utf8'); this.status = 200; }
};
global.fetch = async url => {
  const p = path.resolve(ENGINE, String(url));
  const buf = fs.readFileSync(p);
  return {
    arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength),
    json: async () => JSON.parse(buf.toString('utf8')),
    stream: () => ({ pipeThrough: () => ({ getReader: () => { let done = false; return { read: async () => done ? { done: true } : (done = true, { done: false, value: buf }) }; } }) }),
  };
};

// canvas filter (skia-canvas has no ctx.filter) — parsed but ignored for now; blur-heavy grammars degrade gracefully
const P = skia.CanvasRenderingContext2D && skia.CanvasRenderingContext2D.prototype;
if (P) {
  if (!('filter' in P)) Object.defineProperty(P, 'filter', { get() { return this.__filter || 'none'; }, set(v) { this.__filter = v; }, configurable: true });
  if (!('letterSpacing' in P)) Object.defineProperty(P, 'letterSpacing', { get() { return (this.__ls || 0) + 'px'; }, set(v) { this.__ls = parseFloat(v) || 0; }, configurable: true });
  if (!P.roundRect) P.roundRect = function (x, y, w, h, r) { const rr = Math.min(typeof r === 'number' ? r : (r && r[0]) || 0, w / 2, h / 2); this.moveTo(x + rr, y); this.arcTo(x + w, y, x + w, y + h, rr); this.arcTo(x + w, y + h, x, y + h, rr); this.arcTo(x, y + h, x, y, rr); this.arcTo(x, y, x + w, y, rr); this.closePath(); };
  if (!P.reset) P.reset = function () { this.setTransform(1, 0, 0, 1, 0, 0); };
}

// drawImage(ourImage) → draw its decoded canvas
const origDrawImage = P && P.drawImage;
if (origDrawImage) P.drawImage = function (img, ...rest) {
  if (img && img._drawable) img = img._drawable;
  if (img && img._img) img = img.__dc || img._drawable;
  return origDrawImage.call(this, img, ...rest);
};

// spec asset paths (cue.image / cue.frames / data.image / data.character) → absolute
function localizeAssets(spec, base) {
  const fix = p => (p && !/^(data:|https?:|\/|[A-Za-z]:[\\/])/.test(p) ? path.resolve(base, p) : p);
  for (const q of spec.cues || []) {
    if (q.image) q.image = fix(q.image);
    if (Array.isArray(q.frames)) q.frames = q.frames.map(fix);
    else if (typeof q.frames === 'string') q.frames = fs.readdirSync(fix(q.frames)).filter(f => /\.(png|jpe?g|webp)$/i.test(f)).sort().map(f => path.join(fix(q.frames), f));
  }
  const d = spec.data || {};
  if (d.image) d.image = fix(d.image);
  const ch = d.character;
  if (ch) {
    if (typeof ch === 'string') spec.data.character = ch = { dir: fix(ch) };
    if (ch.frames && typeof ch.frames === 'object' && !Array.isArray(ch.frames)) for (const k in ch.frames) ch.frames[k] = fix(ch.frames[k]);
    else if (ch.dir) {
      const dir = ch.dir; ch.frames = {};
      for (const f of fs.readdirSync(dir)) { const m = /\.(png|jpe?g|webp)$/i.exec(f); if (m) ch.frames[path.basename(f, m[0])] = path.join(dir, f); }
    }
  }
}

// ---------------------------------------------------------------- load engine files
function load(rel) {
  const code = fs.readFileSync(path.resolve(ENGINE, rel), 'utf8');
  (0, eval)(code + '\n//# sourceURL=' + rel);
}
const CLIP_LIBS = ['lib/fonts.js', 'lib/util.js', 'lib/paint.js', 'lib/palettes.js', 'lib/kit.js', 'lib/motion.js', 'lib/camera.js',
  'lib/diagram.js', 'lib/typo.js', 'lib/chart.js', 'lib/ui.js', 'lib/collage.js', 'lib/media.js', 'lib/toon.js', 'lib/finish.js'];
const FILM_LIBS = ['lib/fonts.js', 'lib/util.js', 'lib/paint.js', 'lib/brush.js', 'lib/render.js', 'lib/post.js', 'lib/rig.js', 'lib/rig_huashu.js',
  'lib/kit.js', 'lib/medium.js', 'lib/motion.js', 'lib/camera.js', 'lib/diagram.js', 'lib/typo.js', 'lib/chart.js', 'lib/ui.js', 'lib/collage.js', 'lib/media.js', 'lib/toon.js'];

(async () => {
  const specPath = opt('spec');
  const film = opt('film');
  const solo = opt('solo');
  const stills = opt('stills');
  const pngAt = opt('png');
  const outPath = opt('out');
  const gifPath = opt('gif');

  let spec = null, T0 = 0;
  let W = 1920, H = 1080, FPS = 30, DUR = 10;

  if (specPath) {
    spec = JSON.parse(fs.readFileSync(path.resolve(specPath), 'utf8'));
    // same job as engine/spec_assets.py: asset paths inside the spec are relative to the spec file
    localizeAssets(spec, path.dirname(path.resolve(specPath)));
    W = +opt('width', spec.width || 1920); H = +opt('height', spec.height || 1080);
    FPS = +opt('fps', spec.fps || 30); DUR = +spec.duration;
    for (const f of CLIP_LIBS) load(f);
    global.CLIP_SPEC = spec;
    global.location.search = '?render=1';
    const cv = makeCanvas(W, H); setCanvas('c', cv);
    load('clip.js');
  } else {
    if (!film && !solo) { console.error('need --spec <json> or --film <name> or --solo <sceneId>'); process.exit(2); }
    for (const f of FILM_LIBS) load(f);
    // index.html chooses eras.js / eras_<film>.js / demos/<film>/eras.js
    let erasFile = 'eras.js';
    if (film && /^demos\/[a-z0-9_]+$/.test(film)) erasFile = `${film}/eras.js`;
    else if (film && /^[a-z0-9_]+$/.test(film)) erasFile = `eras_${film}.js`;
    if (opt('width')) { W = +opt('width'); H = +opt('height', Math.round(W * 9 / 16)); }
    global.FILM_SIZE = [W, H];
    const cv = makeCanvas(W, H); setCanvas('c', cv);
    global.location.search = '?render=1';
    if (opt('style')) { const st = String(opt('style')); load('demos/skysnap/styles.js'); global.__STYLE = st; }
    load(erasFile);
    load('transitions.js');
    load('scenes/index.js');
    load('engine.js');
  }

  // boot() in clip.js / engine.js is async: wait for __ready
  const t0 = Date.now();
  await new Promise((res, rej) => {
    const iv = setInterval(() => {
      if (global.__bootFailed) { clearInterval(iv); rej(new Error('BOOT FAILED\n' + global.__bootFailed)); }
      else if (global.__ready) { clearInterval(iv); res(); }
      else if (Date.now() - t0 > 120000) { clearInterval(iv); rej(new Error('timeout waiting for __ready')); }
    }, 50);
  });
  await Promise.all(pendingImages);
  if (spec) { DUR = spec.duration; FPS = +opt('fps', spec.fps || 30); }
  else { const from = +opt('from', 0), to = +opt('to', global.__total); T0 = from; DUR = to - from; if (opt('fps')) FPS = +opt('fps'); }
  console.log(`[run] ready  ${W}x${H} @${FPS}fps  dur=${DUR}s  ${spec ? 'grammar=' + spec.grammar : (solo ? 'solo=' + solo : 'film=' + (film || 'eras.js'))}`);

  const cv = docs['c'] && docs['c'].__cv;
  // the canvas handed to the engine:
  const canvas = canvases[0];

  const grab = t => {
    if (spec) global.renderFrame(t);
    else if (T0) { if (solo) global.renderSolo(solo, T0 + t, { counter: !has('no-counter') }); else global.renderFrame(T0 + t); }
    else if (solo) global.renderSolo(solo, t, { counter: !has('no-counter') });
    else global.renderFrame(t);
    return canvas;
  };

  const wantStills = stills || pngAt;
  if (wantStills) {
    const list = String(stills || pngAt).split(',').map(Number);
    const dir = outPath || 'out';
    fs.mkdirSync(dir, { recursive: true });
    for (const t of list) {
      const c = grab(t);
      const file = path.join(dir, `t${t.toFixed(2).padStart(6, '0')}.png`);
      await writePng(c, file);
      console.log('png ->', file);
    }
    return;
  }

  // ---------------- frames -> mp4 / gif
  const fps = FPS;
  const frames = Math.max(1, Math.round(DUR * fps));
  const ff = findFfmpeg();
  if (!ff) { console.error('no ffmpeg found (set FFMPEG=/path/to/ffmpeg)'); process.exit(3); }

  const target = gifPath || outPath || 'out/clip.mp4';
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const isGif = /\.gif$/i.test(target);
  const scaleW = +opt('gif-width', isGif ? 800 : 0);

  const args = isGif
    ? ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(Math.min(fps, 15)), '-c:v', 'png', '-i', '-',
       '-vf', `fps=${Math.min(fps, 15)},scale=${scaleW}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=192[p];[b][p]paletteuse=dither=bayer`, target]
    : ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'png', '-i', '-',
       '-c:v', 'libx264', '-preset', 'medium', '-crf', String(opt('crf', 20)), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', target];
  const proc = spawn(ff, args, { stdio: ['pipe', 'inherit', 'inherit'] });

  const step = isGif ? Math.max(1, Math.round(fps / Math.min(fps, 15))) : 1;
  const write = buf => new Promise(r => { if (proc.stdin.write(buf)) r(); else proc.stdin.once('drain', r); });
  for (let i = 0; i < frames; i += step) {
    const c = grab(i / fps);
    await write(await pngBuffer(c));
    if (i % (fps * 2) === 0) process.stderr.write(`\r  frame ${i}/${frames}`);
  }
  process.stderr.write('\n');
  proc.stdin.end();
  await new Promise((res, rej) => proc.on('close', code => (code ? rej(new Error('ffmpeg exit ' + code)) : res())));
  console.log('video ->', target);
})().catch(e => { console.error(e.stack || e); process.exit(1); });

function pngBuffer(canvas) { return canvas.toBuffer('png'); }
async function writePng(canvas, file) { fs.writeFileSync(file, await pngBuffer(canvas)); }

function findFfmpeg() {
  if (process.env.FFMPEG) return process.env.FFMPEG;
  const w = spawnSync('which', ['ffmpeg']).stdout.toString().trim();
  if (w) return w;
  const guess = '/tmp/venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2';
  return fs.existsSync(guess) ? guess : null;
}
