"""Vento pela NBR 6123 como força nas barras (pedido de 09/dez): fatores conferidos com as tabelas da norma, força
de arrasto refeita à mão, plano e perfis escolhidos, e a janela aplicando no modelo."""
import math

import numpy as np
import pytest

from testes.test_simulacoes import analisar, app, j  # noqa: F401
from nucleo import modelos_prontos as MP
from nucleo import vento_nbr6123 as V

TAB2 = {5: {"I": (1.06, 1.04, 1.01), "II": (.94, .92, .89), "III": (.88, .86, .82), "IV": (.79, .76, .73),
            "V": (.74, .72, .67)},
        10: {"I": (1.10, 1.09, 1.06), "II": (1.00, .98, .95), "III": (.94, .92, .88), "IV": (.86, .83, .80),
             "V": (.74, .72, .67)},
        15: {"I": (1.13, 1.12, 1.09), "II": (1.04, 1.02, .99), "III": (.98, .96, .93), "IV": (.90, .88, .84),
             "V": (.79, .76, .72)}}


@pytest.mark.parametrize("z", [5, 10, 15])
def test_s2_bate_com_a_tabela_2(z):
    for cat, vals in TAB2[z].items():
        for k, cl in enumerate("ABC"):
            assert V.s2(z, cat, cl) == pytest.approx(vals[k], abs=0.006), (z, cat, cl)
    assert V.s2(2, "V", "A") == V.s2(7, "V", "A") == pytest.approx(0.74)       # cat. V: 0,74 até 10 m
    assert V.s2(1000, "II", "A") == pytest.approx(V.s2(300, "II", "A"))         # acima de zg


def test_q_k_e_ca():
    S2, Vk, q = V.q_vento(10, 40, 1.0, "II", "A", 1.0)
    assert Vk == pytest.approx(40) and q == pytest.approx(0.613 * 1600)
    assert V.fator_k(2, "planas") == 0.62 and V.fator_k(1, "planas") == 0.62
    assert V.fator_k(15, "planas") == pytest.approx((0.69 + 0.81) / 2)
    assert V.fator_k(500, "circular_sub") == 1.0
    assert V.ca_circular(4.1e5) == 1.2 and V.ca_circular(5e5) == 0.6 and V.ca_circular(1e6) == 0.7
    assert V.ca_circular(3e6) == 0.8
    assert V.nome_padrao("+X") == "VENTO_NBR6123_Xpos" and V.nome_padrao("−Y") == "VENTO_NBR6123_Yneg"


def test_forca_no_pilar_refeita_a_mao():
    """Pórtico plano (XZ), vento +X: os pilares (verticais, eixo 2 = X) mostram a mesa (bf) ao vento; as vigas
    em X são paralelas ao vento e não recebem carga. Resultante = ∫ Ca·K·q(z)·bf dz."""
    m = MP.gerar("portico", {"vaos": 1, "pavimentos": 1, "vao": 6, "pe_direito": 4.0, "pilar": "W250X32.7"})
    par = V.ParamVento(V0=35, S1=1, categoria="II", classe="A", S3=1, modo_ca="unico", ca=2.0, usar_k=False)
    linhas = V.aplicar(m, "W", list(m.barras), "+X", par)
    pil = [f for f, b in m.barras.items() if b["secao"] == "W250X32.7"]
    assert {x.barra for x in linhas} == set(pil)
    bf = m.secoes["W250X32.7"]["t2"]
    zs = np.linspace(0, 4, 4001)
    integ = np.trapezoid([2.0 * V.q_vento(z, 35, 1, "II", "A", 1)[2] * bf / 1e3 for z in zs], zs)   # N
    tot = sum(sum((b - a) * (qa + qb) / 2 for a, b, qa, qb in c.trechos) for c in m.padroes["W"].barras)
    assert tot == pytest.approx(2 * integ, rel=5e-3)
    assert all(np.allclose(c.direcao, [1, 0, 0]) for c in m.padroes["W"].barras)
    # 0 a 4 m: q constante, S2 de 5 m pela fórmula 5.3.3 = 0,5^0,085 = 0,9428 (Tab. 2 arredonda para 0,94)
    assert linhas[0].w == pytest.approx(2.0 * 0.613 * (35 * 0.5 ** 0.085) ** 2 * bf / 1e6, rel=1e-6)


