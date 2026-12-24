# monarch-quick-test

First story scaffolded in this repo with the animation-engine skill:

```bash
# from animation-engine/
.venv/bin/python -m engine new ../stories/monarch-quick-test --from quick-test
```

Contents are the upstream `examples/quick-test` template (Dew in a snowy
clearing, 6 s / 30 fps / 180 frames, 12 timed words, bundled
`voice.mp3` + `words.json`) — no GL needed to scaffold or validate it.

## Next (on a machine where `doctor` passes OpenGL)

```bash
# from animation-engine/
.venv/bin/python -m engine still  ../stories/monarch-quick-test --at 1 4 5.6
.venv/bin/python -m engine render ../stories/monarch-quick-test --quality draft
.venv/bin/python -m engine sheet  ../stories/monarch-quick-test/out/draft.mp4
.venv/bin/python -m engine check  ../stories/monarch-quick-test --video ../stories/monarch-quick-test/out/draft.mp4
```

Render outputs go to `../stories/monarch-quick-test/out/` (gitignored).
