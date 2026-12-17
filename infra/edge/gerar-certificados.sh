#!/usr/bin/env bash
# Uso: gerar-certificados.sh [dominio-extra] [--renovar]
# Renovar substitui somente o par do servidor, mantendo a CA usada pelo conector.
set -euo pipefail
umask 077
dir="$(cd "$(dirname "$0")" && pwd)/certs"
extra="${1:-}"
if (( $# > 2 )) || [[ -n "${2:-}" && "$2" != --renovar ]]; then
  echo 'Uso: gerar-certificados.sh [dominio] [--renovar]' >&2; exit 1
fi
if [[ -n "$extra" ]]; then
  rotulo='[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'
  [[ ${#extra} -le 253 && "$extra" =~ ^($rotulo\.)+[a-zA-Z]{2,63}$ ]] || {
    echo 'Informe apenas o domínio completo, sem https, porta ou caminho.' >&2; exit 1
  }
fi
mkdir -p "$dir"; chmod 700 "$dir"; cd "$dir"
if [[ -f servidor.crt && "${2:-}" != --renovar ]]; then
  echo 'Certificado preservado. Para reemitir, use dominio --renovar.'
  [[ -z "$extra" ]] || openssl verify -CAfile ca.crt -verify_hostname "$extra" servidor.crt
  exit
fi
if [[ ! -f ca.key && ! -f ca.crt && ! -f servidor.crt ]]; then
  openssl ecparam -name prime256v1 -genkey -noout -out ca.key
  openssl req -x509 -new -key ca.key -sha256 -days 1825 -subj "/O=Arara estudio/CN=Arara CA local" -out ca.crt
fi
[[ -s ca.key && -s ca.crt ]] || { echo 'CA incompleta. Restaure o par local antes de renovar.' >&2; exit 1; }
tmp=$(mktemp -d ./emissao.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
san="DNS:localhost,IP:127.0.0.1"; [[ -z "$extra" ]] || san="$san,DNS:$extra"
openssl ecparam -name prime256v1 -genkey -noout -out "$tmp/servidor.key"
openssl req -new -key "$tmp/servidor.key" -subj "/O=Arara estudio/CN=localhost" -out "$tmp/servidor.csr"
printf 'subjectAltName=%s\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n' "$san" > "$tmp/ext.cnf"
openssl x509 -req -in "$tmp/servidor.csr" -CA ca.crt -CAkey ca.key -set_serial "0x$(openssl rand -hex 16)" -days 397 -sha256 -extfile "$tmp/ext.cnf" -out "$tmp/servidor.crt"
openssl verify -CAfile ca.crt -purpose sslserver -verify_ip 127.0.0.1 "$tmp/servidor.crt"
[[ -z "$extra" ]] || openssl verify -CAfile ca.crt -verify_hostname "$extra" "$tmp/servidor.crt"
# O nginx sem privilégios lê a chave pela montagem. A pasta local é 700.
chmod 644 "$tmp/servidor.key" "$tmp/servidor.crt" ca.crt
mv "$tmp/servidor.key" "$tmp/servidor.crt" .
echo "Certificados em $dir. Recrie a borda para atualizar as montagens."
