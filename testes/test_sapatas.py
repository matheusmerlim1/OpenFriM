"""Sapata isolada sob os apoios (22/dez): tensões no solo em forma fechada (núcleo, triangular, biaxial), rígida ×
flexível (NBR 6118 22.6.1), As da flexão e a punção conferidos à mão, dimensionamento automático pela σadm,
armadura por bitola/espaçamento ou quantidade, molas pelo kv (deslocamento = N/(kv·A·B)), ida e volta no .$2k com
as molas e o apoio, dependência do apoio, avisos do Verificar modelo, tabela e memória de cálculo."""
import math
from pathlib import Path

import pytest

from nucleo import modelador as M
from nucleo import sapatas as SP
from nucleo import sapatas_calc as C
from nucleo import sapatas_dados as D
from nucleo import sapatas_verif as V


# ---- contas isoladas ---------------------------------------------------------------------------------------------
def test_pressao_sem_excentricidade_e_no_nucleo():
    p = C.pressoes(400.0, 0.0, 0.0, 2.0, 2.0)
    assert p["caso"] == "nucleo" and p["smax"] == pytest.approx(100.0) and p["smin"] == pytest.approx(100.0)
    p = C.pressoes(400.0, 0.2, 0.0, 2.0, 2.0)                    # e = A/10 < A/6: trapézio
    assert p["caso"] == "nucleo"
    assert p["smax"] == pytest.approx(100.0 * (1 + 6 * 0.1)) and p["smin"] == pytest.approx(100.0 * (1 - 6 * 0.1))
    assert p["frac"] == 1.0


def test_pressao_fora_do_nucleo_triangular_e_tombamento():
    N, e, A, B = 400.0, 0.5, 2.0, 2.0                           # e = A/4 > A/6
    p = C.pressoes(N, e, 0.0, A, B)
    assert p["caso"] == "uniaxial"
    assert p["smax"] == pytest.approx(2 * N / (3 * B * (A / 2 - e)))
    assert p["frac"] == pytest.approx(3 * (A / 2 - e) / A)
    assert C.pressoes(N, 1.0, 0.0, A, B)["caso"] == "tomba"
    assert C.pressoes(-5.0, 0.0, 0.0, A, B)["caso"] == "tracao"


def test_pressao_biaxial_equilibra_a_carga():
    N, ex, ey, A, B = 500.0, 0.3, 0.25, 2.0, 1.6
    p = C.pressoes(N, ex, ey, A, B)
    assert p["caso"] == "biaxial" and 0 < p["frac"] < 1
    a, b, c = p["plano"]
    n = 200
    x = (pytest.importorskip("numpy").arange(n) + 0.5) / n * A - A / 2
    import numpy as np
    y = (np.arange(n) + 0.5) / n * B - B / 2
    X, Y = np.meshgrid(x, y)
    s = np.maximum(a + b * X + c * Y, 0.0)
    dA = A * B / n ** 2
    assert s.sum() * dA == pytest.approx(N, rel=0.02)            # resultante = N
    assert (s * X).sum() * dA / N == pytest.approx(ex, rel=0.05)  # no ponto da excentricidade
    assert (s * Y).sum() * dA / N == pytest.approx(ey, rel=0.05)


def test_rigida_pela_nbr_6118():
    s = dict(D.PADRAO, A=1600, B=1600, h=400)
    assert C.rigida(s, 400, 400)                                 # (1600 − 400)/3 = 400
    assert not C.rigida(dict(s, h=390), 400, 400)


def test_as_da_flexao_a_mao():
    Md, b, d, fck = 100e6, 1000.0, 450.0, 25.0                   # 100 kN·m por metro
    fcd, fyd = fck / 1.4, 500 / 1.15
    x = (0.68 * d - math.sqrt((0.68 * d) ** 2 - 4 * 0.272 * Md / (b * fcd))) / (2 * 0.272)
    assert C.as_flexao(Md, b, d, fck) == pytest.approx(Md / ((d - 0.4 * x) * fyd))
    assert C.as_flexao(1e12, b, d, fck) == math.inf             # concreto não resiste
    assert C.rho_min(25) == pytest.approx(0.0015)


def test_puncao_contorno_c_a_mao_e_c_linha_na_flexivel():
    Nd, a0, b0, d, fck = 1000e3, 400.0, 400.0, 450.0, 25.0
    smed = Nd / (2000.0 * 2000.0)
    r = C.puncao(Nd, 0.0, smed, a0, b0, d, fck, 0.002, True)
    tsd = (Nd - smed * a0 * b0) / (2 * (a0 + b0) * d)
    trd = 0.27 * (1 - fck / 250) * fck / 1.4
    assert r["tsd2"] == pytest.approx(tsd) and r["r_c"] == pytest.approx(tsd / trd) and r["r_c1"] is None
    f = C.puncao(Nd, 0.0, smed, a0, b0, d, fck, 0.002, False)
    assert f["r_c1"] is not None and f["trd1"] == pytest.approx(
        0.13 * (1 + math.sqrt(20 / 45)) * (100 * 0.002 * fck) ** (1 / 3))


