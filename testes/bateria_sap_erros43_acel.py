"""Bateria OpenFriM × SAP2000 (erros-43): massa CONCENTRADA nos nós da malha (cargas de aceleração, erros-41) com
malha nos CRUZAMENTOS de barras (AtFrames, erros-42) — o nó do cruzamento das diagonais em X também recebe massa.

Torre de testes/bateria_sap_erros42_cruz (X nas faces, diagonais Ø 60,3 × 5, malha AtJoints + 500 mm + AtFrames),
padrão G com carga distribuída (2 N/mm, gravidade) numa diagonal de cada face e força pontual numa outra.
MASS SOURCE: elementos + cargas (DEAD 1,0; G 0,8). Casos AX/AY/AZ = aceleração de 1 g; combinações CAX, CAY, CAZ.
Variantes: "x0" (sem AtFrames), "x2" (as 16 diagonais com AtFrames). Valores do SAP2000 26 em erros43_acel_sap.json.

    python -P -m testes.bateria_sap_erros43_acel <saida.json> [variante,…]"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaBarra, Padrao

G1 = 9806.65                                              # mm/s²
VARIANTES = ("x0", "x2")
COMBOS = ("CAX", "CAY", "CAZ")


def modelo(var: str):
    from nucleo.sap.constantes import ACEL
    from nucleo.sap.modelo_sap import CargaPonto
    from testes.bateria_sap_erros42_cruz import modelo as torre
    from testes.bateria_sap_modelos import BAIXO
    m = torre("c2" if var == "x2" else "c0")
    diag = [f for f, b in m.barras.items() if b["secao"] == "D"]
    g = Padrao("G", 0.0)
    for f in diag[1:8:2]:
        L = float(np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]]))
        g.barras.append(CargaBarra(f, BAIXO, [(0.0, L, 2.0, 2.0)]))
    g.pontos.append(CargaPonto(diag[9], BAIXO, 1300.0, 4000.0))
    m.padroes["G"] = g
    m.casos, m.combos = {}, {}
    for d in ("X", "Y", "Z"):
        m.casos["A" + d] = {"tipo": "LinStatic", "cargas": [(ACEL + "U" + d, G1)]}
        m.combos["CA" + d] = {"tipo": "Linear Add", "aco": "Strength" if d == "X" else None,
                              "casos": [("A" + d, 1.0)]}
    m.massa = {"elementos": True, "cargas": [("DEAD", 1.0), ("G", 0.8)]}
    return m


def tabelas_massa() -> dict:
    fonte = [dict(MassSource="MSSSRC1", Elements="Yes", Masses="Yes", Loads="Yes", IsDefault="Yes", LoadPat="DEAD",
                  Multiplier=1.0), dict(MassSource="MSSSRC1", LoadPat="G", Multiplier=0.8)]
    return {"MASS SOURCE": fonte}


def s2k(var: str, pasta) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    return _trocar_tabelas(escrever_s2k(modelo(var), Path(pasta) / f"{var}.$2k", limpo=True), tabelas_massa())


def _rodar(var: str) -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(s2k(var, t), t / "out.json", "nenhum", "ASD", "+".join(COMBOS), "", "",
                   json.dumps({"tabelas_modelo": ["MASS SOURCE", "FRAME AUTO MESH ASSIGNMENTS"]}), abertura_s=120.0)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    out = {k: r[k] for k in ("reacoes", "desloc", "pontas")}
    out["log"] = Tb.get("LOG")
    out["tabelas"] = Tb.get("TABELAS_MODELO")
    return out


def resultados_of(var: str, pasta) -> dict:
    """Os resultados do OpenFriM no formato de converter (chave "combinação|nome")."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k(var, pasta)), Path(pasta) / "of")
    out: dict = {"reacoes": {}, "desloc": {}, "pontas": {}, "avisos": list(pj.sap.avisos), "nos": {}}
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    for c in COMBOS:
        r = pj.rodar(c, "1a", "interno")
        mp, res = pj.mapa(c), r.final
        out["nos"][c] = len(pj.malha_geo(c).nos)
        for x in tabela_reacoes(pj.sap, mp, res, c):
            out["reacoes"][f"{c}|{nj(x['Joint'])}"] = [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
        for x in tabela_deslocamentos(pj.sap, mp, res, c):
            out["desloc"][f"{c}|{nj(x['Joint'])}"] = [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
        for x in tabela_esforcos(pj.sap, mp, res, c):
            v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
            e = out["pontas"].setdefault(f"{c}|{nb(x['Frame'])}", [v, v])
            e[1] = v
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(VARIANTES)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
