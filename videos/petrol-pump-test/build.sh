#!/usr/bin/env bash
# Rebuilds the 11 s petrol-pump camera test.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"
[ -f "$ROOT/.cache/explainer.env" ] && [ -x /tmp/chromium ] || bash "$ROOT/scripts/setup-explainer.sh" >/dev/null
source "$ROOT/.cache/explainer.env"
PROJ="$EXPLAINER_ROOT/projects/petrol-pump-test"; W="$ROOT/.cache/petrol-pump-test"; mkdir -p "$PROJ" "$W" "$ROOT/renders"
cp "$HERE/index.html" "$PROJ/"
inputs=(); filter=""; i=0
for at in 100 3050 5500 7850; do
  inputs+=(-i "$HERE/voice/$((i+1)).wav"); filter+="[$i]aresample=48000,adelay=${at}:all=1[a$i];"; i=$((i+1))
done
ffmpeg -v error -y "${inputs[@]}" -filter_complex "${filter}[a0][a1][a2][a3]amix=inputs=4:normalize=0,apad=whole_dur=11" "$W/voice.wav"
echo '[{"t":0.05,"sfx":"riser"},{"t":0.45,"sfx":"stamp"},{"t":0.47,"sfx":"sub_drop"},{"t":2.9,"sfx":"whoosh"},{"t":5.3,"sfx":"whoosh"},{"t":6.2,"sfx":"click"},{"t":7.75,"sfx":"whoosh"},{"t":8.45,"sfx":"radar_ping"},{"t":9.05,"sfx":"whoosh"},{"t":10.15,"sfx":"chime"}]' > "$W/events.json"
"$EXPLAINER_PYTHON" "$EXPLAINER_ROOT/core/audio/mix_master.py" --duration 11 --bgm docu_drone --bgm-gain 0.2 \
  --events-json "$W/events.json" --voice "$W/voice.wav" --out "$W/mix.wav" >/dev/null
cd "$EXPLAINER_ROOT"
node core/render/render-video.mjs "$PROJ/index.html" --aspect 9:16 --fps 30 --audio "$W/mix.wav" --out "$ROOT/renders/monarch-petrol-pump-test.mp4"
