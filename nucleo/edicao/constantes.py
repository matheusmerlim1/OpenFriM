"""Constantes do modelador (apoios, inserção, materiais padrão, links) e numeração de nós/barras."""
from __future__ import annotations
import re


FORMAS = {"I": "I/Wide Flange", "C": "Channel", "Pipe": "Pipe"}


REL_I = ("PI", "V2I", "V3I", "TI", "M2I", "M3I")


REL_J = ("PJ", "V2J", "V3J", "TJ", "M2J", "M3J")


APOIOS = {"Livre": (False,) * 6, "Engaste": (True,) * 6, "Rótula (fixo)": (True, True, True, False, False, False),
          "Garfo (U1 U2 U3 R1)": (True, True, True, True, False, False),
          "Rolete Z": (False, False, True, False, False, False)}


# pontos de inserção do SAP2000 (cardinal points) — como o "Localizar perfil" do Membro estrutural do SOLIDWORKS
INSERCAO = {"Centroide": 10, "Topo (meio)": 8, "Base (meio)": 2, "Base esquerda": 1, "Base direita": 3,
            "Meio esquerda": 4, "Centro da caixa": 5, "Meio direita": 6, "Topo esquerda": 7, "Topo direita": 9,
            "Centro de cisalhamento": 11}


NOME_INSERCAO = {v: k for k, v in INSERCAO.items()}


MATERIAIS_PADRAO = {
    "A36": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=250.0, Fu=400.0),
    "A572Gr50": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=345.0, Fu=450.0),
    "A992Fy50": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=345.0, Fu=450.0),
    "A53GrB": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=240.0, Fu=415.0),
    "A500GrB": dict(E=200000.0, nu=0.3, gama=7.849e-5, Fy=290.0, Fu=400.0),
}


def _proximo(d: dict) -> int:
    return max(d, default=0) + 1


TIPOS_LINK = {"Rígido": [True] * 6,                                       # peça presa: transmite forças e momentos
              "Rotulado": [True, True, True, True, None, None]}           # transmite forças e torção; gira livre (R2, R3)


NOMES_PROP_LINK = {"Rígido": "LINK_RIGIDO", "Rotulado": "LINK_ROTULADO"}


# geometria do perfil só do programa (tabela própria, JSON); "Desenho" = perfil desenhado (22/dez)
GEOMETRIA = ("Editado", "Contorno", "Composto", "CompostoDados", "Desenho", "Concreto")   # Concreto: armadura


TIPOS_COMBO = {"Linear Add": "Soma linear", "Envelope": "Envoltória", "Absolute Add": "Soma dos absolutos",
               "SRSS": "SRSS (raiz da soma dos quadrados)"}


MAX_CASOS = 256


PADRAO_CASO = re.compile(r"^L\d+$")
