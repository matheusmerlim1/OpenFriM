"""Bateria OpenFriM × SAP2000 (erros-47): deformações impostas (FRAME LOADS - STRAIN) e temperatura em barras com
OFFSETS de ponta (trecho rígido: FRAME OFFSET ALONG LENGTH, L1 = 300 mm, L2 = 500 mm). Barras W200X35.9 de 4 m em X,
engastadas em i e só com as translações presas em j, rigid zone factor 0, 0,5 e 1 (b0, b1, b2); padrões:
E = Strain11 5e-4, K = Curvature3 −2e-6 /mm, G = Strain12 1e-3, T = ΔT 30 °C; carga Q = 10 N/mm em −Z (a mesma
barra, para comparar o trecho rígido com carga). Valores em erros47b_sap.json.

    python -P -m testes.bateria_sap_erros47b <saida.json>    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaBarra, Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _sec

PRESO = (True, True, True, False, False, False)
RZ = (0.0, 0.5, 1.0)
CARGAS = {"E": ("strain1", 5e-4), "K": ("strain6", -2e-6), "G": ("strain2", 1e-3), "T": ("temp", 30.0)}
COMBOS = tuple("C" + p for p in (*CARGAS, "Q"))


def modelo():
    m = _base(0.0)
    _sec(m, "V", "W200X35.9")
    for k, rz in enumerate(RZ):
        a = NB.adicionar_no(m, 0.0, 3000.0 * k, 0.0)
        b = NB.adicionar_no(m, 4000.0, 3000.0 * k, 0.0)
        m.restricoes[a], m.restricoes[b] = FIXO, PRESO
        f = NB.adicionar_barra(m, a, b, "V")
        m.barras[f]["off"] = (300.0, 500.0, rz)
    for p in (*CARGAS, "Q"):
        m.padroes[p] = Padrao(p, 0.0)
        m.casos[p] = {"tipo": "LinStatic", "cargas": [(p, 1.0)]}
        m.combos["C" + p] = {"tipo": "Linear Add", "aco": None, "casos": [(p, 1.0)]}
    for f in m.barras:
        m.padroes["Q"].barras.append(CargaBarra(f, np.array([0.0, 0.0, -1.0]), [(0.0, 4000.0, 10.0, 10.0)]))
    return m


def oapi() -> str:
    m = modelo()
    st = [[m.nome_barra(f), p, t, v, ""] for p, (t, v) in CARGAS.items() for f in m.barras]
    return json.dumps({"temp_barra": st, "tabelas_modelo": ["FRAME LOADS - STRAIN", "FRAME LOADS - TEMPERATURE"]})


def s2k(pasta, tabelas: dict | None = None) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    arq = escrever_s2k(modelo(), Path(pasta) / "e47b.$2k", limpo=True)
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
