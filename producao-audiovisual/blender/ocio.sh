#!/usr/bin/env bash
# Prepara uma cópia local do OCIO do Blender marcada como 2.4 e imprime o caminho do config.
#
# Motivo (verificado na v3): o Blender 5.2 do Fedora traz config.ocio "ocio_profile_version: 2.5",
# mas a OpenColorIO 2.4 do sistema não lê esse perfil; o Blender cai para um modo sem AgX e a
# imagem sai lavada. A cópia evita alterar arquivos do sistema.
#
# Uso:  export BLENDER_OCIO="$(producao-audiovisual/blender/ocio.sh <pasta_cache>)"
set -euo pipefail
DEST="${1:-${XDG_CACHE_HOME:-$HOME/.cache}/arara-audiovisual/ocio}"
if [[ ! -f "$DEST/config.ocio" ]]; then
  ORIG="$(blender -b --factory-startup --python-expr 'import bpy;print("DATA=",bpy.utils.system_resource("DATAFILES"))' 2>/dev/null | sed -n 's/^DATA= //p')/colormanagement"
  [[ -f "$ORIG/config.ocio" ]] || { echo "ocio.sh: config.ocio do Blender não encontrado em $ORIG" >&2; exit 1; }
  rm -rf "$DEST" && mkdir -p "$(dirname "$DEST")" && cp -r "$ORIG" "$DEST"
  sed -i 's/^ocio_profile_version: 2\.5$/ocio_profile_version: 2.4/' "$DEST/config.ocio"
fi
echo "$DEST/config.ocio"
