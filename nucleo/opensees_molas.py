"""Ligação semirrígida (mola rotacional na ponta da barra, Partial Fixity do SAP2000) no script do OpenSees.

O elasticBeamColumn só tem liberação total (-releasez/-releasey); a mola entra como no SAP2000: a barra termina num nó
auxiliar no mesmo ponto do nó da estrutura, ligado a ele por um zeroLength orientado pelos eixos locais da barra — giro
em torno do eixo da mola com a rigidez informada; os outros GDL praticamente rígidos (penalidade FATOR × a maior
rigidez da barra no GDL: erro relativo ~1/FATOR). Antes (até 18/dez) a ponta com k finito virava ligação RÍGIDA.

Numeração própria (nós, elementos e materiais a partir de BASE): não colide com os do modelo nem com as seções."""
from __future__ import annotations

import math

BASE = 10_000_000
FATOR = 1.0e7


def tem_mola(lig) -> bool:
    """Ponta com mola: algum giro com 0 < k < ∞."""
    return any(0 < k < math.inf for k in (lig.kz, lig.ky))


class Molas:
    """Gera os nós auxiliares, materiais e zeroLength das pontas com mola, com numeração crescente a partir de BASE."""

    def __init__(self, num):
        self.num = num                     # formatação dos números (opensees._num)
        self.prox = BASE
        self.aux: dict = {}                # (id da barra, 0 = i / 1 = j) → nó auxiliar (cargas equivalentes, erros-17)

    def _id(self) -> int:
        self.prox += 1
        return self.prox

    def pontas(self, mod, b, R, s, m, rotulas: bool = False) -> tuple[int, int, list[str]]:
        """(nó i, nó j efetivos da barra, linhas Tcl). R = eixos locais (linhas x', y', z'); s, m = seção e material.
        rotulas: a rótula (k = 0) também vai no zeroLength, com rigidez nula — U com centro de cisalhamento fora
        (nucleo/opensees_cisalhamento), em que o -release no elemento de flexão com -jntOffset dava 0,2–0,3 %
        (24/dez)."""
        L = math.dist(*[(mod.no(n).x, mod.no(n).y, mod.no(n).z) for n in (b.ni, b.nj)])
        rot = FATOR * max(4 * m.E * s.Izz / L, 4 * m.E * s.Iyy / L, m.G * s.J / L)
        tra = FATOR * max(m.E * s.A / L, 12 * m.E * max(s.Izz, s.Iyy) / L ** 3)
        nos, linhas = [b.ni, b.nj], []
        for k, lig in enumerate((b.lig_i, b.lig_j)):
            if not (tem_mola(lig) or rotulas and 0 in (lig.kz, lig.ky)):
                continue
            no = mod.no(nos[k])
            aux = self._id()
            linhas.append(f"node {aux} {self.num(no.x)} {self.num(no.y)} {self.num(no.z)}")
            # GDL locais do zeroLength: 1–3 translações x', y', z'; 4–6 giros x', y', z'. Rótula (k = 0) fica no
            # elemento (-release); aqui o GDL liberado fica rígido para o nó auxiliar não ficar sem rigidez.
            rig = [tra, tra, tra, rot,
                   lig.ky if 0 < lig.ky < math.inf or rotulas and lig.ky == 0 else rot,
                   lig.kz if 0 < lig.kz < math.inf or rotulas and lig.kz == 0 else rot]
            mats = []
            for v in rig:
                mats.append(self._id())
                linhas.append(f"uniaxialMaterial Elastic {mats[-1]} {self.num(v)}")
            x, y = R[0], R[1]
            linhas.append(f"element zeroLength {self._id()} {nos[k]} {aux} -mat {' '.join(map(str, mats))} "
                          f"-dir 1 2 3 4 5 6 -orient {' '.join(self.num(v) for v in x)} "
                          f"{' '.join(self.num(v) for v in y)}")
            nos[k] = aux
            self.aux[(b.id, k)] = aux
        return nos[0], nos[1], linhas
