#!/usr/bin/env bash
# Confere o MP4 final: streams, duração, quadros, áudio e extrai quadros com legenda.
set -euo pipefail
cd "$(dirname "$0")"
V="${1:-saida/teste01-v3.mp4}"
echo "== streams"
ffprobe -v error -show_entries stream=index,codec_type,codec_name,profile,width,height,pix_fmt,r_frame_rate,sample_rate,channels,duration \
  -show_entries format=duration,size,bit_rate -of default=nw=1 "$V"
echo "== quadros de vídeo"
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames -of default=nw=1:nk=1 "$V"
echo "== áudio: início da fala e loudness"
ffmpeg -hide_banner -i "$V" -map 0:a -af silencedetect=noise=-40dB:d=0.1 -f null - 2>&1 | grep -E "silence_(start|end)" | head -3
ffmpeg -hide_banner -i "$V" -map 0:a -af ebur128=framelog=quiet -f null - 2>&1 | grep -E "^\s+(I|Peak):" | head -2
ffmpeg -hide_banner -i "$V" -map 0:a -af astats=metadata=0 -f null - 2>&1 | grep -m1 "Peak level dB"
echo "== quadros representativos (com legendas): saida/conferencia.png"
ffmpeg -hide_banner -loglevel error -y -i "$V" \
  -vf "select='eq(n\,12)+eq(n\,50)+eq(n\,70)+eq(n\,82)+eq(n\,112)+eq(n\,135)+eq(n\,152)+eq(n\,178)+eq(n\,198)+eq(n\,215)+eq(n\,236)+eq(n\,255)',scale=240:-1,tile=6x2" \
  -fps_mode passthrough -frames:v 1 saida/conferencia.png
echo OK
