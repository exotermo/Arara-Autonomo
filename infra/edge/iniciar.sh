#!/bin/sh
set -eu
for porta in "$ARARA_EDGE_HTTPS_PORT" "$ARARA_API_HOST_PORT"; do
  case "$porta" in ''|*[!0-9]*) echo 'Porta inválida' >&2; exit 1;; esac
  [ "$porta" -gt 0 ] && [ "$porta" -le 65535 ] || exit 1
done
case "$ARARA_EDGE_LOG_IP" in 0|1) ;; *) exit 1;; esac

# O valor vazio nunca casa com $host. Não interpolar texto livre na configuração.
PUBLIC_HOST=
case "$ARARA_PUBLIC_URL" in
  ''|'https://<DOMINIO_DO_PAINEL>') ;;
  https://*)
    PUBLIC_HOST=${ARARA_PUBLIC_URL#https://}
    PUBLIC_HOST=${PUBLIC_HOST%/}
    case "$PUBLIC_HOST" in
      ''|*[!a-zA-Z0-9.-]*|localhost|127.*|*[!a-zA-Z]) echo 'Domínio público inválido' >&2; exit 1;;
    esac ;;
  *) echo 'ARARA_PUBLIC_URL precisa usar HTTPS' >&2; exit 1;;
esac
export PUBLIC_HOST
envsubst '${ARARA_EDGE_HTTPS_PORT} ${ARARA_API_HOST_PORT} ${ARARA_EDGE_LOG_IP} ${PUBLIC_HOST}' \
  < /etc/nginx/nginx.conf.template > /tmp/nginx.conf
exec nginx -c /tmp/nginx.conf -g 'daemon off;'
