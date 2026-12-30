"""Pórtico em U com mãos-francesas (modelo de teste genérico do casca-5): pilares W150X29.8 de 4 m, viga W150X29.8
de 6 m, mãos-francesas em tubo Ø 88,9 × 5,49 (pilar a 3,2 m → viga a 0,8 m da ponta), bases engastadas, carga na
viga 10 N/mm para baixo e 5 kN horizontal no topo do pilar esquerdo (padrão DEAD, sem peso próprio)."""
from __future__ import annotations


def portico_u():
    from nucleo import modelador as MD
    from nucleo.edicao.links_cargas import carga_distribuida, carga_nodal
    from nucleo.edicao.secoes import secao_para, secao_parametrica
    m = MD.novo_modelo()
    w = secao_para(m, "W150X29.8", "A36")
    m.secoes["TUBO3"] = secao_parametrica("TUBO3", "Pipe", "A36", 88.9, tw=5.49)
    P = {1: (0, 0, 0), 2: (0, 0, 4000), 3: (6000, 0, 4000), 4: (6000, 0, 0), 5: (0, 0, 3200), 6: (800, 0, 4000),
         7: (5200, 0, 4000), 8: (6000, 0, 3200)}
    n = {k: MD.adicionar_no(m, *p) for k, p in P.items()}
    fs = {}
    for k, (a, b, s) in {1: (1, 5, w), 4: (5, 2, w), 2: (2, 6, w), 5: (6, 7, w), 6: (7, 3, w), 3: (3, 8, w),
                         7: (8, 4, w), 8: (5, 6, "TUBO3"), 9: (8, 7, "TUBO3")}.items():
        fs[k] = MD.adicionar_barra(m, n[a], n[b], s)
    for j in (1, 4):
        MD.definir_apoio(m, n[j], (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    for k in (2, 5, 6):
        carga_distribuida(m, "DEAD", fs[k], "Gravity", 10.0)
    carga_nodal(m, "DEAD", n[2], [5000.0, 0, 0, 0, 0, 0])
    return m, n, fs
