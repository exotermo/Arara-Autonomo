"""Presets de cenário (`acervo/cenarios/<nome>.json`): o cômodo pronto que um episódio copia e ajusta.

Formato (além de "comodo" e "objetos", que vão para `montar_cenario`):
    "descricao": texto curto,
    "luz":      {"preset": "dia_interno" | "noite_interna" | "externo_sol", "params": {...}},
    "figurino": figurino sugerido (estudio/figurinos.py), "avental": bool,
    "marcas":   {"nome": {"pos": [x, y], "rumo": [dx, dy]}}  -- onde o protagonista fica / para onde olha,
    "planos":   {"nome": {"posicao": [x,y,z], "alvo": [x,y,z], "lente": mm, "foco": [x,y,z]?}}

A parte de validação não usa bpy (testável com unittest); montar() roda no Blender.

    from acervo import preset
    objs, spec = preset.montar("cozinha", M)          # cômodo + objetos + luz
    cam = Camera(T, planos=spec["planos"]); cam.plano(0, "geral")
"""
import json
from pathlib import Path

PASTA = Path(__file__).resolve().parent / "cenarios"
LUZES = ("dia_interno", "noite_interna", "externo_sol", "tres_pontos_dia")
PLANOS_OBRIGATORIOS = ("geral", "medio", "close")


def listar():
    return sorted(p.stem for p in PASTA.glob("*.json"))


def carregar(nome):
    if isinstance(nome, dict):
        return nome
    p = Path(nome)
    if p.suffix != ".json":
        p = PASTA / f"{nome}.json"
    return json.loads(p.read_text(encoding="utf-8"))


def validar(spec, ativos, figurinos=None):
    """ativos = {nome: {"ancoras": {...}, "params": {...}}} (do catalogo.json). Devolve a lista de problemas."""
    erros = []
    feitos = {}
    c = spec.get("comodo")
    if c:
        if c["ativo"] not in ativos:
            erros.append(f"cômodo desconhecido: {c['ativo']}")
        feitos[c.get("nome", "comodo")] = c["ativo"]
    for item in spec.get("objetos", []):
        nome = item["ativo"]
        inst = item.get("nome") or nome
        if nome not in ativos:
            erros.append(f"ativo desconhecido: {nome}")
            continue
        if inst in feitos:
            erros.append(f"instância duplicada: {inst}")
        extra = set(item.get("params", {})) - set(ativos[nome].get("params", {}))
        if extra:
            erros.append(f"{inst}: parâmetros desconhecidos {sorted(extra)}")
        if item.get("sobre"):
            base, _, anc = item["sobre"].partition(".")
            if base not in feitos:
                erros.append(f"{inst}: sobre '{base}', que não vem antes na lista")
            elif anc not in ativos[feitos[base]].get("ancoras", {}):
                erros.append(f"{inst}: âncora '{anc}' inexistente em {feitos[base]}")
        elif "pos" not in item:
            erros.append(f"{inst}: sem 'pos' nem 'sobre'")
        feitos[inst] = nome
    luz = spec.get("luz", {}).get("preset")
    if luz not in LUZES:
        erros.append(f"preset de luz inválido: {luz}")
    planos = spec.get("planos", {})
    for p in PLANOS_OBRIGATORIOS:
        if p not in planos:
            erros.append(f"falta o plano '{p}'")
    for n, p in planos.items():
        if len(p.get("posicao", ())) != 3 or len(p.get("alvo", ())) != 3 or not 12 <= p.get("lente", 0) <= 85:
            erros.append(f"plano '{n}' incompleto (posicao, alvo, lente 12..85 mm)")
    if "protagonista" not in spec.get("marcas", {}):
        erros.append("falta a marca 'protagonista'")
    for n, m in spec.get("marcas", {}).items():
        if len(m.get("pos", ())) != 2:
            erros.append(f"marca '{n}' sem pos [x, y]")
    if figurinos is not None and spec.get("figurino") not in figurinos:
        erros.append(f"figurino desconhecido: {spec.get('figurino')}")
    return erros


def montar(nome, M, luz=True):
    """Constrói o cenário (e a luz do preset). Devolve (objs, spec)."""
    from estudio import luzes

    from .registro import montar_cenario
    spec = carregar(nome)
    objs = montar_cenario(spec, M)
    if luz and spec.get("luz"):
        luzes.PRESETS[spec["luz"]["preset"]](**spec["luz"].get("params", {}))
    return objs, spec


def resumo():
    """Para o catalogo.json: o essencial de cada preset (sem os objetos)."""
    out = []
    for n in listar():
        s = carregar(n)
        out.append({"nome": n, "descricao": s.get("descricao", ""), "comodo": (s.get("comodo") or {}).get("ativo"),
                    "luz": s.get("luz", {}).get("preset"), "figurino": s.get("figurino"),
                    "avental": s.get("avental", False), "planos": sorted(s.get("planos", {})),
                    "marcas": {k: v["pos"] for k, v in s.get("marcas", {}).items()},
                    "instancias": [o.get("nome") or o["ativo"] for o in s.get("objetos", [])]})
    return out
