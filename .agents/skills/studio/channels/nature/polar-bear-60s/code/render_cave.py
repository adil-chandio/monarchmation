#!/usr/bin/env python3
"""POLAR BEAR vs THE ICE AGE — cave-art look test (01_cave material layer).

Material pipeline re-expressed from 风格配方/01_cave.md in numpy + Pillow:
  1. rock relief: fbm height field -> finite-difference normals -> shade from
     one light source (upper-left), ochre palette mixed by two low-freq masks
  2. charcoal "fuzz + ink": every shape gets a dust halo, a solid charcoal mass,
     and is composited so the pigment follows the wall's bumps (paint eats rock)
  3. firelight: one warm radial with a flickering centre, embers, heavy vignette
  4. animals animate by two-pose flip (cave-card motion), not a smooth walk cycle

Shots in this test file: bear emerge, title, x-ray. The 60 s rebuild reuses this
module with the full SHOTS table once the look is approved.
"""
from __future__ import annotations

import argparse
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_bear as B   # rig, splines, mask helpers, type metrics

W, H, FPS = B.W, B.H, B.FPS
GROUND = B.GROUND

# --- 01_cave palette
ROCK_L = (206, 146, 90)      # #ce925a bright ochre
ROCK_D = (110, 68, 38)       # #6e4426 dark
ROCK_R = (182, 100, 58)      # #b6643a red patch
CHAR = (33, 21, 13)          # #21150d charcoal
CHAR_D = (22, 14, 9)
RED_O = (156, 53, 32)        # #9c3520 red ochre
CHALK = (234, 215, 181)      # #ead7b5 chalk
EMBER = (255, 224, 130)      # #ffe082
HAND = (142, 42, 26)         # #8e2a1a

_rng = np.random.default_rng(4242)


