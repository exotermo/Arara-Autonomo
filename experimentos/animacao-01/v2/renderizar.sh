#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p saida/frames saida/voz
if [[ "${SKIP_RENDER:-0}" != 1 ]]; then
  blender -b --factory-startup --python cena.py -- --out saida/frames --res 720 --blend saida/cena-v2.blend
fi
espeak-ng -v pt-br -s 195 -p 58 -w saida/voz/01.wav 'Tudo tranquilo... até que...' 
espeak-ng -v pt-br -s 205 -p 62 -w saida/voz/02.wav 'O copo decidiu passear!' 
espeak-ng -v pt-br -s 215 -p 67 -w saida/voz/03.wav 'Calma! Ninguém entra em pânico!' 
espeak-ng -v pt-br -s 200 -p 60 -w saida/voz/04.wav 'O pano salva a mesa!' 
espeak-ng -v pt-br -s 210 -p 53 -w saida/voz/05.wav 'O chão... é outra história.' 
if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264; then
  ENC=(-c:v libx264 -preset medium -crf 19)
else
  ENC=(-c:v libopenh264 -b:v 4M)
fi
ffmpeg -hide_banner -loglevel error -y -framerate 24 -i saida/frames/%04d.png \
 -i saida/voz/01.wav -i saida/voz/02.wav -i saida/voz/03.wav -i saida/voz/04.wav -i saida/voz/05.wav \
 -filter_complex "[1:a]adelay=100|100[a1];[2:a]adelay=1750|1750[a2];[3:a]atempo=1.35,adelay=3350|3350[a3];[4:a]adelay=5000|5000[a4];[5:a]atempo=1.7,adelay=7000|7000[a5];[a1][a2][a3][a4][a5]amix=inputs=5:duration=longest:normalize=0,alimiter=limit=0.9[a];[0:v]subtitles=legendas.srt:force_style='FontName=DejaVu Sans,FontSize=20,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=170'[v]" \
 -map '[v]' -map '[a]' "${ENC[@]}" -pix_fmt yuv420p -c:a aac -b:a 160k -t 8 -movflags +faststart saida/teste01-v2.mp4
ffprobe -v error -show_entries stream=codec_name,width,height -show_entries format=duration -of default=nw=1 saida/teste01-v2.mp4
