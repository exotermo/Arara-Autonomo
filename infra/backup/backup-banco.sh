#!/usr/bin/env bash
# Backup do banco do Arara (projeto Compose arara-dev): pg_dump em formato custom, um arquivo por dia, guarda 7 dias.
# Uso: infra/backup/backup-banco.sh [pasta]        (padrão: ~/arara-backups/banco)
# Restaurar (num banco vazio):  docker compose -p arara-dev exec -T postgres pg_restore -U arara -d arara --clean --if-exists < arquivo.dump
# Os segredos de integração no banco são cifrados com ARARA_VAULT_KEY: sem uma cópia dessa chave (fora desta máquina) o backup
# restaura tudo menos as integrações conectadas. A chave NÃO vai junto do backup.
set -euo pipefail
cd "$(dirname "$0")/../.."
DESTINO="${1:-$HOME/arara-backups/banco}"
GUARDAR_DIAS="${ARARA_BACKUP_DIAS:-7}"
mkdir -p "$DESTINO"; chmod 700 "$DESTINO"
ARQ="$DESTINO/arara-$(date +%Y-%m-%d_%H%M).dump"
TMP="$ARQ.parcial"
trap 'rm -f "$TMP"' EXIT
docker compose -p arara-dev exec -T postgres pg_dump -U arara -d arara --format=custom --compress=6 > "$TMP"
# confere que o arquivo é um dump legível antes de aceitar (um dump vazio ou cortado não substitui os antigos)
# (grep sem -q: lê a listagem inteira; com pipefail, -q saía cedo e o pg_restore morria por SIGPIPE, falhando à toa)
docker compose -p arara-dev exec -T postgres pg_restore --list < "$TMP" | grep "TABLE DATA public flyway_schema_history" >/dev/null \
  || { echo "backup inválido: $TMP" >&2; exit 1; }
chmod 600 "$TMP"; mv "$TMP" "$ARQ"
find "$DESTINO" -maxdepth 1 -name 'arara-*.dump' -mtime "+$((GUARDAR_DIAS - 1))" -delete
echo "ok $ARQ $(du -h "$ARQ" | cut -f1)"
