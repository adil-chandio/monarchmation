# Brief — volcano-escape-30s
Format: 1080x1920 @30fps, 30.0s / 900 frames. Shots: village (0-5s), rim (5-8.4s),
escape (8.4-17.4s, rush 9.6-15.4s), safe (17.4-30s slow push-in).
Cast: Ash (knit preset, orange stripes), Sol (swept, guide formation beside hero).
Custom shader volcano.glsl (basalt/lava channels, tm pulse). Burst at t=8.0
(flash uniform + plume growth + fountain spray 7.9-9.8s).
Camera note: village/safe keys use dense uniform smoothstep keys — engine
isolated-jerk check (<5%) fails on sparse 3-4 key slow shots.
