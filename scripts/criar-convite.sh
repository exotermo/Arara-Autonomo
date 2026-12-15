#!/usr/bin/env bash
# Cria um convite de uso único (48 h) para uma conta do Arara estúdio.
# Uso: scripts/criar-convite.sh email@exemplo.com [ADMIN|USER] [VIDEO3D,LINK,RADAR]   (o primeiro deve ser ADMIN; frentes padrão: VIDEO3D)
# Lê ARARA_API_TOKEN do .env sem imprimi-lo; imprime só o caminho do convite.
set -euo pipefail
email="${1:?Informe o e-mail}"; role="${2:-USER}"; frentes="${3:-VIDEO3D}"
raiz="$(cd "$(dirname "$0")/.." && pwd)"
token="$(grep -E '^ARARA_API_TOKEN=' "$raiz/.env" | head -1 | cut -d= -f2-)"
api="${ARARA_API_URL:-http://127.0.0.1:8085}"
resp="$(curl -sS --fail-with-body -X POST "$api/api/v1/admin/invites" \
  -H "Authorization: Bearer $token" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$email\",\"role\":\"$role\",\"frentes\":[\"${frentes//,/\",\"}\"]}")"
caminho="$(printf '%s' "$resp" | python3 -c 'import json,sys; print(json.load(sys.stdin)["caminho"])')"
echo "Convite criado para $email ($role). Abra no painel (vale 48 h, uso único):"
echo "  http://127.0.0.1:5173/$caminho"
