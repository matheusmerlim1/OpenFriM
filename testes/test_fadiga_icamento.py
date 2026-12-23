"""Fadiga (AISC 360 Apêndice 3) e içamento (API RP 2A 5.4.2 / DNV-ST-N001 Sec. 16): contas conferidas à mão,
gravação no .$2k e os botões da aba 7 Resultados."""
import math
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtWidgets import QDialog

from nucleo import fadiga as F
from nucleo import icamento as I
from nucleo import modelador as M
from nucleo.conversor_sap import ler_sap
from nucleo.projeto import Projeto
from testes.test_simulacoes import app, j  # noqa: F401

GARFO = (True, True, True, True, False, False)


def _viga(tmp_path):
    """Viga biapoiada de 6 m (W310X38.7), P = 20 kN no meio (LIVE). C1 = LIVE, C2 = −0,5·LIVE."""
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b, c = (M.adicionar_no(m, x, 0, 0) for x in (0, 3000, 6000))
    M.adicionar_barra(m, a, b, "W")
    M.adicionar_barra(m, b, c, "W")
    M.definir_apoio(m, a, GARFO)
    M.definir_apoio(m, c, (False, True, True, True, False, False))
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_nodal(m, "LIVE", b, (0, 0, -20000, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("LIVE", 1.0)])
    M.definir_combinacao(m, "C2", [("LIVE", -0.5)])
    return Projeto(tmp_path / "viga.$2k", tmp_path / "trab", m)


def _estrado(tmp_path=None):
    """Estrado 6 × 4 m de W310X38.7 (7 barras, peso próprio) com 20 kN num ponto da borda: CG fora do centro."""
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    P = {(x, y): M.adicionar_no(m, x, y, 0) for x in (0, 3000, 6000) for y in (0, 4000)}
    for y in (0, 4000):
        M.adicionar_barra(m, P[(0, y)], P[(3000, y)], "W")
        M.adicionar_barra(m, P[(3000, y)], P[(6000, y)], "W")
    for x in (0, 3000, 6000):
        M.adicionar_barra(m, P[(x, 0)], P[(x, 4000)], "W")
    M.definir_apoio(m, P[(0, 0)], (True,) * 6)
    M.definir_apoio(m, P[(6000, 4000)], (True,) * 6)
    M.carga_nodal(m, "DEAD", P[(3000, 0)], (0, 0, -20000, 0, 0, 0))
    return m, P


# ---- fadiga ---------------------------------------------------------------------------------------------------
def test_faixa_admissivel_e_vida_da_tabela_a31():
    assert F.faixa_admissivel("C", 2e6) == pytest.approx(6900 * (4.4 / 2e6) ** 0.333)
    assert F.faixa_admissivel("A", 1e12) == 170.0                      # abaixo do limiar F_TH: vale F_TH
    assert math.isinf(F.vida("E", 30.0))                               # Δσ < F_TH(E) = 31 MPa: vida ilimitada
    assert F.vida("C", F.faixa_admissivel("C", 2e6)) == pytest.approx(2e6, rel=1e-9)


def test_fadiga_da_viga_confere_com_a_conta_a_mao(tmp_path):
    """M = PL/4 = 30 kN·m alternando entre +M e −M/2: Δσ = 1,5·M/S33; categoria C, 2·10⁶ ciclos."""
    p = _viga(tmp_path)
    s = p.sap.secoes["W"]
    S = s.get("S33") or min(s["S33Top"], s["S33Bot"])
    cfg = {"blocos": [("C1", "C2", 2e6)], "categoria": "C", "barras": {}}
    r = F.verificar(p, cfg)
    assert set(r) == {1, 2}
    x = r[1]
    assert x["dsr"] == pytest.approx(1.5 * 30e6 / S, rel=1e-6)
    assert x["fsr"] == pytest.approx(F.faixa_admissivel("C", 2e6))
    assert x["razao"] == pytest.approx(x["dsr"] / x["fsr"])
    assert x["estacao"] == pytest.approx(3000.0) and x["pico"] == pytest.approx(30e6 / S, rel=1e-6)
    # dois blocos de 1·10⁶ com a mesma faixa = um bloco de 2·10⁶; sem B, a faixa é |σ(A)|
    r2 = F.verificar(p, {"blocos": [("C1", "C2", 1e6), ("C1", "C2", 1e6)], "categoria": "C", "barras": {}})
    assert r2[1]["razao"] == pytest.approx(x["razao"])
    r3 = F.verificar(p, {"blocos": [("C1", "", 2e6)], "categoria": "C", "barras": {2: "E"}})
    assert r3[1]["dsr"] == pytest.approx(30e6 / S, rel=1e-6) and r3[2]["cat"] == "E"
    assert any("20 000" in a for a in F.avisos(r, {"blocos": [("C1", "C2", 5000)]}))
    nome, cols, lin = F.tabela(r)
    assert cols[0] == "Frame" and len(lin) == 2


