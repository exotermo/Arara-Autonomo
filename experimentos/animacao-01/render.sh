#!/usr/bin/env bash
# Renderiza o Teste 01 e gera o MP4 H.264 vertical. Uso: ./render.sh [largura]
# Requer apenas Blender (testado no 5.2.4) e FFmpeg com encoder H.264
# (libx264 se existir; senão libopenh264, que é o que o FFmpeg do Fedora oferece).
set -euo pipefail
cd "$(dirname "$0")"
RES="${1:-540}"
OUT=saida
rm -rf "$OUT/frames"; mkdir -p "$OUT"

blender -b --factory-startup --python cena.py -- \
  --out "$OUT/frames" --res "$RES" --blend "$OUT/cena.blend"

if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264; then
  ENC=(-c:v libx264 -preset medium -crf 20 -profile:v high)
else
  ENC=(-c:v libopenh264 -b:v 2500k -profile:v high)
fi
ffmpeg -hide_banner -loglevel error -y -framerate 24 -i "$OUT/frames/%04d.png" \
  "${ENC[@]}" -pix_fmt yuv420p -movflags +faststart "$OUT/teste01-copo-mesa.mp4"

# Verificações: codec, resolução, fps, quadros, duração; e prancha de contato
ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=codec_name,profile,width,height,r_frame_rate,pix_fmt,nb_read_frames:format=duration \
  -of default=nw=1 "$OUT/teste01-copo-mesa.mp4"
ffmpeg -hide_banner -loglevel error -y -i "$OUT/teste01-copo-mesa.mp4" \
  -vf "select='not(mod(n\,24))',scale=180:-1,tile=8x1" -frames:v 1 "$OUT/prancha.png"
echo "OK: $OUT/teste01-copo-mesa.mp4"
