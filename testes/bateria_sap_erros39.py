"""Bateria OpenFriM × SAP2000 (erros-39): pressão de superfície nas áreas (AREA LOADS - SURFACE PRESSURE), com e
sem padrão de nós (Joint Pattern).

Placa 1 200 × 900 mm em 3 × 3 áreas (um elemento cada), chapa A36 de 10 mm (Shell-Thin; "_grossa" = Shell-Thick),
bordas com as translações presas; DEAD sem carga no .$2k — a pressão vem pela OAPI (testes/sap_oapi_extra
"padrao_nos" + "pressao_area"):
- "pr_base" / "pr_topo": 5 kPa uniforme na face −1 (base) / −2 (topo);
- "pr_jp": 4 kPa no topo × padrão de nós p = 1 + x/1000 + 2·y/1000 (valores por nó, variação linear);
- "pr_jp_neg": 4 kPa na base × padrão p = (x − 500)/400 (negativo de um lado);
- "pr_incl": a placa inclinada (35° em torno de X, 30° em Z) com o padrão de "pr_jp" na base;
- "pr_borda": 0,2 N/mm² na borda 1 (lado 1→2) das áreas da 1ª fileira (no plano);
- "pr_jp_grossa": "pr_jp" em Shell-Thick;
- "pr_borda_jp": 50 N/mm² × padrão "lin" na borda 2 (lado 2→3) das áreas da fileira do meio (bordas internas soltas);
- "pr_borda_incl": a placa inclinada com 40 N/mm² × padrão "neg" na borda 3 das áreas da fileira do meio.
Saída: deslocamentos, reações e as tabelas que o SAP2000 grava (PRESSAO_TAB). "s2k_<caso>": o .$2k GRAVADO PELO
PROGRAMA depois de ler o caso (SURFACE PRESSURE e JOINT PATTERN, InitialCond no arquivo, sem OAPI) — o SAP2000 tem
de dar o mesmo.
"auto_lim_<x>": o auto_med4 do erros-38 (Auto Select) com o limite de razão das preferências = x pela OAPI
(GetPreference 1–60 e a tabela PREFERENCES em "pref"). Casos não lineares (coluna(): pilar W200X35.9 de 3 m
engastado, PA = 300 kN para baixo e PB = 10 kN em X no topo; C1 = 1 × o caso do fim):
- "nl_ini" / "nl_ini_pd": CB não linear (sem / com P-Δ) com PB e caso inicial CA (não linear com PA);
- "lin_ini_pd": CB LINEAR com PB e a rigidez do fim de CA (não linear P-Δ com PA);
- "estagios": CS com estágios (1: Add ALL + PA; 2: PB), sem não linearidade geométrica; "estagios_pd": com P-Δ.
Carga uniforme nas eixos locais/projetada (AreaObj.SetLoadUniform): "ul3" 5 kPa em 3 local na placa horizontal;
"ul1_incl" 2 N/mm² em 1 local na inclinada (no plano) com ângulo de 20° nas áreas; "ul_gproj_incl" 5 kPa Gravity
projetada na inclinada. "temp_jp" / "def_jp": o pórtico plano do erros-7 (sem as cargas dele) com ΔT = 30 °C /
deformação axial 5e-4 × padrão de nós (1; 0,5; 2; 3 nos nós) nas 3 barras. Valores em erros39_sap.json.

    python -P -m testes.bateria_sap_erros39 <saida.json> [caso,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from testes.bateria_sap_modelos import _base, _combo

A, B, N1, N2 = 1200.0, 900.0, 3, 3
CASOS = {"pr_base": (-1, 0.005, None), "pr_topo": (-2, 0.005, None), "pr_jp": (-2, 0.004, "lin"),
         "pr_jp_neg": (-1, 0.004, "neg"), "pr_incl": (-1, 0.004, "lin"), "pr_borda": (1, 0.2, None),
         "pr_jp_grossa": (-2, 0.004, "lin"), "pr_borda_jp": (2, 50.0, "lin"), "pr_borda_incl": (3, 40.0, "neg")}


def _giro(eixo: str, graus: float) -> np.ndarray:
    c, s = np.cos(np.radians(graus)), np.sin(np.radians(graus))
    if eixo == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def valor_padrao(tipo: str, x: float, y: float) -> float:
    """Valor do padrão de nós no ponto (x, y) da placa (coordenadas no plano da placa, mm)."""
    return 1.0 + x / 1000.0 + 2.0 * y / 1000.0 if tipo == "lin" else (x - 500.0) / 400.0


def placa(nome: str):
    """(modelo, {(i, j): nó}, [áreas], {nó: (x, y) no plano}) do caso."""
    from nucleo.edicao import areas as EA
    from nucleo.edicao import nos_barras as NB
    m = _base(0.0)
    EA.definir_secao_area(m, "CH", "casca", "A36", 10.0)
    m.secoes_area["CH"]["sap_tipo"] = "Shell-Thick" if nome.endswith("_grossa") else "Shell-Thin"
    T = _giro("z", 30.0) @ _giro("x", 35.0) if "incl" in nome else np.eye(3)
    ids, xy = {}, {}
    for j in range(N2 + 1):
        for i in range(N1 + 1):
            x, y = i * A / N1, j * B / N2
            ids[i, j] = NB.adicionar_no(m, *map(float, T @ np.array([x, y, 0.0])))
            xy[ids[i, j]] = (x, y)
    areas = []
    for j in range(N2):
        for i in range(N1):
            areas.append(EA.adicionar_area(m, [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "CH"))
    m.malha_area = 1e6
    if nome == "ul1_incl":                         # ângulo do eixo 1 das áreas (o mesmo da OAPI)
        for k in areas:
            m.areas[k]["ang"] = 20.0
    for (i, j), q in ids.items():
        if i in (0, N1) or j in (0, N2):
            m.restricoes[q] = (True, True, True, False, False, False)
    _combo(m, [("DEAD", 1.0)])
    return m, ids, areas, xy


UNIF = {"ul3": (0.005, 3), "ul1_incl": (2.0, 1), "ul_gproj_incl": (0.005, 11)}


def operacoes(nome: str, m, areas, xy) -> dict:
    """JSON da OAPI (sap_oapi_extra) do caso: o padrão de nós e as pressões."""
    na = m.rotulos.get("areas", {})
    if nome in UNIF:
        v, d = UNIF[nome]
        ops = {"unif_area": [[na.get(k, str(k)), "DEAD", v, d, "Local" if d <= 3 else "Global"] for k in areas]}
        if nome == "ul1_incl":
            ops["eixos_area"] = {na.get(k, str(k)): 20.0 for k in areas}
        return ops
    face, v, tipo = CASOS[nome]
    ops: dict = {"pressao_area": []}
    if tipo:
        ops["padrao_nos"] = {"JP1": {str(m.nome_junta(k)): valor_padrao(tipo, *p) for k, p in xy.items()}}
    alvo = areas if face < 0 else areas[:N1] if nome == "pr_borda" else areas[N1:2 * N1]
    ops["pressao_area"] = [[na.get(k, str(k)), "DEAD", face, v, "JP1" if tipo else ""] for k in alvo]
    return ops


def _rodar_auto(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _tabelas_runner
    from testes.bateria_sap_erros38 import LISTA_AUTO, auto_viga
    from testes.sap_rodar_norma import rodar
    lim = float(nome.split("_")[2])
    ops = {"auto_select": [["AUTO", LISTA_AUTO, "Median"]], "secao_barra": {"1": "AUTO"},
           "tabelas_com": ["AUTO", "FRAME SECTION"], "ler_pref": [1, 60],
           "preferencia_aco": ITEM_LIM and [[ITEM_LIM, lim]]}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(auto_viga("auto_med4"), t / "s.$2k", limpo=True), t / "out.json", "AISC 360-16", "ASD",
                   "C1", oapi=json.dumps(ops))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["tabelas"] = Tb.get("TABELAS_COM")
    out["pref"] = {"tab": Tb.get("PREF_TAB"), "get": Tb.get("GET_PREF")}
    out["aco"] = {k: v for k, v in Tb.items() if k.startswith("STEEL DESIGN")}
    return out


NL = {"nl_ini": ("nl", False), "nl_ini_pd": ("nl", True), "lin_ini_pd": ("lin", True), "estagios": ("estagios", False),
      "estagios_pd": ("estagios", True)}


def coluna(nome: str):
    from nucleo.conversor_sap import Padrao
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import _sec
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, 3000)
    NB.adicionar_barra(m, a, b, "P")
    m.restricoes[a] = (True,) * 6
    for p, v in (("PA", [0, 0, -300000.0]), ("PB", [10000.0, 0, 0])):
        m.padroes[p] = Padrao(p, 0.0)
        m.padroes[p].nos.append((b, np.array([*v, 0, 0, 0], float)))
    if NL[nome][0] == "estagios":
        m.casos["CS"] = {"tipo": "LinStatic", "cargas": [("PA", 1.0), ("PB", 1.0)]}
        m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("CS", 1.0)]}
    else:
        m.casos["CA"] = {"tipo": "LinStatic", "cargas": [("PA", 1.0)]}
        m.casos["CB"] = {"tipo": "LinStatic", "cargas": [("PB", 1.0)]}
        m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("CB", 1.0)]}
    return m


def ops_nl(nome: str) -> dict:
    tipo, pd = NL[nome]
    if tipo == "estagios":
        return {"casos_nl": [{"nome": "CS", "tipo": "estagios", "pdelta": pd, "estagios": [
            [[1, "Group", "ALL", "", "", 0.0], [4, "Group", "ALL", "Load", "PA", 1.0]],
            [[4, "Group", "ALL", "Load", "PB", 1.0]]]}], "tabelas_com": ["CASE"]}
    return {"casos_nl": [{"nome": "CA", "tipo": "nl", "pdelta": pd, "cargas": [["PA", 1.0]]},
                         {"nome": "CB", "tipo": tipo, "pdelta": pd, "cargas": [["PB", 1.0]], "inicial": "CA"}]}


def _rodar_nl(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _tabelas_runner
    from testes.sap_rodar_norma import rodar
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(coluna(nome), t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD",
                   "C1+CS" if "estagios" in nome else "C1", oapi=json.dumps(ops_nl(nome)))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["caso"] = {k: [x for x in Tb.get(k, []) if x.get("OutputCase") == "CS"] for k in ("DESLOC", "REACOES")}
    out["tabelas"] = Tb.get("CASOS_TAB")
    out["forcas"] = [x for x in Tb.get("FORCAS", []) if x.get("OutputCase") == "C1"]
    return out


PADRAO_PORTICO = (1.0, 0.5, 2.0, 3.0)


def portico_jp():
    """O pórtico plano (testes/bateria_sap_modelos.portico_plano) só com o peso próprio no DEAD."""
    from testes.bateria_sap_modelos import portico_plano
    m = portico_plano()
    m.padroes["P"].barras.clear()
    m.padroes["P"].nos.clear()
    return m


def _rodar_temp(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _tabelas_runner
    from testes.sap_rodar_norma import rodar
    m = portico_jp()
    jp = {str(m.nome_junta(j)): v for j, v in zip(sorted(m.juntas), PADRAO_PORTICO)}
    tipo, v = ("temp", 30.0) if nome == "temp_jp" else ("strain", 5e-4)
    ops = {"padrao_nos": {"JP1": jp}, "temp_barra": [[str(m.nome_barra(f)), "P", tipo, v, "JP1"] for f in m.barras]}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(m, t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD", "C1",
                   oapi=json.dumps(ops))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["tabelas"] = Tb.get("TEMP_TAB")
    out["forcas"] = [x for x in Tb.get("FORCAS", []) if x.get("OutputCase") == "C1"]
    return out


ITEM_LIM = 25                      # item da SetPreference do limite de razão (SRatioLimit; medido: 0,95 no 25)


def _rodar(nome: str) -> dict:
    if nome in NL:
        return _rodar_nl(nome)
    if nome in ("temp_jp", "def_jp"):
        return _rodar_temp(nome)
    if nome.startswith("auto_lim_"):
        return _rodar_auto(nome)
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _tabelas_runner
    from testes.sap_rodar_norma import rodar
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        if nome.startswith("s2k_"):
            from nucleo.sap.leitura import ler_sap
            if nome[4:] in NL:
                from testes.test_erro_caso_inicial_sap import s2k
            else:
                from testes.test_erro_pressao_area_sap import s2k
            arq = escrever_s2k(ler_sap(s2k(t, nome[4:])), t / "de_novo.$2k", limpo=True)
            ops = {"tabelas_com": ["PATTERN", "PRESSURE", "CASE"]}
            Tb = rodar(arq, t / "out.json", "nenhum", "ASD", "C1", oapi=json.dumps(ops))
            Tb["PRESSAO_TAB"] = Tb.get("TABELAS_COM")
        else:
            m, _, areas, xy = placa(nome)
            Tb = rodar(escrever_s2k(m, t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD", "C1",
                       oapi=json.dumps(operacoes(nome, m, areas, xy)))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["tabelas"] = Tb.get("PRESSAO_TAB")
    out["log"] = Tb.get("LOG")
    return out


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(CASOS)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
