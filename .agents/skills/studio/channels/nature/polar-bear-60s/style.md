# POLAR BEAR vs THE ICE AGE — 60 s slice · style sheet

**File:** `output/polar-bear-60s.mp4` · 60.00 s · 1920×1080 · 24 fps · H.264 + AAC stereo 48 kHz
**Source script:** `SCRIPT-8MIN-POLAR-BEAR-vs-ICE-AGE.md` (Drive ID `1akn14Xs9nmfcYhBEhYD-VwMYS8gbhcsm`)
**Slice:** COLD OPEN (0:00–0:30) + HERO STATS (0:30–1:05), trimmed to 60.0 s — the first minute of a 480 s film.

---

## 1. The grammar (decided before a single frame)

| Layer | Grammar | Card | Share |
|---|---|---|---|
| Spine | **y1 Kurzgesagt** — one concrete subject inside a glowing, scalable world; the environment layer is always alive, the subject changes on VO cues | `动画语法/y1_kurzgesagt.md` | ~84 % |
| Accent | **y5 Kinetic Type** — three slams only, at doorways | `动画语法/y5_kinetic_type.md` | ~11 %, 3 moments |
| Borrowed device | **X-ray dive** (y1's own scale language, the script's moat) | — | 1 shot, 6.2 s |
| Borrowed device | **t3 chart** — the height ruler is a measurement graphic, not a pose | `动画语法/t3_finance_chart.md` | 1 shot |

Two grammars maximum, per the skill line `一支片最多用 2 种片段语法`.

**Why not the others** (carried over from the grammar answer): y2 needs evidence materials; y3 is lesson
pacing; y4 needs a first person; t1 morph is no-cut while a battle film is cut-heavy; t2 is a template
look; t3 is one chart, not a spine; y6 splits attention between host and VO.

## 2. The three doorways (where y5 is allowed)

| # | Time | Type | Why it earns a slam |
|---|---|---|---|
| 1 | 4.4–9.8 s | `COULD A POLAR BEAR / BEAT EVERY / ICE AGE PREDATOR?` — the question, three lines, one at a time, **ice white, not gold** | the mystery doorway; carries no number |
| 2 | 22.6–25.4 s | `POLAR BEAR / vs / THE ICE AGE` — **gold slam**, impact flash + shake | the title |
| 3 | 54.0–57.0 s | `BUT ALIVE / IS THE PROBLEM` — **gold slam** | the verdict that opens the next 7 minutes |

Nothing else on screen is gold.

## 3. Look rules (locked)

- **Silhouette first.** Night blizzard, one light direction (key from upper-left), rim light only.
  No lit cartoon faces anywhere — the bear never shows an eye.
- **Gold `#F2B33D` is reserved** for stat and verdict type. Every other mark is ice, cyan or bone.
- **One world, one horizon** (y = 800) for 14 of 16 shots. The two exceptions are deliberate
  language switches: the top-down snow plane (38 s) and the X-ray grid (48–54 s).
- **Zero gore.** Nothing bleeds, nothing dies on camera in this minute; the threat is carried by
  shape, scale and the colour grade.
- **Rim light is a mask difference, not an outline.** Every silhouette uses
  `mask − shift(mask, +13, +16)` so the light comes from one direction only.

## 4. Palette

| Role | Hex | Use |
|---|---|---|
| Night ink | `#04080F` | silhouettes, void |
| Deep navy | `#071426` | sky top, water |
| Ice | `#CFE9F5` | type, ruler ticks, snow rim |
| Cyan | `#35C7E8` | labels, measurement, scan grid |
| Gold | `#F2B33D` | **stats + verdicts only** |
| Bone | `#F5F1E6` | X-ray bone |

## 5. How each layer is implemented (no Chromium)

The `huashu-art-motion` engine needs a browser, which this sandbox does not have, so the same
grammar is re-expressed in **Pillow + numpy** (`code/render_bear.py`, deterministic, seeded):

| Layer | Implementation |
|---|---|
| 1. Fixed skeleton | one horizon (`GROUND = 800`), one moon, one aurora sheet, one grain/frost/vignette pass for every frame |
| 2. Living world | aurora drift, 3 parallax snow layers, wind sheets, blizzard fingers, crack lines, moon halo — all moving even when the subject is still |
| 3. Subject rig | a Catmull-Rom spline body (`BODY`, 25 control points) + 4 spline legs + separate head/ear/tail; feet anchored to the horizon so the animal is always *standing on something* |
| 4. Rim light | `rim_of(mask, +13, +16)` → cyan crescent, then a tighter white core crescent, then a weak ice bounce from the ground |
| 5. Type | DejaVu Sans Bold, letter-spaced, gold vertical gradient + Gaussian bloom; all slams use the same 2-frame impact flash and a sub-frame shake |
| 6. Sound | `code/audio_60s.py` — numpy synthesis (filtered-noise wind, 46/69/92 Hz drone, ice shimmer, 3 impacts) + the 7 VO clips, ducked 5 dB under speech |

## 6. What the eye should read at 1 s per still

1. **Empty white** — nothing but wind. (0–4.4)
2. **A question** — three lines of ice-white type, then the world returns. (4.4–9.8)
3. **Three threats as hardware** — a megathere talon, a spiked tail mace, a Clovis spear; each with
   a caption that carries the number, never the drawing. (9.8–18.9)
4. **One animal** — the bear walks out of the drift, then the title lands in gold. (18.9–25.4)
5. **Four numbers** — 1,100 lb · 10 ft · 2 in · 400 mi — every one of them gold and measured, not
   decorated. (30–47.8)
6. **The mechanism** — an X-ray forearm and the keratin hook that ends it. (47.8–54)
7. **The turn** — `BUT ALIVE IS THE PROBLEM`, then black. (54–60)
