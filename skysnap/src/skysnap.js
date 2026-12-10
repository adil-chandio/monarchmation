// SKYSNAP — 40 秒科幻灾难短片（Mission-Impossible 气质）：太空电梯断裂 → 城市被环带扫平 → 特工最后一秒跃离。
//
// 一支片子只有一条 3D 世界：`world(g, cam, t, look)` 用相机把整座城市画出来。
// 8 个镜头各自给一套相机关键帧 + 一个 style 名；同一个 style 的镜头重复用同一套画法，
// 换风格时 world() 的三条通道（fill / rim / glow）换成别的笔法即可（见 styles.js）。
//
//   node huashu/scripts/engine/huashu-run.js --film demos/skysnap --out out.mp4
//
// 时间轴（秒）：0-6 轨道上空的系缆　6-11 攀升　11-17 蓄能/裂纹　17-22 断裂坠落
//              22-29 环带扫城　29-35 特工奔跑　35-40 跃离 + 片名 + 残骸
window.SCENES = window.SCENES || {};

(() => {
// 设计画布固定 1920×1080：drawShot 会按实际画布宽度整体缩放，所以 --width 变小只是输出小，排版不变。
const W = 1920, H = 1080;
const { clamp, lerp, ss } = U;
const P = window.PAINT;                             // 引擎的绘制工具库（噪声/粒子/混色）

// ---------------------------------------------------------------- 调色板
const SKY_TOP = '#03040c', SKY_MID = '#101a3a', SKY_LOW = '#2a2f5e', HAZE = '#4a3b6b';
const CABLE = '#cfe6ff', CABLE_DIM = '#5d7ea8';
const CITY = ['#0b1024', '#121a36', '#1a2342', '#0e1430'];
const WIN = ['#ffce7a', '#ffe6b0', '#8fd4ff', '#ff9d6b'];
const FIRE = ['#ff7a2b', '#ffb347', '#ffe08a', '#ff4d2e'];
const RING = '#7fe3ff';

// ---------------------------------------------------------------- 小工具
const ease = p => p * p * (3 - 2 * p);
const seg = (t, a, b) => clamp((t - a) / (b - a));
const key = (t, frames) => {                        // frames: [[时间, 值], ...] 值 = 数字或对象
  if (t <= frames[0][0]) return frames[0][1];
  for (let i = 1; i < frames.length; i++) if (t <= frames[i][0]) {
    const [t0, v0] = frames[i - 1], [t1, v1] = frames[i], p = ease((t - t0) / (t1 - t0));
    return typeof v0 === 'number' ? lerp(v0, v1, p) : lerpObj(v0, v1, p);
  }
  return frames[frames.length - 1][1];
};
const lerpCol = (a, b, p) => {                       // '#rrggbb' 之间插值
  const A = P.hex(a), B = P.hex(b); return P.rgb(P.mix(A, B, p));
};
const lerpObj = (a, b, p) => { const o = {}; for (const k in a) o[k] = Array.isArray(a[k]) ? a[k].map((v, i) => lerp(v, b[k][i], p)) : lerp(a[k], b[k], p); return o; };

// 相机：{ x, y, z, pitch, yaw, fov }（世界坐标：x 向右，y 向上，z 向观众；地面 y=0）
function mkCam(c) { return { x: 0, y: 260, z: 2600, pitch: 0.04, yaw: 0, roll: 0, fov: 1.15, ...c }; }

// 世界 → 屏幕。返回 {x, y, s}；s = 透视比例（越大越近）
function proj(cam, p) {
  const dx = p[0] - cam.x, dy = p[1] - cam.y, dz = p[2] - cam.z;
  // yaw
  const cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw);
  let X = dx * cy - dz * sy, Z = dx * sy + dz * cy;
  // pitch
  const cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
  let Y = dy * cp - Z * sp; Z = dy * sp + Z * cp;
  const zz = Math.max(1, Z + cam.fov * 1200);
  const s = 1100 / zz;
  return { x: W / 2 + X * s, y: H * 0.52 - Y * s, s, z: zz };
}

// ---------------------------------------------------------------- 场景状态（按时间算，纯函数）
// 断裂点高度、环带高度与倾斜、掉落火球的相位
const SNAP_T = 18.6;
const skyState = t => {
  const snap = ss(SNAP_T - 0.4, SNAP_T + 1.2, t);              // 0 → 1 系缆断
  const lean = ss(17.4, 26, t);                                 // 环带倾斜
  const impact = ss(24.5, 27.5, t);                             // 环带砸地
  const charge = ss(11, 18.5, t);                               // 蓄能（裂纹发光）
  return {
    snap, lean, impact, charge,
    cableTop: lerp(1, 0.38, snap) * H,                          // 系缆上端（断后往下收）
    cableBottom: lerp(0.0, 0.22, snap) * H,
    ringY: lerp(H * 0.1, H * 0.86, lean + impact * 0.6),        // 环带在屏幕上的高度
    ringTilt: lerp(-0.06, 0.34, lean) + impact * 0.1,
    fire: ss(SNAP_T + 0.6, SNAP_T + 3, t),                      // 坠落火球开始
  };
};

// ---------------------------------------------------------------- 城市（一次布局，之后每帧只算动作）
let CITYBOYS = null;
function cityLayout() {
  if (CITYBOYS) return CITYBOYS;
  const r = U.rng(90210), out = [];
  for (let band = 0; band < 5; band++) {                 // 5 排纵深
    const z = 2200 - band * 520;
    for (let i = 0; i < 16; i++) {
      const x = -3600 + i * 470 + (r() - .5) * 190;
      const w = 150 + r() * 240;
      const h = (520 - band * 60) * (0.45 + r() * 1.05);
      out.push({ x, z, w, h, d: 130 + r() * 120, band, seed: r(), col: CITY[(r() * CITY.length) | 0], win: (0.25 + r() * 0.55) });
    }
  }
  out.sort((a, b) => b.z - a.z);                          // 远 → 近
  CITYBOYS = out; return out;
}

// 楼体在世界里的动作：断裂后（22s 起）一排排往下陷、歪斜
const bldgAt = (b, t) => {
  const k = seg(t, 23.4 + (4 - b.band) * 0.5, 30.5 + (4 - b.band) * 0.7);     // 近排先倒，向远处推进
  const e = ss(0, 1, k);
  const sink = e * (90 + b.band * 40) * (0.4 + b.seed * 0.7);
  const tilt = e * (0.18 + b.seed * 0.75) * (b.seed > .5 ? 1 : -1);
  return { dy: sink, tilt, alive: 1 - ss(0.75, 1.1, k) * 0.9, fall: e };
};

// ---------------------------------------------------------------- 三条画笔通道（换风格只换这里）
// 默认：干净的科幻夜城。每个 draw 收到 (g, cam, t, look)
const look = {
  sky(g, t, cam) {                                          // 天空
    const s = skyState(t);
    const grd = g.createLinearGradient(0, 0, 0, H);
    grd.addColorStop(0, SKY_TOP); grd.addColorStop(0.55, SKY_MID); grd.addColorStop(1, lerpCol(SKY_MID, '#3a2f3e', s.impact * 0.7));
    g.fillStyle = grd; g.fillRect(0, 0, W, H);
    // 星云带（很淡的两条斜带，给天空一点体积）
    g.save(); g.globalCompositeOperation = 'screen';
    for (let i = 0; i < 3; i++) {
      const y0 = H * (0.18 + i * 0.1), rot = -0.16 + i * 0.05;
      const ng = g.createLinearGradient(0, y0 - 160, 0, y0 + 160);
      ng.addColorStop(0, 'rgba(60,70,150,0)'); ng.addColorStop(0.5, `rgba(${70 + i * 12},${52 + i * 8},${150 + i * 10},${0.16 - i * 0.03})`); ng.addColorStop(1, 'rgba(40,40,110,0)');
      g.save(); g.translate(W / 2, y0); g.rotate(rot); g.fillStyle = ng; g.fillRect(-W, -160, W * 2, 320); g.restore();
    }
    g.restore();
    // 地平线余晖
    const hg = g.createLinearGradient(0, H * 0.58, 0, H * 0.95);
    hg.addColorStop(0, `rgba(26,36,80,0)`);
    hg.addColorStop(1, `rgba(${26 + 76 * s.impact | 0},${36 + 27 * s.impact | 0},${80 - 24 * s.impact | 0},.55)`);
    g.fillStyle = hg; g.fillRect(0, H * 0.58, W, H * 0.4);
    // 星
    for (let i = 0; i < 150; i++) { const r = U.rng(i * 7 + 1)(); const x = U.hash(i, 3) * W, y = U.hash(i, 9) * H * 0.55;
      const a = 0.25 + U.hash(i, 11) * 0.6; g.fillStyle = `rgba(200,225,255,${a})`; g.fillRect(x, y, 1.6 + r * 1.6, 1.6 + r * 1.6); }
  },
  ring(g, cam, t) {
    const s0 = skyState(t);
    if (s0.impact > 0.55) return;                        // 环带砸地后不再挂在天上                                          // 太空环带（轨道环）
    const s = skyState(t);
    const cxp = W / 2, cyp = s.ringY;
    g.save(); g.translate(cxp, cyp); g.rotate(s.ringTilt);
    // 环带本体：一条厚带 + 内侧阴影 + 表面高光
    g.beginPath(); g.ellipse(0, 0, 1540, 150, 0, 0, Math.PI * 2);
    g.strokeStyle = `rgba(18,30,54,${0.75})`; g.lineWidth = 76; g.stroke();
    g.beginPath(); g.ellipse(0, 0, 1540, 150, 0, 0, Math.PI * 2);
    g.strokeStyle = `rgba(120,190,240,${0.5 * (1 - s.impact * 0.5)})`; g.lineWidth = 30; g.stroke();
    g.beginPath(); g.ellipse(0, 0, 1540, 150, 0, 0, Math.PI * 2);
    g.strokeStyle = `rgba(200,240,255,${0.9 - s.impact * 0.4})`; g.lineWidth = 6; g.stroke();
    for (let i = 0; i < 3; i++) {
      g.beginPath(); g.ellipse(0, 0, 1500 + i * 46, 118 + i * 12, 0, 0, Math.PI * 2);
      g.strokeStyle = `rgba(120,200,255,${0.1 * (1 - s.impact)})`; g.lineWidth = 10 + i * 4; g.stroke();
    }
    // 环上的舱段
    for (let i = 0; i < 26; i++) { const a = i / 26 * Math.PI * 2 + t * 0.06; const x = Math.cos(a) * 1500, y = Math.sin(a) * 120;
      g.fillStyle = `rgba(190,240,255,${0.5 - s.impact * 0.4})`; g.fillRect(x - 9, y - 4, 18, 8); }
    g.restore();
  },
  cable(g, cam, t) {                                         // 系缆（太空电梯）：断成两截
    const s = skyState(t);
    const baseX = W * 0.5, baseY = H * 1.06;
    const top = proj(cam, [0, 4200, 900]);
    const snapY = lerp(top.y, H * 0.34, s.snap);             // 断口从上往下掉
    const wob = Math.sin(t * 7) * 18 * s.snap;               // 断口抖动

    // 下半截：还连着地面，断口往下坠、开始摆
    // 断后：只剩很短的一截垂着，整根偏一点、末端散开
    const stubTopY = lerp(snapY, H * 0.62, s.snap);
    const sway = Math.sin(t * 1.6) * 26 * s.snap;
    for (let k = -1; k <= 1; k++) {
      g.beginPath(); g.moveTo(baseX + k * 26, baseY);
      g.quadraticCurveTo(baseX + k * 32 + sway * 0.6, lerp(baseY, stubTopY, 0.55) + k * 4, baseX + k * 10 + sway, stubTopY);
      g.strokeStyle = k === 0 ? lerpCol(CABLE, '#4d6383', s.snap * 0.75) : CABLE_DIM;
      g.lineWidth = (k === 0 ? 8 : 3.5) * (1 - 0.35 * s.snap); g.stroke();
      // 散开的钢丝
      if (s.snap > 0.2) for (let f = 0; f < 4; f++) {
        g.beginPath(); g.moveTo(baseX + k * 10 + sway, stubTopY);
        g.lineTo(baseX + k * 10 + sway + (f - 1.5) * 12 * s.snap, stubTopY - (14 + f * 7) * s.snap);
        g.lineWidth = 1.6; g.strokeStyle = 'rgba(150,180,215,.6)'; g.stroke();
      }
    }
    // 上半截：被回弹甩向天空，越甩越远
    if (s.snap > 0) {
      const far = proj(cam, [0, 5200, 900]);
      for (let k = -1; k <= 1; k++) {
        g.beginPath(); g.moveTo(baseX + k * 8 + wob, snapY);
        g.quadraticCurveTo(baseX + k * 60 + 320 * s.snap, lerp(snapY, far.y, 0.4), far.x + k * 10 + 520 * s.snap, far.y);
        g.strokeStyle = k === 0 ? CABLE : CABLE_DIM; g.lineWidth = (k === 0 ? 9 : 4) * (1 - 0.5 * s.snap); g.stroke();
      }
    }
    // 蓄能裂纹
    if (s.charge > 0 && s.snap < 0.2) {
      const n = 46;
      for (let i = 0; i < n; i++) {
        const q = i / n, y = lerp(baseY, snapY, q);
        if (q > s.charge * 1.2) break;
        const a = (0.3 + 0.7 * Math.abs(Math.sin(i * 1.7 + t * 9))) * (1 - q * 0.25);
        g.fillStyle = `rgba(255,${(120 + 110 * Math.abs(Math.sin(i + t * 5))) | 0},80,${a})`;
        g.fillRect(baseX - 15 + Math.sin(i * 3.3) * 13, y, 30, 4);
      }
    }
    // 断裂闪光
    if (s.snap > 0 && s.snap < 1) {
      const r = 70 + 180 * Math.sin(s.snap * Math.PI);
      const gr = g.createRadialGradient(baseX + wob, snapY, 4, baseX + wob, snapY, r * 2.4);
      gr.addColorStop(0, 'rgba(255,255,240,.95)'); gr.addColorStop(0.35, 'rgba(255,190,120,.55)'); gr.addColorStop(1, 'rgba(255,120,60,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(baseX + wob, snapY, r * 2.4, 0, Math.PI * 2); g.fill();
    }
  },
  city(g, cam, t) {                                          // 城市：环带扫过时成片倾倒
    for (const b of cityLayout()) {
      const a = bldgAt(b, t);
      if (a.alive <= 0.01) continue;
      const p0 = proj(cam, [b.x, 0, b.z]);
      const p1 = proj(cam, [b.x, b.h, b.z]);
      if (p1.x < -600 || p1.x > W + 600) continue;
      if (p0.y > H * 1.55) continue;                       // 太近的楼不画（否则糊满屏）
      const hh = Math.max(2, p0.y - p1.y);
      const ww = Math.max(4, b.w * p0.s);
      g.save(); g.globalAlpha = a.alive; g.translate(p1.x, p0.y + a.dy); g.rotate(a.tilt);
      const grd = g.createLinearGradient(-ww / 2, 0, ww / 2, 0);
      grd.addColorStop(0, '#06080f'); grd.addColorStop(0.42, b.col); grd.addColorStop(1, '#04060c');
      g.fillStyle = grd; g.fillRect(-ww / 2, -hh, ww, hh);
      // 受光边（左侧冷光）+ 底部雾
      g.fillStyle = 'rgba(120,185,240,.30)'; g.fillRect(-ww / 2, -hh, Math.max(1.2, ww * 0.035), hh);
      g.fillStyle = 'rgba(150,200,255,.10)'; g.fillRect(-ww / 2, -hh, ww, Math.max(1.5, hh * 0.012));
      const bf = g.createLinearGradient(0, -hh * 0.35, 0, 0);
      bf.addColorStop(0, 'rgba(20,26,52,0)'); bf.addColorStop(1, 'rgba(28,34,66,.75)');
      g.fillStyle = bf; g.fillRect(-ww / 2, -hh * 0.35, ww, hh * 0.35);
      // 屋顶细节：天线 / 台阶
      g.fillStyle = '#0a0f1e';
      if (b.seed > 0.55) { g.fillRect(-ww * 0.12, -hh - hh * 0.12, ww * 0.24, hh * 0.12); }
      if (b.seed > 0.8) { g.fillRect(-1.6, -hh - hh * 0.3, 3.2, hh * 0.3); g.fillStyle = '#ff3d3d'; g.fillRect(-2.4, -hh - hh * 0.3 - 5, 4.8, 4.8); }
      // 窗
      const r = U.rng((b.seed * 1e5) | 0), n = Math.round(b.win * 60);
      for (let i = 0; i < n; i++) {
        const wx = -ww / 2 + 4 + r() * (ww - 8), wy = -hh + 6 + r() * (hh - 10);
        const fl = 0.5 + 0.5 * Math.sin(t * (1.4 + r() * 2.2) + r() * 9);
        g.fillStyle = WIN[(r() * WIN.length) | 0];
        g.globalAlpha = a.alive * (0.2 + 0.55 * fl) * b.win;
        g.fillRect(wx, wy, 2 + r() * 2.6, 3 + r() * 6);
      }
      g.globalAlpha = a.alive;
      // 倒塌时：断面露出火光
      if (a.fall > 0.05) {
        g.fillStyle = `rgba(255,${120 + 80 * Math.sin(t * 6 + b.seed * 9) | 0},60,${0.55 * a.fall})`;
        g.fillRect(-ww / 2, -hh, ww, Math.min(8, 3 + 6 * a.fall));
      }
      g.restore();
    }
    // 尘墙：一条不规则的巨浪从地面升起、吞掉城市（软边 + 多团）
    const s = skyState(t);
    if (s.impact > 0) {
      const k = s.impact;
      for (let col = 0; col < 26; col++) {
        const x = (col / 26) * W + (U.hash(col, 2) - .5) * 90;
        const ph = U.hash(col, 7), hgt = (180 + ph * 420) * k;
        const y = H * 0.92 - hgt * (0.55 + ph * 0.5);
        const r = 170 + ph * 240;
        const gr = g.createRadialGradient(x, y, 10, x, y, r);
        gr.addColorStop(0, `rgba(126,106,92,${0.20 * k})`);
        gr.addColorStop(0.55, `rgba(70,58,52,${0.15 * k})`);
        gr.addColorStop(1, 'rgba(70,55,50,0)');
        g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
      }
      // 高空尘霾（压暗整幅）
      g.fillStyle = `rgba(30,26,28,${0.10 * ss(0.3, 1, k)})`; g.fillRect(0, 0, W, H);
      // 城市废墟：贴地的一排残桩 + 起火点
      for (let i = 0; i < 34; i++) {
        const x = U.hash(i, 12) * W, w = 30 + U.hash(i, 15) * 70;
        const hh = (30 + U.hash(i, 18) * 120) * (1 - ss(0.2, 1, k) * 0.5);
        g.fillStyle = '#141017'; g.fillRect(x, H * 0.9 - hh, w, hh);
        if (U.hash(i, 21) > 0.55) {
          const fy = H * 0.9 - hh, fl = 0.6 + 0.4 * Math.sin(t * 5 + i);
          const gr2 = g.createRadialGradient(x + w / 2, fy, 2, x + w / 2, fy - 10, 46 * fl);
          gr2.addColorStop(0, `rgba(255,190,110,${0.7 * k * fl})`); gr2.addColorStop(1, 'rgba(255,90,40,0)');
          g.fillStyle = gr2; g.beginPath(); g.arc(x + w / 2, fy - 8, 46 * fl, 0, 7); g.fill();
        }
      }
      // 烟柱
      for (let i = 0; i < 9; i++) {
        const x = W * (0.05 + U.hash(i, 31) * 0.9);
        for (let j = 0; j < 5; j++) {
          const q = (t * 0.25 + j * 0.2 + U.hash(i, 4)) % 1;
          g.fillStyle = `rgba(60,52,50,${0.22 * (1 - q) * k})`;
          g.beginPath(); g.arc(x + Math.sin(q * 6 + i) * 40, H * 0.9 - q * 620, 60 + q * 120, 0, 7); g.fill();
        }
      }
    }
  },
  wreck(g, cam, t) {                                          // 砸下来的环带：平躺在地面上的一圈残骸
    const s = skyState(t);
    if (s.impact < 0.02) return;
    const k = ss(0.02, 0.5, s.impact);
    const cy = H * 0.955, rx = 1180, ry = 16;
    g.save(); g.globalAlpha = k;
    // 压在废墟下的暗环（只在近处露一段弧）
    g.beginPath(); g.ellipse(W * 0.58, cy, rx, ry, 0, Math.PI * 1.02, Math.PI * 1.98);
    g.strokeStyle = 'rgba(16,22,38,.95)'; g.lineWidth = 26; g.stroke();
    g.beginPath(); g.ellipse(W * 0.58, cy, rx, ry, 0, Math.PI * 1.02, Math.PI * 1.98);
    g.strokeStyle = 'rgba(120,185,230,.30)'; g.lineWidth = 5; g.stroke();
    // 砸进地面的裂缝 + 火星
    g.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 12; i++) {
      const a = Math.PI * (1.05 + i / 12 * 0.9), x = W * 0.58 + Math.cos(a) * rx, y = cy + Math.sin(a) * ry;
      const gr = g.createRadialGradient(x, y - 6, 1, x, y - 6, 26 + U.hash(i, 3) * 22);
      gr.addColorStop(0, 'rgba(255,180,110,.55)'); gr.addColorStop(1, 'rgba(255,80,30,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(x, y - 6, 40, 0, 7); g.fill();
    }
    g.restore();
  },
  ground(g, cam, t) {                                        // 地面光带（透视网格 + 街灯）
    const s = skyState(t);
    for (let i = -8; i <= 8; i++) {
      const a = proj(cam, [i * 900, 0, 2400]), b = proj(cam, [i * 900, 0, 200]);
      g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y);
      g.strokeStyle = `rgba(110,170,255,${0.16 + s.impact * 0.2})`; g.lineWidth = 2; g.stroke();
    }
    for (let i = 0; i < 7; i++) {
      const z = 2400 - i * 340; const a = proj(cam, [-2600, 0, z]), b = proj(cam, [2600, 0, z]);
      g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x, b.y);
      g.strokeStyle = 'rgba(110,170,255,.12)'; g.lineWidth = 2; g.stroke();
    }
  },
  fire(g, cam, t) {                                          // 坠落火球 / 冲击波 / 环带落尘
    const s = skyState(t);
    if (s.fire > 0) {
      for (let i = 0; i < 10; i++) {
        const ph = seg(t, SNAP_T + 0.5 + i * 0.17, SNAP_T + 3.6 + i * 0.26);
        if (ph <= 0 || ph >= 1) continue;
        const x = W * (0.16 + U.hash(i, 21) * 0.7), y = lerp(-120, H * (0.6 + U.hash(i, 5) * 0.45), ph * ph);
        const r = (7 + U.hash(i, 8) * 16) * (0.4 + ph * 1.1);
        // 烟尾（先画）
        for (let j = 0; j < 6; j++) {
          const q = j / 6, sy = y - r * (5 + q * 16), sx = x + (U.hash(i, 3) - .5) * 6 * q * 10;
          g.fillStyle = `rgba(48,40,40,${0.20 * (1 - q) * (1 - ph * 0.4)})`;
          g.beginPath(); g.arc(sx, sy, r * (1.1 + q * 1.6), 0, 7); g.fill();
        }
        const gr = g.createRadialGradient(x, y, 1, x, y, r * 2.2);
        gr.addColorStop(0, 'rgba(255,250,225,.95)'); gr.addColorStop(0.28, 'rgba(255,165,70,.8)'); gr.addColorStop(1, 'rgba(255,70,20,0)');
        g.fillStyle = gr; g.beginPath(); g.arc(x, y, r * 2.2, 0, Math.PI * 2); g.fill();
        g.strokeStyle = 'rgba(255,205,140,.55)'; g.lineWidth = r * 0.5;
        g.beginPath(); g.moveTo(x, y - r * 0.8); g.lineTo(x + (U.hash(i, 3) - .5) * 30, y - r * 5); g.stroke();
      }
    }
    // 砸地瞬间的曝光闪光 + 冲击波
    const fl = ss(24.25, 24.5, t) * (1 - ss(24.5, 25.5, t));
    if (fl > 0.01) { g.fillStyle = `rgba(255,232,205,${0.7 * fl})`; g.fillRect(0, 0, W, H); }
    if (s.impact > 0) {
      const k = s.impact;
      const rr = k * 2600;
      g.save(); g.globalCompositeOperation = 'screen';
      for (let i = 0; i < 3; i++) {
        const kk = clamp(k * 1.25 - i * 0.12);
        g.strokeStyle = `rgba(255,205,150,${0.32 * (1 - kk)})`; g.lineWidth = 40 * (1 - kk) + 6;
        g.beginPath(); g.ellipse(W / 2, H * 1.02, rr * (1 - i * 0.12), rr * 0.10, 0, Math.PI, Math.PI * 2); g.stroke();
      }
      g.restore();
      g.fillStyle = `rgba(255,150,80,${0.1 * (1 - k)})`; g.fillRect(0, 0, W, H);
    }
    // 灰烬
    for (const p of P.particles(90, 7, t, { y1: H, speed: 90, drift: 40, life: 5 })) {
      g.fillStyle = p.q < 0.5 ? `rgba(255,180,110,${0.5 * (1 - p.q)})` : `rgba(160,160,170,${0.35 * (1 - p.q)})`;
      g.fillRect(p.x, p.y, 2.4 * p.s, 2.4 * p.s);
    }
  },
  dust(g, t) {                                               // 前景尘土/火花层
    for (const p of P.particles(40, 3, t * 0.6, { y0: H * 0.4, y1: H, speed: 60, drift: 90, life: 4 })) {
      g.fillStyle = `rgba(255,200,150,${0.25 * (1 - p.q)})`; g.beginPath(); g.arc(p.x, p.y, 2 + p.q * 4, 0, 7); g.fill();
    }
  },
};

