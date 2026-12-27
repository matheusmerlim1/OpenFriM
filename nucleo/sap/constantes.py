"""Constantes do conversor SAP2000: unidades, direções, graus de liberdade e links."""
from __future__ import annotations
import math

import numpy as np

SAP_PARA_MASTAN = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])
GRAVIDADE = np.array([0.0, 0.0, -1.0])
SINAL_ABAS_U = -1.0  # centroide do U do centro da caixa para o dorso (−3), como o desenho (perfil_3d) e o SOLIDWORKS;
#                     o .$2k vai/vem na convenção do SAP2000 (nucleo/sap/convencao_insercao) — 19/dez
DIRECOES = {"Gravity": GRAVIDADE, "X": np.array([1.0, 0, 0]), "Y": np.array([0, 1.0, 0]), "Z": np.array([0, 0, 1.0])}
FORCA = {"N": 1.0, "KN": 1e3, "KGF": 9.80665, "TONF": 9806.65, "LB": 4.4482216152605, "KIP": 4448.2216152605}
COMPRIMENTO = {"MM": 1.0, "CM": 10.0, "M": 1000.0, "IN": 25.4, "FT": 304.8, "MICRON": 1e-3}
MODS = ("AMod", "A2Mod", "A3Mod", "JMod", "I2Mod", "I3Mod", "MMod", "WMod")
# os mesmos na tabela FRAME PROPERTY MODIFIERS do SAP2000 (a de seção usa os nomes de MODS): com os de MODS o SAP2000
# só lia AMod e JMod da barra e a leitura perdia I22/I33/AS2/AS3/massa/peso de um .$2k do SAP2000 (25/dez)
MODS_BARRA_SAP = ("AMod", "AS2Mod", "AS3Mod", "JMod", "I22Mod", "I33Mod", "MassMod", "WeightMod")
G_SAP = 9806.65                     # mm/s² (o SAP2000 converte carga em massa com esta g)
ACEL = "@acel:"                     # caso de aceleração: ("@acel:UX", aceleração em mm/s²)
GDL = ("U1", "U2", "U3", "R1", "R2", "R3")
LINK_NULO = 1e-3
LINK_FATOR = 1000.0             # link com comprimento = barra rigido_fator × LINK_FATOR mais rígida que a maior          # mm: link mais curto que isso = comprimento nulo (dois nós no mesmo lugar)
FORMAS_VERIFICADAS = ("I/Wide Flange", "Channel", "Pipe")
SO_AISC360 = ("Tee", "Rectangular", "Circle", "Double Channel")    # verificadas só pela AISC 360 (erros-33)
# GDL do link de comprimento nulo (eixos locais padrão do SAP2000: 1 = +Z, 2 = +X, 3 = +Y) → GDL MASTAN2
# (X, Y = Z do SAP, Z = −Y do SAP; RX, RY = RZ do SAP, RZ = −RY do SAP)
_GDL_NULO_MASTAN = (1, 0, 2, 4, 3, 5)


def cruz(a, b) -> np.ndarray:
    """Produto vetorial de dois vetores 3D — a mesma conta do np.cross, sem o custo de chamada (laços por barra)."""
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


SENO_VERTICAL = 1e-3            # SAP2000 (CSI Analysis Reference, Frame/Shell "Default Orientation"): elemento vertical
#                                 (barra) ou horizontal (área) se o seno do ângulo com Z for menor que 10⁻³


def eixo2_padrao(x1) -> np.ndarray:
    """Eixo local 2 padrão (antes do ângulo) de uma barra com eixo 1 = x1 unitário, como o SAP2000: barra vertical
    (sen(x1, Z) < 10⁻³) → +X global; demais → projeção de +Z perpendicular a x1 (2 "para cima"). A tolerância é a do
    SAP2000: com 1 − cos < 10⁻⁶ (sen < 1,4·10⁻³), usada antes de 22/dez, uma coluna inclinada de sen = 1,06·10⁻³ era
    vertical aqui e não no SAP2000 → V2/M2 daqui = V3/M3 do SAP2000 (comparação num modelo real, 22/dez)."""
    if math.hypot(float(x1[0]), float(x1[1])) < SENO_VERTICAL:
        return np.array([1.0, 0, 0])
    z = np.array([0, 0, 1.0])
    e2 = z - float(z @ x1) * x1
    return e2 / np.linalg.norm(e2)
