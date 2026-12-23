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


# materiais padrão = os do SAP2000 (o SAP é a referência): valores em unidades US convertidos pelo próprio SAP
# (.$2k do SAP: A36 UnitWeight = 76,9729 kN/m³, UnitMass = 7,849 t/m³, E1 = 29 000 ksi, Fy = 36 ksi, Fu = 58 ksi)
KSI = 6.894758                                   # MPa (fator do .$2k: Fy = 248 211,28 kN/m² para 36 ksi)
E_SAP = 199947.9788                              # MPa (29 000 ksi, como o SAP grava)
GAMA_SAP = 7.69729e-5                            # N/mm³ (76,9729 kN/m³ = 7 849 kg/m³ × g)


def _sap(fy_ksi, fu_ksi):
    return dict(E=E_SAP, nu=0.3, gama=GAMA_SAP, Fy=round(fy_ksi * KSI, 4), Fu=round(fu_ksi * KSI, 4))


MATERIAIS_PADRAO = {
    "A36": _sap(36, 58),
    "A572Gr50": _sap(50, 65),
    "A992Fy50": _sap(50, 65),
    "A53GrB": _sap(35, 60),
    "A500GrB": _sap(42, 58),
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