def test_plano_e_perfis():
    m = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 1, "pavimentos": 1})
    assert V.planos(m, "+X") == [0.0, 6000.0, 12000.0]
    fachada = V.barras_do_plano(m, "+X", 0.0)
    assert fachada and all(m.juntas[m.barras[f]["i"]][0] == 0 == m.juntas[m.barras[f]["j"]][0] for f in fachada)
    so_pilar = V.barras_do_plano(m, "+X", None, {"W250X32.7"})
    assert so_pilar and {m.barras[f]["secao"] for f in so_pilar} == {"W250X32.7"}


def test_tubo_ca_pela_tabela_13_e_k():
    m = MP.gerar("portico", {"vaos": 1, "pavimentos": 1, "pilar": "Pipe100STD"})
    par = V.ParamVento(V0=30, categoria="II", classe="A", modo_ca="nbr", usar_k=True)
    lin = V.aplicar(m, "W", V.barras_do_plano(m, "+X", None, {"Pipe100STD"}), "+X", par)
    d = m.secoes["Pipe100STD"]["t3"]
    for x in lin:
        assert x.extra["Re"] < 4.2e5
        assert x.Ca == 1.2                                              # Re < 4,2·10⁵ (tubo de 4")
        assert x.K == pytest.approx(V.fator_k(x.extra["L"] / d, "circular_sub"))


def test_janela_vento_aplica_e_analisa(j):
    j.novo("portico", {"vaos": 2, "pavimentos": 2})
    def preencher(d):
        d.sp_v0.setValue(40)
        d.cb_dir.setCurrentText("+X")
        idx = d.cb_plano.findData(0.0)                                   # só a fachada x = 0
        d.cb_plano.setCurrentIndex(idx)
        assert "q =" in d.lb_previa.text() and d.bt_ok.isEnabled()
        return True
    res = j.abrir_vento(preencher)
    m = j.proj.sap
    p = "VENTO_NBR6123_Xpos"
    assert p in m.padroes and m.padroes[p].tipo == "Wind" and res
    assert all(m.juntas[m.barras[x.barra]["i"]][0] == 0 for x in res)
    rod, = analisar(j, [p])
    tot = sum(sum((b - a) * (qa + qb) / 2 for a, b, qa, qb in c.trechos) for c in m.padroes[p].barras) / 1e3
    assert sum(r["F1"] for r in j.proj.reacoes(rod)) == pytest.approx(-tot, rel=1e-6)
    assert j.cfg.value("vento/param")                                    # lembra os dados para a próxima vez
    # de novo, substituindo: não duplica
    j.abrir_vento(lambda d: (d.cb_plano.setCurrentIndex(d.cb_plano.findData(0.0)), True)[1])
    tot2 = sum(sum((b - a) * (qa + qb) / 2 for a, b, qa, qb in c.trechos) for c in m.padroes[p].barras) / 1e3
    assert tot2 == pytest.approx(tot)


def test_vento_automatico_ou_barras_escolhidas_na_vista(j, monkeypatch):
    """Pedido de 10/dez: o vento não pede mais o perfil — automático (todas as barras atingidas) ou só as barras
    escolhidas na vista ("Escolher na vista…" → PropertyManager → ✓ volta ao diálogo com as barras)."""
    j.novo("portico", {"vaos": 2, "pavimentos": 2})
    m = j.proj.sap
    p = "VENTO_NBR6123_Xpos"
    def auto(d):
        assert d.rb_auto.isChecked() and not d.rb_sel.isEnabled()
        d.cb_dir.setCurrentText("+X")
        d.cb_plano.setCurrentIndex(d.cb_plano.findData(None))
        return True
    res = j.abrir_vento(auto)
    todas = {x.barra for x in res}
    assert len(todas) > 2
    # escolher na vista
    assert j.abrir_vento(lambda d: (d.bt_escolher.click(), True)[1]) is None
    assert j.pm_ativo and j.pm.modo == "vento"
    alvo = sorted(todas)[:2]
    j.pm.definir_selecao(alvo)
    vistos = []
    original = j.abrir_vento
    def reabrir(preencher=None, escolhidas=None):
        def ok(d):
            vistos.append(list(d.escolhidas))
            assert d.rb_sel.isChecked() and "2 barra" in d.lb_sel.text()
            assert set(d.barras()) <= set(alvo)
            assert d.secoes() == sorted({m.barras[f]["secao"] for f in alvo})
            return True
        return original(ok, escolhidas)
    monkeypatch.setattr(j, "abrir_vento", reabrir)
    assert j._pm_ok()
    assert vistos == [alvo] and not j.pm_ativo
    assert {c.barra for c in m.padroes[p].barras} <= set(alvo)
