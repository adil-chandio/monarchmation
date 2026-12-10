#!/usr/bin/env python3
"""Build the 60 s soundtrack: wind-and-ice bed + the seven VO clips + 2 impacts.

No external audio libs: numpy synthesis -> 16-bit stereo WAV at 48 kHz, which the
renderer muxes automatically when output/audio.wav exists.
"""
from __future__ import annotations

import os
import subprocess
import sys
import wave

import numpy as np

SR = 48000
DUR = 60.0
N = int(SR * DUR)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VO_DIR = os.path.join(HERE, "output", "vo")
OUT = os.path.join(HERE, "output", "audio.wav")

# clip -> start time (s). Matches the SHOTS table in render_bear.py.
PLACEMENT = [
    ("v1.mp3", 0.60),
    ("v2.mp3", 4.40),
    ("v3.mp3", 12.40),
    ("v4.mp3", 18.90),
    ("v5.mp3", 26.20),
    ("v6.mp3", 39.20),
    ("v7.mp3", 47.70),
]

rng = np.random.default_rng(11)


def noise(n, lp=0.06, hp=0.0):
    """One-pole filtered white noise (lp = smoothing, small = deeper)."""
    w = rng.normal(0, 1, n).astype(np.float32)
    out = np.empty_like(w)
    acc = 0.0
    for _ in range(2):
        acc = 0.0
        for i in range(0, n, 4096):          # block loop keeps this fast
            blk = w[i:i + 4096]
            prev = acc
            seg = np.empty_like(blk)
            for j, v in enumerate(blk):
                prev += lp * (v - prev)
                seg[j] = prev
            out[i:i + 4096] = seg
            acc = prev
        w = out
    if hp > 0:
        w = w - np.convolve(w, np.ones(int(1 / hp)) / int(1 / hp), mode="same")
    return w


def env_adsr(n, a=0.01, d=0.2, s=0.7, r=0.4):
    a, d, r = int(a * SR), int(d * SR), int(r * SR)
    e = np.ones(n, np.float32)
    a, d, r = min(a, n), min(d, n), min(r, n)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if d:
        e[a:a + d] = np.linspace(1, s, d)
    e[a + d:n - r] = s
    if r:
        e[n - r:] = np.linspace(s, 0, r)
    return e


def smooth_env(n, pts):
    """Piecewise-linear envelope from (time, value) points."""
    t = np.arange(n, dtype=np.float32) / SR
    xs = np.array([p[0] for p in pts], np.float32)
    ys = np.array([p[1] for p in pts], np.float32)
    return np.interp(t, xs, ys).astype(np.float32)


def add(buf, sig, at, gain=1.0):
    i = int(at * SR)
    if i >= N:
        return
    j = min(N, i + len(sig))
    buf[i:j] += sig[:j - i] * gain


# ------------------------------------------------------------------ bed
print("bed: wind + ice drone", flush=True)
t = np.arange(N, dtype=np.float32) / SR

wind = noise(N, lp=0.010)
wind /= max(1e-6, np.abs(wind).max())
wind *= smooth_env(N, [(0, 0.26), (3, 0.42), (8, 0.30), (12, 0.34), (18, 0.24),
                       (23, 0.30), (30, 0.20), (37, 0.22), (44, 0.18), (52, 0.24),
                       (57, 0.16), (59.5, 0.05), (60, 0.0)])
# gust ripple so the wind breathes
wind *= (0.75 + 0.25 * np.sin(2 * np.pi * 0.13 * t + 1.1)).astype(np.float32)

gust = noise(N, lp=0.004)
gust /= max(1e-6, np.abs(gust).max())
gust *= smooth_env(N, [(0, 0.30), (2.2, 0.10), (4.2, 0.22), (9.6, 0.12), (22.4, 0.34),
                       (24.0, 0.10), (53.8, 0.30), (56.0, 0.12), (60, 0.0)])

drone = (np.sin(2 * np.pi * 46.0 * t) * 0.55 +
         np.sin(2 * np.pi * 69.0 * t) * 0.26 +
         np.sin(2 * np.pi * 92.5 * t) * 0.12).astype(np.float32)
