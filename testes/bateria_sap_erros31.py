"""Bateria OpenFriM × SAP2000 (erros-31): constraints Body/Diaphragm de terceiros (m.constraints, nucleo/sap/
constraints_sap) criados no SAP2000 pela OAPI (testes/sap_oapi_extra "restricoes") no prédio de 2 andares abaixo;
o .$2k vai ao SAP2000 sem eles. Valores em erros31_sap.json: 1ª ordem, caso P-Delta e flambagem de cada variante.

    python -P -m testes.bateria_sap_erros31 <saida.json> [variante,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaPonto, Padrao
from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec

PLANTA = [(0.0, 0.0), (4000.0, 0.0), (4000.0, 3000.0), (0.0, 3000.0)]
H = 3000.0
T, F = True, False
# variante → (degrau no andar 1 (mm), [(nome, tipo, gdl | eixo, andar(es) ou nós "parede")])
VARIANTES = {
    "diaf": (0.0, [("D1", "diafragma", "Auto", (1,)), ("D2", "diafragma", "Auto", (2,))]),
    "diaf_degrau_auto": (300.0, [("D1", "diafragma", "Auto", (1,))]),
    "diaf_degrau_z": (300.0, [("D1", "diafragma", "Z", (1,))]),
    "diaf_parede_y": (0.0, [("DP", "diafragma", "Y", "parede")]),
    "corpo": (0.0, [("D1", "diafragma", "Auto", (1,)), ("B2", "corpo", [T] * 6, (2,))]),
    "corpo_parcial": (0.0, [("B1", "corpo", [T, T, F, F, F, T], (1,)), ("B2", "corpo", [T, F, T, T, F, F], (2,))]),
    "corpo_trans": (0.0, [("B1", "corpo", [T, T, T, F, F, F], (1,)), ("B2", "corpo", [F, T, F, F, T, T], (2,))]),
}


def predio(degrau: float = 0.0):
    """Prédio de 2 andares 4 × 3 m, 3 m por andar: pilares W200X35.9 (dois girados), vigas W200X22.5 no contorno de
    cada andar, bases engastadas; q = 6 N/mm nas vigas, 20 kN em X e 12 kN·m em Z no canto 0 do andar 1, 10 kN em Y
    no canto 2 do andar 2 e −150 kN em cada pilar do andar 2 (P-Δ). degrau: o canto 2 do andar 1 sobe (mm)."""
    from nucleo.edicao import nos_barras as NB
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X22.5")
    andares = {0: [], 1: [], 2: []}
    for k, (x, y) in enumerate(PLANTA):
        for a in range(3):
            z = a * H + (degrau if a == 1 and k == 2 else 0.0)
            andares[a].append(NB.adicionar_no(m, x, y, z))
        m.restricoes[andares[0][k]] = FIXO
        for a in (1, 2):
            f = NB.adicionar_barra(m, andares[a - 1][k], andares[a][k], "P")
            m.barras[f]["ang"] = 90.0 * (k % 2)
    p = Padrao("P", 0.0)
    for a in (1, 2):
        for k in range(4):
            i, j = andares[a][k], andares[a][(k + 1) % 4]
            f = NB.adicionar_barra(m, i, j, "V")
            p.barras.append(_dist(f, 6.0, L=float(np.linalg.norm(m.juntas[j] - m.juntas[i]))))
    p.nos.append((andares[1][0], np.array([20000.0, 0, 0, 0, 0, 12e6])))
    p.nos.append((andares[2][2], np.array([0, 10000.0, 0, 0, 0, 0])))
    for k in range(4):
        p.nos.append((andares[2][k], np.array([0, 0, -150000.0, 0, 0, 0])))
    p.pontos.append(CargaPonto(f, np.array([0.0, 0.0, -1.0]), 1000.0, 5000.0))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m, andares


def _nos(andares, onde) -> list[int]:
    if onde == "parede":                     # pórtico do plano Y = 0, andares 1 e 2
        return [andares[a][k] for a in (1, 2) for k in (0, 1)]
    return [j for a in onde for j in andares[a]]


def modelo(nome: str, com: bool = True):
    """O prédio da variante; com=True: com m.constraints (o lado do programa); False: sem (vai ao SAP2000)."""
    degrau, cons = VARIANTES[nome]
    m, andares = predio(degrau)
    if com:
        for nm, tipo, x, onde in cons:
            c = {"tipo": tipo, "nos": _nos(andares, onde)}
            c.update({"gdl": list(x)} if tipo == "corpo" else {"eixo": x, "multinivel": False})
            m.constraints[nm] = c
    return m


def oapi(nome: str) -> dict:
    degrau, cons = VARIANTES[nome]
    m, andares = predio(degrau)
    out = []
    for nm, tipo, x, onde in cons:
        c = {"nome": nm, "tipo": "Body" if tipo == "corpo" else "Diaphragm",
             "nos": [m.nome_junta(j) for j in _nos(andares, onde)]}
        c.update({"gdl": list(x)} if tipo == "corpo" else {"eixo": x})
        out.append(c)
    return {"restricoes": out}


def _rodar(nome: str, flamb: str, pdelta: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(modelo(nome, False), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi(nome)))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", flamb, pdelta, str(t / "o.json"))
    r = converter({"JOINT REACTIONS": T["REACOES"], "JOINT DISPLACEMENTS": T["DESLOC"],
                   "ELEMENT FORCES - FRAMES": T["FORCAS"]}, [T["COMBO"]])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    if flamb:
        out["lambda_sap"] = [float(x["ScaleFactor"]) for x in T["FLAMB"]][:4]
    out["log"] = T.get("LOG")
    out["tabelas"] = T.get("RESTR_TAB")
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(VARIANTES)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        base = n.removesuffix("+pd")
        res[n] = _rodar(base, "1", "1") if n.endswith("+pd") else _rodar(base, "", "")
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
