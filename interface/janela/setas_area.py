"""Setas das cargas de área como no SAP2000: uma grade de setas sobre a área, apontando para onde a carga age
(gravidade −Z, eixo global ou normal à área), com o comprimento proporcional a |q| como nas distribuídas.

``grade(P, d, tam)`` dá as caudas e os vetores (função pura, testável); ``desenhar(pl, grupos, tam, nome)`` põe
todas as setas de uma cor num ator de hastes e num ator de glifo (cones) — nunca um ator por seta; ``itens_de``
junta as cargas de área de vários padrões (com o fator da combinação) e ``cor_do_padrao`` lê a cor do padrão
(a escolhida pelo usuário, se houver, senão a da paleta)."""
from __future__ import annotations

import math

import numpy as np
import pyvista as pv

COR_DESTAQUE = "#00b8d4"          # item escolhido na árvore (como as nodais/distribuídas)
MAX_LADO = 12                      # setas no máximo por lado da área
MAX_SETAS = 160                    # e no total por área (vista leve)


def cor_do_padrao(m, p) -> str:
    """Cor do padrão: a dele (atributo "cor", se o usuário escolheu) ou a da paleta da árvore."""
    pad = m.padroes.get(p)
    cor = getattr(pad, "cor", None) if pad is not None else None
    if cor:
        return str(cor)
    from interface.estudo_pm.textos import cor_padrao
    return cor_padrao(m, p)


def _dentro(xy: np.ndarray, anel: np.ndarray) -> np.ndarray:
    """Ponto dentro do polígono 2D (paridade do raio, vetorizado)."""
    x, y = xy[:, 0][:, None], xy[:, 1][:, None]
    a, b = anel, np.roll(anel, -1, axis=0)
    cruza = (a[:, 1] > y) != (b[:, 1] > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xc = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return (np.count_nonzero(cruza & (x < xc), axis=1) % 2) == 1


def pontos(P, tam: float, furos=()) -> np.ndarray:
    """Pontos da grade (3D) dentro do polígono P (cantos 3D), fora dos furos; espaçamento ~tam/10, no máximo
    MAX_LADO por lado — área maior tem mais setas. Sem nenhum ponto dentro: o centro."""
    from nucleo import areas as AR
    P = np.asarray(P, float)
    c, e1, e2, _ = AR.plano(P)
    uv = np.column_stack([(P - c) @ e1, (P - c) @ e2])
    lo, hi = uv.min(axis=0), uv.max(axis=0)
    passo = max(tam / 10.0, 1e-9)
    n = [min(MAX_LADO, max(1, math.ceil((hi[k] - lo[k]) / passo))) for k in (0, 1)]
    us = lo[0] + (np.arange(n[0]) + 0.5) * (hi[0] - lo[0]) / n[0]
    vs = lo[1] + (np.arange(n[1]) + 0.5) * (hi[1] - lo[1]) / n[1]
    g = np.array([(u, v) for v in vs for u in us])
    ok = _dentro(g, uv)
    for f in furos or ():
        F = np.asarray(f, float)
        if len(F) >= 3:
            ok &= ~_dentro(g, np.column_stack([(F - c) @ e1, (F - c) @ e2]))
    g = g[ok][:MAX_SETAS]
    if not len(g):
        return c[None, :]
    return c + g[:, :1] * e1 + g[:, 1:] * e2


def grade(P, direcao, comp: float, tam: float, furos=()) -> tuple[np.ndarray, np.ndarray]:
    """(caudas, vetores): setas de comprimento comp na direção dada (unitária, já com o sinal de q), com a
    PONTA na superfície da área (a carga chega à área, como no SAP2000)."""
    d = np.asarray(direcao, float)
    d = d / (np.linalg.norm(d) or 1.0)
    X = pontos(P, tam, furos)
    v = np.repeat((d * comp)[None, :], len(X), axis=0)
    return X - v, v


def comprimento(q: float, qmax: float, tam: float) -> float:
    """Como as distribuídas: 4 % a 10 % do modelo, proporcional a |q|."""
    return (0.04 + 0.06 * abs(q) / max(qmax, 1e-12)) * tam


def itens_de(m, casos, destaque=None) -> list[tuple]:
    """[(área, direção com sinal, q, cor)] das cargas de área dos casos [(padrão, fator)] — o item escolhido
    na árvore (("carga_area", p, k) ou ("grupo_area", p)) sai em ciano."""
    out = []
    for p, f in casos:
        for k, c in enumerate(getattr(m.padroes.get(p), "areas", []) or []):
            q = float(c.q) * f
            if c.area not in m.areas or not abs(q) > 0:
                continue
            ch = tuple(destaque) if destaque else ()
            dst = ch in (("grupo_area", p), ("carga_area", p, k))
            out.append((c.area, np.asarray(c.direcao, float) * math.copysign(1.0, q), q,
                        COR_DESTAQUE if dst else cor_do_padrao(m, p)))
    return out


def da_area(m, area: int) -> list[tuple]:
    """Todas as cargas de área (de todos os padrões) que estão na área — a área escolhida mostra as dela."""
    return [x for x in itens_de(m, [(p, 1.0) for p in m.padroes]) if x[0] == area]


def setas_dos_itens(m, itens, tam: float) -> dict:
    """{cor: (caudas, vetores)} para desenhar."""
    from nucleo import areas as AR
    qmax = max([abs(x[2]) for x in itens] + [1e-12])
    grupos: dict[str, tuple[list, list]] = {}
    for area, d, q, cor in itens:
        a = m.areas[area]
        cs, vs = grade(AR.cantos(m, area), d, comprimento(q, qmax, tam), tam, a.get("furos") or ())
        g = grupos.setdefault(cor, ([], []))
        g[0].append(cs)
        g[1].append(vs)
    return {c: (np.vstack(a), np.vstack(b)) for c, (a, b) in grupos.items()}


def desenhar(pl, grupos: dict, tam: float, nome: str = "setas_area") -> int:
    """Cada cor: hastes num ator de linhas e pontas num ator de glifo (cones). Devolve o nº de setas."""
    total = 0
    for i, (cor, (caudas, vetores)) in enumerate(grupos.items()):
        n = len(caudas)
        if not n:
            continue
        total += n
        pontas = caudas + vetores
        hastes = pv.PolyData(np.vstack([caudas, pontas]), lines=np.column_stack(
            [np.full(n, 2), np.arange(n), np.arange(n) + n]).ravel())
        larg = 3 if cor == COR_DESTAQUE else 2
        pl.add_mesh(hastes, color=cor, line_width=larg, pickable=False, name=f"{nome}_hastes_{i}",
                    reset_camera=False)
        cab = 0.014 * tam
        u = vetores / np.linalg.norm(vetores, axis=1)[:, None]
        nuvem = pv.PolyData(pontas - u * cab / 2)
        nuvem["u"] = u
        cone = pv.Cone(height=cab, radius=cab * 0.35, resolution=10)
        pl.add_mesh(nuvem.glyph(orient="u", scale=False, geom=cone), color=cor, pickable=False,
                    name=f"{nome}_{i}", reset_camera=False)
    return total


def limpar(pl, nome: str = "setas_area", n: int = 16) -> None:
    # pl.actors monta o dicionário de TODOS os atores a cada acesso: uma vez só (rodada 11 de tempo — eram 32
    # varreduras por chamada, ~0,5 s por figura da memória no andaime grande)
    atores = getattr(pl, "actors", {})
    for i in range(n):
        for k in (f"{nome}_{i}", f"{nome}_hastes_{i}"):
            if k in atores:
                pl.remove_actor(k)
