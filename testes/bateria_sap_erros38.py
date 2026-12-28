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
  ESTAÇÕES da tabela de esforços (V e T dentro do trecho carregado);
- "np_pilar" / "np_viga": seção NÃO PRISMÁTICA (W200X35.9 → W200X26.6, EI33 parabólico) verificada pelo AISC 360-16
  ASD no SAP2000 — o pilar cônico do erros-37 e uma viga biapoiada de 6 m (5 N/mm, 20 kN de compressão) → razões,
  estações e as tabelas STEEL DESIGN.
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


def np_viga(L: float = 6000.0):
    from nucleo.conversor_sap import CargaBarra, Padrao
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import _sec
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, L, 0, 0)
    f = NB.adicionar_barra(m, a, b, "P")
    m.restricoes[a] = (True, True, True, True, False, False)
    m.restricoes[b] = (False, True, True, False, False, False)
    p = Padrao("P", 0.0)
    p.barras.append(CargaBarra(f, np.array([0.0, 0.0, -1.0]), [(0.0, L, 5.0, 5.0)]))
    p.nos.append((b, np.array([-20000.0, 0, 0, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def np_s2k(pasta, nome: str, sap: dict) -> Path:
    """.$2k do programa de "np_pilar"/"np_viga" com a seção NP e a atribuição como o SAP2000 as gravou."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas, conica
    arq = escrever_s2k(conica() if nome == "np_pilar" else np_viga(), Path(pasta) / f"{nome}.$2k", limpo=True)
    return _trocar_tabelas(arq, {k: [{c: v for c, v in r.items() if v not in (None, "") and c != "GUID"}
                                     for r in sap["tabelas"][k] if r.get("SectionName", r.get("AnalSect")) == "NP"
                                     or k == "FRAME SECTION ASSIGNMENTS"] for k in sap["tabelas"]},
                           anexar=("FRAME SECTION PROPERTIES 01 - GENERAL",))


def _rodar_np(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import NAO_PRISMATICA, _tabelas_runner, conica
    from testes.sap_rodar_norma import rodar
    m = conica() if nome == "np_pilar" else np_viga()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(m, t / "s.$2k", limpo=True), t / "out.json", "AISC 360-16", "ASD", "C1",
                   oapi=json.dumps(NAO_PRISMATICA))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["tabelas"] = Tb.get("TABELAS_MODELO")
    out["forcas"] = [x for x in Tb.get("FORCAS", []) if x.get("OutputCase") == "C1"]
    out["aco"] = {k: v for k, v in Tb.items() if k.startswith("STEEL DESIGN")}
    return out


K_LINHA = 0.05                 # N/mm/mm


def mola_linha(n: int = 2, L: float = 6000.0):
    """Viga W200X35.9 de L (6 m) em n barras sobre base elástica: mola de linha (Line Spring) vertical k = 0,05 N/mm/mm
    em todas, só U1/U2/R1 presos no nó 1 e U2 no último (Z só pelas molas), 20 kN para baixo no meio e 2 N/mm
    distribuídos na 1ª barra."""
    from nucleo.conversor_sap import CargaBarra, Padrao
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import _sec
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    nos = [NB.adicionar_no(m, L * k / n, 0, 0) for k in range(n + 1)]
    fs = [NB.adicionar_barra(m, a, b, "P") for a, b in zip(nos, nos[1:])]
    m.restricoes[nos[0]] = (True, True, False, True, False, False)
    m.restricoes[nos[-1]] = (False, True, False, False, False, False)
    p = Padrao("P", 0.0)
    p.nos.append((nos[n // 2], np.array([0, 0, -20000.0, 0, 0, 0])))
    p.barras.append(CargaBarra(fs[0], np.array([0.0, 0.0, -1.0]), [(0.0, L / n, 2.0, 2.0)]))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m, fs


def _rodar_mola(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _tabelas_runner
    from testes.sap_rodar_norma import rodar
    m, fs = mola_linha(*(float(x) if k else int(x) for k, x in enumerate(nome.split("_")[2:])))
    ops = {"mola_linha": [[str(f), 1, K_LINHA, 2] for f in fs]}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(m, t / "s.$2k", limpo=True), t / "out.json", "nenhum", "ASD", "C1",
                   oapi=json.dumps(ops))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["tabelas"] = Tb.get("TABELAS_MOLA")
    out["forcas"] = [x for x in Tb.get("FORCAS", []) if x.get("OutputCase") == "C1"]
    return out


AUTO = {"auto_ini": ("V", 12.0, 6000.0), "auto_med": ("Median", 12.0, 6000.0), "auto_med7": ("Median", 7.0, 6000.0),
        "auto_med4": ("Median", 4.0, 6000.0), "auto_curta": ("Median", 300.0, 1500.0),   # início, q (N/mm), L (mm)
        "auto_med4_r": ("Median", 4.0, 6000.0), "auto_curta_r": ("Median", 300.0, 1500.0)}   # _r: lista invertida
LISTA_AUTO = ["V", "Q", "P"]


def auto_viga(nome: str):
    """Viga biapoiada (a do np_viga: 20 kN de compressão) de L com q do caso e as seções V (W200X26.6), Q
    (W250X32.7) e P (W200X35.9); "auto_curta": nenhuma passa e a de menor razão (Q) não é a mais pesada (P)."""
    from testes.bateria_sap_modelos import _sec
    _, q, L = AUTO[nome]
    m = np_viga(L)
    _sec(m, "Q", "W250X32.7")
    m.padroes["P"].barras[0].trechos[0] = (0.0, L, q, q)
    return m


def auto_s2k(pasta, nome: str, sap: dict) -> Path:
    """.$2k do programa do caso auto_* com a lista AUTO e a atribuição como o SAP2000 as gravou."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    tb = sap["tabelas"]
    arq = escrever_s2k(auto_viga(nome), Path(pasta) / f"{nome}.$2k", limpo=True)
    return _trocar_tabelas(arq, {"FRAME SECTION PROPERTIES 01 - GENERAL": [r for r in tb[
        "FRAME SECTION PROPERTIES 01 - GENERAL"] if r["SectionName"] == "AUTO"],
        "FRAME SECTION PROPERTIES 04 - AUTO SELECT": tb["FRAME SECTION PROPERTIES 04 - AUTO SELECT"],
        "FRAME SECTION ASSIGNMENTS": tb["FRAME SECTION ASSIGNMENTS"]}, anexar=("FRAME SECTION PROPERTIES 01 - GENERAL",))


def _rodar_auto(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _tabelas_runner
    from testes.sap_rodar_norma import rodar
    ops = {"auto_select": [["AUTO", LISTA_AUTO[::-1] if nome.endswith("_r") else LISTA_AUTO, AUTO[nome][0]]],
           "secao_barra": {"1": "AUTO"}, "tabelas_com": ["AUTO", "FRAME SECTION"]}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        Tb = rodar(escrever_s2k(auto_viga(nome), t / "s.$2k", limpo=True), t / "out.json", "AISC 360-16", "ASD", "C1",
                   oapi=json.dumps(ops))
    out = _tabelas_runner(Tb, ["C1"])["C1"]
    out["tabelas"] = Tb.get("TABELAS_COM")
    out["aco"] = {k: v for k, v in Tb.items() if k.startswith("STEEL DESIGN")}
    return out


def _rodar(nome: str) -> dict:
    if nome == "mdist":
        return _rodar_mdist()
    if nome.startswith("np_"):
        return _rodar_np(nome)
    if nome.startswith("mola_linha"):
        return _rodar_mola(nome)
    if nome in AUTO:
        return _rodar_auto(nome)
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
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else [*EIXOS, "placa8", "mdist", "np_pilar", "np_viga"]
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        res[n] = _rodar(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
