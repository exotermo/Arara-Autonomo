"""Presets de animação v2: o PROMPT_MESTRE.md em JSON. Diz como um episódio é feito, sem o Claude escrever a cena.

Um preset escolhe o MOTOR (3D cartoon, 2D papel, ...) e a encenação a partir do roteiro: planos e ritmo de corte,
reações em cada fala, tremor, ritmo do produto em uso, fecho, paleta, gráficos, estilo da legenda e voz. O template
de cena do motor (`gateway/modelo_cena.py` no 3D, `gateway/modelo_cena_2d.py` no 2D) lê o preset (copiado como
`preset.json` na pasta da cena) e monta a cena inteira por código. O Claude só entra se o teste da esteira reprovar
("so_se_falhar") ou sempre ("sempre"); "nunca" falha sem chamar o Claude. Isso é o que derruba o custo por vídeo.

Onde moram: os do sistema são os `presets/<nome>.json` (sementes do banco, V37); os dos clientes ficam no banco
(`animation_preset`) e chegam à esteira congelados no pacote, em `visual.preset_spec`.

Formato: `schema.json` ao lado é a fonte única (a API valida pelo mesmo arquivo). Todos os campos são opcionais; o
que falta vem de PADRAO e do padrão do motor (PADRAO_MOTOR). Preset v1 (sem "versao"/"motor") vale como 3d_cartoon.

Sem bpy: roda em testes comuns, no Blender e no gateway.
"""
import copy
import json
import re
from pathlib import Path

PASTA = Path(__file__).resolve().parent
CENARIOS = PASTA.parent / "blender/acervo/cenarios"
SCHEMA = json.loads((PASTA / "schema.json").read_text(encoding="utf-8"))
MOTORES = {k: v for k, v in SCHEMA["x-motores"].items() if k != "description"}

# Mantida igual ao registro de animacao/reacoes.py (teste em test_blender.py confere).
REACOES = tuple(SCHEMA["properties"]["gags"]["properties"]["reacoes"]["items"]["enum"])
FINAIS = tuple(SCHEMA["properties"]["final"]["enum"])
MODOS_CLAUDE = tuple(SCHEMA["properties"]["claude"]["enum"])
PLANOS = tuple(SCHEMA["properties"]["abertura"]["properties"]["plano"]["enum"])
# Nas gags, "personagem" enquadra o protagonista (cabeça ao quadril) onde quer que o cenário o ponha; os outros são os
# planos do cenário, que só servem se o cenário aponta para o protagonista.
PLANOS_GAGS = tuple(SCHEMA["properties"]["gags"]["properties"]["plano"]["enum"])

PADRAO = {
    "versao": 2, "nome": "padrao", "titulo": "Episódio padrão", "descricao": "",
    "motor": "3d_cartoon", "claude": "so_se_falhar",
    "cenario": None, "figurino": None,
    "abertura": {"plano": "geral"},
    "gags": {"plano": "personagem", "reacoes": ["susto", "sei_la", "facepalm", "comemorar"],
             "tremor": {"ativo": True, "intensidade": 0.012, "velocidade": 3.0}},
    "produto": {"baixa_apos_s": 2.0, "ocupacao_close": 0.42},
    "final": "olhar_camera",
    "visual": {"paleta": {"fundo": "#e9e0cc", "primaria": "#4f7fbf", "destaque": "#ffd21f", "contorno": "#2b2622"},
               "contorno_px": 2, "fundo": "cenario"},
    "personagem": {"pele": "#e0a77a", "cabelo": "#3b2a20", "roupa": "#4f7fbf", "calca": "#34405a"},
    "camera": {"corte_s": 2.5, "zoom_lento": 0.0},
    "graficos": {"etiqueta_tema": False, "icones_certo_errado": False, "lupa": False, "passos_numerados": False,
                 "rastro_queda": False, "quiz": {"ativo": False, "contagem_s": 5}},
    "legendas": {"posicao": "baixo", "palavras_por_bloco": 3, "cor_destaque": "#ffd21f", "caixa_palavra_chave": False,
                 "maiusculas": True},
    "narracao": {"voz": "pm_santa", "velocidade": 1.0},
    "instrucoes_claude": "",
}