def test_fadiga_grava_e_le_do_s2k(tmp_path):
    p = _viga(tmp_path)
    p.sap.fadiga = {"blocos": [("C1", "C2", 2e6), ("C1", "", 1e5)], "categoria": "B′", "barras": {2: "E"}}
    p.salvar(tmp_path / "f.$2k")
    m = ler_sap(tmp_path / "f.$2k")
    assert m.fadiga == {"blocos": [("C1", "C2", 2e6), ("C1", "", 1e5)], "categoria": "B′", "barras": {2: "E"}}
    with pytest.raises(ValueError, match="não é combinação"):
        F.verificar(Projeto(tmp_path / "f.$2k", tmp_path / "t", m), {"blocos": [("X", "", 1)], "categoria": "C",
                                                                       "barras": {}})


# ---- içamento -------------------------------------------------------------------------------------------------
def test_fatores_api_e_dnv():
    assert I.fatores(I.NORMAS[0], 100)["olhal"] == 2.0 and I.fatores(I.NORMAS[0], 100)["geral"] == 1.35
    assert I.fatores(I.NORMAS[1], 100)["olhal"] == 1.5 and I.fatores(I.NORMAS[1], 100)["geral"] == 1.15
    assert I.daf_dnv(200, "Inshore") == 1.12 and I.daf_dnv(3000, "Onshore") == 1.03
    f = I.fatores(I.NORMAS[2], 500 * I.G, "Offshore", 1.25)             # 500 t offshore: DAF 1,20
    assert f["geral"] == pytest.approx(1.2 * 1.25) and f["olhal"] == pytest.approx(1.2 * 1.25 * 1.15)
    assert f["ponto"] == pytest.approx(1.2 * 1.25 * 1.30)


def test_peso_cg_e_modelo_de_icamento(tmp_path):
    m, P = _estrado()
    ol = [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]
    assert sorted(I.olhais_sugeridos(m)) == sorted(ol)
    W, cg = I.peso_e_cg(m, ol, ["DEAD"])
    peso_aco = 24000 * m.secoes["W"]["Area"] * m.materiais["A36"]["gama"]
    assert W == pytest.approx(20000 + peso_aco, rel=1e-6)
    assert cg[0] == pytest.approx(3000) and cg[1] == pytest.approx(peso_aco * 2000 / W, rel=1e-6)
    n, r = I.montar(m, ol, ["DEAD"], I.NORMAS[2], skl=1.25)
    assert m.restricoes[P[(0, 0)]] == (True,) * 6 and SECAO_FORA(m)    # o original não mudou
    g = n.juntas[r["gancho"]]
    assert g[:2] == pytest.approx(cg) and min_angulo(n, ol, g) == pytest.approx(60.0)
    p = Projeto(tmp_path / "ic.$2k", tmp_path / "t", n)
    res = I.verificar(p, "interno")
    assert res["W"] == pytest.approx(W, rel=1e-6) and res["residuo"] < 1e-4 * W and not res["avisos"]
    vert = sum(x["F"] * math.sin(math.radians(x["angulo"])) for x in res["lingas"])
    assert vert == pytest.approx(W, rel=1e-6)
    assert res["lingas"][0]["F_proj"] == pytest.approx(res["lingas"][0]["F"] * r["fatores"]["ponto"], rel=1e-3)
    assert res["lingas"][0]["lateral"] == pytest.approx(0.05 * res["lingas"][0]["F"])
    assert set(res["barras"]) == set(range(1, 8)) and res["barras"][6]["combo"] == "ICAM_GERAL"
    assert res["barras"][1]["combo"].endswith("(olhal)")
    p.salvar(tmp_path / "ic.$2k")
    c = I.config(ler_sap(tmp_path / "ic.$2k"))
    assert c["olhais"] == ol and c["gancho"] == r["gancho"] and c["ponto"] == pytest.approx(r["fatores"]["ponto"], rel=1e-3)


