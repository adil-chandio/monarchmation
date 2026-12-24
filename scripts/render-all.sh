#!/usr/bin/env bash
# Render every story in stories/ at preview (1080p) and final
# (2160p), then run the engine's own checks and make contact sheets.
# Requires a working llvmpipe Mesa (tools/mesa-prefix) -- see
# scripts/build-toolchain.sh, scripts/build-llvm.sh,
# scripts/build-mesa-llvmpipe.sh.  Previews come first so they can
# be uploaded while finals are still rendering.
#
# Usage:  bash scripts/render-all.sh
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
. "$repo/tools/mesa-env.sh"
cd "$repo/animation-engine"
PY=.venv/bin/python

for name in quick-test character-swap avalanche; do
  if [ ! -f "$repo/stories/$name/scene.py" ]; then
    echo "=== scaffold $name ==="
    "$PY" -m engine new "$repo/stories/$name" --template "$name"
  fi
done

for q in preview final; do
  for name in quick-test character-swap avalanche; do
    folder="$repo/stories/$name"
    video="$folder/out/$q.mp4"
    if [ -s "$video" ]; then echo "SKIP  $name $q (exists)"; continue; fi
    echo "=== RENDER $name $q ==="
    "$PY" -m engine render "$folder" --quality "$q"
    echo "DONE  $name $q -> $video"
    echo "=== CHECK $name $q ==="
    "$PY" -m engine check "$folder" --video "$video" || true
    echo "=== SHEET $name $q ==="
    "$PY" -m engine sheet "$video" || true
  done
done
echo "ALL RENDERS DONE"
