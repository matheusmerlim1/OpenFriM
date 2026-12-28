"""Bateria OpenFriM × SAP2000 (erros-42): LIMITES DE TRAÇÃO/COMPRESSÃO de barra (FRAME TENSION AND COMPRESSION
LIMITS) num .$2k de terceiros — contraventamento só de tração, que o SAP2000 só aplica em caso NÃO linear.

Torre 5 × 4 m, 2 andares de 3,5 m (pilares W200X35.9 rotulados na base, vigas W200X26.6), X em todas as faces e
andares (16 diagonais tubo Ø 60,3 × 5, sem nó no cruzamento), N, mm. Padrões: DEAD (peso próprio), W (forças
horizontais nos nós dos andares, X e Y), LV (distribuída de gravidade nas vigas do topo). Caso NL = DEAD + W.
Variantes:
- "nl0": NL NonStatic, compressão 0 nas diagonais (pontas contínuas);
- "nl0r": "nl0" com as diagonais rotuladas (M2, M3 nas duas pontas; T na I);
- "lin": NL LinStatic (o SAP2000 ignora o limite);
- "cl": compressão limitada a 15 kN (não 0);
- "tl": compressão 0 e tração limitada a 40 kN, sem peso próprio (com ele o SAP2000 não converge);
- "pd": "nl0" com P-Δ no caso NL (OpenFriM: análise "2a").
Combinações: C1 = 1 × NL; CB = 1 × NL + 1 × LV (LV linear).
Valores do SAP2000 26 em erros42_sap.json.

    python -P -m testes.bateria_sap_erros42 <saida.json> [variante,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaBarra, Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import secao_parametrica
from testes.bateria_sap_modelos import BAIXO, ROTULA, _base, _sec

VARIANTES = ("nl0", "nl0r", "lin", "cl", "tl", "pd")
COMBOS = ("C1", "CB")
ABERTURA = 120.0                                          # s (a de 40 s estourou uma vez, no "lin")
LIM = {"nl0": (None, 0.0), "nl0r": (None, 0.0), "lin": (None, 0.0), "cl": (None, 15000.0), "tl": (40000.0, 0.0),
       "pd": (None, 0.0)}


def modelo(var: str):
    m = _base(1.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    m.secoes["D"] = dict(secao_parametrica("D", "Pipe", "A36", 60.3, tw=5.0), SectionName="D")
    xy = ((0, 0), (5000, 0), (5000, 4000), (0, 4000))
    nv = [[NB.adicionar_no(m, x, y, z) for x, y in xy] for z in (0.0, 3500.0, 7000.0)]
    for n in nv[0]:
        m.restricoes[n] = ROTULA
    diag = []
    for k in (1, 2):
        for a, b in zip(nv[k - 1], nv[k]):
            NB.adicionar_barra(m, a, b, "P")
        vig = [NB.adicionar_barra(m, nv[k][i], nv[k][(i + 1) % 4], "V") for i in range(4)]
        for i in range(4):
            j = (i + 1) % 4
            diag += [NB.adicionar_barra(m, nv[k - 1][i], nv[k][j], "D"),
                     NB.adicionar_barra(m, nv[k - 1][j], nv[k][i], "D")]
    w = Padrao("W", 0.0)
    w.nos += [(nv[2][0], np.array([30000.0, 12000.0, 0, 0, 0, 0])), (nv[2][3], np.array([30000.0, 0, 0, 0, 0, 0])),
              (nv[1][0], np.array([15000.0, 8000.0, 0, 0, 0, 0])), (nv[1][1], np.array([0, 8000.0, 0, 0, 0, 0]))]
    lv = Padrao("LV", 0.0)
    lv.barras += [CargaBarra(f, BAIXO, [(0.0, 5000.0 if k % 2 == 0 else 4000.0, 4.0, 4.0)])
                  for k, f in enumerate(vig)]
    m.padroes["W"], m.padroes["LV"] = w, lv
    if var == "nl0r":
        from nucleo.edicao.links_cargas import definir_rotulas
        for f in diag:
            definir_rotulas(m, f, ("TI", "M2I", "M3I"), ("M2J", "M3J"))
    for f in m.barras:
        m.barras[f]["malha_div"] = (0, 500.0)                       # = a malha do runner (sap_rodar_norma)
    m.casos["NL"] = {"tipo": "LinStatic" if var == "lin" else "NonStatic", "cargas": [("DEAD", 1.0), ("W", 1.0)]}
    if var == "pd":
        m.casos["NL"]["geo"] = "P-Delta"
    m.casos["LVC"] = {"tipo": "LinStatic", "cargas": [("LV", 1.0)]}
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("NL", 1.0)]}
    m.combos["CB"] = {"tipo": "Linear Add", "aco": None, "casos": [("NL", 1.0), ("LVC", 1.0)]}
    if var == "tl":                     # sem peso próprio: diagonal toda no limite de tração com peso = mecanismo
        m.padroes["DEAD"].peso_proprio = 0.0                        # axial (o SAP2000 não converge: forças ~1 %)
    t, c = LIM[var]
    for f in diag:
        m.barras[f]["limite"] = (t, c)
    return m


def s2k(var: str, pasta) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    return escrever_s2k(modelo(var), Path(pasta) / f"{var}.$2k", limpo=True)


def _rodar(var: str) -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(s2k(var, t), t / "out.json", "nenhum", "ASD", "+".join(COMBOS), "", "",
                   json.dumps({"tabelas_modelo": ["FRAME TENSION AND COMPRESSION LIMITS",
                                                  "CASE - STATIC 4 - NONLINEAR PARAMETERS"]}), abertura_s=ABERTURA)
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    out = {k: r[k] for k in ("reacoes", "desloc", "pontas")}
    out["log"] = Tb.get("LOG")
    out["tabelas"] = Tb.get("TABELAS_MODELO")
    return out


def resultados_of(var: str, pasta, analise: str | None = None) -> dict:
    """Os resultados do OpenFriM no formato de converter (chave "combinação|nome")."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k(var, pasta)), Path(pasta) / "of")
    out: dict = {"reacoes": {}, "desloc": {}, "pontas": {}, "avisos": list(pj.sap.avisos), "log": {}}
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    for c in COMBOS:
        r = pj.rodar(c, analise or ("2a" if var == "pd" else "1a"), "interno")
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