def SECAO_FORA(m):
    return I.SECAO not in m.secoes


def min_angulo(n, ol, g):
    return min(math.degrees(math.asin((g[2] - n.juntas[j][2]) / np.linalg.norm(g - n.juntas[j]))) for j in ol)


def test_icamento_com_dois_olhais(tmp_path):
    """Viga içada por 2 pontos: o giro em torno da linha dos olhais é travado (senão o sistema é singular)."""
    p = _viga(tmp_path)
    m = p.sap
    m.padroes["DEAD"].peso_proprio = 1.0
    n, r = I.montar(m, [1, 3], ["DEAD"], I.NORMAS[0])
    res = I.verificar(Projeto(tmp_path / "v.$2k", tmp_path / "t", n), "interno")
    W = 6000 * m.secoes["W"]["Area"] * m.materiais["A36"]["gama"]
    assert res["W"] == pytest.approx(W, rel=1e-6) and res["residuo"] < 1e-4 * W
    assert all(x["F"] > 0 for x in res["lingas"])


def test_icamento_olhais_alinhados_repetidos_e_entradas_erradas(tmp_path):
    """14/dez (teste exploratório): 3 olhais numa reta davam W = 22,98 kN (era 29,31) — o giro em torno da reta
    só era travado com exatamente 2 olhais; olhal repetido dava 5,56 kN; gancho abaixo dos olhais era aceito."""
    m, P = _estrado()
    W2, _ = I.peso_e_cg(m, [P[(0, 0)], P[(6000, 0)]], ["DEAD"])
    alinhados = [P[(0, 0)], P[(3000, 0)], P[(6000, 0)]]
    W3, cg3 = I.peso_e_cg(m, alinhados, ["DEAD"])
    assert W3 == pytest.approx(W2, rel=1e-6)
    Ws = m.materiais["A36"]["gama"] * m.secoes["W"]["Area"] * 24000      # aço: 24 m de barra, CG em y = 2 000
    assert cg3[1] == pytest.approx(Ws * 2000 / (Ws + 20000), rel=1e-6)    # 627 mm (γ do A36 do SAP; 635 com 78,49)
    assert cg3[1] == pytest.approx(627, abs=1)
    with pytest.raises(ValueError, match="gira"):           # CG a 627 mm da reta dos olhais: a peça tomba
        I.montar(m, alinhados, ["DEAD"], I.NORMAS[0])
    m2 = M.novo_modelo()                                   # viga com 3 olhais: CG sob a reta → estável e verificado
    m2.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    nos = [M.adicionar_no(m2, x, 0, 0) for x in (0, 3000, 6000)]
    M.adicionar_barra(m2, nos[0], nos[1], "W")
    M.adicionar_barra(m2, nos[1], nos[2], "W")
    W, _ = I.peso_e_cg(m2, nos, ["DEAD"])
    n, r = I.montar(m2, nos, ["DEAD"], I.NORMAS[0])
    res = I.verificar(Projeto(tmp_path / "a.$2k", tmp_path / "t", n), "interno")
    assert res["W"] == pytest.approx(W, rel=1e-6) and res["residuo"] < 1e-4 * W and len(res["lingas"]) == 3
    with pytest.raises(ValueError, match="diferentes"):
        I.peso_e_cg(m, [P[(0, 0)], P[(0, 0)]], ["DEAD"])
    assert I.peso_e_cg(m, [P[(0, 0)], P[(0, 0)], P[(6000, 4000)]], ["DEAD"])[0] == pytest.approx(
        I.peso_e_cg(m, [P[(0, 0)], P[(6000, 4000)]], ["DEAD"])[0])
    with pytest.raises(ValueError, match="não é"):
        I.peso_e_cg(m, [9999, P[(0, 0)]], ["DEAD"])
    with pytest.raises(ValueError, match="positiva"):
        I.montar(m, [P[(0, 0)], P[(6000, 4000)]], ["DEAD"], I.NORMAS[0], altura=-100)


