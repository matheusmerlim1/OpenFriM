"""Bateria OpenFriM × SAP2000 (erros-24): modelos pequenos e genéricos (N, mm); valores em erros24_sap.json."""
from __future__ import annotations

from nucleo.conversor_sap import Padrao
from testes.bateria_sap_erros23 import pd_espacial

MODS = ({"WMod": 1.5, "I2Mod": 2.0}, {"JMod": 0.3, "A2Mod": 0.5, "A3Mod": 0.5}, {"I3Mod": 0.6, "AMod": 0.7},
        {"WMod": 3.0, "MMod": 2.0, "I2Mod": 0.5})


def modificadores():
    """Pórtico espacial de 4 pilares (pd_espacial com 80 kN por topo) com peso próprio e modificadores de
    propriedade da barra alternados (MODS): peso (WMod), inércias, torção, áreas de cortante, área e massa."""
    m = pd_espacial(80000.0)
    m.padroes["DEAD"] = Padrao("DEAD", 1.0)
    m.combos["C1"]["casos"] = [("P", 1.0), ("DEAD", 1.0)]
    for k, f in enumerate(sorted(m.barras)):
        m.barras[f]["mod"] = dict(MODS[k % 4])
    return m
