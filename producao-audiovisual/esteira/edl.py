"""Lista de decisões de edição (EDL) do editor de vídeo (marco 093).

A EDL é só dados: uma lista de itens com `tipo` de uma lista fixa e números dentro de limites. Nada que o usuário
escreve vira filtro do ffmpeg (o texto de `texto` vai para um arquivo e passa por `textfile`). Todos os tempos estão na
linha do tempo ORIGINAL do vídeo (em segundos); o motor converte para a linha editada depois de aplicar cortes e velocidade.

Formato:
  {"versao": 1, "itens": [
     {"id": "a1", "tipo": "corte", "de": 4.0, "ate": 5.2},
     {"id": "a2", "tipo": "velocidade", "de": 8, "ate": 10, "fator": 1.5},
     {"id": "a3", "tipo": "zoom", "de": 2, "ate": 3.5, "intensidade": 1.25},
     {"id": "a4", "tipo": "tremida", "de": 6, "ate": 6.6, "forca": 3},
     {"id": "a5", "tipo": "flash", "em": 7.0, "dur": 0.12},
     {"id": "a6", "tipo": "musica", "faixa": "lofi-01", "inicio": 0, "fim": null, "ganho_db": -18, "ducking": true},
     {"id": "a7", "tipo": "sfx", "efeito": "impacto", "em": 7.0, "ganho_db": -6},
     {"id": "a8", "tipo": "texto", "texto": "ESPERA...", "de": 0, "ate": 2.5, "pos": "topo", "tamanho": 80},
     {"id": "a9", "tipo": "legenda_estilo", "ligada": false}]}
"""
import hashlib
import json
import re

MAX_ITENS = 200
EFEITOS = ("impacto", "ploc", "bonk", "boing", "whoosh")
POSICOES = {"topo": 0.14, "centro": 0.5, "base": 0.72}
TIPOS = ("corte", "velocidade", "zoom", "tremida", "flash", "musica", "sfx", "texto", "legenda_estilo", "legenda_texto")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
FAIXA_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,59}$")
LIMITE_TIPO = {"zoom": 30, "tremida": 20, "flash": 30, "sfx": 60, "texto": 20, "corte": 40, "velocidade": 20, "legenda_texto": 120}
MIN_SAIDA_S = 5.0          # o vídeo editado precisa ter pelo menos isto
MAX_REMOVIDO = 0.6         # cortes não podem tirar mais de 60 % do vídeo


class ErroEDL(ValueError):
    def __init__(self, problemas):
        self.problemas = problemas if isinstance(problemas, list) else [problemas]
        super().__init__("; ".join(self.problemas))


def _num(item, campo, ini, fim, problemas, obrigatorio=True, padrao=None):
    v = item.get(campo, padrao)
    if v is None:
        if obrigatorio:
            problemas.append(f"{item.get('id', '?')}: falta '{campo}'")
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        problemas.append(f"{item.get('id', '?')}: '{campo}' precisa ser número")
        return None
    if not ini <= v <= fim:
        problemas.append(f"{item.get('id', '?')}: '{campo}' fora de {ini}..{fim}")
        return None
    return float(v)


def _intervalo(item, duracao, problemas, minimo=0.1, campo_de="de", campo_ate="ate"):
    de = _num(item, campo_de, 0, duracao, problemas)
    ate = _num(item, campo_ate, 0, duracao, problemas)
    if de is not None and ate is not None and ate - de < minimo:
        problemas.append(f"{item.get('id', '?')}: intervalo menor que {minimo}s")
        return None
    return (de, ate) if de is not None and ate is not None else None


def _sobrepoe(lista, rotulo, problemas):
    lista = sorted(lista)
    for (a0, a1, ia), (b0, b1, ib) in zip(lista, lista[1:]):
        if b0 < a1 - 1e-6:
            problemas.append(f"{rotulo} {ia} e {ib} se sobrepõem")


