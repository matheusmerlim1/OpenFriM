"""Bateria OpenFriM × SAP2000 (erros-42): EIXOS LOCAIS AVANÇADOS de barra (FRAME LOCAL AXES ASSIGNMENTS 2 -
ADVANCED) — antes só avisados ("só o ângulo foi lido").

Oito balanços W200X35.9 engastados (N, mm), em várias direções, cada um com força na ponta (1, 2, −3 kN). Os eixos
avançados vão pela OAPI (FrameObj.SetLocalAxesAdvanced, testes/sap_oapi_eixos) no modelo aberto; o SAP2000 devolve
as tabelas como ele as grava (T["EIXOS_TAB"]), a matriz de cada barra (MATRIZ_BARRA) e os esforços. O .$2k do
OpenFriM é o mesmo com essas tabelas (_trocar_tabelas). Valores em erros42_eixos_sap.json.

    python -P -m testes.bateria_sap_erros42_eixos <saida.json>"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _sec

# (ponta − base em mm, eixos avançados [plano, opção, [dir1, dir2], [nó1, nó2] (índices de barra: ponta), vetor],
#  ângulo) — dir: ±1 ±X, ±2 ±Y, ±3 ±Z (OAPI)
BARRAS = [((0, 0, 3000), [12, 1, [2, 1], [], [0, 0, 0]], 0.0),
          ((3000, 0, 0), [13, 1, [3, 2], [], [0, 0, 0]], 0.0),
          ((2000, 1500, 2500), [12, 1, [-1, 3], [], [0, 0, 0]], 0.0),
          ((0, 3000, 0), [12, 1, [3, 1], [], [0, 0, 0]], 30.0),
          ((0, 0, 3000), [12, 1, [3, 1], [], [0, 0, 0]], 0.0),
          ((1500, -2000, 2000), [12, 2, [0, 0], [0, 1], [0, 0, 0]], 0.0),
          ((-1000, 2500, 1500), [13, 3, [0, 0], [], [1, -1, 0.5]], 0.0),
          ((3000, 0, 0), [12, 1, [-3, 1], [], [0, 0, 0]], -20.0)]
COMBOS = ("C1",)


def modelo():
    m = _base(0.0)
    _sec(m, "V", "W200X35.9")
    p = Padrao("P", 0.0)
    pontas = []
    for k, (d, _, _) in enumerate(BARRAS):
        a = NB.adicionar_no(m, 6000.0 * k, 0.0, 0.0)
        b = NB.adicionar_no(m, 6000.0 * k + d[0], float(d[1]), float(d[2]))
        m.restricoes[a] = FIXO
        NB.adicionar_barra(m, a, b, "V")
        p.nos.append((b, np.array([1000.0, 2000.0, -3000.0, 0, 0, 0])))
        pontas.append(b)
    m.padroes["P"] = p
    m.casos["P"] = {"tipo": "LinStatic", "cargas": [("P", 1.0)]}
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    return m, pontas


def oapi() -> str:
    m, pontas = modelo()
    nomes = list(m.barras)
    av = [[m.nome_barra(nomes[k]), pl, op, "GLOBAL", dirs, [m.nome_junta(pontas[i]) for i in pts] or ["", ""], vet]
          for k, (_, (pl, op, dirs, pts, vet), _) in enumerate(BARRAS)]
    ang = {m.nome_barra(nomes[k]): a for k, (_, _, a) in enumerate(BARRAS) if a}
    return json.dumps({"eixos_avancados": av, "angulo_barra": ang, "matriz_barra": [m.nome_barra(f) for f in nomes]})


def s2k(pasta, tabelas: dict | None = None) -> Path:
    """tabelas = as "FRAME LOCAL AXES …" como o SAP2000 as gravou (None: o .$2k sem eixos, o que vai ao SAP2000)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    arq = escrever_s2k(modelo()[0], Path(pasta) / "eixos.$2k", limpo=True)
    return _trocar_tabelas(arq, tabelas) if tabelas else arq


def _rodar() -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(s2k(t), t / "out.json", "nenhum", "ASD", "C1", "", "", oapi(), abertura_s=120.0)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    out = {k: r[k] for k in ("reacoes", "desloc", "pontas")}
    out["tabelas"], out["matriz"] = Tb.get("EIXOS_TAB"), Tb.get("MATRIZ_BARRA")
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.write_text(json.dumps(_rodar(), ensure_ascii=False, indent=0), encoding="utf-8")
    print("ok")
