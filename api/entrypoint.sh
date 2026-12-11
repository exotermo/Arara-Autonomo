#!/bin/sh
set -eu
if [ -n "${ARARA_WAIT_FOR_DB_HOST:-}" ]; then
  db_port="${ARARA_WAIT_FOR_DB_PORT:-5432}"
  until nc -z -w 2 "$ARARA_WAIT_FOR_DB_HOST" "$db_port" >/dev/null 2>&1; do
    echo 'Aguardando conexão com o PostgreSQL...'
    sleep 2
  done
fi
exec java -jar /app/app.jar