# ------------------------------------------------------------------ noise
def _grid_noise(h, w, cell, rng):
    gh, gw = int(h / cell) + 2, int(w / cell) + 2
    g = (rng.random((gh, gw)) * 255).astype(np.uint8)
    im = Image.fromarray(g, "L").resize((w, h), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255.0 - 0.5


def fbm(h, w, cell, octaves, rng, gain=0.5):
    out = np.zeros((h, w), np.float32)
    amp, tot, sc = 1.0, 0.0, cell
    for _ in range(octaves):
        out += amp * _grid_noise(h, w, sc, rng)
        tot += amp
        amp *= gain
        sc = max(1.6, sc * 0.42)
    return out / tot


# ------------------------------------------------------------------ rock wall (cached)
_WALL = None
_SHADE = None
_GRAIN = None


def build_wall():
    global _WALL, _SHADE, _GRAIN
    rng = np.random.default_rng(7)
    hgt = (fbm(H, W, 340, 4, rng) * 1.00 +
           fbm(H, W, 88, 3, rng) * 0.16 +
           fbm(H, W, 19, 2, rng) * 0.03)
    hgt -= hgt.min()
    hgt /= max(1e-6, hgt.max())
    # finite-difference normals (card: x52)
    gy, gx = np.gradient(hgt)
    nx, ny, nz = -gx * 52.0, -gy * 52.0, np.ones_like(hgt)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    L = np.array([-0.55, -0.62, 0.56], np.float32)
    L /= np.linalg.norm(L)
    dot = nx * L[0] + ny * L[1] + nz * L[2]
    shade = np.clip(0.5 + (dot - 0.56) * 0.9, 0, 1)

    m1 = (fbm(H, W, 520, 2, np.random.default_rng(21)) + 0.5)
    m2 = (fbm(H, W, 260, 2, np.random.default_rng(33)) + 0.5)
    t1 = np.clip(m1, 0, 1)
    base = np.zeros((H, W, 3), np.float32)
    for c in range(3):
        a_, b_, r_ = ROCK_D[c], ROCK_L[c], ROCK_R[c]
        col = a_ + (b_ - a_) * t1
        col = np.where(m2 > 0.62, col * 0.55 + r_ * 0.45, col)
        base[..., c] = col
    base *= (0.72 + shade * 0.55)[..., None]

    g1 = fbm(H, W, 3.2, 2, np.random.default_rng(5))
    g2 = fbm(H, W, 7.5, 2, np.random.default_rng(9))
    base += (g1 * 26 + g2 * 14)[..., None]

    # cracks: random walks, dark line with a +1.6px bright offset
    crack = np.zeros((H, W), np.float32)
    cimg = Image.new("L", (W, H), 0)
    cd = ImageDraw.Draw(cimg)
    r2 = np.random.default_rng(77)
    for k in range(11):
        x, y = r2.uniform(0, W), r2.uniform(0, H)
        a = r2.uniform(0, math.tau)
        pts = [(x, y)]
        for _ in range(r2.integers(20, 46)):
            a += r2.uniform(-0.45, 0.45)
            x += math.cos(a) * r2.uniform(14, 40)
            y += math.sin(a) * r2.uniform(14, 40)
            pts.append((x, y))
        cd.line(pts, fill=255, width=int(r2.uniform(1.5, 3.0)))
    cm = np.asarray(cimg.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255.0
    cmb = np.asarray(cimg.transform((W, H), Image.AFFINE, (1, 0, -1.6, 0, 1, -1.6)),
                     np.float32) / 255.0
    base = base * (1 - cm[..., None] * 0.75) + (np.array([176, 132, 96], np.float32) *
                                                (cmb * 0.10)[..., None])
    base = np.clip(base, 0, 255)
    _WALL = base
    _SHADE = shade
    _GRAIN = (fbm(H, W, 2.4, 2, np.random.default_rng(3)) +
              fbm(H, W, 5.0, 1, np.random.default_rng(4)))


def wall_rgb():
    if _WALL is None:
        build_wall()
    return _WALL.copy()


# ------------------------------------------------------------------ charcoal layer
def char_mask(shapes, blur=0.9):
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for sh in shapes:
        d.polygon(sh, fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur)) if blur else m


def pigment(img_rgb, mask, colour=CHAR, dust=0.0, alpha=1.0, evolve=None):
    """Composite charcoal pigment so it follows the rock relief (paint eats rock)."""
    if _WALL is None:
        build_wall()
    m = np.asarray(mask, np.float32) / 255.0
    g = _GRAIN if evolve is None else None
    if g is not None:
        m = m * (0.62 + 0.38 * (0.5 + g * 1.6))    # eaten / uneven edges
    if dust > 0:
        halo = np.asarray(mask.filter(ImageFilter.GaussianBlur(7.0)), np.float32) / 255.0
        m = np.clip(m + halo * dust * (0.25 + 1.9 * np.abs(_GRAIN)), 0, 1)
    a = (m * alpha)[..., None]
    shade = _SHADE[..., None]
    col = np.array(colour, np.float32) * (0.94 + 0.16 * (shade - 0.5))
    out = img_rgb * (1 - a) + col * a
    return np.clip(out, 0, 255)


def firelight(img_rgb, t, strength=1.0):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx = 980 + 40 * math.sin(t * 3.1) + 22 * math.sin(t * 7.3 + 1.2)
    cy = 520 + 26 * math.sin(t * 2.3)
    d = np.sqrt(((xx - cx) / 1080) ** 2 + ((yy - cy) / 760) ** 2)
    inten = (0.15 + 0.05 * (0.5 + 0.5 * math.sin(t * 8.5)) + 0.02 * math.sin(t * 21)) * strength
    f = np.clip(1 - d, 0, 1) ** 1.5 * inten
    warm = np.array(EMBER, np.float32)
    out = img_rgb + warm[None, None, :] * (f * 2.4)[..., None]
    # cool rim so the fire does not wash the whole wall
    v = np.clip(d - 0.95, 0, 1) ** 1.3
    out = out * (1 - (v * 0.55)[..., None])
    return np.clip(out, 0, 255)


def embers(img_rgb, t, count=34):
    yy, xx = np.mgrid[0:H, 0:W]
    out = img_rgb
    for i in range(count):
        ph = i * 1.617
        speed = 46 + (i * 37) % 60
        y = 1120 - ((t * speed + i * 71) % 1180)
        x = (i * 173 + 60 * math.sin(t * 1.7 + ph)) % W
        life = max(0.0, math.sin(((t * speed + i * 71) % 1180) / 1180 * math.pi))
        r = 1.6 + (i % 4) * 0.9
        a = life * (0.32 + 0.30 * abs(math.sin(t * 6 + i)))
        if a < 0.02:
            continue
        x0, x1 = int(max(0, x - 8)), int(min(W, x + 9))
        y0, y1 = int(max(0, y - 8)), int(min(H, y + 9))
        if x1 <= x0 or y1 <= y0:
            continue
        sub = out[y0:y1, x0:x1]
        dy, dx = np.mgrid[y0:y1, x0:x1]
        dd = np.sqrt((dx - x) ** 2 + (dy - y) ** 2)
        core = np.clip(1 - dd / (r * 3.6), 0, 1) ** 2 * a
        sub += np.array(EMBER, np.float32) * core[..., None] * 2.2
    return np.clip(out, 0, 255)


def finish(img_rgb, t):
    a = firelight(img_rgb, t)
    a = embers(a, t)
    return Image.fromarray(a.astype(np.uint8), "RGB")


# ------------------------------------------------------------------ chalk type
def _warp(a, seed, amp=2.6):
    """Wobble the glyph tile so the letters are hand-placed, not typeset."""
    h, w = a.shape
    cols = np.arange(w)
    dy = (amp * np.sin(cols * 0.021 + seed * 1.7) +
          amp * 0.7 * np.sin(cols * 0.0067 + seed * 2.3)).astype(int)
    out = np.zeros_like(a)
    for x in range(w):
        out[:, x] = np.roll(a[:, x], int(dy[x]))
    rows = np.arange(h)
    dx = (amp * 0.45 * np.sin(rows * 0.055 + seed * 3.1)).astype(int)
    out2 = np.zeros_like(out)
    for y in range(h):
        out2[y, :] = np.roll(out[y, :], int(dx[y]))
    return out2


def chalk(img_rgb, xy, text, size, tracking=4, fill=CHALK, outline=False, seed=0,
          alpha=1.0, dust=0.55):
    """Chalk on rock: solid pigment, eaten edges, dust — never an outlined sticker."""
    w = B.text_w(text, size, tracking)
    asc, desc = B.fnt(size).getmetrics()
    tw, th = w + 80, asc + desc + 60
    tile = Image.new("L", (tw, th), 0)
    B.draw_tracked(ImageDraw.Draw(tile), (40, 30), text, size, 255, tracking)
    arr = np.asarray(tile, np.float32) / 255.0
    arr = _warp(arr, seed, amp=max(1.6, size * 0.022))
    # dry chalk: uneven coverage
    yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]].astype(np.float32)
    g = (np.sin(xx * 0.09 + yy * 0.05) * np.sin(yy * 0.11 - seed) +
         np.sin(xx * 0.031 + yy * 0.043 + seed * 2)) * 0.25 + 0.5
    arr = np.clip(arr * (0.40 + 0.95 * g), 0, 1)
    sp = np.random.default_rng(seed + 77).random(arr.shape).astype(np.float32)
    arr = np.clip(arr * (0.80 + 0.34 * sp), 0, 1)
    if alpha < 1.0:
        arr *= alpha
    t2 = Image.fromarray((arr * 255).astype(np.uint8), "L")
    halo = np.asarray(t2.filter(ImageFilter.GaussianBlur(7.0)), np.float32) / 255.0
    if dust > 0:
        img_rgb = paste_tile(img_rgb, Image.fromarray((halo * 255).astype(np.uint8), "L"),
                             xy, fill, dust * 0.22 * alpha, seed)
    return paste_tile(img_rgb, t2, xy, fill, 1.0, seed)


