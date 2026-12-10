"""Legenda com a palavra falada em amarelo DENTRO do FilmCraft, como texto nativo e editável.

O FilmCraft 0.21.1 não tem legenda estilo karaokê nem sistema de plugins, mas tem gráficos de texto
com estilo por caractere (`graphics.setCharStyle`). Então cada intervalo de `legendas.eventos_destaque`
vira um clipe de texto na trilha V2, com o bloco inteiro branco (contorno escuro) e só a palavra
ativa em amarelo. Na timeline, cada clipe é texto: dá para corrigir palavra, cor ou posição à mão.

São três passadas no CLI, porque cada passada precisa dos ids e das medidas devolvidos pela anterior:
  1. cria os textos (playhead no início de cada intervalo; duração = intervalo);
  2. aplica estilo e cor da palavra e pede `graphics.list` (bounds reais do texto);
  3. posiciona cada texto para a base do bloco ficar em `base_frac` da altura, centrado.
"""
import json
import subprocess
from pathlib import Path

AMARELO, BRANCO, CONTORNO = "#ffe600", "#ffffff", "#141414"
TRILHA_GRAFICOS = 1          # índice da trilha de vídeo (0 = V1, 1 = V2)


def _rodar(cli, dados, projeto, comandos, salvar=True):
    roteiro = Path(dados).parent / "legendas_fc.jsonl"
    roteiro.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in comandos) + "\n", encoding="utf-8")
    args = [str(cli), "--data-dir", str(dados), "--project", str(projeto)]
    if salvar:
        args.append("--save")
    r = subprocess.run([*args, "--compact", "run", str(roteiro)], capture_output=True, text=True)
    res = [json.loads(ln) for ln in r.stdout.splitlines() if ln.strip().startswith("{")]
    if r.returncode:
        ruins = [x for x in res if not x.get("ok")]
        raise RuntimeError(f"filmcraft-cli saiu com {r.returncode}: {ruins[:2] or r.stdout[-800:]} {r.stderr[-800:]}")
    falhas = [x for x in res if not x.get("ok")]
    if falhas:
        raise RuntimeError(f"FilmCraft recusou comandos: {falhas[:3]}")
    return res


def em_quadros(eventos, fps=24):
    """Encaixa os intervalos na grade de quadros (o FilmCraft arredonda a duração para quadros e
    recusa clipes sobrepostos). Intervalos com menos de 1 quadro somem; o anterior cobre o buraco."""
    saida = []
    for ev in eventos:
        q0, q1 = round(ev["ini"] * fps), round(ev["fim"] * fps)
        if saida:
            q0 = max(q0, saida[-1]["q1"])
        if q1 <= q0:
            continue
        if saida and saida[-1]["q1"] < q0 and q0 - saida[-1]["q1"] <= 2 and saida[-1]["texto"] == ev["texto"]:
            saida[-1]["q1"] = q0
        saida.append({**ev, "q0": q0, "q1": q1})
    return saida


def comandos_criar(eventos, tamanho, largura, altura, fps=24, trilha=TRILHA_GRAFICOS):
    cmds = []
    for ev in eventos:
        cmds.append({"id": "playhead.set", "params": {"frame": ev["q0"]}})
        cmds.append({"id": "graphics.newText", "params": {
            "text": ev["texto"], "position": [largura / 2, altura * 0.8], "size": tamanho, "font": "Noto Sans",
            "fontStyle": "Black", "seconds": (ev["q1"] - ev["q0"]) / fps, "track": trilha}})
    return cmds


def comandos_estilo(clips, eventos, contorno=5):
    cmds = []
    for clip, ev in zip(clips, eventos):
        cmds.append({"id": "graphics.set", "params": {"clip": clip, "layer": 0, "props": {
            "align": "center", "fill_color": BRANCO, "stroke": True, "stroke_width": contorno,
            "stroke_color": CONTORNO, "shadow": True}}})
        if ev.get("destaque"):
            ini, fim = ev["destaque"]
            cmds.append({"id": "graphics.setCharStyle", "params": {"clip": clip, "layer": 0, "start": ini, "end": fim,
                                                                   "style": {"color": AMARELO}}})
        cmds.append({"id": "graphics.list", "params": {"clip": clip}})
    return cmds


def comandos_posicao(listas, largura, altura, base_frac):
    """Cada `graphics.list` traz localBounds (relativos ao ponto de ancoragem): desloca para a base
    do texto ficar em base_frac·altura, centrado na largura."""
    cmds = []
    for info in listas:
        camada = info["layers"][0]
        x0, _, x1, y1 = camada["localBounds"]
        pos = [largura / 2 - (x0 + x1) / 2, altura * base_frac - y1]
        cmds.append({"id": "graphics.set", "params": {"clip": info["clip"], "layer": 0, "props": {"position": pos}}})
    return cmds


def aplicar(cli, dados, projeto, eventos, largura=720, altura=1280, base_frac=0.80, tamanho=None, fps=24):
    """Acrescenta as legendas com destaque ao projeto .fcproj já criado (vídeo em V1). Devolve um resumo."""
    tamanho = tamanho or round(68 * largura / 720)
    eventos = em_quadros(eventos, fps)
    res = _rodar(cli, dados, projeto, comandos_criar(eventos, tamanho, largura, altura, fps))
    clips = [x["result"]["clip"] for x in res if x["id"] == "graphics.newText"]
    if len(clips) != len(eventos):
        raise RuntimeError(f"FilmCraft criou {len(clips)} textos para {len(eventos)} intervalos")
    res = _rodar(cli, dados, projeto, comandos_estilo(clips, eventos))
    listas = [x["result"] for x in res if x["id"] == "graphics.list"]
    _rodar(cli, dados, projeto, comandos_posicao(listas, largura, altura, base_frac))
    return {"modo": "graficos", "clipes_texto": len(clips), "trilha": f"V{TRILHA_GRAFICOS + 1}",
            "destacados": sum(1 for e in eventos if e.get("destaque")), "cor_destaque": AMARELO}
