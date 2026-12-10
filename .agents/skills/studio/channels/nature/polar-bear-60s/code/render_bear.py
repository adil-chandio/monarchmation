#!/usr/bin/env python3
"""POLAR BEAR vs THE ICE AGE — 60 s slice (cold open + hero stats).

Hybrid grammar (approved):
  spine   y1 Kurzgesagt  — one concrete object in a glowing, scalable world;
                           environment layer alive, subject changes on VO cues.
  accent  y5 Kinetic Type — title, the "answer" line, the closing line. 3 slams.
  device  X-ray dive      — y1's own scale-dive language, the script's moat.

Script: SCRIPT-8MIN-POLAR-BEAR-vs-ICE-AGE.md, COLD OPEN (0:00-0:30) +
HERO STATS (0:30-1:05) trimmed to 60.0 s. VO = voice-00.

Look rules (locked):
  - silhouette first: night blizzard, backlight + rim only, never a lit face.
  - gold #F2B33D is reserved for verdict/stat type. Nothing else may be gold.
  - one world, one light direction (cyan key from upper-left), one horizon.
  - every cut either raises stakes or shows mechanism.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 24
DUR = 60.0
NFRAMES = int(FPS * DUR)
GROUND = 800          # ice plane line
YS = 0.62             # vertical squash of the bear rig (bear is 1.6 : 1 long)

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

INK = (4, 8, 15)
NAVY = (9, 20, 37)
ICE = (207, 233, 245)
CYAN = (53, 199, 232)
GOLD = (242, 179, 61)
GOLD_L = (255, 226, 158)
BONE = (232, 240, 236)


def clamp01(x): return 0.0 if x < 0 else 1.0 if x > 1 else x
def smooth(x): x = clamp01(x); return x * x * (3 - 2 * x)
def seg(t, a, b): return clamp01((t - a) / (b - a)) if b > a else 1.0
def lerp(a, b, t):
    if isinstance(a, tuple):
        return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))
    return a + (b - a) * t
def ease_out(x): return 1 - (1 - clamp01(x)) ** 3
def ease_io(x): return smooth(x)


# ------------------------------------------------------------------ raster helpers
def vgrad(stops):
    ys = np.arange(H, dtype=np.float32) / (H - 1)
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    rows = np.stack([np.interp(ys, pos, cols[:, c]) for c in range(3)], axis=1)
    return Image.fromarray(np.repeat(rows[:, None, :], W, axis=1).astype(np.uint8), "RGB")


def radial(img, cx, cy, r, color, alpha=255, power=2.0):
    x0, x1 = max(0, int(cx - r)), min(W, int(cx + r) + 2)
    y0, y1 = max(0, int(cy - r)), min(H, int(cy + r) + 2)
    if x1 <= x0 or y1 <= y0 or alpha <= 0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / max(1.0, r)
    a = (np.clip(1 - d, 0, 1) ** power * alpha).astype(np.uint8)
    lay = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    lay[..., 0], lay[..., 1], lay[..., 2] = color
    lay[..., 3] = a
    img.alpha_composite(Image.fromarray(lay, "RGBA"), (x0, y0))


def ellipse_soft(img, cx, cy, rx, ry, color, alpha=255, blur=0, squish=0.0):
    pad = int(blur * 3) + 2
    x0, x1 = max(0, int(cx - rx - pad)), min(W, int(cx + rx + pad) + 2)
    y0, y1 = max(0, int(cy - ry - pad)), min(H, int(cy + ry + pad) + 2)
    if x1 <= x0 or y1 <= y0 or alpha <= 0:
        return
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(m).ellipse([cx - rx - x0, cy - ry - y0, cx + rx - x0, cy + ry - y0], fill=255)
    if squish:
        m = m.filter(ImageFilter.GaussianBlur(blur or 1))
    elif blur:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    a = (np.asarray(m, np.float32) * alpha / 255.0).astype(np.uint8)
    lay = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    lay[..., 0], lay[..., 1], lay[..., 2] = color
    lay[..., 3] = a
    img.alpha_composite(Image.fromarray(lay, "RGBA"), (x0, y0))


def ring(img, cx, cy, r, width, color, alpha=255):
    pad = width + 2
    x0, x1 = max(0, int(cx - r - pad)), min(W, int(cx + r + pad) + 2)
    y0, y1 = max(0, int(cy - r - pad)), min(H, int(cy + r + pad) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    a = (np.clip(1 - np.abs(d - r) / max(0.8, width / 2), 0, 1) * alpha).astype(np.uint8)
    lay = np.zeros((y1 - y0, x1 - x0, 4), np.uint8)
    lay[..., 0], lay[..., 1], lay[..., 2] = color
    lay[..., 3] = a
    img.alpha_composite(Image.fromarray(lay, "RGBA"), (x0, y0))


# cached full-frame layers (built once, reused every frame)
_FROST = None
_VIGN = None
_GRAIN = None


def _build_layers():
    global _FROST, _VIGN
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.clip(np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / 1.41, 0, 1)
    _FROST = np.clip((np.clip((d - 0.52) / 0.48, 0, 1) ** 2.0 * 96), 0, 255)[..., None]
    _VIGN = np.clip((d ** 1.7 * 132), 0, 255)[..., None]


def grain(strength):
    global _GRAIN
    if _GRAIN is None:
        rng = np.random.default_rng(5)
        sm = rng.normal(0, 1, (H // 2 + 1, W // 2 + 1)).astype(np.float32)
        im = Image.fromarray(np.clip(128 + sm * 34, 0, 255).astype(np.uint8), "L")
        _GRAIN = np.asarray(im.resize((W, H), Image.BILINEAR), np.float32) - 128
    return _GRAIN[:, :, None] * strength


def post(img, frost=0.85, vig=1.0, gr=0.30):
    """Frost bloom at the edges + vignette + grain, in one float pass."""
    if _FROST is None:
        _build_layers()
    a = np.asarray(img.convert("RGB"), np.float32)
    fa = _FROST * frost / 255.0
    a = a * (1 - fa) + np.array((196, 232, 246), np.float32) * fa
    va = _VIGN * vig / 255.0
    a = a * (1 - va) + np.array((0, 4, 10), np.float32) * va
    a = a + grain(gr)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ------------------------------------------------------------------ type
_FONTS = {}


def fnt(size, bold=True):
    key = (size, bold)
    if key not in _FONTS:
        _FONTS[key] = ImageFont.truetype(FONT_B if bold else FONT_R, max(6, int(size)))
    return _FONTS[key]


def text_w(text, size, tracking=0, bold=True):
    f = fnt(size, bold)
    return int(sum(f.getlength(ch) for ch in text) + tracking * max(0, len(text) - 1))


def draw_tracked(draw, xy, text, size, fill, tracking=0, bold=True, anchor="lt"):
    f = fnt(size, bold)
    w = text_w(text, size, tracking, bold)
    x, y = xy
    if anchor[0] == "m":
        x -= w / 2
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += f.getlength(ch) + tracking
    return w


def gold_text(img, xy, text, size, tracking=2, glow=1.0, top=GOLD_L, bot=(206, 126, 24)):
    """Big gold type: vertical gradient + soft bloom."""
    w = text_w(text, size, tracking)
    asc, desc = fnt(size).getmetrics()
    h = asc + desc
    pad = int(size * 0.42)
    tile = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    draw_tracked(ImageDraw.Draw(tile), (pad, pad), text, size, (255, 255, 255, 255), tracking)
    mask = tile.getchannel("A")
    rows = np.linspace(0, 1, tile.size[1], dtype=np.float32)[:, None, None]
    gd = np.repeat(np.array(top, np.float32)[None, None, :] * (1 - rows) +
                   np.array(bot, np.float32)[None, None, :] * rows, tile.size[0], axis=1)
    grad = Image.fromarray(np.clip(gd, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    grad.putalpha(mask)
    if glow > 0:
        bl = grad.filter(ImageFilter.GaussianBlur(max(3, size * 0.11)))
        ba = np.asarray(bl.getchannel("A"), np.float32) * 0.5 * glow
        bl.putalpha(Image.fromarray(np.clip(ba, 0, 255).astype(np.uint8)))
        img.alpha_composite(bl, (int(xy[0] - pad), int(xy[1] - pad)))
    img.alpha_composite(grad, (int(xy[0] - pad), int(xy[1] - pad)))
    return w


def caption(img, x, y, text, size=30, color=CYAN, alpha=205, tracking=7, bold=True):
    d = ImageDraw.Draw(img)
    draw_tracked(d, (x, y), text, size, color + (alpha,), tracking, bold)


def hairline(img, x0, y, x1, color, alpha=120, w=2):
    ImageDraw.Draw(img).line([x0, y, x1, y], fill=color + (alpha,), width=w)


# ------------------------------------------------------------------ geometry
def catmull(pts, closed=True, n=12):
    """Catmull-Rom through pts -> dense polygon."""
    P = list(pts)
    if closed:
        P = [P[-1]] + P + [P[0], P[1]]
    else:
        P = [P[0]] + P + [P[-1]]
    out = []
    for i in range(len(P) - 3):
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append((0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t +
                               (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                               (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
                        0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t +
                               (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                               (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)))
    return out


def taper_stroke(p0, ang, length, w0, w1=0.0, curve=0.0, n=20, bulge=0.0):
    """Curved tapering stroke — claws, spikes, shafts, bones, teeth."""
    left, right = [], []
    x, y = p0
    a = ang
    step = length / n
    for i in range(n + 1):
        t = i / n
        base = w0 * (1 - t) + w1 * t
        ww = base * (1 + bulge * math.sin(math.pi * t)) * (0.10 + 0.90 * (1 - t) ** 0.75)
        nx, ny = math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)
        left.append((x + nx * ww, y + ny * ww))
        right.append((x - nx * ww, y - ny * ww))
        a += curve / n
        x += math.cos(a) * step
        y += math.sin(a) * step
    return left + right[::-1]


def rot_pts(pts, pivot, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    px, py = pivot
    out = []
    for (x, y) in pts:
        dx, dy = x - px, y - py
        out.append((px + dx * ca - dy * sa, py + dx * sa + dy * ca))
    return out


def blob_mask(shape, dx=0, dy=0, blur=0.0):
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(x + dx, y + dy) for (x, y) in shape], fill=255)
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    return m


def paint_mask(img, mask, color, alpha=255):
    if alpha <= 0:
        return
    if alpha < 255:
        mask = mask.point(lambda v: int(v * alpha / 255))
    lay = Image.new("RGBA", (W, H), color + (0,))
    lay.putalpha(mask)
    img.alpha_composite(lay)


def rim_of(mask, dx, dy):
    shift = Image.new("L", (W, H), 0)
    shift.paste(mask, (dx, dy))
    return ImageChops.subtract(mask, shift)


# ------------------------------------------------------------------ ice world
RIDGE = []
_rr = random.Random(21)
_x = -80
while _x < W + 120:
    RIDGE.append((_x, _rr.uniform(46, 150), _rr.uniform(150, 380)))
    _x += _rr.uniform(90, 210)

DRIFT = []
_r2 = random.Random(77)
for _k in range(7):
    DRIFT.append((_r2.uniform(-100, W + 100), _r2.uniform(120, 300), _r2.uniform(40, 96)))

SNOW = []
for _k in range(3):
    _rg = random.Random(900 + _k)
    SNOW.append([( _rg.uniform(-60, W + 60), _rg.uniform(-40, H + 40), _rg.uniform(1.1, 2.4 + _k * 1.1))
                 for _ in range(150 - _k * 20)])

STARS = [(random.Random(i * 7 + 3).uniform(0, W), random.Random(i * 13 + 9).uniform(20, 430),
          random.Random(i * 29 + 1).uniform(0.6, 2.4)) for i in range(120)]

_SKY = None
_AUR = None


def _aurora_sheet():
    """Half-res aurora ribbons, blurred once, tinted per frame by offset."""
    w2, h2 = W , H
    im = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k in range(4):
        pts_t, pts_b = [], []
        for i in range(0, w2 + 60, 24):
            y = 96 + k * 58 + 54 * math.sin(i * 0.0021 + k * 1.9) + 20 * math.sin(i * 0.0063 - k)
            pts_t.append((i, y))
            pts_b.append((i, y + 150 + 44 * math.sin(i * 0.0035 + k * 1.3)))
        col = (44, 214, 196, 20) if k % 2 == 0 else (40, 138, 224, 16)
        d.polygon(pts_t + pts_b[::-1], fill=col)
    return im.filter(ImageFilter.GaussianBlur(46))


def ice_world(t, calm=1.0, aurora=True, stars=True):
    global _SKY, _AUR
    if _SKY is None:
        _SKY = vgrad([(0.00, (2, 5, 11)), (0.30, (5, 13, 26)), (0.55, (10, 26, 45)),
                      (0.70, (26, 54, 76)), (0.742, (34, 68, 92)), (0.755, (20, 42, 62)),
                      (1.00, (6, 14, 24))]).convert("RGBA")
    img = _SKY.copy()

    if stars:
        d = ImageDraw.Draw(img)
        for i, (sx, sy, sr) in enumerate(STARS):
            tw = 0.55 + 0.45 * math.sin(t * 1.7 + i)
            a = int(90 * tw * (1 - sy / 470))
            if a > 3:
                d.ellipse([sx, sy, sx + sr, sy + sr], fill=(214, 236, 248, a))

    if aurora:
        if _AUR is None:
            _AUR = _aurora_sheet()
        off = int(14 * math.sin(t * 0.20))
        lay = _AUR.crop((0, 0, W, H - 0)) if off == 0 else _AUR.transform(
            (W, H), Image.AFFINE, (1, 0, -off, 0, 1, 0), resample=Image.BILINEAR)
        img.alpha_composite(lay)

    # moon: disc + halo, upper right
    mx, my = 1530, 158
    radial(img, mx, my, 520, (86, 150, 186), 30, 2.2)
    radial(img, mx, my, 150, (172, 214, 234), 40, 1.9)
    d = ImageDraw.Draw(img)
    d.ellipse([mx - 33, my - 33, mx + 33, my + 33], fill=(226, 240, 248, 214))
    d.ellipse([mx - 33, my - 33, mx + 33, my + 33], outline=(255, 255, 255, 120), width=2)

    # far ridges (snow peaks, lighter than sky so the horizon reads)
    d = ImageDraw.Draw(img)
    for (rx, rh, rw) in RIDGE:
        x = (rx - 3 * t) % (W + 260) - 130
        top = GROUND - rh
        d.polygon([(x, GROUND), (x + rw * 0.18, top + rh * 0.28), (x + rw * 0.46, top),
                   (x + rw * 0.74, top + rh * 0.34), (x + rw, GROUND)],
                  fill=(17, 36, 55, 255))
    # horizon fog wall (this is what silhouettes read against)
    ellipse_soft(img, 700, GROUND - 6, 1200, 120, (46, 88, 118), 130, blur=48)
    ellipse_soft(img, 1560, GROUND - 2, 700, 78, (38, 74, 100), 100, blur=40)

    # ice plain
    d = ImageDraw.Draw(img)
    d.rectangle([0, GROUND, W, H], fill=(15, 33, 50, 255))
    for k in range(20):
        y = GROUND + 8 + k * 16
        d.line([0, y, W, y], fill=(24, 48, 68, 90), width=2)
    # sheen bands
    for k in range(5):
        y = GROUND + 40 + k * 62
        ellipse_soft(img, 300 + k * 340, y, 380, 22, (86, 140, 168), 22, blur=26)
    # bright lip right at the ice edge
    d.line([0, GROUND, W, GROUND], fill=(150, 198, 222, 120), width=3)
    # drifts
    for (dx, dw, dh) in DRIFT:
        ellipse_soft(img, (dx - 6 * t) % (W + 200) - 100, GROUND + 10, dw, dh,
                     (34, 62, 86), 120, blur=22)
    # cracks
    rnd = random.Random(41)
    for k in range(11):
        x0 = rnd.uniform(-100, W)
        pts = [(x0, GROUND + rnd.uniform(14, 46))]
        for i in range(6):
            pts.append((pts[-1][0] + rnd.uniform(70, 170), pts[-1][1] + rnd.uniform(-10, 18)))
        d.line(pts, fill=(8, 22, 34, 110), width=2)
        d.line(pts, fill=(70, 130, 160, 34), width=1)

    # blizzard: 3 parallax layers + a few wind streaks
    spd = (95, 200, 330)
    for k, layer in enumerate(SNOW):
        for (x0, y0, r) in layer:
            x = (x0 - spd[k] * t * calm) % (W + 60) - 30
            y = (y0 + (20 + 14 * k) * t * calm) % (H + 40) - 20
            a = int((34 + 62 * k) * min(1.0, calm))
            d.ellipse([x, y, x + r, y + r], fill=(230, 246, 252, min(210, a)))
    for k in range(22):
        x = (k * 313 - 300 * t * calm) % (W + 500) - 250
        y = 80 + (k * 137 + 70 * t) % (H + 80)
        d.line([x, y, x + 52, y + 9], fill=(222, 242, 252, 34), width=2)
    return img


# ------------------------------------------------------------------ bear rig
# Side profile, facing LEFT. x 0..1 nose->rump, y 0..1 back->feet.
BODY = [
    (0.040, 0.252), (0.070, 0.246), (0.100, 0.242), (0.124, 0.222), (0.148, 0.200),
    (0.172, 0.186), (0.198, 0.194), (0.232, 0.150), (0.272, 0.078), (0.310, 0.032),
    (0.368, 0.030), (0.446, 0.062), (0.556, 0.070), (0.664, 0.058), (0.752, 0.056),
    (0.826, 0.092), (0.878, 0.168), (0.898, 0.246), (0.876, 0.330), (0.836, 0.428),
    (0.778, 0.516), (0.678, 0.552), (0.560, 0.558), (0.442, 0.540), (0.356, 0.506),
    (0.302, 0.462), (0.252, 0.414), (0.204, 0.386), (0.160, 0.368), (0.118, 0.350),
    (0.082, 0.332), (0.052, 0.302), (0.040, 0.278),
]
REAR_BODY = [
    (0.104, 0.062), (0.152, 0.034), (0.206, 0.026), (0.258, 0.052), (0.300, 0.096),
    (0.340, 0.170), (0.404, 0.232), (0.500, 0.316), (0.574, 0.446), (0.598, 0.606),
    (0.578, 0.742), (0.560, 0.862), (0.566, 0.980), (0.452, 1.000), (0.446, 0.884),
    (0.420, 0.744), (0.398, 0.620), (0.336, 0.520), (0.280, 0.400), (0.222, 0.262),
    (0.144, 0.164), (0.104, 0.120),
]
YS_R = 0.95

EAR = [(0.176, 0.180), (0.188, 0.124), (0.218, 0.120), (0.230, 0.170)]


def bear_local(pose, phase):
    """-> (torso_pts, legs[list of pts], front_legs[list], head_pts, tail_pts)."""
    bob = 0.010 * math.sin(phase * 2)
    body = [(x, y + bob) for (x, y) in BODY]
    torso = catmull(body, closed=True, n=13)

    legs = []
    if pose in ("walk", "stand"):
        # front pair then hind pair; near legs drawn slightly longer
        for i, (hx, sw_ph, ln, wid) in enumerate([(0.302, 0.0, 0.44, 0.040),
                                                  (0.392, math.pi, 0.44, 0.036),
                                                  (0.748, math.pi * 0.9, 0.42, 0.048),
                                                  (0.842, 0.12, 0.42, 0.042)]):
            sw = (0.052 * math.sin(phase + sw_ph)) if pose == "walk" else 0.0
            top = 0.50 + (0.012 if i in (0, 3) else 0.0)
            knee = (hx + sw * 0.5, top + ln * 0.52)
            ankle = (hx + sw * 1.4, 0.935)
            foot = (hx + sw * 1.6, 1.0)
            pts = [(hx - wid, top + bob), (hx + wid, top + bob),
                   (knee[0] + wid * 0.72, knee[1]), (ankle[0] + wid * 0.5, ankle[1]),
                   (ankle[0] + wid * 0.95, foot[1]), (ankle[0] - wid * 1.15, foot[1]),
                   (ankle[0] - wid * 0.55, ankle[1]), (knee[0] - wid * 0.8, knee[1])]
            legs.append(catmull(pts, closed=True, n=10))
    elif pose == "swim":
        pass

    tail = catmull([(0.888, 0.246), (0.930, 0.276), (0.944, 0.318), (0.906, 0.310)],
                   closed=True, n=8)
    head = catmull(EAR, closed=True, n=6)
    return torso, legs, tail, head


def bear_screen_rear(x, yg, s, phase, flip=False):
    """Upright rig with its own vertical scale (a standing bear is not squashed)."""
    def sx(lx): return x + (lx - 0.5) * s
    def sy(ly): return yg - (1.0 - ly) * s * YS_R
    bob = 0.004 * math.sin(phase)
    body = [(lx, ly + bob) for (lx, ly) in REAR_BODY]
    shapes = [catmull(body, closed=True, n=13)]
    # far hind leg
    shapes.append(catmull([(0.500, 0.600), (0.556, 0.600), (0.548, 0.870), (0.556, 0.980),
                           (0.470, 0.986), (0.468, 0.880), (0.470, 0.740)], closed=True, n=10))
    # front paws hanging in front of the chest
    for k, (ang, ln) in enumerate(((0.86, 0.26), (0.70, 0.22))):
        sh = (0.318 - k * 0.012, 0.336)
        shapes.append(taper_stroke((sx(sh[0]), sy(sh[1])), ang, s * ln, s * 0.030, s * 0.024,
                                   curve=0.22, n=14))
        px = sx(sh[0]) + s * ln * math.cos(ang + 0.2)
        py = sy(sh[1]) + s * ln * math.sin(ang + 0.2)
        shapes.append(catmull([(px - s * 0.032, py - s * 0.010), (px + s * 0.026, py - s * 0.020),
                               (px + s * 0.034, py + s * 0.016), (px - s * 0.026, py + s * 0.020)],
                              closed=True, n=8))
    out = [[(sx(a), sy(b)) for (a, b) in sh] for sh in shapes]
    if flip:
        out = [[(2 * x - qx, qy) for (qx, qy) in sh] for sh in out]
    return out


def bear_screen(pose, phase, x, yg, s, flip=False):
    """Return list of polygons in screen space, feet on yg."""
    if pose == "rear":
        return bear_screen_rear(x, yg, s, phase, flip)
    torso, legs, tail, head = bear_local(pose, phase)

    def sx(lx): return x + (lx - 0.5) * s
    def sy(ly): return yg - (1.0 - ly) * s * YS

    out = []
    for pts in [torso] + legs + [tail, head]:
        sp = [(sx(px), sy(py)) for (px, py) in pts]
        if flip:
            sp = [(2 * x - qx, qy) for (qx, qy) in sp]
        out.append(sp)

    if pose == "swim":
        # head and neck lift clear of the surface; the rest sinks
        pivot = (sx(0.26), sy(0.42))
        out = [rot_pts(p, pivot, 0.52) for p in out]
    return out


def draw_bear(img, x, yg, s, pose="walk", phase=0.0, flip=False, alpha=255,
              rim=CYAN, rim_a=205, body=INK, backlight=0.0, shadow=True):
    if shadow:
        ellipse_soft(img, x, yg + s * 0.010, s * 0.30, s * 0.026, (1, 5, 10), 190, blur=13)
        ellipse_soft(img, x, yg + s * 0.006, s * 0.44, s * 0.014, (1, 5, 10), 110, blur=26)
        ellipse_soft(img, x, yg + s * 0.030, s * 0.26, s * 0.020, (96, 158, 186), 40, blur=18)
    if backlight > 0:
        radial(img, x - s * 0.06, yg - s * 0.34, s * 0.92, (34, 84, 112), int(74 * backlight), 1.7)
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    for poly in bear_screen(pose, phase, x, yg, s, flip):
        md.polygon(poly, fill=255)
    if rim_a > 0:
        rim_m = rim_of(mask, 13, 16).filter(ImageFilter.GaussianBlur(3.2))
        paint_mask(img, rim_m, rim, rim_a)
        rim_m2 = rim_of(mask, 6, 8).filter(ImageFilter.GaussianBlur(1.6))
        paint_mask(img, rim_m2, (232, 249, 255), int(rim_a * 0.85))
        # ice bounce from the ground plane, under the belly
        rim_b = rim_of(mask, -3, -5).filter(ImageFilter.GaussianBlur(3.0))
        paint_mask(img, rim_b, (96, 160, 190), int(rim_a * 0.22))
    paint_mask(img, mask, body, alpha)
    return mask


def bear_height(pose, s):
    """Screen height of the rig, ground to highest point."""
    if pose == "rear":
        return s * YS_R
    return s * YS


# ------------------------------------------------------------------ cold open: hardware
def _backlit(img, cx, cy, r=620, strong=1.0):
    radial(img, cx, cy, r, (56, 110, 142), int(104 * strong), 1.7)
    radial(img, cx, cy, r * 0.40, (132, 190, 214), int(52 * strong), 2.0)
    ellipse_soft(img, cx, cy + r * 0.58, r * 0.95, r * 0.22, (124, 180, 206), 44, blur=46)


def _ink_and_rim(img, mask, rim_a=210, body_a=252):
    mask = mask.filter(ImageFilter.GaussianBlur(0.9))
    rim = rim_of(mask, 8, 10).filter(ImageFilter.GaussianBlur(2.3))
    paint_mask(img, rim, (156, 216, 238), rim_a)
    rim2 = rim_of(mask, 3, 4).filter(ImageFilter.GaussianBlur(1.0))
    paint_mask(img, rim2, (232, 250, 255), int(rim_a * 0.7))
    paint_mask(img, mask, (3, 6, 12), body_a)


def _mist(img, t, y, alpha=26):
    for k in range(3):
        ellipse_soft(img, (k * 700 + 80 * t) % (W + 460) - 230, y + k * 44,
                     440, 66, (124, 174, 200), alpha, blur=44)


def _place(pts, ang, o, scale=1.0):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(o[0] + (x * ca - y * sa) * scale, o[1] + (x * sa + y * ca) * scale) for (x, y) in pts]


def sil_claw(img, t, u):
    """A megathere talon: one J-hook filling the frame, two behind it."""
    _backlit(img, 1020, 470, 760, 1.0)
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    for (ox, oy, w, L) in ((34, 168, 92, 700), (86, 286, 104, 740)):
        d.polygon(taper_stroke((1880 + ox, 250 + oy), math.radians(186), L,
                               w, 6, curve=math.radians(-74), n=32), fill=255)
    d.polygon(taper_stroke((1900, 236), math.radians(187), 800, 128, 7,
                           curve=math.radians(-78), n=34), fill=255)
    d.polygon(catmull([(1790, 150), (1920, 120), (1920, 620), (1810, 560)], closed=True, n=8),
              fill=255)
    _ink_and_rim(img, mask, rim_a=232)
    _mist(img, t, 960, 26)
    label_series(img, 1, "MEGATHERIUM", "12 FT · GIANT SLOTH")
    return img


def sil_club(img, t, u):
    """Doedicurus tail mace: a spiked ball on a tapering tail."""
    cx, cy = 940, 560
    _backlit(img, cx, cy, 720, 1.0)
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    d.polygon(taper_stroke((1860, 1180), math.radians(-148), 900, 62, 168,
                           curve=math.radians(32), n=22), fill=255)
    d.ellipse([cx - 186, cy - 176, cx + 186, cy + 176], fill=255)
    for k in range(9):
        a = math.radians(-96 + k * 40 + 4 * math.sin(t * 1.2))
        px, py = cx + 172 * math.cos(a), cy + 162 * math.sin(a)
        d.polygon(taper_stroke((px, py), a, 150, 42, 2, n=9), fill=255)
    _ink_and_rim(img, mask, rim_a=225)
    _mist(img, t, 930, 26)
    label_series(img, 2, "DOEDICURUS", "4,000 LB · TAIL MACE")
    return img


def sil_spear(img, t, u):
    """A Clovis spear crossing the frame, blade up-left; two more behind."""
    _backlit(img, 860, 400, 640, 0.7)
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    for (ox, oy, sc, w) in ((230, 190, 0.92, 5), (110, 96, 0.96, 6), (0, 0, 1.0, 7)):
        ang = math.radians(-122)
        base = (1660 + ox, 1330 + oy)
        L = 1250 * sc
        d.polygon(taper_stroke(base, ang, L, w, w * 0.9, n=4), fill=255)
        tip = (base[0] + L * math.cos(ang), base[1] + L * math.sin(ang))
        blade = [(-8, -78), (26, -6), (34, 74), (20, 150), (0, 186),
                 (-20, 150), (-34, 74), (-26, -6)]
        d.polygon(_place(blade, ang + math.pi / 2, (tip[0], tip[1]), sc), fill=255)
        for k in range(3):
            o = 214 + k * 24
            cxp, cyp = tip[0] - o * math.cos(ang), tip[1] - o * math.sin(ang)
            d.polygon(_place([(-11, -8), (11, -8), (11, 8), (-11, 8)], ang, (cxp, cyp), sc),
                      fill=255)
    _ink_and_rim(img, mask, rim_a=190)
    _mist(img, t, 900, 30)
    label_series(img, 3, "HOMO SAPIENS", "6 HUNTERS · SPEARS")
    return img


def label_series(img, num, name, detail):
    x, y = 120, 118
    hairline(img, x, y, x + 58, CYAN, 230, 3)
    caption(img, x, y + 18, f"{num:02d} / 03", 24, CYAN, 200, 4)
    caption(img, x, y + 62, name, 34, ICE, 235, 9)
    caption(img, x, y + 116, detail, 24, ICE, 130, 4)
    caption(img, W - 120 - text_w("03", 24, 4), y + 18, "03", 24, ICE, 80, 4)


# ------------------------------------------------------------------ x-ray: claw lever
def bone(img, p0, p1, w_end, bend=0.0, color=BONE, alpha=235, knobs=True):
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    shaft = taper_stroke(p0, ang, L, w_end * 0.62, w_end * 0.62, curve=bend, n=22, bulge=0.0)
    m = blob_mask(shaft)
    if knobs:
        for p, r in ((p0, w_end * 1.15), (p1, w_end * 1.05)):
            ImageDraw.Draw(m).ellipse([p[0] - r, p[1] - r * 0.86, p[0] + r, p[1] + r * 0.86], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(1.1))
    paint_mask(img, m, color, alpha)
    return m


def claw_xray(img, t, u):
    """Horizontal forearm, wrist at frame right, keratin hook rising off it."""
    dive = ease_out(seg(u, 0.0, 0.45))
    s = 1.0 + 0.10 * dive
    ox, oy = 60, 40
    def S(px, py):
        return (px + ox + (px - 900) * (s - 1), py + oy + (py - 540) * (s - 1))

    radial(img, 900, 540, 620, (20, 50, 66), 100, 1.5)
    # humerus from the left edge, elbow, then radius + ulna
    bone(img, S(60, 700), S(470, 590), 58, bend=0.06)
    bone(img, S(500, 588), S(980, 508), 34, bend=-0.04)
    bone(img, S(512, 636), S(1000, 556), 28, bend=0.05)
    # wrist block
    wr = S(1010, 522)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).ellipse([wr[0] - 52, wr[1] - 46, wr[0] + 52, wr[1] + 46], fill=255)
    paint_mask(img, m.filter(ImageFilter.GaussianBlur(1.2)), BONE, 240)
    # metacarpals
    for k in range(3):
        bone(img, S(1010 + k * 6, 508 + k * 16), S(1080 + k * 12, 440 + k * 22), 13, knobs=False)

    # the claw: thick at the wrist, hooking up and back
    c0 = (wr[0] + 34, wr[1] - 18)
    shape = taper_stroke(c0, math.radians(-64), 330 * s, 44 * s, 2,
                         curve=math.radians(-92), n=30)
    m = blob_mask(shape, blur=0.9)
    paint_mask(img, m, (250, 250, 246), 250)
    inner = taper_stroke(c0, math.radians(-64), 268 * s, 20 * s, 1,
                         curve=math.radians(-88), n=26)
    paint_mask(img, blob_mask(inner, blur=3.0), (128, 162, 176), 150)

    if u > 0.34:
        a = smooth(seg(u, 0.34, 0.62))
        hinge = (wr[0] + 6, wr[1] - 6)
        d = ImageDraw.Draw(img)
        pts = []
        for i in range(24):
            aa = math.radians(-12 + i * 4.2)
            pts.append((hinge[0] + 232 * math.cos(aa), hinge[1] + 232 * math.sin(aa)))
        d.line(pts, fill=GOLD + (int(205 * a),), width=4)
        radial(img, hinge[0], hinge[1], 30, GOLD, int(220 * a), 1.4)
        d.ellipse([hinge[0] - 7, hinge[1] - 7, hinge[0] + 7, hinge[1] + 7], fill=GOLD + (255,))
        # gold dimension across the hook
        x0 = c0[0] + 120
        d.line([x0, c0[1] - 318, x0, c0[1] - 40], fill=GOLD + (int(120 * a),), width=2)
        for yy in (c0[1] - 318, c0[1] - 40):
            d.line([x0 - 12, yy, x0 + 12, yy], fill=GOLD + (int(150 * a),), width=2)


def shot_xray(t, u):
    img = Image.new("RGBA", (W, H), (3, 6, 11, 255))
    d = ImageDraw.Draw(img)
    for k in range(0, W + 1, 80):
        d.line([k, 0, k, H], fill=CYAN + (13,), width=1)
    for k in range(0, H + 1, 80):
        d.line([0, k, W, k], fill=CYAN + (13,), width=1)
    radial(img, 900, 540, 720, (12, 34, 48), 130, 1.5)
    claw_xray(img, t, u)
    # scan line wipe (dive language)
    sy = -80 + (H + 160) * ease_io(seg(u, 0.05, 0.62))
    if 0 < sy < H:
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(lay).line([0, sy, W, sy], fill=CYAN + (70,), width=3)
        img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(5)))
    d = ImageDraw.Draw(img)
    hairline(img, 120, 132, 120 + 54, CYAN, 220, 3)
    caption(img, 120, 150, "X-RAY · FORELIMB", 30, CYAN, 210, 7)
    caption(img, 120, 196, "claw sheath · keratin", 24, ICE, 120, 2, bold=False)
    if u > 0.44:
        a = int(230 * smooth(seg(u, 0.44, 0.70)))
        gold_text(img, (118, 800), "2 INCHES", 86, 4, glow=0.8)
        caption(img, 122, 892, "of keratin, driven by the forearm", 26, ICE, 150, 2, bold=False)
    return img


# ------------------------------------------------------------------ shots
def shot_blizzard(t, u):
    img = ice_world(t, calm=1.6)
    a = 246 * (1 - smooth(seg(t, 0.15, 3.2)))
    if a > 1:
        lay = np.zeros((H, W, 4), np.uint8)
        lay[..., 0], lay[..., 1], lay[..., 2] = (204, 224, 238)
        lay[..., 3] = int(a)
        img.alpha_composite(Image.fromarray(lay, "RGBA"))
    for k in range(5):
        y = 180 + k * 190 + 12 * math.sin(t * 1.7 + k)
        x = (k * 520 - 640 * t) % (W + 700) - 350
        ellipse_soft(img, x + 260, y, 320, 5 + k, (250, 253, 255), 34, blur=10)
    beat = max(0.0, math.sin(t * 4.0)) ** 8
    radial(img, 960, 560, 720, (26, 78, 116), int(46 * beat), 2.0)
    for k in range(7):
        y = 640 + k * 26 + 10 * math.sin(t * 2.2 + k)
        x = (k * 330 - 420 * t) % (W + 900) - 450
        ellipse_soft(img, x + 300, y, 360, 12 + k * 2, (206, 230, 242), 26 + k * 3, blur=16)
    for k in range(6):
        x = (k * 380 - 300 * t) % (W + 800) - 400
        ellipse_soft(img, x + 240, GROUND + 18 + 12 * math.sin(t + k), 300, 9,
                     (206, 230, 242), 30, blur=13)
    return img


def shot_question(t, u):
    """The question that earns the film — three lines, one at a time."""
    img = ice_world(t, calm=0.75)
    img.alpha_composite(Image.new("RGBA", (W, H), (2, 5, 11, 110)))
    d = ImageDraw.Draw(img)
    lines = [("COULD A POLAR BEAR", 0.06), ("BEAT EVERY", 0.30), ("ICE AGE PREDATOR?", 0.54)]
    y = 300
    for i, (txt, at) in enumerate(lines):
        k = smooth(seg(u, at, at + 0.16))
        if k <= 0:
            continue
        size = 78
        w = text_w(txt, size, 4)
        dy = int(16 * (1 - k))
        draw_tracked(d, ((W - w) / 2, y + dy), txt, size, ICE + (int(238 * k),), 4)
        y += size * 1.32
    if u > 0.68:
        k = smooth(seg(u, 0.68, 0.86))
        yy = 300 + 78 * 1.32 * 3 + 26
        hairline(img, 960 - 150, yy, 960 + 150, CYAN, int(150 * k), 2)
        caption(img, 960 - text_w("3 MILLION VIEWS", 26, 9) / 2, yy + 20,
                "3 MILLION VIEWS", 26, CYAN, int(170 * k), 9)
    return img


def shot_cold(t, u, kind):
    img = ice_world(t * 1.05, calm=1.25)
    img.alpha_composite(Image.new("RGBA", (W, H), (2, 5, 11, 96)))
    if kind == "claw":
        sil_claw(img, t, u)
    elif kind == "club":
        sil_club(img, t, u)
    else:
        sil_spear(img, t, u)
    return img


def shot_title(t, u):
    img = ice_world(t * 0.35, calm=0.35, aurora=False).convert("RGBA")
    img.alpha_composite(Image.new("RGBA", (W, H), (2, 4, 9, 168)))
    radial(img, 960, 500, 760, (26, 64, 92), 90, 1.9)
    d = ImageDraw.Draw(img)
    rnd = random.Random(5)
    for i in range(70):
        x = rnd.uniform(0, W); y = rnd.uniform(0, H)
        x += 120 * t * rnd.uniform(0.4, 1.0)
        d.ellipse([x, y, x + 2.2, y + 2.2], fill=(210, 235, 246, rnd.randint(24, 90)))

    k = ease_out(clamp01(u / 0.26))
    sc = 1.0 + 0.16 * (1 - k)
    shake = 9 * (1 - k) * math.sin(t * 64)
    s1, s2, s3 = int(176 * sc), int(64 * sc), int(122 * sc)
    w1 = text_w("POLAR BEAR", s1, 5)
    y1 = 300 - 26 * (1 - k)
    gold_text(img, (960 - w1 / 2 + shake, y1), "POLAR BEAR", s1, 5)
    d = ImageDraw.Draw(img)
    ymid = y1 + s1 * 1.06 + 16
    draw_tracked(d, (960, ymid), "vs", s2, ICE + (190,), 0, anchor="mt")
    hairline(img, 960 - w1 / 2, ymid + s2 * 0.60, 960 + w1 / 2, CYAN, int(120 * k), 2)
    w3 = text_w("THE ICE AGE", s3, 9)
    gold_text(img, (960 - w3 / 2 - shake, ymid + s2 * 0.78), "THE ICE AGE", s3, 9)
    if u > 0.20:
        a = int(190 * smooth(seg(u, 0.20, 0.55)))
        caption(img, 960 - text_w("SEVEN ROUNDS", 30, 10) / 2, 760, "SEVEN ROUNDS", 30,
                ICE, int(a * 0.8), 10)
        hairline(img, 960 - 90, 740, 960 + 90, GOLD, int(a * 0.55), 2)
    return img


def shot_bear_emerge(t, u):
    img = ice_world(t, calm=1.0)
    a = smooth(seg(u, 0.0, 0.55))
    yg = GROUND + 26
    x = 1090 - 26 * smooth(u)
    elbow = 0.55 + 0.45 * smooth(seg(u, 0.10, 0.80))
    draw_bear(img, x, yg + (1 - elbow) * 40, 900, "walk", phase=t * 1.9, alpha=int(255 * a),
              rim_a=140, backlight=1.0)
    # snow shaking off the back
    d = ImageDraw.Draw(img)
    rnd = random.Random(int(t * 8))
    if u > 0.3:
        for i in range(26):
            px = x - 250 + rnd.uniform(0, 520)
            py = yg - 300 + rnd.uniform(-40, 120) + 120 * (u - 0.3)
            d.ellipse([px, py, px + 3.2, py + 3.2], fill=(226, 242, 250, rnd.randint(60, 170)))
    return img


def shot_bear_walk(t, u):
    img = ice_world(t, calm=0.85)
    x = 1240 - 150 * smooth(u)
    draw_bear(img, x, GROUND + 14, 980, "walk", phase=t * 2.2, rim_a=215, backlight=1.0)
    radial(img, x - 120, GROUND - 40, 300, (40, 92, 120), 30, 2.0)
    return img


def shot_stat_weight(t, u):
    img = ice_world(t, calm=0.7)
    x = 700
    draw_bear(img, x, GROUND + 14, 900, "walk", phase=2.1, rim_a=215, backlight=1.15)
    v = 1100 * ease_out(clamp01((u - 0.10) / 0.85))
    # number hangs off the shoulder, aligned to the bear's back line
    bx = 1250
    draw_tracked(ImageDraw.Draw(img), (bx, 196), "MASS", 24, CYAN + (170,), 8)
    hairline(img, bx, 236, bx + 58, CYAN, 160, 2)
    txt = f"{int(v):,}"
    w = text_w(txt, 128, 3)
    gold_text(img, (bx - 8, 258), txt, 128, 3)
    ImageDraw.Draw(img)
    caption(img, bx + w + 6, 372, "POUNDS", 34, ICE, 220, 6)
    # thin tick rail under the number
    d = ImageDraw.Draw(img)
    for k in range(9):
        yy = 452 + k * 26
        d.line([bx, yy, bx + (16 if k % 4 == 0 else 8), yy], fill=CYAN + (90,), width=2)
    return img


def shot_ruler(t, u):
    """Shoulder height measured (5 ft), then the two-legged number (10 ft)."""
    img = ice_world(t, calm=0.6)
    s = 620
    x = 520
    gy = GROUND + 16
    draw_bear(img, x, gy, s, "stand", phase=0.4, rim_a=205, backlight=1.15)
    sh_h = (1 - 0.02) * YS * s          # ground to the top of the back
    ft10 = sh_h * 2.0
    grow = ease_out(clamp01((u - 0.02) / 0.52))
    rx = 1080
    d = ImageDraw.Draw(img)
    top = gy - sh_h
    # 0-5 ft: solid, one tick per foot
    for k in range(6):
        yy = gy - sh_h * k / 5 * grow
        d.line([rx - (34 if k in (0, 5) else 18), yy, rx, yy], fill=CYAN + (215,), width=3)
    d.line([rx, gy, rx, gy - sh_h * grow], fill=CYAN + (200,), width=3)
    if grow > 0.75:
        cap = smooth(seg(u, 0.42, 0.72))
        d.line([rx, top, rx - 150, top], fill=ICE + (int(90 * cap),), width=2)
        caption(img, rx + 24, top - 12, "5 FT · ON FOUR LEGS", 24, ICE, int(170 * cap), 5)
    if grow > 0.82:
        a2 = smooth(seg(u, 0.48, 0.82))
        yy = top
        while yy > gy - ft10:
            d.line([rx, yy, rx, max(gy - ft10, yy - 16)], fill=CYAN + (int(110 * a2),), width=3)
            yy -= 32
        d.line([rx - 34, gy - ft10, rx, gy - ft10], fill=GOLD + (int(210 * a2),), width=3)
    if grow > 0.94:
        v = smooth(seg(u, 0.70, 0.95))
        gold_text(img, (rx + 78, gy - ft10 - 22), "10", 100, 4)
        caption(img, rx + 206, gy - ft10 + 38, "FEET", 32, ICE, int(230 * v), 6)
        caption(img, rx + 80, gy - ft10 + 112, "STANDING ON TWO LEGS", 24, ICE,
                int(160 * v), 5)
    return img


def shot_paw(t, u):
    """Macro: a fresh print in the snow surface, seen from above."""
    base = np.array((33, 51, 69), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # soft snow undulation
    w = (np.sin(xx * 0.0032 + 1.2) * np.cos(yy * 0.0047) * 7 +
         np.sin((xx + yy) * 0.0091) * 3.5 + np.sin(xx * 0.021) * 1.6)
    arr = base[None, None, :] + w[..., None] - 16
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    # moonlit sheen from the upper left
    radial(img, 700, 260, 1300, (66, 106, 134), 78, 1.5)
    for k in range(18):
        y = 90 + k * 56
        ellipse_soft(img, (k * 260 - 200 * t) % (W + 700) - 350, y + 8 * math.sin(k + t),
                     340, 8, (132, 168, 190), 30, blur=12)
    cx, cy = 880, 520
    ellipse_soft(img, cx, cy + 44, 430, 350, (34, 58, 78), 120, blur=56)
    pads = [(0, 0, 196, 158), (-142, -172, 63, 55), (-24, -218, 66, 57),
            (98, -204, 63, 55), (204, -140, 58, 49)]
    for (dx, dy, rx, ry) in pads:
        # snow lip catching the moon, then the dark pit it leaves
        ellipse_soft(img, cx + dx - 8, cy + dy - 10, rx * 1.08, ry * 1.08, (176, 210, 230), 150, blur=6)
        ellipse_soft(img, cx + dx, cy + dy, rx, ry, (12, 24, 36), 252, blur=5)
        ellipse_soft(img, cx + dx + 6, cy + dy + 8, rx * 0.86, ry * 0.84, (4, 10, 18), 252, blur=8)
    d = ImageDraw.Draw(img)
    for k in range(4):
        px = cx + [-142, -24, 98, 204][k]
        py = cy + [-172, -218, -204, -140][k]
        claw = taper_stroke((px, py - 40), math.radians(-96 + (k - 1.5) * 13), 132, 26, 2,
                            curve=math.radians(28), n=12)
        d.polygon(claw, fill=(6, 15, 26, 255))
        d.line([(px, py - 34), (px + 12 * (k - 1.5), py - 150)], fill=(178, 210, 226, 46), width=4)
    # scale bar
    grow = ease_out(clamp01((u - 0.22) / 0.58))
    bx, by = 1180, 872
    d.line([bx, by, bx + 340 * grow, by], fill=ICE + (230,), width=4)
    for xx2 in (bx, bx + 340 * grow):
        d.line([xx2, by - 13, xx2, by + 13], fill=ICE + (230,), width=4)
    if grow > 0.6:
        caption(img, bx - 120, by + 26, "2 INCHES OF CLAW · PAW 1 FT ACROSS", 26, ICE, 215, 6)
    caption(img, 120, 120, "1,100 LB · FOUR FEET OF ICE TO STAND ON", 26, ICE, 205, 7)
    return img


def draw_swimmer(img, cx, wy, sc=1.0, phase=0.0):
    """Head, neck and back hump above the surface — a swimming bear's real profile."""
    bob = 4.0 * math.sin(phase * 1.5)
    hbob = 7.0 * math.sin(phase * 1.5 + 0.7)
    hx, hy = cx - 392 * sc, wy - 168 * sc + hbob
    hump = catmull([(cx - 300 * sc, wy + 40), (cx - 240 * sc, wy - 74 * sc),
                    (cx - 70 * sc, wy - 132 * sc + bob), (cx + 120 * sc, wy - 108 * sc + bob),
                    (cx + 240 * sc, wy - 48 * sc), (cx + 310 * sc, wy + 40)],
                   closed=True, n=14)
    nb = (cx - 250 * sc, wy - 52 * sc + bob)
    nn = (hx + 26 * sc, hy + 16 * sc)
    ang = math.atan2(nn[1] - nb[1], nn[0] - nb[0])
    L = math.hypot(nn[0] - nb[0], nn[1] - nb[1])
    neck = taper_stroke(nb, ang, L, 62 * sc, 40 * sc, n=14)
    head = catmull([(hx - 36 * sc, hy - 26 * sc), (hx + 4 * sc, hy - 34 * sc),
                    (hx + 40 * sc, hy - 18 * sc), (hx + 50 * sc, hy + 8 * sc),
                    (hx + 30 * sc, hy + 30 * sc), (hx - 12 * sc, hy + 32 * sc),
                    (hx - 40 * sc, hy + 16 * sc)], closed=True, n=12)
    muzzle = catmull([(hx - 26 * sc, hy + 2 * sc), (hx - 84 * sc, hy + 18 * sc),
                      (hx - 80 * sc, hy + 34 * sc), (hx - 22 * sc, hy + 28 * sc)],
                     closed=True, n=8)
    ear = catmull([(hx + 14 * sc, hy - 26 * sc), (hx + 26 * sc, hy - 52 * sc),
                   (hx + 42 * sc, hy - 24 * sc)], closed=True, n=6)
    k = 1.20
    def grow(pts, c=(hx, hy)):
        return [(c[0] + (x - c[0]) * k, c[1] + (y - c[1]) * k) for (x, y) in pts]
    head, muzzle, ear = grow(head), grow(muzzle), grow(ear)
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    for sh in (hump, neck, head, muzzle, ear):
        d.polygon(sh, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.8))
    paint_mask(img, rim_of(mask, 10, 13).filter(ImageFilter.GaussianBlur(3.0)), (150, 210, 234), 215)
    paint_mask(img, rim_of(mask, 4, 6).filter(ImageFilter.GaussianBlur(1.5)), (232, 249, 255), 165)
    paint_mask(img, mask, (3, 6, 12), 252)