def paste_tile(img_rgb, mask_L, xy, colour, alpha, seed=0):
    x0, y0 = int(xy[0]), int(xy[1])
    mw, mh = mask_L.size
    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(W, x0 + mw), min(H, y0 + mh)
    if dx1 <= dx0 or dy1 <= dy0:
        return img_rgb
    m = np.asarray(mask_L.crop((sx0, sy0, sx0 + (dx1 - dx0), sy0 + (dy1 - dy0))),
                   np.float32) / 255.0
    a = (m * alpha)[..., None]
    sub = img_rgb[dy0:dy1, dx0:dx1]
    col = np.array(colour, np.float32)
    img_rgb[dy0:dy1, dx0:dx1] = sub * (1 - a) + col * a
    return img_rgb


# ------------------------------------------------------------------ subject
def _map(pts, x, yg, s, rot=0.0):
    out = []
    ca, sa = math.cos(rot), math.sin(rot)
    for (lx, ly) in pts:
        dx = (lx - 0.5) * s
        dy = -(1.0 - ly) * s * B.YS
        out.append((x + dx * ca - dy * sa, yg + dx * sa + dy * ca))
    return out


def animal_shape(pose="stand", phase=0.0):
    """Union of primitives. local: x 0=nose .. 1=rump, y 0=back .. 1=feet (facing left)."""
    E, P = [], []
    bob = 0.008 * math.sin(phase)
    sw = 0.055 * math.sin(phase) if pose == "walk" else 0.0
    E.append((0.345, 0.272 + bob, 0.132, 0.238))   # shoulder hump (highest point)
    E.append((0.548, 0.288 + bob, 0.198, 0.212))   # barrel
    E.append((0.756, 0.296 + bob, 0.146, 0.210))   # haunch
    E.append((0.330, 0.396 + bob, 0.100, 0.108))   # chest
    P.append([(0.170, 0.268 + bob), (0.292, 0.098 + bob), (0.352, 0.220 + bob),
              (0.334, 0.430 + bob), (0.240, 0.400 + bob), (0.180, 0.356 + bob)])
    E.append((0.146, 0.292 + bob, 0.072, 0.076))   # skull
    E.append((0.196, 0.348 + bob, 0.060, 0.054))   # jowl
    E.append((0.236, 0.396 + bob, 0.070, 0.050))   # throat
    P.append([(0.058, 0.302 + bob), (0.098, 0.284 + bob), (0.126, 0.286 + bob),
              (0.130, 0.368 + bob), (0.092, 0.388 + bob), (0.062, 0.370 + bob)])
    E.append((0.178, 0.230 + bob, 0.027, 0.030))   # ear
    E.append((0.898, 0.290 + bob, 0.024, 0.034))   # tail
    for hx, sgn in ((0.316, 1), (0.404, -1), (0.752, -1), (0.862, 1)):
        k = hx + sw * 0.55 * sgn
        a_ = hx + sw * 1.25 * sgn
        P.append([(hx - 0.038, 0.430 + bob), (hx + 0.038, 0.430 + bob),
                  (k + 0.032, 0.690), (a_ + 0.028, 0.930), (a_ + 0.036, 1.0),
                  (a_ - 0.036, 1.0), (a_ - 0.026, 0.930), (k - 0.030, 0.690)])
    return E, P


