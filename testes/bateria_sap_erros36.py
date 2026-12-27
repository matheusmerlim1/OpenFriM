"""Bateria OpenFriM × SAP2000 (erros-36): forças e tensões de área com modificadores e eixo local girado.

Casos (quadrado de 1 m de um elemento, Shell-Thin — placa DKQ = SAP2000, erros-35 — chapa A36 de 10 mm):
- "tens_mod": modificadores de membrana (f11 .5, f22 .7, f12 .3), nós 1 e 4 presos, Fx 10 kN + Fz 1 kN no nó 2,
  Fy 10 kN − Fz 0,5 kN no nó 3 → deslocamentos, ELEMENT FORCES / ELEMENT STRESSES - AREA SHELLS;
- "tens_mod_ang": o mesmo com o eixo local da área girado de 30° (AreaObj.SetLocalAxes);
- "tens_quad": o tens_mod sem modificadores no quadrilátero torto (erros34 "quad") — média dos Gauss × centro;
- "tens_flex": os 10 modificadores de erros-34 (MOD: flexão m11 .4, m22 .6, m12 .8, v13 .9, v23 .2);
- "placa_fina_mod" / "placa_fina_mod_ang" / "placa_fina_ang": K 12 × 12 de placa Shell-Thin (U3, R1, R2 por nó) com
  MOD, com MOD e 30°, e só com 30°;
- "ang_s2k": o tens_mod_ang com o ângulo e os modificadores GRAVADOS PELO PROGRAMA no .$2k (sem a OAPI);
- "temp_mod": o quadrilátero torto (erros34 "quad"), 4 nós presos, ΔT 10 °C no DEAD e MEMB → reações (a força
  térmica usa a D modificada?);
- "grav_mod": o quadrado com 4 nós presos, carga de gravidade (AreaObj.SetLoadGravity, z = −1) e WeightMod 0,5;
- "flamb" / "flamb_mod" / "flamb_temp": placa 4 × 4 áreas comprimida (placa_flamb) → fatores de flambagem: sem nada,
  com MEMB, com ΔT 50 °C (dilatação livre);
- "peso_mod": os 4 nós presos, peso próprio (DEAD × 1) e MassMod 0,3, WeightMod 0,5 → reações.
Valores em erros36_sap.json.

    python -P -m testes.bateria_sap_erros36 <saida.json> [caso,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from testes.bateria_sap_erros34 import MOD, modelo
from testes.bateria_sap_erros35 import GIRO, NOMES, PLACA

MEMB = [0.5, 0.7, 0.3] + [1.0] * 7
ANG = 30.0
DESL = ("U1", "U2", "U3", "R1", "R2", "R3")
TENSOES = "ELEMENT STRESSES - AREA SHELLS"
FORCAS = "ELEMENT FORCES - AREA SHELLS"
TENS = {"tens_mod": (MEMB, 0.0), "tens_mod_ang": (MEMB, ANG), "tens_flex": (MOD, 0.0), "tens_quad": (None, 0.0)}
OUTROS = {"peso_mod": ([1.0] * 8 + [0.3, 0.5], 0.0), "grav_mod": ([1.0] * 9 + [0.5], 0.0), "temp_mod": (MEMB, 0.0)}
PLACAS = {"placa_fina_mod": (MOD, 0.0), "placa_fina_mod_ang": (MOD, ANG), "placa_fina_ang": (None, ANG)}


def modelo_tens(nome: str):
    """O modelo do caso tens_* (sem o ângulo, que vai pela OAPI; o teste do programa usa o mesmo)."""
    m, ids = modelo("quad" if nome == "tens_quad" else "quadrado", [])
    m.secoes_area["CH"]["sap_tipo"] = "Shell-Thin"
    if nome == "ang_s2k":
        m, ids = modelo_tens("tens_mod_ang")
        m.areas[list(m.areas)[0]].update(mod=list(MEMB), ang=ANG)
        return m, ids
    if nome == "temp_mod":
        m, ids = modelo("quad", [])
        m.padroes["DEAD"].temp_areas.append((list(m.areas)[0], 1.17e-5 * 10.0))
        return m, ids
    if nome in TENS:
        for k, i in enumerate(ids):
            m.restricoes[i] = (True,) * 6 if k in (0, 3) else (False,) * 6
        m.padroes["DEAD"].nos += [(ids[1], np.array([10000.0, 0, 1000.0, 0, 0, 0])),
                                  (ids[2], np.array([0, 10000.0, -500.0, 0, 0, 0]))]
    elif nome == "peso_mod":
        m.padroes["DEAD"].peso_proprio = 1.0
    return m, ids


def _ops(mod, ang, extra=None) -> str:
    o = dict(extra or {})
    if mod:
        o["mod_area"] = {"1": list(mod)}
    if ang:
        o["eixos_area"] = {"1": ang}
    return json.dumps(o)


def _rodar_tens(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, ids = modelo_tens(nome)
    mod, ang = TENS.get(nome, OUTROS.get(nome, (None, 0.0)))
    extra = {"tabelas": {TENSOES: {"Area": [1]}, FORCAS: {"Area": [1]}}}
    if nome == "grav_mod":
        extra["gravidade"] = [["area", "1", "DEAD", 0, 0, -1]]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        arq = escrever_s2k(m, t / "s.$2k", limpo=True)
        Tb = rodar(arq, t / "out.json", "nenhum", "ASD", "DEAD", oapi=_ops(mod, ang, extra))
    nj = [int(i) for i in ids]
    out = {"reacoes": {}, "desloc": {}, "log": Tb.get("LOG"), "tab": Tb.get("TAB_AREA"),
           "eixos": Tb.get("EIXOS_AREA_TAB"), "tensoes": Tb.get(TENSOES), "forcas": Tb.get(FORCAS)}
    for x in Tb.get("REACOES", []):
        out["reacoes"][nj.index(int(float(x["Joint"])))] = [float(x[c]) for c in NOMES]
    for x in Tb.get("DESLOC", []):
        if not str(x.get("Joint", "")).startswith("~"):
            out["desloc"][nj.index(int(float(x["Joint"])))] = [float(x[c]) for c in DESL]
    return out


def _rodar_placa(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, ids = modelo("quadrado", PLACA)
    m.secoes_area["CH"]["sap_tipo"] = "Shell-Thin"
    mod, ang = PLACAS[nome]
    rec = []
    for k, (n, d) in enumerate(PLACA):
        v = [0.0] * 6
        v[d] = GIRO if d > 2 else 1.0
        rec.append([str(ids[n]), f"P{k + 1}", v, "GLOBAL"])
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        arq = escrever_s2k(m, t / "s.$2k", limpo=True)
        casos = "+".join(["C1"] + [f"P{k + 1}" for k in range(len(PLACA))])
        Tb = rodar(arq, t / "out.json", "nenhum", "ASD", casos, "", "", _ops(mod, ang, {"recalque": rec}))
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
    return {"xy": [list(map(float, m.juntas[i][:2])) for i in ids], "K": K, "mod": mod, "ang": ang,
            "eixos": Tb.get("EIXOS_AREA_TAB"), "log": Tb.get("LOG")}


FLAMB = {"flamb": (None, 0.0), "flamb_mod": (MEMB, 0.0), "flamb_temp": (None, 50.0)}


def placa_flamb(nome: str, n: int = 4, a: float = 1000.0):
    """Placa n × n áreas (um elemento cada, Shell-Thin, 10 mm) apoiada (U3) no contorno, U1 em x = 0, U2 no canto
    (0, 0): compressão de 1 kN em x = a (nós da borda); flamb_mod: MEMB nas áreas; flamb_temp: ΔT nas áreas (a placa
    dilata livre: tensão térmica nula). Modelo do programa = o do SAP2000."""
    from nucleo.edicao import areas as EA
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import _base, _combo
    m = _base(0.0)
    EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
    m.secoes_area["CH"]["sap_tipo"] = "Shell-Thin"
    h = a / n
    ids = {(i, j): NB.adicionar_no(m, i * h, j * h, 0.0) for j in range(n + 1) for i in range(n + 1)}
    mod, dt = FLAMB[nome]
    for j in range(n):
        for i in range(n):
            k = EA.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH")
            if mod:
                m.areas[k]["mod"] = list(mod)
            if dt:
                m.padroes["DEAD"].temp_areas.append((k, 1.17e-5 * dt))
    m.malha_area = 1e6
    for (i, j), q in ids.items():
        borda = i in (0, n) or j in (0, n)
        m.restricoes[q] = (i == 0, i == 0 and j == 0, borda, False, False, False)
        if i == n:
            m.padroes["DEAD"].nos.append((q, np.array([-1000.0 / n * (0.5 if j in (0, n) else 1.0), 0, 0, 0, 0, 0])))
    _combo(m, [("DEAD", 1.0)])
    return m, ids


def _rodar_flamb(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, _ = placa_flamb(nome)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(m, t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD", "C1", flamb="1")
    fat = sorted(float(x["ScaleFactor"]) for x in Tb["FLAMB"] if float(x["ScaleFactor"]) > 0)
    return {"lam": fat[:3], "log": Tb.get("LOG")}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    todos = [*TENS, *PLACAS, "peso_mod", "ang_s2k", "temp_mod", "grav_mod", *FLAMB]
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else todos
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar_placa(n) if n in PLACAS else _rodar_flamb(n) if n in FLAMB else _rodar_tens(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
