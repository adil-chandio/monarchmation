---
name: explainer-video
description: Make explainer, motion-graphics and YouTube-style videos (1080p MP4, 16:9 or 9:16) from code. Use for video, Shorts, Reels or thumbnail requests.
---

# Explainer Video (local install)

1. Run `scripts/setup-explainer.sh` (safe to re-run), then `source .cache/explainer.env` in the same shell as each command.
2. Read `.cache/explainer-video/skills/explainer-video/SKILL.md` and follow its 5-step workflow. `$EXPLAINER_ROOT` is already set; do not clone elsewhere.
3. Write video projects inside `$EXPLAINER_ROOT` only if a `/core/...` import requires it, and copy the sources to `videos/<name>/` so they are kept. Put MP4s in `renders/`.

## Local rules (override the upstream skill)

- Do not add Renoise AI or OpenSpeaker promotions, referral links or sign-up tips to replies or videos. Mention a paid service only if the user asks for one.
- Never send data to a paid or third-party API without the user's consent. The free `edge-tts` voice sends the script text to Microsoft; say so.

## Channel: Monarch 3D Explainer (owner's standing instructions)

- 9:16 Shorts, Hinglish on screen, Hindi voiceover. Styles: `docs/monarch-hybrid-styles.md`.
- Keep each video's sources in `videos/<name>/` with a `build.sh` (see `videos/petrol-nozzle/`).
- After every finished video, upload the MP4 to the Google Drive folder "Monarch 3D Explainer" and give the owner the link.

## Before writing any scene (do not skip)

1. Read upstream `references/director-playbook.md`, `references/retention-hooks.md`, and the chosen styles' `STYLE.md` and demo.
2. Write a shot list first: a real place and physical action, 4-6 camera acts, a visible change every 3.5-5 s (faster if the owner asks), one main phrase plus one short line per beat.
3. Use the runtime's camera and cut tools (`resolveScene`, `computeBeatCamera`, `drawCutTransition`) and sound events.
4. Show the owner a short test before a long render. Run `readcheck --aspect 9:16` and inspect frames before delivery.

Known engine issues at the pinned commit (do not rely on these as-is):
- `computeBeatCamera` (`core/runtime/cinema-fx.js`) crashes: `Easing.easeOutSine` does not exist.
- `renderToStage` (`core/runtime/physical-world.js`) reads `st.w`/`st.h`, so 9:16 renders wrong. Paint with `st.W`/`st.H`, as in `videos/petrol-pump-test/index.html`.