def animal_mask(x, yg, s, pose="stand", phase=0.0, rot=0.0):
    E, P = animal_shape(pose, phase)
    lay = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(lay)
    for (cx, cy, rx, ry) in E:
        c = _map([(cx, cy)], x, yg, s, rot)[0]
        d.ellipse([c[0] - rx * s, c[1] - ry * s * B.YS * (s / s),
                   c[0] + rx * s, c[1] + ry * s * B.YS], fill=255)
    for p in P:
        d.polygon(_map(p, x, yg, s, rot), fill=255)
    return lay


def cave_bear(img_rgb, x, yg, s, pose, phase, t, dust=0.85, alpha=1.0, facing=-1):
    """Cave-painted animal: pigment mass, scratched contours, overshoot strokes."""
    rot = getattr(cave_bear, "_rot", 0.0)
    m = animal_mask(x, yg, s, pose, phase, rot)
    img_rgb = pigment(img_rgb, m, CHAR, dust=dust, alpha=alpha)
    m_arr = np.asarray(m, np.float32) / 255.0
    yy = np.mgrid[0:H, 0:W][0].astype(np.float32)
    dens = np.clip((yy - (yg - s * B.YS * 0.95)) / (s * B.YS * 0.55), 0, 1) * m_arr
    img_rgb = img_rgb * (1 - 0.22 * dens[..., None])

    # scratched contours inside the mass
    lines = Image.new("L", (W, H), 0)
    ld = ImageDraw.Draw(lines)
    def L(pts, w=2.6):
        ld.line(_map(pts, x, yg, s, rot), fill=255, width=int(max(2, w * s / 700)))
    L([(0.330, 0.062), (0.450, 0.086), (0.560, 0.090), (0.680, 0.074), (0.790, 0.070)], 3.0)
    L([(0.336, 0.060), (0.322, 0.240), (0.336, 0.390), (0.372, 0.480)], 2.4)   # shoulder
    L([(0.790, 0.070), (0.842, 0.190), (0.830, 0.330), (0.786, 0.450)], 2.4)   # haunch
    for k in range(3):
        L([(0.440 + k * 0.075, 0.330), (0.452 + k * 0.075, 0.500)], 1.7)       # ribs
    L([(0.120, 0.290), (0.150, 0.300), (0.170, 0.316)], 2.0)                   # brow
    img_rgb = pigment(img_rgb, lines.filter(ImageFilter.GaussianBlur(0.9)), CHAR_D, dust=0.30)

    # overshoot strokes: the line keeps going past the body, like a real brush
    ov = Image.new("L", (W, H), 0)
    od = ImageDraw.Draw(ov)
    def O(a_pt, b_pt, w0, w1=0.0):
        p0 = _map([a_pt], x, yg, s, rot)[0]
        p1 = _map([b_pt], x, yg, s, rot)[0]
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        ln = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        od.polygon(B.taper_stroke(p0, ang, ln, w0 * s, w1 * s, n=9), fill=255)
    O((0.300, 0.100), (0.230, 0.196), 0.022)        # neck top overshoot
    O((0.870, 0.190), (0.930, 0.250), 0.020)        # rump overshoot
    O((0.360, 0.446), (0.352, 0.516), 0.014)        # chest overshoot
    ov = ov.filter(ImageFilter.GaussianBlur(1.4))
    img_rgb = pigment(img_rgb, ov, CHAR, dust=dust * 0.7, alpha=alpha)

    # chalk: spine slip + eye ring + muzzle tip
    chalk = Image.new("L", (W, H), 0)
    cd = ImageDraw.Draw(chalk)
    sp = _map([(0.330, 0.058), (0.450, 0.082), (0.560, 0.086), (0.700, 0.068), (0.788, 0.066)],
              x, yg, s, rot)
    cd.line([(px, py + s * 0.005) for (px, py) in sp], fill=255, width=int(max(2, s * 0.0042)))
    ex, ey = _map([(0.140, 0.276)], x, yg, s, rot)[0]
    r = s * 0.014
    cd.ellipse([ex - r, ey - r * 1.1, ex + r, ey + r * 1.1], outline=255, width=int(max(2, s * 0.004)))
    cd.ellipse([ex - r * 0.45, ey - r * 0.5, ex + r * 0.45, ey + r * 0.5], fill=255)
    # ear inner line
    er = _map([(0.178, 0.230)], x, yg, s, rot)[0]
    cd.arc([er[0] - s * 0.020, er[1] - s * 0.020, er[0] + s * 0.020, er[1] + s * 0.020],
           200, 340, fill=255, width=int(max(2, s * 0.003)))
    img_rgb = img_rgb + np.array(CHALK, np.float32) * (
        (np.asarray(chalk.filter(ImageFilter.GaussianBlur(2.0)), np.float32) / 255.0) *
        0.55 * alpha)[..., None]

    # nostril
    nx_, ny_ = _map([(0.074, 0.336)], x, yg, s, rot)[0]
    nos = Image.new("L", (W, H), 0)
    rr = s * 0.010
    ImageDraw.Draw(nos).ellipse([nx_ - rr, ny_ - rr, nx_ + rr, ny_ + rr], fill=255)
    img_rgb = pigment(img_rgb, nos.filter(ImageFilter.GaussianBlur(0.6)), CHAR_D)
    return np.clip(img_rgb, 0, 255)


