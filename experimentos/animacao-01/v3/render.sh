#!/usr/bin/env bash
# Teste 01 v3: renderiza imagem (Blender/EEVEE), junta narração e legendas (FFmpeg) e confere o resultado.
#   ./render.sh                 vídeo completo 720x1280
#   ./render.sh --teste         só quadros representativos (rápido) em saida/teste/
#   RES=540 SAMPLES=24 ./render.sh   resolução / amostras menores
set -euo pipefail
cd "$(dirname "$0")"
RAIZ=$(cd ../../.. && pwd)
WAV="$RAIZ/experimentos/vozes-kokoro/saida/santa-frase-sem-risada.wav"
RES="${RES:-720}"; SAMPLES="${SAMPLES:-48}"; ATRASO=0.35
mkdir -p saida

# 1) Cor: o Blender do Fedora traz um config.ocio 2.5 que a OpenColorIO 2.4 do sistema
#    não lê (sem AgX, imagem lavada). Uma cópia local marcada como 2.4 resolve sem
#    tocar em arquivos do sistema.
if [[ -z "${BLENDER_OCIO:-}" ]]; then
  ORIG="$(blender -b --factory-startup --python-expr 'import bpy;print("DATA=",bpy.utils.system_resource("DATAFILES"))' 2>/dev/null | sed -n 's/^DATA= //p')/colormanagement"
  rm -rf saida/ocio && cp -r "$ORIG" saida/ocio
  sed -i 's/^ocio_profile_version: 2\.5$/ocio_profile_version: 2.4/' saida/ocio/config.ocio
  export BLENDER_OCIO="$PWD/saida/ocio/config.ocio"
fi

# 2) Tempos das palavras (só refaz se faltar; exige o ambiente .venv-kokoro do projeto)
[[ -f palavras.json ]] || "$RAIZ/.venv-kokoro/bin/python" -I alinhar_narracao.py

if [[ "${1:-}" == "--teste" ]]; then
  rm -rf saida/teste
  blender -b --factory-startup --python cena.py -- --out saida/teste --res "$RES" --samples "$SAMPLES" \
    --frames 12,60,70,80,110,135,152,178,200,215,240,258 2>&1 | grep -E "Error|Traceback|AVISO|TOTAL" || true
  exit 0
fi

# 3) Quadros + .blend
TOTAL=$(blender -b --factory-startup --python cena.py -- --no-render 2>/dev/null | sed -n 's/^TOTAL_QUADROS=//p')
DUR=$(python3 -c "print(f'{$TOTAL/24:.4f}')")
rm -rf saida/frames
blender -b --factory-startup --python cena.py -- --out saida/frames --res "$RES" --samples "$SAMPLES" \
  --blend saida/cena-v3.blend 2>&1 | grep -E "Error|Traceback|AVISO|Saved:.*(0001|0100|0200)\.png|Info: Saved" || true
N=$(ls saida/frames/*.png | wc -l)
[[ "$N" == "$TOTAL" ]] || { echo "ERRO: $N quadros, esperado $TOTAL"; exit 1; }

# 4) Legendas palavra a palavra
python3 legendas.py --atraso "$ATRASO" --fim "$DUR" --largura "$RES"

# 5) MP4: vídeo H.264 + narração AAC (atrasada 0,35 s, +8 dB com limitador) + legendas queimadas
if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264; then
  ENC=(-c:v libx264 -preset slow -crf 18 -profile:v high)
else
  ENC=(-c:v libopenh264 -b:v 6M -maxrate 8M -profile:v high)
fi
ffmpeg -hide_banner -loglevel error -y -framerate 24 -i saida/frames/%04d.png -i "$WAV" \
  -filter_complex "[0:v]ass=saida/legendas.ass[v];[1:a]aresample=48000,adelay=350:all=1,volume=8dB,alimiter=limit=0.84:level=false,apad[a]" \
  -map '[v]' -map '[a]' "${ENC[@]}" -pix_fmt yuv420p -r 24 -c:a aac -b:a 192k -ac 2 -t "$DUR" \
  -movflags +faststart saida/teste01-v3.mp4

# 6) Conferência
bash verificar.sh saida/teste01-v3.mp4
