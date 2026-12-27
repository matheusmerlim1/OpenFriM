"""Bateria OpenFriM × SAP2000 (erros-32): carga de área "Uniform to Frame" (área sem rigidez, seção None) repartida
às vigas das bordas — one way e two way — em painéis retangulares e não retangulares, borda com nó intermediário e
borda sem viga. Cada painel: vigas W200X35.9 nas bordas, cantos com as translações presas, q = 5 kN/m² (Gravity).
Valores em erros32_sap.json (reações, deslocamentos e pontas das barras de C1).

    python -P -m testes.bateria_sap_erros32 <saida.json> [painel,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from nucleo.conversor_sap import Padrao
from testes.bateria_sap_modelos import _base, _combo, _sec

T, F = True, False
PINO = (T, T, T, F, F, F)
RET = [(0.0, 0.0), (6000.0, 0.0), (6000.0, 4000.0), (0.0, 4000.0)]
# painel → (cantos (mm; z = 0 se omitido), distribuição, opções: "meio" = nó intermediário na borda 0 em x = 2500;
# "sem" = borda sem viga; "normal" = carga normal à área; "+Y" = carga em +Y — senão Gravity)
PAINEIS = {
    "ret2": (RET, "Two way", ()),
    "trap2": ([(0.0, 0.0), (6000.0, 0.0), (4500.0, 4000.0), (1500.0, 4000.0)], "Two way", ()),
    "quad2": ([(0.0, 0.0), (6000.0, 500.0), (5000.0, 4000.0), (-500.0, 3500.0)], "Two way", ()),
    "tri2": ([(0.0, 0.0), (6000.0, 0.0), (2000.0, 4000.0)], "Two way", ()),
    "meio2": (RET, "Two way", ("meio",)),
    "sem2": (RET, "Two way", ("sem",)),
    "ret1": (RET, "One way", ()),
    "trap1": ([(0.0, 0.0), (6000.0, 0.0), (4500.0, 4000.0), (1500.0, 4000.0)], "One way", ()),
    "quad1": ([(0.0, 0.0), (6000.0, 500.0), (5000.0, 4000.0), (-500.0, 3500.0)], "One way", ()),
    "tri1": ([(0.0, 0.0), (6000.0, 0.0), (2000.0, 4000.0)], "One way", ()),
    "obt2": ([(0.0, 0.0), (6000.0, 0.0), (7500.0, 2000.0)], "Two way", ()),
    "dardo2": ([(0.0, 0.0), (6000.0, 0.0), (3000.0, 1500.0), (3000.0, 4000.0)], "Two way", ()),
    "pent2": ([(0.0, 0.0), (6000.0, 0.0), (7000.0, 3000.0), (3000.0, 5000.0), (-1000.0, 3000.0)], "Two way", ()),
    "pent1": ([(0.0, 0.0), (6000.0, 0.0), (7000.0, 3000.0), (3000.0, 5000.0), (-1000.0, 3000.0)], "One way", ()),
    "incl2": ([(0.0, 0.0, 0.0), (6000.0, 0.0, 0.0), (6000.0, 4000.0, 2000.0), (0.0, 4000.0, 2000.0)], "Two way", ()),
    "incl1": ([(0.0, 0.0, 0.0), (6000.0, 0.0, 0.0), (6000.0, 4000.0, 2000.0), (0.0, 4000.0, 2000.0)], "One way", ()),
    "incln2": ([(0.0, 0.0, 0.0), (6000.0, 0.0, 0.0), (6000.0, 4000.0, 2000.0), (0.0, 4000.0, 2000.0)], "Two way",
               ("normal",)),
    "inclt2": ([(0.0, 0.0, 0.0), (6000.0, 0.0, 0.0), (4500.0, 4000.0, 2000.0), (1500.0, 4000.0, 2000.0)], "Two way",
               ()),
    "parede2": ([(0.0, 0.0, 0.0), (6000.0, 0.0, 0.0), (6000.0, 0.0, 4000.0), (0.0, 0.0, 4000.0)], "Two way", ("+Y",)),
    "parede1": ([(0.0, 0.0, 0.0), (6000.0, 0.0, 0.0), (6000.0, 0.0, 4000.0), (0.0, 0.0, 4000.0)], "One way", ("+Y",)),
}
Q = 0.005                                                       # N/mm²


def modelo(nome: str):
    """O painel sozinho (vigas nas bordas, cantos com as translações presas) com a carga de área em C1."""
    from nucleo import modelador as MD
    from nucleo.edicao import nos_barras as NB
    cantos, dist, op = PAINEIS[nome]
    m = _base(0.0)
    _sec(m, "V", "W200X35.9")
    m.padroes["P"] = Padrao("P", 0.0)
    nos = [NB.adicionar_no(m, *(c if len(c) == 3 else (*c, 0.0))) for c in cantos]
    for j in nos:
        m.restricoes[j] = PINO
    n = len(nos)
    for k in range(n):
        a, b = nos[k], nos[(k + 1) % n]
        if "sem" in op and k == 2:
            continue
        if "meio" in op and k == 0:
            c = NB.adicionar_no(m, 2500.0, 0.0, 0.0)
            NB.adicionar_barra(m, a, c, "V")
            NB.adicionar_barra(m, c, b, "V")
            continue
        NB.adicionar_barra(m, a, b, "V")
    MD.definir_secao_area(m, "S", "carga", distribuicao=dist)
    if n <= 4:
        k = MD.adicionar_area(m, nos, "S")
    else:                                                       # o modelador só faz 3 ou 4 nós; o SAP2000 aceita mais
        k = max(m.areas, default=0) + 1
        m.areas[k] = {"nos": nos, "secao": "S"}
    from nucleo import areas as AR
    d = AR.NORMAL if "normal" in op else ("+Y" if "+Y" in op else "Gravidade (−Z)")
    MD.carga_area(m, "P", k, d, Q)
    _combo(m, [("P", 1.0)])
    return m


def _rodar(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(modelo(nome), t / "s.$2k", limpo=True)
        Tb = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", "", "", "")
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, [Tb["COMBO"]])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    out["log"] = Tb.get("LOG")
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(PAINEIS)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
