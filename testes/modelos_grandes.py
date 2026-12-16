"""Modelos sintéticos para os testes de velocidade e de igualdade da análise com muitas combinações: andaime de tubos
em grade (montantes, longarinas, travessas e diagonais nas faces), pórtico pequeno, andaime com cabos (só tração) e
andaime com rótulas. Monta o ModeloSAP direto nos dicionários (adicionar_no procura vizinho e ficaria lento)."""
from __future__ import annotations

import numpy as np

from nucleo import andaime as A
from nucleo import cabos as CB
from nucleo import modelador as M

PADROES = ("LIVE", "VX", "VY", "VXN", "VYN")


def andaime_grande(nx: int = 12, ny: int = 4, nz: int = 10, n_combos: int = 20, cabos: bool = False,
                   rotulas: bool = False, vao_x: float = 2500.0, vao_y: float = 1200.0, nivel: float = 2000.0):
    """Andaime em grade nx × ny vãos e nz níveis; apoios rotulados no pé. Padrões: DEAD (peso próprio), LIVE (forças
    nos nós do topo), VX/VY/VXN/VYN (carga distribuída horizontal nos montantes das faces). n_combos combinações
    lineares com fatores diferentes (todas com DEAD). cabos: as diagonais viram cabos (só tração); rotulas: rótula
    M2/M3 nas pontas das diagonais e das travessas."""
    m = M.novo_modelo()
    sec = A.secao_tubo(m)
    idx = {}

    def no(i, j, k):
        if (i, j, k) not in idx:
            n = len(m.juntas) + 1
            m.juntas[n] = np.array([i * vao_x, j * vao_y, k * nivel], float)
            idx[(i, j, k)] = n
        return idx[(i, j, k)]

    def barra(a, b):
        f = len(m.barras) + 1
        m.barras[f] = dict(i=a, j=b, rel_i=(), rel_j=(), cardinal=10, secao=sec, t=0)
        return f
    diag, trav = [], []
    for k in range(nz):
        for i in range(nx + 1):
            for j in range(ny + 1):
                barra(no(i, j, k), no(i, j, k + 1))
    for k in range(1, nz + 1):
        for i in range(nx + 1):
            for j in range(ny + 1):
                if i < nx:
                    barra(no(i, j, k), no(i + 1, j, k))
                if j < ny:
                    trav.append(barra(no(i, j, k), no(i, j + 1, k)))
    for k in range(nz):
        for j in (0, ny):
            for i in range(nx):
                diag += [barra(no(i, j, k), no(i + 1, j, k + 1)), barra(no(i + 1, j, k), no(i, j, k + 1))]
        for i in (0, nx):
            for j in range(ny):
                diag += [barra(no(i, j, k), no(i, j + 1, k + 1)), barra(no(i, j + 1, k), no(i, j, k + 1))]
    for i in range(nx + 1):
        for j in range(ny + 1):
            m.restricoes[no(i, j, 0)] = (True, True, True, False, False, False)
    if cabos:
        for f in diag:
            CB.definir(m, f)
    if rotulas:
        for f in diag + trav:
            M.definir_rotulas(m, f, ("M2I", "M3I"), ("M2J", "M3J"))
    for p in PADROES:
        m.padroes[p] = M.Padrao(p, 0.0)
    for i in range(nx + 1):
        for j in range(ny + 1):
            m.padroes["LIVE"].nos.append((no(i, j, nz), np.array([0.0, 0.0, -1500.0, 0, 0, 0])))
    for f, b in m.barras.items():
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        if abs(pi[2] - pj[2]) > 1 and abs(pi[0] - pj[0]) < 1 and abs(pi[1] - pj[1]) < 1:     # montante
            L = float(np.linalg.norm(pj - pi))
            if pi[1] == 0:
                m.padroes["VY"].barras.append(M.CargaBarra(f, M.DIRECOES["Y"], [(0.0, L, 0.15, 0.15)]))
                m.padroes["VYN"].barras.append(M.CargaBarra(f, M.DIRECOES["Y"], [(0.0, L, -0.12, -0.12)]))
            if pi[0] == 0:
                m.padroes["VX"].barras.append(M.CargaBarra(f, M.DIRECOES["X"], [(0.0, L, 0.2, 0.2)]))
                m.padroes["VXN"].barras.append(M.CargaBarra(f, M.DIRECOES["X"], [(0.0, L, -0.18, -0.18)]))
    rng = np.random.default_rng(7)
    for c in range(n_combos):
        casos = [("DEAD", 1.0 + 0.1 * (c % 3))] + [(p, round(float(rng.uniform(-1.5, 1.5)), 3)) for p in PADROES]
        M.definir_combinacao(m, f"C{c + 1}", [x for x in casos if x[1]])
    return m


def portico(n_combos: int = 4):
    """Pórtico pequeno: 2 pilares de 3 m e viga de 4 m, engastado; carga lateral e vertical."""
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("Pipe100STD", "A36"), SectionName="W")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    c, d = M.adicionar_no(m, 4000, 0, 3000), M.adicionar_no(m, 4000, 0, 0)
    for i, j in ((a, b), (b, c), (c, d)):
        M.adicionar_barra(m, i, j, "W")
    for n in (a, d):
        M.definir_apoio(m, n, (True,) * 6)
    m.padroes["H"] = M.Padrao("H", 0.0)
    m.padroes["Q"] = M.Padrao("Q", 0.0)
    M.carga_nodal(m, "H", b, (20000.0, 3000.0, 0, 0, 0, 0))
    M.carga_distribuida(m, "Q", 2, "Gravity", 10.0)
    for k in range(n_combos):
        M.definir_combinacao(m, f"P{k + 1}", [("DEAD", 1.2), ("H", 1.0 - 0.5 * k), ("Q", 0.5 + 0.3 * k)])
    return m
