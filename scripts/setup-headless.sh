#!/usr/bin/env bash
# monarchmation: headless-Linux setup for the animation-engine skill.
#
# Why this exists (vs. upstream `bash animation-engine/install.sh`):
# upstream requirements.txt pins `opencv-python`, whose wheel links the
# system libGL.so.1. On a headless host with no GL libraries that makes
# `import cv2` (and therefore `python -m engine doctor` / tests) fail.
# The engine only uses cv2 for image resize / contact detection, so the
# functionally identical `opencv-python-headless` wheel is the correct
# choice here. Everything else is identical to the upstream installer:
# private .venv, .env from .env.example, project-local skill
# registration (.claude/ + .agents/ in this repo), then `doctor`.
#
# The one remaining headless blocker is OpenGL >= 3.3 itself: it needs
# a system Mesa/EGL libGL (e.g. Debian `libegl1 libgl1-mesa-dri`).
# No PyPI/GitHub package ships a desktop-GL (version 330) driver, and
# ANGLE only provides OpenGL ES, so this script does not fake it --
# `doctor` will report that one FAIL honestly on a GL-less host.
#
# Usage:  bash scripts/setup-headless.sh
# Idempotent: re-running reuses the venv and re-registers the skills.
set -euo pipefail

project="$(cd "$(dirname "$0")/.." && pwd)"
engine="$project/animation-engine"
cd "$engine" 2>/dev/null || {
  git clone --depth 1 https://github.com/nocodehack/animation-engine "$engine"
  cd "$engine"
}

py=""
for c in python3 python; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys;sys.exit(0 if sys.version_info>=(3,10) else 1)'; then py="$c"; break; fi
done
if [ -z "$py" ]; then
  echo 'FAIL  Python 3.10 or newer not found'; exit 1
fi
echo "OK    Python: $py"

[ -x .venv/bin/python ] || "$py" -m venv .venv
.venv/bin/python -m pip install --disable-pip-version-check -q --upgrade pip
# Headless variant of upstream requirements.txt (opencv only change).
sed 's/^opencv-python>=/opencv-python-headless>=/' requirements.txt > requirements-headless.txt
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements-headless.txt
rm -f requirements-headless.txt  # local artefact only; keep upstream clone clean
echo 'OK    packages installed in .venv (opencv-python-headless)'

[ -f .env ] || cp .env.example .env
echo 'OK    .env present (ELEVENLABS_API_KEY empty until you add it)'

# Project-local registration, same logic as upstream install.sh.
for base in "$project/.claude/skills" "$project/.agents/skills"; do
  dst="$base/animation-engine"
  mkdir -p "$dst"
  cp .claude/skills/animation-engine/SKILL.md "$dst/"
  printf '%s\n%s\n' "$engine" "$engine/.venv/bin/python" > "$dst/engine-root.txt"
  echo "OK    skill registered: $dst"
done

set +e
.venv/bin/python -m engine doctor
code=$?
set -e
echo
if [ "$code" -eq 0 ]; then
  echo 'Setup: ALL CHECKS PASS. Next: Claude Code /animation-engine | Codex: use the animation-engine skill'
else
  echo "Setup: doctor exit $code (expected on a GL-less host: only 'OpenGL >= 3.3' may FAIL -- see README.md)"
fi
exit "$code"
