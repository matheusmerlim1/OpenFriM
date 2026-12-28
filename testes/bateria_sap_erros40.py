"""Bateria OpenFriM × SAP2000 (erros-40): AISC 360 em seções e esforços pouco usados, com e sem sobrescritas.

Balanços isostáticos (engaste em x = 0, eixo da barra em +X; força na ponta [Fx, Fy, Fz, Mx, My, Mz]): Fz flete no
eixo maior (M3), Fy no menor (M2). Seções: W200X26.6 (biblioteca AISC), C150X12.2 (U pelas dimensões), tubo
retangular 150 × 100 × 6 de canto vivo, cantoneira desigual 102 × 76 × 6,4, cantoneira igual 76 × 76 × 6,4, dupla
cantoneira 2" × 3/16" afastada de 8 mm e T 150 × 150 × 10 × 8. Por seção, sete barras: flexão nos dois eixos,
cortante V3 no eixo fraco (balanço curto), compressão com flexão nos dois eixos, tração com flexão nos dois eixos,
flexão só no eixo fraco para +2 e para −2 e pilar só com compressão (flexo-torção nas monossimétricas). N, mm, A36,
combinação C1; valores do SAP2000 26 em erros40_sap.json.

    python -P -m testes.bateria_sap_erros40 <saida.json> [variante,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from testes.bateria_sap_modelos import FIXO, _base, _combo, cantoneira


def _secoes() -> dict:
    from nucleo import trelica_perfis as TP
    from nucleo.edicao.secoes import secao_catalogo, secao_parametrica
    from testes.bateria_sap_formas33 import tee
    return {"W": dict(secao_catalogo("W200X26.6", "A36"), SectionName="W200X26.6"),
            "U": dict(secao_catalogo("C150X12.2", "A36"), SectionName="U"),
            "B": secao_parametrica("B", "Box", "A36", 150.0, 100.0, 6.0, 6.0),
            "LD": cantoneira("LD", 102.0, 76.0, 6.4),
            "LI": cantoneira("LI", 76.0, 76.0, 6.4),
            "L2": dict(TP.secao_parametrica('2L 2"x3/16"+8', "A36"), SectionName="L2"),
            "T": tee("T", 150.0, 150.0, 10.0, 8.0)}


# força de referência (N) por seção: razões entre ~0,3 e ~1,2
F = {"W": 6000.0, "U": 2500.0, "B": 5000.0, "LD": 1200.0, "LI": 800.0, "L2": 600.0, "T": 2500.0}
# (nome da barra, L (mm), carga na ponta em múltiplos de F)
BARRAS = (("biax", 2000.0, (0, 0.3, -1, 0, 0, 0)),
          ("v3", 300.0, (0, 4, 0, 0, 0, 0)),
          ("cbiax", 2000.0, (-8, 0.15, -0.5, 0, 0, 0)),
          ("tbiax", 2000.0, (10, 0.15, -0.5, 0, 0, 0)),
          ("y+", 1500.0, (0, 0.5, 0, 0, 0, 0)),
          ("y-", 1500.0, (0, -0.5, 0, 0, 0, 0)),
          ("pilar", 2500.0, (-25, 0, 0, 0, 0, 0)))


def modelo():
    """Modelo e {nome_barra: (seção, caso)} — barras numeradas na ordem de seções × BARRAS."""
    m = _base(0.0)
    p = Padrao("P", 0.0)
    mapa = {}
    for k, (nome, s) in enumerate(_secoes().items()):
        m.secoes[s["SectionName"]] = s
        for j, (caso, L, c) in enumerate(BARRAS):
            a = NB.adicionar_no(m, 0.0, 1000.0 * (7 * k + j), 0.0)
            b = NB.adicionar_no(m, L, 1000.0 * (7 * k + j), 0.0)
            f = NB.adicionar_barra(m, a, b, s["SectionName"])
            m.restricoes[a] = FIXO
            p.nos.append((b, F[nome] * np.array(c, float)))
            mapa[str(f)] = (nome, caso)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m, mapa


def barras(sec=None, caso=None) -> list[str]:
    _, mapa = modelo()
    return [f for f, (s, c) in mapa.items() if (sec is None or s == sec) and (caso is None or c == caso)]


# sobrescritas por caso (item da SetOverwrite da AISC 360-16/22): 16 NetAreaRatio, 19 XLMinor, 20 XLLTB, 24 K2Minor,
# 25 KLTB, 28 Cb, 35 Fy, 41 Vn2, 42 Vn3, 23 K2Major
OW_CASO = {"biax": [(28, 1.6), (35, 300.0)], "v3": [(42, 60000.0), (41, 80000.0)],
           "cbiax": [(23, 1.4), (24, 0.8), (19, 0.6)], "tbiax": [(16, 0.7)],
           "y+": [(20, 0.5)], "y-": [(35, 280.0)], "pilar": [(25, 1.5), (19, 0.7)]}
# preferências 6–12 (Ω ou φ de flexão, compressão, escoamento e ruptura na tração, cortante, cortante do I laminado,
# torção) diferentes das padrão
PREF_ASD = [[6, 1.80], [7, 1.75], [8, 1.70], [9, 2.10], [10, 1.60], [11, 1.55], [12, 1.65]]
PREF_LRFD = [[6, 0.85], [7, 0.80], [8, 0.88], [9, 0.70], [10, 0.86], [11, 0.95], [12, 0.80]]
# variante → (código, método, com sobrescritas, preferências [(item, valor)])
VARIANTES = {"a16": ("AISC 360-16", "ASD", False, []), "l16": ("AISC 360-16", "LRFD", False, []),
             "a22": ("AISC 360-22", "ASD", False, []), "ow16": ("AISC 360-16", "ASD", True, []),
             "owl22": ("AISC 360-22", "LRFD", True, []),
             "pref_a": ("AISC 360-16", "ASD", False, PREF_ASD), "pref_l": ("AISC 360-22", "LRFD", False, PREF_LRFD)}


# cantoneiras de abas desiguais (d, b, t) e força de referência (N): flexão F10 nos eixos principais
ANGULOS = {"A1": (102.0, 76.0, 6.4, 1200.0), "A2": (152.0, 102.0, 9.5, 4000.0), "A3": (127.0, 76.0, 4.8, 900.0),
           "A4": (76.0, 51.0, 6.4, 500.0), "A5": (102.0, 76.0, 9.5, 1600.0)}
# (caso, L, carga em múltiplos de F): Fz para baixo em 4 comprimentos, para cima, Fy para ±2
CASOS_ANG = (("z1", 1000.0, (0, 0, -1.4, 0, 0, 0)), ("z2", 2000.0, (0, 0, -1, 0, 0, 0)),
             ("z3", 3000.0, (0, 0, -0.7, 0, 0, 0)), ("z4", 4000.0, (0, 0, -0.5, 0, 0, 0)),
             ("z2+", 2000.0, (0, 0, 1, 0, 0, 0)), ("y+", 1500.0, (0, 0.5, 0, 0, 0, 0)),
             ("y-", 1500.0, (0, -0.5, 0, 0, 0, 0)))


def modelo_angulos():
    """Balanços de cantoneira de abas desiguais (seções ANGULOS × CASOS_ANG) e {barra: (seção, caso)}."""
    m = _base(0.0)
    p = Padrao("P", 0.0)
    mapa = {}
    for k, (nome, (d, b, t, f0)) in enumerate(ANGULOS.items()):
        m.secoes[nome] = cantoneira(nome, d, b, t)
        for j, (caso, L, c) in enumerate(CASOS_ANG):
            y = 1000.0 * (len(CASOS_ANG) * k + j)
            a, e = NB.adicionar_no(m, 0.0, y, 0.0), NB.adicionar_no(m, L, y, 0.0)
            f = NB.adicionar_barra(m, a, e, nome)
            m.restricoes[a] = FIXO
            p.nos.append((e, f0 * np.array(c, float)))
            mapa[str(f)] = (nome, caso)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m, mapa


def sap_angulos(cod: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, _ = modelo_angulos()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        T = rodar(s2k, t / "out.json", cod, "ASD", "C1", "", "", json.dumps({"props_secao": list(ANGULOS)}))
    return {k: v for k, v in T.items() if k.startswith(("STEEL DESIGN 2", "PROPS_SECAO", "SECAO_TAB"))}


# cantoneira simples e dupla com UMA sobrescrita por barra (L = 2 m): (caso, carga em múltiplos de F, [(item, valor)])
CASOS_OW_ANG = (("m_xlltb", (0, 0, -1, 0, 0, 0), [(20, 0.5)]), ("m_kltb", (0, 0, -1, 0, 0, 0), [(25, 1.5)]),
                ("m_xlmaj", (0, 0, -1, 0, 0, 0), [(18, 0.5)]), ("m_xlmin", (0, 0, -1, 0, 0, 0), [(19, 0.5)]),
                ("m_cb", (0, 0, -1, 0, 0, 0), [(28, 1.4)]), ("m+_xlltb", (0, 0, 1, 0, 0, 0), [(20, 0.5)]),
                ("y_xlltb", (0, 0.5, 0, 0, 0, 0), [(20, 0.5)]), ("y_xlmin", (0, 0.5, 0, 0, 0, 0), [(19, 0.5)]),
                ("y_kltb", (0, 0.5, 0, 0, 0, 0), [(25, 1.5)]),
                ("c_kltb", (-6, 0, 0, 0, 0, 0), [(25, 2.0)]), ("c_k2min", (-6, 0, 0, 0, 0, 0), [(24, 1.5)]),
                ("c_xlmaj", (-6, 0, 0, 0, 0, 0), [(18, 1.5)]), ("c_xl05", (-6, 0, 0, 0, 0, 0), [(18, 0.5), (19, 0.5)]),
                ("c_xlltb", (-6, 0, 0, 0, 0, 0), [(20, 0.5)]))


def modelo_ow_ang():
    """Balanços de 2 m de LI e L2 com os casos de CASOS_OW_ANG e {barra: (seção, caso)}."""
    m = _base(0.0)
    p = Padrao("P", 0.0)
    mapa = {}
    secs = _secoes()
    for k, nome in enumerate(("LI", "L2")):
        m.secoes[nome] = secs[nome]
        for j, (caso, c, _) in enumerate(CASOS_OW_ANG):
            y = 1000.0 * (len(CASOS_OW_ANG) * k + j)
            a, e = NB.adicionar_no(m, 0.0, y, 0.0), NB.adicionar_no(m, 2000.0, y, 0.0)
            f = NB.adicionar_barra(m, a, e, nome)
            m.restricoes[a] = FIXO
            p.nos.append((e, F[nome] * np.array(c, float)))
            mapa[str(f)] = (nome, caso)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m, mapa


def sap_ow_ang(cod: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, mapa = modelo_ow_ang()
    ow = {c: o for c, _, o in CASOS_OW_ANG}
    ops_ = {"overwrite_aco": [[f, it, v] for f, (_, c) in mapa.items() for it, v in ow[c]]}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        T = rodar(s2k, t / "out.json", cod, "ASD", "C1", "", "", json.dumps(ops_))
    return {k: v for k, v in T.items() if k.startswith(("STEEL DESIGN 2", "OVERWRITES"))}


def ops(nome: str) -> dict:
    cod, met, ow, pref = VARIANTES[nome]
    m, mapa = modelo()
    out: dict = {}
    if ow:
        out["overwrite_aco"] = [[f, it, v] for f, (_, c) in mapa.items() for it, v in OW_CASO[c]]
    if pref:
        out["preferencia_aco"] = pref
    out["ler_pref"] = [1, 30]
    return out


def sap(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    cod, met, _, _ = VARIANTES[nome]
    m, _ = modelo()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(ops(nome)))
        T = rodar(s2k, t / "out.json", cod, met, "C1", "", "", str(t / "o.json"))
    return {k: v for k, v in T.items() if k.startswith(("STEEL DESIGN", "OVERWRITES", "GET_PREF", "PREF_TAB",
                                                         "LOG"))}


def razoes_sap(T: dict, cod: str) -> dict:
    return {str(int(r["Frame"])): r for r in T["STEEL DESIGN 2 - PMM DETAILS - " + cod]}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(VARIANTES)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        if n.startswith(("ang", "owang")):
            res[n] = (sap_angulos if n.startswith("ang") else sap_ow_ang)("AISC 360-" + n[-2:])
        else:
            res[n] = sap(n)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
