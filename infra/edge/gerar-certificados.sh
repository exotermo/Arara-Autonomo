#!/usr/bin/env bash
# Gera a CA local do Arara e o certificado do nginx (marco 082). Não sobrescreve o que já existe.
# Uso: infra/edge/gerar-certificados.sh [dominio-extra]   (SAN sempre inclui localhost e 127.0.0.1)
set -euo pipefail
dir="$(cd "$(dirname "$0")" && pwd)/certs"
extra="${1:-}"
mkdir -p "$dir"; chmod 700 "$dir"; cd "$dir"
if [ ! -f ca.key ]; then
  openssl ecparam -name prime256v1 -genkey -noout -out ca.key
  openssl req -x509 -new -key ca.key -sha256 -days 1825 -subj "/O=Arara estudio/CN=Arara CA local" -out ca.crt
  chmod 600 ca.key
fi
if [ -f servidor.crt ]; then echo "servidor.crt já existe; apague a pasta certs/ para gerar de novo."; exit 0; fi
san="DNS:localhost,IP:127.0.0.1"; [ -n "$extra" ] && san="$san,DNS:$extra"
openssl ecparam -name prime256v1 -genkey -noout -out servidor.key
openssl req -new -key servidor.key -subj "/O=Arara estudio/CN=localhost" -out servidor.csr
printf 'subjectAltName=%s\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n' "$san" > ext.cnf
openssl x509 -req -in servidor.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 397 -sha256 -extfile ext.cnf -out servidor.crt
rm -f servidor.csr ext.cnf ca.srl
chmod 644 servidor.key servidor.crt ca.crt   # o nginx sem privilégio (uid 101) precisa ler; a pasta é 700
echo "Certificados em $dir. Para o navegador confiar: importe ca.crt como autoridade (só nesta máquina)."
