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


def andaime_solto(nx: int = 6, ny: int = 2, nz: int = 4, n_combos: int = 6, feixes: bool = True,
                  cintas: bool = True, d: float = 48.3):
    """Andaime como vem do SOLIDWORKS (tubos soltos, eixos afastados de d) ligado por nucleo.ligar_tubos: montantes,
    longarinas ao lado (y + d), travessas por cima das longarinas (z + d), diagonais por fora das faces longas
    (y − d, y + d) e das pontas (x − d, x + d) — abraçadeiras que giram. feixes: um 2º tubo encostado nos montantes da linha j = 0 (feixe em ação conjunta);
    cintas: link-cinta do topo de cada montante de canto até um ponto fixo. Padrões como em andaime_grande."""
    from nucleo import cintas as CI
    from nucleo import ligar_tubos as LT
    m = M.novo_modelo()
    sec = A.secao_tubo(m, d)
    vx, vy, h, sob = 2500.0, 1200.0, 2000.0, 100.0

    def tubo(p, q):
        f = len(m.barras) + 1
        a, b = len(m.juntas) + 1, len(m.juntas) + 2
        m.juntas[a], m.juntas[b] = np.array(p, float), np.array(q, float)
        m.barras[f] = dict(i=a, j=b, rel_i=(), rel_j=(), cardinal=10, secao=sec, t=0)
        return a, b
    pes = []
    for i in range(nx + 1):
        for j in range(ny + 1):
            pes.append(tubo((i * vx, j * vy, 0.0), (i * vx, j * vy, nz * h + sob))[0])
            if feixes and j == 0:
                pes.append(tubo((i * vx, -d, 0.0), (i * vx, -d, nz * h + sob))[0])
    for k in range(1, nz + 1):
        for j in range(ny + 1):
            tubo((-sob, j * vy + d, k * h), (nx * vx + sob, j * vy + d, k * h))
        for i in range(nx + 1):
            tubo((i * vx + d, -sob, k * h + d), (i * vx + d, ny * vy + sob, k * h + d))
    for k in range(nz):
        for i in range(nx):
            for y in (-2 * d if feixes else -d, ny * vy + d):
                tubo((i * vx, y, k * h + 200), ((i + 1) * vx, y, (k + 1) * h - 200))
        for j in range(ny):                     # faces das pontas (x = −d e x = nx·vx + d): diagonais em y
            for x in (-d, nx * vx + d):
                tubo((x, j * vy, k * h + 200), (x, (j + 1) * vy, (k + 1) * h - 200))
    for n in pes:
        m.restricoes[n] = (True, True, True, False, False, False)
    LT.ligar(m)
    if cintas:
        topo = max(p[2] for p in m.juntas.values())
        for n in [n for n, p in m.juntas.items() if p[2] == topo and p[0] in (0.0, nx * vx) and p[1] == ny * vy]:
            p = m.juntas[n]
            ch = M.adicionar_no(m, p[0], p[1] + 3000.0, 0.0)
            M.definir_apoio(m, ch, (True,) * 6)
            CI.definir(m, M.adicionar_link(m, n, ch, M.prop_link_para(m, [True] * 6)))
    for p in PADROES:
        m.padroes[p] = M.Padrao(p, 0.0)
    topo = max(p[2] for p in m.juntas.values())
    for n, p in m.juntas.items():
        if p[2] == topo:
            m.padroes["LIVE"].nos.append((n, np.array([0.0, 0.0, -1500.0, 0, 0, 0])))
    for f, b in m.barras.items():
        pi, pj = m.juntas[b["i"]], m.juntas[b["j"]]
        if abs(pi[2] - pj[2]) > 1 and abs(pi[0] - pj[0]) < 1 and abs(pi[1] - pj[1]) < 1:     # montante
            L = float(np.linalg.norm(pj - pi))
            m.padroes["VY"].barras.append(M.CargaBarra(f, M.DIRECOES["Y"], [(0.0, L, 0.15, 0.15)]))
            m.padroes["VYN"].barras.append(M.CargaBarra(f, M.DIRECOES["Y"], [(0.0, L, -0.12, -0.12)]))
            m.padroes["VX"].barras.append(M.CargaBarra(f, M.DIRECOES["X"], [(0.0, L, 0.2, 0.2)]))
            m.padroes["VXN"].barras.append(M.CargaBarra(f, M.DIRECOES["X"], [(0.0, L, -0.18, -0.18)]))
    rng = np.random.default_rng(11)
    for c in range(n_combos):
        casos = [("DEAD", 1.0 + 0.1 * (c % 3))] + [(p, round(float(rng.uniform(-1.5, 1.5)), 3)) for p in PADROES]
        M.definir_combinacao(m, f"C{c + 1}", [x for x in casos if x[1]])
    return m


