"""Bateria OpenFriM × SAP2000 (erros-47): deformações impostas de barra (FRAME LOADS - STRAIN, DOF 1–6 da OAPI) com
PADRÃO DE NÓS (joint pattern) — o mesmo modelo do erros-46 (bateria_sap_erros46: W200X35.9, base engastada, pontas
com as translações presas; b0 com a ponta engastada), padrão SJ: na barra g (g = 1…6) a deformação de DOF g × o
padrão de nós PJ (valor 0,5 + 0,3·k no nó k: varia ao longo de cada barra). Valores em erros47_sap.json.

    python -P -m testes.bateria_sap_erros47 <saida.json>    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from nucleo.conversor_sap import Padrao
from testes import bateria_sap_erros46 as B46

STRAIN = {1: 5e-4, **B46.STRAIN}
TABELAS = ["FRAME LOADS - STRAIN", "JOINT PATTERN ASSIGNMENTS", "JOINT PATTERN DEFINITIONS"]
COMBOS = ("CSJ",)


def modelo():
    m, pontas = B46.modelo()
    m.padroes["SJ"] = Padrao("SJ", 0.0)
    m.casos["SJ"] = {"tipo": "LinStatic", "cargas": [("SJ", 1.0)]}
    m.combos["CSJ"] = {"tipo": "Linear Add", "aco": None, "casos": [("SJ", 1.0)]}
    return m, pontas


def oapi() -> str:
    m, _ = modelo()
    nomes = list(m.barras)
    pj = {m.nome_junta(j): 0.5 + 0.3 * k for k, j in enumerate(sorted(m.juntas))}
    st = [[m.nome_barra(nomes[g]), "SJ", f"strain{g}", v, "PJ"] for g, v in STRAIN.items()]
    return json.dumps({"padrao_nos": {"PJ": pj}, "temp_barra": st, "tabelas_modelo": TABELAS})


def s2k(pasta, tabelas: dict | None = None) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    arq = escrever_s2k(modelo()[0], Path(pasta) / "e47.$2k", limpo=True)
    return _trocar_tabelas(arq, tabelas) if tabelas else arq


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
    out["temp_tab"] = Tb.get("TEMP_TAB")
    return out


def resultados_of(pasta, tabelas: dict) -> dict:
    """Resultados do OpenFriM (como bateria_sap_erros46.resultados_of) do .$2k com as tabelas do SAP2000."""
    from unittest import mock
    with mock.patch.object(B46, "s2k", s2k), mock.patch.object(B46, "COMBOS", COMBOS):
        return B46.resultados_of(pasta, tabelas)


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.write_text(json.dumps(_rodar(), ensure_ascii=False, indent=0), encoding="utf-8")
    print("ok")
