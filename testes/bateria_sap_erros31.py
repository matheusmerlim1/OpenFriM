"""Bateria OpenFriM × SAP2000 (erros-31): constraints Body/Diaphragm de terceiros (m.constraints, nucleo/sap/
constraints_sap) criados no SAP2000 pela OAPI (testes/sap_oapi_extra "restricoes") no prédio de 2 andares abaixo;
o .$2k vai ao SAP2000 sem eles. Valores em erros31_sap.json: 1ª ordem, caso P-Delta e flambagem de cada variante.

    python -P -m testes.bateria_sap_erros31 <saida.json> [variante,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import CargaPonto, Padrao
from testes.bateria_sap_modelos import FIXO, _base, _combo, _dist, _sec

PLANTA = [(0.0, 0.0), (4000.0, 0.0), (4000.0, 3000.0), (0.0, 3000.0)]
H = 3000.0
T, F = True, False
# variante → (degrau no andar 1 (mm), [(nome, tipo, gdl | eixo, andar(es) ou nós "parede")])
VARIANTES = {
    "diaf": (0.0, [("D1", "diafragma", "Auto", (1,)), ("D2", "diafragma", "Auto", (2,))]),
    "diaf_degrau_auto": (300.0, [("D1", "diafragma", "Auto", (1,))]),
    "diaf_degrau_z": (300.0, [("D1", "diafragma", "Z", (1,))]),
    "diaf_parede_y": (0.0, [("DP", "diafragma", "Y", "parede")]),
    "corpo": (0.0, [("D1", "diafragma", "Auto", (1,)), ("B2", "corpo", [T] * 6, (2,))]),
    "corpo_parcial": (0.0, [("B1", "corpo", [T, T, F, F, F, T], (1,)), ("B2", "corpo", [T, F, T, T, F, F], (2,))]),
    "corpo_trans": (0.0, [("B1", "corpo", [T, T, T, F, F, F], (1,)), ("B2", "corpo", [F, T, F, F, T, T], (2,))]),
}


def predio(degrau: float = 0.0):
    """Prédio de 2 andares 4 × 3 m, 3 m por andar: pilares W200X35.9 (dois girados), vigas W200X22.5 no contorno de
    cada andar, bases engastadas; q = 6 N/mm nas vigas, 20 kN em X e 12 kN·m em Z no canto 0 do andar 1, 10 kN em Y
    no canto 2 do andar 2 e −150 kN em cada pilar do andar 2 (P-Δ). degrau: o canto 2 do andar 1 sobe (mm)."""
    from nucleo.edicao import nos_barras as NB
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X22.5")
    andares = {0: [], 1: [], 2: []}
    for k, (x, y) in enumerate(PLANTA):
        for a in range(3):
            z = a * H + (degrau if a == 1 and k == 2 else 0.0)
            andares[a].append(NB.adicionar_no(m, x, y, z))
        m.restricoes[andares[0][k]] = FIXO
        for a in (1, 2):
            f = NB.adicionar_barra(m, andares[a - 1][k], andares[a][k], "P")
            m.barras[f]["ang"] = 90.0 * (k % 2)
    p = Padrao("P", 0.0)
    for a in (1, 2):
        for k in range(4):
            i, j = andares[a][k], andares[a][(k + 1) % 4]
            f = NB.adicionar_barra(m, i, j, "V")
            p.barras.append(_dist(f, 6.0, L=float(np.linalg.norm(m.juntas[j] - m.juntas[i]))))
    p.nos.append((andares[1][0], np.array([20000.0, 0, 0, 0, 0, 12e6])))
    p.nos.append((andares[2][2], np.array([0, 10000.0, 0, 0, 0, 0])))
    for k in range(4):
        p.nos.append((andares[2][k], np.array([0, 0, -150000.0, 0, 0, 0])))
    p.pontos.append(CargaPonto(f, np.array([0.0, 0.0, -1.0]), 1000.0, 5000.0))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m, andares


def _nos(andares, onde) -> list[int]:
    if onde == "parede":                     # pórtico do plano Y = 0, andares 1 e 2
        return [andares[a][k] for a in (1, 2) for k in (0, 1)]
    return [j for a in onde for j in andares[a]]


def modelo(nome: str, com: bool = True):
    """O prédio da variante; com=True: com m.constraints (o lado do programa); False: sem (vai ao SAP2000)."""
    degrau, cons = VARIANTES[nome]
    m, andares = predio(degrau)
    if com:
        for nm, tipo, x, onde in cons:
            c = {"tipo": tipo, "nos": _nos(andares, onde)}
            c.update({"gdl": list(x)} if tipo == "corpo" else {"eixo": x, "multinivel": False})
            m.constraints[nm] = c
    return m


def oapi(nome: str) -> dict:
    degrau, cons = VARIANTES[nome]
    m, andares = predio(degrau)
    out = []
    for nm, tipo, x, onde in cons:
        c = {"nome": nm, "tipo": "Body" if tipo == "corpo" else "Diaphragm",
             "nos": [m.nome_junta(j) for j in _nos(andares, onde)]}
        c.update({"gdl": list(x)} if tipo == "corpo" else {"eixo": x})
        out.append(c)
    return {"restricoes": out}


def _rodar(nome: str, flamb: str, pdelta: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(modelo(nome, False), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi(nome)))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", flamb, pdelta, str(t / "o.json"))
    r = converter({"JOINT REACTIONS": T["REACOES"], "JOINT DISPLACEMENTS": T["DESLOC"],
                   "ELEMENT FORCES - FRAMES": T["FORCAS"]}, [T["COMBO"]])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    if flamb:
        out["lambda_sap"] = [float(x["ScaleFactor"]) for x in T["FLAMB"]][:4]
    out["log"] = T.get("LOG")
    out["tabelas"] = T.get("RESTR_TAB")
    return out


def membros_b(eixo: int = 0, p_viga: float = 0.0):
    """Erros-31 (2): cinco barras W200X35.9 independentes para medir a separação Mnt/Mlt do SAP2000 com B1/B2
    sobrescritos: 1 balanço com 10 kN lateral no topo; 2 balanço com 10 kN·m no topo; 3 viga biapoiada 4 m (em y = 2 m)
    com 5 N/mm (p_viga N de compressão na ponta j); 4 pilar com o topo travado em X/Y e 3 N/mm lateral; 5 balanço com
    3 N/mm lateral. Pilares com −50 kN. eixo 0: cargas laterais em X (eixo maior); 1: em Y (eixo menor)."""
    from nucleo.edicao import nos_barras as NB
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    p = Padrao("P", 0.0)
    fs = []
    dirv = [1.0, 0.0, 0.0] if eixo == 0 else [0.0, 1.0, 0.0]
    for k in range(5):
        x = 3000.0 * k
        if k == 2:
            a, b = NB.adicionar_no(m, x, 2000.0, 0), NB.adicionar_no(m, x + 4000.0, 2000.0, 0)   # fora dos pilares
            m.restricoes[a], m.restricoes[b] = (T, T, T, T, F, F), (F, T, T, F, F, F)
            f = NB.adicionar_barra(m, a, b, "P")
            p.barras.append(_dist(f, 5.0, L=4000.0))
            if p_viga:
                p.nos.append((b, np.array([-p_viga, 0, 0, 0, 0, 0])))
        else:
            a, b = NB.adicionar_no(m, x, 0, 0), NB.adicionar_no(m, x, 0, 3000.0)
            m.restricoes[a] = FIXO
            if k == 3:
                m.restricoes[b] = (T, T, F, F, F, F)
            f = NB.adicionar_barra(m, a, b, "P")
            F_ = [0.0, 0, -50000.0, 0, 0, 0]
            if k == 0:
                F_[eixo] = 10000.0
            if k == 1:
                F_[4 - eixo] = 10e6 * (1 if eixo == 0 else -1)
            p.nos.append((b, np.array(F_)))
            if k in (3, 4):
                p.barras.append(_dist(f, 3.0, L=3000.0, dirv=dirv))
        fs.append(f)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m, fs


TIPOS_B = ("Wind", "Live", "Dead", "Super Dead", "Other")
TIPOS_B2 = ("Reduce Live", "Roof Live", "Live", "Snow", "Quake")
TIPOS_B3 = ("Temperature", "Wave", "Notional", "Pattern Live", "Braking")


def membros_tipos(tipos=TIPOS_B, **kw):
    """membros_b com a carga de cada barra num padrão próprio de DesignType tipos[k] (C1 = soma de todos)."""
    m, fs = membros_b(**kw)
    p = m.padroes.pop("P")
    for k, f in enumerate(fs):
        q = Padrao(f"T{k}", 0.0)
        q.tipo = tipos[k]
        ns = {m.barras[f]["i"], m.barras[f]["j"]}
        q.nos = [x for x in p.nos if x[0] in ns]
        q.barras = [c for c in p.barras if c.barra == f]
        m.padroes[q.nome] = q
    _combo(m, [(f"T{k}", 1.0) for k in range(len(fs))])
    return m, fs


# variante → (sobrescritas [(item, valor)] em todas as barras, tipos ou None, kwargs de membros_b)
# itens da OAPI: 29 B1Major, 30 B1Minor, 31 B2Major, 32 B2Minor
VARIANTES_B = {
    "b_sem": ([], None, {}), "b_b1": ([(29, 1.3)], None, {}), "b_b2": ([(31, 1.4)], None, {}),
    "b_tipos": ([(29, 1.3), (31, 1.4)], TIPOS_B, {}),
    "b_tipos2": ([(29, 1.3), (31, 1.4)], TIPOS_B2, {"p_viga": 50000.0}),
    "b_tipos3": ([(29, 1.3), (31, 1.4)], TIPOS_B3, {}),
    "b_menor": ([(30, 1.3), (32, 1.4)], TIPOS_B, {"eixo": 1}),
    "b_b2m": ([(32, 1.4)], None, {}),
    "b_b2dif": ([(31, 1.2), (32, 1.5)], None, {}),
    "b_tracao": ([(29, 1.3)], TIPOS_B2, {"p_viga": -50000.0}),
    "b_rl": ([], TIPOS_B2, {}),
}


def modelo_b(nome: str):
    ow, tipos, kw = VARIANTES_B[nome]
    return membros_tipos(tipos, **kw) if tipos else membros_b(**kw)


def sap_b(nome: str) -> dict:
    """A variante de VARIANTES_B no SAP2000 26 (AISC 360-16 ASD), sobrescritas pela OAPI em todas as barras."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m, fs = modelo_b(nome)
    ops = {"overwrite_aco": [[m.nome_barra(f), it, v] for f in fs for it, v in VARIANTES_B[nome][0]]}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(ops))
        T = rodar(s2k, t / "out.json", "AISC 360-16", "ASD", "C1", "", "", str(t / "o.json"))
    return {k: v for k, v in T.items() if k.startswith(("STEEL DESIGN 2", "FORCAS"))}


if __name__ == "__main__":
    if sys.argv[2].startswith("b_"):
        saida = Path(sys.argv[1])
        res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
        for n in sys.argv[2].split(","):
            res[n] = sap_b(n)
            saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
            print(n, "ok", flush=True)
        sys.exit(0)

    saida = Path(sys.argv[1])
    nomes = sys.argv[2].split(",") if len(sys.argv) > 2 else list(VARIANTES)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for n in nomes:
        base = n.removesuffix("+pd")
        res[n] = _rodar(base, "1", "1") if n.endswith("+pd") else _rodar(base, "", "")
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(n, "ok", flush=True)
