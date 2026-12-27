"""Bateria OpenFriM × SAP2000 (erros-27): modelos pequenos e genéricos (N, mm); valores em erros27_sap.json.

- pd_link_nulo / pd_link_comp: os modelos de link do erros-26 (bateria_sap_erros26.link_var k6_a30 e
  link_comprimento) no caso P-Delta do SAP2000 (caso não linear criado pela OAPI, runner pdelta) — a 2ª ordem do
  programa com o P-Δ dos links (nucleo/links_pdelta).
- chao(k): pilar em balanço W200X35.9 de 3 m apoiado num link de comprimento nulo até um nó preso (apoio elástico,
  nucleo/links_mola.chao → mod.molas) com carga vertical grande e lateral: flambagem e P-Delta.
- link_comprimento com dj ≠ 0 (DJ2/DJ3 do link pela OAPI): 1ª ordem, flambagem e P-Delta.

    python -P -m testes.bateria_sap_erros27 <saida.json> [nome,…]    (roda no SAP2000, uma instância por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao.links_cargas import adicionar_link, definir_prop_link
from testes.bateria_sap_modelos import _base, _combo, _sec

K_CHAO = [3.0e5, 4.0e3, 6.0e3, 2.0e9, 1.5e10, 2.5e10]   # U1 (= +Z) U2 (= +X) U3 (= +Y) R1 R2 R3, eixos do link
K_CHAO_U1_FIXO = [True] + K_CHAO[1:]
DJ = (120.0, 80.0)                                       # DJ2, DJ3 (mm) dos dois links do link_comprimento


def chao(k=K_CHAO, com_link: bool = True):
    """Pilar em balanço (base no nó 1, livre, link até o nó 3 preso no mesmo lugar); topo: −250 kN em Z, 5 kN em X,
    3 kN em Y e 2 kN·m em torno de Z."""
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import FIXO
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    b, t = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 0, 0, 3000)
    g = NB.adicionar_no(m, 0, 0, 0, tol=-1.0)                # coincidente com a base
    NB.adicionar_barra(m, b, t, "P")
    if com_link:
        m.restricoes[g] = FIXO          # no SAP2000 (com_link=False) o apoio do nó solto vem pela OAPI (oapi_chao)
    p = Padrao("P", 0.0)
    p.nos.append((t, np.array([5000.0, 3000.0, -250000.0, 0, 0, 2.0e6])))
    if com_link:
        adicionar_link(m, b, g, definir_prop_link(m, "CHAO", list(k)), 0.0)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def oapi_chao(k=K_CHAO) -> dict:
    m = chao(k)
    lk = m.links[max(m.links)]
    return {"links": [{"nome": "L1", "i": m.nome_junta(lk["i"]), "j": m.nome_junta(lk["j"]), "k": list(k),
                       "ang": 0.0}], "restr": {m.nome_junta(lk["j"]): [True] * 6}}


def _dj(k) -> list[float]:
    """DJ só nas molas de cortante: o SAP2000 26 guarda o DJ que a OAPI põe num U2/U3 FIXO e o usa na análise, mas
    não o grava no .$2k (a linha Fixed=Yes não tem DJ) — o arquivo não o representa (erros-27)."""
    return [DJ[0] if k[1] is not True else 0.0, DJ[1] if k[2] is not True else 0.0]


def link_comprimento_dj(com_link: bool = True, u1_rigido: float | None = None):
    """bateria_sap_erros26.link_comprimento com DJ2/DJ3 = DJ nas molas de cortante dos dois links."""
    from testes.bateria_sap_erros26 import link_comprimento
    m = link_comprimento(com_link, u1_rigido)
    for pr in m.props_link.values():
        pr["dj"] = tuple(_dj(pr["gdl"]))
    return m


def oapi_link_comprimento_dj(u1_rigido: float | None = None) -> dict:
    from testes.bateria_sap_erros26 import oapi_link_comprimento
    ops = oapi_link_comprimento(u1_rigido)
    for lk in ops["links"]:
        lk["dj"] = _dj(lk["k"])
    return ops


CARGAS_BARRA_CS = [(5, "dist", "X", 0.0, 1.0, 5.0, 5.0, "CSA"),        # viga em X: 5 N/mm na direção X do CSA
                   (6, "dist", "Y Proj", 0.2, 0.8, 3.0, 6.0, "CSB"),   # viga em Y: trapezoidal, projetada no Y do CSB
                   (2, "ponto", "Z", 0.4, 0.0, 8000.0, 0.0, "CSA"),    # pilar: 8 kN no Z do CSA a 0,4 L
                   (7, "ponto", "X", 0.5, 0.0, -4000.0, 0.0, "CSB")]


def s2k_carga_barra_sistema(pasta) -> str:
    """.$2k de bateria_sap_erros26.carga_sistema(False) + COORDINATE SYSTEMS e as CARGAS_BARRA_CS em CoordSys=<nome>
    (linhas a mais nas tabelas FRAME LOADS, para a leitura girá-las)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sistemas_coord import linhas_s2k
    from testes.bateria_sap_erros26 import SISTEMAS, carga_sistema
    m = carga_sistema(False)
    p = Path(escrever_s2k(m, Path(pasta) / "carga_barra_cs.$2k", limpo=True))
    txt = p.read_text(encoding="utf-8")
    novas = {"FRAME LOADS - DISTRIBUTED": [], "FRAME LOADS - POINT": []}
    for f, tipo, d, d1, d2, v1, v2, cs in CARGAS_BARRA_CS:
        dq = f'"{d}"' if " " in d else d
        base = f"   Frame={m.nome_barra(f)}   LoadPat=P   CoordSys={cs}   Type=Force   Dir={dq}   DistType=RelDist"
        if tipo == "dist":
            novas["FRAME LOADS - DISTRIBUTED"].append(f"{base}   RelDistA={d1}   RelDistB={d2}   FOverLA={v1}   "
                                                      f"FOverLB={v2}")
        else:
            novas["FRAME LOADS - POINT"].append(f"{base}   RelDist={d1}   Force={v1}")
    fim = ['TABLE:  "COORDINATE SYSTEMS"'] + ["   " + "   ".join(f"{k}={v}" for k, v in d.items())
                                             for d in linhas_s2k(SISTEMAS)] + [""]
    for nome, linhas in novas.items():
        cab = f'TABLE:  "{nome}"\n'
        if cab in txt:
            txt = txt.replace(cab, cab + "\n".join(linhas) + "\n", 1)
        else:
            fim += [cab.rstrip("\n")] + linhas + [""]
    i = txt.rindex("END TABLE DATA")
    p.write_text(txt[:i] + "\n".join(fim) + "\n" + txt[i:], encoding="utf-8")
    return str(p)


