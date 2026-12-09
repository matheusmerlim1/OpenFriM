"""Modelo neutro de pórtico espacial (independe de MASTAN2 ou SAP2000).

Convenção de eixos locais = MASTAN2: x' ao longo da barra (i→j), y' e z' principais;
Izz = inércia em torno de z' (flexão forte quando a alma está em y'). No SAP2000 o eixo 2
corresponde a y' e o 3 a z' (M3 = Mz', M2 = My').
O modelo não carrega unidade: usa a do arquivo de origem (ex.: kip, in) — `unidades` só documenta.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

GDL = ("UX", "UY", "UZ", "RX", "RY", "RZ")


@dataclass
class No:
    id: int
    x: float
    y: float
    z: float
    restricao: tuple[bool, ...] = (False,) * 6        # True = GDL restringido
    recalque: tuple[float, ...] = (0.0,) * 6          # deslocamento prescrito nos GDL restringidos
    carga: tuple[float, ...] = (0.0,) * 6             # Fx Fy Fz Mx My Mz (globais)


@dataclass
class Secao:
    id: int
    nome: str
    A: float
    Izz: float
    Iyy: float
    J: float
    Cw: float
    Zzz: float
    Zyy: float
    Ayy: float = np.inf                                 # área de cisalhamento (inf = sem deformação por cortante)
    Azz: float = np.inf
    ysc: float = 0.0                                    # centro de cisalhamento
    zsc: float = 0.0
    sup_escoamento: tuple[float, float, float] = (1.0, 1.0, 1.0)   # P/Py, Mz/Mpz, My/Mpy máximos


@dataclass
class Material:
    id: int
    nome: str
    E: float
    nu: float
    Fy: float
    peso: float = 0.0

    @property
    def G(self) -> float:
        return self.E / (2 * (1 + self.nu))


@dataclass
class Ligacao:
    """Ligação de extremidade da barra (MASTAN2 'Connections')."""
    kz: float = np.inf          # rigidez à rotação em torno de z' (inf = rígida, 0 = rótula)
    ky: float = np.inf
    mpz: float = np.inf         # capacidade (rótula plástica na ligação)
    mpy: float = np.inf
    empenamento_restrito: bool = False

    @property
    def rotulada(self) -> bool:
        return self.kz == 0 and self.ky == 0


@dataclass
class Barra:
    id: int
    ni: int
    nj: int
    secao: int
    material: int
    beta: float = 0.0                                   # rotação da seção (rad)
    eixo_y: tuple[float, float, float] | None = None    # cossenos do eixo local y' (MASTAN2 col. 8–10)
    lig_i: Ligacao = field(default_factory=Ligacao)
    lig_j: Ligacao = field(default_factory=Ligacao)
    carga_unif: tuple[float, float, float] = (0.0, 0.0, 0.0)   # wx wy wz locais
    temperatura: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)  # dT, grad y', grad z', alfa


@dataclass
class Resultados:
    """Resultados de UMA análise (uma combinação/um passo)."""
    tipo: str                                  # '1a-elastica', '2a-elastica', '1a-inelastica', '2a-inelastica', 'flambagem-elastica'…
    fator_carga: float | None = None           # fator aplicado no último passo (não linear) ou autovalor (flambagem)
    desloc: np.ndarray | None = None           # (n_nos, 6) globais
    reacoes: np.ndarray | None = None          # (n_nos, 6) globais
    esforcos: np.ndarray | None = None         # (n_barras, 12) locais: P Vy Vz T My Mz no nó i, idem no j (convenção MASTAN2)
    bimomento: np.ndarray | None = None        # (n_barras, 2)
    escoou: np.ndarray | None = None           # (n_barras, 2) bool — rótula plástica em i/j (inelástica)


@dataclass
class Modelo:
    titulo: str = ""
    unidades: str = ""                          # ex. "kip, in" — informativo
    nos: list[No] = field(default_factory=list)
    barras: list[Barra] = field(default_factory=list)
    secoes: list[Secao] = field(default_factory=list)
    materiais: list[Material] = field(default_factory=list)
    resultados: list[Resultados] = field(default_factory=list)
    origem: str = ""
    # GDL iguais entre dois nós no mesmo lugar (link de comprimento nulo que não prende tudo):
    # [(nó retido, nó vinculado, 6 bool nos eixos globais X Y Z RX RY RZ)]
    vinculos: list = field(default_factory=list)
    cascas: list = field(default_factory=list)        # [{"nos": [4], "E", "nu", "t", "tipo", "area"}] (nucleo/areas.py)
    restricoes_lin: list = field(default_factory=list)  # [(nós, equações)] diafragma / corpo rígido

    def no(self, i: int) -> No:
        return self.nos[i - 1]

    def comprimento(self, b: Barra) -> float:
        a, c = self.no(b.ni), self.no(b.nj)
        return float(np.hypot(np.hypot(c.x - a.x, c.y - a.y), c.z - a.z))

    def resumo(self) -> str:
        return (f"{self.titulo or '(sem título)'}: {len(self.nos)} nós, {len(self.barras)} barras, "
                f"{len(self.secoes)} seções, {len(self.materiais)} materiais, {len(self.resultados)} resultado(s)")