// ---------------------------------------------------------------- 主角：特工（剪影 + 磁带线）
const ELEV = { x: 0 };                                       // 电梯井 x（世界坐标给系缆用）
// 特工剪影：风衣 + 清晰的肩/腰/腿，身高 ≈ 120 单位（s=100 时 120px）
// 轮廓拆成"肩-腰-风衣下摆"的梯形 + 细腿 + 细手臂，远看也不会糊成一坨。
function agentPath(g, pose, t) {
  const swing = Math.sin(t * 9.5);
  const head = { x: 3, y: -112, r: 8.5 };
  const sh = -98, waist = -64, hip = -50;
  // 躯干（肩宽 13 → 腰宽 9.5），前倾一点点
  const lean = pose === 'run' ? 0.14 : pose === 'leap' ? -0.05 : 0.03;
  g.save(); g.translate(0, hip); g.rotate(lean); g.translate(0, -hip);
  g.beginPath();
  g.moveTo(-13, sh); 
  g.quadraticCurveTo(-16, sh + 12, -12, waist);
  g.lineTo(-11, hip); g.lineTo(11, hip); g.lineTo(12, waist);
  g.quadraticCurveTo(16, sh + 12, 13, sh);
  g.closePath(); g.fill();
  // 颈 + 头
  g.fillRect(-3.5, sh - 6, 7, 8);
  g.beginPath(); g.arc(head.x, head.y, head.r, 0, 7); g.fill();
  // 风衣下摆（跑到腋下往后飘）
  g.beginPath();
  if (pose === 'run') {
    g.moveTo(-13, waist + 2); g.lineTo(-30 - swing * 6, hip + 16); g.lineTo(-6, hip + 6);
    g.lineTo(11, hip + 2); g.lineTo(12, waist); g.closePath();
  } else if (pose === 'leap') {
    g.moveTo(-13, waist + 2); g.lineTo(-26, hip + 18); g.lineTo(6, hip + 4); g.lineTo(12, waist); g.closePath();
  } else {
    g.moveTo(-13, waist + 2); g.lineTo(-15, hip + 22); g.lineTo(15, hip + 22); g.lineTo(12, waist); g.closePath();
  }
  g.fill();
  g.restore();
  // 腿（细，明显分开）
  const legW = 7.5;
  g.lineWidth = legW; g.lineCap = 'round';
  if (pose === 'run') {
    g.beginPath(); g.moveTo(-3, hip); g.lineTo(swing * 34, hip + 22); g.lineTo(swing * 46 + 6, -2); g.stroke();
    g.beginPath(); g.moveTo(3, hip); g.lineTo(-swing * 34, hip + 22); g.lineTo(-swing * 42 - 8, -2); g.stroke();
  } else if (pose === 'leap') {
    g.beginPath(); g.moveTo(-3, hip); g.lineTo(26, hip + 14); g.lineTo(40, hip + 4); g.stroke();
    g.beginPath(); g.moveTo(3, hip); g.lineTo(-24, hip + 20); g.lineTo(-30, hip + 34); g.stroke();
  } else {
    g.beginPath(); g.moveTo(-4, hip); g.lineTo(-7, -2); g.stroke();
    g.beginPath(); g.moveTo(4, hip); g.lineTo(7, -2); g.stroke();
  }
  // 手臂
  g.lineWidth = 6;
  if (pose === 'run') {
    g.beginPath(); g.moveTo(-10, sh + 6); g.lineTo(-8 - swing * 10, sh + 30); g.lineTo(-2 - swing * 26, sh + 44); g.stroke();
    g.beginPath(); g.moveTo(10, sh + 6); g.lineTo(8 + swing * 10, sh + 30); g.lineTo(4 + swing * 26, sh + 40); g.stroke();
  } else if (pose === 'leap') {
    g.beginPath(); g.moveTo(-10, sh + 6); g.lineTo(-22, sh - 8); g.lineTo(-34, sh - 16); g.stroke();
    g.beginPath(); g.moveTo(10, sh + 6); g.lineTo(26, sh + 16); g.lineTo(38, sh + 10); g.stroke();
  } else {
    g.beginPath(); g.moveTo(-11, sh + 6); g.lineTo(-15, sh + 34); g.lineTo(-14, sh + 52); g.stroke();
    g.beginPath(); g.moveTo(11, sh + 6); g.lineTo(15, sh + 32); g.lineTo(20, sh + 46); g.stroke();
  }
}
function drawAgent(g, x, y, s, t, pose = 'run', face = 1) {
  const u = s / 100;
  g.save(); g.translate(x, y); g.scale(face * u, u);
  g.fillStyle = '#04060b'; g.strokeStyle = '#04060b';
  agentPath(g, pose, t);
  g.restore();
}

