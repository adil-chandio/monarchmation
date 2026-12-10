"""14 s cue for the cave-look test: fire, cave air, one boom, one chalk scratch."""
import sys, numpy as np, wave

sys.path.insert(0, "code")
SR = 48000
DUR = 14.0
N = int(SR * DUR)


def noise(n, lp=0.06, hp=0.0):
    x = np.random.default_rng(7).normal(0, 1, n).astype(np.float32)
    y = np.zeros_like(x)
    a = lp
    for _ in range(2):
        acc = 0.0
        for i in range(0, n, 4096):
            blk = x[i:i + 4096]
            out = np.empty_like(blk)
            for j in range(len(blk)):
                acc += a * (blk[j] - acc)
                out[j] = acc
            y[i:i + 4096] = out
    return y


def env(n, pts):
    t = np.linspace(0, 1, n, dtype=np.float32)
    xs = np.array([p[0] for p in pts], dtype=np.float32)
    ys = np.array([p[1] for p in pts], dtype=np.float32)
    return np.interp(t, xs, ys).astype(np.float32)


buf = np.zeros((N, 2), np.float32)

# 1. cave air: filtered noise bed, very quiet
air = noise(N, 0.010)
air /= (np.abs(air).max() + 1e-9)
buf[:, 0] += air * 0.055
buf[:, 1] += np.roll(air, 977) * 0.052

# 2. fire: crackle = sparse short bursts, plus a low rumble
rng = np.random.default_rng(21)
crack = np.zeros(N, np.float32)
for _ in range(230):
    at = int(rng.random() * (N - 3000))
    ln = int(120 + rng.random() * 900)
    amp = 0.25 + rng.random() * 0.9
    burst = rng.normal(0, 1, ln).astype(np.float32)
    burst *= np.exp(-np.linspace(0, 6, ln))
    crack[at:at + ln] += burst * amp
crack *= 0.16
buf[:, 0] += crack
buf[:, 1] += np.roll(crack, 431) * 0.85
rumble = noise(N, 0.0009)
rumble /= (np.abs(rumble).max() + 1e-9)
buf[:, 0] += rumble * 0.09
buf[:, 1] += rumble * 0.075

# 3. boom at the title cut (4.0 s) — the wall "lands"
for ch in (0, 1):
    at = int(4.0 * SR)
    ln = int(2.6 * SR)
    t = np.arange(ln, dtype=np.float32) / SR
    f = 62 * np.exp(-t * 1.1) + 34
    sig = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.5) * 0.55
    buf[at:at + ln, ch] += sig * (1.0 if ch == 0 else 0.92)

# 4. chalk scratch at the x-ray (8.0 s): dry, bright, short
at = int(8.0 * SR)
ln = int(1.5 * SR)
scr = noise(ln, 0.28)
scr /= (np.abs(scr).max() + 1e-9)
scr *= env(ln, [(0, 0), (0.06, 0.55), (0.5, 0.32), (1, 0)])
buf[at:at + ln, 0] += scr * 0.10
buf[at:at + ln, 1] += np.roll(scr, 233) * 0.085

# 5. embers tick in the last third
for _ in range(40):
    tt = 9.0 + rng.random() * 4.6
    at = int(tt * SR)
    ln = 400
    ln_ = min(ln, N - at)
    tic = np.sin(2 * np.pi * (2400 + rng.random() * 2600) * np.arange(ln_) / SR)
    tic *= np.exp(-np.linspace(0, 9, ln_)) * 0.05
    buf[at:at + ln_, 0] += tic

# master
buf = np.tanh(buf * 1.25)
buf *= 0.72 / max(1e-6, np.abs(buf).max())
pcm = (buf * 32767).astype(np.int16)
with wave.open("output/audio-test.wav", "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote output/audio-test.wav", DUR, "s")
