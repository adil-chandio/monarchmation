#!/usr/bin/env bash
# monarchmation: GPU / Mesa machine setup (Debian & Ubuntu).
#
# `python -m engine doctor` needs a real OpenGL 3.3 context, which on
# Linux means a system Mesa libGL. On a machine with package-mirror
# access this script installs it (llvmpipe software rendering works
# with no GPU at all), starts Xvfb when there is no display (doctor
# uses the X11 backend by default), then runs the headless install
# and the setup check. On success it renders the first story draft.
#
# Windows: no apt needed -- install a current GPU driver, then run
#   ANIMATION_SKILL_HOME=<this repo> powershell -ExecutionPolicy Bypass -File animation-engine/install.ps1
#
# Usage:  bash scripts/setup-gpu.sh
set -euo pipefail

if ! command -v apt-get >/dev/null; then
  echo 'FAIL  apt-get not found (Debian/Ubuntu only). Install Mesa manually:' >&2
  echo '      libegl1 + libgl1-mesa-dri (+ xvfb if headless), then run' >&2
  echo '      bash scripts/setup-headless.sh && bash scripts/check-setup.sh' >&2
  exit 1
fi

echo '== 1/4 system packages (Mesa + Xvfb) =='
sudo apt-get update
sudo apt-get install -y libegl1 libegl-mesa0 libgl1-mesa-dri libglx-mesa0 xvfb python3 python3-venv

echo '== 2/4 virtual display (only when DISPLAY is unset) =='
xvfb_pid=""
if [ -z "${DISPLAY:-}" ] && command -v Xvfb >/dev/null; then
  Xvfb :99 -screen 0 1024x768x24 >/dev/null 2>&1 &
  xvfb_pid=$!
  sleep 2
  export DISPLAY=:99
  echo "OK    Xvfb started (pid $xvfb_pid, DISPLAY=$DISPLAY)"
fi
cleanup() { [ -n "$xvfb_pid" ] && kill "$xvfb_pid" 2>/dev/null || true; }
trap cleanup EXIT

echo '== 3/4 engine install (headless requirements) =='
bash "$(dirname "$0")/setup-headless.sh" || true

echo '== 4/4 setup check =='
if bash "$(dirname "$0")/check-setup.sh"; then
  echo '== doctor green: rendering first story (draft) =='
  (cd animation-engine && .venv/bin/python -m engine render ../stories/monarch-quick-test --quality draft)
  echo 'DONE  -> stories/monarch-quick-test/out/draft.mp4'
else
  echo 'FAIL  setup check still red -- run: animation-engine/.venv/bin/python scripts/gl-probe.py' >&2
  exit 1
fi