def pose_flip(t, rate=4.5):
    """Cave-card motion: two poses, stepped (not interpolated)."""
    step = math.floor(t * rate)
    return math.pi * 0.5 if step % 2 == 0 else math.pi * 1.5


def ground(img_rgb, y, t, x0=0, x1=W, alpha=0.75):
    """Cave floor: one wobbly charcoal stroke plus ash speckles."""
    line = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(line)
    pts = [(px, y + 5 * math.sin(px * 0.004 + 1.3) + 3 * math.sin(px * 0.011))
           for px in range(x0, x1, 12)]
    d.line(pts, fill=255, width=4)
    d.line([(px, py + 9) for (px, py) in pts], fill=90, width=2)
    line = line.filter(ImageFilter.GaussianBlur(1.4))
    img_rgb = pigment(img_rgb, line, CHAR, dust=0.5, alpha=alpha)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    ash = np.clip((yy - y) / 70.0, 0, 1) * np.clip((H - yy) / 120.0, 0, 1)
    ash *= (0.5 + 0.5 * np.sin(xx * 0.05 + t))
    img_rgb = img_rgb + np.array(CHALK, np.float32) * (ash * 0.05)[..., None]
    return np.clip(img_rgb, 0, 255)


# ------------------------------------------------------------------ shots
def shot_emerge(t, u):
    img = wall_rgb()
    img = ground(img, GROUND + 6, t)
    a = B.smooth(B.seg(u, 0.0, 0.55))
    x = 984 - 22 * B.smooth(u)
    cave_bear._rot = -0.024
    img = cave_bear(img, x, GROUND + 14, 900 + 46 * B.smooth(u), "walk", pose_flip(t), t,
                    dust=0.9, alpha=a)
    return finish(img, t)


