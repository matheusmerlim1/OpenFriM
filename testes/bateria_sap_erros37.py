"""Bateria OpenFriM × SAP2000 (erros-37): cargas de barra e combinações pouco cobertas (N, mm).

- "momento": barra inclinada girada 30° (base engastada) + viga horizontal até um apoio rotulado, com MOMENTOS de
  barra criados pela OAPI (FrameObj.SetLoadPoint/SetLoadDistributed, MyType = 2): concentrados em eixos locais
  (1, 2, 3) e globais (Y, Z) em várias posições; junto, forças trapezoidais em dois trechos e três forças
  concentradas na viga. FRAME LOADS - POINT/DISTRIBUTED
  como o SAP2000 as grava (TABELAS) vão no .$2k do programa (momento_s2k).
- "momento_dist": o mesmo modelo só com momentos DISTRIBUÍDOS: uniforme (local 3) e trapezoidais parciais (local 1
  e local 2, este trocando de sinal).
- "mola_incl": barra espacial inclinada (girada 20°) com liberações parciais com mola em M2J/M3J e V2I/PI na viga
  seguinte (Partial Fixity), cargas nodais e distribuídas;
- "casos": casos de carga com vários padrões e fatores (CG = 1,0 G + 0,5 Q; CW = −0,8 W) e a combinação C1 deles,
  mais combinações Absolute Add, SRSS e Range dos mesmos casos (o SAP2000 dá Max/Min);
- "conica": pilar em balanço com seção NÃO PRISMÁTICA (Nonprismatic) criada pela OAPI — como o SAP2000 grava as
  tabelas e os resultados;
- "off_rz0" / "off_rz05" / "off_rz1": pórtico com end offsets (FrameObj.SetEndLengthOffset pela OAPI) de meia altura
  das peças, fator de trecho rígido 0 / 0,5 / 1 → resultados, estações e razões AISC 360-16;
- "aco_ABS" / "aco_SRSS" / "aco_RNG": o modelo "casos" com essa combinação marcada para o aço (AISC 360-16 ASD) →
  razões, esforços Max/Min e as tabelas STEEL DESIGN.
Valores em erros37_sap.json.

    python -P -m testes.bateria_sap_erros37 <saida.json> [caso,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaBarra, CargaPonto, Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import BAIXO, FIXO, _base, _combo, _sec

# (barra, padrão, "ponto"|"dist", Dir, d1, d2, v1, v2, sistema, tipo) — d relativos; tipo 2 = momento (N·mm, N·mm/mm)
CARGAS_MOMENTO = [
    ["1", "P", "ponto", "3", 0.4, 0.0, 5.0e6, 0.0, "Local", 2],
    ["1", "P", "ponto", "Y", 0.7, 0.0, -3.0e6, 0.0, "GLOBAL", 2],
    ["2", "P", "ponto", "2", 0.25, 0.0, 4.0e6, 0.0, "Local", 2],
    ["2", "P", "ponto", "1", 0.5, 0.0, 2.0e6, 0.0, "Local", 2],
    ["2", "P", "ponto", "Z", 0.8, 0.0, 3.0e6, 0.0, "GLOBAL", 2],
    ["2", "P", "dist", "2", 0.0, 0.3, 2.0, 5.0, "Local", 1],
    ["2", "P", "dist", "2", 0.3, 0.6, 5.0, 1.0, "Local", 1],
    ["2", "P", "ponto", "2", 0.1, 0.0, -2000.0, 0.0, "Local", 1],
    ["2", "P", "ponto", "2", 0.5, 0.0, -3000.0, 0.0, "Local", 1],
    ["2", "P", "ponto", "3", 0.9, 0.0, 1500.0, 0.0, "Local", 1],
]
MOMENTO_DIST = [["1", "P", "dist", "1", 0.2, 0.8, 500.0, 1500.0, "Local", 2],
                ["2", "P", "dist", "3", 0.0, 1.0, 1000.0, 1000.0, "Local", 2],
                ["2", "P", "dist", "2", 0.2, 0.7, -800.0, 400.0, "Local", 2]]
TABELAS = ("FRAME LOADS - POINT", "FRAME LOADS - DISTRIBUTED")


def momento_base():
    """Barra inclinada (0,0,0)–(4000,0,3000) girada 30° + viga até (10000,0,3000); padrão P sem cargas (vão pela
    OAPI no SAP2000 e pelas TABELAS gravadas por ele no .$2k do programa)."""
    m = _base(0.0)
    _sec(m, "V", "W200X22.5")
    a, b, c = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 4000, 0, 3000), NB.adicionar_no(m, 10000, 0, 3000)
    f1 = NB.adicionar_barra(m, a, b, "V")
    NB.adicionar_barra(m, b, c, "V")
    m.barras[f1]["ang"] = 30.0
    m.restricoes[a] = FIXO
    m.restricoes[c] = (True, True, True, True, False, False)
    m.padroes["P"] = Padrao("P", 0.0)
    _combo(m, [("P", 1.0)])
    return m


def momento_s2k(pasta, sap: dict) -> Path:
    """.$2k do programa com as cargas de barra como o SAP2000 as gravou (sap["tabelas"])."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    pasta = Path(pasta)
    arq = escrever_s2k(momento_base(), pasta / "momento.$2k", limpo=True)
    txt = arq.read_text(encoding="utf-8").rstrip()
    fim = "END TABLE DATA"
    corpo = txt[:txt.rindex(fim)] if fim in txt else txt + "\n"
    extra = []
    for nome in TABELAS:
        extra.append(f'TABLE:  "{nome}"')
        for r in sap["tabelas"].get(nome) or []:
            extra.append("   " + "   ".join(f'{k}="{v}"' if isinstance(v, str) and " " in v else f"{k}={v}"
                                           for k, v in r.items() if v is not None and v != ""))
        extra.append("")
    arq.write_text(corpo + "\n".join(extra) + "\n" + fim + "\n", encoding="utf-8")
    return arq


