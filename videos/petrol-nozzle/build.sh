#!/usr/bin/env bash
# Rebuilds the petrol-nozzle Short. Usage: videos/petrol-nozzle/build.sh [stills t1 t2 ...]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"
[ -f "$ROOT/.cache/explainer.env" ] && [ -x /tmp/chromium ] || bash "$ROOT/scripts/setup-explainer.sh" >/dev/null
source "$ROOT/.cache/explainer.env"
PROJ="$EXPLAINER_ROOT/projects/petrol-nozzle"; mkdir -p "$PROJ" "$ROOT/renders"; cp "$HERE/index.html" "$PROJ/"
W="$ROOT/.cache/petrol-nozzle"; mkdir -p "$W"
# voice: six clips placed at their scene start times (seconds)
inputs=(); filter=""; i=0
for at in 150 6550 14850 24550 32210 41630; do
  inputs+=(-i "$HERE/voice/$((i+1)).wav"); filter+="[$i]aresample=48000,adelay=${at}:all=1[a$i];"; i=$((i+1))
done
ffmpeg -v error -y "${inputs[@]}" -filter_complex "${filter}[a0][a1][a2][a3][a4][a5]amix=inputs=6:normalize=0,apad=whole_dur=51.2" "$W/voice.wav"
node -e '
const s=require("fs").readFileSync(process.argv[1],"utf8");
const SNAP=Number(s.match(/const SNAP = ([\d.]+)/)[1]);
const a=eval(s.match(/const events = (\[[\s\S]*?\])\.map/)[1]);
console.log(JSON.stringify(a.map(([t,sfx])=>({t,sfx}))))' "$HERE/index.html" > "$W/events.json"
"$EXPLAINER_PYTHON" "$EXPLAINER_ROOT/core/audio/mix_master.py" --duration 51.2 --bgm docu_drone --bgm-gain 0.2 \
  --events-json "$W/events.json" --voice "$W/voice.wav" --out "$W/mix.wav" >/dev/null
cd "$EXPLAINER_ROOT"
node core/render/render-video.mjs "$PROJ/index.html" --aspect 9:16 --fps 30 --audio "$W/mix.wav" --out "$ROOT/renders/monarch-petrol-nozzle.mp4"
