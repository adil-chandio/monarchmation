"""Volcano escape (30 s). Ash climbs the trail, the volcano blows, and the long sprint to safe ground."""

from math import cos, exp, pi, sin
from pathlib import Path

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.interpolate import CubicSpline

from engine.animation import gesture, turn, walk
from engine.camera import Shot
from engine.characters import CharacterSpec, pose
from engine.core import V, ease, eye3, rot, up
from engine.environments import house, lantern, pine, terrain
from engine.scene import Scene

# ---------------------------------------------------------------- terrain
CRATER = (0.0, -42.0)


def ground(x, z):
    x = np.asarray(x, float)
    z = np.asarray(z, float)
    d = np.hypot(x - CRATER[0], z - CRATER[1])
    cone = 34 * np.clip(1 - d / 64, 0, 1) ** 1.25 - 9 * np.exp(-((d / 8) ** 2))
    mask = np.clip((-z - 2) / 16, 0, 1)
    mask = mask * mask * (3 - 2 * mask)
    rugged = (
        0.9 * np.sin(x * 0.23 + z * 0.31)
        + 0.55 * np.sin(x * 0.71 - z * 0.43)
        + 0.3 * np.sin(x * 1.7 + z * 1.3)
    ) * np.clip((d - 6) / 26, 0, 1)
    flat = np.clip((np.abs(z - 1.6) - 2.6) / 3.0, 0, 1)
    return cone * mask + rugged * mask * flat


def flow_x(z):
    return 2.0 + 7.0 * float(np.clip((z + 31) / 28, 0, 1))


# ---------------------------------------------------------------- cast
ash = CharacterSpec(
    "Ash", "knit", skin="#eaa06c", body="#e64a19", clothes="#263238",
    hair="#1d2126", hat="#ff8a3d", cheek="#ef9a7a", eyes="#170b12",
    mouth="#2b0d12", ratio=1.06, band=(1.02, 1.10), expression="smile",
)
sol = CharacterSpec(
    "Sol", "swept", skin="#ffd9a8", body="#ffd54f", clothes="#37474f",
    hair="#f4e3b2", hat="#ffec8b", cheek="#ffab91", eyes="#170b12",
    mouth="#2b0d12", ratio=1.04, band=(1.00, 1.08), expression="smile",
)