def test_ancoragem_e_espaco_minimo():
    l0 = C.lb(12.5, 25.0)
    fctd = 0.7 * 0.3 * 25 ** (2 / 3) / 1.4
    assert l0 == pytest.approx(12.5 / 4 * (500 / 1.15) / (2.25 * fctd))
    assert C.lb_nec(12.5, 25.0, 1.0, 1.0, True) == pytest.approx(0.7 * l0)
    assert C.lb_nec(12.5, 25.0, 0.0, 1.0, False) == pytest.approx(max(0.3 * l0, 125, 100))
    assert C.espaco_min(10) == pytest.approx(1.2 * 19)


def test_armadura_por_quantidade_manda_sobre_espacamento_e_texto():
    s = D.normalizar(dict(D.PADRAO, A=1600, B=1600, phi_a=12.5, s_a=150, n_a=4, phi_b=10, s_b=150, n_b=0))
    assert D.n_barras(s, "a") == 4
    assert D.n_barras(s, "b") == int((1600 - 2 * s["c_lat"]) // 150) + 1
    txt = D.texto_armadura(s)
    assert "4 Ø12,5 (A)" in txt and "Ø10 c/15 (B)" in txt
    s2 = D.normalizar(dict(s, sup=True, phi_sup=8, s_sup=200, phi_arr=16, n_arr=4))
    assert "sup. Ø8 c/20" in D.texto_armadura(s2) and "4 Ø16 arranque" in D.texto_armadura(s2)
    with pytest.raises(ValueError):
        D.normalizar(dict(D.PADRAO, A=-1))


def test_dimensionar_atende_a_tensao_admissivel():
    s = D.normalizar(dict(D.PADRAO, A=500, B=500, h=300, sigma=200, auto_dim=True, auto_arm=True))
    cargas = [("C1", [0, 0, 800.0, 0, 0, 0], False)]
    esp = V.dimensionar(s, 400, 400, cargas)
    r = V.verificar(esp, 400, 400, cargas)
    assert r["razoes"]["solo"] <= 1.0 and r["razoes"]["area"] <= 1.0
    assert esp["A"] % 50 == 0 and C.rigida(esp, 400, 400)
    assert r["razoes"]["flex_a"] <= 1.0 and r["razoes"]["flex_b"] <= 1.0      # armadura automática passa
    assert esp["A"] * esp["B"] / 1e6 * 200 >= 800                               # área mínima pela σadm


# ---- no modelo --------------------------------------------------------------------------------------------------
def _modelo(tmp_path, molas=False):
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "W")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", b, (10e3, 0, -300e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    SP.definir(m, a, {"A": 1600, "B": 1600, "h": 500, "molas": molas, "kv": 30000})
    m.arquivo = str(tmp_path / "p.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m), a


def test_sapata_so_em_apoio_e_verificacao_com_a_reacao(tmp_path):
    p, a = _modelo(tmp_path)
    m = p.sap
    with pytest.raises(ValueError):
        SP.definir(m, 2, {})                                    # nó do topo não é apoio
    rod = p.rodar("C1", "1a", "interno")
    res = SP.resultados(p, [rod])
    assert len(res) == 1 and res[0]["junta"] == a
    c = res[0]["caso"]
    Gs, Gt = C.pesos(res[0]["s"], res[0]["a0"], res[0]["b0"])
    assert c["N"] == pytest.approx(300.0, rel=1e-3) and c["Nt"] == pytest.approx(300 + Gs + Gt, rel=1e-3)
    assert c["H"] == pytest.approx(10.0, rel=1e-3)
    assert res[0]["origem"].startswith("placa de base estimada")  # perfil W310 + 100 mm de cada lado
    nome, cols, lin = SP.tabela(p, [rod])
    assert nome == "Footings - Checks" and len(lin) == 1 and len(lin[0]) == len(cols)
    assert any(c.startswith("Razão") for c in cols)
    log = SP.linhas_log(p, [rod])[0]
    assert log.startswith("Sapata no apoio") and "c/15" in log and "razão " in log


def test_molas_pelo_kv_deslocamento_e_reacao(tmp_path):
    p, a = _modelo(tmp_path, molas=True)
    rod = p.rodar("C1", "1a", "interno")
    k = 30000 * 1e-6 * 1600 * 1600                               # N/mm
    d = p.deslocamentos_juntas(rod)[0]
    assert d["U3"] == pytest.approx(-300e3 / k, rel=1e-3)
    R = {str(r["Joint"]): r for r in p.reacoes(rod)}
    assert R[str(a)]["F3"] == pytest.approx(300.0, rel=1e-3)
    assert SP.molas(p.sap, a)[0] == pytest.approx(k)


def test_s2k_ida_e_volta_com_molas_e_apoio(tmp_path):
    from nucleo.conversor_sap import ler_sap
    p, a = _modelo(tmp_path, molas=True)
    m = p.sap
    m.sapatas[a].update(n_a=6, sup=True, ped=True, hp=600, phi_arr=16, n_arr=4)
    M.escrever_s2k(m, tmp_path / "v.$2k")
    txt = (tmp_path / "v.$2k").read_text(encoding="utf-8")
    assert SP.TABELA in txt and "JOINT SPRING" in txt
    m2 = ler_sap(tmp_path / "v.$2k")
    assert m2.restricoes[a] == (True,) * 6                       # apoio original de volta
    assert m2.sapatas[a] == D.normalizar(m.sapatas[a])
    assert not [x for x in m2.avisos if "spring" in x.lower() or "mola" in x.lower()]


def test_dependencia_do_apoio_e_avisos(tmp_path):
    from nucleo.dependencias.excluir import excluir
    from nucleo.dependencias.grafo import dependentes
    from nucleo.edicao.links_cargas import definir_apoio
    from nucleo.verificar_modelo import verificar as verificar_modelo
    p, a = _modelo(tmp_path)
    m = p.sap
    assert [d["item"] for d in dependentes(m, ("fixacao", a))] == [("sapata", a)]
    m.sapatas[a]["molas"], m.sapatas[a]["auto_dim"] = True, True
    assert any("A × B digitado" in t for t, _ in SP.avisos_modelo(m))
    assert any("A × B digitado" in x["texto"] for x in verificar_modelo(m, rigidez=False))
    excluir(m, ("sapata", a))                                   # excluir a sapata: o apoio fica
    assert a not in m.sapatas and any(m.restricoes[a])
    SP.definir(m, a, {})
    definir_apoio(m, a, (False,) * 6)                           # tirar o apoio leva a sapata junto
    assert a not in m.sapatas
    m.sapatas[a] = dict(D.PADRAO)                               # sapata órfã (arquivo editado): aviso
    assert any("não é apoio" in t for t, _ in SP.avisos_modelo(m))


def test_memoria_tem_secao_de_sapatas(tmp_path):
    from nucleo.memoria_calculo import opcoes, secao_sapata as SS
    p, a = _modelo(tmp_path)
    rod = p.rodar("C1", "1a", "interno")
    assert "sapatas" in opcoes.VERIFICACOES

    class Doc:
        def __init__(self):
            self.txt = []

        def __getattr__(self, nome):
            return lambda *a, **k: self.txt.append((nome, a))
    doc = Doc()
    partes = SS.partes(doc, p, [rod])
    assert partes and partes[0][0] == "Fundações — sapatas"
    _, cols, lin = partes[0][2]
    assert len(lin) == 1 and cols[-1] == "Situação"
    partes[0][5]()
    corpo = " ".join(str(x) for _, a in doc.txt for x in a)
    assert "Sapata que governa" in corpo and "verificar" not in corpo.lower().split("sapata que governa")[0]


def test_molas_no_s2k_e_no_opensees(tmp_path):
    from nucleo import sapatas_molas as SM
    from nucleo.sap.mastan import montar_mastan
    from nucleo.sapatas_s2k import molas_s2k
    p, a = _modelo(tmp_path, molas=True)
    m = p.sap
    k = 30000 * 1e-6
    (lin,) = molas_s2k(m, str)
    assert lin["U3"] == pytest.approx(k * 1600 * 1600)
    assert lin["R1"] == pytest.approx(k * 1600 * 1600 ** 3 / 12) and lin["R2"] == pytest.approx(lin["R1"])
    m.restricoes[a] = (True, True, True, False, False, True)    # rotação livre: só U3 vira mola
    (lin,) = molas_s2k(m, str)
    assert lin["R1"] == 0.0 and lin["R2"] == 0.0
    mod, mapa = montar_mastan(m, "C1")[:2]
    n = mapa["juntas"][a]
    assert [(x[0], x[1]) for x in mod.molas] == [(n, 1)]          # U3 = GDL 1 da malha (Y)
    assert not mod.nos[n - 1].restricao[1]
    tcl = SM.linhas_opensees(mod, lambda v: f"{v:g}")
    assert tcl[1].startswith("fix ") and "zeroLength" in tcl[-1] and tcl[-1].endswith("-dir 2")
