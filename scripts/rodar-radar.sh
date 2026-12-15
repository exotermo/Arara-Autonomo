#!/usr/bin/env bash
# Varredura completa do Radar, rodada à mão (sem serviço): nichos, Amazon BR (todos os departamentos, listas e subcategorias),
# sondas das fontes que bloqueiam, YouTube se houver chave, e sugestão de nichos.
#   scripts/rodar-radar.sh            # sem Lumi (rápido)
#   scripts/rodar-radar.sh --lumi     # com Lumi local (precisa do servidor do Lumi e de LUMI_API_TOKEN)
# Não imprime segredos. Se a Amazon pedir verificação, a coleta para sozinha (BLOQUEADO); nada é contornado.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
PY="worker-pesquisa/.venv/bin/python"; export PYTHONPATH=worker-pesquisa
LUMI=""; [ "${1:-}" = "--lumi" ] && LUMI="--lumi"
$PY -m arara_pesquisa.radar semear
$PY -m arara_pesquisa.radar rodar --fonte amazon_br --profundo $LUMI
for f in shopee_br mercado_livre_br google_trends; do $PY -m arara_pesquisa.radar rodar --fonte "$f" || true; done
[ -n "${YOUTUBE_API_KEY:-}" ] && $PY -m arara_pesquisa.radar rodar --fonte youtube || echo "YouTube: sem YOUTUBE_API_KEY no .env, pulado"
$PY -m arara_pesquisa.radar sugerir
