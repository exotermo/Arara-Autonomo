"""Leitura e validação mínima do pacote de episódio (contrato proposto v0.1).

Sem dependências externas: confere campos obrigatórios, tipos e regras de conteúdo
(produto sem afirmações sem fonte, palavrões só se listados, etc.). O esquema
completo e comentado está em producao-audiovisual/contrato/pacote.schema.json.
"""
import json
from pathlib import Path

VERSAO_CONTRATO = "0.1"

PADROES = {
    "narracao": {"motor": "kokoro", "voz": "pm_santa", "velocidade": 1.0, "idioma": "pt-br", "pronuncia": {},
                 "arquivo": None},
    "censura": {"palavras": [], "estilo": "bipe"},
    "audio": {"lufs": -16.0, "efeitos": [], "estouro": [], "ganho_voz_db": 0.0},
    "visual": {"resolucao": [720, 1280], "fps": 24, "amostras": 48, "atraso": 0.35, "cauda": 0.9,
               "quadros_teste": []},
    "legendas": {"max_car": 15, "base_frac": 0.8, "fonte": "Noto Sans Black", "blocos": None},
    "montagem": {"backend": "ffmpeg", "projeto_filmcraft": False},
    "saida": {"diretorio": "saida", "manter_quadros": False},
}


class ErroPacote(ValueError):
    def __init__(self, codigo, mensagem):
        super().__init__(f"{codigo}: {mensagem}")
        self.codigo = codigo


def _mesclar(padrao, dado):
    out = dict(padrao)
    out.update({k: v for k, v in (dado or {}).items() if v is not None or k not in padrao})
    return out


def carregar(caminho):
    caminho = Path(caminho).resolve()
    try:
        pk = json.loads(caminho.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ErroPacote("PACOTE_ILEGIVEL", str(e))
    pk["_base"] = str(caminho.parent)
    for chave, padrao in PADROES.items():
        pk[chave] = _mesclar(padrao, pk.get(chave))
    validar(pk)
    return pk


def validar(pk):
    def exige(cond, codigo, msg):
        if not cond:
            raise ErroPacote(codigo, msg)
    exige(str(pk.get("versao_contrato")) == VERSAO_CONTRATO, "VERSAO_CONTRATO",
          f"esperado {VERSAO_CONTRATO}, veio {pk.get('versao_contrato')}")
    exige(isinstance(pk.get("id"), str) and pk["id"].strip(), "CAMPO_OBRIGATORIO", "id")
    exige(isinstance(pk.get("versao"), int), "CAMPO_OBRIGATORIO", "versao (inteiro)")
    r = pk.get("roteiro") or {}
    exige(isinstance(r.get("texto_narracao"), str) and r["texto_narracao"].strip(), "CAMPO_OBRIGATORIO",
          "roteiro.texto_narracao")
    n = pk["narracao"]
    exige(n["motor"] in ("kokoro", "arquivo"), "NARRACAO_MOTOR", "narracao.motor deve ser kokoro ou arquivo")
    exige(n["motor"] != "arquivo" or n.get("arquivo"), "NARRACAO_ARQUIVO", "narracao.arquivo ausente")
    exige("microsoft" not in json.dumps(n).lower() and "azure" not in json.dumps(n).lower(), "VOZ_PROIBIDA",
          "serviços de voz da Microsoft não são usados neste projeto (AGENTS.md)")
    v = pk["visual"]
    exige(isinstance(v.get("cena"), str), "CAMPO_OBRIGATORIO", "visual.cena (script Blender do episódio)")
    exige(Path(pk["_base"], v["cena"]).exists(), "CENA_INEXISTENTE", v["cena"])
    exige(len(v["resolucao"]) == 2 and v["resolucao"][0] * 16 == v["resolucao"][1] * 9, "FORMATO",
          "resolução precisa ser 9:16")
    prod = pk.get("produto") or {}
    for af in prod.get("afirmacoes", []):
        exige(af.get("fontes"), "AFIRMACAO_SEM_FONTE", f"afirmação sem fonte: {af.get('texto')}")
    texto = r["texto_narracao"].lower()
    for campo in ("preco", "preço", "link"):
        exige(not prod.get(campo), "PRODUTO_CAMPO_PROIBIDO",
              f"produto.{campo}: preço e link entram só na etapa de publicação, com aprovação")
    exige("http" not in texto, "LINK_NO_ROTEIRO", "links não entram na narração")
    m = pk["montagem"]
    exige(m["backend"] in ("ffmpeg", "filmcraft"), "MONTAGEM_BACKEND", m["backend"])
    return True


def caminho(pk, rel):
    """Resolve um caminho relativo ao arquivo do pacote."""
    p = Path(rel)
    return p if p.is_absolute() else Path(pk["_base"]) / p
