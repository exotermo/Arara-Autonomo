"""Caminhos de recursos fora do Git (modelos Kokoro, ambiente Python do Kokoro).

Ordem: variável de ambiente -> raiz deste checkout -> checkout principal (quando
este é um `git worktree`, que não tem modelos/ nem .venv-kokoro/).
  ARARA_MODELOS     pasta que contém kokoro/kokoro-v1.0.onnx e kokoro/voices-v1.0.bin
  ARARA_PY_KOKORO   python do ambiente com kokoro-onnx
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _checkout_principal():
    git = RAIZ / ".git"
    if git.is_file():   # worktree: "gitdir: <principal>/.git/worktrees/<nome>"
        alvo = git.read_text().split("gitdir:", 1)[-1].strip()
        return Path(alvo).resolve().parents[2]
    return None


def _primeiro(env, relativo):
    if os.environ.get(env):
        return Path(os.environ[env]).expanduser()
    candidatos = [RAIZ / relativo]
    principal = _checkout_principal()
    if principal:
        candidatos.append(principal / relativo)
    for c in candidatos:
        if c.exists():
            return c
    return candidatos[0]


def modelos():
    return _primeiro("ARARA_MODELOS", "modelos")


def py_kokoro():
    return _primeiro("ARARA_PY_KOKORO", ".venv-kokoro/bin/python")
