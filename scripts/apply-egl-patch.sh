#!/usr/bin/env bash
# Apply the EGL-first patch to the (separate) animation-engine clone.
#
# Upstream engine/engine/__main__.py and engine/renderer/__init__.py
# call moderngl.create_standalone_context(require=330) with the
# default (X11) backend, which needs a display. On a headless host
# with a local Mesa build, the EGL (surfaceless) backend works with
# no display at all. This patch tries EGL first and falls back to
# the default backend, so desktop/GPU machines are unaffected.
#
# Idempotent: safe to re-run. Re-apply after `git pull` in
# animation-engine/ (the patch lives in that clone, not in this repo).
set -euo pipefail
engine="$(cd "$(dirname "$0")/../animation-engine" && pwd)"
cd "$engine"

patch_file() {
  local file="$1"
  if grep -q 'backend="egl"' "$file"; then
    echo "OK    already patched: $file"
    return 0
  fi
  python3 - "$file" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
if "engine/__main__.py" in p.name or "__main__" in p.name:
    old = "        ctx = moderngl.create_standalone_context(require=330)"
    new = ('        try:  # headless: prefer EGL (surfaceless Mesa/llvmpipe/softpipe)\n'
           '            ctx = moderngl.create_standalone_context(backend="egl", require=330)\n'
           '        except Exception:\n'
           '            ctx = moderngl.create_standalone_context(require=330)')
else:
    old = "        ctx = self.ctx = gl.create_standalone_context(require=330)"
    new = ('        try:  # headless: prefer EGL (surfaceless Mesa/llvmpipe/softpipe)\n'
           '            ctx = self.ctx = gl.create_standalone_context(backend="egl", require=330)\n'
           '        except Exception:\n'
           '            ctx = self.ctx = gl.create_standalone_context(require=330)')
assert old in s, f"pattern not found in {p}"
p.write_text(s.replace(old, new))
print(f"patched: {p}")
PY
}

patch_file engine/__main__.py
patch_file engine/renderer/__init__.py
echo "Next: source tools/mesa-env.sh (if using the local Mesa), then python -m engine doctor"
