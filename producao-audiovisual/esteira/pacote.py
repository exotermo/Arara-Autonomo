"""Leitura e validação mínima do pacote de episódio (contrato proposto v0.1).

Sem dependências externas: confere campos obrigatórios, tipos e regras de conteúdo
(produto sem afirmações sem fonte, palavrões só se listados, etc.). O esquema
completo e comentado está em producao-audiovisual/contrato/pacote.schema.json.
"""
import json
from pathlib import Path

VERSAO_CONTRATO = "0.3"
VERSOES_ACEITAS = ("0.1", "0.2", "0.3")
VOZES_FALA = ("narrador", "personagem")

PADROES = {
    "narracao": {"motor": "kokoro", "voz": "pm_santa", "velocidade": 1.0, "idioma": "pt-br", "pronuncia": {},
                 "pausas": [], "arquivo": None, "vozes": None},
    "censura": {"palavras": [], "estilo": "bipe", "bipe": {"modo": "parcial", "de": 0.28, "ate": 0.55, "db": -16.0}},
    "audio": {"lufs": -16.0, "efeitos": [], "estouro": [], "ganho_voz_db": 0.0},
    "visual": {"resolucao": [720, 1280], "fps": 24, "amostras": 48, "atraso": 0.35, "cauda": 0.9,
               "quadros_teste": []},
    "legendas": {"max_car": 15, "base_frac": 0.8, "fonte": "Noto Sans Black", "blocos": None},
    "montagem": {"backend": "ffmpeg", "projeto_filmcraft": False, "destaque_filmcraft": "graficos"},
    "saida": {"diretorio": "saida", "manter_quadros": False, "manter_placa": True},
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
    exige(str(pk.get("versao_contrato")) in VERSOES_ACEITAS, "VERSAO_CONTRATO",
          f"esperado {' ou '.join(VERSOES_ACEITAS)}, veio {pk.get('versao_contrato')}")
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
    for pz in n.get("pausas") or []:
        exige(isinstance(pz.get("apos"), str) and 0 < float(pz.get("segundos", 0)) <= 5, "PAUSA_INVALIDA",
              f"pausa precisa de 'apos' e 0 < segundos <= 5: {pz}")
    b = pk["censura"].get("bipe") or {}
    exige(b.get("modo", "parcial") in ("parcial", "inteiro"), "BIPE_MODO", "censura.bipe.modo: parcial|inteiro")
    exige(0 <= b.get("de", 0.28) < b.get("ate", 0.55) <= 1, "BIPE_FAIXA", "censura.bipe: 0 <= de < ate <= 1")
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
    fl = falas(pk)
    if fl is not None:
        exige(n["motor"] == "kokoro", "NARRACAO_MOTOR", "duas vozes exigem narracao.motor kokoro")
        exige(" ".join(f["texto"] for f in fl) == " ".join(r["texto_narracao"].split()), "FALAS_DIVERGEM",
              "roteiro.beats[].trecho precisa reproduzir roteiro.texto_narracao")
    m = pk["montagem"]
    exige(m["backend"] in ("ffmpeg", "filmcraft"), "MONTAGEM_BACKEND", m["backend"])
    exige(m.get("destaque_filmcraft", "graficos") in ("graficos", "bloco"), "MONTAGEM_DESTAQUE",
          m.get("destaque_filmcraft"))
    return True


def elenco(pk):
    """Atores do pacote (motor 2.5D, marco 122): [{quem, nome, pasta, altura_m}]; `quem` também identifica quem fala nos beats."""
    return [a for a in ((pk.get("elenco") or {}).get("atores") or []) if isinstance(a, dict) and isinstance(a.get("quem"), str)]


def falas(pk):
    """Falas com voz (contrato 0.3): [{quem, texto, voz}] se todos os beats têm quem e trecho; senão None.
    `quem` é narrador, personagem ou, com `elenco.atores`, o identificador de um dos atores."""
    beats = (pk.get("roteiro") or {}).get("beats") or []
    validos = set(VOZES_FALA) | {a["quem"] for a in elenco(pk)}
    if not beats or not all(b.get("quem") in validos and isinstance(b.get("trecho"), str) for b in beats):
        return None
    n = pk["narracao"]
    vozes = n.get("vozes") or {}
    return [{"quem": b["quem"], "texto": " ".join(b["trecho"].split()), "voz": vozes.get(b["quem"]) or n["voz"]}
            for b in beats]


def caminho(pk, rel):
    """Resolve um caminho relativo ao arquivo do pacote."""
    p = Path(rel)
    return p if p.is_absolute() else Path(pk["_base"]) / p


def rotulos(pk):
    """Rótulos de quem fala nas legendas (contrato 0.3, duas vozes): {"narrador": "Narrador", "personagem": nome}.
    None em pacotes de voz única. O nome sai de legendas.rotulos, senão do apelido do roteiro."""
    if not falas(pk):
        return None
    leg = pk.get("legendas", {}).get("rotulos") or {}
    apelido = (pk.get("roteiro", {}).get("apelido") or {})
    nome = apelido.get("nome") if isinstance(apelido, dict) else apelido
    out = {"narrador": leg.get("narrador", "Narrador"), "personagem": leg.get("personagem") or nome or "Personagem"}
    for a in elenco(pk):
        out[a["quem"]] = leg.get(a["quem"]) or a.get("nome") or a["quem"]
    return out

