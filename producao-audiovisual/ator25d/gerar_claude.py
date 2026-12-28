"""Gerador da arte em camadas pelo Claude (`claude -p`, modo não interativo, permissões fechadas): ele só lê o pedido e escreve SVGs e
camadas.json NA PASTA do ator. Sem Bash, sem rede, sem ler segredos. Gasta cota de IA: o serviço só o usa com ARARA_ATOR_GERADOR=claude."""
import json
import os
import shlex
import subprocess
import time
from pathlib import Path

from .contrato import papeis_texto

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
INSTRUCOES = AQUI / "instrucoes-ator25d.md"


class FalhaClaude(RuntimeError):
    pass


def permissoes(pasta):
    return {"permissions": {
        "allow": ["Read", "Glob", f"Write(/{pasta}/**)", f"Edit(/{pasta}/**)"],
        "deny": ["Bash", "WebFetch", "WebSearch", f"Read(/{RAIZ}/.env)", f"Read(/{RAIZ}/.env.*)", "Read(~/.ssh/**)", "Read(~/.config/arara/**)"]}}


def pedido(ficha, pasta, erro_anterior=None):
    linhas = [f"Desenhe o ator 2.5D \"{ficha.get('nome')}\" na pasta {pasta} (escreva os .svg e o camadas.json lá, e só lá).", ""]
    for rotulo, chave in (("Quem é", "descricao"), ("Aparência", "aparencia"), ("Personalidade", "personalidade")):
        if ficha.get(chave):
            linhas.append(f"{rotulo}: {ficha[chave]}")
    if ficha.get("nota"):
        linhas += ["", f"Pedido do dono para esta versão: {ficha['nota']}"]
    if erro_anterior:
        linhas += ["", "A versão anterior foi reprovada pela conferência automática. Corrija estes problemas:", erro_anterior]
    linhas += ["", "Quando terminar, responda só com uma linha: o que você desenhou."]
    return "\n".join(linhas)


def gerar(ficha, pasta, turnos=24, tempo_limite=15 * 60, log=print, uso=None, erro_anterior=None):
    pasta = Path(pasta).resolve()
    cmd = shlex.split(os.environ.get("ARARA_CLAUDE_CMD", "claude"))
    sistema = INSTRUCOES.read_text(encoding="utf-8").replace("{PAPEIS}", papeis_texto())
    cmd += ["-p", pedido(ficha, pasta, erro_anterior), "--permission-mode", "dontAsk", "--settings", json.dumps(permissoes(pasta)),
            "--append-system-prompt", sistema, "--no-session-persistence", "--output-format", "json", "--max-turns", str(turnos), "--strict-mcp-config"]
    if os.environ.get("ARARA_CLAUDE_MODEL"):
        cmd += ["--model", os.environ["ARARA_CLAUDE_MODEL"]]
    log(f"  claude -p (até {turnos} turnos / {tempo_limite // 60} min)")
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=RAIZ, capture_output=True, text=True, timeout=tempo_limite)
    except subprocess.TimeoutExpired:
        raise FalhaClaude(f"O Claude passou de {tempo_limite // 60} min desenhando") from None
    except OSError as e:
        raise FalhaClaude(f"Não consegui chamar o Claude: {e}") from None
    try:
        saida = json.loads(r.stdout or "{}")
    except ValueError:
        saida = {"result": (r.stdout or "")[-1000:]}
    resumo = {k: saida.get(k) for k in ("subtype", "is_error", "num_turns", "total_cost_usd", "duration_ms", "usage", "modelUsage")}
    resumo["segundos"] = round(time.time() - t0, 1)
    resumo["returncode"] = r.returncode
    (pasta / "claude.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1), encoding="utf-8")
    if uso:
        uso(resumo)
    log(f"  claude terminou: {resumo['subtype']} em {resumo['num_turns']} turnos, {resumo['segundos']} s, US$ {resumo.get('total_cost_usd')}")
    if saida.get("is_error") or saida.get("subtype") == "error_max_turns":
        raise FalhaClaude("O Claude não terminou o desenho (" + str(saida.get("subtype")) + ")")
    return resumo
