#!/usr/bin/env bash
# Installs doorlessai/explainer-video (pinned) into .cache/. Safe to re-run.
# Needs: git, node, npm, python3. Uses system ffmpeg/ffprobe/Chrome if present.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CACHE="$ROOT/.cache"
ENGINE="$CACHE/explainer-video"
COMMIT=54a75ec737d3f184998b5efeff1e823d6253c048
mkdir -p "$CACHE/bin"

# 1. Engine at the reviewed commit
if [ ! -d "$ENGINE/.git" ]; then
  git init -q "$ENGINE"
  git -C "$ENGINE" remote add origin https://github.com/doorlessai/explainer-video.git
fi
if [ "$(git -C "$ENGINE" rev-parse -q --verify HEAD || true)" != "$COMMIT" ]; then
  git -C "$ENGINE" fetch -q --depth 1 origin "$COMMIT"
  git -C "$ENGINE" checkout -q --detach "$COMMIT"
fi
[ -d "$ENGINE/node_modules/three" ] || npm --prefix "$ENGINE" ci --no-audit --no-fund

# 2. Python packages
[ -x "$CACHE/venv/bin/python" ] || python3 -m venv "$CACHE/venv"
"$CACHE/venv/bin/pip" install -q numpy scipy pillow edge-tts imageio-ffmpeg

# 3. FFmpeg, FFprobe
command -v ffmpeg >/dev/null || ln -sf "$("$CACHE/venv/bin/python" -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" "$CACHE/bin/ffmpeg"
if ! command -v ffprobe >/dev/null && [ ! -x "$CACHE/bin/ffprobe" ]; then
  npm --prefix "$CACHE/tools" install --no-audit --no-fund @ffprobe-installer/ffprobe@2
  ln -sf "$(node -p "require('$CACHE/tools/node_modules/@ffprobe-installer/ffprobe').path")" "$CACHE/bin/ffprobe"
fi

# 4. Headless Chromium (only when the machine has none; Linux x64)
CHROME=""
for c in google-chrome google-chrome-stable chromium chromium-browser; do
  command -v "$c" >/dev/null && CHROME="$(command -v "$c")" && break
done
if [ -z "$CHROME" ] && [ "$(uname -sm)" = "Linux x86_64" ]; then
  PKG="$CACHE/tools/node_modules/@sparticuz/chromium"
  [ -d "$PKG" ] || npm --prefix "$CACHE/tools" install --no-audit --no-fund @sparticuz/chromium@158
  if [ ! -x /tmp/chromium ]; then
    (cd "$CACHE/tools" && node --input-type=module -e "import c from '@sparticuz/chromium'; await c.executablePath()")
  fi
  if [ ! -d "$CACHE/chrome-libs/lib" ]; then
    mkdir -p "$CACHE/chrome-libs"
    node -e 'const z=require("zlib"),fs=require("fs");process.stdout.write(z.brotliDecompressSync(fs.readFileSync(process.argv[1])))' \
      "$PKG/bin/al2023.tar.br" | tar -x -C "$CACHE/chrome-libs"
  fi
  CHROME="$CACHE/bin/chrome"
  cat > "$CHROME" <<WRAP
#!/usr/bin/env bash
export LD_LIBRARY_PATH="$CACHE/chrome-libs/lib:\${LD_LIBRARY_PATH:-}"
export FONTCONFIG_PATH=/tmp/fonts
exec /tmp/chromium "\$@"
WRAP
  chmod +x "$CHROME"
fi

cat > "$CACHE/explainer.env" <<ENV
export EXPLAINER_ROOT="$ENGINE"
export EXPLAINER_PYTHON="$CACHE/venv/bin/python"
export PATH="$CACHE/bin:\$PATH"
${CHROME:+export CHROME_PATH=\"$CHROME\"}
ENV
echo "Ready. Run: source .cache/explainer.env"