def conica_s2k(pasta, sap: dict) -> Path:
    """.$2k do programa do pilar cônico com a seção NP e a atribuição como o SAP2000 as gravou (sap["tabelas"])."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    arq = escrever_s2k(conica(), Path(pasta) / "conica.$2k", limpo=True)
    return _trocar_tabelas(arq, {k: [{c: v for c, v in r.items() if v not in (None, "") and c != "GUID"}
                                     for r in sap["tabelas"][k] if r.get("SectionName", r.get("AnalSect")) == "NP"
                                     or k == "FRAME SECTION ASSIGNMENTS"] for k in sap["tabelas"]},
                           anexar=("FRAME SECTION PROPERTIES 01 - GENERAL",))


def _linha_s2k(r: dict) -> str:
    return "   " + "   ".join(f'{k}="{v}"' if isinstance(v, str) and (" " in v or not v) else f"{k}={v}"
                              for k, v in r.items())


def _trocar_tabelas(arq: Path, tabs: dict, anexar=()) -> Path:
    """Troca (ou acrescenta) as tabelas do .$2k; as de `anexar` ganham as linhas no fim em vez de trocadas."""
    linhas, out, atual, feitas = arq.read_text(encoding="utf-8").splitlines(), [], None, set()
    for ln in linhas:
        if ln.startswith("TABLE:") or ln.startswith("END TABLE DATA"):
            if atual in tabs and atual in anexar:
                out += [_linha_s2k(r) for r in tabs[atual]]
            atual = ln.split('"')[1] if ln.startswith("TABLE:") else None
            if ln.startswith("END TABLE DATA"):
                for k in tabs:
                    if k not in feitas:
                        out += [f'TABLE:  "{k}"'] + [_linha_s2k(r) for r in tabs[k]] + [""]
            out.append(ln)
            if atual in tabs:
                feitas.add(atual)
                if atual not in anexar:
                    out += [_linha_s2k(r) for r in tabs[atual]]
            continue
        if atual in tabs and atual not in anexar and ln.strip():
            continue
        out.append(ln)
    arq.write_text("\n".join(out) + "\n", encoding="utf-8")
    return arq


def mola_incl():
    """Barra espacial (0,0,0)–(3000,2000,2500) girada 20°, base engastada; viga dela até (3000,6000,2500) rotulada;
    molas: M2J 1,5e9 e M3J 2,0e9 N·mm/rad na inclinada; V2I 5e3 N/mm e PI 2e4 N/mm na viga (com M3I solto)."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X22.5")
    a, b, c = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 3000, 2000, 2500), NB.adicionar_no(m, 3000, 6000, 2500)
    f1, f2 = NB.adicionar_barra(m, a, b, "P"), NB.adicionar_barra(m, b, c, "V")
    m.barras[f1]["ang"] = 20.0
    m.barras[f1]["rel_j"] = ("M2J", "M3J")
    m.barras[f1]["mola"] = {"M2J": 1.5e9, "M3J": 2.0e9}
    m.barras[f2]["rel_i"] = ("PI", "V2I", "M3I")
    m.barras[f2]["mola"] = {"PI": 2.0e4, "V2I": 5.0e3}
    m.restricoes[a] = FIXO
    m.restricoes[c] = FIXO
    p = Padrao("P", 0.0)
    p.nos.append((b, np.array([4000.0, -3000.0, -6000.0, 1.0e6, 0, 0])))
    p.barras.append(CargaBarra(f2, BAIXO, [(0.0, 4000.0, 3.0, 3.0)]))
    p.barras.append(CargaBarra(f1, np.array([1.0, 0, 0]), [(500.0, 3000.0, 2.0, 1.0)]))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def conica():
    """Pilar em balanço de 4 m (base engastada) que vai ao SAP2000 com a seção P (W200X35.9) e lá ganha, pela OAPI, a
    seção não prismática NP de P (base) a V (W200X26.6, topo), EI33 parabólico e EI22 linear (NAO_PRISMATICA);
    10 kN em X, 4 kN em Y e −50 kN em Z no topo."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, 4000)
    NB.adicionar_barra(m, a, b, "P")
    m.restricoes[a] = FIXO
    p = Padrao("P", 0.0)
    p.nos.append((b, np.array([10000.0, 4000.0, -50000.0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


NAO_PRISMATICA = {"nao_prismatica": [["NP", ["P"], ["V"], [1.0], [1], [2], [1]]], "secao_barra": {"1": "NP"},
                  "tabelas_modelo": ["FRAME SECTION PROPERTIES 01 - GENERAL",
                                     "FRAME SECTION PROPERTIES 05 - NONPRISMATIC",
                                     "FRAME SECTION ASSIGNMENTS"]}
def portico_off():
    """Pórtico plano 6 × 4 m (pilares W200X35.9 engastados, viga W200X26.6) para os end offsets (OFFSETS, pela OAPI):
    10 N/mm na viga, 8 kN a 90 mm do nó I da viga (dentro do offset de 100 mm), 12 kN lateral no topo esquerdo."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 4000), NB.adicionar_no(m, 6000, 0, 4000)
    NB.adicionar_barra(m, a, c, "P")
    NB.adicionar_barra(m, b, d, "P")
    v = NB.adicionar_barra(m, c, d, "V")
    m.restricoes[a] = m.restricoes[b] = FIXO
    for j in (c, d):
        m.restricoes[j] = (False, True, False, True, False, True)
    p = Padrao("P", 0.0)
    p.barras.append(CargaBarra(v, BAIXO, [(0.0, 6000.0, 10.0, 10.0)]))
    p.pontos.append(CargaPonto(v, BAIXO, 90.0, 8000.0))
    p.nos.append((c, np.array([12000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


# variante → {barra: [auto, L1, L2, rz]}
OFFSETS = {"off_rz0": {"1": [False, 0.0, 103.5, 0.0], "2": [False, 0.0, 103.5, 0.0], "3": [False, 100.5, 100.5, 0.0]},
           "off_rz05": {"1": [False, 0.0, 103.5, 0.5], "2": [False, 0.0, 103.5, 0.5], "3": [False, 100.5, 100.5, 0.5]},
           "off_rz1": {"1": [False, 0.0, 103.5, 1.0], "2": [False, 0.0, 103.5, 1.0], "3": [False, 100.5, 100.5, 1.0]},
           "off_rel": {"1": [False, 0.0, 103.5, 0.6], "2": [False, 0.0, 103.5, 0.6], "3": [False, 100.5, 300.0, 0.6]}}


def portico_off_var(nome: str):
    """portico_off; "off_rel": a viga com M3 solto no nó I (liberação com end offset)."""
    m = portico_off()
    if nome == "off_rel":
        m.barras[3]["rel_i"] = ("M3I",)
    return m
COMBOS_EXTRA = ("ABS", "SRSS", "RNG")


def casos():
    """Pórtico plano 6 × 4 m (W200X35.9 / W200X26.6) com padrões G (vertical na viga), Q (vertical) e W (lateral);
    casos CG = 1,0 G + 0,5 Q e CW = −0,8 W; C1 = 1,2 CG + 1,0 CW (Linear Add); ABS/SRSS/RNG dos casos."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 4000), NB.adicionar_no(m, 6000, 0, 4000)
    NB.adicionar_barra(m, a, c, "P")
    NB.adicionar_barra(m, b, d, "P")
    v = NB.adicionar_barra(m, c, d, "V")
    m.restricoes[a] = m.restricoes[b] = FIXO
    for j in (c, d):
        m.restricoes[j] = (False, True, False, True, False, True)
    for nome, carga in (("G", (v, 4.0)), ("Q", (v, 6.0))):
        p = Padrao(nome, 0.0)
        p.barras.append(CargaBarra(carga[0], BAIXO, [(0.0, 6000.0, carga[1], carga[1])]))
        m.padroes[nome] = p
    w = Padrao("W", 0.0)
    w.nos.append((c, np.array([10000.0, 0, 0, 0, 0, 0])))
    m.padroes["W"] = w
    m.casos["CG"] = {"tipo": "LinStatic", "cargas": [("G", 1.0), ("Q", 0.5)]}
    m.casos["CW"] = {"tipo": "LinStatic", "cargas": [("W", -0.8)]}
    _combo(m, [("CG", 1.2), ("CW", 1.0)])
    for nome, tipo in zip(COMBOS_EXTRA, ("Absolute Add", "SRSS", "Range")):
        m.combos[nome] = {"tipo": tipo, "aco": None, "casos": [("CG", 1.2), ("CW", 1.0)]}
    return m


def _tabelas_runner(Tb: dict, combos) -> dict:
    from testes.bateria_sap_erros23 import de_runner
    out = {c: de_runner(Tb, c) for c in combos}
    for c in combos:                              # Max/Min (Absolute Add, SRSS, Range): os dois passos
        for k, tab in (("reacoes", "REACOES"), ("desloc", "DESLOC")):
            for x in Tb.get(tab, []):
                if x.get("OutputCase") == c and x.get("StepType"):
                    out[c].setdefault(k + "_passos", []).append(x)
    return out


def rodar(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar as rodar_sap
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        if nome in ("momento", "momento_dist"):
            arq = escrever_s2k(momento_base(), t / "s.$2k", limpo=True)
            cargas = CARGAS_MOMENTO if nome == "momento" else MOMENTO_DIST
            Tb = rodar_sap(arq, t / "out.json", "nenhum", "ASD", "C1", oapi=json.dumps({"carga_barra": cargas}))
            out = _tabelas_runner(Tb, ["C1"])["C1"]
            out["tabelas"] = {k: Tb.get(k) for k in TABELAS}
            return out
        if nome in OFFSETS:
            Tb = rodar_sap(escrever_s2k(portico_off_var(nome), t / "s.$2k", limpo=True), t / "out.json", "AISC 360-16",
                           "ASD",
                           "C1", oapi=json.dumps({"offsets": OFFSETS[nome],
                                                  "tabelas_modelo": ["FRAME OFFSET ALONG LENGTH ASSIGNMENTS"]}))
            out = _tabelas_runner(Tb, ["C1"])["C1"]
            out["tabelas"] = Tb.get("TABELAS_MODELO")
            out["forcas"] = [x for x in Tb.get("FORCAS", []) if x.get("OutputCase") == "C1"]
            return out
        if nome == "conica":
            Tb = rodar_sap(escrever_s2k(conica(), t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD", "C1",
                           oapi=json.dumps(NAO_PRISMATICA))
            out = _tabelas_runner(Tb, ["C1"])["C1"]
            out["tabelas"] = Tb.get("TABELAS_MODELO")
            return out
        if nome.startswith("aco_"):               # aco_ABS…: a combinação marcada para o aço (AISC 360-16 ASD)
            c = nome[4:]
            combos = [c] + [x for x in ("C1", *COMBOS_EXTRA) if x != c]
            Tb = rodar_sap(escrever_s2k(casos(), t / "s.$2k", limpo=True), t / "out.json", "AISC 360-16", "ASD",
                           "+".join(combos))
            return {"razoes": _tabelas_runner(Tb, [c])[c]["razoes"], "forcas": [x for x in Tb.get("FORCAS", [])
                                                                              if x.get("OutputCase") == c],
                    "aco": {k: v for k, v in Tb.items() if k.startswith("STEEL DESIGN")}}
        m = mola_incl() if nome == "mola_incl" else casos()
        combos = ["C1", *COMBOS_EXTRA] if nome == "casos" else ["C1"]
        Tb = rodar_sap(escrever_s2k(m, t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD", "+".join(combos))
        r = _tabelas_runner(Tb, combos)
        return r["C1"] if nome == "mola_incl" else r


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else ["momento", "momento_dist", "mola_incl", "casos"]
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
