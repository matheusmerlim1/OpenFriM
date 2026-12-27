"""Bateria OpenFriM × SAP2000 (erros-35): (1) as tabelas AREA LOADS - TEMPERATURE e AREA STIFFNESS MODIFIERS
GRAVADAS PELO PROGRAMA no .$2k (antes só feitas pela OAPI): o SAP2000 as abre e dá os mesmos resultados;
(2) a rigidez de PLACA (w, θx, θy) de um elemento de casca do SAP2000 em outras espessuras, Shell-Thin e
retângulo — para identificar a formulação de flexão (Shell-Thick ≠ MITC4, erros-34).

Casos:
- "temp_s2k": o quadrilátero torto, 4 nós presos, ΔT = 10 °C no padrão DEAD gravado no .$2k → reações (C1);
- "mod_s2k": o quadrado com os modificadores de membrana do caso "mod" (erros34) no .$2k, nós 1 e 4 presos, os outros só no
  plano, Fx = 10 kN no nó 2 e Fy = 10 kN no nó 3 → deslocamentos (C1);
- "placa_t<t>" / "placa_fina" / "placa_ret": K 12 × 12 da placa (U3, R1, R2 por nó; recalque unitário/1e-3 rad
  em cada GDL, os 24 GDL presos), espessura t (Shell-Thick), Shell-Thin (t = 10) e retângulo 2 × 1 m (t = 10).
Valores em erros35_sap.json.

    python -P -m testes.bateria_sap_erros35 <saida.json> [caso,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from testes.bateria_sap_erros34 import MOD, modelo

GIRO = 1e-3
PLACA = [(n, d) for n in range(4) for d in (2, 3, 4)]
RET = [(0.0, 0.0), (2000.0, 0.0), (2000.0, 1000.0), (0.0, 1000.0)]
NOMES = ("F1", "F2", "F3", "M1", "M2", "M3")


def _placa(t: float, tipo_sap: str = "", geo=None):
    m, ids = modelo("quadrado", PLACA)
    s = m.secoes_area["CH"]
    s["espessura"] = float(t)
    if tipo_sap:
        s["sap_tipo"] = tipo_sap
    if geo:
        for i, (x, y) in zip(ids, geo):
            m.juntas[i][:2] = (x, y)
    return m, ids


PLACAS = {"placa_t1": (1.0, "", None), "placa_t100": (100.0, "", None), "placa_t10": (10.0, "", None),
          "placa_fina": (10.0, "Shell-Thin", None), "placa_ret": (10.0, "", RET)}


def _rodar_placa(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, ids = _placa(*PLACAS[nome])
    rec = []
    for k, (n, d) in enumerate(PLACA):
        v = [0.0] * 6
        v[d] = GIRO if d > 2 else 1.0
        rec.append([str(ids[n]), f"P{k + 1}", v, "GLOBAL"])
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        arq = escrever_s2k(m, t / "s.$2k", limpo=True)
        casos = "+".join(["C1"] + [f"P{k + 1}" for k in range(len(PLACA))])
        Tb = rodar(arq, t / "out.json", "nenhum", "ASD", casos, "", "", json.dumps({"recalque": rec}))
    K = [[0.0] * len(PLACA) for _ in PLACA]
    for x in Tb["REACOES"]:
        caso = str(x["OutputCase"])
        if not caso.startswith("P"):
            continue
        n = [int(i) for i in ids].index(int(float(x["Joint"])))
        k = int(caso[1:]) - 1
        esc = GIRO if PLACA[k][1] > 2 else 1.0
        for j, (nj, d) in enumerate(PLACA):
            if nj == n:
                K[j][k] = float(x[NOMES[d]]) / esc
    return {"xy": [list(map(float, m.juntas[i][:2])) for i in ids], "t": PLACAS[nome][0],
            "tipo": PLACAS[nome][1] or "Shell-Thick", "K": K, "log": Tb.get("LOG")}


def modelo_s2k(nome: str):
    """O modelo do caso temp_s2k/mod_s2k (o teste do programa usa o mesmo)."""
    import numpy as np
    if nome == "temp_s2k":
        m, ids = modelo("quad", [])
        m.padroes["DEAD"].temp_areas.append((list(m.areas)[0], 1.17e-5 * 10.0))
        return m, ids
    m, ids = modelo("quadrado", [])
    m.areas[list(m.areas)[0]]["mod"] = list(MOD[:3]) + [1.0] * 7       # só membrana (flexão: aviso)
    for k, i in enumerate(ids):
        m.restricoes[i] = (True,) * 6 if k in (0, 3) else (False, False, True, True, True, False)
    m.padroes["DEAD"].nos += [(ids[1], np.array([10000.0, 0, 0, 0, 0, 0])), (ids[2], np.array([0, 10000.0, 0, 0, 0, 0]))]
    return m, ids


def _rodar_s2k(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, ids = modelo_s2k(nome)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        arq = escrever_s2k(m, t / "s.$2k", limpo=True)
        Tb = rodar(arq, t / "out.json", "nenhum", "ASD", "C1")
    nj = [int(i) for i in ids]
    out = {"reacoes": {}, "desloc": {}, "log": Tb.get("LOG")}
    for x in Tb.get("REACOES", []):
        if str(x["OutputCase"]) == "C1":
            out["reacoes"][nj.index(int(float(x["Joint"])))] = [float(x[c]) for c in NOMES]
    for x in Tb.get("DESLOC", []):
        if str(x.get("OutputCase")) == "C1":
            out["desloc"][nj.index(int(float(x["Joint"])))] = [float(x[c]) for c in ("U1", "U2", "U3", "R1", "R2", "R3")]
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else ["temp_s2k", "mod_s2k", *PLACAS]
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar_placa(n) if n in PLACAS else _rodar_s2k(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