def oapi_carga_barra_sistema() -> dict:
    from testes.bateria_sap_erros26 import SISTEMAS, carga_sistema
    m = carga_sistema(False)
    return {"sistemas": SISTEMAS, "carga_barra": [[m.nome_barra(f), "P", t, d, d1, d2, v1, v2, cs]
                                                  for f, t, d, d1, d2, v1, v2, cs in CARGAS_BARRA_CS]}


def _rodar(m_sem, ops: dict, flamb: str, pdelta: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m_sem, t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(ops))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", flamb, pdelta, str(t / "o.json"))
    c = T["COMBO"]
    r = converter({"JOINT REACTIONS": T["REACOES"], "JOINT DISPLACEMENTS": T["DESLOC"],
                   "ELEMENT FORCES - FRAMES": T["FORCAS"]}, [c])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    if flamb:
        out["lambda_sap"] = [float(x["ScaleFactor"]) for x in T["FLAMB"]][:4]
    out["log"] = T.get("LOG")
    for k in ("FRAME LOADS - DISTRIBUTED", "FRAME LOADS - POINT", "MATRIZ_CS"):
        if T.get(k):
            out[k] = T[k]
    if T.get("LINK_TAB"):
        out["tabelas_link"] = T["LINK_TAB"]
    return out


def sap(nome: str) -> dict:
    from testes import bateria_sap_erros26 as B26
    if nome == "pd_link_nulo":
        k, ang = B26.VARIANTES["k6_a30"]
        return _rodar(B26.link_var(k, ang, False), B26.oapi_link_var(k, ang), "", "1")
    if nome == "pd_link_comp":
        return _rodar(B26.link_comprimento(False), B26.oapi_link_comprimento(), "", "1")
    if nome in ("chao", "chao_u1_fixo"):
        k = K_CHAO if nome == "chao" else K_CHAO_U1_FIXO
        return {"pdelta": _rodar(chao(k, False), oapi_chao(k), "1", "1"),
                "primeira": _rodar(chao(k, False), oapi_chao(k), "", "")}
    if nome == "dj":
        return {"pdelta": _rodar(link_comprimento_dj(False), oapi_link_comprimento_dj(), "1", "1"),
                "primeira": _rodar(link_comprimento_dj(False), oapi_link_comprimento_dj(), "", "")}
    if nome == "pd_link_comp_u1_2e8":                       # U1 fixo do 2º link como mola rígida
        return _rodar(B26.link_comprimento(False), B26.oapi_link_comprimento(2.0e8), "", "1")
    if nome == "chao_u1_2e8":
        k = [2.0e8] + K_CHAO[1:]
        return {"pdelta": _rodar(chao(k, False), oapi_chao(k), "1", "1")}
    if nome == "carga_barra_cs":
        from testes.bateria_sap_erros26 import carga_sistema
        return _rodar(carga_sistema(False), oapi_carga_barra_sistema(), "", "")
    if nome == "dj_u1_2e8":
        return {"pdelta": _rodar(link_comprimento_dj(False), oapi_link_comprimento_dj(2.0e8), "1", "1")}
    raise KeyError(nome)


NOMES = ["pd_link_nulo", "pd_link_comp", "pd_link_comp_u1_2e8", "chao", "chao_u1_fixo", "chao_u1_2e8", "dj",
         "dj_u1_2e8", "carga_barra_cs"]

if __name__ == "__main__":
    saida = Path(sys.argv[1])
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for nome in (sys.argv[2].split(",") if len(sys.argv) > 2 else NOMES):
        res[nome] = sap(nome)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
