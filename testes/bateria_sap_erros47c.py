"""Bateria OpenFriM × SAP2000 (erros-47): deformações impostas (FRAME LOADS - STRAIN) em barras com MOLA NA
LIBERAÇÃO (Partial Fixity). Barras W200X35.9 de 4 m em X, engastadas nas duas pontas; na ponta j: mola em M3 (1e9
N·mm/rad) com Curvature3 −2e-6 /mm e Strain12 1e-3 (barras 1 e 2), V2 + M3 (3e3 N/mm, 1e9) com Strain12 (3), torção
T (5e7 N·mm/rad) com Curvature1 2e-6 (4), M2 (5e8) com Curvature2 3e-6 (5) e axial P (5e4 N/mm) com Strain11 5e-4
(6). Padrão S = as deformações; Q = 4 N/mm em −Z em todas. Valores em erros47c_sap.json.

    python -P -m testes.bateria_sap_erros47c <saida.json>    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _dist, _sec

CASOS = ((("M3J",), {"M3J": 1.0e9}, "strain6", -2e-6), (("M3J",), {"M3J": 1.0e9}, "strain2", 1e-3),
         (("V2J", "M3J"), {"V2J": 3.0e3, "M3J": 1.0e9}, "strain2", 1e-3), (("TJ",), {"TJ": 5.0e7}, "strain4", 2e-6),
         (("M2J",), {"M2J": 5.0e8}, "strain5", 3e-6), (("PJ",), {"PJ": 5.0e4}, "strain1", 5e-4))
COMBOS = ("CS", "CQ")


def modelo():
    m = _base(0.0)
    _sec(m, "V", "W200X35.9")
    for p in ("S", "Q"):
        m.padroes[p] = Padrao(p, 0.0)
        m.casos[p] = {"tipo": "LinStatic", "cargas": [(p, 1.0)]}
        m.combos["C" + p] = {"tipo": "Linear Add", "aco": None, "casos": [(p, 1.0)]}
    for k, (rel, mola, _, _) in enumerate(CASOS):
        a = NB.adicionar_no(m, 0.0, 2000.0 * k, 0.0)
        b = NB.adicionar_no(m, 4000.0, 2000.0 * k, 0.0)
        m.restricoes[a] = m.restricoes[b] = FIXO
        f = NB.adicionar_barra(m, a, b, "V")
        m.barras[f]["rel_j"] = rel
        m.barras[f]["mola"] = dict(mola)
        m.padroes["Q"].barras.append(_dist(f, 4.0, L=4000.0))
    return m


def oapi() -> str:
    m = modelo()
    st = [[m.nome_barra(f), "S", c[2], c[3], ""] for f, c in zip(m.barras, CASOS)]
    return json.dumps({"temp_barra": st, "tabelas_modelo": ["FRAME LOADS - STRAIN"]})


def s2k(pasta, tabelas: dict | None = None) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    arq = escrever_s2k(modelo(), Path(pasta) / "e47c.$2k", limpo=True)
    return _trocar_tabelas(arq, {"FRAME LOADS - STRAIN": tabelas["FRAME LOADS - STRAIN"]}) if tabelas else arq


def _rodar() -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(s2k(t), t / "out.json", "nenhum", "ASD", "+".join(COMBOS), "", "", oapi(), abertura_s=120.0)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    out = {k: r[k] for k in ("reacoes", "desloc", "pontas")}
    out["tabelas"], out["log"] = Tb.get("TABELAS_MODELO"), Tb.get("LOG")
    return out


def resultados_of(pasta, tabelas: dict) -> dict:
    from unittest import mock
    from testes import bateria_sap_erros46 as B46
    with mock.patch.object(B46, "s2k", s2k), mock.patch.object(B46, "COMBOS", COMBOS):
        return B46.resultados_of(pasta, tabelas)


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.write_text(json.dumps(_rodar(), ensure_ascii=False, indent=0), encoding="utf-8")
    print("ok")