# O que cada motor muda no padrão (o estilo de referência de cada um; ver docs/arquitetura/marcos.md, marco 105).
PADRAO_MOTOR = {
    "3d_cartoon": {},
    "2d_papel": {   # vídeo do piolho: corte seco a cada ~1,3 s, zoom lento, legenda no topo com caixa na palavra-chave
        "camera": {"corte_s": 1.3, "zoom_lento": 0.05},
        "graficos": {"lupa": True, "icones_certo_errado": True, "rastro_queda": True},
        "legendas": {"posicao": "topo", "palavras_por_bloco": 3, "caixa_palavra_chave": True},
        "visual": {"contorno_px": 2.5},
    },
    "25d_camadas": {   # ator 2.5D (camadas recortadas com profundidade) num cenário 2D: mesmo ritmo e legenda do 2D papel
        "camera": {"corte_s": 1.3, "zoom_lento": 0.04},
        "graficos": {"lupa": True, "icones_certo_errado": True, "rastro_queda": False},
        "legendas": {"posicao": "topo", "palavras_por_bloco": 3, "caixa_palavra_chave": True},
        "visual": {"contorno_px": 2.5},
    },
    "3d_explicativo": {
        "camera": {"corte_s": 1.0, "zoom_lento": 0.03},
        "visual": {"paleta": {"fundo": "#fbe7d3", "primaria": "#f26b1d", "destaque": "#ffffff"}, "fundo": "liso"},
        "graficos": {"etiqueta_tema": True, "icones_certo_errado": True, "passos_numerados": True},
        "legendas": {"posicao": "baixo", "palavras_por_bloco": 1},   # no 3D o rosto fica no terço de cima
    },
    "lowpoly_quiz": {
        "camera": {"corte_s": 2.0},
        "graficos": {"quiz": {"ativo": True, "contagem_s": 5}},
        "legendas": {"posicao": "baixo", "palavras_por_bloco": 4, "cor_destaque": "#f28c28"},  # topo é do quiz
    },
}


def listar():
    """Presets do sistema guardados como arquivo (o schema.json não é preset)."""
    return sorted(p.stem for p in PASTA.glob("*.json") if p.name != "schema.json")


