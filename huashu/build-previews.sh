#!/usr/bin/env bash
# build-previews.sh — render the whole sample set with huashu-run.js (Node + skia-canvas).
# No Chromium needed. Needs: npm i skia-canvas, an ffmpeg binary.
#
#   bash build-previews.sh [--gif]
#
# Outputs into ../../previews/
set -u
cd "$(dirname "$0")/scripts/engine" || exit 1
OUT=../../../previews
RUN="node huashu-run.js"
mkdir -p "$OUT/grammars" "$OUT/films" "$OUT/styles" "$OUT/stills"

say() { printf '\n\033[1m== %s\033[0m\n' "$*"; }

say "8 参数化语法 (examples/*.json)"
for g in t1_3b1b t2_keynote_ui t3_finance_chart y1_kurzgesagt y2_vox y3_whiteboard y5_kinetic_type; do
  $RUN --spec examples/$g.json --out "$OUT/grammars/$g.mp4" 2>/dev/null
done
# y4 storytime 的参数化片段需要角色帧库（AI 生帧），示例里是占位路径 → 用上游示范片
$RUN --film demos/y4_storytime --out "$OUT/grammars/y4_storytime.mp4" 2>/dev/null

say "艺术史速通整片 35 风格 (eras_gallery.js)"
$RUN --film gallery --out "$OUT/films/art-history-gallery.mp4" 2>/dev/null

say "长卷穿越 (long_scroll demo)"
$RUN --film demos/long_scroll --out "$OUT/films/long-scroll.mp4" 2>/dev/null

say "单风格短片 (scenes/, 各 3 秒)"
# 场景 id 用 eras_gallery.js 里的（35 风格片）：--film gallery --solo <id>
for s in 09_postimp 14_8bit 05_gothic 34_shadowpuppet 20_dunhuang 21_kusama 26_vaporwave 31_haring 24_hopper 30_matisse 13_pop 12_bauhaus; do
  $RUN --film gallery --solo "$s" --from 0 --to 2.5 --no-counter --out "$OUT/styles/$s.mp4" 2>/dev/null
done

say "静帧拼图素材"
$RUN --film gallery --png 1,7,9.5,12,13.8,17,20,24,28,31 --out "$OUT/stills/gallery" 2>/dev/null
$RUN --film demos/y1_kurzgesagt --png 1,2.6,5.2,7.4 --out "$OUT/stills/y1" 2>/dev/null

if [ "${1:-}" = "--gif" ]; then
  say "GIF 预览"
  $RUN --spec examples/t3_finance_chart.json --gif "$OUT/grammars/t3_finance_chart.gif" --gif-width 720 2>/dev/null
  $RUN --film demos/y1_kurzgesagt --gif "$OUT/films/y1-kurzgesagt.gif" --gif-width 720 2>/dev/null
  $RUN --film gallery --solo 09_postimp --from 0 --to 4 --no-counter --gif "$OUT/styles/09_postimp.gif" --gif-width 720 2>/dev/null
fi

say "done"
ls -la "$OUT"/*/*.mp4 2>/dev/null | head -30
