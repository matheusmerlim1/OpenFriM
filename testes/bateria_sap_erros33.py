"""Bateria OpenFriM × SAP2000 (erros-33): áreas de casca de um .$2k sem as tabelas próprias do programa (o arquivo
"limpo" que vai ao SAP2000 = o de terceiros). Laje de aço 6 × 4 m (A36, casca) sobre vigas W200X35.9 nas bordas,
cantos com as translações presas, q = 5 kN/m² (Gravity) + peso próprio (vigas e chapa) em C1:
- "laje1": a chapa é UMA área (sem malha no arquivo: o SAP2000 a analisa como um elemento);
- "laje12": a chapa já dividida em 12 × 8 áreas de 500 mm (como se modela no SAP2000);
- "placa8": placa 1 × 1 m em 8 × 8 áreas, Shell-Thin, bordas apoiadas, só q (o "p8_s_u_10" do erros-15, Thin);
- "laje1m": a laje1 com malha automática da área no SAP2000 (12 × 8 objetos, pela OAPI: AreaObj.SetAutoMesh) — e
  como o SAP2000 grava a AREA AUTO MESH ASSIGNMENTS (MALHA_AREA_TAB);
- "utf1": a laje1 sem peso próprio com a carga como Uniform to Frame (Two way) na área de casca;
- "laje1g": a laje1 com a malha de 500 mm do programa — o .$2k leva a AREA AUTO MESH ASSIGNMENTS (Maximum Size);
- "grav": a laje1 sem peso próprio nem carga de área, com cargas de gravidade (× peso próprio) pela OAPI
  (FrameObj/AreaObj.SetLoadGravity) verticais em 2 vigas e na chapa; as tabelas como o SAP2000 as grava em GRAV_TAB;
- "gravh": o mesmo com multiplicadores também horizontais (X numa viga, Y noutra, X na chapa);
- "gravhm": o gravh com a malha automática da área em 12 × 8 (giro normal da casca, erros-33).
Valores em erros33_sap.json (reações, deslocamentos e pontas das barras de C1).

    python -P -m testes.bateria_sap_erros33 <saida.json> [caso,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from testes.bateria_sap_modelos import _base, _combo, _sec

PINO = (True, True, True, False, False, False)
Q = 0.005                                                       # N/mm²
CASOS = ("laje1", "laje12", "placa8", "laje1m", "utf1", "laje1g", "grav", "gravh", "gravhm")
OAPI = {"laje1m": {"malha_area": [["1", 1, 12, 8, 0.0, 0.0]]},
        "grav": {"gravidade": [["barra", "1", "DEAD", 0, 0, -1], ["barra", "2", "DEAD", 0, 0, -1.5],
                               ["area", "1", "DEAD", 0, 0, -2]]},
        "gravh": {"gravidade": [["barra", "1", "DEAD", 0, 0, -1], ["barra", "3", "DEAD", 0.5, 0, 0],
                                ["barra", "2", "DEAD", 0, 0.2, -1.5], ["area", "1", "DEAD", 0.3, 0, -2]]}}
OAPI["gravhm"] = dict(OAPI["gravh"], malha_area=[["1", 1, 12, 8, 0.0, 0.0]])      # gravh com a área em 12 × 8


def modelo(nome: str):
    from nucleo.edicao import areas as EA
    from nucleo.edicao import nos_barras as NB
    if nome == "placa8":
        m = _base(0.0)
        n, a = 8, 1000.0
        EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
        m.secoes_area["CH"]["sap_tipo"] = "Shell-Thin"
    else:
        m = _base(1.0)
        _sec(m, "V", "W200X35.9")
        EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
        n = 12 if nome == "laje12" else 1                   # as outras: uma área
    nx, ny = (n, n) if nome == "placa8" else (n, max(1, n * 2 // 3))
    lx, ly = (a, a) if nome == "placa8" else (6000.0, 4000.0)
    m.malha_area = 500.0 if nome == "laje1g" else lx / nx
    ids = {(i, j): NB.adicionar_no(m, lx * i / nx, ly * j / ny, 0.0) for i in range(nx + 1) for j in range(ny + 1)}
    for i in range(nx):
        for j in range(ny):
            k = EA.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH")
            if not nome.startswith("grav"):
                EA.carga_area(m, "DEAD", k, "Gravidade (−Z)", Q)
    borda = [(i, j) for (i, j) in ids if i in (0, nx) or j in (0, ny)]
    if nome == "placa8":
        for c in borda:
            m.restricoes[ids[c]] = PINO
    else:
        for c in [(0, 0), (nx, 0), (nx, ny), (0, ny)]:
            m.restricoes[ids[c]] = PINO
        for i in range(nx):
            for j in (0, ny):
                NB.adicionar_barra(m, ids[i, j], ids[i + 1, j], "V")
        for j in range(ny):
            for i in (0, nx):
                NB.adicionar_barra(m, ids[i, j], ids[i, j + 1], "V")
    if nome == "utf1" or nome.startswith("grav"):
        m.padroes["DEAD"].peso_proprio = 0.0
    _combo(m, [("DEAD", 1.0)])
    return m


def s2k(nome: str, pasta) -> Path:
    """O .$2k limpo do caso (o de terceiros); utf1: a carga da casca regravada como Uniform to Frame (Two way)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    arq = escrever_s2k(modelo(nome), Path(pasta) / "s.$2k", limpo=True)
    if nome == "utf1":
        txt = arq.read_text(encoding="utf-8").replace('TABLE:  "AREA LOADS - UNIFORM"',
                                                     'TABLE:  "AREA LOADS - UNIFORM TO FRAME"')
        arq.write_text(txt.replace("UnifLoad=0.005", 'UnifLoad=0.005   DistType="Two way"'), encoding="utf-8")
    return arq


def _rodar(nome: str) -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        ops = json.dumps(OAPI[nome]) if nome in OAPI else ""
        Tb = rodar(s2k(nome, t), t / "out.json", "nenhum", "ASD", "C1", "", "", ops)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, [Tb["COMBO"]])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    out["log"] = Tb.get("LOG")
    for k, nome_out in (("MALHA_AREA_TAB", "malha_tab"), ("GRAV_TAB", "grav_tab")):
        if k in Tb:
            out[nome_out] = Tb[k]
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(CASOS)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
