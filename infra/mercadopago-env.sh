#!/usr/bin/env bash
# Grava as credenciais do Mercado Pago no .env da raiz sem mostrar os valores na tela nem no histórico do shell.
# Uso (num terminal seu, NÃO pelo chat):  infra/mercadopago-env.sh
# Antes de gravar faz cópia em .env.antes-mp (permissão 600). Campo deixado em branco mantém o valor atual.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Não achei o .env na raiz do projeto." >&2; exit 1; }

perguntar() {   # $1 = chave, $2 = texto, $3 = secreto (1) ou não (0)
  local v
  if [ "$3" = 1 ]; then read -r -s -p "$2: " v; echo >&2; else read -r -p "$2: " v; fi
  v="${v//[$'\r\n']/}"
  printf '%s' "$v"
}

TOKEN=$(perguntar ARARA_MP_ACCESS_TOKEN "Access Token (teste ou produção; não aparece na tela)" 1)
SEGREDO=$(perguntar ARARA_MP_WEBHOOK_SECRET "Assinatura secreta do webhook (não aparece; Enter para pular)" 1)
URL=$(perguntar ARARA_PUBLIC_URL "Endereço público [https://arara.xandehome.api.br]" 0)
URL="${URL:-https://arara.xandehome.api.br}"

case "$TOKEN" in
  "") ;;
  TEST-*|APP_USR-*) ;;
  *) echo "Aviso: o token não começa com TEST- nem APP_USR-; confira se copiou o Access Token (não a Public Key)." >&2 ;;
esac

install -m 600 .env .env.antes-mp
gravar() {   # troca a linha da chave (ou acrescenta) sem passar o valor por sed
  local chave="$1" valor="$2"
  [ -n "$valor" ] || return 0
  grep -v "^${chave}=" .env > .env.novo || true
  printf '%s=%s\n' "$chave" "$valor" >> .env.novo
  chmod 600 .env.novo; mv .env.novo .env
}
gravar ARARA_MP_ACCESS_TOKEN "$TOKEN"
gravar ARARA_MP_WEBHOOK_SECRET "$SEGREDO"
gravar ARARA_PUBLIC_URL "$URL"

tipo="—"; case "$TOKEN" in TEST-*) tipo="teste";; APP_USR-*) tipo="APP_USR (produção ou teste novo)";; esac
echo "Pronto. Token: ${TOKEN:+gravado ($tipo, ${#TOKEN} caracteres)}${TOKEN:-mantido}. Webhook: ${SEGREDO:+gravado}${SEGREDO:-mantido}. URL: $URL"
echo "Cópia do .env anterior em .env.antes-mp. Avise o Claude para reiniciar a API e testar."
