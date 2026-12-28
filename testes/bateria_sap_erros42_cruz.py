"""Bateria OpenFriM × SAP2000 (erros-42): malha automática nos CRUZAMENTOS de barras (FRAME AUTO MESH ASSIGNMENTS,
AtFrames = Yes) — antes ignorada sem aviso: diagonais em X que se cruzam sem nó ficavam soltas.

A torre de testes/bateria_sap_erros42 (sem limites), caso linear L = DEAD + W + vento de 2 N/mm fora do plano numa
diagonal de cada face do 1º andar (a ligação no cruzamento muda a flexão das duas). Variantes:
- "c0": nenhuma barra com AtFrames;  "c2": as 16 diagonais;  "c1": só uma diagonal de cada X;
- "ct": todas as barras (pilares e vigas só tocam as diagonais nos nós);
- "cd": as 16 diagonais, com um X do 2º andar afastado 80 mm (não se cruzam: nada liga).
Malha do runner: AtJoints + 500 mm + AtFrames do arquivo. Valores em erros42_cruz_sap.json.

    python -P -m testes.bateria_sap_erros42_cruz <saida.json> [variante,…]"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaBarra

VARIANTES = ("c0", "c2", "c1", "ct", "cd")
COMBOS = ("C1",)


def modelo(var: str):
    from testes.bateria_sap_erros42 import modelo as torre
    m = torre("lin")
    diag = [f for f, b in m.barras.items() if b["secao"] == "D"]
    for f, b in m.barras.items():
        b.pop("limite", None)
        b["malha_cruz"] = (var == "ct" or (var in ("c2", "cd") and f in diag)
                           or (var == "c1" and f in diag[::2]))
    if var == "cd":                                   # 1º X do 2º andar: uma diagonal sai 80 mm do plano
        f = diag[8]
        a, c = m.barras[f]["i"], m.barras[f]["j"]
        from nucleo.edicao import nos_barras as NB
        pa, pc = m.juntas[a].copy(), m.juntas[c].copy()
        na, nc = NB.adicionar_no(m, pa[0], pa[1] - 80.0, pa[2]), NB.adicionar_no(m, pc[0], pc[1] - 80.0, pc[2])
        m.barras[f]["i"], m.barras[f]["j"] = na, nc
        for x, y in ((na, a), (nc, c)):                                  # ligado por barras curtas de pilar
            NB.adicionar_barra(m, x, y, "P")
    w = m.padroes["W"]
    for f in diag[0:8:2]:
        L = float(np.linalg.norm(m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]]))
        x1 = m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]]
        n = np.cross(x1, [0, 0, 1.0])
        w.barras.append(CargaBarra(f, n / np.linalg.norm(n), [(0.0, L, 2.0, 2.0)]))
    m.casos["NL"]["cargas"] = [("DEAD", 1.0), ("W", 1.0)]
    m.combos.pop("CB", None)
    return m


def s2k(var: str, pasta) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    return escrever_s2k(modelo(var), Path(pasta) / f"{var}.$2k", limpo=True)


def _rodar(var: str) -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(s2k(var, t), t / "out.json", "nenhum", "ASD", "C1", "", "", "", abertura_s=120.0)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    return {k: r[k] for k in ("reacoes", "desloc", "pontas")}


def resultados_of(var: str, pasta) -> dict:
    """Os resultados do OpenFriM no formato de converter (chave "combinação|nome")."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k(var, pasta)), Path(pasta) / "of")
    m, c = pj.sap, "C1"
    out: dict = {"reacoes": {}, "desloc": {}, "pontas": {}, "avisos": list(m.avisos)}
    r = pj.rodar(c, "1a", "interno")
    mp, res = pj.mapa(c), r.final
    for x in tabela_reacoes(m, mp, res, c):
        out["reacoes"][f"{c}|{m.nome_junta(x['Joint'])}"] = [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
    for x in tabela_deslocamentos(m, mp, res, c):
        out["desloc"][f"{c}|{m.nome_junta(x['Joint'])}"] = [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
    for x in tabela_esforcos(m, mp, res, c):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e = out["pontas"].setdefault(f"{c}|{m.nome_barra(x['Frame'])}", [v, v])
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
