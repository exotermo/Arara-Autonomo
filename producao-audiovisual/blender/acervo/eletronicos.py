"""Eletrônicos genéricos, sem marca: celular, tomada, carregador, cabo enrolado."""
import math

from estudio import objetos
from types import SimpleNamespace

from .registro import ativo


@ativo("celular", "eletronicos", "Celular genérico 8,5 x 17 cm, capinha coral; tela com ícone de bateria "
       "('baixa' vermelha ou 'carregando' verde). deitado=True: tela para cima, apoiado na mesa.",
       (0.085, 0.17, 0.012), params={"estado": "baixa", "deitado": True, "luz_tela": True})
def celular(M, estado="baixa", deitado=True, luz_tela=True):
    c = objetos.Celular(M, SimpleNamespace(F=lambda t: 1 + round(t * 24)), luz_tela=luz_tela)
    c.estado(1, estado)
    if deitado:
        c.raiz.rotation_euler = (math.radians(-90), 0, 0)
        c.raiz.location = (0, 0, c.E / 2)
    else:
        c.raiz.location = (0, 0, c.H / 2)


@ativo("tomada", "eletronicos", "Tomada de parede genérica (espelho branco, dois furos). Face para −Y: encoste a origem "
       "na parede e gire com rot.", (0.08, 0.01, 0.12))
def tomada(M):
    objetos.tomada(M, (0, 0, 0), normal=(0, -1, 0))


@ativo("carregador", "eletronicos", "Fonte de tomada branca com pinos; origem na face dos pinos (−Y).",
       (0.042, 0.05, 0.042), ancoras={"saida_cabo": (0, 0.046, 0)})
def carregador(M):
    objetos.carregador(M)


@ativo("cabo_enrolado", "eletronicos", "Cabo trançado turquesa enrolado em espiral (plano de produto).",
       (0.15, 0.15, 0.01), params={"raio": 0.07, "voltas": 6, "plana": True})
def cabo_enrolado(M, raio=0.07, voltas=6, plana=True):
    objetos.cabo_enrolado(M, objetos.mat_trancado(), (0, 0, 0), raio=raio, voltas=voltas, plana=plana)
