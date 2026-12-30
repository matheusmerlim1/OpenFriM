"""Vista interrompida (como a "vista quebrada" do SOLIDWORKS) para modelos com conjuntos separados: dois patamares a
6,8 m um do outro deixavam as vistas minúsculas e a folha vazia.

Conjuntos = barras ligadas pelos nós (componentes conexos). Se, ao longo de X ou de Y do modelo, o vão vazio entre os
conjuntos passa de DOMINA da extensão total, o vão é encurtado para um trecho curto (QUEBRA da extensão dos
conjuntos, no mínimo L_MIN): os conjuntos do outro lado são deslocados na geometria das vistas (Geo3D), as vistas
saem mais perto uma da outra (escala maior) e nas ortogonais aparece o par de linhas de interrupção. As cotas que
atravessam a interrupção mostram a medida real (desfazer), e as cotas do usuário são postas nos nós deslocados
(mapear). A prancha geral usa a geometria inteira (sem quebra)."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

DOMINA = 0.4               # vão / extensão total a partir do qual a vista é interrompida
QUEBRA = 0.25              # trecho que sobra do vão / extensão dos conjuntos
L_MIN = 300.0              # mm do modelo
ONDA = 1.5                 # mm do papel: amplitude da linha de interrupção


@dataclass(frozen=True)
class Quebra:
    eixo: int              # 0 = X, 1 = Y do modelo
    g0: float              # início do vão (coordenada original)
    g1: float              # fim do vão (original)
    L: float               # comprimento que sobra do vão

    @property
    def desloc(self) -> float:
        return self.g1 - self.g0 - self.L


def _conjuntos(xi, xj) -> np.ndarray:
    """Rótulo do conjunto de cada barra (pontas a menos de 1 mm = mesmo nó)."""
    n = len(xi)
    pts = np.round(np.concatenate([xi, xj]), 0)
    _u, idx = np.unique(pts, axis=0, return_inverse=True)
    idx = idx.reshape(-1)
    pai = list(range(len(_u)))

    def raiz(a):
        while pai[a] != a:
            pai[a] = pai[pai[a]]
            a = pai[a]
        return a
    for k in range(n):
        a, b = raiz(int(idx[k])), raiz(int(idx[k + n]))
        if a != b:
            pai[a] = b
    return np.array([raiz(int(idx[k])) for k in range(n)])


def calcular(g) -> list:
    """Quebras da geometria (no máximo uma, no eixo de maior vão relativo)."""
    if len(g.barras) < 2:
        return []
    rot = _conjuntos(g.xi, g.xj)
    if len(set(rot.tolist())) < 2:
        return []
    melhor = None
    for k in (0, 1):
        iv = sorted((min(g.xi[rot == c, k].min(), g.xj[rot == c, k].min()),
                     max(g.xi[rot == c, k].max(), g.xj[rot == c, k].max())) for c in set(rot.tolist()))
        juntos = [list(iv[0])]
        for a, b in iv[1:]:
            if a <= juntos[-1][1] + 1.0:
                juntos[-1][1] = max(juntos[-1][1], b)
            else:
                juntos.append([a, b])
        ext = juntos[-1][1] - juntos[0][0]
        if len(juntos) < 2 or ext <= 0:
            continue
        vaos = [(juntos[i + 1][0] - juntos[i][1], juntos[i][1], juntos[i + 1][0]) for i in range(len(juntos) - 1)]
        vao = max(vaos)
        cheio = ext - sum(v[0] for v in vaos)
        if vao[0] > DOMINA * ext and (melhor is None or vao[0] / ext > melhor[0]):
            melhor = (vao[0] / ext, Quebra(k, vao[1], vao[2], max(L_MIN, QUEBRA * cheio)))
    return [melhor[1]] if melhor else []


def _mover(p: np.ndarray, qs) -> np.ndarray:
    p = np.array(p, float, copy=True)
    for q in qs:
        lado = p[..., q.eixo] >= q.g1 - 1e-6
        p[..., q.eixo] = np.where(lado, p[..., q.eixo] - q.desloc, p[..., q.eixo])
    return p


def aplicar(g):
    """(Geo3D com os conjuntos depois do vão deslocados, quebras) — a mesma g se não há quebra."""
    qs = calcular(g)
    if not qs:
        return g, []
    q = qs[0]
    lado = np.minimum(g.xi[:, q.eixo], g.xj[:, q.eixo]) >= q.g1 - 1e-6   # a barra inteira do outro lado

    t = np.zeros(3)
    t[q.eixo] = -q.desloc                                   # a barra do outro lado anda inteira (anéis também)

    def mv(a, k):
        return None if a is None else (np.asarray(a, float) + t if lado[k] else a)
    novo = replace(g, xi=np.where(lado[:, None], g.xi + t, g.xi), xj=np.where(lado[:, None], g.xj + t, g.xj),
                   aneis=[mv(a, k) for k, a in enumerate(g.aneis)],
                   furos=[[mv(f, k) for f in fs] for k, fs in enumerate(g.furos)], quebras=list(qs))
    return novo, qs


def mapear(qs, p) -> np.ndarray:
    """Ponto do modelo → o mesmo ponto na geometria interrompida."""
    return _mover(np.asarray(p, float), qs or ())


def _no_eixo(q, base_vec) -> float:
    return float(base_vec[q.eixo])


def linhas_vista(qs, nome: str) -> list[float]:
    """Posições (coordenada x da vista, mm do modelo já interrompido) do meio de cada interrupção que aparece na
    vista como linha vertical; [] se a quebra não é horizontal nela."""
    from nucleo.detalhe import projecao as P
    if nome == "iso":
        return []
    r, _u = P.base(nome)
    return [(q.g0 + q.L / 2) * _no_eixo(q, r) for q in qs if abs(_no_eixo(q, r)) > 0.99]


def desfazer(qs, nome: str, tipo: str, a: float, b: float) -> float:
    """Comprimento a somar a uma cota (h: no x da vista; v: no y) entre a e b que atravessa uma interrupção."""
    from nucleo.detalhe import projecao as P
    if nome == "iso" or not qs or tipo not in ("h", "v"):
        return 0.0
    r, u = P.base(nome)
    e = r if tipo == "h" else u
    out = 0.0
    for q in qs:
        s = _no_eixo(q, e)
        c = (q.g0 + q.L / 2) * s
        if abs(s) > 0.99 and min(a, b) < c < max(a, b):
            out += q.desloc
    return out


def prims(xs: list, hh: float, cx: float, escala: float) -> list:
    """Par de linhas onduladas de interrupção em cada x da vista (papel, relativo ao centro), na altura da vista."""
    from nucleo.detalhe.primitivas import FINA
    out = []
    for x in xs:
        x0 = (x - cx) / escala
        ys = np.linspace(-hh - 3.0, hh + 3.0, 25)
        for d in (-1.2, 1.2):
            xx = x0 + d + ONDA * np.sin(np.linspace(0, 6 * np.pi, len(ys)))
            pts = np.stack([xx, ys], axis=1)
            out.append(("ls", np.stack([pts[:-1], pts[1:]], axis=1), FINA))
    return out
