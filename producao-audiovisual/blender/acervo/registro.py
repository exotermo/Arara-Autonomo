"""Registro de ativos, construção agrupada e montagem de cenário a partir de uma especificação pequena."""
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import bpy
from mathutils import Vector

from estudio.base import empty

REGISTRO = {}


@dataclass
class Ativo:
    nome: str
    categoria: str
    descricao: str
    dims: tuple                      # (largura x, profundidade y, altura z) aproximadas, em metros
    ancoras: dict = field(default_factory=dict)
    params: dict = field(default_factory=dict)   # parâmetro -> valor padrão (documentação)
    fn: object = None

    def resumo(self):
        return {"nome": self.nome, "categoria": self.categoria, "descricao": self.descricao,
                "dims": [round(v, 3) for v in self.dims],
                "ancoras": {k: [round(c, 3) for c in v] for k, v in self.ancoras.items()},
                "params": self.params}


def ativo(nome, categoria, descricao, dims, ancoras=None, params=None):
    """Decorador: registra fn(M, **params) -> None | dict de âncoras calculadas."""
    def deco(fn):
        if nome in REGISTRO:
            raise ValueError(f"ativo duplicado: {nome}")
        REGISTRO[nome] = Ativo(nome, categoria, descricao, tuple(dims), dict(ancoras or {}), dict(params or {}), fn)
        return fn
    return deco


def construir(nome, M, pos=(0, 0, 0), rot_z=0.0, nome_inst=None, **params):
    """Constrói o ativo em volta da origem, agrupa sob `ativo_<inst>` e posiciona o grupo."""
    if nome not in REGISTRO:
        raise KeyError(f"ativo desconhecido: {nome} (ver acervo/catalogo.json)")
    a = REGISTRO[nome]
    desconhecidos = set(params) - set(a.params)
    if desconhecidos:
        raise TypeError(f"{nome}: parâmetros desconhecidos {sorted(desconhecidos)}")
    antes = {o.name for o in bpy.data.objects}
    raiz = empty(f"ativo_{nome_inst or nome}")
    ancoras = a.fn(M, **params) or {}
    for o in bpy.data.objects:
        if o.name not in antes and o is not raiz and o.parent is None:
            o.parent = raiz
    raiz.location = Vector(pos)
    raiz.rotation_euler = (0, 0, math.radians(rot_z))
    raiz["ativo"] = nome
    raiz["ancoras"] = {k: list(v) for k, v in {**a.ancoras, **ancoras}.items()}
    bpy.context.view_layer.update()
    return raiz


def ancora(raiz, nome):
    """Posição no mundo de uma âncora de um ativo já construído."""
    anc = raiz.get("ancoras") or {}
    if nome not in anc:
        raise KeyError(f"{raiz.name}: âncora '{nome}' inexistente; há {sorted(anc.keys())}")
    return raiz.matrix_world @ Vector(tuple(anc[nome]))


def montar_cenario(spec, M):
    """spec (dict ou caminho .json):
        {"comodo": {"ativo": "quarto_noite", "params": {...}},          # opcional
         "objetos": [{"ativo": "cama_solteiro", "nome": "cama", "pos": [x, y, z], "rot": graus_z, "params": {...}},
                     {"ativo": "abajur", "sobre": "criado.tampo", "deslocar": [dx, dy, dz]}]}
    `sobre` = "<nome da instância>.<âncora>": a base do objeto vai para a âncora (+ deslocar).
    Só os ativos citados são construídos. Devolve {nome_instancia: raiz}."""
    if isinstance(spec, (str, Path)):
        spec = json.loads(Path(spec).read_text(encoding="utf-8"))
    feitos = {}
    if spec.get("comodo"):
        c = spec["comodo"]
        feitos["comodo"] = construir(c["ativo"], M, nome_inst=c.get("nome", "comodo"), **c.get("params", {}))
    for item in spec.get("objetos", []):
        inst = item.get("nome") or item["ativo"]
        if inst in feitos:
            raise ValueError(f"instância duplicada: {inst} (use 'nome')")
        pos = Vector(item.get("pos", (0, 0, 0)))
        if item.get("sobre"):
            base, _, anc = item["sobre"].partition(".")
            if base not in feitos:
                raise KeyError(f"'{inst}' está sobre '{base}', que ainda não foi construído (ordem da lista)")
            pos = ancora(feitos[base], anc) + pos
        pos += Vector(item.get("deslocar", (0, 0, 0)))
        feitos[inst] = construir(item["ativo"], M, pos=pos, rot_z=item.get("rot", 0.0), nome_inst=inst,
                                 **item.get("params", {}))
    return feitos
