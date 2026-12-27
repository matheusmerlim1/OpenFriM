"""Bateria OpenFriM × SAP2000 (erros-26): modelos pequenos e genéricos (N, mm); valores em erros26_sap.json.

- link_var(k, ang): um conjunto pilar + viga ligados por um link de comprimento nulo (testes/bateria_sap_erros25.
  _pilar_viga) com as rigidezes k (U1 U2 U3 R1 R2 R3; True = fixo, None = livre) e ângulo ang; no SAP2000 o link é
  criado pela OAPI (oapi_link_var). VARIANTES isolam o P-Δ do link na flambagem (nucleo/links_pdelta).
- mola_recalque_local(): o apoio_local() do erros-25 com molas de nó nos eixos locais (e uma GLOBAL num nó com
  eixos) e recalques Local/GLOBAL em nós com eixos; no SAP2000 tudo isso é criado pela OAPI (oapi_mola_recalque).

    python -P -m testes.bateria_sap_erros26 <saida.json> [variante,…]    (roda no SAP2000, uma instância por vez)"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from nucleo.conversor_sap import Padrao
from nucleo.edicao.links_cargas import adicionar_link, definir_prop_link
from testes.bateria_sap_erros25 import K_LINK, _pilar_viga
from testes.bateria_sap_modelos import _base, _combo, _dist, _sec

K1, K2, K3 = K_LINK[:3]
VARIANTES = {
    "k6_a30": (K_LINK, 30.0), "k6_a0": (K_LINK, 0.0),
    "trans_a30": ([K1, K2, K3, True, True, True], 30.0),
    "rot_a30": ([True, True, True] + K_LINK[3:], 30.0),
    "u12": ([K1, K2, True, True, True, True], 0.0), "u13": ([K1, True, K3, True, True, True], 0.0),
    "t_k1e3": ([2e3, K2, K3, True, True, True], 0.0), "t_k1e6": ([2e6, K2, K3, True, True, True], 0.0),
    "t_k1e8": ([2e8, K2, K3, True, True, True], 0.0),
    "t_fixo": ([True, K2, K3, True, True, True], 0.0),
    "u1fixo_a30": ([True, K2, K3] + K_LINK[3:], 30.0), "u3so": ([True, True, K3, True, True, True], 0.0),
    "u1so": ([K1, True, True, True, True, True], 0.0), "u2so": ([True, K2, True, True, True, True], 0.0),
}


def link_var(k, ang: float, com_link: bool = True):
    """Pilar W200X35.9 + viga W200X26.6 (10 N/mm; 6 kN em X, 4 kN em Y e 3 kN·m em Z no nó da viga junto ao link)."""
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    p = Padrao("P", 0.0)
    t, v = _pilar_viga(m, 0.0)
    p.barras.append(_dist(len(m.barras), 10.0, L=4000.0))
    p.nos.append((v, np.array([6000.0, 4000.0, 0, 0, 0, 3.0e6])))
    if com_link:
        adicionar_link(m, t, v, definir_prop_link(m, "MOLA", list(k)), ang)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def oapi_link_var(k, ang: float) -> dict:
    m = link_var(k, ang)
    lk = m.links[max(m.links)]
    return {"links": [{"nome": "L1", "i": m.nome_junta(lk["i"]), "j": m.nome_junta(lk["j"]), "k": list(k),
                       "ang": ang}]}


EIXOS_26 = {8: (0.0, 0.0, 60.0)}                             # além dos do erros-25 (nós 1, 3, 4)
MOLAS_26 = {4: ([2.0e3, 5.0e2, 1.0e3, 0.0, 0.0, 0.0], True),     # topo sem apoio, eixos (45°, 0, 0): Local
            1: ([0.0, 3.0e3, 0.0, 0.0, 0.0, 0.0], True),         # base 1: U2 local livre → mola Local
            8: ([1.5e3, 0.0, 0.0, 0.0, 0.0, 0.0], False)}        # topo com eixos (0, 0, 60°): mola GLOBAL
RECALQUES_26 = [(1, [0.0, 2.0, -5.0, 0.0, 0.0, 0.0], "Local"),   # U2 pela mola, U3 no apoio local
                (3, [0.0, 0.0, -4.0, 0.0, 0.0, 0.0], "GLOBAL")]  # Z global no apoio inclinado (só o que é preso)


def mola_recalque_local(com_local: bool = True):
    """apoio_local() do erros-25 (sem as cargas locais) + MOLAS_26 e RECALQUES_26 no padrão P."""
    from nucleo import apoio_local as AL
    from testes.bateria_sap_erros25 import EIXOS, apoio_local
    m = apoio_local(com_local)
    if not com_local:
        return m
    m.eixos_no.update(EIXOS_26)
    m.molas_no = {j: list(k) for j, (k, _) in MOLAS_26.items()}
    m.molas_no_local = {j for j, (_, loc) in MOLAS_26.items() if loc}
    for j, U, cs in RECALQUES_26:
        m.padroes["P"].recalques.append((j, AL.recalque_local(m, j, U, cs, {1} if j == 1 else ())[0]))
    assert set(EIXOS) | set(EIXOS_26) == set(m.eixos_no)
    return m


def oapi_mola_recalque() -> dict:
    from testes.bateria_sap_erros25 import oapi_apoio_local
    ops = oapi_apoio_local()
    ops["eixos_no"].update({str(j): list(v) for j, v in EIXOS_26.items()})
    ops["carga_no"] = []
    ops["matriz_no"] = []
    ops["mola_no"] = {str(j): [k, loc] for j, (k, loc) in MOLAS_26.items()}
    ops["recalque"] = [[str(j), "P", U, cs] for j, U, cs in RECALQUES_26]
    return ops


def sap_mola_recalque() -> dict:
    """SAP2000: reações, deslocamentos e pontas (formato de testes/usuarios/sap_comparar) e λ."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(mola_recalque_local(False), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi_mola_recalque()))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", "1", "", str(t / "o.json"))
    r = converter({"JOINT REACTIONS": T["REACOES"], "JOINT DISPLACEMENTS": T["DESLOC"],
                   "ELEMENT FORCES - FRAMES": T["FORCAS"]}, ["C1"])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    out["lambda_sap"] = [float(x["ScaleFactor"]) for x in T["FLAMB"]][:4]
    return out


