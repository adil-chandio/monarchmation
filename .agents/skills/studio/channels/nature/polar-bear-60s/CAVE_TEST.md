# Cave look · 14 s test

**File:** `output/cave-test.mp4` — 14.00 s, 1920×1080, 24 fps, H.264 + AAC 192k, 6.9 MB.
**Script:** `code/render_cave.py` (materials + 3 shots) · `code/audio_test.py` (14 s cue).
**Rebuild:** `PYTHONPATH=/tmp/pylibs python3 code/render_cave.py --out output/cave-silent.mp4` then mux `output/audio-test.wav`.

## What changed vs the rejected cut

The old cut failed on **material**, not on grammar. Nothing about the 2-grammar spine moved.
Every frame is now shot *on a rock wall*: fbm relief → normals → raking light, cracks, ochre
patches, then charcoal pigment that sits *in* the relief (grain-modulated, fuzz halo, dust)
instead of a flat vector fill on a gradient.

| layer | old (rejected) | now |
|---|---|---|
| background | navy gradient + grid | rock relief, cracks, 3 ochre chambers |
| subject | flat vector bear, rim light 8–13 px | charcoal mass + scratched contours + chalk spine |
| light | rim light | firelight (moving source), embers, vignette |
| type | gold sans, safety-line layout | chalk on rock: solid, dry-brush, wobbled, dust |
| signal colour | gold | ember + red ochre (period-correct, same rule) |
| motion | eased tweens | two-pose stepped flip (rate 4.5) + slow push-in |

## Shots

1. **0.0–4.0 emerge** — animal painted on the wall, walking, fire behind it.
2. **4.0–8.0 title** — chalk: POLAR BEAR / vs / THE ICE AGE, ochre rule, SEVEN ROUNDS.
3. **8.0–14.0 x-ray** — the forelimb as a chalk bone diagram on the same wall: scapula,
   humerus, radius + ulna, carpus, metacarpals, 4 claws, ochre tally, ember lever arc, 2-inch rule.

## Known rough edges (fix before the 60 s rebuild)

- The animal's head still reads a little heavy/bear-hippo at thumbnail size. Body, hump, legs and tail are right; the head is the last 10 %.
- The x-ray panel is a diagram, not a shot: it needs the animal's dark arm behind the bones so the bones read *inside* the bear. (Tried once, coordinates were off — not retried.)
- Nothing is colour-graded per chamber yet; all three shots share one wall tone.
- No VO in the test on purpose — the voice and the sound design were approved in the last round and are unchanged.

## Gate

User approves the look → the whole 60 s slice is rebuilt in cave (same script, same VO, same
timings, same 16-shot structure), then the remaining 420 s.
