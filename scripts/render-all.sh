#!/usr/bin/env bash
# Render every story in stories/ at preview (1080p) and final
# (2160p), then run the engine's own checks and make contact sheets.
# Requires a working llvmpipe Mesa (tools/mesa-prefix) -- see
# scripts/build-toolchain.sh, scripts/build-llvm.sh,
# scripts/build-mesa-llvmpipe.sh.  Previews come first so they can
# be uploaded while finals are still rendering.
#
# Variant stories (e.g. character-swap, whose scene.py is a dict of
# scenes) render one file per variant: out/<variant>/<quality>.mp4,
# with no combined file.  `engine check --video` is given the first
# variant file and remaps it per variant; `engine sheet` runs on
# every produced file.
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

for q in preview final; do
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
    done
  done
done
echo "ALL RENDERS DONE"