drone *= smooth_env(N, [(0, 0.55), (4, 0.35), (12, 0.42), (22, 0.55), (25, 0.34),
                        (33, 0.40), (47, 0.50), (54, 0.62), (58, 0.20), (60, 0.0)])

shimmer = noise(N, lp=0.34)
shimmer /= max(1e-6, np.abs(shimmer).max())
shimmer *= (0.5 + 0.5 * np.sin(2 * np.pi * 0.42 * t)).astype(np.float32)
shimmer *= smooth_env(N, [(0, 0.0), (5, 0.10), (10, 0.07), (20, 0.0), (24, 0.0),
                          (26, 0.06), (40, 0.05), (47, 0.0), (48, 0.08), (54, 0.0), (60, 0.0)])

bed = wind * 0.9 + gust * 0.7 + drone * 0.5 + shimmer * 0.9
bed = np.tanh(bed * 1.4) * 0.55

# ------------------------------------------------------------------ impacts
def impact(dur=3.2, f0=74, f1=28, bright=0.35, punch=1.0):
    n = int(dur * SR)
    tt = np.arange(n, dtype=np.float32) / SR
    f = f1 + (f0 - f1) * np.exp(-tt * 3.0)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.5)
    click = rng.normal(0, 1, n).astype(np.float32) * np.exp(-tt * 26) * bright
    crack = noise(n, lp=0.5) * np.exp(-tt * 5.5) * 0.5
    sig = (body * 0.9 + click * 0.6 + crack) * punch
    sig *= np.minimum(1.0, tt / 0.004)
    return sig.astype(np.float32)


def swell(dur=1.6, f=880):
    n = int(dur * SR)
    tt = np.arange(n, dtype=np.float32) / SR
    e = (tt / dur) ** 2.4
    return (np.sin(2 * np.pi * f * tt) * 0.4 + noise(n, lp=0.3) * 0.6) * e


print("hits: three impacts", flush=True)
mix = np.zeros(N, np.float32)
add(mix, impact(4.0, 62, 24, 0.30, 1.0), 0.02, 0.75)
add(mix, swell(2.6, 720), 20.0, 0.30)
add(mix, impact(3.6, 96, 34, 0.55, 1.15), 22.60, 1.0)
add(mix, swell(1.2, 1180), 53.0, 0.22)
add(mix, impact(4.4, 84, 26, 0.45, 1.25), 54.00, 1.05)

# ------------------------------------------------------------------ VO
def load_mp3(path):
    """Decode with imageio-ffmpeg (no ffprobe / no pydub needed)."""
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw = subprocess.run([ff, "-v", "quiet", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


vo = np.zeros(N, np.float32)
speech = np.zeros(N, np.float32)
for name, at in PLACEMENT:
    p = os.path.join(VO_DIR, name)
    if not os.path.isfile(p):
        print(f"  !! missing {p}", file=sys.stderr)
        continue
    sig = load_mp3(p)
    sig = sig / max(1e-6, np.abs(sig).max())
    sig = np.tanh(sig * 1.15) * 0.82          # gentle presence
    add(vo, sig, at, 1.0)
    add(speech, np.ones(min(N - int(at * SR), len(sig)), np.float32), at, 1.0)
    print(f"  {name} @ {at:.2f}s  ({len(sig) / SR:.2f}s)", flush=True)

# duck the bed 5 dB under speech, with 180 ms ramps
duck = 1.0 - 0.56 * np.convolve(speech, np.ones(int(0.18 * SR)) / int(0.18 * SR), mode="same")
duck = np.clip(duck, 0.42, 1.0).astype(np.float32)

# mix balance: VO sits on top, impacts sit behind it
left = bed * duck * 0.86 + np.roll(wind, 240) * 0.08 * duck + mix * 0.62
right = bed * duck * 0.86 + np.roll(wind, -240) * 0.08 * duck + mix * 0.62
st = np.stack([left + vo * 1.62, right + vo * 1.62], axis=1)

peak = np.abs(st).max()
st = st / max(1e-6, peak) * 0.89
st = np.tanh(st * 1.05) * 0.94
pcm = (np.clip(st, -1, 1) * 32767).astype(np.int16)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(f"wrote {OUT}  {DUR:.1f}s  peak_before_norm={peak:.2f}")
