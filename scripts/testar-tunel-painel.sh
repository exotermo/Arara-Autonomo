#!/usr/bin/env bash
# Exercita só a borda local. Não usa cookies da máquina, senhas ou pagamentos.
set -euo pipefail
cd "$(dirname "$0")/.."
base="https://127.0.0.1:${ARARA_EDGE_HTTPS_PORT:-8443}"
dominio="${1:-}"
c=(curl -q -fsS --noproxy '*' --max-time 8 --cacert infra/edge/certs/ca.crt -H 'X-Forwarded-Proto: https')
ip1='CF-Connecting-IP: 192.0.2.11'
ip2='CF-Connecting-IP: 192.0.2.12'
status() {
  "${c[@]}" --no-fail -o /dev/null -w '%{http_code}' "$@"
}
exigir() {
  if [[ "$1" != "$2" ]]; then echo "FALHA $3 ($1, esperado $2)" >&2; exit 1; fi
  echo "ok $3 ($1)"
}
cab=$("${c[@]}" -I "$base/")
if grep -qi '^strict-transport-security:' <<<"$cab"; then echo "HSTS local inesperado"; exit 1; fi
grep -qi '^content-security-policy:' <<<"$cab"
echo 'ok CSP e loopback sem HSTS'
host=()
if [[ -n "$dominio" ]]; then
  host=(-H "Host: $dominio" -H "Origin: https://$dominio")
  "${c[@]}" -I "${host[@]}" "$base/" | grep -i '^strict-transport-security:'
fi
for rota in admin/invites production-packages/x pombo/webhook radar/niches; do
  exigir "$(status -X POST -H "$ip1" "$base/api/v1/$rota")" 404 "$rota"
done
exigir "$(status -H "$ip1" -H 'Content-Type: application/json' -d '{}' "$base/api/v1/public/mercadopago/webhook")" 200 'webhook vazio'
# Cookie expirado, mesmo construtor e mesma detecção de HTTPS do login.
cab=$("${c[@]}" -H "$ip1" "${host[@]}" -H 'X-Arara: 1' -X POST -D - -o /dev/null "$base/api/v1/auth/logout")
grep -Ei '^set-cookie:.*; Secure(;|[[:space:]])' <<<"$cab" | sed -E 's/=[^;]*;/=<oculto>;/'
exigir "$(status --interface 127.0.0.2 -H 'CF-Connecting-IP: 192.0.2.99' "$base/")" 200 'origem alternativa (conferir IP no log)'
# GET em planos usa a zona auth compartilhada com login e pedidos.
for i in {1..20}; do
  code=$(status -H "$ip1" "$base/api/v1/public/planos")
  [[ $code == 429 ]] && break
  [[ $code == 200 ]] || exit 1
done
exigir "$code" 429 'limite de 192.0.2.11'
exigir "$(status -H "$ip2" "$base/api/v1/public/planos")" 200 'outro visitante 192.0.2.12'
