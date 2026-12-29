"""Hachura das seções cortadas na vista em corte (como o "Vista de seção" do SOLIDWORKS): cada barra que cruza o plano
de corte deixa nele a sua seção — os anéis do perfil (externo e furos: tubo, caixão) levados ao longo do eixo até o
plano —, desenhada com o contorno e linhas finas a 45° (regra par–ímpar: o vazio do tubo fica sem hachura).

secoes(g, p0, olhar, vista) → [[anel (k, 2), …] por barra cortada] em mm do modelo nas coordenadas da vista;
prims(secoes, cx, cy, n) → primitivas no papel (o passo da hachura é no papel, igual em qualquer escala)."""
from __future__ import annotations

import numpy as np

from nucleo.detalhe import projecao as P

PASSO = 1.5                 # mm do papel entre as linhas da hachura
ANGULO = 45.0


def secoes(g: P.Geo3D, p0, olhar, vista: str) -> list:
    """Seção no plano (p − p0)·olhar = 0 de cada barra de g que o cruza."""
    p0, o = np.asarray(p0, float), np.asarray(olhar, float)
    r, u = P.base(vista)
    R2 = np.stack([r, u], axis=1)
    if not len(g.barras):
        return []
    sa, sb = (g.xi - p0) @ o, (g.xj - p0) @ o
    furos = getattr(g, "furos", None) or [None] * len(g.barras)
    out = []
    for k in np.nonzero((sa < 0) != (sb < 0))[0].tolist():
        an = g.aneis[k]
        d = g.xj[k] - g.xi[k]
        do = float(d @ o)
        if an is None or abs(do) < 1e-9:
            continue
        aneis = [an] + [f for f in (furos[k] or []) if f is not None and len(f) > 2]
        out.append([(A + np.outer((p0 - A) @ o / do, d)) @ R2 for A in aneis])
    return out


def linhas(aneis: list, passo: float = PASSO, angulo: float = ANGULO) -> np.ndarray:
    """Segmentos (k, 2, 2) da hachura dos anéis (papel), regra par–ímpar; linhas na grade fixa (passo) do papel,
    para seções vizinhas casarem."""
    if not aneis:
        return np.zeros((0, 2, 2))
    a = np.radians(angulo)
    c, s = np.cos(a), np.sin(a)
    rot = np.array([[c, -s], [s, c]])                      # papel → giro de −ângulo (linhas viram horizontais)
    E = np.concatenate([np.stack([q, np.roll(q, -1, axis=0)], axis=1) for q in (np.asarray(x, float) @ rot
                                                                             for x in aneis)])
    y0, y1 = E[:, :, 1].min(), E[:, :, 1].max()
    ys = np.arange(np.floor(y0 / passo) + 1, np.ceil(y1 / passo)) * passo
    if not len(ys):
        return np.zeros((0, 2, 2))
    ya, yb = E[:, 0, 1], E[:, 1, 1]
    Y = ys[:, None]
    corta = (np.minimum(ya, yb) <= Y) & (Y < np.maximum(ya, yb))         # (ny, ne), meio-aberto: vértice conta 1×
    t = (Y - ya) / np.where(yb == ya, 1.0, yb - ya)
    X = np.where(corta, E[:, 0, 0] + t * (E[:, 1, 0] - E[:, 0, 0]), np.inf)
    X.sort(axis=1)
    nc = corta.sum(axis=1) // 2 * 2
    out = []
    for i in np.nonzero(nc)[0].tolist():
        x = X[i, :nc[i]].reshape(-1, 2)
        out.append(np.stack([np.stack([x[:, 0], np.full(len(x), ys[i])], 1),
                             np.stack([x[:, 1], np.full(len(x), ys[i])], 1)], 1))
    if not out:
        return np.zeros((0, 2, 2))
    return np.concatenate(out) @ rot.T


def prims(secs: list, cx: float, cy: float, n: float) -> list:
    """Contorno (média) e hachura (fina) das seções, no papel relativo ao centro da vista."""
    from nucleo.detalhe.primitivas import FINA, MEDIA
    if not secs:
        return []
    cont, hach = [], []
    for aneis in secs:
        ps = [(np.asarray(q, float) - [cx, cy]) / n for q in aneis]
        cont += [np.stack([q, np.roll(q, -1, axis=0)], axis=1) for q in ps]
        hach.append(linhas(ps))
    return [("ls", np.concatenate(hach), FINA), ("ls", np.concatenate(cont), MEDIA)]
