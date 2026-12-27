"""Bateria OpenFriM × SAP2000 (erros-26): modelos pequenos e genéricos (N, mm); valores em erros26_sap.json.

- link_var(k, ang): um conjunto pilar + viga ligados por um link de comprimento nulo (testes/bateria_sap_erros25.
  _pilar_viga) com as rigidezes k (U1 U2 U3 R1 R2 R3; True = fixo, None = livre) e ângulo ang; no SAP2000 o link é
  criado pela OAPI (oapi_link_var). VARIANTES isolam o P-Δ do link na flambagem (nucleo/links_pdelta).
- mola_recalque_local(): o apoio_local() do erros-25 com molas de nó nos eixos locais (e uma GLOBAL num nó com
  eixos) e recalques Local/GLOBAL em nós com eixos; no SAP2000 tudo isso é criado pela OAPI (oapi_mola_recalque).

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


EIXOS_26 = {8: (0.0, 0.0, 60.0)}                             # além dos do erros-25 (nós 1, 3, 4)
MOLAS_26 = {4: ([2.0e3, 5.0e2, 1.0e3, 0.0, 0.0, 0.0], True),     # topo sem apoio, eixos (45°, 0, 0): Local
            1: ([0.0, 3.0e3, 0.0, 0.0, 0.0, 0.0], True),         # base 1: U2 local livre → mola Local
            8: ([1.5e3, 0.0, 0.0, 0.0, 0.0, 0.0], False)}        # topo com eixos (0, 0, 60°): mola GLOBAL
RECALQUES_26 = [(1, [0.0, 2.0, -5.0, 0.0, 0.0, 0.0], "Local"),   # U2 pela mola, U3 no apoio local
                (3, [0.0, 0.0, -4.0, 0.0, 0.0, 0.0], "GLOBAL")]  # Z global no apoio inclinado (só o que é preso)


def mola_recalque_local(com_local: bool = True):
    """apoio_local() do erros-25 (sem as cargas locais) + MOLAS_26 e RECALQUES_26 no padrão P."""
    from nucleo import apoio_local as AL
    from testes.bateria_sap_erros25 import EIXOS, apoio_local
    m = apoio_local(com_local)
    if not com_local:
        return m
    m.eixos_no.update(EIXOS_26)
    m.molas_no = {j: list(k) for j, (k, _) in MOLAS_26.items()}
    m.molas_no_local = {j for j, (_, loc) in MOLAS_26.items() if loc}
    for j, U, cs in RECALQUES_26:
        m.padroes["P"].recalques.append((j, AL.recalque_local(m, j, U, cs, {1} if j == 1 else ())[0]))
    assert set(EIXOS) | set(EIXOS_26) == set(m.eixos_no)
    return m


def oapi_mola_recalque() -> dict:
    from testes.bateria_sap_erros25 import oapi_apoio_local
    ops = oapi_apoio_local()
    ops["eixos_no"].update({str(j): list(v) for j, v in EIXOS_26.items()})
    ops["carga_no"] = []
    ops["matriz_no"] = []
    ops["mola_no"] = {str(j): [k, loc] for j, (k, loc) in MOLAS_26.items()}
    ops["recalque"] = [[str(j), "P", U, cs] for j, U, cs in RECALQUES_26]
    return ops


def sap_mola_recalque() -> dict:
    """SAP2000: reações, deslocamentos e pontas (formato de testes/usuarios/sap_comparar) e λ."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(mola_recalque_local(False), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi_mola_recalque()))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", "1", "", str(t / "o.json"))
    r = converter({"JOINT REACTIONS": T["REACOES"], "JOINT DISPLACEMENTS": T["DESLOC"],
                   "ELEMENT FORCES - FRAMES": T["FORCAS"]}, ["C1"])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    out["lambda_sap"] = [float(x["ScaleFactor"]) for x in T["FLAMB"]][:4]
    return out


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
    for nome in (sys.argv[2].split(",") if len(sys.argv) > 2 else [*VARIANTES, "mola_recalque"]):
        if nome == "mola_recalque":
            res["mola_recalque"] = sap_mola_recalque()
        else:
            res.setdefault("link_pdelta", {})[nome] = _sap(nome)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
