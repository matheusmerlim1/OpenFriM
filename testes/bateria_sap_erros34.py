"""Bateria OpenFriM × SAP2000 (erros-34): a rigidez de MEMBRANA (u, v e giro normal θz) de UM elemento de casca do
SAP2000, coluna a coluna. Os 4 nós com os 6 GDL presos; em cada padrão Pk um recalque unitário num GDL (k = 1..12:
U1, U2, R3 dos nós 1..4, nessa ordem; giro de 1e-3 rad) → as reações F1, F2, M3 dos 4 nós são a coluna k da matriz
(N/mm, N, N·mm/rad). Casos: "ret" (6 × 4 m) e "quad" (quadrilátero torto), chapa A36 de 10 mm no plano XY.
Também (caça erros-34): "mod" = o quadrado com modificadores de rigidez da área (AreaObj.SetModifiers) e os 6 GDL
de cada nó (K 24 × 24, U1 U2 U3 R1 R2 R3 por nó; "todos" = o mesmo sem modificadores); "temp" = o quadrilátero torto com ΔT = 10 °C na área
(AreaObj.SetLoadTemperature, padrão PT) → as reações dos 4 nós presos ("FT", 4 × 6).
Valores em erros34_sap.json: {caso: {"xy": nós, "K": matriz, "FT"?}}.

    python -P -m testes.bateria_sap_erros34 <saida.json> [caso,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from testes.bateria_sap_modelos import _base, _combo

CASOS = {"ret": [(0.0, 0.0), (6000.0, 0.0), (6000.0, 4000.0), (0.0, 4000.0)],
         "quad": [(0.0, 0.0), (6000.0, 500.0), (5000.0, 4000.0), (-500.0, 3500.0)],
         "quadrado": [(0.0, 0.0), (1000.0, 0.0), (1000.0, 1000.0), (0.0, 1000.0)]}
GIRO = 1e-3
GDL = [(n, d) for n in range(4) for d in (0, 1, 5)]           # U1, U2, R3 de cada nó
TODOS = [(n, d) for n in range(4) for d in range(6)]
MOD = [0.5, 0.7, 0.3, 0.4, 0.6, 0.8, 0.9, 0.2, 1.0, 1.0]      # f11 f22 f12 m11 m22 m12 v13 v23 massa peso
EXTRA = {"todos": ("quadrado", TODOS, {}), "mod": ("quadrado", TODOS, {"mod_area": {"1": MOD}}),
         "temp": ("quad", [], {"temp_area": [["1", "PT", 10.0]]})}


def modelo(nome: str, gdl=GDL):
    from nucleo.conversor_sap import Padrao
    from nucleo.edicao import areas as EA
    from nucleo.edicao import nos_barras as NB
    m = _base(0.0)
    EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
    ids = [NB.adicionar_no(m, x, y, 0.0) for x, y in CASOS[nome]]
    EA.adicionar_area(m, ids, "CH")
    m.malha_area = 1e6                                     # um elemento só (sem malha automática)
    for i in ids:
        m.restricoes[i] = (True,) * 6
    for k in range(len(gdl)):
        m.padroes[f"P{k + 1}"] = Padrao(f"P{k + 1}", 0.0)
    m.padroes["PT"] = Padrao("PT", 0.0)
    _combo(m, [("DEAD", 1.0)])
    return m, ids


def _rodar(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    geo, gdl, ops = EXTRA.get(nome, (nome, GDL, {}))
    m, ids = modelo(geo, gdl)
    rec = []
    for k, (n, d) in enumerate(gdl):
        v = [0.0] * 6
        v[d] = GIRO if d > 2 else 1.0
        rec.append([str(ids[n]), f"P{k + 1}", v, "GLOBAL"])
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        arq = escrever_s2k(m, t / "s.$2k", limpo=True)
        casos = "+".join(["C1", "PT"] + [f"P{k + 1}" for k in range(len(gdl))])
        Tb = rodar(arq, t / "out.json", "nenhum", "ASD", casos, "", "", json.dumps(dict(ops, recalque=rec)))
    K = [[0.0] * len(gdl) for _ in gdl]
    FT = [[0.0] * 6 for _ in ids]
    nomes = ("F1", "F2", "F3", "M1", "M2", "M3")
    for x in Tb["REACOES"]:
        caso = str(x["OutputCase"])
        n = [int(i) for i in ids].index(int(float(x["Joint"])))
        if caso == "PT":
            FT[n] = [float(x[c]) for c in nomes]
        if not caso.startswith("P") or caso == "PT":
            continue
        k = int(caso[1:]) - 1
        esc = GIRO if gdl[k][1] > 2 else 1.0
        for j, (nj, d) in enumerate(gdl):
            if nj == n:
                K[j][k] = float(x[nomes[d]]) / esc                                  # o .$2k em N, mm
    out = {"xy": CASOS[geo], "K": K, "log": Tb.get("LOG")}
    if "temp_area" in ops:
        out.update(FT=FT, tab=Tb.get("TAB_AREA"))
    if "mod_area" in ops:
        out.update(mod=MOD, tab=Tb.get("TAB_AREA"))
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(CASOS) + list(EXTRA)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
