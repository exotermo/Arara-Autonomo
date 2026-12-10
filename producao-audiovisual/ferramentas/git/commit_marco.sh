#!/usr/bin/env bash
# Commits assinados por área + tag de marco assinada para a frente audiovisual. NUNCA faz push.
#
#   producao-audiovisual/ferramentas/git/commit_marco.sh 030 rig-acervo-worker "Marco 030: rig, ragdoll, acervo, worker" \
#       [--plano producao-audiovisual/ferramentas/git/plano-marco.txt] [--simular]
#
# O plano tem uma linha por commit:   mensagem do commit :: caminho1 caminho2 ...
# (linhas vazias e começadas por # são ignoradas). Toda mudança da branch precisa cair em alguma
# área do plano; o que sobrar aborta a execução (nada é commitado "por engano").
#
# Recusa:
#   - rodar fora da branch feature/producao-audiovisual;
#   - número de marco já usado (por qualquer tag marco-NNN-*);
#   - mídia, quadros, .blend, modelos, segredos, saida/ e qualquer arquivo > 1 MB;
#   - assinatura não configurada (commit.gpgsign/tag.gpgsign ou user.signingkey ausentes).
set -euo pipefail

BRANCH_OK="feature/producao-audiovisual"
LIMITE_BYTES=$((1024 * 1024))
COAUTOR="Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
PROIBIDOS='\.(mp4|mov|mkv|webm|wav|mp3|flac|aac|png|jpe?g|exr|blend1?|onnx|bin|pt|pth|safetensors|ckpt|fcproj|sqlite[0-9]*)$|(^|/)saida/|(^|/)modelos/|(^|/)\.venv|(^|/)\.env($|\.)|credentials|secret|\.pem$|\.key$'

erro() { echo "ERRO: $*" >&2; exit 1; }

[[ $# -ge 3 ]] || { sed -n '2,15p' "$0"; exit 2; }
NUM="$1"; SLUG="$2"; MSG_MARCO="$3"; shift 3
RAIZ="$(git rev-parse --show-toplevel)"
PLANO="$RAIZ/producao-audiovisual/ferramentas/git/plano-marco.txt"
SIMULAR=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --plano) PLANO="$(realpath "$2")"; shift 2 ;;
    --simular) SIMULAR=1; shift ;;
    *) erro "opção desconhecida: $1" ;;
  esac
done
cd "$RAIZ"

[[ "$NUM" =~ ^[0-9]{3}$ ]] || erro "número do marco deve ter 3 dígitos (ex.: 030)"
[[ "$SLUG" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]] || erro "slug inválido: use minúsculas, números e hífens"
TAG="marco-$NUM-$SLUG"

ramo="$(git symbolic-ref --short HEAD 2>/dev/null || true)"
[[ "$ramo" == "$BRANCH_OK" ]] || erro "branch atual é '$ramo'; este script só roda em $BRANCH_OK"
[[ -f "$PLANO" ]] || erro "plano não encontrado: $PLANO"
if git tag -l "marco-$NUM-*" | grep -q .; then
  erro "marco $NUM já usado: $(git tag -l "marco-$NUM-*" | tr '\n' ' ') (escolha o próximo livre)"
fi
[[ "$(git config --get commit.gpgsign || true)" == "true" || -n "$(git config --get user.signingkey || true)" ]] \
  || erro "assinatura de commit não configurada (user.signingkey / commit.gpgsign)"
[[ -n "$(git config --get user.signingkey || true)" ]] || erro "user.signingkey ausente: a tag não seria assinada"
[[ -z "$(git diff --cached --name-only)" ]] || erro "já há arquivos no índice; esvazie com 'git restore --staged .' e rode de novo"

# todas as mudanças (modificadas + novas não ignoradas)
mapfile -t MUDADOS < <(git -c core.quotePath=false status --porcelain=v1 -uall | sed -E 's/^.. //; s/^"(.*)"$/\1/; s/.* -> //')
[[ ${#MUDADOS[@]} -gt 0 ]] || erro "nada para commitar"

# barreira de segurança
ruins=()
for f in "${MUDADOS[@]}"; do
  if [[ "$f" =~ $PROIBIDOS ]]; then ruins+=("$f (tipo proibido)"); continue; fi
  if [[ -f "$f" ]] && (( $(stat -c %s "$f") > LIMITE_BYTES )); then ruins+=("$f (> 1 MB)"); fi
done
if (( ${#ruins[@]} )); then printf '  %s\n' "${ruins[@]}" >&2; erro "arquivos recusados acima (ajuste o .gitignore ou remova)"; fi

# lê o plano
declare -a MSGS=() CAMINHOS=()
while IFS= read -r linha || [[ -n "$linha" ]]; do
  [[ -z "${linha// }" || "$linha" =~ ^[[:space:]]*# ]] && continue
  [[ "$linha" == *" :: "* ]] || erro "linha do plano sem ' :: ': $linha"
  MSGS+=("${linha%% :: *}"); CAMINHOS+=("${linha#* :: }")
done < "$PLANO"
(( ${#MSGS[@]} )) || erro "plano vazio"

# cada mudança precisa cair em alguma área
sobra=()
for f in "${MUDADOS[@]}"; do
  achou=0
  for c in "${CAMINHOS[@]}"; do
    for p in $c; do
      p="${p%/}"
      if [[ "$f" == "$p" || "$f" == "$p"/* ]]; then achou=1; break 2; fi
    done
  done
  (( achou )) || sobra+=("$f")
done
if (( ${#sobra[@]} )); then printf '  %s\n' "${sobra[@]}" >&2; erro "mudanças fora de qualquer área do plano (acima)"; fi

echo "marco: $TAG  |  branch: $ramo  |  ${#MUDADOS[@]} arquivos em ${#MSGS[@]} áreas"
for i in "${!MSGS[@]}"; do
  # shellcheck disable=SC2086
  n=$(git -c core.quotePath=false status --porcelain=v1 -uall -- ${CAMINHOS[$i]} | wc -l)
  printf '  [%d] %-70s %3d arquivo(s)\n' "$((i + 1))" "${MSGS[$i]}" "$n"
done
if (( SIMULAR )); then echo "(simulação: nada foi commitado)"; exit 0; fi

feitos=0
for i in "${!MSGS[@]}"; do
  # shellcheck disable=SC2086
  git add -A -- ${CAMINHOS[$i]}
  if git diff --cached --quiet; then echo "  área $((i + 1)) sem mudanças; pulando"; continue; fi
  git commit -S -q -m "${MSGS[$i]}" -m "$COAUTOR"
  feitos=$((feitos + 1))
  echo "  commit $(git rev-parse --short HEAD): ${MSGS[$i]}"
done
(( feitos )) || erro "nenhum commit criado"
[[ -z "$(git -c core.quotePath=false status --porcelain=v1 -uall)" ]] || echo "AVISO: sobrou mudança não commitada (git status)"

git tag -s "$TAG" -m "$MSG_MARCO"
echo "tag $TAG criada e assinada. Conferir:"
echo "  git log --show-signature -$feitos | grep -E 'Good|Bom|assinatura' ; git tag -v $TAG"
echo "Nenhum push foi feito."