// 边光：沿同一条轮廓的左侧描一道冷光
function rim(g, x, y, s, pose, face = 1, col = 'rgba(150,215,255,.8)') {
  const u = s / 100;
  g.save(); g.translate(x, y); g.scale(face * u, u);
  g.strokeStyle = col; g.lineWidth = 2.6; g.lineCap = 'round'; g.lineJoin = 'round';
  const sh = -98, waist = -64, hip = -50;
  g.beginPath(); g.moveTo(-13, sh); g.quadraticCurveTo(-16, sh + 12, -12, waist); g.lineTo(-11, hip); g.stroke();
  g.beginPath(); g.arc(3, -112, 8.6, Math.PI * 0.95, Math.PI * 1.45); g.stroke();   // 头侧一小段，别像光环
  g.beginPath(); g.moveTo(-2, sh + 4); g.lineTo(11, sh + 4); g.stroke();      // 肩线
  g.beginPath(); g.moveTo(-11, waist + 2); g.lineTo(-12, hip + 4); g.stroke();
  g.fillStyle = 'rgba(255,80,55,.95)'; g.fillRect(-14, waist + 4, 5, 3);        // 腰侧小灯
  g.restore();
}

function drawWire(g, x1, y1, x2, y2, t, sag = 60) {
  g.save(); g.strokeStyle = 'rgba(190,215,255,.75)'; g.lineWidth = 2.2;
  g.beginPath(); g.moveTo(x1, y1); g.quadraticCurveTo((x1 + x2) / 2 + Math.sin(t * 2) * 12, (y1 + y2) / 2 + sag, x2, y2); g.stroke(); g.restore();
}

