// SKYSNAP · 40 秒 · 镜头表（每个镜头 dur 用秒；同一支片子换风格只改 style 名）
window.PUNCH = 0;                      // 电影感：不要节拍冲击
window.SCENE_LIBS = ['demos/skysnap/skysnap.js'];
window.__STYLE = window.__STYLE || null;
// 画布尺寸由 huashu-run 的 --width 决定（window.FILM_SIZE），默认 1920×1080   // --style 走 huashu-run 注入；这里留空 = 原版 look
window.ERAS = [
  { id: 's1_orbit',  dur: 5.6 },                                        // 轨道上空的系缆 + 顶舱
  { id: 's2_climb',  dur: 5.4, transition: { type: 'fadeShift', dur: 0.22 } },   // 特工攀爬
  { id: 's3_charge', dur: 6.0, transition: { type: 'fadeShift', dur: 0.22 } },   // 蓄能、裂纹、倒计时
  { id: 's4_snap',   dur: 5.0, transition: { type: 'cut',  dur: 0.08 } },        // 断裂（硬切，闪白）
  { id: 's5_city',   dur: 7.0, transition: { type: 'whip', dur: 0.26 } },        // 环带扫城（甩镜）
  { id: 's6_run',    dur: 6.0, transition: { type: 'cut',  dur: 0.08 } },        // 街头奔跑
  { id: 's7_leap',  dur: 5.0, transition: { type: 'cut', dur: 0.04 } },        // 跃离 + 片名（硬切，不要白闪）
];