SISTEMAS = {"CSA": [0.0, 0.0, 0.0, 30.0, 15.0, 10.0], "CSB": [1000.0, 2000.0, 0.0, -40.0, 0.0, 0.0]}
CARGAS_CS = [(2, "CSA", [5000.0, -3000.0, -20000.0, 1.0e6, 0.0, 2.0e6]), (6, "CSB", [8000.0, 0.0, 0.0, 0.0, 0.0, 0.0])]


def carga_sistema(com_cs: bool = True):
    """Os 4 pilares e vigas do apoio_local() do erros-25 sem eixos de nó (bases engastadas e as de RESTR_LOCAL nos
    globais) e cargas nodais em sistemas de coordenadas nomeados (SISTEMAS, CARGAS_CS) — com_cs=False: sem elas."""
    from testes.bateria_sap_erros25 import apoio_local
    m = apoio_local(False)
    if com_cs:
        from nucleo.sistemas_coord import matriz
        for j, cs, F in CARGAS_CS:
            M = matriz(*SISTEMAS[cs][3:])
            m.padroes["P"].nos.append((j, np.concatenate([M @ np.array(F[:3]), M @ np.array(F[3:])])))
    return m


def s2k_carga_sistema(pasta) -> str:
    """.$2k de carga_sistema(False) + a tabela COORDINATE SYSTEMS e as CARGAS_CS em CoordSys=<nome> (para a leitura)."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sistemas_coord import linhas_s2k
    m = carga_sistema(False)
    p = Path(escrever_s2k(m, Path(pasta) / "carga_cs.$2k", limpo=True))
    linhas = ['TABLE:  "COORDINATE SYSTEMS"'] + ["   " + "   ".join(f"{k}={v}" for k, v in d.items())
                                                for d in linhas_s2k(SISTEMAS)]
    linhas += ["", 'TABLE:  "JOINT LOADS - FORCE"'] + [
        f"   Joint={m.nome_junta(j)}   LoadPat=P   CoordSys={cs}   " + "   ".join(
            f"{k}={v}" for k, v in zip(("F1", "F2", "F3", "M1", "M2", "M3"), F)) for j, cs, F in CARGAS_CS]
    txt = p.read_text(encoding="utf-8")
    i = txt.rindex("END TABLE DATA")
    p.write_text(txt[:i] + "\n".join(linhas) + "\n\n" + txt[i:], encoding="utf-8")
    return str(p)


def sap_carga_sistema() -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    m = carga_sistema(False)
    ops = {"sistemas": SISTEMAS, "carga_no": [[m.nome_junta(j), "P", F, cs] for j, cs, F in CARGAS_CS]}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(m, t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(ops))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", "", "", str(t / "o.json"))
    r = converter({"JOINT REACTIONS": T["REACOES"], "JOINT DISPLACEMENTS": T["DESLOC"],
                   "ELEMENT FORCES - FRAMES": T["FORCAS"]}, ["C1"])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    out.update(matriz_cs=T.get("MATRIZ_CS"), tabela_cs=T.get("COORD_SYS"), cargas=T.get("JOINT_LOADS"))
    return out


K_COMP = [3.0e4, 4.0e3, 6.0e3, 3.0e9, 1.2e9, 2.0e9]      # link com comprimento: U1 U2 U3 R1 R2 R3 (eixos do link)
K_COMP_FIXOS = [True, 4.0e3, True, True, 1.2e9, None]


def link_comprimento(com_link: bool = True, u1_rigido: float | None = None):
    """Dois conjuntos pilar W200X35.9 (3 m, base engastada) + viga W200X26.6 (4 m até um apoio de 2º gênero com R1
    preso) ligados por um link COM comprimento: no 1º horizontal (300 mm em X, ângulo 30°, as 6 rigidezes K_COMP),
    no 2º inclinado (200 mm em X e 150 mm em Z; K_COMP_FIXOS: U1, U3, R1 fixos, R3 livre). Cargas: 10 N/mm na viga,
    6 kN em X e 4 kN em Y e 3 kN·m em Z no nó da viga junto ao link. u1_rigido: U1 do 2º link como mola dessa
    rigidez (N/mm) em vez de fixo — o limite do fixo (decisão física, nucleo/links_pdelta)."""
    from nucleo.edicao import nos_barras as NB
    from testes.bateria_sap_modelos import FIXO
    m = _base(0.0)
    _sec(m, "P", "W200X35.9")
    _sec(m, "V", "W200X26.6")
    p = Padrao("P", 0.0)
    k2 = [u1_rigido] + K_COMP_FIXOS[1:] if u1_rigido else K_COMP_FIXOS
    for x0, k, (dx, dz), ang in ((0.0, K_COMP, (300.0, 0.0), 30.0), (10000.0, k2, (200.0, 150.0), 0.0)):
        a, t = NB.adicionar_no(m, x0, 0, 0), NB.adicionar_no(m, x0, 0, 3000)
        v, e = NB.adicionar_no(m, x0 + dx, 0, 3000 + dz), NB.adicionar_no(m, x0 + dx + 4000, 0, 3000 + dz)
        NB.adicionar_barra(m, a, t, "P")
        vb = NB.adicionar_barra(m, v, e, "V")
        m.restricoes[a] = FIXO
        m.restricoes[e] = (True, True, True, True, False, False)
        p.barras.append(_dist(vb, 10.0, L=4000.0))
        p.nos.append((v, np.array([6000.0, 4000.0, 0, 0, 0, 3.0e6])))
        if com_link:
            adicionar_link(m, t, v, definir_prop_link(m, f"LK{int(x0)}", list(k)), ang)
    m.padroes["P"] = p
    _combo(m, [("P", 1.0)])
    return m


def oapi_link_comprimento(u1_rigido=None) -> dict:
    m = link_comprimento(True, u1_rigido)
    return {"links": [{"nome": f"L{k}", "i": m.nome_junta(lk["i"]), "j": m.nome_junta(lk["j"]),
                       "k": list(m.props_link[lk["prop"]]["gdl"]), "ang": lk.get("ang", 0.0)}
                      for k, lk in sorted(m.links.items())]}


def sap_link_comprimento(u1_rigido=None) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    from testes.usuarios.sap_comparar import converter
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(link_comprimento(False), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi_link_comprimento(u1_rigido)))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", "1", "", str(t / "o.json"))
    r = converter({"JOINT REACTIONS": T["REACOES"], "JOINT DISPLACEMENTS": T["DESLOC"],
                   "ELEMENT FORCES - FRAMES": T["FORCAS"]}, ["C1"])
    out = {k: {n.split("|")[-1]: v for n, v in r[k].items()} for k in ("reacoes", "desloc", "pontas")}
    out.update(lambda_sap=[float(x["ScaleFactor"]) for x in T["FLAMB"]][:4], tabelas_link=T.get("LINK_TAB"))
    return out


def _sap(nome: str) -> dict:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.sap_rodar_norma import rodar
    k, ang = VARIANTES[nome]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        s2k = escrever_s2k(link_var(k, ang, False), t / "s.$2k", limpo=True)
        (t / "o.json").write_text(json.dumps(oapi_link_var(k, ang)))
        T = rodar(s2k, t / "out.json", "nenhum", "ASD", "C1", "1", "", str(t / "o.json"))
    return {"lambda_sap": [float(x["ScaleFactor"]) for x in T["FLAMB"]][:4], "pdelta_link": T.get("PDELTA_LINK")}


if __name__ == "__main__":
    saida = Path(sys.argv[1])
    res = json.loads(saida.read_text(encoding="utf-8")) if saida.exists() else {}
    for nome in (sys.argv[2].split(",") if len(sys.argv) > 2 else [*VARIANTES, "mola_recalque", "carga_sistema", "link_comprimento"]):
        if nome == "mola_recalque":
            res["mola_recalque"] = sap_mola_recalque()
        elif nome == "link_comprimento":
            res["link_comprimento"] = sap_link_comprimento()
        elif nome == "link_comprimento_u1_2e8":
            res[nome] = sap_link_comprimento(2.0e8)
        elif nome == "carga_sistema":
            res["carga_sistema"] = sap_carga_sistema()
        else:
            res.setdefault("link_pdelta", {})[nome] = _sap(nome)
        saida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
