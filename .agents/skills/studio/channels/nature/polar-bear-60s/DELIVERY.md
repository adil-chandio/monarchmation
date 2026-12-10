# DELIVERY — POLAR BEAR vs THE ICE AGE · 60 s slice

**Watch:** `output/polar-bear-60s.mp4`

| | |
|---|---|
| Length | 60.00 s, 21.8 MB |
| Picture | 1920×1080, 24 fps, H.264 High, yuv420p, CRF 20, faststart |
| Sound | AAC stereo, 192 kb/s, 48 kHz — 7 VO clips + synthesised bed, muxed at render time |
| Grammar | y1 Kurzgesagt spine (84 %) + y5 kinetic type (11 %, 3 slams) + 2 borrowed devices |
| Shots | 16 |
| Speech | 41.51 s of VO in 60 s — 18.5 s of air |
| Source | `SCRIPT-8MIN-POLAR-BEAR-vs-ICE-AGE.md` (Drive, sections COLD OPEN + HERO STATS) |

## What this is

Minute one of the 480 s film, built on its own so the look can be judged before seven more
minutes are spent on it. It covers the script's cold open and the hero-stat block:

**wind → the question → three threats → the bear → title → four numbers → the mechanism → the turn.**

Everything on screen comes from the script: the 12 ft sloth, the 4,000 lb tank, the six hunters,
1,100 pounds, ten feet standing, a one-foot paw, two inches of claw, 400 miles of swimming, and the
line *"he is the biggest land predator alive — but alive is about to become the problem."*

## The rule set it was built to (and passes)

1. **Two grammars only** — y1 spine + y5 accent. The X-ray dive and the height ruler are *devices*
   inside y1, not extra grammars.
2. **y5 only at doorways** — the question (4.4 s), the title (22.6 s), the verdict (54.0 s). Three
   pages, longest 5.4 s, none of them carrying a fact they invented.
3. **Gold is a signal, not a colour** — six appearances, all stats or verdicts. If a frame has gold
   in it, a number or a judgement is on screen.
4. **Silhouette first** — no lit faces, no cartoon eyes, one key light from the upper-left, rim light
   made by mask difference so the edge never becomes an outline.
5. **One world** — one horizon at y = 800 for 14 of 16 shots; the top-down print and the X-ray grid
   are the two deliberate language switches.
6. **Zero gore** — the threat is carried by shape, scale and grade.

## How it was built

- `code/render_bear.py` — the whole film in one file: ice world (aurora, moon, ridges, horizon fog,
  3 parallax snow layers, wind sheets, crack lines, drifts), a Catmull-Rom bear rig with four
  spline legs and a real walk cycle, rim-light compositing, gold type with gradient + bloom, the
  three cold-open hardware silhouettes, the X-ray forearm, and one cached frost/vignette/grain pass.
  Deterministic; no browser, no GPU. ~0.25 s per frame.
- `code/audio_60s.py` — numpy synthesis: filtered-noise wind with breathing gusts, a 46/69/92 Hz
  drone, an ice shimmer, three impacts (0.0 / 22.6 / 54.0) and a 5 dB duck under speech.
- `code/sheet.py` — contact-sheet QA helper (`python3 code/sheet.py out.png 5 12 21 ...`).
- Rebuild: `PYTHONPATH=/tmp/pylibs python3 code/audio_60s.py && python3 code/render_bear.py --out output/polar-bear-60s.mp4`

## Files

| Path | What |
|---|---|
| `output/polar-bear-60s.mp4` | the master |
| `output/audio.wav` | 60 s mix (stems are regenerated from `code/audio_60s.py`) |
| `output/vo/v1..v7.mp3` | the seven narration clips (`voice-00`) |
| `qa/f00..f15.jpg`, `qa/sheet_final.png` | frames pulled from the encoded file |
| `style.md` | grammar decision, look rules, palette, layer map |
| `镜头表.md` | 16-shot table with timings, VO cues and captions |
| `brief.json` | machine-readable brief |
| `审片.md` | review pass — passes, with two named weak spots |

## Known weak spots (fixed or accepted before the 480 s version)

- **The swimmer (39–48 s)** is the weakest shot. Accepted for the slice; the fix for the full film
  is a dedicated swim rig with a paddling foreleg, or a low front three-quarter so the head fills
  more frame.
- The talon (9.8 s) still leans "sickle"; one more curve pass would make it a claw without the caption.
- The white-out (0–2 s) is deliberately empty; if the client wants no dead air, it becomes a
  0.9 s flash into the question instead.

## Next, only on your go-ahead

The remaining 420 s: 7 rounds + the mystery (Neanderthals) + the tally, verdict spectrum
**2W / 4L / 1 draw**, 5 X-ray dives, 3 sim beats (pack circle, tail-club physics, stamina battery).
Same grammar, same rig, same sound bed — extended, not restarted.