def validar(edl, duracao, faixas=None):
    """Valida e normaliza. Devolve {"versao": 1, "itens": [...]} ordenado; levanta ErroEDL com TODOS os problemas.
    `faixas`: ids de música aceitos (catálogo); None = não confere."""
    problemas = []
    if not isinstance(edl, dict) or edl.get("versao") != 1 or not isinstance(edl.get("itens"), list):
        raise ErroEDL("EDL precisa ser {'versao': 1, 'itens': [...]}")
    itens = edl["itens"]
    if len(itens) > MAX_ITENS:
        raise ErroEDL(f"no máximo {MAX_ITENS} itens")
    ids, saida, cortes, vels, musicas = set(), [], [], [], 0
    ligada = None
    blocos_vistos = set()
    for bruto in itens:
        if not isinstance(bruto, dict):
            problemas.append("item não é objeto")
            continue
        iid, tipo = bruto.get("id"), bruto.get("tipo")
        if not isinstance(iid, str) or not ID_RE.match(iid):
            problemas.append(f"id inválido: {str(iid)[:20]!r}")
            continue
        if iid in ids:
            problemas.append(f"id repetido: {iid}")
            continue
        ids.add(iid)
        if tipo not in TIPOS:
            problemas.append(f"{iid}: tipo desconhecido")
            continue
        it = {"id": iid, "tipo": tipo}
        if tipo == "corte":
            iv = _intervalo(bruto, duracao, problemas, 0.2)
            if iv:
                it.update(de=iv[0], ate=iv[1]); cortes.append((iv[0], iv[1], iid))
        elif tipo == "velocidade":
            iv = _intervalo(bruto, duracao, problemas, 0.3)
            f = _num(bruto, "fator", 0.5, 2.0, problemas)
            if iv and f is not None:
                it.update(de=iv[0], ate=iv[1], fator=f); vels.append((iv[0], iv[1], iid))
        elif tipo == "zoom":
            iv = _intervalo(bruto, duracao, problemas, 0.3)
            k = _num(bruto, "intensidade", 1.05, 1.8, problemas)
            if iv and k is not None:
                it.update(de=iv[0], ate=iv[1], intensidade=k)
        elif tipo == "tremida":
            iv = _intervalo(bruto, duracao, problemas, 0.1)
            f = _num(bruto, "forca", 1, 10, problemas)
            if iv and f is not None and iv[1] - iv[0] <= 5:
                it.update(de=iv[0], ate=iv[1], forca=f)
            elif iv and f is not None:
                problemas.append(f"{iid}: tremida no máximo 5 s")
        elif tipo == "flash":
            em = _num(bruto, "em", 0, duracao, problemas)
            d = _num(bruto, "dur", 0.04, 0.5, problemas, False, 0.12)
            if em is not None and d is not None:
                it.update(em=em, dur=d)
        elif tipo == "sfx":
            em = _num(bruto, "em", 0, duracao, problemas)
            g = _num(bruto, "ganho_db", -30, 6, problemas, False, -6)
            if bruto.get("efeito") not in EFEITOS:
                problemas.append(f"{iid}: efeito desconhecido")
            elif em is not None and g is not None:
                it.update(efeito=bruto["efeito"], em=em, ganho_db=g)
        elif tipo == "musica":
            musicas += 1
            faixa = bruto.get("faixa")
            if not isinstance(faixa, str) or not FAIXA_RE.match(faixa):
                problemas.append(f"{iid}: faixa inválida")
            elif faixas is not None and faixa not in faixas:
                problemas.append(f"{iid}: faixa fora do catálogo")
            ini = _num(bruto, "inicio", 0, duracao, problemas, False, 0)
            fim = bruto.get("fim")
            if fim is not None:
                fim = _num(bruto, "fim", 0, duracao, problemas)
            g = _num(bruto, "ganho_db", -40, 0, problemas, False, -18)
            dk = bruto.get("ducking", True)
            if not isinstance(dk, bool):
                problemas.append(f"{iid}: 'ducking' precisa ser verdadeiro ou falso")
            if ini is not None and (fim is None or fim - ini >= 1) and g is not None and isinstance(faixa, str):
                it.update(faixa=faixa, inicio=ini, fim=fim, ganho_db=g, ducking=bool(dk))
            elif ini is not None and fim is not None:
                problemas.append(f"{iid}: música com menos de 1 s")
        elif tipo == "texto":
            iv = _intervalo(bruto, duracao, problemas, 0.3)
            t = bruto.get("texto")
            if not isinstance(t, str) or not (1 <= len(t.strip()) <= 60) or not t.isprintable():
                problemas.append(f"{iid}: texto de 1 a 60 caracteres imprimíveis")
            pos = bruto.get("pos", "topo")
            if pos not in POSICOES:
                problemas.append(f"{iid}: posição desconhecida")
            tam = _num(bruto, "tamanho", 30, 140, problemas, False, 80)
            if iv and isinstance(t, str) and pos in POSICOES and tam is not None and 1 <= len(t.strip()) <= 60 and t.isprintable():
                it.update(de=iv[0], ate=iv[1], texto=t.strip(), pos=pos, tamanho=tam)
        elif tipo == "legenda_estilo":
            if not isinstance(bruto.get("ligada"), bool):
                problemas.append(f"{iid}: 'ligada' precisa ser verdadeiro ou falso")
            elif ligada is not None:
                problemas.append(f"{iid}: só um item legenda_estilo")
            else:
                ligada = bruto["ligada"]; it["ligada"] = ligada
        elif tipo == "legenda_texto":
            b = bruto.get("bloco")
            t = bruto.get("texto")
            if isinstance(b, bool) or not isinstance(b, int) or not 0 <= b < 400:
                problemas.append(f"{iid}: 'bloco' precisa ser um inteiro de 0 a 399")
            elif b in blocos_vistos:
                problemas.append(f"{iid}: o bloco {b} já tem texto trocado")
            if not isinstance(t, str) or not (1 <= len(t.strip()) <= 120) or not t.isprintable() or any(c in t for c in "{}\\"):
                problemas.append(f"{iid}: texto de 1 a 120 caracteres imprimíveis, sem chaves nem barra invertida")
            if isinstance(b, int) and not isinstance(b, bool) and 0 <= b < 400 and b not in blocos_vistos and isinstance(t, str) \
                    and 1 <= len(t.strip()) <= 120 and t.isprintable() and not any(c in t for c in "{}\\"):
                blocos_vistos.add(b)
                it.update(bloco=b, texto=" ".join(t.split()))
        if len(it) > 2:
            saida.append(it)
    _sobrepoe(cortes, "cortes", problemas)
    _sobrepoe(vels, "velocidades", problemas)
    for v0, v1, iv in vels:
        for c0, c1, ic in cortes:
            if v0 < c1 and c0 < v1:
                problemas.append(f"velocidade {iv} se sobrepõe ao corte {ic}")
    for tipo, lim in LIMITE_TIPO.items():
        if sum(1 for x in saida if x["tipo"] == tipo) > lim:
            problemas.append(f"no máximo {lim} itens do tipo {tipo}")
    removido = sum(b - a for a, b, _ in cortes)
    if duracao and removido > MAX_REMOVIDO * duracao:
        problemas.append("os cortes removem mais de 60% do vídeo")
    if musicas > 1:
        problemas.append("só uma música por vídeo")
    if duracao and duracao - removido < MIN_SAIDA_S:
        problemas.append(f"o vídeo editado precisa ter pelo menos {MIN_SAIDA_S:.0f} s")
    if problemas:
        raise ErroEDL(problemas)
    ordem = {t: i for i, t in enumerate(TIPOS)}
    saida.sort(key=lambda x: (ordem[x["tipo"]], x.get("de", x.get("em", x.get("inicio", 0))), x["id"]))
    return {"versao": 1, "itens": saida}


