"""Presets de animação (`presets/<nome>.json`): como um episódio é encenado, sem o Claude escrever a cena.

Um preset define a encenação a partir do roteiro: planos de câmera, quais reações encaixar em cada fala, o tremor
de câmera, o ritmo do produto em uso e o fecho. O `gateway/modelo_cena.py` lê o preset (copiado como `preset.json` na
pasta da cena) e monta a cena inteira por código. O Claude só entra se o teste da esteira reprovar (modo
"so_se_falhar") ou sempre ("sempre"); "nunca" falha sem chamar o Claude. Isso é o que derruba o custo por vídeo
(ver docs/plataforma/produto.md).

Formato (todos os campos são opcionais; o que falta vem de PADRAO):
    "nome", "titulo", "descricao": textos,
    "cenario":  nome de um cenário do acervo, ou null (usa o `roteiro.cenario` do pacote),
    "figurino": figurino do protagonista, ou null (usa o do cenário),
    "claude":   "so_se_falhar" | "sempre" | "nunca",
    "abertura": {"plano": "geral"},
    "gags":     {"plano": "personagem", "reacoes": [...], "tremor": {"ativo": bool, "intensidade": m, "velocidade": hz}},
    "produto":  {"baixa_apos_s": 1.4 a 3.5, "ocupacao_close": 0.3 a 0.55},
    "final":    "olhar_camera" | "comemorar" | "sei_la" | "facepalm",
    "estilo":   "3d" (EEVEE, luz e sombra) | "2d" (Workbench: cor chapada e contorno; ver blender/estudio/render.py)

Sem bpy: roda em testes comuns e no gateway.
"""
import copy
import json
from pathlib import Path

PASTA = Path(__file__).resolve().parent
CENARIOS = PASTA.parent / "blender/acervo/cenarios"

# Mantida igual ao registro de animacao/reacoes.py (teste em test_blender.py confere).
REACOES = ("susto", "sei_la", "facepalm", "comemorar", "raiva", "desmaiar", "cochilar")
FINAIS = ("olhar_camera", "comemorar", "sei_la", "facepalm")
MODOS_CLAUDE = ("so_se_falhar", "sempre", "nunca")
PLANOS = ("geral", "medio", "close")
ESTILOS = ("3d", "2d")
# Nas gags, "personagem" enquadra o protagonista (cabeça ao quadril) onde quer que o cenário o ponha; os outros são os
# planos do cenário, que só servem se o cenário aponta para o protagonista.
PLANOS_GAGS = PLANOS + ("personagem",)

PADRAO = {
    "nome": "padrao", "titulo": "Episódio padrão", "descricao": "",
    "cenario": None, "figurino": None, "claude": "so_se_falhar",
    "abertura": {"plano": "geral"},
    "gags": {"plano": "personagem", "reacoes": ["susto", "sei_la", "facepalm", "comemorar"],
             "tremor": {"ativo": True, "intensidade": 0.012, "velocidade": 3.0}},
    "produto": {"baixa_apos_s": 2.0, "ocupacao_close": 0.42},
    "final": "olhar_camera",
    "estilo": "3d",
}


def listar():
    return sorted(p.stem for p in PASTA.glob("*.json"))


def _mesclar(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _mesclar(base[k], v)
        else:
            base[k] = v
    return base


def completo(spec):
    """O preset com os padrões nos campos que faltam."""
    return _mesclar(copy.deepcopy(PADRAO), copy.deepcopy(spec))


def validar(spec, figurinos=None, cenarios=None):
    """Devolve a lista de problemas (vazia = válido). figurinos/cenarios: conjuntos aceitos, se conhecidos."""
    erros = []
    if not isinstance(spec, dict):
        return ["o preset precisa ser um objeto JSON"]
    desconhecidos = set(spec) - set(PADRAO)
    if desconhecidos:
        erros.append(f"campos desconhecidos: {sorted(desconhecidos)}")
    s = completo({k: v for k, v in spec.items() if k in PADRAO})

    for campo in ("nome", "titulo", "descricao"):
        if not isinstance(s[campo], str) or len(s[campo]) > 200:
            erros.append(f"{campo}: texto de até 200 caracteres")
    if not (isinstance(s["nome"], str) and s["nome"].replace("-", "").replace("_", "").isalnum()
            and s["nome"].islower() and 2 <= len(s["nome"]) <= 40):
        erros.append("nome: 2 a 40 letras minúsculas, números, - ou _")
    if s["cenario"] is not None:
        ok = cenarios if cenarios is not None else {p.stem for p in CENARIOS.glob("*.json")}
        if s["cenario"] not in ok:
            erros.append(f"cenario desconhecido: {s['cenario']!r}")
    if s["figurino"] is not None and figurinos is not None and s["figurino"] not in figurinos:
        erros.append(f"figurino desconhecido: {s['figurino']!r}")
    if s["claude"] not in MODOS_CLAUDE:
        erros.append(f"claude deve ser um de {MODOS_CLAUDE}")
    if s["abertura"].get("plano") not in PLANOS:
        erros.append(f"abertura.plano deve ser um de {PLANOS}")

    g = s["gags"]
    if g.get("plano") not in PLANOS_GAGS:
        erros.append(f"gags.plano deve ser um de {PLANOS_GAGS}")
    r = g.get("reacoes")
    if not (isinstance(r, list) and 1 <= len(r) <= 8 and all(x in REACOES for x in r)):
        erros.append(f"gags.reacoes: de 1 a 8 itens entre {REACOES}")
    t = g.get("tremor", {})
    if not isinstance(t.get("ativo"), bool):
        erros.append("gags.tremor.ativo: verdadeiro ou falso")
    for chave, lo, hi in (("intensidade", 0.0, 0.05), ("velocidade", 0.5, 8.0)):
        if not (isinstance(t.get(chave), (int, float)) and lo <= t[chave] <= hi):
            erros.append(f"gags.tremor.{chave}: número entre {lo} e {hi}")

    pr = s["produto"]
    for chave, lo, hi in (("baixa_apos_s", 1.4, 3.5), ("ocupacao_close", 0.3, 0.55)):
        if not (isinstance(pr.get(chave), (int, float)) and lo <= pr[chave] <= hi):
            erros.append(f"produto.{chave}: número entre {lo} e {hi}")
    if s["final"] not in FINAIS:
        erros.append(f"final deve ser um de {FINAIS}")
    if s["estilo"] not in ESTILOS:
        erros.append(f"estilo deve ser um de {ESTILOS}")
    return erros


def carregar(nome, figurinos=None, cenarios=None):
    """Lê, valida e completa um preset pelo nome (ou aceita um dict). Levanta ValueError se inválido."""
    if isinstance(nome, dict):
        spec = nome
    else:
        if not (isinstance(nome, str) and nome.replace("-", "").replace("_", "").isalnum() and nome.islower()):
            raise ValueError(f"nome de preset inválido: {nome!r}")
        arq = PASTA / f"{nome}.json"
        if not arq.is_file():
            raise ValueError(f"preset desconhecido: {nome!r}")
        spec = json.loads(arq.read_text(encoding="utf-8"))
    erros = validar(spec, figurinos, cenarios)
    if erros:
        raise ValueError(f"preset {spec.get('nome', nome)!r} inválido: " + "; ".join(erros))
    return completo(spec)
