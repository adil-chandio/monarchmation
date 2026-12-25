#!/usr/bin/env bash
# Flash mode: render every story at draft (540p) -- the fast path to
# complete videos -- then run the engine's own checks and make
# contact sheets.  Same story/variant handling as scripts/render-all.sh,
# but draft only (the true 2160p final needs ~8x the preview render
# work per frame; see README timings).
#
# Usage:  bash scripts/render-flash.sh
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
. "$repo/tools/mesa-env.sh"
cd "$repo/animation-engine"
PY=.venv/bin/python

for name in quick-test character-swap avalanche; do
  if [ ! -f "$repo/stories/$name/scene.py" ]; then
    echo "=== scaffold $name ==="
    "$PY" -m engine new "$repo/stories/$name" --from "$name"
  fi
done

# How many variants does a story render? 1 for a plain Scene,
# N for a dict of scenes.
variant_count() {
  "$PY" -c "
import runpy, sys
s = runpy.run_path(sys.argv[1])['scene']
print(len(s) if isinstance(s, dict) else 1)
" "$1"
}

q=draft
for name in quick-test character-swap avalanche; do
  folder="$repo/stories/$name"
  mapfile -t files < <(find "$folder/out" -name "$q.mp4" 2>/dev/null | sort)
  if [ "${#files[@]}" -ge "$(variant_count "$folder/scene.py")" ] && [ "${#files[@]}" -ge 1 ]; then
    echo "SKIP  $name $q (all ${#files[@]} variant files exist)"
  else
    echo "=== RENDER $name $q ==="
    "$PY" -m engine render "$folder" --quality "$q"
    echo "DONE  $name $q"
  fi
  mapfile -t files < <(find "$folder/out" -name "$q.mp4" 2>/dev/null | sort)
  if [ "${#files[@]}" -eq 0 ]; then
    echo "FAIL  $name $q: no $q.mp4 produced" >&2
    continue
  fi
  echo "=== CHECK $name $q ==="
  "$PY" -m engine check "$folder" --video "${files[0]}" || true
  for f in "${files[@]}"; do
    echo "=== SHEET $name $q: $f ==="
    "$PY" -m engine sheet "$f" || true
    # engine sheet overwrites sheet.jpg next to the video; keep the
    # draft sheet/optics separate from any existing preview sheet.
    sheet="$(dirname "$f")/sheet.jpg"
    if [ -f "$sheet" ]; then
      mv "$sheet" "$(dirname "$f")/sheet-$q.jpg" || true
    fi
  done
done
echo "FLASH ALL DONE"
