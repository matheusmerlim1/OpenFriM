"""Bateria OpenFriM × SAP2000 (erros-33): perfis que o SAP2000 26 dimensiona pela AISC 360 e o programa deixava
"SEM verificação" — T (Tee), barra retangular maciça (Rectangular), barra redonda maciça (Circle) e dupla U costas
com costas (Double Channel). N, mm, A36 (E = 200 000), combinação C1, malha de 500 mm; valores do SAP2000 26 em
erros33_formas_sap.json (razões e capacidades por código, propriedades da GetSectProps).

Cada seção entra em balanços de 2 m (força na ponta para baixo, para cima, lateral; compressão e tração com flexão),
num balanço longo de 6 m (flambagem lateral) e num pilar birrotulado de 3 m só com compressão (torção presa no topo;
os valores do SAP2000 foram medidos com ela livre — tudo isostático, os mesmos esforços). A dupla U é criada pela
OAPI (PropFrame.SetDblChannel: o .$2k gravado pelo programa ainda não a leva) e trocada nas barras de "D…".

    python -P -m testes.bateria_sap_formas33 <saida.json> [codigo,…]    (uma instância do SAP2000 por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.edicao.secoes import _ret_props
from testes.bateria_sap_modelos import FIXO, ROTULA, _base, _combo

CODIGOS = ("AISC 360-16", "AISC 360-22")


def _props(nome: str, forma: str, rets: list, d: float, b: float, **dims) -> dict:
    """Seção de retângulos (y = eixo 2 a partir da base, z = eixo 3 centrado): propriedades elásticas e plásticas."""
    A, yc, zc, I33, I22, Z33, Z22 = _ret_props(rets)
    zmax = max(max(abs(r[2] - zc), abs(r[3] - zc)) for r in rets)
    return dict(SectionName=nome, Material="A36", Shape=forma, t3=d, t2=b, Area=A, I33=I33, I22=I22,
                S33Top=I33 / (d - yc), S33Bot=I33 / yc, S22Left=I22 / zmax, S22Right=I22 / zmax, Z33=Z33, Z22=Z22,
                Cw=0.0, **dims)


def tee(nome: str, d: float, bf: float, tf: float, tw: float) -> dict:
    """T com a mesa EM CIMA (face +2), como o SAP2000 desenha a Tee; J = Σ b·t³/3 (placas)."""
    s = _props(nome, "Tee", [(d - tf, d, -bf / 2, bf / 2), (0.0, d - tf, -tw / 2, tw / 2)], d, bf, tf=tf, tw=tw)
    s.update(TorsConst=(bf * tf ** 3 + (d - tf / 2) * tw ** 3) / 3, AS2=d * tw, AS3=5 / 6 * bf * tf)
    return s


def retangular(nome: str, d: float, b: float) -> dict:
    from nucleo.sap.props_sap import props_sap
    s = _props(nome, "Rectangular", [(0.0, d, -b / 2, b / 2)], d, b)
    s.update(props_sap(s))
    return s


def circulo(nome: str, D: float) -> dict:
    from nucleo.sap.props_sap import props_sap
    import math
    s = dict(SectionName=nome, Material="A36", Shape="Circle", t3=D, t2=D, Cw=0.0)
    p = props_sap(s)
    s.update(p, S33Top=p["I33"] * 2 / D, S33Bot=p["I33"] * 2 / D, S22Left=p["I22"] * 2 / D,
             S22Right=p["I22"] * 2 / D, Z33=D ** 3 / 6, Z22=D ** 3 / 6)
    assert math.isclose(p["Area"], math.pi * D * D / 4)
    return s


def dupla_u(nome: str, d: float, b: float, tf: float, tw: float, dis: float) -> dict:
    """2 U costas com costas (almas afastadas de dis, abas para fora); b = largura de UMA U."""
    h, g = d - 2 * tf, dis / 2
    rets = []
    for s in (-1, 1):
        z0, z1 = sorted((s * g, s * (g + b)))
        w0, w1 = sorted((s * g, s * (g + tw)))
        rets += [(0.0, tf, z0, z1), (d - tf, d, z0, z1), (tf, d - tf, w0, w1)]
    s = _props(nome, "Double Channel", rets, d, 2 * b + dis, tf=tf, tw=tw, dis=dis)
    s.update(TorsConst=2 * (2 * b * tf ** 3 + h * tw ** 3) / 3, AS2=2 * d * tw, AS3=4 * b * tf * 5 / 6)
    return s


SECOES = {"T1": lambda: tee("T1", 150.0, 150.0, 10.0, 8.0),       # compacto
          "T2": lambda: tee("T2", 200.0, 100.0, 8.0, 5.0),        # alma esbelta (d/tw = 40)
          "T3": lambda: tee("T3", 120.0, 200.0, 6.0, 8.0),        # mesa esbelta (bf/2tf = 16,7)
          "R1": lambda: retangular("R1", 100.0, 16.0),           # barra chata em pé (flambagem lateral)
          "R2": lambda: retangular("R2", 50.0, 50.0),
          "C1": lambda: circulo("C1", 50.0),
          "D1": lambda: tee("D1", 200.0, 160.0, 10.0, 6.0)}      # lugar da dupla U (trocada pela OAPI)
DUPLA = ("DblChannel", "D1", "A36", 200.0, 160.0, 10.0, 6.0, 10.0)   # t3, t2 (total), tf, tw, dis
# força de referência na ponta (N) de cada seção (razões entre 0,2 e 1,5)
F = {"T1": 2500.0, "T2": 2500.0, "T3": 1500.0, "R1": 1000.0, "R2": 1500.0, "C1": 600.0, "D1": 8000.0}


def _balanco(m, p, sec, x, y, L, carga):
    a, b = NB.adicionar_no(m, x, y, 0), NB.adicionar_no(m, x + L, y, 0)
    f = NB.adicionar_barra(m, a, b, sec)
    m.restricoes[a] = FIXO
    p.nos.append((b, np.array(carga, float)))
    return f


def modelo():
    m = _base(0.0)
    p = Padrao("P", 0.0)
    for k, (nome, fn) in enumerate(SECOES.items()):
        m.secoes[nome] = fn()
        f, x = F[nome], k * 10000.0
        for j, carga in enumerate(([0, 0, -f, 0, 0, 0], [0, 0, f, 0, 0, 0], [0, f / 3, 0, 0, 0, 0],
                                   [-15 * f, f / 10, -f / 2, 0, 0, 0], [15 * f, 0, f / 2, 0, 0, 0])):
            _balanco(m, p, nome, x, j * 1000.0, 2000.0, carga)
        _balanco(m, p, nome, x, 5000.0, 6000.0, [0, 0, -f / 4, 0, 0, 0])
        _balanco(m, p, nome, x, 6000.0, 6000.0, [0, 0, f / 4, 0, 0, 0])
        a, b = NB.adicionar_no(m, x, 7000.0, 0), NB.adicionar_no(m, x, 7000.0, 3000.0)
        NB.adicionar_barra(m, a, b, nome)
        m.restricoes[a] = ROTULA
        m.restricoes[b] = (True, True, False, True, False, True)    # torção presa (o SAP2000 resolve sem)
        p.nos.append((b, np.array([0, 0, -12 * f, 0, 0, 0])))
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def barras_dupla(m) -> list:
    return [m.nome_barra(f) if hasattr(m, "nome_barra") else str(f) for f, b in sorted(m.barras.items())
            if b["secao"] == "D1"]


def _rodar(codigo: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    m = modelo()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        arq = escrever_s2k(m, t / "f.$2k", limpo=True)
        ops = {"secoes_oapi": [list(DUPLA)], "secao_barra": {f: "D1" for f in barras_dupla(m)},
               "props_secao": list(SECOES)}
        Tb = rodar(arq, t / "out.json", codigo, "ASD", "C1", "", "", json.dumps(ops))
    return {k: v for k, v in Tb.items() if k.startswith("STEEL DESIGN") or k in ("PROPS_SECAO", "SECAO_TAB", "LOG")}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    cods = sys.argv[2].split(",") if len(sys.argv) > 2 else list(CODIGOS)
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for c in cods:
        res[c] = _rodar(c)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf-8")
        print(c, "ok", flush=True)


CAMPOS = ("Shape", "t3", "t2", "tf", "tw", "dis", "SngChnWid", "Area", "TorsConst", "I33", "I22", "AS2", "AS3",
          "S33Top", "S33Bot", "S22Left", "S22Right", "Z33", "Z22", "Cw", "CGOffset2")


def modelo_sap(tab: list):
    """modelo() com as seções como o SAP2000 26 as calculou (SECAO_TAB: dupla U de verdade, J e Cw dele)."""
    m = modelo()
    for r in tab:
        m.secoes[r["SectionName"]] = dict({k: r[k] for k in CAMPOS if k in r}, SectionName=r["SectionName"],
                                          Material="A36")
    return m


def razoes(codigo: str, pasta, sap: dict) -> dict:
    """{barra: razão} do programa (C1, 1ª ordem, ASD) no modelo com as seções do SAP2000."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(modelo_sap(sap["SECAO_TAB"]), pasta / "m.$2k"), pasta / "t")
    res = pj.verificar_aisc("1a", motor="interno", norma=codigo, metodo="ASD", combos=["C1"])
    return {pj.sap.nome_barra(f): r for f, r in res.items() if r.get("razao") is not None}


def razoes_sap(sap: dict, codigo: str) -> dict:
    return {str(int(r["Frame"])): r for r in sap["STEEL DESIGN 2 - PMM DETAILS - " + codigo]}
