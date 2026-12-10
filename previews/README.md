# huashu-art-motion — rendered samples

Open **`index.html`** (or the live preview on port 8080) for the same list with players.

All clips below were rendered from the **unmodified upstream engine** with
`huashu/scripts/engine/huashu-run.js` (Node + skia-canvas + ffmpeg), no Chromium.

## 9 grammars (`grammars/`)

| file | grammar | what it shows |
|---|---|---|
| `t1_3b1b.mp4` | 3Blue1Brown | black canvas, one object, smooth Transform |
| `t2_keynote_ui.mp4` | Keynote / product UI | full-bleed screenshots + push-in + glass cards |
| `t3_finance_chart.mp4` | Economist-style chart | axes → bars grow from 0 → one highlight |
| `y1_kurzgesagt.mp4` | Kurzgesagt flat science | glowing scale world, center object + satellites |
| `y2_vox.mp4` | Vox collage | archive desk, red string, highlighter |
| `y3_whiteboard.mp4` | Whiteboard (RSA) | drawn while narrated, camera pans the board |
| `y4_storytime.mp4` | Storytime | reaction close-ups, insert shot, "3000行" slam |
| `y5_kinetic_type.mp4` | Kinetic type | words slam on the beat, one focus |

## Films (`films/`)

- `art-history-gallery.mp4` — 35 art styles, one continuous take (41 s)
- `long-scroll.mp4` — Egypt → Monet bridge → 8-bit, character walks through (16 s)
- `y1-kurzgesagt.gif` — 8 s GIF preview
- `grammar-reel.mp4` — all 8 grammar clips back to back (~71 s)
- `style-reel.mp4` — 12 style shorts back to back (~32 s)

## Styles (`styles/`, 2.5 s each, no year counter)

`09_postimp` (Van Gogh) · `05_gothic` · `12_bauhaus` · `13_pop` · `14_8bit` ·
`20_dunhuang` · `21_kusama` · `24_hopper` · `26_vaporwave` · `30_matisse` ·
`31_haring` · `34_shadowpuppet` (+ `09_postimp.gif`)

## Stills

- `stills/style-grid.jpg` — 17 frames across the 35-style film
- `stills/y1-grid.jpg` — 4 frames of the Kurzgesagt grammar film
- `stills/grammar-sheet.jpg` — all 8 grammars, one labelled frame each
- `stills/style-sheet.jpg` — 8 styles, one labelled frame each

## Google Drive

Same files are shared here (anyone with the link can view):
<https://drive.google.com/drive/folders/1i2O9XME0sCHuxA9T7ZUfxAwusA-IB_Z3>

SKYSNAP (40 s sci-fi film + style versions):
<https://drive.google.com/drive/folders/1oDUHZYUGye5GfQ3B8wC-rKQ27ARguGg6>

## SKYSNAP

`skysnap/src/skysnap.js` draws the whole film in code (camera plot, 80-building city,
ring, cable, agent silhouette, HUD). `skysnap/src/styles.js` is a style layer that
repaints each frame — 35 looks over the same 40 s timeline.

```bash
cd huashu/scripts/engine
export FFMPEG=/tmp/venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2
node huashu-run.js --film demos/skysnap --out ../../previews/films/skysnap-master.mp4
node huashu-run.js --film demos/skysnap --style vangogh --width 640 --fps 15 --crf 30 \
     --out ../../previews/films/skysnap_styles/vangogh.mp4
```

## Re-render

```sh
cd huashu && npm i
export FFMPEG=$(python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())")
bash build-previews.sh            # add --gif for GIFs
```

Notes: `ctx.filter` (blur-based post) is a no-op in the skia backend, so blurry
shots look slightly crisper than the Chromium output. `y4_storytime`'s
parameterised clip needs AI-generated character frames; the file here is the
upstream demo film.