# ---- janela ---------------------------------------------------------------------------------------------------
def _sincrono(j):
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))


def test_botoes_fadiga_e_icamento_na_janela(j, tmp_path):
    p = _viga(tmp_path)
    p.salvar(tmp_path / "viga.$2k")
    j.abrir(str(tmp_path / "viga.$2k"))
    _sincrono(j)

    def escolher(d):
        d.cb_cat.setCurrentIndex(list(F.CATEGORIAS).index("C"))
        d.tb.cellWidget(0, 0).setCurrentText("C1")
        d.tb.cellWidget(0, 1).setCurrentText("C2")
        d.tb.cellWidget(0, 2).setText("2.000.000")
        d.ed_barras.setText("1=b’; 2=e'")                    # minúscula e apóstrofo do Word/teclado → B′, E′
        d._ok()
        return d.result() == QDialog.Accepted
    cfg = j.fadiga(escolher)
    assert cfg == {"blocos": [("C1", "C2", 2e6)], "categoria": "C", "barras": {1: "B′", 2: "E′"}}
    assert j.proj.sap.fadiga == cfg and j.modificado
    assert set(j.fadiga_res) == {1, 2} and j.fadiga_res[2]["cat"] == "E′"
    assert any(t[0].startswith("Fatigue") for t in j.tabelas_resultados() + j.tabelas_fadiga_icamento())
    j._dlg_tabelas.close()
    j.salvar()

    m, P = _estrado()
    Projeto(tmp_path / "estrado.$2k", tmp_path / "t", m).salvar()
    j.abrir(str(tmp_path / "estrado.$2k"))
    _sincrono(j)

    p = j.icamento()                                     # modelo comum: painel com o modelo à vista (18/dez)
    p.cb_norma.setCurrentText(I.NORMAS[0])
    arq = j.ic_confirmar(gerar=True)
    assert Path(arq).name == "estrado - içamento.$2k" and j.proj.arquivo == Path(arq)
    assert I.config(j.proj.sap) is not None and I.SECAO in j.proj.sap.secoes
    _sincrono(j)
    assert j.icamento(lambda d: (d._fim("verificar"), True)[1]) == "verificar"
    assert j.icamento_res["W"] > 20000 and j.aisc and j.cb_vista.currentText() == "Razão (norma)"
    j._dlg_tabelas.close()


def test_daf_ate_100t_pela_formula_da_tabela_16_1():
    """22/dez: até 100 t o DAF inshore/offshore é fórmula do peso no gancho (1,30 fixo subestimava peças leves)."""
    assert I.daf_dnv(5, "Offshore") == pytest.approx(2.118, abs=1e-3)               # 1 + 0,25·√(100/5)
    assert I.daf_dnv(5, "Inshore") == pytest.approx(1.07 + 0.05 * 20 ** 0.5)
    assert I.daf_dnv(5, "Onshore") == 1.10
    assert I.daf_dnv(1, "Offshore") == I.daf_dnv(3, "Offshore") == pytest.approx(1 + 0.25 * (100 / 3) ** 0.5)
    assert I.daf_dnv(100, "Offshore") == pytest.approx(1.25) and I.daf_dnv(100, "Inshore") == pytest.approx(1.12)
    assert I.daf_dnv(50, "Offshore") == pytest.approx(1 + 0.25 * 2 ** 0.5)
    f = I.fatores(I.NORMAS[2], 5 * I.G, "Offshore")
    assert f["daf"] == pytest.approx(2.118, abs=1e-3) and "2.12" in f["texto"]
