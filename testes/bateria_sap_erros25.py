"""Bateria OpenFriM × SAP2000 (erros-25): modelos pequenos e genéricos (N, mm); valores em erros25_sap.json.

- link_mola(): link de comprimento nulo com mola (rigidez finita) entre dois nós livres — o pilar e a viga só se
  ligam por ele; no SAP2000 o link é criado pela OAPI (OAPI_LINK) num modelo exportado sem ele;
- apoio_local(): apoios nos eixos locais do nó (apoio inclinado) e cargas nodais em CoordSys=Local; no SAP2000 os
  eixos, as restrições e as cargas locais são criados pela OAPI (oapi_local()) num modelo exportado sem eles."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.links_cargas import adicionar_link, definir_prop_link
from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec

K_LINK = [2.0e4, 5.0e3, 8.0e3, 4.0e9, 1.5e9, 2.5e9]       # U1 U2 U3 (N/mm) R1 R2 R3 (N·mm/rad), eixos do link
K_LINK_FIXO = [True, None, 8.0e3, 4.0e9, 1.5e9, 2.5e9]     # U1 (Z) fixo, U2 (X) livre


def _pilar_viga(m, x0: float, ang: float = 0.0):
    """Pilar W200X35.9 de 3 m (base engastada) + nó coincidente no topo com viga W200X26.6 de 4 m em X até um
    apoio de 2º gênero (com R1 preso); devolve (topo do pilar, ponta da viga)."""
    a, t = NB.adicionar_no(m, x0, 0, 0), NB.adicionar_no(m, x0, 0, 3000)
    v, e = NB.adicionar_no(m, x0, 0, 3000, tol=-1.0), NB.adicionar_no(m, x0 + 4000, 0, 3000)   # v: coincidente
    p = NB.adicionar_barra(m, a, t, "P")
    if ang:
        m.barras[p]["ang"] = ang
    NB.adicionar_barra(m, v, e, "V")
    m.restricoes[a] = FIXO
    m.restricoes[e] = (True, True, True, True, False, False)
    return t, v


def link_mola(com_link: bool = True):
    """Dois conjuntos pilar + viga (x = 0 e x = 10 m): no 1º o link tem as 6 rigidezes finitas (K_LINK, ângulo
    30°), no 2º U1 fixo, U2 livre e o resto finito (K_LINK_FIXO). Cargas: 10 N/mm na viga, 6 kN em X e 4 kN em Y no
    nó da viga junto ao link e momento de 3 kN·m em torno de Z."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    p = Padrao("P", 0.0)
    for x0, k, ang in ((0.0, K_LINK, 30.0), (10000.0, K_LINK_FIXO, 0.0)):
        t, v = _pilar_viga(m, x0)
        p.barras.append(_dist(len(m.barras), 10.0, L=4000.0))
        p.nos.append((v, np.array([6000.0, 4000.0, 0, 0, 0, 3.0e6])))
        if com_link:
            nome = definir_prop_link(m, f"MOLA{int(x0)}", list(k))
            adicionar_link(m, t, v, nome, ang)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def oapi_link() -> dict:
    """Os links de link_mola() pela OAPI (nós pelo nome do .$2k)."""
    m = link_mola(True)
    return {"links": [{"nome": f"L{k}", "i": m.nome_junta(lk["i"]), "j": m.nome_junta(lk["j"]),
                       "k": list(m.props_link[lk["prop"]]["gdl"]), "ang": lk.get("ang", 0.0)}
                      for k, lk in sorted(m.links.items())]}
