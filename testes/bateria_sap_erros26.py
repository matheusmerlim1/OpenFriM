"""Bateria OpenFriM × SAP2000 (erros-26): modelos pequenos e genéricos (N, mm); valores em erros26_sap.json.

- link_var(k, ang): um conjunto pilar + viga ligados por um link de comprimento nulo (testes/bateria_sap_erros25.
  _pilar_viga) com as rigidezes k (U1 U2 U3 R1 R2 R3; True = fixo, None = livre) e ângulo ang; no SAP2000 o link é
  criado pela OAPI (oapi_link_var). VARIANTES isolam o P-Δ do link na flambagem (nucleo/links_pdelta).

    python -P -m testes.bateria_sap_erros26 <saida.json> [variante,…]    (roda no SAP2000, uma instância por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao.links_cargas import adicionar_link, definir_prop_link
from testes.bateria_sap_erros25 import K_LINK, _pilar_viga
from testes.bateria_sap_modelos import _base, _combo, _dist, _sec

K1, K2, K3 = K_LINK[:3]
VARIANTES = {
    "k6_a30": (K_LINK, 30.0), "k6_a0": (K_LINK, 0.0),
    "trans_a30": ([K1, K2, K3, True, True, True], 30.0),
    "rot_a30": ([True, True, True] + K_LINK[3:], 30.0),
    "u12": ([K1, K2, True, True, True, True], 0.0), "u13": ([K1, True, K3, True, True, True], 0.0),
    "t_k1e3": ([2e3, K2, K3, True, True, True], 0.0), "t_k1e6": ([2e6, K2, K3, True, True, True], 0.0),
    "t_k1e8": ([2e8, K2, K3, True, True, True], 0.0),
    "t_fixo": ([True, K2, K3, True, True, True], 0.0),
    "u1fixo_a30": ([True, K2, K3] + K_LINK[3:], 30.0), "u3so": ([True, True, K3, True, True, True], 0.0),
    "u1so": ([K1, True, True, True, True, True], 0.0), "u2so": ([True, K2, True, True, True, True], 0.0),
}


def link_var(k, ang: float, com_link: bool = True):
    """Pilar W200X35.9 + viga W200X26.6 (10 N/mm; 6 kN em X, 4 kN em Y e 3 kN·m em Z no nó da viga junto ao link)."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    p = Padrao("P", 0.0)
    t, v = _pilar_viga(m, 0.0)
    p.barras.append(_dist(len(m.barras), 10.0, L=4000.0))
    p.nos.append((v, np.array([6000.0, 4000.0, 0, 0, 0, 3.0e6])))
    if com_link:
        adicionar_link(m, t, v, definir_prop_link(m, "MOLA", list(k)), ang)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def oapi_link_var(k, ang: float) -> dict:
    m = link_var(k, ang)
    lk = m.links[max(m.links)]
    return {"links": [{"nome": "L1", "i": m.nome_junta(lk["i"]), "j": m.nome_junta(lk["j"]), "k": list(k),
                       "ang": ang}]}


def _sap(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    k, ang = VARIANTES[nome]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(link_var(k, ang, False), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi_link_var(k, ang)))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", "1", "", str(t / "o.json"))
    return {"lambda_sap": [float(x["ScaleFactor"]) for x in T["FLAMB"]][:4], "pdelta_link": T.get("PDELTA_LINK")}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for nome in (sys.argv[2].split(",") if len(sys.argv) > 2 else VARIANTES):
        res.setdefault("link_pdelta", {})[nome] = _sap(nome)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
