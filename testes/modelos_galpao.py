"""Galpão sintético de treliças para os testes de tempo da rodada 26 (alterar, analisar, memória de cálculo): pórticos
de pilares W com treliça de banzos paralelos (montantes e diagonais em N), terças e linhas de banzo inferior entre os
pórticos e contraventamento em X no 1º e no último vão. Genérico (nenhum projeto real). Monta o ModeloSAP direto nos
dicionários, como testes/modelos_grandes.py.

galpao(n_porticos=15, paineis=20) ≈ 2 000 barras; galpao(4, 10) ≈ 300 barras."""
from __future__ import annotations

import numpy as np

from nucleo import modelador as M

PADROES = ("SC", "V0", "V90", "V180", "V270", "TEMP")


def galpao(n_porticos: int = 15, paineis: int = 20, n_combos: int = 70, n_strength: int = 7, vao: float = 20000.0,
           passo: float = 6000.0, h_pilar: float = 8000.0, h_tre: float = 1500.0, kl_global: bool = True):
    """n_combos combinações lineares (todas com DEAD); as n_strength primeiras marcadas para verificação do aço
    ("Strength") — com kl_global, a flambagem global roda só nessas. Apoios engastados no pé dos pilares."""
    m = M.novo_modelo()
    for nome in ("W310X52", "W150X22.5", "Pipe65XS", "Pipe80XS"):
        m.secoes[nome] = dict(M.secao_catalogo(nome, "A36"), SectionName=nome)
    idx: dict = {}

    def no(x, y, z):
        k = (round(x, 3), round(y, 3), round(z, 3))
        if k not in idx:
            n = len(m.juntas) + 1
            m.juntas[n] = np.array(k, float)
            idx[k] = n
        return idx[k]

    def barra(a, b, sec):
        f = len(m.barras) + 1
        m.barras[f] = dict(i=a, j=b, rel_i=(), rel_j=(), cardinal=10, secao=sec, t=0)
        return f
    dx = vao / paineis
    pilares = []
    for p in range(n_porticos):
        y = p * passo
        for x in (0.0, vao):
            pilares.append(barra(no(x, y, 0.0), no(x, y, h_pilar), "W310X52"))
            m.restricoes[no(x, y, 0.0)] = (True,) * 6
        for k in range(paineis):
            x0, x1 = k * dx, (k + 1) * dx
            barra(no(x0, y, h_pilar), no(x1, y, h_pilar), "Pipe80XS")                    # banzo inferior
            barra(no(x0, y, h_pilar + h_tre), no(x1, y, h_pilar + h_tre), "Pipe80XS")    # banzo superior
            barra(no(x0, y, h_pilar), no(x0, y, h_pilar + h_tre), "Pipe65XS")            # montante
            a, b = (x0, x1) if k < paineis // 2 else (x1, x0)
            barra(no(a, y, h_pilar), no(b, y, h_pilar + h_tre), "Pipe65XS")              # diagonal
        barra(no(vao, y, h_pilar), no(vao, y, h_pilar + h_tre), "Pipe65XS")
    for p in range(n_porticos - 1):
        y0, y1 = p * passo, (p + 1) * passo
        for k in range(paineis + 1):
            x = k * dx
            barra(no(x, y0, h_pilar + h_tre), no(x, y1, h_pilar + h_tre), "W150X22.5")      # terça
            barra(no(x, y0, h_pilar), no(x, y1, h_pilar), "Pipe65XS")                    # linha do banzo inferior
        if p in (0, n_porticos - 2):
            for k in range(paineis):
                x0, x1 = k * dx, (k + 1) * dx
                barra(no(x0, y0, h_pilar + h_tre), no(x1, y1, h_pilar + h_tre), "Pipe65XS")
                barra(no(x1, y0, h_pilar + h_tre), no(x0, y1, h_pilar + h_tre), "Pipe65XS")
    for p in PADROES:
        m.padroes[p] = M.Padrao(p, 0.0)
    m.padroes["SC"].tipo = "Live"
    for p in ("V0", "V90", "V180", "V270"):
        m.padroes[p].tipo = "Wind"
    topo = h_pilar + h_tre
    for n, q in m.juntas.items():
        if abs(q[2] - topo) < 1e-6:
            m.padroes["SC"].nos.append((n, np.array([0.0, 0.0, -2500.0, 0, 0, 0])))
            m.padroes["TEMP"].nos.append((n, np.array([150.0, 80.0, 0.0, 0, 0, 0])))
    for f in pilares:
        x = m.juntas[m.barras[f]["i"]][0]
        L = h_pilar
        m.padroes["V0" if x == 0 else "V180"].barras.append(M.CargaBarra(f, M.DIRECOES["X"], [(0.0, L, 0.6, 0.6)]))
        m.padroes["V90"].barras.append(M.CargaBarra(f, M.DIRECOES["Y"], [(0.0, L, 0.3, 0.3)]))
        m.padroes["V270"].barras.append(M.CargaBarra(f, M.DIRECOES["Y"], [(0.0, L, -0.3, -0.3)]))
    rng = np.random.default_rng(26)
    for c in range(n_combos):
        casos = [("DEAD", 1.0 + 0.05 * (c % 5))] + [(p, round(float(rng.uniform(-1.4, 1.4)), 3)) for p in PADROES]
        M.definir_combinacao(m, f"C{c + 1}", [x for x in casos if x[1]], aco=c < n_strength)
    m.verificacao = {"Norma": "AISC 360-16", **({"KLGlobal": "Yes"} if kl_global else {})}
    return m