def hash_edl(edl):
    """Identidade da EDL normalizada: a mesma edição sempre dá o mesmo hash (base da idempotência)."""
    return hashlib.sha256(json.dumps(edl, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def segmentos(edl, duracao):
    """Mapa de tempo: lista de (origem_ini, origem_fim, fator) cobrindo o que SOBRA do vídeo, em ordem.
    A saída de cada segmento dura (fim - ini) / fator."""
    cortes = sorted((i["de"], i["ate"]) for i in edl["itens"] if i["tipo"] == "corte")
    vels = sorted((i["de"], i["ate"], i["fator"]) for i in edl["itens"] if i["tipo"] == "velocidade")
    pontos = {0.0, float(duracao)}
    for a, b in cortes:
        pontos |= {a, b}
    for a, b, _ in vels:
        pontos |= {a, b}
    pontos = sorted(p for p in pontos if 0 <= p <= duracao)
    seg = []
    for a, b in zip(pontos, pontos[1:]):
        if b - a < 1e-6:
            continue
        meio = (a + b) / 2
        if any(c0 <= meio < c1 for c0, c1 in cortes):
            continue
        f = next((f for v0, v1, f in vels if v0 <= meio < v1), 1.0)
        seg.append((a, b, f))
    return seg


def mapear(t, seg):
    """Tempo original -> tempo editado; None se cair num trecho cortado."""
    acc = 0.0
    for a, b, f in seg:
        if a - 1e-9 <= t < b - 1e-9:
            return acc + (t - a) / f
        acc += (b - a) / f
    if seg and abs(t - seg[-1][1]) < 1e-6:
        return acc
    return None


def mapear_intervalo(t0, t1, seg):
    """Parte visível de [t0, t1] depois dos cortes, como (ini, fim) editados; None se sumiu."""
    acc, ini, fim = 0.0, None, None
    for a, b, f in seg:
        lo, hi = max(a, t0), min(b, t1)
        if hi - lo > 1e-6:
            s, e = acc + (lo - a) / f, acc + (hi - a) / f
            ini = s if ini is None else ini
            fim = e
        acc += (b - a) / f
    return (ini, fim) if ini is not None and fim - ini > 1e-3 else None


def duracao_editada(seg):
    return sum((b - a) / f for a, b, f in seg)