# ---------------------------------------------------------------- run clock
YAW = 0.93
HEADING = V(sin(YAW), 0, cos(YAW))
ORIGIN = V(-3.4, 0, 1.6)
STRIDE, CAD = 1.05, 3.1
def _ss(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


_ts = np.arange(0, 30.001, 0.01)
_prof = _ss(8.4, 9.4, _ts) * (1 - _ss(16.2, 17.4, _ts))
_walk_clock = CubicSpline(_ts, cumulative_trapezoid(_prof, _ts, initial=0))
GUIDE_ORIGIN = ORIGIN + V(HEADING[2], 0, -HEADING[0]) * 2.2
GUIDE_RIM = GUIDE_ORIGIN + V(0, 0, 0.8)


def clock(t):
    return float(_walk_clock(np.clip(t, 0, 30.0)))


def hero_pos(t):
    return ORIGIN + HEADING * (STRIDE * CAD * clock(t))


# ---------------------------------------------------------------- camera
def _track_keys(samples):
    keys = []
    for t, fov in samples:
        p = hero_pos(t)
        eye = p - HEADING * 0.7 + V(0, 1.85, 6.0)
        aim = p + V(0, 1.45, 0) + HEADING * 0.7
        keys.append((t, tuple(eye), tuple(aim), fov))
    return keys


village = Shot(
    "village", 0,
    [
        (0.00, (-4.800, 2.400, 11.000), (-2.400, 3.200, -4.000), 54.0),
        (1.25, (-4.659, 2.353, 10.828), (-2.337, 3.309, -4.312), 53.5),
        (2.50, (-4.350, 2.250, 10.450), (-2.200, 3.550, -5.000), 53.0),
        (3.75, (-4.041, 2.147, 10.072), (-2.062, 3.791, -5.688), 52.5),
        (5.00, (-3.900, 2.100, 9.900), (-2.000, 3.900, -6.000), 52.0),
    ],
    light="dusk", shadow=((0, 0, -25), 45), sd=0.35,
)

rim = Shot(
    "rim", 5,
    [
        (5.0, (-3.2, 1.9, 8.6), (-1.8, 5.2, -8), 50),
        (6.3, (-2.9, 1.9, 8.35), (-1.65, 5.6, -9), 49),
        (8.4, (-2.65, 1.85, 8.15), (-1.5, 5.9, -10), 51),
    ],
    light="dusk", shadow=((0, 0, -25), 45), sd=0.22,
)

escape = Shot(
    "escape", 8.4,
    _track_keys([(8.4, 54), (10.0, 53), (12.0, 52), (14.0, 52), (16.0, 53), (17.4, 52)]),
    light="dusk", shadow=((0, 0, -25), 45), sd=0.16,
    fast=((8.4, 9.6), (15.5, 17.6)), rush=((9.6, 15.4),),
)

_end = hero_pos(30.0)
_side = V(HEADING[2], 0, -HEADING[0])


def _safe_keys():
    aim = _end + V(0, 1.42, 0) + _side * 0.8
    keys = []
    for i in range(9):
        u = i / 8
        uu = u * u * (3 - 2 * u)
        off = V(3.2, 2.2, 6.4) + (V(2.1, 1.9, 5.0) - V(3.2, 2.2, 6.4)) * uu
        keys.append((17.4 + 12.6 * u, tuple(_end + off), tuple(aim), 50 - 4 * u))
    return keys


safe = Shot(
    "safe", 17.4,
    _safe_keys(),
    light="dusk", shadow=((4, 0, -20), 40), sd=0.25,
)

# ---------------------------------------------------------------- world
BOULDERS = [(2.0, 2.5, 1.5), (4.0, 2.0, 1.15), (6.0, 2.5, 1.9),
            (3.0, 3.0, 1.3), (5.0, 3.0, 1.65), (7.5, 2.0, 1.05)]


def world(m):
    terrain(m, np.linspace(-95, 95, 115), np.linspace(-100, 42, 115), ground)
    # Molten crater pool.
    m.ball(V(0, float(ground(0.0, -42.0)) + 0.4, -42.0), (6.5, 0.9, 6.5), 46, 0, eye3, 20, 10)
    # Scattered basalt rocks.
    rng = np.random.default_rng(11)
    for _ in range(110):
        x, z = rng.uniform(-62, 62), rng.uniform(-58, -4)
        if z > -34 and abs(x - flow_x(z)) < 4.5:
            continue
        if z > -10 and abs(x) < 16:
            continue
        y = float(ground(x, z))
        if y < 0.4:
            continue
        s = rng.uniform(0.7, 3.2)
        m.ball(V(x, y - s * 0.3, z), (s, s * rng.uniform(0.6, 1.0), s * 0.9), 25, 0, rot(rng.uniform(0, 3)), 10, 7)
    for x, z, h in [(-16, 2, 7), (-19, 9, 9), (17, 6, 8), (20, -3, 6), (-13, -6, 6), (15, -8, 7)]:
        pine(m, V(x, float(ground(x, z)) - 0.1, z), h, x * 0.37)
    house(m, V(2.5, float(ground(2.5, -5.0)), -5.0), w=4.5, h=3.4, c=0.6, shop=True)
    lantern(m, _end + V(2.6, 0, -0.5))
    lantern(m, V(-1.3, 0, -0.7))
    lantern(m, V(4.6, float(ground(4.6, -3.4)), -3.4))
    # Warning signs.
    for pos, size, c, yaw in [
        (V(-0.2, 1.15, -1.6), (3.4, 1.1, 0.16), 0, 3.29),
        (V(7.6, 1.1, -3.2), (3.2, 1.05, 0.16), 1, 3.59),
        (V(15.2, 1.1, 13.2), (2.8, 1.0, 0.16), 2, 3.99),
    ]:
        m.box(pos, size, 37, c, rot(yaw))
        for d in (-1, 1):
            foot = pos + rot(yaw) @ V(d * size[0] * 0.42, -0.6, -0.05)
            m.rod(foot + V(0, -0.55, 0), foot + V(0, 0.55, 0), 0.05, 44)


# ---------------------------------------------------------------- effects
_ash_rng = np.random.default_rng(5)
ASH = _ash_rng.random((90, 4))


def boulders(m, t):
    for i, (x0, dx, r) in enumerate(BOULDERS):
        u = ease(8.1 + 0.55 * i, 12.3 + 0.55 * i, t)
        if u <= 0:
            continue
        x = x0 + dx * u
        z = -6 + 4 * u
        y = float(ground(x, z)) + r * 0.95 + abs(sin(u * 9 + i * 1.7)) * 2.0 * max(0.0, 1 - u * 0.85)
        m.ball(V(x, y, z), (r, r, r), 25, 0, rot(u * 7 + i), 9, 7)


def animate(m, t):
    fx = m.air
    flash = 3.2 * exp(-(((t - 8.0) * 4.5) ** 2)) + 0.9 * exp(-(((t - 14.6) * 3.0) ** 2))
    m.uniforms.update(tm=t, flash=float(flash), burst=V(0, 28, -42))

    # Eruption plume: wisps first, then the big column after the burst.
    growth = 0.45 * ease(0.5, 3.0, t) + 0.55 * ease(7.9, 8.6, t)
    a = np.linspace(0, 1, 18)
    age = (t * 0.30 + a) % 1
    fx.emit(
        np.stack((0 + age * 4 * np.sin(a * 9), 26 + age * 22, -42 + age * 2), 1),
        2.2 + age * 7.5, (1 - age) * 0.7 * growth, 3, a,
    )
    # Eruption fountain spray just after the burst.
    if 7.9 < t < 9.8:
        rng = np.random.default_rng(23)
        for _ in range(70):
            born = 8.0 + rng.random() * 1.1
            age = t - born
            if age < 0 or age > 1.4:
                continue
            vx, vy, vz = rng.uniform(-2.5, 2.5), rng.uniform(9, 19), rng.uniform(-1, 3.5)
            fx.emit(
                V(vx * age, 27 + vy * age - 7 * age * age, -42 + vz * age),
                0.5 + age * 1.4, (1 - age / 1.4) * 0.9, 1, float(rng.random()),
            )

    if t < 8.4:
        flinch = ease(8.0, 8.2, t)
        face = "blink" if 0.72 < t < 0.86 or 3.4 < t < 3.54 or 6.1 < t < 6.24 else "surprised" if t > 8.0 else "smile"
        pose(
            m, t, ash, ORIGIN, yaw=pi, turn=-0.55 * ease(7.7, 8.35, t),
            nod=0.18 * flinch, lean=-0.1 * flinch, expression=face, id="ash",
        )
        raised = GUIDE_RIM + V(0.72 + 0.12 * sin(9 * t), 2.5 + 0.05 * sin(13 * t), 0.15)
        pose(
            m, t, sol, GUIDE_RIM, yaw=0.35, hands=[None, raised],
            expression="smile", bob=0.012 * sin(2 * t), id="guide",
        )
    else:
        face = "surprised" if t < 9.6 else "determined" if t < 17.4 else "smile"
        walk(
            m, clock(t), ash, ORIGIN, yaw=YAW, stride=STRIDE, cadence=CAD, running=True,
            wave=max(gesture(t, 18.2, 21.0), gesture(t, 25.0, 27.5), gesture(t, 28.2, 29.8)), turn=turn(t, 17.4, 18.4, 0.0, -0.7),
            expression=face, id="ash",
        )
        walk(
            m, clock(t), sol, GUIDE_ORIGIN, yaw=YAW, stride=1.02, cadence=3.18, running=True,
            wave=max(gesture(t, 10.5, 12.5), gesture(t, 18.6, 21.5), gesture(t, 26.0, 28.5)),
            expression="smile", id="guide",
        )
        # Dust kicked up behind the hero's feet.
        if t < 17.4:
            b = np.linspace(0, 1, 14)
            age = (t * 2.4 + b) % 1
            centers = np.array([
                hero_pos(max(8.4, t - ag * 0.45)) - HEADING * 0.4
                + V(0.3 * sin(ad * 40), 0.25 + ag * 0.7, 0.3 * cos(ad * 31))
                for ad, ag in zip(b, age)
            ])
            fx.emit(
                centers, 0.25 + age * 0.8,
                0.34 * (1 - age) * ease(8.4, 9.0, t) * (1 - ease(16.8, 17.4, t)), 1, b,
            )

    boulders(m, t)
    # Near-miss: the biggest boulder slams down behind the runners.
    if 14.35 < t < 15.35:
        age = t - 14.35
        fx.emit(
            V(-2.5, float(ground(-2.5, -2.0)) + 0.4 + age * 1.2, -2.0),
            0.6 + age * 2.2, (1 - age) * 0.7, 1, 0.37,
        )

    # Ashfall drifting around the runner.
    base = hero_pos(t) if t >= 8.4 else ORIGIN
    fx.emit(
        np.stack((
            base[0] + (ASH[:, 0] - 0.5) * 14,
            0.2 + (ASH[:, 2] * 7 - t * (0.6 + ASH[:, 3] * 0.8)) % 7,
            base[2] + (ASH[:, 1] - 0.5) * 10,
        ), 1),
        0.03 + 0.05 * ASH[:, 3], 0.5 * ease(7.9, 9.5, t), 0, ASH[:, 0],
    )


scene = Scene(
    length=30.0,
    fps=30,
    shots=[village, rim, escape, safe],
    world=world,
    animate=animate,
    cast=(ash, sol),
    signs=("DANGER", "RUN THIS WAY!", "SAFE"),
    shader=Path(__file__).with_name("volcano.glsl").read_text(encoding="utf-8"),
    cues=[(4.6, "rumble"), (8.0, "thump"), (8.05, "crack"), (8.4, "wind")]
    + [(8.75 + i * 0.32, "step") for i in range(27)]
    + [(12.9, "thump"), (14.6, "thump"), (17.5, "chime"), (24.0, "pass"), (28.5, "chime")],
)
