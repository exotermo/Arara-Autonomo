#!/usr/bin/env bash
# Instala o FilmCraft (editor + CLI headless) só para o usuário, sem sudo e sem tocar no sistema.
# Destino: ~/.local/opt/craft/filmcraft-<versão>/  (removível com desinstalar.sh)
# Não roda o install.sh do pacote (que criaria atalhos em ~/.local/share); a esteira chama o CLI pelo caminho.
set -euo pipefail
VERSAO="${1:-0.21.1}"
BASE="https://github.com/storytold/filmcraft/releases/download/v${VERSAO}"
ARQ="filmcraft-${VERSAO}-linux-x86_64.tar.gz"
DEST="${HOME}/.local/opt/craft/filmcraft-${VERSAO}"
mkdir -p "${DEST}/download" "${DEST}/app"
cd "${DEST}/download"
[[ -f "${ARQ}" ]] || curl -fL --retry 3 -o "${ARQ}" "${BASE}/${ARQ}"
curl -fsSL -o SHA256SUMS.txt "${BASE}/SHA256SUMS.txt"
grep " ${ARQ}\$" SHA256SUMS.txt | sha256sum -c -        # falha se o arquivo não bater com o publicado
tar -xzf "${ARQ}" -C "${DEST}/app"
CLI="${DEST}/app/filmcraft-${VERSAO}-linux-x86_64/bin/filmcraft-cli"
"${CLI}" --version
echo "FILMCRAFT_CLI=${CLI}"