def portico_misto(casca: bool = False):
    """Pórtico espacial com o que muda a malha ou a carga de cada combinação: trecho parcial de carga (corta a barra),
    carga pontual na barra e em nó de link, recalque, deformação imposta, ponto de inserção, rótula, link rígido e
    área de carga One way (vai às barras). K1 e K6 (e K4) têm os mesmos pontos de carga; K2, K3 e K5 não.
    casca: mais uma área de casca (malha de cascas: sem malha reaproveitada)."""
    from nucleo.conversor_sap import CargaPonto, DIRECOES
    m = portico(1)
    m.combos.clear()
    b, c = 2, 3
    e, f = M.adicionar_no(m, 4000, 3000, 3000), M.adicionar_no(m, 0, 3000, 3000)
    g, h = M.adicionar_no(m, 4000, 3000, 0), M.adicionar_no(m, 0, 3000, 0)
    for i, j in ((c, e), (e, f), (f, b), (g, e), (h, f)):
        M.adicionar_barra(m, i, j, "W")
    for n in (g, h):
        M.definir_apoio(m, n, (True,) * 6)
    m.barras[5]["cardinal"] = 2
    M.definir_rotulas(m, 6, ("M2I", "M3I"), ())
    k = M.adicionar_no(m, 2000, 1500, 3500)
    M.adicionar_link(m, k, 2, M.prop_link_para(m, [True] * 6))
    for p in ("T", "P", "R", "S", "A"):
        m.padroes[p] = M.Padrao(p, 0.0)
    M.carga_distribuida(m, "T", 4, "Gravity", 3.0, 5.0, a=500.0, b=2500.0)
    m.padroes["P"].pontos.append(CargaPonto(2, DIRECOES["Gravity"], 1300.0, 8000.0))
    m.padroes["P"].nos.append((k, np.array([0.0, 0.0, -2000.0, 0, 0, 0])))
    m.padroes["R"].recalques.append((g, np.array([0.0, 0.0, -3.0, 0, 0, 0])))
    m.padroes["S"].deformacoes.append((4, 2e-4))
    M.definir_secao_area(m, "PISO", "carga", distribuicao="One way")
    M.carga_area(m, "A", M.adicionar_area(m, [b, c, e, f], "PISO"), DIRECOES["Gravity"], 0.004)
    if casca:
        M.definir_secao_area(m, "CH", "casca", espessura=10.0)
        M.adicionar_area(m, [1, 2, 6, 8], "CH")
    for nome, casos in (("K1", [("DEAD", 1.0), ("H", 1.0), ("Q", 1.0)]),
                        ("K2", [("DEAD", 1.2), ("T", 1.5), ("H", -1.0)]),
                        ("K3", [("DEAD", 1.0), ("P", 1.4), ("Q", 0.7)]),
                        ("K4", [("DEAD", 1.0), ("R", 1.0), ("S", 1.0), ("A", 1.0)]),
                        ("K5", [("T", 0.8), ("P", 1.1), ("R", 0.5), ("S", -1.0), ("A", 1.2), ("Q", 0.3)]),
                        ("K6", [("DEAD", 0.9), ("H", 1.0), ("Q", 1.0)])):
        M.definir_combinacao(m, nome, casos)
    return m


def andaime_malhas(n_malhas: int = 8, nx: int = 3, ny: int = 1, nz: int = 2):
    """andaime_grande sem combinações + n_malhas combinações K0…, cada uma com DEAD e um padrão próprio de carga
    distribuída num trecho das barras horizontais em outra posição — os cortes mudam: uma malha por combinação."""
    m = andaime_grande(nx, ny, nz, 0)
    hor = [f for f, b in m.barras.items() if abs(m.juntas[b["i"]][2] - m.juntas[b["j"]][2]) < 1]
    for k in range(n_malhas):
        p = f"P{k}"
        m.padroes[p] = M.Padrao(p, 0.0)
        for f in hor:
            L = float(np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]]))
            a, c = L * (k + 1) / (n_malhas + 2), L * (k + 2) / (n_malhas + 2)
            m.padroes[p].barras.append(M.CargaBarra(f, M.DIRECOES["Gravity"], [(a, c, 0.3, 0.3)]))
        M.definir_combinacao(m, f"K{k}", [("DEAD", 1.2), (p, 1.0)])
    return m
