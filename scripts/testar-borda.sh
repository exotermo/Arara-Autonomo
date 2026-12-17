#!/usr/bin/env bash
# Confere a borda HTTPS (marco 082) sem credenciais: cabeçalhos, rotas fechadas, limite de tentativas e TLS.
# Uso: scripts/testar-borda.sh [https://127.0.0.1:8443]
set -uo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"; base="${1:-https://127.0.0.1:8443}"
c=(curl -sS --max-time 15 --cacert "$raiz/infra/edge/certs/ca.crt"); falhas=0
ok() { echo "ok   $1"; }; erro() { echo "FALHA $1"; falhas=$((falhas+1)); }
codigo() { "${c[@]}" -o /dev/null -w '%{http_code}' "$@"; }
cab="$("${c[@]}" -sI "$base/")"
[[ "$(codigo "$base/")" == 200 ]] && ok "painel responde 200" || erro "painel não responde"
if [[ "$base" == https://127.0.0.1:* || "$base" == https://localhost:* ]]; then
  if grep -qi '^strict-transport-security:' <<<"$cab"; then erro "HSTS no loopback"; else ok "loopback sem HSTS"; fi
else
  grep -qi '^strict-transport-security:' <<<"$cab" && ok "HSTS público" || erro "falta HSTS público"
fi
for h in x-content-type-options content-security-policy referrer-policy x-frame-options; do
  grep -qi "^$h:" <<<"$cab" && ok "cabeçalho $h" || erro "falta cabeçalho $h"; done
grep -qiE '^server: nginx/[0-9]' <<<"$cab" && erro "Server revela a versão" || ok "Server sem versão"
for rota in /api/v1/admin/invites /api/v1/production-packages/x /api/v1/radar/niches /api/v1/pombo/webhook /api/v1/projects/00000000-0000-0000-0000-000000000000; do
  [[ "$(codigo "$base$rota")" == 404 ]] && ok "fechada: $rota" || erro "aberta: $rota ($(codigo "$base$rota"))"; done
[[ "$(codigo "$base/api/v1/me")" == 401 ]] && ok "/api/v1/me sem sessão = 401" || erro "/api/v1/me sem sessão"
[[ "$(codigo "$base/api/v1/dashboard/projects")" == 401 ]] && ok "dashboard sem sessão = 401" || erro "dashboard sem sessão"
[[ "$(codigo "$base/api/v1/open/me")" == 401 ]] && ok "API aberta sem chave = 401" || erro "API aberta sem chave"
[[ "$(codigo "$base/api/v1/public/planos")" == 200 ]] && ok "planos públicos" || erro "planos públicos"
[[ "$(codigo "$base/api/v1/public/outra")" == 404 ]] && ok "fechada: /api/v1/public/outra" || erro "public/outra aberta"
for rota in /.env /.git/config /assets/x.js.map /index.js.map; do
  [[ "$(codigo "$base$rota")" == 404 ]] && ok "404: $rota" || erro "$rota deveria ser 404"; done
js="$("${c[@]}" "$base/" | grep -o '/assets/[^"]*\.js' | head -1)"
[[ -n "$js" && "$(codigo "$base$js")" == 200 ]] && ok "bundle $js" || erro "bundle não encontrado"
[[ -n "$js" ]] && "${c[@]}" "$base$js" | grep -q 'sourceMappingURL' && erro "bundle aponta para sourcemap" || ok "bundle sem sourcemap"
limitou=0; for i in $(seq 1 60); do [[ "$(codigo -X POST -H 'Content-Type: application/json' -H 'X-Arara: 1' -d '{}' "$base/api/v1/auth/login")" == 429 ]] && limitou=1; done
[[ $limitou == 1 ]] && ok "login limitado (429)" || erro "login sem limite"
openssl s_client -connect "${base#https://}" -tls1_1 </dev/null 2>&1 | grep -q 'Cipher is\|BEGIN CERT' && erro "TLS 1.1 aceito" || ok "TLS 1.1 recusado"
echo; [[ $falhas == 0 ]] && echo "Borda OK" || { echo "$falhas falha(s)"; exit 1; }
