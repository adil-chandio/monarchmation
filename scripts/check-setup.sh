#!/usr/bin/env bash
# monarchmation: full setup verification (doctor + unit tests + story
# validation that does not need a GL context).
#
# Exits 0 only if doctor passes. On a GL-less headless host it exits
# non-zero on purpose -- but still reports which non-GL parts pass, so
# a render-blocking OpenGL FAIL is never confused with a broken install.
# Usage:  bash scripts/check-setup.sh
set -u

project="$(cd "$(dirname "$0")/.." && pwd)"
engine="$project/animation-engine"
py="$engine/.venv/bin/python"

if [ ! -x "$py" ]; then
  echo 'FAIL  venv missing: run bash scripts/setup-headless.sh first'; exit 1
fi
cd "$engine"
# Use the locally built Mesa (tools/mesa-prefix) when present, so
# doctor's OpenGL check can pass on this headless host.
if [ -f "$project/tools/mesa-env.sh" ]; then
  # shellcheck disable=SC1091
  . "$project/tools/mesa-env.sh"
fi

echo '== 1/3 doctor =='
"$py" -m engine doctor; doctor_code=$?
echo
echo '== 2/3 unit tests (no GL needed) =='
"$py" -m unittest discover -s tests -v; tests_code=$?
echo
echo '== 3/3 story validation (no GL needed): ../stories/monarch-quick-test =='
"$py" - <<'PY'
import json, runpy
from engine.voice import _validate
words = _validate(json.load(open("../stories/monarch-quick-test/words.json")))
scene = runpy.run_path("../stories/monarch-quick-test/scene.py")["scene"]
print(f"words: {len(words)} ({words[0]['s']}s -> {words[-1]['e']}s)")
print(f"scene: {type(scene).__name__} length={scene.length}s fps={scene.fps} frames={len(scene.frames())}")
print("OK: scene imports and word times validate without a GL context")
PY
story_code=$?
echo
echo "SUMMARY  doctor=$doctor_code  tests=$tests_code  story=$story_code"
if [ "$doctor_code" -eq 0 ]; then
  echo 'RESULT: READY TO RENDER (draft -> preview -> final)'
elif [ "$tests_code" -eq 0 ] && [ "$story_code" -eq 0 ]; then
  echo 'RESULT: Install is correct; only OpenGL >= 3.3 is missing (system libGL).'
  echo '        On a GPU machine: re-run setup, then doctor, then render (see README.md).'
else
  echo 'RESULT: Something besides OpenGL is broken -- see output above.'
fi
[ "$doctor_code" -eq 0 ]
