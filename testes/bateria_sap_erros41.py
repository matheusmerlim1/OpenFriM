"""Bateria OpenFriM × SAP2000 (erros-41): cargas de ACELERAÇÃO (Accel UX/UY/UZ nos casos estáticos) e a MASS SOURCE
de um .$2k de terceiros — massa dos elementos (barras com MassMod, chapa de casca), massas adicionais de nó (JOINT
ADDED MASS ASSIGNMENTS) e massa vinda das cargas dos padrões (nó, barra, ponto, peso próprio, carga de área).

Pórtico espacial 4 × 3 × 3 m (pilares W200X26.6 engastados, vigas W200X35.9 no topo, diagonal W200X26.6 e balanço
de 1,5 m), N, mm. Padrões: DEAD (peso próprio), G (forças de nó para baixo, para cima e horizontal, distribuída de
gravidade numa viga, concentrada noutra, distribuída −Z na diagonal) e, em "area", Q (carga de área −Z na chapa de
10 mm Shell-Thin do topo). Casos AX/AY/AZ = 1 g em X/Y/Z; combinações C1 = DEAD + G (+ Q), CAX/CAY/CAZ = 1 × o caso.
Variantes da MASS SOURCE:
- "el": só elementos (uma coluna com MassMod = 2); as massas de nó estão no arquivo mas Masses = No;
- "ca": só cargas (DEAD × 1, G × 0,8);
- "ma": só massas de nó (direcionais: Mass1 ≠ Mass2 ≠ Mass3);
- "tudo": as três; "area": "tudo" com a chapa e o padrão Q nas cargas (Q × 0,5);
- "pt": "ca" com a concentrada de G fora dos nós da malha (1,7 m) e uma trapezoidal parcial (0,7 a 2,9 m).
Todas as barras com MaxLength = 500 mm na FRAME AUTO MESH ASSIGNMENTS (a malha que o runner dá ao SAP2000): o
SAP2000 concentra a massa nos nós da malha de análise.
Valores do SAP2000 26 em erros41_sap.json (reações, deslocamentos, pontas das barras por combinação).

    python -P -m testes.bateria_sap_erros41 <saida.json> [variante,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaBarra, CargaPonto, Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import BAIXO, FIXO, _base, _sec

G1 = 9806.65                                              # mm/s²
VARIANTES = ("el", "ca", "ma", "tudo", "area", "pt")
# MASS SOURCE (Elements, Masses, Loads, [(padrão, multiplicador)])
FONTE = {"el": (True, False, False, []), "ca": (False, False, True, [("DEAD", 1.0), ("G", 0.8)]),
         "ma": (False, True, False, []), "tudo": (True, True, True, [("DEAD", 1.0), ("G", 0.8)]),
         "area": (True, True, True, [("DEAD", 1.0), ("G", 0.8), ("Q", 0.5)]),
         "pt": (False, False, True, [("DEAD", 1.0), ("G", 0.8)])}
# massas de nó (N·s²/mm): nó → (Mass1, Mass2, Mass3)
MASSAS = {"9": (0.5, 0.3, 0.2), "6": (0.4, 0.4, 0.4)}
COMBOS = ("C1", "CAX", "CAY", "CAZ")


def modelo(var: str):
    """ModeloSAP da variante (sem as massas de nó: vão como tabela, ver s2k)."""
    from nucleo.sap.constantes import ACEL
    m = _base(1.0)
    _sec(m, "P", "W200X26.6")
    _sec(m, "V", "W200X35.9")
    base = [NB.adicionar_no(m, x, y, 0.0) for x, y in ((0, 0), (4000, 0), (4000, 3000), (0, 3000))]
    topo = [NB.adicionar_no(m, x, y, 3000.0) for x, y in ((0, 0), (4000, 0), (4000, 3000), (0, 3000))]
    ponta = NB.adicionar_no(m, 5500.0, 3000.0, 3000.0)              # nó 9
    for n in base:
        m.restricoes[n] = FIXO
    pil = [NB.adicionar_barra(m, a, b, "P") for a, b in zip(base, topo)]
    vig = [NB.adicionar_barra(m, topo[k], topo[(k + 1) % 4], "V") for k in range(4)]
    diag = NB.adicionar_barra(m, base[0], topo[1], "P")
    bal = NB.adicionar_barra(m, topo[2], ponta, "V")
    m.barras[pil[0]]["mod"] = {"MMod": 2.0}
    g = Padrao("G", 0.0)
    g.nos += [(topo[1], np.array([0, 0, -10000.0, 0, 0, 0])), (topo[2], np.array([0, 0, 3000.0, 0, 0, 0])),
              (topo[3], np.array([5000.0, 0, 0, 0, 0, 0])), (ponta, np.array([0, 0, -4000.0, 0, 0, 0]))]
    g.barras += [CargaBarra(vig[0], BAIXO, [(0.0, 4000.0, 2.0, 2.0)]),
                 CargaBarra(diag, BAIXO, [(0.0, 5000.0, 1.0, 1.0)]),
                 CargaBarra(bal, np.array([1.0, 0, 0]), [(0.0, 1500.0, 0.5, 0.5)])]
    g.pontos.append(CargaPonto(vig[1], BAIXO, 1700.0 if var == "pt" else 1500.0, 6000.0))
    if var == "pt":
        g.barras.append(CargaBarra(vig[2], BAIXO, [(700.0, 2900.0, 1.0, 3.0)]))
    for f in m.barras:
        m.barras[f]["malha_div"] = (0, 500.0)                       # = a malha do runner (sap_rodar_norma)
    m.padroes["G"] = g
    casos = [("DEAD", 1.0), ("G", 1.0)]
    if var == "area":
        from nucleo.edicao import areas as EA
        EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
        m.secoes_area["CH"]["sap_tipo"] = "Shell-Thin"
        m.padroes["Q"] = Padrao("Q", 0.0)
        k = EA.adicionar_area(m, topo, "CH")
        EA.carga_area(m, "Q", k, "Gravidade (−Z)", 0.003)
        casos.append(("Q", 1.0))
    for d in ("X", "Y", "Z"):
        m.casos["A" + d] = {"tipo": "LinStatic", "cargas": [(ACEL + "U" + d, G1)]}
        m.combos["CA" + d] = {"tipo": "Linear Add", "aco": None, "casos": [("A" + d, 1.0)]}
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": casos}
    el, _, ca, lista = FONTE[var]
    m.massa = {"elementos": el, "cargas": lista if ca else []}
    return m


def tabelas_massa(var: str) -> dict:
    """MASS SOURCE e JOINT ADDED MASS ASSIGNMENTS como o SAP2000 as grava (a fonte é a única, padrão)."""
    el, ma, ca, lista = FONTE[var]
    s = lambda v: "Yes" if v else "No"                                     # noqa: E731
    regs = [dict(LoadPat=p, Multiplier=k) for p, k in lista] if ca else [{}]
    fonte = [dict(MassSource="MSSSRC1", **({"Elements": s(el), "Masses": s(ma), "Loads": s(ca), "IsDefault": "Yes"}
                                           if k == 0 else {}), **r) for k, r in enumerate(regs)]
    nos = [dict(Joint=j, CoordSys="GLOBAL", Mass1=a, Mass2=b, Mass3=c, MMI1=0, MMI2=0, MMI3=0)
           for j, (a, b, c) in MASSAS.items()]
    return {"MASS SOURCE": fonte, "JOINT ADDED MASS ASSIGNMENTS": nos}


def s2k(var: str, pasta) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    return _trocar_tabelas(escrever_s2k(modelo(var), Path(pasta) / f"{var}.$2k", limpo=True), tabelas_massa(var))


def _rodar(var: str) -> dict:
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(s2k(var, t), t / "out.json", "nenhum", "ASD", "+".join(COMBOS), "", "",
                   json.dumps({"tabelas_modelo": ["MASS SOURCE", "JOINT ADDED MASS ASSIGNMENTS"]}))
    r = converter({"JOINT REACTIONS": Tb["REACOES"], "JOINT DISPLACEMENTS": Tb["DESLOC"],
                   "ELEMENT FORCES - FRAMES": Tb["FORCAS"]}, list(COMBOS))
    out = {k: r[k] for k in ("reacoes", "desloc", "pontas")}
    out["log"] = Tb.get("LOG")
    out["tabelas"] = Tb.get("TABELAS_MODELO")
    return out


def resultados_of(var: str, pasta, analise: str = "1a") -> dict:
    """Os resultados do OpenFriM no formato de converter (chave "combinação|nome")."""
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos, tabela_reacoes
    pj = Projeto.abrir(str(s2k(var, pasta)), Path(pasta) / "of")
    out: dict = {"reacoes": {}, "desloc": {}, "pontas": {}, "avisos": list(pj.sap.avisos)}
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    for c in COMBOS:
        r = pj.rodar(c, analise, "interno")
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


def pior(of: dict, sap: dict, grandeza: str, combo: str) -> tuple[float, str]:
    """Maior |OF − SAP| / max|SAP| da grandeza na combinação (e onde)."""
    chaves = [k for k in sap[grandeza] if k.startswith(combo + "|") and k in of[grandeza]]
    if not chaves:
        return 0.0, ""
    a = np.array([np.ravel(of[grandeza][k]) for k in chaves])
    b = np.array([np.ravel(sap[grandeza][k]) for k in chaves])
    esc = np.maximum(np.abs(b).max(axis=0), 1e-9)
    d = np.abs(a - b) / esc
    i = np.unravel_index(int(np.argmax(d)), d.shape)
    return float(d[i]), f"{chaves[i[0]]}[{i[1]}]"


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(VARIANTES)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