def shot_title(t, u):
    img = wall_rgb()
    img = img * 0.96
    yy0, xx0 = np.mgrid[0:H, 0:W].astype(np.float32)
    pool = np.clip(1 - (((xx0 - 960) / 720) ** 2 + ((yy0 - 520) / 330) ** 2), 0, 1)
    img = img * (1 - (0.16 * pool)[..., None])
    k = B.ease_out(B.clamp01(u / 0.30))
    sc = 1.0 + 0.055 * (1 - k)
    s1, s2, s3 = int(176 * sc), int(56 * sc), int(118 * sc)
    w1 = B.text_w("POLAR BEAR", s1, 6)
    y1 = 300
    img = chalk(img, (960 - w1 / 2, y1), "POLAR BEAR", s1, 6, CHALK, seed=1, alpha=k)
    ymid = y1 + s1 * 1.02 + 16
    img = chalk(img, (960 - 30, ymid), "vs", s2, 0, RED_O, seed=2, alpha=k)
    w3 = B.text_w("THE ICE AGE", s3, 9)
    img = chalk(img, (960 - w3 / 2, ymid + s2 * 0.86), "THE ICE AGE", s3, 9, CHALK,
                seed=3, alpha=k)
    # ochre rule: one hand stroke under the block, running past both ends
    if u > 0.12:
        kk = B.ease_out(B.seg(u, 0.12, 0.42))
        rule = Image.new("L", (W, H), 0)
        ry = ymid + s2 * 0.86 + s3 * 1.30 + 46
        pts = [(x, ry + 2.5 * math.sin(x * 0.006 + 1.1)) for x in
               range(int(960 - w3 / 2 - 60), int(960 - w3 / 2 - 60 + (w3 + 120) * (0.25 + 0.75 * kk)), 9)]
        if len(pts) > 1:
            ImageDraw.Draw(rule).line(pts, fill=255, width=6)
        rule = rule.filter(ImageFilter.GaussianBlur(1.6))
        img = pigment(img, rule, RED_O, dust=0.30, alpha=0.80 * kk)
        glow = np.asarray(rule.filter(ImageFilter.GaussianBlur(18)), np.float32) / 255.0
        img = img + np.array(EMBER, np.float32) * (glow * 0.16 * kk)[..., None]
    if u > 0.22:
        kk = B.smooth(B.seg(u, 0.22, 0.60))
        img = chalk(img, (960 - B.text_w("SEVEN ROUNDS", 30, 11) / 2, 780),
                    "SEVEN ROUNDS", 30, 11, CHALK, seed=4, alpha=0.85 * kk, dust=0.3)
    return finish(img, t)


