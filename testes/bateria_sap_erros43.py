"""Bateria OpenFriM × SAP2000 (erros-43): COMBINAÇÃO que soma caso NÃO LINEAR com outros casos.

O SAP2000 soma os RESULTADOS de cada caso (cada um analisado por si); antes o OpenFriM rodava a combinação numa
análise só com as cargas somadas. Torre de testes/bateria_sap_erros42 (X nas faces, diagonais Ø 60,3 × 5), N, mm,
com o padrão G (gravidade forte nos nós do topo, para o P-Δ pesar). Casos: NL = DEAD + W + G (NonStatic),
NL2 = LV (NonStatic, mesma não linearidade geométrica), LVC = LV (LinStatic), WC = W (LinStatic). Variantes:
- "pd": sem limite, NL e NL2 com P-Δ (OpenFriM: análise "2a");
- "lim": compressão 0 nas diagonais, sem P-Δ (OpenFriM: "1a");
- "limpd": compressão 0 e P-Δ ("2a");
- "pdt": "pd" com a tolerância de convergência dos casos NL em 1e-8 pela OAPI (a padrão do SAP2000 é 1e-4: os
  momentos pequenos dos pilares do "pd" ficam entre a 1ª e a 2ª ordem).
Combinações: C1 = 1 × NL; CF = 1,5 × NL + 0,9 × LVC; CN = 1 × C1 + 1 × LVC (combinação dentro de combinação);
C2 = 1 × NL + 1 × NL2 (dois não lineares); CW = 0,8 × NL + 1 × WC − 0,5 × LVC.
Valores do SAP2000 26 em erros43_sap.json.

    python -P -m testes.bateria_sap_erros43 <saida.json> [variante,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import Padrao

VARIANTES = ("pd", "lim", "limpd", "pdt")
COMBOS = ("C1", "CF", "CN", "C2", "CW")
ABERTURA = 120.0
ANALISE = {"pd": "2a", "lim": "1a", "limpd": "2a", "pdt": "2a"}


def modelo(var: str):
    from testes.bateria_sap_erros42 import modelo as torre
    m = torre("pd" if var != "lim" else "nl0")
    if var in ("pd", "pdt"):
        for b in m.barras.values():
            b.pop("limite", None)
    topo = sorted(m.juntas, key=lambda j: -m.juntas[j][2])[:4]
    g = Padrao("G", 0.0)
    g.nos += [(j, np.array([0, 0, -250000.0, 0, 0, 0])) for j in topo]
    m.padroes["G"] = g
    geo = {"geo": "P-Delta"} if var != "lim" else {}
    m.casos["NL"] = {"tipo": "NonStatic", "cargas": [("DEAD", 1.0), ("W", 1.0), ("G", 1.0)], **geo}
    m.casos["NL2"] = {"tipo": "NonStatic", "cargas": [("LV", 1.0)], **geo}
    m.casos["WC"] = {"tipo": "LinStatic", "cargas": [("W", 1.0)]}
    m.combos = {"C1": {"tipo": "Linear Add", "aco": "Strength", "casos": [("NL", 1.0)]},
                "CF": {"tipo": "Linear Add", "aco": None, "casos": [("NL", 1.5), ("LVC", 0.9)]},
                "CN": {"tipo": "Linear Add", "aco": None, "casos": [("C1", 1.0), ("LVC", 1.0)]},
                "C2": {"tipo": "Linear Add", "aco": None, "casos": [("NL", 1.0), ("NL2", 1.0)]},
                "CW": {"tipo": "Linear Add", "aco": None, "casos": [("NL", 0.8), ("WC", 1.0), ("LVC", -0.5)]}}
    return m


def s2k(var: str, pasta) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    return escrever_s2k(modelo(var), Path(pasta) / f"{var}.$2k", limpo=True)


def _rodar(var: str) -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        ops = {"tabelas_modelo": ["FRAME TENSION AND COMPRESSION LIMITS", "CASE - STATIC 4 - NONLINEAR PARAMETERS"]}
        if var == "pdt":
            m = modelo(var)
            ops["casos_nl"] = [{"nome": c, "pdelta": True, "tol": 1e-8, "cargas": m.casos[c]["cargas"]}
                               for c in ("NL", "NL2")]
        Tb = rodar(s2k(var, t), t / "out.json", "nenhum", "ASD", "+".join(COMBOS), "", "", json.dumps(ops),
                   abertura_s=ABERTURA)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    out = {k: r[k] for k in ("reacoes", "desloc", "pontas")}
    out["log"] = Tb.get("LOG")
    out["tabelas"] = Tb.get("TABELAS_MODELO")
    return out


def resultados_of(var: str, pasta, motor: str = "interno") -> dict:
    """Os resultados do OpenFriM no formato de converter (chave "combinação|nome")."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k(var, pasta)), Path(pasta) / "of")
    out: dict = {"reacoes": {}, "desloc": {}, "pontas": {}, "avisos": list(pj.sap.avisos), "log": {}}
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    for c in COMBOS:
        r = pj.rodar(c, ANALISE[var], motor)
        out["log"][c] = list(r.avisos)
        mp, res = pj.mapa(c), r.final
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
