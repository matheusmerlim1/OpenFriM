"""Modelo neutro de pórtico espacial (independe de MASTAN2 ou SAP2000).

Convenção de eixos locais = MASTAN2: x' ao longo da barra (i→j), y' e z' principais;
Izz = inércia em torno de z' (flexão forte quando a alma está em y'). No SAP2000 o eixo 2
corresponde a y' e o 3 a z' (M3 = Mz', M2 = My').
O modelo não carrega unidade: usa a do arquivo de origem (ex.: kip, in) — `unidades` só documenta.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import numpy as np

from . import reacoes_esparsas as _RE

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
    acop: float = 1.0                                   # × flexibilidade cruzada V–T (solver_lote.acoplamento_sap)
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
    soltos: tuple = ()          # GDL locais liberados além dos giros: 0 = P, 1 = V2, 2 = V3, 3 = T (erros-21)
    molas_ptv: tuple = ()       # ((GDL 0–3, k), …): mola de rigidez parcial em P/V2/V3/T (erros-22)

    @property
    def rotulada(self) -> bool:
        return self.kz == 0 and self.ky == 0

    def zerados(self) -> list[int]:
        """GDL locais (0–5) da ponta com rigidez nula: giros (5 = θz, 4 = θy, nessa ordem) e os liberados
        P/V2/V3/T."""
        return [g for g, k in ((5, self.kz), (4, self.ky)) if k == 0] + list(self.soltos)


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
    carga_var: tuple[float, float, float] = (0.0, 0.0, 0.0)    # Δw = w(j) − w(i) (nucleo.carga_linear)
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

# reacoes guardada só nos nós com reação depois que a Rodada é criada (tempo r44, nucleo/reacoes_esparsas)
Resultados.reacoes = _RE.PROPRIEDADE
Resultados.__getstate__ = _RE.estado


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
    molas: list = field(default_factory=list)          # [(nó, GDL, k)] apoio elástico (nucleo/sapatas_molas)
    molas_par: list = field(default_factory=list)      # [(nó a, nó b, 6×6, penalidade)] (nucleo/molas_par)
    links_kg: list = field(default_factory=list)       # [(nó a, nó b, e1, k U1, U1 fixo)] (nucleo/links_pdelta)

    def no(self, i: int) -> No:
        return self.nos[i - 1]

    def comprimento(self, b: Barra) -> float:
        a, c = self.no(b.ni), self.no(b.nj)
        return float(np.hypot(np.hypot(c.x - a.x, c.y - a.y), c.z - a.z))

    def resumo(self) -> str:
        return (f"{self.titulo or '(sem título)'}: {len(self.nos)} nós, {len(self.barras)} barras, "
                f"{len(self.secoes)} seções, {len(self.materiais)} materiais, {len(self.resultados)} resultado(s)")

    def copia(self) -> "Modelo":
        """Cópia independente para as iterações (cabos e cintas frouxos, apoios com atrito) e para a malha
        reaproveitada entre combinações: o mesmo que copy.deepcopy, mas objeto a objeto — nós, barras (e as ligações),
        seções e materiais são dataclasses com campos imutáveis (números, tuplas), então uma cópia rasa de cada um
        basta (_rasas: a mesma do copy.copy, sem o __reduce_ex__ — ~3× mais rápida em 25 mil elementos, 17/dez). O
        deepcopy da malha toda levava ~0,8 s por iteração num andaime de 25 mil elementos (16/dez); as listas menos
        comuns seguem por deepcopy."""
        novo = copy.copy(self)
        novo.nos = _rasas(self.nos)
        novo.barras = _rasas(self.barras)
        ligs = _rasas([lg for b in self.barras for lg in (b.lig_i, b.lig_j)])
        for k, b in enumerate(novo.barras):
            b.lig_i, b.lig_j = ligs[2 * k], ligs[2 * k + 1]
        novo.secoes = _rasas(self.secoes)
        novo.materiais = _rasas(self.materiais)
        for k, v in self.__dict__.items():
            if k not in ("nos", "barras", "secoes", "materiais", "titulo", "unidades", "origem"):
                setattr(novo, k, copy.deepcopy(v))
        return novo


def _rasas(objs: list) -> list:
    """[copy.copy(o)] para dataclasses sem __slots__: objeto novo da mesma classe com uma cópia do __dict__."""
    novo = object.__new__
    out = []
    for o in objs:
        c = novo(o.__class__)
        c.__dict__ = o.__dict__.copy()
        out.append(c)
    return out
