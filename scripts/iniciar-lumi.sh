#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${LUMI_API_TOKEN:?Defina LUMI_API_TOKEN em ambiente privado}"
if ((${#LUMI_API_TOKEN} < 32)); then printf '%s\n' 'LUMI_API_TOKEN deve ter pelo menos 32 caracteres.' >&2; exit 1; fi
server=modelos/lumi/llama.cpp/build/bin/llama-server
model=modelos/lumi/lumi-4b-Q4_K_M.gguf
[[ -x "$server" && -f "$model" ]] || { printf '%s\n' 'Servidor ou modelo ausente; consulte docs/arquitetura/lumi.md.' >&2; exit 1; }
export LLAMA_API_KEY="$LUMI_API_TOKEN"
exec "$server" -m "$model" --host 127.0.0.1 --port 8088 --alias lumi-4b --threads "${LUMI_THREADS:-6}" --ctx-size "${LUMI_CTX:-2048}" --jinja -ngl 0 --no-ui --no-agent --cors-origins http://127.0.0.1
