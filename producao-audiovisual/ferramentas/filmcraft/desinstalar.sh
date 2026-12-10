#!/usr/bin/env bash
# Remove o FilmCraft instalado por instalar.sh. Não precisa de sudo.
set -euo pipefail
VERSAO="${1:-0.21.1}"
DEST="${HOME}/.local/opt/craft/filmcraft-${VERSAO}"
[[ -d "${DEST}" ]] || { echo "nada a remover em ${DEST}"; exit 0; }
rm -rf -- "${DEST}"
rmdir --ignore-fail-on-non-empty "${HOME}/.local/opt/craft" 2>/dev/null || true
# Preferências do app (só existem se a interface gráfica tiver sido aberta):
for d in "${HOME}/.local/share/filmcraft" "${HOME}/.config/filmcraft"; do
  [[ -e "$d" ]] && echo "aviso: $d ainda existe (dados do app); apague manualmente se quiser"
done
echo "removido: ${DEST}"
