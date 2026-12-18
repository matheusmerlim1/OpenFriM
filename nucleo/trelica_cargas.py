"""Cargas e apoios de uma treliça/torre/andaime sobrevivem a refazer a feature (15/dez — a demo do andaime perdia o
vento ao incluir uma travessa): antes de apagar as barras, guarda cada carga pela POSIÇÃO no espaço (nó pela
coordenada, carga de barra pelo trecho da reta) e depois põe de volta nas barras/nós novos que estão no mesmo lugar —
uma barra partida em duas recebe a parte da carga que cai em cada pedaço."""
from __future__ import annotations

import numpy as np

from nucleo.sap.modelo_sap import CargaBarra, CargaPonto

TOL = 1.0


def guardar(m, barras, pes=()) -> dict:
    """Cargas (de nó e de barra) e apoios (fora dos pés, que a feature refaz) ligados às barras dadas."""
    barras = [f for f in barras if f in m.barras]
    nos = {m.barras[f][k] for f in barras for k in ("i", "j")}
    pes = [np.asarray(p, float) for p in pes]
    g = {"nos": [], "recalques": [], "barras": [], "pontos": [], "apoios": []}
    for nome, p in m.padroes.items():
        g["nos"] += [(nome, m.juntas[j].copy(), np.array(F)) for j, F in p.nos if j in nos]
        g["recalques"] += [(nome, m.juntas[j].copy(), np.array(U)) for j, U in p.recalques if j in nos]
        for c in p.barras:
            if c.barra in barras:
                b = m.barras[c.barra]
                g["barras"].append((nome, m.juntas[b["i"]].copy(), m.juntas[b["j"]].copy(), c.direcao, list(c.trechos)))
        for c in p.pontos:
            if c.barra in barras:
                b = m.barras[c.barra]
                g["pontos"].append((nome, m.juntas[b["i"]].copy(), m.juntas[b["j"]].copy(), c.direcao, c.dist, c.P))
    for j in nos:
        if j in m.restricoes and not any(np.linalg.norm(m.juntas[j] - p) <= TOL for p in pes):
            g["apoios"].append((m.juntas[j].copy(), m.restricoes[j]))
    return g


def _no(m, c, idx=None):
    """Primeiro nó (na ordem do dicionário) a até TOL de c. idx = (chaves, matriz) dos nós feita uma vez por
    restaurar: filtro largo numpy e o mesmo teste exato de antes só nos candidatos (antes: todos os nós em Python
    para cada carga — 3 s ao refazer o andaime de 6 900 barras, 18/dez)."""
    if idx is None:
        return next((j for j, p in m.juntas.items() if np.linalg.norm(p - c) <= TOL), None)
    from nucleo.edicao.filtro_geo import perto
    ks, J = idx
    return next((ks[k] for k in perto(J, c, TOL) if np.linalg.norm(m.juntas[ks[k]] - c) <= TOL), None)


def _pedacos(m, barras, pi, pj):
    """Barras novas sobre a reta pi–pj: (barra, s0, s1) = posição das pontas I e J medida a partir de pi."""
    L = float(np.linalg.norm(pj - pi))
    u = (pj - pi) / L
    out = []
    for f in barras:
        a, b = (m.juntas[m.barras[f][k]] for k in ("i", "j"))
        sa, sb = float((a - pi) @ u), float((b - pi) @ u)
        if all(-TOL <= s <= L + TOL and np.linalg.norm(p - pi - s * u) <= TOL for p, s in ((a, sa), (b, sb))):
            out.append((f, sa, sb))
    return out


def restaurar(m, g: dict, barras) -> int:
    """Põe de volta o que foi guardado; devolve quantas cargas/apoios ficaram sem lugar (o tubo saiu)."""
    from nucleo.edicao.filtro_geo import pontos
    perdidas = 0
    idx = (list(m.juntas), pontos(m.juntas.values())) if g["nos"] or g["recalques"] or g["apoios"] else None
    for chave, lista in (("nos", "nos"), ("recalques", "recalques")):
        for nome, c, F in g[chave]:
            j = _no(m, c, idx)
            if j is None or nome not in m.padroes:
                perdidas += 1
            else:
                getattr(m.padroes[nome], lista).append((j, F))
    for c, r in g["apoios"]:
        j = _no(m, c, idx)
        if j is None:
            perdidas += 1
        else:
            m.restricoes[j] = r
    for nome, pi, pj, d, trechos in g["barras"]:
        novas = []
        for f, s0, s1 in _pedacos(m, barras, pi, pj):
            lo, hi = min(s0, s1), max(s0, s1)
            tr = []
            for a, b, qa, qb in trechos:
                x0, x1 = max(a, lo), min(b, hi)
                if x1 - x0 <= 1e-6:
                    continue
                q0, q1 = (qa + (qb - qa) * (x - a) / (b - a) if b > a else qa for x in (x0, x1))
                if s1 >= s0:
                    tr.append((x0 - s0, x1 - s0, q0, q1))
                else:                                          # barra nova ao contrário da antiga
                    tr.append((s0 - x1, s0 - x0, q1, q0))
            if tr:
                novas.append(CargaBarra(f, d, tr))
        if novas and nome in m.padroes:
            m.padroes[nome].barras += novas
        else:
            perdidas += 1
    for nome, pi, pj, d, dist, P in g["pontos"]:
        alvo = next(((f, s0, s1) for f, s0, s1 in _pedacos(m, barras, pi, pj)
                     if min(s0, s1) - TOL <= dist <= max(s0, s1) + TOL), None)
        if alvo is None or nome not in m.padroes:
            perdidas += 1
            continue
        f, s0, s1 = alvo
        m.padroes[nome].pontos.append(CargaPonto(f, d, abs(dist - s0), P))
    return perdidas