def paste_alpha(img, xy, text, size, tracking, alpha):
    w = B.text_w(text, size, tracking)
    asc, desc = B.fnt(size).getmetrics()
    tile = Image.new("L", (w + 40, asc + desc + 30), 0)
    B.draw_tracked(ImageDraw.Draw(tile), (20, 15), text, size, 255, tracking)
    arr = np.asarray(tile, np.float32) / 255.0
    arr *= (0.7 + 0.3 * np.random.default_rng(9).random(arr.shape))
    return paste_tile(img, Image.fromarray((arr * 255).astype(np.uint8), "L"),
                      xy, CHALK, alpha, 9)


def bone_poly(p0, p1, w0, w1=None, n=16):
    """Long bone: narrow waist, swollen ends."""
    w1 = w0 if w1 is None else w1
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    nx, ny = -math.sin(ang), math.cos(ang)
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        prof = 1.0 - 0.26 * math.sin(math.pi * t)
        prof += 0.30 * (math.exp(-((t - 0.05) / 0.10) ** 2) +
                        math.exp(-((t - 0.95) / 0.10) ** 2))
        w = (w0 * (1 - t) + w1 * t) * 0.5 * prof
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def _pose_scale(pts, z, dx, dy):
    return [(px * z + (1 - z) * 830 + dx, py * z + (1 - z) * 540 + dy) for (px, py) in pts]