// ---------------------------------------------------------------- 镜头
// 每个镜头 = { t0, dur, cam(t) → [camera], style }
const SHOTS = [
  { id: 's1_orbit', dur: 5.6, style: 'scifi', label: 'Skysnap', hud: true },
  { id: 's2_climb', dur: 5.4, style: 'scifi', hud: true },
  { id: 's3_charge', dur: 6.0, style: 'scifi', hud: true },
  { id: 's4_snap', dur: 5.0, style: 'scifi', hud: true },
  { id: 's5_city', dur: 7.0, style: 'scifi', hud: true },
  { id: 's6_run', dur: 6.0, style: 'scifi', hud: true },
  { id: 's7_leap', dur: 5.0, style: 'scifi', hud: true },
];
// 镜头内的相机：全片时间 → 相机（同一支片子换风格时相机不动）
const CAMS = {
  s1_orbit: t => mkCam({
    x: key(t, [[0, -900], [5.6, 520]]), y: key(t, [[0, 1150], [5.6, 900]]),
    z: key(t, [[0, 1500], [5.6, 1150]]), pitch: key(t, [[0, -0.34], [5.6, -0.26]]), yaw: key(t, [[0, 0.16], [5.6, -0.1]]),
  }),
  s2_climb: t => mkCam({
    x: key(t, [[0, 260], [5.4, -140]]), y: key(t, [[0, 420], [5.4, 780]]),
    z: key(t, [[0, 900], [5.4, 620]]), pitch: key(t, [[0, 0.42], [5.4, 0.7]]), yaw: key(t, [[0, -0.06], [5.4, 0.05]]),
  }),
  s3_charge: t => mkCam({
    x: key(t, [[0, 120], [6, -60]]), y: key(t, [[0, 900], [6, 1120]]),
    z: key(t, [[0, 1000], [6, 830]]), pitch: key(t, [[0, 0.52], [6, 0.66]]), yaw: key(t, [[0, 0.04], [6, -0.12]]),
    roll: key(t, [[0, 0], [6, 0.02]]),
  }),
  s4_snap: t => mkCam({
    x: key(t, [[0, 60], [5, 200]]), y: key(t, [[0, 980], [5, 760]]),
    z: key(t, [[0, 1150], [5, 1400]]), pitch: key(t, [[0, 0.5], [5, 0.18]]), yaw: key(t, [[0, 0], [5, 0.1]]),
  }),
  s5_city: t => mkCam({
    x: key(t, [[0, -700], [7, 380]]), y: key(t, [[0, 520], [7, 360]]),
    z: key(t, [[0, 3600], [7, 2950]]), pitch: key(t, [[0, 0.06], [7, 0.02]]), yaw: key(t, [[0, -0.22], [7, 0.18]]),
    fov: key(t, [[0, 1.0], [7, 1.1]]),
  }),
  s6_run: t => mkCam({
    x: key(t, [[0, -120], [6, 40]]), y: key(t, [[0, 150], [6, 130]]),
    z: key(t, [[0, 900], [6, 760]]), pitch: key(t, [[0, 0.02], [6, 0.05]]), yaw: key(t, [[0, 0.07], [6, -0.05]]),
  }),
  s7_leap: t => mkCam({
    x: key(t, [[0, 120], [5, -60]]), y: key(t, [[0, 240], [5, 320]]),
    z: key(t, [[0, 1400], [5, 1600]]), pitch: key(t, [[0, 0.02], [5, 0.16]]), yaw: key(t, [[0, -0.05], [5, 0.08]]),
  }),
};

