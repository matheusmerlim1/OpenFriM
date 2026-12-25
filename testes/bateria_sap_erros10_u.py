"""Bateria OpenFriM × SAP2000 da caça de erros 10 (25/dez): U (Channel) de catálogo FORA da biblioteca do SAP2000 com
as propriedades das dimensões, como o SAP2000 (props_sap.u_pelas_dimensoes; valores do SAP2000 26 em
bateria_sap_erros10_u.json — o SAP2000 não é preciso para rodar). Mesmo pórtico espacial do portico_upe da erros-8
(pilares girados 30°, viga no ponto de inserção 8), com outras famílias:

- portico_upn: UPN200 (ArcelorMittal, mesa inclinada: o SAP2000 usa a espessura média como constante);
- portico_pfc: PFC200X90X30 (ArcelorMittal, abas paralelas);
- portico_gerdau: U152.4X12.2-GERDAU (U americano laminado, mesa inclinada)."""
from __future__ import annotations

import numpy as np

from nucleo.conversor_sap import Padrao
from testes.bateria_sap_erros7 import _portico
from testes.bateria_sap_modelos import _base, _combo, _dist, _sec


def _portico_u(perfil: str, f: float = 1.0):
    """Pórtico espacial de U do perfil (catálogo), cargas × f."""
    m = _base()
    _sec(m, "U", perfil)
    m.secoes["U"]["Perfil"] = perfil                 # como secao_para (não vai para o .$2k)
    (a, b, c, d), (p1, p2, v) = _portico(m, "U", "U")
    m.barras[p1]["ang"] = m.barras[p2]["ang"] = 30.0
    m.barras[v]["cardinal"] = 8
    p = Padrao("P", 0.0)
    p.barras.append(_dist(v, 4.0 * f, L=4000.0))
    p.nos += [(c, np.array([4000.0 * f, 2000.0 * f, 0, 0, 0, 0])), (d, np.array([0, 1500.0 * f, -3000.0 * f, 0, 0, 0]))]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


def portico_upn():
    return _portico_u("UPN200")


def portico_pfc():
    return _portico_u("PFC200X90X30")


def portico_gerdau():
    return _portico_u("U152.4X12.2-GERDAU", 0.4)


CASOS = {"portico_upn": portico_upn, "portico_pfc": portico_pfc, "portico_gerdau": portico_gerdau}
FLAMB = tuple(CASOS)
RAZOES = tuple(CASOS)