def _mesclar(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _mesclar(base[k], v)
        else:
            base[k] = v
    return base


def completo(spec):
    """O preset com os padrões nos campos que faltam: PADRAO, depois o padrão do motor, depois o próprio spec."""
    spec = spec if isinstance(spec, dict) else {}
    motor = spec.get("motor") if spec.get("motor") in PADRAO_MOTOR else "3d_cartoon"
    base = _mesclar(copy.deepcopy(PADRAO), copy.deepcopy(PADRAO_MOTOR[motor]))
    s = _mesclar(base, copy.deepcopy(spec))
    s["versao"], s["motor"] = 2, motor        # v1 (sem versão/motor) é o 3D cartoon
    return s


def _validar_schema(valor, regra, caminho, erros):
    """Subconjunto do JSON Schema usado em schema.json (sem dependências: roda no Blender e no gateway)."""
    if "$ref" in regra:
        regra = SCHEMA["$defs"][regra["$ref"].rsplit("/", 1)[1]]
    nome = caminho or "preset"
    tipos = regra.get("type")
    if tipos is not None:
        tipos = tipos if isinstance(tipos, list) else [tipos]
        def casa(t):
            return {"object": isinstance(valor, dict), "array": isinstance(valor, list),
                    "string": isinstance(valor, str), "boolean": isinstance(valor, bool), "null": valor is None,
                    "integer": isinstance(valor, int) and not isinstance(valor, bool),
                    "number": isinstance(valor, (int, float)) and not isinstance(valor, bool)}[t]
        if not any(casa(t) for t in tipos):
            erros.append(f"{nome}: precisa ser {' ou '.join(tipos)}")
            return
    if "enum" in regra and valor not in regra["enum"]:
        opcoes = [x for x in regra["enum"] if x is not None]
        erros.append(f"{nome} deve ser um de {tuple(opcoes)}" if caminho in _NOMES_ANTIGOS
                     else f"{nome}: valor {valor!r} fora das opções {opcoes}")
        return
    if isinstance(valor, str):
        if len(valor) > regra.get("maxLength", 10**9) or len(valor) < regra.get("minLength", 0):
            erros.append(f"{nome}: texto de {regra.get('minLength', 0)} a {regra.get('maxLength')} caracteres")
        if "pattern" in regra and not re.search(regra["pattern"], valor):
            erros.append(f"{nome}: formato inválido")
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        lo, hi = regra.get("minimum"), regra.get("maximum")
        if (lo is not None and valor < lo) or (hi is not None and valor > hi):
            erros.append(f"{nome}: número entre {lo} e {hi}")
    if isinstance(valor, list):
        if not regra.get("minItems", 0) <= len(valor) <= regra.get("maxItems", 10**9):
            erros.append(f"{nome}: de {regra.get('minItems', 0)} a {regra.get('maxItems')} itens")
        for k, item in enumerate(valor):
            if "items" in regra:
                _validar_schema(item, regra["items"], f"{nome}[{k}]", erros)
    if isinstance(valor, dict) and "properties" in regra:
        props = regra["properties"]
        extras = sorted(set(valor) - set(props))
        if extras and regra.get("additionalProperties") is False:
            erros.append(f"campos desconhecidos: {extras}" if not caminho else f"{nome}: campos desconhecidos {extras}")
        for k, v in valor.items():
            if k in props:
                _validar_schema(v, props[k], f"{caminho}.{k}" if caminho else k, erros)


# Mensagens que os testes e o painel antigo já conheciam ("claude deve ser um de ...").
_NOMES_ANTIGOS = {"claude", "final", "abertura.plano", "gags.plano", "motor"}


def validar(spec, figurinos=None, cenarios=None):
    """Devolve a lista de problemas (vazia = válido). Forma pelo schema.json; regras entre campos aqui.
    figurinos/cenarios: conjuntos aceitos, se conhecidos (os testes passam o acervo real)."""
    if not isinstance(spec, dict):
        return ["o preset precisa ser um objeto JSON"]
    erros = []
    _validar_schema(spec, SCHEMA, "", erros)
    if "nome" in spec and isinstance(spec["nome"], str) and not re.fullmatch(SCHEMA["properties"]["nome"]["pattern"], spec["nome"]):
        erros = [e for e in erros if not e.startswith("nome:")] + ["nome: 2 a 40 letras minúsculas, números, - ou _"]
    if erros:
        return erros
    s = completo(spec)
    regras = MOTORES[s["motor"]]
    if not regras["pronto"]:
        erros.append(f"motor {s['motor']!r} ainda em construção; use um de {motores_prontos()}")
    if s["cenario"] is not None:
        ok = set(regras["cenarios"])
        if cenarios is not None and s["motor"] == "3d_cartoon":
            ok &= set(cenarios)
        if s["cenario"] not in ok:
            erros.append(f"cenario desconhecido para o motor {s['motor']}: {s['cenario']!r}")
    if s["figurino"] is not None and figurinos is not None and s["figurino"] not in figurinos:
        erros.append(f"figurino desconhecido: {s['figurino']!r}")
    if s["instrucoes_claude"].strip() and s["claude"] != "sempre":
        erros.append("instrucoes_claude: só vale com claude = 'sempre' (cena sob medida)")
    return erros


def motores_prontos():
    return tuple(m for m, r in MOTORES.items() if r["pronto"])


def custo(spec):
    """Créditos que um vídeo com este preset gasta: o Claude escrevendo a cena sempre custa 2; o resto, 1."""
    return 2 if completo(spec if isinstance(spec, dict) else {})["claude"] == "sempre" else 1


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