// ---------------------------------------------------------------- 每个镜头自己的前景表演（agent / 字幕 / 片名）
const ACTS = {
  s1_orbit: (g, t, lt, cam) => {
    // 轨道段：电梯顶舱像夹具一样咬在系缆上，缓缓往下滑
    const cx = W * 0.5, cy = H * 0.33 + lt * 16;
    const cw = 250, ch = 120;
    // 夹具（左右两瓣夹住缆）
    g.fillStyle = '#080d18';
    g.fillRect(cx - 52, cy - ch / 2 - 34, 34, 52);
    g.fillRect(cx + 18, cy - ch / 2 - 34, 34, 52);
    // 舱体：上宽下窄的梯形 + 斜切底
    g.beginPath();
    g.moveTo(cx - cw / 2, cy - ch / 2);
    g.lineTo(cx + cw / 2, cy - ch / 2);
    g.lineTo(cx + cw / 2 - 26, cy + ch / 2 - 10);
    g.lineTo(cx - cw / 2 + 26, cy + ch / 2 - 10);
    g.closePath();
    const cg = g.createLinearGradient(cx - cw / 2, 0, cx + cw / 2, 0);
    cg.addColorStop(0, '#111a2c'); cg.addColorStop(0.45, '#0a1120'); cg.addColorStop(1, '#060a14');
    g.fillStyle = cg; g.fill();
    // 舷窗（一排，微微呼吸）
    for (let i = 0; i < 6; i++) {
      const a = 0.32 + 0.28 * Math.sin(t * 1.8 + i * 0.7);
      g.fillStyle = i % 3 === 2 ? `rgba(255,190,120,${a})` : `rgba(150,215,255,${a})`;
      g.fillRect(cx - cw / 2 + 28 + i * 36, cy - 6, 24, 20);
    }
    // 顶灯 + 识别灯
    g.fillStyle = 'rgba(160,220,255,.5)'; g.fillRect(cx - cw / 2, cy - ch / 2, cw, 3);
    g.fillStyle = `rgba(255,${50 + 70 * Math.abs(Math.sin(t * 4)) | 0},45,.95)`;
    g.fillRect(cx - cw / 2 + 6, cy - ch / 2 + 6, 6, 6);
    // 底部推进器辉光
    const tg = g.createRadialGradient(cx, cy + ch / 2 - 4, 2, cx, cy + ch / 2 + 26, 90);
    tg.addColorStop(0, 'rgba(140,205,255,.5)'); tg.addColorStop(1, 'rgba(90,150,255,0)');
    g.fillStyle = tg; g.beginPath(); g.ellipse(cx, cy + ch / 2 + 4, 96, 30, 0, 0, 7); g.fill();
    // 舱体右侧冷边光
    g.fillStyle = 'rgba(140,195,245,.4)'; g.fillRect(cx + cw / 2 - 3, cy - ch / 2, 3, ch * 0.86);
  },
  s2_climb: (g, t, lt, cam) => {
    // 攀爬中的特工：贴着缆往上，带一根缆绳
    const y = H * 0.62 - lt * 46 + Math.sin(t * 8) * 3;
    drawWire(g, W * 0.5 + 4, y - 80, W * 0.5 + 4, -100, t, 4);
    drawAgent(g, W * 0.5 + 6, y, 82, t, lt > 3.4 ? 'leap' : 'stand', 1);
    rim(g, W * 0.5 + 6, y, 82, lt > 3.4 ? 'leap' : 'stand');
    // 上升气流
    for (const p of P.particles(26, 11, t * 2, { x0: W * 0.42, x1: W * 0.58, y1: H, speed: 420, drift: 10, life: 1.6 })) {
      g.fillStyle = `rgba(180,220,255,${0.35 * (1 - p.q)})`; g.fillRect(p.x, p.y, 2, 12);
    }
  },
  s3_charge: (g, t, lt, cam) => {
    // 手上捏着起爆器的剪影 + 抬头
    drawAgent(g, W * 0.18, H * 0.93, 150, t, 'stand', 1);
    rim(g, W * 0.18, H * 0.93, 150, 'stand');
    // 电缆上掉下来的电火花
    for (const p of P.particles(50, 77, t * 2.2, { x0: W * 0.46, x1: W * 0.54, y0: -20, y1: H * 0.9, speed: 120, drift: 220, life: 1.5 })) {
      const a = 1 - p.q;
      g.fillStyle = `rgba(255,${170 + 70 * a | 0},120,${0.8 * a})`;
      g.fillRect(p.x, p.y, 2, 2 + 5 * a);
    }
    const blink = (t % 0.5) < 0.25;
    g.fillStyle = blink ? '#ff3b2f' : '#7a1408'; g.beginPath(); g.arc(W * 0.18 + 40, H * 0.93 - 150, 7, 0, 7); g.fill();
  },
  s4_snap: (g, t, lt, cam) => {
    drawAgent(g, W * 0.16, H * 0.9, 120, t, 'hurt');
    rim(g, W * 0.16, H * 0.9, 120, 'hurt');
  },
  s5_city: (g, t, lt, cam) => {
    // 地平线火墙：整座城市在烧（前景唯一的光源，让剪影立起来）
    const fw = g.createLinearGradient(0, H * 0.55, 0, H * 0.98);
    fw.addColorStop(0, 'rgba(255,120,40,0)');
    fw.addColorStop(0.55, 'rgba(255,120,50,.16)');
    fw.addColorStop(1, 'rgba(255,150,70,.34)');
    g.fillStyle = fw; g.fillRect(0, H * 0.55, W, H * 0.45);

    // 倒塌中/已倒的巨楼残桩（贴着地平线，比远处的楼大很多）
    for (let i = 0; i < 5; i++) {
      const x = W * (0.0 + i * 0.235) + Math.sin(t * 0.6 + i) * 6;
      const lean = (U.hash(i, 54) > .5 ? 1 : -1) * (0.06 + U.hash(i, 51) * 0.34);
      const hh = (170 + U.hash(i, 52) * 300) * (1 - ss(0.1, 6, lt) * 0.12);
      const ww = 62 + U.hash(i, 53) * 96;
      g.save(); g.translate(x, H * 0.96); g.rotate(lean);
      g.fillStyle = '#05070e'; g.fillRect(-ww / 2, -hh, ww, hh + 40);
      // 顶端锯口
      g.beginPath(); g.moveTo(-ww / 2, -hh);
      for (let k = 0; k <= 6; k++) g.lineTo(-ww / 2 + k * ww / 6, -hh - (U.hash(i * 7 + k, 55) * 26));
      g.lineTo(ww / 2, -hh); g.closePath(); g.fill();
      // 零星窗口 + 顶上的火
      for (let w0 = 0; w0 < 12; w0++) {
        if (U.hash(i * 13 + w0, 56) < 0.6) continue;
        g.fillStyle = `rgba(255,${150 + 80 * U.hash(w0, 57) | 0},80,${0.3 + 0.4 * Math.sin(t * 4 + w0)})`;
        g.fillRect(-ww / 2 + 8 + (w0 % 3) * (ww - 16) / 3, -hh + 14 + ((w0 / 3) | 0) * 34, 12, 14);
      }
      g.save(); g.globalCompositeOperation = 'lighter';
      const gr = g.createRadialGradient(0, -hh, 2, 0, -hh, ww * 0.75);
      gr.addColorStop(0, `rgba(255,150,70,${0.34 + 0.12 * Math.sin(t * 6 + i)})`); gr.addColorStop(1, 'rgba(255,50,20,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(0, -hh, ww * 0.75, 0, 7); g.fill(); g.restore();
      // 冷边光，避免整片发黄
      g.strokeStyle = 'rgba(120,180,235,.35)'; g.lineWidth = 2.5;
      g.beginPath(); g.moveTo(-ww / 2, -hh); g.lineTo(-ww / 2, 6); g.stroke();
      g.restore();
    }

    // 从倒塌楼体里飞出来的碎块（大、清楚、带火）
    for (let i = 0; i < 10; i++) {
      const q = (lt * 0.55 + U.hash(i, 61)) % 1;
      const x = W * (0.1 + U.hash(i, 62) * 0.9) + q * 90;
      const y = H * 0.9 - q * H * 0.75 + q * q * 200;
      const sz = (16 + U.hash(i, 63) * 26) * (1 - q * 0.45);
      g.save(); g.translate(x, y); g.rotate(q * 8 + i);
      g.fillStyle = `rgba(10,13,22,${0.95 - q * 0.5})`; g.fillRect(-sz / 2, -sz / 3, sz, sz * 0.66);
      g.fillStyle = `rgba(255,140,60,${0.5 * (1 - q)})`; g.fillRect(-sz / 2, -sz / 3, sz, 2);
      g.restore();
    }

    // 火花雨 + 街面逃散的人
    for (const p of P.particles(80, 21, t, { y1: H * 0.95, speed: 240, drift: 150, life: 2.6 })) {
      g.fillStyle = `rgba(255,${130 + 100 * (1 - p.q) | 0},70,${0.7 * (1 - p.q)})`;
      g.fillRect(p.x, p.y, 2, 2 + p.s * 4);
    }
    const walk = P.particles(14, 3, t * 1.6, { y0: H * 0.985, y1: H * 1.0, x0: -200, x1: W + 200, speed: 0, drift: 0, life: 9 });
    for (const p of walk) {
      const dir = p.id % 2 ? -1 : 1, sp = 220 + (p.id % 5) * 70;
      const x = ((p.x + dir * lt * sp) % (W + 500) + W + 500) % (W + 500) - 250;
      drawAgent(g, x, H * 0.95 + (p.id % 4) * 8, 72 + (p.id % 3) * 20, t + p.id, 'run', dir);
    }
  },
  s6_run: (g, t, lt, cam) => {
    // 中景：特工朝镜头右侧狂奔，身后是塌下来的楼
    const fx = 0.3 + 0.42 * ss(0, 6, lt);                 // 屏幕横向 30% → 72%
    const x = W * fx, y = H * 0.94 + Math.sin(lt * 9) * 6;
    const sz = key(lt, [[0, 250], [6, 330]]);
    // 地面反光（火烧云打在地上）
    const fg = g.createLinearGradient(0, H * 0.6, 0, H);
    fg.addColorStop(0, 'rgba(255,120,50,0)'); fg.addColorStop(1, 'rgba(255,110,50,.26)');
    g.fillStyle = fg; g.fillRect(0, H * 0.6, W, H * 0.4);
    // 影
    g.fillStyle = 'rgba(0,0,0,.45)'; g.beginPath(); g.ellipse(x, y + 6, sz * 0.42, sz * 0.07, 0, 0, 7); g.fill();
    drawAgent(g, x, y, sz, t, 'run', 1);
    rim(g, x, y, sz, 'run', 1, 'rgba(255,205,155,.9)');
    // 脚下的尘土被踢起
    for (const p of P.particles(40, 33, t, { x0: x - 60, x1: x + 40, y0: y - 20, y1: y + 10, speed: 30, drift: 200, life: 1.4 })) {
      g.fillStyle = `rgba(120,100,84,${0.28 * (1 - p.q)})`;
      g.beginPath(); g.arc(p.x, p.y, 5 + p.q * 22, 0, 7); g.fill();
    }
    // 头顶坠落的碎片
    for (let i = 0; i < 8; i++) {
      const q = ((t * 0.55 + i * 0.15) % 1);
      const dx = W * (0.05 + U.hash(i, 4) * 0.9), dy = -80 + q * H * 0.85;
      const sz2 = 10 + U.hash(i, 6) * 26;
      g.save(); g.translate(dx, dy); g.rotate(t * 3 + i);
      g.fillStyle = 'rgba(12,16,28,.95)'; g.fillRect(-sz2, -sz2 * 0.55, sz2 * 2, sz2 * 1.1);
      g.fillStyle = `rgba(255,130,60,${0.45 * (1 - q)})`; g.fillRect(-sz2, -sz2 * 0.55, sz2 * 2, 2.5);
      g.restore();
      // 尾烟
      g.fillStyle = `rgba(70,60,56,${0.18 * (1 - q)})`;
      g.beginPath(); g.arc(dx + 6, dy - 40, sz2 * 1.6 * (0.5 + q), 0, 7); g.fill();
    }
  },
  s7_leap: (g, t, lt, cam) => {
    // 从炸断的楼沿跃出：抛物线 + 缆绳，最后切到黑场前定住
    // 脚下的破碎楼沿
    g.fillStyle = '#0a0d18';
    g.beginPath(); g.moveTo(-40, H * 0.86); g.lineTo(W * 0.34, H * 0.78); g.lineTo(W * 0.34, H); g.lineTo(-40, H); g.closePath(); g.fill();
    g.fillStyle = 'rgba(255,120,60,.25)'; g.fillRect(-40, H * 0.86, W * 0.38, 6);
    const q = clamp(lt / 2.8);
    const x = lerp(W * 0.22, W * 0.66, q), y = H * 0.74 - Math.sin(q * Math.PI) * 300 + q * 170;
    drawWire(g, x - 10, y - 120, x - 300, -140, t, 14);
    drawAgent(g, x, y, 240, t, 'leap', 1);
    rim(g, x, y, 240, 'leap', 1, 'rgba(255,205,160,.9)');
    // 身后爆炸
    const k = ss(0.1, 1.3, lt);
    if (k > 0 && k < 1) {
      const gr = g.createRadialGradient(W * 0.2, H * 0.62, 4, W * 0.2, H * 0.62, 420 * k);
      gr.addColorStop(0, `rgba(255,250,220,${0.9 * (1 - k)})`); gr.addColorStop(0.4, `rgba(255,150,70,${0.6 * (1 - k)})`); gr.addColorStop(1, 'rgba(255,90,40,0)');
      g.fillStyle = gr; g.beginPath(); g.arc(W * 0.2, H * 0.62, 420 * k, 0, 7); g.fill();
    }
  },
};

// ---------------------------------------------------------------- HUD 叠层（电影感：网格、代码、倒计时）
const hud = {
  grid(g, t, a = 0.16) {
    g.save(); g.strokeStyle = `rgba(120,200,255,${a})`; g.lineWidth = 1.5;
    for (let x = 0; x <= W; x += 120) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }
    for (let y = 0; y <= H; y += 120) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
    g.restore();
  },
  cross(g, x, y, r, t, col = 'rgba(160,230,255,.8)') {
    g.save(); g.strokeStyle = col; g.lineWidth = 2;
    g.beginPath(); g.arc(x, y, r, 0, 7); g.stroke();
    g.beginPath(); g.moveTo(x - r * 1.6, y); g.lineTo(x - r * 0.5, y); g.moveTo(x + r * 0.5, y); g.lineTo(x + r * 1.6, y); g.stroke();
    g.beginPath(); g.moveTo(x, y - r * 1.6); g.lineTo(x, y - r * 0.5); g.moveTo(x, y + r * 0.5); g.lineTo(x, y + r * 1.6); g.stroke();
    g.restore();
  },
  code(g, t, x, y, n = 8, col = 'rgba(140,220,255,.45)') {
    g.save(); g.font = '16px "JetBrainsMono-400", monospace'; g.fillStyle = col;
    const rows = ['ELEVATOR-07 // CABLE TENSION 4.2e9 N', 'ORBITAL RING α  PHASE 0.42', 'CORE TEMP  +1284 °C', 'SNAP PREDICTED  T-00:00:04', 'EVAC CITY-9  ██████░░░░ 62%', 'AGENT  K-17  LINK OK', 'IMPACT VECTOR  →  azimuth 221°', 'AUTHORIZE  ▶▶  SKYSNAP'];
    for (let i = 0; i < n; i++) g.fillText(rows[i % rows.length], x, y + i * 26);
    g.restore();
  },
  timer(g, t, a) {
    const after = t >= 22;
    const left = after ? t - 22 : 22 - t;
    const mm = String(Math.floor(left / 60)).padStart(2, '0'), ssx = String(Math.floor(left % 60)).padStart(2, '0'), cs = String(Math.floor((left % 1) * 100)).padStart(2, '0');
    g.save(); g.textAlign = 'left'; g.globalAlpha = a;
    g.font = '600 20px "PuHui-Medium"'; g.fillStyle = after ? 'rgba(255,120,100,.9)' : 'rgba(190,225,255,.7)';
    g.fillText(after ? 'SKYSNAP // IMPACT' : 'SKYSNAP // COUNTDOWN', 96, 108);
    g.font = '800 96px "PuHui-Heavy", "NotoSansSC-900"';
    g.fillStyle = after ? '#ff6a52' : (left < 6 ? '#ff4b3a' : '#dff4ff');
    g.fillText(after ? `T+${ssx}.${cs}` : `${mm}:${ssx}.${cs}`, 92, 196);
    g.restore();
  },
  bars(g, k = 0.06) {                                          // 电影遮幅
    g.fillStyle = '#000'; g.fillRect(0, 0, W, H * k); g.fillRect(0, H * (1 - k), W, H * k);
  },
  title(g, a) {
    g.save(); g.globalAlpha = a; g.textAlign = 'center';
    g.fillStyle = '#fff'; g.font = '800 150px "PuHui-Heavy", "NotoSansSC-900"'; g.fillText('SKYSNAP', W / 2, H / 2 + 10);
    g.fillStyle = 'rgba(180,225,255,.85)'; g.font = '600 30px "PuHui-Medium"'; g.fillText('4 0   S E C O N D S   O F   C O L L A P S E', W / 2, H / 2 + 78);
    g.restore();
  },
};

