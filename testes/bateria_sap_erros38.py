"""Bateria OpenFriM × SAP2000 (erros-38): tensões e momentos das áreas nos EIXOS DA ÁREA.

Placa 1 × 1 m em 4 × 4 áreas (um elemento cada), Shell-Thin, chapa A36 de 10 mm, bordas com as translações presas;
DEAD = pressão de 5 kPa na área (−Z global) + força no nó do centro (4 kN no plano e 2 kN fora dele, eixos da placa).
Casos (a placa girada/inclinada para os elementos NÃO terem os eixos da área):
- "ax_girada": horizontal girada de 30° em planta (eixo 1 da área = X; o do elemento, o 1º lado, a 30°);
- "ax_ang": a girada com AREA LOCAL AXES de 20° em todas as áreas;
- "ax_incl": inclinada de 35° em torno de X e girada de 30° (regra "2 para cima" do SAP2000);
- "ax_vertical": parede vertical (plano a 30° de XZ);
- "ax_torta": horizontal com os nós internos fora da grade (elementos tortos);
- "placa8": a placa 8 × 8 do erros-33 (eixos iguais: nada muda), com a tabela de forças;
- "mdist": o "momento_dist" do erros-37 (momentos distribuídos: uniforme local 3, trapezoidais local 1 e 2) com as
  ESTAÇÕES da tabela de esforços (V e T dentro do trecho carregado).
ELEMENT FORCES - AREA SHELLS (média dos nós de cada área) e deslocamentos. Valores em erros38_sap.json.

    python -P -m testes.bateria_sap_erros38 <saida.json> [caso,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

from testes.bateria_sap_modelos import _base, _combo

FORCAS = "ELEMENT FORCES - AREA SHELLS"
EIXOS = ("ax_girada", "ax_ang", "ax_incl", "ax_vertical", "ax_torta")
Q = 0.005


def _giro(eixo: str, graus: float) -> np.ndarray:
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    if eixo == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


TRANSF = {"ax_girada": _giro("z", 30.0), "ax_ang": _giro("z", 30.0),
          "ax_incl": _giro("z", 30.0) @ _giro("x", 35.0), "ax_vertical": _giro("z", 30.0) @ _giro("x", 90.0),
          "ax_torta": np.eye(3)}


def modelo_eixos(nome: str, n: int = 4, a: float = 1000.0):
    """(modelo, ids das áreas em ordem) do caso."""
    from nucleo.edicao import areas as EA
    from nucleo.edicao import nos_barras as NB
    if nome == "placa8":
        from testes.bateria_sap_erros33 import modelo
        m = modelo("placa8")
        return m, sorted(m.areas)
    m = _base(0.0)
    EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
    m.secoes_area["CH"]["sap_tipo"] = "Shell-Thin"
    T, h = TRANSF[nome], a / n
    ids = {}
    for j in range(n + 1):
        for i in range(n + 1):
            x, y = i * h, j * h
            if nome == "ax_torta" and 0 < i < n and 0 < j < n:
                x, y = x + 0.18 * h * ((i * 7 + j * 3) % 5 - 2), y + 0.15 * h * ((i * 3 + j * 5) % 5 - 2)
            ids[i, j] = NB.adicionar_no(m, *map(float, T @ np.array([x, y, 0.0])))
    areas = []
    for j in range(n):
        for i in range(n):
            k = EA.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH")
            if nome == "ax_ang":
                m.areas[k]["ang"] = 20.0
            EA.carga_area(m, "DEAD", k, "Gravidade (−Z)", Q)
            areas.append(k)
    m.malha_area = 1e6
    for (i, j), q in ids.items():
        if i in (0, n) or j in (0, n):
            m.restricoes[q] = (True, True, True, False, False, False)
    F = T @ np.array([4000.0 * 0.8, 4000.0 * 0.6, 2000.0])
    m.padroes["DEAD"].nos.append((ids[n // 2, n // 2], np.array([*F, 0.0, 0.0, 0.0])))
    _combo(m, [("DEAD", 1.0)])
    return m, areas


def _rodar_mdist() -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import MOMENTO_DIST, TABELAS, _tabelas_runner, momento_base
    from testes.sap_rodar_norma import rodar
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(momento_base(), t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD", "C1",
                   oapi=json.dumps({"carga_barra": MOMENTO_DIST}))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["tabelas"] = {k: Tb.get(k) for k in TABELAS}
    out["forcas"] = [x for x in Tb.get("FORCAS", []) if x.get("OutputCase") == "C1"]
    return out


def _rodar(nome: str) -> dict:
    if nome == "mdist":
        return _rodar_mdist()
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, areas = modelo_eixos(nome)
    nomes = [m.rotulos.get("areas", {}).get(k, str(k)) for k in areas]
    extra = {"tabelas": {FORCAS: {"Area": nomes}}}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        arq = escrever_s2k(m, t / "s.$2k", limpo=True)
        Tb = rodar(arq, t / "out.json", "nenhum", "ASD", "C1", oapi=json.dumps(extra))
    por: dict = {}
    for x in Tb.get(FORCAS, []):
        por.setdefault(f"{float(x['Area']):g}", []).append(x)
    ch = ("F11", "F22", "F12", "M11", "M22", "M12")
    return {"forcas": {a: [float(np.mean([float(x[c]) for x in v])) for c in ch] for a, v in por.items()},
            "desloc": {str(x["Joint"]): [float(x[c]) for c in ("U1", "U2", "U3")]
                       for x in Tb.get("DESLOC", []) if not str(x.get("Joint", "")).startswith("~")},
            "log": Tb.get("LOG")}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else [*EIXOS, "placa8", "mdist"]
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
