// SKYSNAP · 风格层
// 一部电影（skysnap.js 画出的世界）→ 每种画风只是把这一帧「重画」一遍。
// 相机、剪影、时间轴全共用，所以 35 个版本是同一部片子的不同画法，不是 35 支片子。
//
//   node huashu-run.js --film demos/skysnap --style vangogh --out x.mp4
//
// 规则：风格层不直接毁掉底稿，而是把重画结果按 alpha 盖回去（多数 0.85~0.95），
// 这样再重的笔法也还看得清剧情。

(() => {
  const S = window.STYLE_FX = window.STYLE_FX || {};
  const P = window.PAINT;
  // PAINT 的画笔（pixelate/mosaic/halftone…）都按当前舞台尺寸取像素，所以 buffer 也要用舞台尺寸
  const stageW = () => (window.STAGE && window.STAGE.W) || (window.__size && window.__size[0]) || 1920;
  const stageH = () => (window.STAGE && window.STAGE.H) || (window.__size && window.__size[1]) || 1080;
  let tNow = 0;

  // ---------------------------------------------------------------- 基础
  // 当前帧 → 1920×1080 的 scratch（P.* 的笔法都按这个尺寸取像素）
  const grab = (g, W, H, key) => {
    const c = P.scratch('g_' + key), x = c.getContext('2d');
    x.clearRect(0, 0, W, H); x.drawImage(g.canvas, 0, 0, W, H);
    return c;
  };
  const buf = (key, W, H) => { const c = P.scratch('b_' + key); const x = c.getContext('2d'); x.clearRect(0, 0, W, H); return x; };

  // 把重画结果盖回主画布；keep = 底稿保留多少（0 = 完全用重画）
  const commit = (g, out, alpha = 0.9) => {
    g.save(); g.globalAlpha = 1; g.drawImage(out.canvas || out, 0, 0); g.globalAlpha = alpha; g.restore();
  };
  // 重画 → 按输出画布尺寸贴回（out canvas 可能是 1280×720 等）
  const stylize = (g, key, alpha, fn) => {           // 重画在 1920×1080 的 buffer 上，再缩放贴回实际画布
    const W = stageW(), H = stageH();
    const src = grab(g, W, H, key);
    const o = buf(key, W, H);
    o.save(); fn(o, src); o.restore();
    g.save(); g.globalAlpha = alpha; g.drawImage(o.canvas, 0, 0, W, H, 0, 0, W, H); g.restore();
  };

  const posterize = (c, W, H, steps = 6, tint = null, gamma = 1) => {
    const im = c.getImageData(0, 0, W, H), d = im.data, q = 255 / (steps - 1);
    const T = tint ? P.hex(tint) : null;
    for (let i = 0; i < d.length; i += 4) {
      let r = d[i], gq = d[i + 1], b = d[i + 2];
      if (gamma !== 1) { const k = v => Math.pow(v / 255, gamma) * 255; r = k(r); gq = k(gq); b = k(b); }
      r = Math.round(r / q) * q; gq = Math.round(gq / q) * q; b = Math.round(b / q) * q;
      if (T) { const L = (r * .3 + gq * .59 + b * .11) / 255 * 1.35; r = T[0] * L; gq = T[1] * L; b = T[2] * L; }
      d[i] = r > 255 ? 255 : r; d[i + 1] = gq > 255 ? 255 : gq; d[i + 2] = b > 255 ? 255 : b;
    }
    c.putImageData(im, 0, 0);
  };
  const mono = (c, W, H, thresh = 0.42, ink = '#0b0a10', paper = '#f4eee0', soft = 0.08) => {
    const im = c.getImageData(0, 0, W, H), d = im.data, I = P.hex(ink), Pp = P.hex(paper);
    for (let i = 0; i < d.length; i += 4) {
      const L = (d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11) / 255;
      const k = Math.max(0, Math.min(1, (L - thresh) / soft + 0.5));
      d[i] = I[0] + (Pp[0] - I[0]) * k; d[i + 1] = I[1] + (Pp[1] - I[1]) * k; d[i + 2] = I[2] + (Pp[2] - I[2]) * k;
    }
    c.putImageData(im, 0, 0);
  };
  const paperTex = (c, W, H, key, opt = {}) => {
    const t = P.texture(key, '#b9a88c', { scale: 0.004, amt: 24, grain: 14, dark: '#5b4a33', seed: 7, ...opt });
    c.save(); c.globalCompositeOperation = 'soft-light'; c.globalAlpha = 0.45; c.drawImage(t, 0, 0, W, H); c.restore();
  };
  const grain = (c, key, density = 0.05, alpha = 0.2) => {
    const W = stageW(), H = stageH();
    const t = P.grain(key, density, [0, 0, 0], alpha);
    c.save(); c.globalCompositeOperation = 'multiply'; c.drawImage(t, 0, 0, W, H, 0, 0, W, H); c.restore();
  };
  const vign = (c, a = 0.4) => P.vignette(c, { col: `rgba(0,0,0,${a})` });
  const keepDark = (c, src, a = 0.6) => {                    // 用底稿把重画的亮底压回去
    c.save(); c.globalCompositeOperation = 'multiply'; c.globalAlpha = a; c.drawImage(src, 0, 0); c.restore();
  };
  const swatch = (hexes, mix) => { const f = P.swatch(hexes, mix); return (px, py, col, r) => f(col, r); };

  // 只把「暗部」画成墨线/笔触，亮部留白（结构清楚，不会糊）
  const inkEdges = (c, W, H, { col = 'rgba(12,10,14,.8)', step = 4, thresh = 34, lw = 2 } = {}) => {
    const im = c.getImageData(0, 0, W, H), d = im.data;
    const L = (x, y) => { const i = ((y | 0) * W + (x | 0)) * 4; return d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11; };
    const o = buf('edges' + Math.round(lw * 10), W, H);
    o.clearRect(0, 0, W, H); o.strokeStyle = col; o.lineWidth = lw; o.lineCap = 'round'; o.beginPath();
    for (let y = step; y < H - step; y += step) for (let x = step; x < W - step; x += step)
      if (Math.abs(L(x, y) - L(x + step, y)) > thresh || Math.abs(L(x, y) - L(x, y + step)) > thresh) { o.moveTo(x, y); o.lineTo(x + 1, y + 1); }
    o.stroke();
    c.drawImage(o.canvas, 0, 0);
  };

  // ================================================================ 风格
  // 1 · 梵高：流场厚笔触，天空打旋、地面横推
  S.vangogh = (g, lt, t) => stylize(g, 'vg', 0.93, (o, src) => {
    const W = stageW(), H = stageH();
    const ang = (x, y) => {
      if (y > H * 0.8) return -0.06 + Math.sin(x * 0.002) * 0.15;
      const dx = x - W * 0.5, dy = y - H * 0.44, r = Math.hypot(dx, dy) + 1;
      return Math.atan2(dy, dx) + Math.PI / 2 + (300 / r) * 2.4;
    };
    P.strokes(o, src, { cell: 10, len: 24, width: 9, angle: ang, seed: 4, t, boil: 6, outline: 0.42, outlineCol: [26, 24, 62], jitterCol: 22,
      palette: swatch(['#2b3a8c', '#4a6fd4', '#8fb4ff', '#f2c53d', '#e88b2e', '#1b2246'], 0.5) });
    vign(o, 0.3);
  });

  // 2 · 印象派：短笔触、蓝紫阴影
  S.impressionism = (g, lt, t) => stylize(g, 'imp', 0.9, (o, src) => {
    const W = stageW(), H = stageH();
    P.dabs(o, src, { cell: 7, size: 6, seed: 3, t, boil: 10, angle: -0.5, shift: 24 });
    o.save(); o.globalCompositeOperation = 'soft-light'; o.fillStyle = 'rgba(90,110,200,.3)'; o.fillRect(0, 0, W, H); o.restore();
  });

  // 3 · 修拉点彩：等大纯色点，视觉混色
  S.seurat = (g, lt, t) => stylize(g, 'seu', 0.88, (o, src) => {
    const W = stageW(), H = stageH();
    P.pointillism(o, src, { pal: ['#161d44', '#2b4292', '#5478cf', '#8fb0e6', '#d8b24a', '#c06a28', '#efe6d2', '#0b0d1c'],
      pitch: 6, rad: 2.4, t, fps: 6, bleed: 40, white: 6, dark: 7 });
    keepDark(o, src, 0.45);
  });

  // 4 · 罗马马赛克
  S.mosaic = (g, lt, t) => stylize(g, 'mos', 0.92, (o, src) => {
    const W = stageW(), H = stageH();
    P.mosaic(o, src, { tile: 10, grout: '#1c1814', seed: 5, jitter: 0.16 });
    keepDark(o, src, 0.7);
    vign(o, 0.3);
  });

  // 5 · 本戴网点（波普印刷）
  S.halftone = (g, lt, t) => stylize(g, 'hal', 0.9, (o, src) => {
    const W = stageW(), H = stageH();
    P.halftone(o, src, { cell: 10, paper: '#f7efdc', seed: 6 });
    keepDark(o, src, 0.82);
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(240,200,90,.16)'; o.fillRect(0, 0, W, H); o.restore();
  });

  // 6 · 8-bit 像素 + 固定色板
  S['8bit'] = (g, lt, t) => stylize(g, 'px', 1, (o, src) => {
    P.pixelate(o, src, { size: 8, palette: ['#05060f', '#101a3a', '#22336b', '#4f7fd8', '#8fd4ff', '#ffd166', '#ff7a2b', '#ff3d3d', '#f7f3e6'] });
  });

  // 7 · 立体主义：三角切面
  S.cubism = (g, lt, t) => stylize(g, 'cub', 0.92, (o, src) => {
    const W = stageW(), H = stageH();
    P.facets(o, src, { nx: 30, ny: 17, seed: 9, t, shiftAmt: 22, edge: 'rgba(22,18,28,.45)' });
  });

  // 8 · 水墨：宣纸底 + 焦墨笔 + 淡墨晕
  S.ink = (g, lt, t) => stylize(g, 'ink', 0.95, (o, src) => {
    const W = stageW(), H = stageH();
    o.drawImage(src, 0, 0);
    P.fade(o, { sat: 0.9 });
    o.save(); o.globalCompositeOperation = 'screen'; o.fillStyle = 'rgba(246,241,229,.66)'; o.fillRect(0, 0, W, H); o.restore();
    posterize(o, W, H, 5);
    P.strokes(o, src, { cell: 18, len: 46, width: 20, angle: (x, y) => Math.PI / 2 + Math.sin(x * 0.0026) * 0.5,
      seed: 11, t, boil: 3, outline: 0, jitterCol: 6,
      palette: (px, py, col, r) => { const L = (col[0] * .3 + col[1] * .59 + col[2] * .11) / 255; return L < 0.30 ? [24, 22, 26] : (r() < 0.25 ? [206, 200, 188] : null); } });
    inkEdges(o, W, H, { col: 'rgba(30,26,30,.45)', step: 5, thresh: 40, lw: 1.6 });
    paperTex(o, W, H, 'inkpaper', { amt: 12, grain: 8 });
  });

  // 9 · 哥特手抄本：羊皮纸 + 重勾线 + 土色板
  S.gothic = (g, lt, t) => stylize(g, 'got', 0.94, (o, src) => {
    const W = stageW(), H = stageH();
    P.strokes(o, src, { cell: 13, len: 20, width: 12, seed: 21, t, boil: 0, outline: 0.9, outlineCol: [32, 24, 18], jitterCol: 10,
      palette: swatch(['#8f2f2a', '#2c4a7a', '#c9a227', '#4a6b3a', '#e8dcc0', '#5a4632', '#1a1614'], 0.34) });
    posterize(o, W, H, 6);
    paperTex(o, W, H, 'gotpaper', { amt: 26, grain: 16 });
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(190,160,100,.18)'; o.fillRect(0, 0, W, H); o.restore();
    if (P.craquelure) { const cr = P.craquelure('gotcr'); o.save(); o.globalCompositeOperation = 'multiply'; o.globalAlpha = 0.5; o.drawImage(cr, 0, 0, W, H, 0, 0, W, H); o.restore(); }
    vign(o, 0.36);
  });

  // 10 · 皮影戏：高对比剪影 + 暖黄灯
  S.shadowpuppet = (g, lt, t) => stylize(g, 'sp', 0.96, (o, src) => {
    const W = stageW(), H = stageH();
    mono(o, W, H, 0.34, '#2a0f06', '#f3bd5e', 0.14);
    const cx = W * 0.5, cy = H * 0.5;
    const gr = o.createRadialGradient(cx, cy, 90, cx, cy, W * 0.6);
    gr.addColorStop(0, 'rgba(255,220,140,.18)'); gr.addColorStop(0.55, 'rgba(210,125,45,.26)'); gr.addColorStop(1, 'rgba(52,14,4,.8)');
    o.fillStyle = gr; o.fillRect(0, 0, W, H);
    paperTex(o, W, H, 'sppaper', { amt: 18, grain: 12 });
  });

  // 11 · 蒸汽波：品红/青 + 扫描线 + 网格
  S.vaporwave = (g, lt, t) => stylize(g, 'vw', 0.95, (o, src) => {
    const W = stageW(), H = stageH();
    o.drawImage(src, -4, 0, W, H); o.save(); o.globalAlpha = 0.38; o.globalCompositeOperation = 'screen'; o.drawImage(src, 4, 0, W, H); o.restore();
    posterize(o, W, H, 8);
    o.save(); o.globalCompositeOperation = 'overlay';
    o.fillStyle = 'rgba(255,60,180,.28)'; o.fillRect(0, 0, W, H * 0.6);
    o.fillStyle = 'rgba(40,220,255,.24)'; o.fillRect(0, H * 0.52, W, H * 0.48); o.restore();
    o.save(); o.globalCompositeOperation = 'multiply';
    for (let y = 0; y < H; y += 4) { o.fillStyle = 'rgba(255,255,255,.82)'; o.fillRect(0, y, W, 1.4); } o.restore();
    o.save(); o.strokeStyle = 'rgba(255,90,210,.3)'; o.lineWidth = 2;
    for (let i = 0; i < 12; i++) { const y = H * 0.74 + Math.pow(i / 12, 2) * H * 0.28; o.beginPath(); o.moveTo(0, y); o.lineTo(W, y); o.stroke(); }
    for (let i = -10; i <= 10; i++) { o.beginPath(); o.moveTo(W / 2 + i * 26, H * 0.74); o.lineTo(W / 2 + i * 300, H); o.stroke(); }
    o.restore();
    vign(o, 0.34);
  });

  // 12 · 吉卜力水彩：柔笔 + 暖光
  S.ghibli = (g, lt, t) => stylize(g, 'gh', 0.9, (o, src) => {
    const W = stageW(), H = stageH();
    P.strokes(o, src, { cell: 6, len: 11, width: 7, angle: (x, y) => Math.sin(x * 0.0018 + y * 0.001) * 0.7,
      seed: 31, t, boil: 8, outline: 0.1, jitterCol: 12,
      palette: swatch(['#a9d7f2', '#f7e2b0', '#8fc9a0', '#e6a76a', '#c9d9ee', '#2c3f7a'], 0.4) });
    o.save(); o.globalCompositeOperation = 'screen';
    const gr = o.createRadialGradient(W * 0.72, H * 0.2, 40, W * 0.72, H * 0.2, W * 0.5);
    gr.addColorStop(0, 'rgba(255,244,200,.24)'); gr.addColorStop(1, 'rgba(255,220,150,0)');
    o.fillStyle = gr; o.fillRect(0, 0, W, H); o.restore();
    P.bloom(o, { alpha: 0.3, blur: 5 });
  });

  // 13 · Kirby 漫画：重黑块 + 放射线 + 高饱和
  S.kirby = (g, lt, t) => stylize(g, 'kb', 0.95, (o, src) => {
    const W = stageW(), H = stageH();
    posterize(o, W, H, 4);
    inkEdges(o, W, H, { col: 'rgba(6,4,8,.9)', step: 4, thresh: 28, lw: 2.4 });
    o.save(); o.globalAlpha = 0.13; o.strokeStyle = '#fff'; o.lineWidth = 2;
    for (let i = 0; i < 80; i++) {
      const a = i / 80 * Math.PI * 2 + t * 0.08, r0 = 620 + (i % 7) * 60;
      o.beginPath(); o.moveTo(W / 2 + Math.cos(a) * r0, H / 2 + Math.sin(a) * r0 * 0.7);
      o.lineTo(W / 2 + Math.cos(a) * 1600, H / 2 + Math.sin(a) * 1600); o.stroke();
    }
    o.restore();
  });

  // 14 · 哈林涂鸦：平涂亮色 + 粗黑线 + 光晕
  S.haring = (g, lt, t) => stylize(g, 'hr', 0.95, (o, src) => {
    const W = stageW(), H = stageH();
    posterize(o, W, H, 5);
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(255,222,70,.2)'; o.fillRect(0, 0, W, H); o.restore();
    inkEdges(o, W, H, { col: 'rgba(8,6,10,.95)', step: 5, thresh: 20, lw: 3.6 });
    o.save(); o.strokeStyle = 'rgba(0,0,0,.5)'; o.lineWidth = 5;
    for (let i = 0; i < 16; i++) {
      const a = i / 16 * Math.PI * 2;
      o.beginPath(); o.moveTo(W * 0.7 + Math.cos(a) * 140, H * 0.5 + Math.sin(a) * 140);
      o.lineTo(W * 0.7 + Math.cos(a) * 250, H * 0.5 + Math.sin(a) * 250); o.stroke();
    }
    o.restore();
  });

  // 15 · 光追 CGI：辉光 + 光斑（底片本身已是 3D 感）
  S.raytrace = (g, lt, t) => {
    const W = stageW(), H = stageH();
    P.bloom(g, { alpha: 0.5, blur: 7 });
    P.lensFlare(g, [W * 0.62, H * 0.34], t, { core: 110 });
    stylize(g, 'rt', 0.6, (o, src) => { posterize(o, W, H, 24); });
  };

  // 16 · 新海诚：高饱和 + 体积光 + 青橙
  S.shinkai = (g, lt, t) => {
    const W = stageW(), H = stageH();
    P.bloom(g, { alpha: 0.55, blur: 8 });
    P.lensFlare(g, [W * 0.3, H * 0.26], t, { core: 120 });
    stylize(g, 'sk', 0.9, (o, src) => {
      o.save(); o.globalCompositeOperation = 'screen';
      o.fillStyle = 'rgba(80,140,255,.10)'; o.fillRect(0, 0, W, H);
      o.fillStyle = 'rgba(255,160,90,.10)'; o.fillRect(0, H * 0.55, W, H * 0.45); o.restore();
      posterize(o, W, H, 20);
    });
  };

  // 17 · 黑白默片
  S.noir = (g, lt, t) => stylize(g, 'noir', 1, (o, src) => {
    const W = stageW(), H = stageH();
    mono(o, W, H, 0.46, '#0a0a0c', '#eae7df', 0.6);
    posterize(o, W, H, 10);
    grain(o, 'noirg' + (Math.floor(t * 12) % 3), 0.08, 0.22, W, H);
    vign(o, 0.46);
  });

  // 18 · 蓝图（工程制图）
  S.blueprint = (g, lt, t) => stylize(g, 'bp', 1, (o, src) => {
    const W = stageW(), H = stageH();
    mono(o, W, H, 0.30, '#0d2a54', '#dcecff', 0.2);
    inkEdges(o, W, H, { col: 'rgba(220,236,255,.4)', step: 4, thresh: 30, lw: 1.3 });
    o.save(); o.strokeStyle = 'rgba(220,236,255,.13)'; o.lineWidth = 1;
    for (let x = 0; x < W; x += 60) { o.beginPath(); o.moveTo(x, 0); o.lineTo(x, H); o.stroke(); }
    for (let y = 0; y < H; y += 60) { o.beginPath(); o.moveTo(0, y); o.lineTo(W, y); o.stroke(); }
    o.restore();
  });

  // 19 · 版画 / 木刻：两色 + 粗刀刻线
  S.woodcut = (g, lt, t) => stylize(g, 'wc', 1, (o, src) => {
    const W = stageW(), H = stageH();
    mono(o, W, H, 0.46, '#100c0a', '#f0e5cd', 0.10);
    o.save(); o.globalCompositeOperation = 'multiply'; o.strokeStyle = 'rgba(20,16,14,.5)'; o.lineWidth = 2;
    for (let i = 0; i < 90; i++) {
      const y = i * 12 + 4; o.beginPath(); o.moveTo(0, y + Math.sin(i) * 3); o.lineTo(W, y + Math.cos(i * 1.7) * 3); o.stroke();
    }
    o.restore();
    paperTex(o, W, H, 'wcpaper', { amt: 20, grain: 14 });
  });

  // 20 · 铜版画 / 伦勃朗明暗：整幅压暗，只留中间一束光
  S.rembrandt = (g, lt, t) => stylize(g, 'rb', 1, (o, src) => {
    const W = stageW(), H = stageH();
    P.fade(o, { sat: 0.55 });
    const gr = o.createRadialGradient(W * 0.3, H * 0.22, 60, W * 0.3, H * 0.22, W * 0.72);
    gr.addColorStop(0, 'rgba(255,230,180,.10)'); gr.addColorStop(0.45, 'rgba(20,16,10,.45)'); gr.addColorStop(1, 'rgba(4,3,2,.92)');
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = gr; o.fillRect(0, 0, W, H); o.restore();
    o.save(); o.globalCompositeOperation = 'screen'; o.fillStyle = gr; o.globalAlpha = 0.35; o.fillRect(0, 0, W, H); o.restore();
    grain(o, 'rbg', 0.05, 0.18, W, H);
  });

  // 21 · 波普（Lichtenstein）：网点 + 粗黑描边 + 原色
  S.pop = (g, lt, t) => stylize(g, 'pop', 0.94, (o, src) => {
    const W = stageW(), H = stageH();
    P.halftone(o, src, { cell: 14, paper: '#fffdf5', seed: 8 });
    keepDark(o, src, 0.8);
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(255,60,60,.14)'; o.fillRect(0, 0, W, H); o.restore();
    inkEdges(o, W, H, { col: 'rgba(12,8,10,.9)', step: 6, thresh: 26, lw: 3 });
  });

  // 22 · 构成主义 / 宣传海报：红黑白斜切
  S.constructivism = (g, lt, t) => stylize(g, 'con', 0.95, (o, src) => {
    const W = stageW(), H = stageH();
    mono(o, W, H, 0.36, '#181414', '#e9dfc8', 0.3);
    posterize(o, W, H, 4, '#d8cfae');
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(200,30,26,.55)';
    o.beginPath(); o.moveTo(W * 0.55, 0); o.lineTo(W, 0); o.lineTo(W, H * 0.62); o.lineTo(W * 0.34, H * 0.9); o.closePath(); o.fill(); o.restore();
    o.save(); o.strokeStyle = 'rgba(16,12,12,.85)'; o.lineWidth = 10;
    o.beginPath(); o.moveTo(0, H * 0.72); o.lineTo(W * 0.62, H * 0.30); o.stroke(); o.restore();
  });

  // 23 · 包豪斯：几何色块 + 网格
  S.bauhaus = (g, lt, t) => stylize(g, 'bh', 0.9, (o, src) => {
    const W = stageW(), H = stageH();
    posterize(o, W, H, 5);
    o.save(); o.globalCompositeOperation = 'multiply';
    o.fillStyle = 'rgba(230,80,50,.22)'; o.fillRect(0, 0, W * 0.32, H);
    o.fillStyle = 'rgba(40,90,190,.22)'; o.fillRect(W * 0.68, 0, W * 0.32, H);
    o.fillStyle = 'rgba(240,200,60,.20)'; o.beginPath(); o.arc(W * 0.5, H * 0.5, 320, 0, 7); o.fill();
    o.restore();
    o.save(); o.strokeStyle = 'rgba(20,20,24,.35)'; o.lineWidth = 3;
    o.strokeRect(W * 0.08, H * 0.1, W * 0.84, H * 0.8); o.restore();
  });

  // 24 · 达利超现实：融化的天空 + 长影
  S.dali = (g, lt, t) => stylize(g, 'dl', 0.92, (o, src) => {
    const W = stageW(), H = stageH();
    P.dabs(o, src, { cell: 12, size: 12, seed: 4, t, boil: 0, angle: 0.3, shift: 16 });
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(220,180,110,.2)'; o.fillRect(0, 0, W, H); o.restore();
    o.save(); o.strokeStyle = 'rgba(60,40,20,.22)'; o.lineWidth = 2;
    for (let i = 0; i < 70; i++) { const y = i * 16; o.beginPath(); o.moveTo(0, y); o.bezierCurveTo(W * 0.3, y + 30, W * 0.6, y - 30, W, y + 10); o.stroke(); }
    o.restore();
  });

  // 25 · 莫奈：柔和笔触 + 水面摇光
  S.monet = (g, lt, t) => stylize(g, 'mo', 0.9, (o, src) => {
    const W = stageW(), H = stageH();
    P.dabs(o, src, { cell: 8, size: 9, seed: 6, t, boil: 0, angle: 0.1, shift: 20 });
    o.save(); o.globalCompositeOperation = 'screen';
    for (let i = 0; i < 40; i++) {
      const x = (i * 97 + Math.sin(t * 0.6 + i) * 40) % W, y = H * (0.55 + 0.4 * ((i * 37) % 100) / 100);
      o.fillStyle = `rgba(200,225,255,${0.05 + 0.05 * Math.sin(t * 2 + i)})`;
      o.beginPath(); o.ellipse(x, y, 40, 6, 0, 0, 7); o.fill();
    }
    o.restore();
    o.save(); o.globalCompositeOperation = 'soft-light'; o.fillStyle = 'rgba(150,120,190,.22)'; o.fillRect(0, 0, W, H); o.restore();
  });

  // 26 · 蒙克表现主义：扭曲线条 + 血橙天空
  S.munch = (g, lt, t) => stylize(g, 'mu', 0.93, (o, src) => {
    const W = stageW(), H = stageH();
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(225,110,50,.34)'; o.fillRect(0, 0, W * 0.7, H * 0.7); o.restore();
    o.save(); o.strokeStyle = 'rgba(40,20,40,.35)'; o.lineWidth = 3;
    for (let i = 0; i < 26; i++) {
      o.beginPath();
      for (let x = 0; x <= W; x += 30) {
        const y = H * 0.15 + i * 16 + Math.sin(x * 0.006 + t * 0.5 + i) * 40;
        x ? o.lineTo(x, y) : o.moveTo(x, y);
      }
      o.stroke();
    }
    o.restore();
  });

  // 27 · 克里姆特金箔：金色 + 装饰方块
  S.klimt = (g, lt, t) => stylize(g, 'kl', 0.93, (o, src) => {
    const W = stageW(), H = stageH();
    posterize(o, W, H, 5);
    o.save(); o.globalCompositeOperation = 'overlay'; o.fillStyle = 'rgba(220,170,60,.4)'; o.fillRect(0, 0, W, H); o.restore();
    o.save();
    for (let i = 0; i < 260; i++) {
      const x = (i * 137) % W, y = (i * 91) % H, s = 3 + (i % 5) * 3;
      o.fillStyle = i % 3 ? 'rgba(240,200,90,.5)' : 'rgba(120,40,40,.45)';
      o.save(); o.translate(x, y); o.rotate(i); o.fillRect(-s, -s, s * 2, s * 2); o.restore();
    }
    o.restore();
  });

  // 28 · 铅笔素描：纸 + 排线
  S.pencil = (g, lt, t) => stylize(g, 'pen', 1, (o, src) => {
    const W = stageW(), H = stageH();
    o.fillStyle = '#ece5d6'; o.fillRect(0, 0, W, H);
    // 铅笔线：颜色直接按底稿明暗给（暗处深、亮处留白），不整层半透明
    P.strokes(o, src, { cell: 4, len: 14, width: 2.6, angle: (x, y) => 0.85 + Math.sin(x * 0.01) * 0.12, seed: 41, t, boil: 12,
      outline: 0, jitterCol: 6,
      palette: (px, py, col, r) => { const L = (col[0] * .3 + col[1] * .59 + col[2] * .11) / 255; const v = Math.round(28 + Math.pow(L, 0.55) * 205); return [v, v - 2, v - 6]; } });
    inkEdges(o, W, H, { col: 'rgba(45,42,40,.55)', step: 4, thresh: 28, lw: 1.1 });
    paperTex(o, W, H, 'penpaper', { amt: 16, grain: 12 });
  });

  // 29 · 水彩：透明色晕 + 纸白
  S.watercolor = (g, lt, t) => stylize(g, 'aql', 0.92, (o, src) => {
    const W = stageW(), H = stageH();
    o.fillStyle = '#fbf7ee'; o.fillRect(0, 0, W, H);
    o.save(); o.globalAlpha = 0.9;
    P.strokes(o, src, { cell: 12, len: 30, width: 17, angle: (x, y) => 0.3 + Math.sin(y * 0.002) * 0.4, seed: 51, t, boil: 2,
      outline: 0, jitterCol: 16 });
    o.restore();
    o.save(); o.globalAlpha = 0.55; P.dabs(o, src, { cell: 18, size: 22, seed: 52, t, boil: 0, angle: 0.2, shift: 8 }); o.restore();
    keepDark(o, src, 0.35);
    paperTex(o, W, H, 'aqpaper', { amt: 12, grain: 10 });
  });

  // 30 · 高对比黑白（弗兰克·米勒）: 只剩黑与白
  S.sinCity = (g, lt, t) => stylize(g, 'sc', 1, (o, src) => {
    const W = stageW(), H = stageH();
    mono(o, W, H, 0.5, '#050508', '#f2f2f4', 0.05);
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(190,30,40,.16)'; o.fillRect(0, 0, W, H); o.restore();
    grain(o, 'scg', 0.05, 0.14, W, H);
  });

  // 31 · 荧光夜视（军事监视器）
  S.nightvision = (g, lt, t) => stylize(g, 'nv', 1, (o, src) => {
    const W = stageW(), H = stageH();
    const im = o.getImageData(0, 0, W, H), d = im.data;
    for (let i = 0; i < d.length; i += 4) {
      const L = (d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11) / 255;
      d[i] = 30 * L; d[i + 1] = 255 * Math.pow(L, 0.7); d[i + 2] = 60 * L;
    }
    o.putImageData(im, 0, 0);
    o.save(); o.globalCompositeOperation = 'multiply';
    for (let y = 0; y < H; y += 3) { o.fillStyle = 'rgba(255,255,255,.8)'; o.fillRect(0, y, W, 1.4); } o.restore();
    o.save(); o.globalCompositeOperation = 'lighter'; o.strokeStyle = 'rgba(160,255,160,.12)'; o.lineWidth = 2;
    o.beginPath(); o.arc(W / 2, H / 2, H * 0.46, 0, 7); o.stroke();
    o.beginPath(); o.moveTo(W / 2 - 40, H / 2); o.lineTo(W / 2 + 40, H / 2); o.stroke();
    o.beginPath(); o.moveTo(W / 2, H / 2 - 40); o.lineTo(W / 2, H / 2 + 40); o.stroke(); o.restore();
    o.save(); o.globalCompositeOperation = 'screen'; o.fillStyle = 'rgba(90,255,120,.12)'; o.fillRect(0, 0, W, H); o.restore();
  });

  // 32 · 热成像：黑底 → 紫红 → 橙黄 → 白
  S.thermal = (g, lt, t) => stylize(g, 'th', 1, (o, src) => {
    const W = stageW(), H = stageH();
    o.drawImage(src, 0, 0);
    const im = o.getImageData(0, 0, W, H), d = im.data;
    const ramp = [[4, 0, 14], [40, 4, 70], [120, 12, 110], [200, 30, 80], [246, 90, 40], [255, 180, 50], [255, 252, 230]];
    for (let i = 0; i < d.length; i += 4) {
      const L = Math.min(0.999, Math.pow(1 - (d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11) / 255, 1.5) * 1.35);
      const k = L * (ramp.length - 1), a = ramp[Math.floor(k)], b = ramp[Math.min(ramp.length - 1, Math.floor(k) + 1)], q = k - Math.floor(k);
      d[i] = a[0] + (b[0] - a[0]) * q; d[i + 1] = a[1] + (b[1] - a[1]) * q; d[i + 2] = a[2] + (b[2] - a[2]) * q;
    }
    o.putImageData(im, 0, 0);
  });

  // 33 · 橡皮管卡通风（1930s）：圆润 + 褐调 + 胶片孔
  S.rubberhose = (g, lt, t) => stylize(g, 'rh', 0.95, (o, src) => {
    const W = stageW(), H = stageH();
    mono(o, W, H, 0.42, '#241a12', '#efe4c8', 0.4);
    posterize(o, W, H, 5);
    inkEdges(o, W, H, { col: 'rgba(30,20,14,.75)', step: 5, thresh: 34, lw: 2.6 });
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(230,210,170,.5)'; o.fillRect(0, 0, W, H); o.restore();
    grain(o, 'rhg' + (Math.floor(t * 16) % 3), 0.06, 0.18, W, H);
    o.save(); o.fillStyle = 'rgba(20,14,10,.9)';
    for (let i = 0; i < 8; i++) { o.fillRect(W * (0.06 + i * 0.12), 0, 12, 10); o.fillRect(W * (0.06 + i * 0.12), H - 10, 12, 10); }
    o.restore();
    vign(o, 0.44);
  });

  // 34 · 工程网格 / 线框（线框图）
  S.wireframe = (g, lt, t) => stylize(g, 'wf', 1, (o, src) => {
    const W = stageW(), H = stageH();
    o.fillStyle = '#04070c'; o.fillRect(0, 0, W, H);
    inkEdges(o, W, H, { col: 'rgba(120,240,255,.75)', step: 3, thresh: 22, lw: 1.2 });
    o.save(); o.strokeStyle = 'rgba(60,150,200,.2)'; o.lineWidth = 1;
    for (let x = 0; x < W; x += 48) { o.beginPath(); o.moveTo(x, 0); o.lineTo(x, H); o.stroke(); }
    for (let y = 0; y < H; y += 48) { o.beginPath(); o.moveTo(0, y); o.lineTo(W, y); o.stroke(); }
    o.restore();
    o.save(); o.globalCompositeOperation = 'lighter'; o.fillStyle = 'rgba(60,200,255,.1)'; o.fillRect(0, 0, W, H); o.restore();
  });

  // 35 · 折纸 / 剪纸（马蒂斯）
  S.matisse = (g, lt, t) => stylize(g, 'mt', 0.95, (o, src) => {
    const W = stageW(), H = stageH();
    posterize(o, W, H, 4);
    o.save(); o.globalCompositeOperation = 'multiply'; o.fillStyle = 'rgba(245,225,180,.2)'; o.fillRect(0, 0, W, H); o.restore();
    inkEdges(o, W, H, { col: 'rgba(20,30,70,.7)', step: 5, thresh: 30, lw: 3 });
    // 纸片剪影
    o.save();
    for (let i = 0; i < 26; i++) {
      const x = (i * 173) % W, y = (i * 271) % H, r = 26 + (i % 4) * 18, a = i * 1.7;
      o.fillStyle = ['rgba(232,90,60,.35)', 'rgba(60,120,180,.32)', 'rgba(240,200,80,.3)'][i % 3];
      o.beginPath();
      for (let k = 0; k < 7; k++) { const aa = a + k / 7 * 6.28; const rr = r * (0.7 + ((i + k) % 3) * 0.2); k ? o.lineTo(x + Math.cos(aa) * rr, y + Math.sin(aa) * rr) : o.moveTo(x + Math.cos(aa) * rr, y + Math.sin(aa) * rr); }
      o.closePath(); o.fill();
    }
    o.restore();
    paperTex(o, W, H, 'mtpaper', { amt: 14, grain: 10 });
  });

  window.STYLES = Object.keys(S);
  window.__SKY_STYLES_READY = true;
})();