def shot_swim(t, u, cam=1.0):
    img = ice_world(t, calm=0.45)
    WY = 660
    d = ImageDraw.Draw(img)
    d.rectangle([0, WY, W, H], fill=(4, 12, 22, 255))
    for k in range(26):
        y = WY + 8 + k * 17
        d.line([0, y, W, y], fill=(16, 44, 64, max(0, 74 - k * 2)), width=2)
    prog = ease_out(clamp01(u / 0.9))
    cx = 840 + 330 * prog
    # wake trailing behind
    for k, (w, a) in enumerate(((4, 96), (3, 66))):
        d.line([(cx + 180, WY + 12 + k * 6), (cx + 180 + 620, WY + 52 + k * 22)],
               fill=(186, 224, 240, a), width=w)
        d.line([(cx + 180, WY + 12 + k * 6), (cx + 180 + 620, WY - 10 - k * 10)],
               fill=(186, 224, 240, a // 2), width=w - 1)
    for k in range(5):
        ellipse_soft(img, cx + 240 + k * 130, WY + 16 + k * 4, 230, 8,
                     (176, 214, 232), 62 - k * 9, blur=9)
    draw_swimmer(img, cx, WY, cam, t * 2.4)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rectangle([0, WY + 4, W, H], fill=(5, 14, 26, 236))
    img.alpha_composite(ov)
    d = ImageDraw.Draw(img)
    # surface line + bow foam at the chest
    d.line([0, WY + 4, W, WY + 4], fill=(120, 176, 202, 90), width=2)
    for k in range(4):
        ellipse_soft(img, cx - 250 + k * 58, WY + 6, 130 - k * 18, 7,
                     (198, 230, 244), 82 - k * 14, blur=7)
    # distance device
    d.line([1660, WY - 300, 1660, WY - 10], fill=ICE + (150,), width=3)
    d.line([1646, WY - 300, 1674, WY - 300], fill=ICE + (170,), width=3)
    caption(img, 1696, WY - 236, "400", 44, ICE, 235, 2)
    caption(img, 1696, WY - 182, "MILES", 26, ICE, 190, 6)
    return img


def shot_final(t, u):
    img = ice_world(t * 0.55, calm=0.25, aurora=False)
    img.alpha_composite(Image.new("RGBA", (W, H), (2, 4, 9, 190)))
    radial(img, 960, 520, 620, (22, 54, 80), 80, 1.8)
    k = ease_out(clamp01(u / 0.32))
    sc = 1.0 + 0.11 * (1 - k)
    sh = 7 * (1 - k) * math.sin(t * 60)
    size = int(96 * sc)
    l1, l2 = "BUT ALIVE", "IS THE PROBLEM"
    w1, w2 = text_w(l1, size, 5), text_w(l2, size, 5)
    gold_text(img, (960 - w1 / 2 + sh, 392), l1, size, 5)
    gold_text(img, (960 - w2 / 2 - sh, 392 + size * 1.22), l2, size, 5)
    if u > 0.35:
        a = int(170 * smooth(seg(u, 0.35, 0.75)))
        hairline(img, 960 - 210, 392 + size * 2.55, 960 + 210, GOLD, int(a * 0.5), 2)
        caption(img, 960 - text_w("NEXT: ROUND ONE", 28, 9) / 2, 392 + size * 2.72,
                "NEXT: ROUND ONE", 28, ICE, a, 9)
    return img


def shot_black(t, u):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    radial(img, 960, 540, 520, (16, 38, 54), int(34 * (1 - smooth(seg(u, 0.15, 1.7)))), 2.0)
    return img


SHOTS = [
    (0.0, 4.4, lambda t, u: shot_blizzard(t, u)),
    (4.4, 9.8, lambda t, u: shot_question(t, u)),
    (9.8, 13.2, lambda t, u: shot_cold(t, u, "claw")),
    (13.2, 16.0, lambda t, u: shot_cold(t, u, "club")),
    (16.0, 18.9, lambda t, u: shot_cold(t, u, "spear")),
    (18.9, 22.6, lambda t, u: shot_bear_emerge(t, u)),
    (22.6, 25.4, lambda t, u: shot_title(t, u)),
    (25.4, 30.0, lambda t, u: shot_bear_walk(t, u)),
    (30.0, 33.2, lambda t, u: shot_stat_weight(t, u)),
    (33.2, 36.4, lambda t, u: shot_ruler(t, u)),
    (36.4, 39.4, lambda t, u: shot_paw(t, u)),
    (39.4, 44.2, lambda t, u: shot_swim(t, u, cam=1.10)),
    (44.2, 47.8, lambda t, u: shot_swim(t, u + 4.8, cam=1.34)),
    (47.8, 54.0, lambda t, u: shot_xray(t, u)),
    (54.0, 57.0, lambda t, u: shot_final(t, u)),
    (57.0, 60.0, lambda t, u: shot_black(t, u)),
]


def frame(t):
    for (a, b, fn) in SHOTS:
        if a <= t < b:
            img = fn(t, t - a).convert("RGBA")
            if t - a < 2.0 / FPS:      # cut flash, 2 frames
                k = 1 - (t - a) * FPS / 2.0
                lay = np.zeros((H, W, 4), np.uint8)
                lay[..., 0], lay[..., 1], lay[..., 2] = (206, 234, 246)
                lay[..., 3] = int(54 * k)
                img.alpha_composite(Image.fromarray(lay, "RGBA"))
            return post(img)
    return post(Image.new("RGBA", (W, H), (0, 0, 0, 255)))


def render(out_path, frames=NFRAMES, still=None):
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    if still is not None:
        frame(still).save(out_path)
        print(f"still -> {out_path}")
        return
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    audio = os.path.join(os.path.dirname(out_path), "audio.wav")
    cmd = [ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    if os.path.isfile(audio):
        cmd += ["-i", audio, "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    for i in range(frames):
        t = i / FPS
        arr = np.asarray(frame(t), np.uint8)
        fade = smooth(seg(t, 0, 0.45)) * (1 - smooth(seg(t, 59.2, 60.0)))
        if fade < 0.999:
            arr = (arr.astype(np.float32) * fade).astype(np.uint8)
        proc.stdin.write(arr.tobytes())
        if i % 120 == 0:
            print(f"  frame {i}/{frames} ({t:.1f}s)", flush=True)
    proc.stdin.close()
    err = proc.stderr.read().decode(errors="ignore")
    if proc.wait() != 0:
        print(err[-2500:], file=sys.stderr)
        raise SystemExit("ffmpeg failed")
    print(f"done -> {out_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/polar-bear-60s.mp4")
    ap.add_argument("--frames", type=int, default=NFRAMES)
    ap.add_argument("--still", type=float)
    a = ap.parse_args()
    render(a.out, a.frames, a.still)
