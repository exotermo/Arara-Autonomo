#!/usr/bin/env bash
# Esteira automática do Arara: roteiro -> cena -> render, sem ninguém disparar à mão.
#   scripts/esteira.sh instalar   instala e liga 3 serviços systemd --user (roteiro, cena, audiovisual)
#   scripts/esteira.sh status     mostra o estado
#   scripts/esteira.sh remover    desliga e apaga os 3 serviços (não toca em projetos nem no banco)
# O token da API vem do .env, é gravado em ~/.config/arara/*.env (0600) e nunca é impresso.
# Publicação (kit e publicador) NÃO entra aqui: continua com os destinos desligados e aprovação sua.
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
CFG="$HOME/.config/arara"; UNI="$HOME/.config/systemd/user"
SERVICOS=(arara-roteiro arara-cena arara-audiovisual)
origem() { case "$1" in arara-roteiro) echo "$RAIZ/worker-pesquisa/arara-roteiro.service";; arara-cena) echo "$RAIZ/producao-audiovisual/gateway/arara-cena.service";; arara-audiovisual) echo "$RAIZ/producao-audiovisual/worker/arara-audiovisual.service";; esac; }
envdo() { case "$1" in arara-roteiro) echo roteiro.env;; arara-cena) echo cena.env;; arara-audiovisual) echo audiovisual.env;; esac; }
case "${1:-}" in
  instalar)
    token="$(grep -E '^ARARA_API_TOKEN=' "$RAIZ/.env" | head -1 | cut -d= -f2-)"
    [ -n "$token" ] || { echo "ARARA_API_TOKEN não está no .env" >&2; exit 1; }
    mkdir -p "$CFG" "$UNI"; chmod 700 "$CFG"
    for s in "${SERVICOS[@]}"; do
      ( umask 077; printf 'ARARA_API_TOKEN=%s\n' "$token" > "$CFG/$(envdo "$s")" )
      cp "$(origem "$s")" "$UNI/$s.service"
    done
    systemctl --user daemon-reload
    for s in "${SERVICOS[@]}"; do systemctl --user enable --now "$s"; done
    echo "Instalado. Para continuar rodando com o computador ligado e você sem sessão aberta: sudo loginctl enable-linger $USER" ;;
  status) for s in "${SERVICOS[@]}"; do printf '%-20s %s\n' "$s" "$(systemctl --user is-active "$s" 2>&1)"; done ;;
  remover)
    for s in "${SERVICOS[@]}"; do systemctl --user disable --now "$s" 2>/dev/null || true; rm -f "$UNI/$s.service" "$CFG/$(envdo "$s")"; done
    systemctl --user daemon-reload; echo "Removido." ;;
  *) echo "uso: $0 instalar|status|remover" >&2; exit 2 ;;
esac