// ---------------------------------------------------------------- 世界绘制（每个镜头 = 天空→环→城→地→系缆→火）
function world(g, cam, tLocal, tGlobal) {
  const T = tGlobal ?? tLocal;                        // 状态用全片时间；相机用本镜时间
  const st = skyState(T);
  look.sky(g, T, cam);
  look.ring(g, cam, T);
  look.wreck(g, cam, T);
  look.city(g, cam, T);
  look.ground(g, cam, T);
  look.cable(g, cam, T);
  look.fire(g, cam, T);
  return st;
}

// 云/雾（镜头 1-4 用）
function atmosphere(g, t, cam, strength = 1) {
  if (strength <= 0) return;
  for (let i = 0; i < 9; i++) {
    const x = ((i * 340 + t * (18 + i * 6)) % (W + 700)) - 350;
    const y = 200 + U.hash(i, 2) * 620;
    const r = 320 + U.hash(i, 6) * 520;
    const gr = g.createRadialGradient(x, y, 10, x, y, r);
    gr.addColorStop(0, `rgba(120,150,220,${0.1 * strength})`); gr.addColorStop(1, 'rgba(120,150,220,0)');
    g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
  }
}

// ---------------------------------------------------------------- 每个镜头的 draw
function drawShot(id, style) {
  const shot = SHOTS.find(s => s.id === id);
  const camFn = CAMS[id];
  const base = (g, lt, t, k) => {                   // 只画世界（不含 HUD / 片名），供风格层重画
    g.save(); if (k !== 1) g.scale(k, k);
    const cam = camFn(lt, t);
    const gFull = g;
    // 相机 roll（压角）
    const st = skyState(t);
    if (cam.roll) { g.save(); g.translate(W / 2, H / 2); g.rotate(cam.roll); g.translate(-W / 2, -H / 2); }
    world(g, cam, lt, t);
    if (id === 's1_orbit' || id === 's2_climb' || id === 's3_charge' || id === 's4_snap') atmosphere(g, t, cam, id === 's4_snap' ? 0.6 : 1);
    if (cam.roll) g.restore();
    // 前景表演
    if (ACTS[id]) ACTS[id](g, lt, t, cam);
    g.restore();
  };
  return (g, lt, t) => {
    const RW = (window.__size && window.__size[0]) || W, RH = (window.__size && window.__size[1]) || H;
    const k = RW / W, st = (window.__STYLE || style);
    base(g, lt, t, k);
    if (st && window.STYLE_FX && window.STYLE_FX[st]) window.STYLE_FX[st](g, lt, t, RW, RH);
    g.save(); if (k !== 1) g.scale(k, k);
    const shot2 = shot;
    // HUD
    if (shot2.hud) {
      hud.bars(g);
      hud.grid(g, t, id === 's1_orbit' ? 0.1 : 0.07);
      hud.cross(g, W * 0.5, H * 0.5, 46 + Math.sin(t * 2) * 5, t);
      hud.code(g, t, 96, H - 300, 6);
      if (id !== 's1_orbit') hud.timer(g, t, 1);
      if (id === 's4_snap') {                                  // 断裂瞬间：红屏闪 + 冲击波
        const k = ss(SNAP_T - 0.05, SNAP_T + 0.12, t);
        if (k > 0 && k < 1) { g.fillStyle = `rgba(255,255,255,${0.75 * (1 - k)})`; g.fillRect(0, 0, W, H); }
      }
    }
    // 镜头 7 之后：片名
    if (id === 's7_leap') {
      const k = ss(2.2, 3.1, lt);
      if (k > 0) { g.fillStyle = `rgba(0,0,0,${0.86 * k})`; g.fillRect(0, 0, W, H); hud.title(g, k); }
      hud.bars(g);
    }
    g.restore();
  };
}

// ---------------------------------------------------------------- 注册
const ids = SHOTS.map(s => s.id);
window.SKY = { SHOTS, world, look, hud, mkCam, proj, skyState, drawAgent, keys: { ease, seg, key } };
ids.forEach(id => { SCENES[id] = { draw: drawShot(id) }; });
window.__SKY_READY = true;
})();
