"""Bateria OpenFriM × SAP2000 (erros-22): modelos pequenos e genéricos (N, mm).

- mecanismo(): nós entre duas barras com o mesmo GDL (T, P, V2) solto dos dois lados — nenhuma carga empurra os
  mecanismos. (A barra com o GDL solto nas DUAS pontas o SAP2000 não aceita: o programa a parte no meio e cai neste
  caso — nucleo/liberacoes_instaveis);
- mecanismo_carregado(): o nó com a torção solta recebe um momento torsor (a carga empurra o mecanismo);
- molas_ptv(): mola de rigidez parcial em P, V2, V3 e T na ponta da barra (Partial Fixity do SAP2000).
Os valores do SAP2000 ficam em erros22_sap.json (testes/sap_rodar_norma.py, instância própria e oculta)."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec

LADO = np.array([0.0, 1.0, 0.0])           # carga em Y global (eixo local 3 da viga horizontal)


def _no_solto(m, y: float, g: str, carga, p: Padrao) -> int:
    """Duas barras de 3 m engastadas nas pontas de fora; o GDL g (P, V2 ou T) solto no nó do meio pelos dois lados
    (cada barra é estável — o SAP2000 aceita; o nó do meio é um mecanismo) e a carga nodal no nó do meio."""
    a, c, b = (NB.adicionar_no(m, x, y, 0) for x in (0, 3000, 6000))
    f1, f2 = NB.adicionar_barra(m, a, c, "V"), NB.adicionar_barra(m, c, b, "V")
    m.restricoes[a] = m.restricoes[b] = FIXO
    m.barras[f1]["rel_j"] = (g + "J",)
    m.barras[f2]["rel_i"] = (g + "I",)
    p.nos.append((c, np.array(carga, float)))
    return c


def mecanismo():
    """Nós com a torção, o axial e o cortante V2 soltos dos dois lados; a carga do nó não empurra o mecanismo."""
    m = _base(0.0)
    _sec(m, "V", "W200X22.5")
    p = Padrao("P", 0.0)
    _no_solto(m, 0, "T", [0, 0, -8000.0, 0, 0, 0], p)
    _no_solto(m, 1000, "P", [0, 2000.0, -8000.0, 0, 0, 0], p)
    _no_solto(m, 2000, "V2", [0, 3000.0, 0, 0, 0, 0], p)      # V2 = vertical; carga em Y (V3)
    for k in range(3):                                         # carga distribuída nas barras, fora do mecanismo
        p.barras.append(_dist(2 * k + 1, 2.0, L=3000.0, dirv=LADO))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def mecanismo_carregado():
    """O nó com a torção solta dos dois lados recebe um momento torsor (a carga empurra o mecanismo)."""
    m = _base(0.0)
    _sec(m, "V", "W200X22.5")
    p = Padrao("P", 0.0)
    _no_solto(m, 0, "T", [0, 0, -8000.0, 1.0e6, 0, 0], p)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def molas_ptv(so=None):
    """Para cada mola (P, V2, V3 ou T numa ponta; V2 com M3 juntos): barras a–c (rígida) e c–b (com a mola), de 3 m
    cada, engastadas nas pontas de fora; carga distribuída nas duas direções e força/torsor no nó c."""
    m = _base(0.0)
    _sec(m, "V", "W200X22.5")
    p = Padrao("P", 0.0)
    casos = ((("PJ",), {"PJ": 5.0e4}), (("V2J",), {"V2J": 2.0e3}), (("V3I",), {"V3I": 1.0e3}),
             (("TI",), {"TI": 5.0e7}), (("V2J", "M3J"), {"V2J": 3.0e3, "M3J": 1.0e9}))
    for k, (rel, mola) in enumerate(casos):
        if so is not None and k not in so:                    # só alguns casos (investigação)
            continue
        y = 1000.0 * k
        a, c, b = (NB.adicionar_no(m, x, y, 0) for x in (0, 3000, 6000))
        NB.adicionar_barra(m, a, c, "V")
        f = NB.adicionar_barra(m, c, b, "V")
        m.restricoes[a] = m.restricoes[b] = FIXO
        m.barras[f]["rel_i" if rel[0].endswith("I") else "rel_j"] = rel
        m.barras[f]["mola"] = dict(mola)
        p.barras.append(_dist(f, 4.0, L=3000.0))
        p.barras.append(_dist(f, 1.5, L=3000.0, dirv=LADO))
        p.nos.append((c, np.array([20000.0, 3000.0, -6000.0, 2.0e6, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m