def shot_xray(t, u):
    img = wall_rgb() * 0.70
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    scuff = np.clip(1 - (((xx - 910) / 470) ** 2 + ((yy - 540) / 470) ** 2), 0, 1)
    img = img * (1 - (0.22 * scuff)[..., None])        # scraped panel
    dive = B.ease_out(B.seg(u, 0.0, 0.50))
    z = 1.10 + 0.030 * dive
    def P(px, py):
        return (px * z + (1 - z) * 830 + 138, py * z + (1 - z) * 540 - 14)

    bones, claws = [], []
    bones.append(bone_poly(P(838, 156), P(772, 322), 92, 74))       # scapula
    bones.append(bone_poly(P(786, 320), P(744, 522), 62, 54))       # humerus
    bones.append(bone_poly(P(772, 566), P(744, 762), 42, 38))       # radius
    bones.append(bone_poly(P(726, 578), P(704, 764), 28, 24))       # ulna
    for k in range(2):                                             # carpus
        bones.append(bone_poly(P(748 + k * 34, 776), P(748 + k * 34, 812), 30, 28, n=6))
    for k in range(4):                                             # metacarpals
        bones.append(bone_poly(P(734 + k * 27, 818), P(732 + k * 28, 892), 19, 16, n=6))
    for k in range(4):                                             # claws
        st = P(732 + k * 28, 894)
        claws.append(B.taper_stroke(st, math.radians(84 + k * 9), 92 * z, 17 * z, 1.5,
                                    curve=math.radians(24), n=12))
    bm = char_mask(bones, blur=1.0)
    cm = char_mask(claws, blur=1.0)
    img = pigment(img, bm.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2.6)),
                  CHAR_D, dust=0.55)
    img = pigment(img, bm, CHALK, dust=0.0)
    img = pigment(img, cm, CHALK, dust=0.25)
    for (jx, jy, jr) in ((786, 320, 13), (744, 522, 12), (772, 566, 10), (744, 762, 10)):
        p = P(jx, jy)
        dot = Image.new("L", (W, H), 0)
        ImageDraw.Draw(dot).ellipse([p[0] - jr, p[1] - jr, p[0] + jr, p[1] + jr], fill=255)
        img = pigment(img, dot.filter(ImageFilter.GaussianBlur(1.6)), CHAR_D)
    # ember lever arc, hinged at the shoulder
    if u > 0.28:
        k = B.smooth(B.seg(u, 0.28, 0.56))
        hinge = P(700, 470)
        d = np.sqrt((xx - hinge[0]) ** 2 + (yy - hinge[1]) ** 2)
        arc = np.clip(1 - np.abs(d - 330) / 3.6, 0, 1)
        angg = np.arctan2(yy - hinge[1], xx - hinge[0])
        arc *= np.clip((angG := -angG if False else angg) * 0 + 1, 0, 1)
        arc *= np.clip((angG - math.radians(-64)) / 0.10, 0, 1) * \
            np.clip((math.radians(-8) - angG) / 0.10, 0, 1)
        img = img + np.array(EMBER, np.float32) * (arc * 0.72 * k)[..., None]
    # scale rule beside the radius, ochre tally at the shoulder
    tally = Image.new("L", (W, H), 0)
    td = ImageDraw.Draw(tally)
    for k in range(4):
        xx0 = 176 + k * 34
        td.line([(xx0, 838 + 6 * math.sin(k * 1.9)), (xx0 + 8, 902)], fill=255, width=7)
    tally = tally.filter(ImageFilter.GaussianBlur(1.6))
    img = pigment(img, tally, RED_O, dust=0.35, alpha=0.75)
    img = chalk(img, (110, 92), "X-RAY · FORELIMB", 26, 8, CHALK, seed=11, alpha=0.72)
    if u > 0.40:
        k = B.smooth(B.seg(u, 0.40, 0.68))
        r0, r1 = P(772, 566), P(744, 762)
        rule = Image.new("L", (W, H), 0)
        rd = ImageDraw.Draw(rule)
        x0 = r0[0] + 108
        rd.line([(x0, r0[1]), (x0, r1[1])], fill=255, width=3)
        for f in (0.0, 0.5, 1.0):
            yy2 = r0[1] + (r1[1] - r0[1]) * f
            rd.line([(x0 - 14, yy2), (x0 + 14, yy2)], fill=255, width=3)
        rule = rule.filter(ImageFilter.GaussianBlur(1.2))
        img = pigment(img, rule, CHALK, dust=0.3, alpha=0.85 * k)
        img = chalk(img, (int(x0 + 30), int((r0[1] + r1[1]) / 2 - 24)), "2 IN", 36, 5,
                    CHALK, seed=12, alpha=0.85 * k)
    return finish(img, t)


SHOTS = [
    (0.0, 4.0, shot_emerge),
    (4.0, 8.0, shot_title),
    (8.0, 14.0, shot_xray),
]
DUR = 14.0


def frame(t):
    for (a, b, fn) in SHOTS:
        if a <= t < b:
            return fn(t, t - a)
    return Image.new("RGB", (W, H), (0, 0, 0))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/cave-test.mp4")
    ap.add_argument("--frames", type=int, default=int(FPS * DUR))
    ap.add_argument("--still", type=float)
    ap.add_argument("--sheet", default=None)
    a = ap.parse_args()
    if a.still is not None:
        frame(a.still).save(a.out)
        print("still ->", a.out)
    else:
        import subprocess
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        cmd = [ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
               "-crf", "20", "-pix_fmt", "yuv420p", a.out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                             stderr=subprocess.PIPE)
        for i in range(a.frames):
            p.stdin.write(np.asarray(frame(i / FPS), np.uint8).tobytes())
            if i % 48 == 0:
                print("  frame", i, flush=True)
        p.stdin.close()
        err = p.stderr.read().decode(errors="ignore")
        if p.wait() != 0:
            print(err[-1500:], file=sys.stderr)
            raise SystemExit("ffmpeg failed")
        print("done ->", a.out)
