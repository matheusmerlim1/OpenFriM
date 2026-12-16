"""Tubos do andaime pela EN 12811-1:2003 10.3.3.2, equação (9) (pedido de 16/dez: "inclua essa referência nas normas
de avaliação"): resistências plásticas da B.4, interação M × N na seção, γF = 1,5 e γM = 1,1, conta à mão num tubo
em balanço e a verificação junto com as abraçadeiras."""
import math

import pytest

from nucleo import abracadeiras as AB
from nucleo import andaime as A
from nucleo import modelador as M
from nucleo import tubos_en12811 as TE
from nucleo.normas import en12811 as EN
from nucleo.projeto import Projeto
from testes.test_abracadeiras import _contrav
from testes.test_simulacoes import app, j  # noqa: F401


def test_coeficientes_e_limites_da_norma():
    assert EN.GAMA_F == {"ELU — permanentes e variáveis": 1.5, "ELU — acidentais": 1.0, "ELS": 1.0}   # 10.3.2.1
    assert EN.GAMA_M == {"ELU (aço ou alumínio)": 1.1, "ELS": 1.0}                                     # 10.3.2.2
    assert EN.ALFA_PL_MAX == 1.25 and EN.LIMITE_V == pytest.approx(1 / 3)                              # B.4, 10.3.3.2
    assert [f[2] for f in EN.FLECHAS] == ["vão/100", "25 mm", "35 mm", "100 mm", "300 mm"]             # 6.3, 10.3.3.4
    assert EN.TUBO_MIN[0][2:] == (235.0, 3.2) and EN.TUBO_MIN[1][2:] == (195.0, 4.0)                   # 4.2.1.2, 4.2.2.1


def test_plasticas_tubo_48_3_x_3_2():
    """Ø 48,3 × 3,2, fy = 235 MPa: di = 41,9; A = 453,4 mm²; Wel = 4 797 mm³; Wpl = 6 520 mm³; Wpl/Wel = 1,36 > 1,25
    → Mpl,k = 1,25·Wel·fy = 1,409 kN·m (B.11); Npl,k = 106,5 kN (B.10); Vpl,k = 2·A·fy/(π·√3) = 39,2 kN (B.12)."""
    p = EN.plasticas(48.3, 3.2, 235.0)
    assert p["A"] == pytest.approx(453.4, abs=0.1)
    assert p["Wel"] == pytest.approx(4797, abs=1) and p["Wpl"] == pytest.approx(6520, abs=1)
    assert p["alfa"] == 1.25 and p["Mpl_k"] == pytest.approx(1.25 * p["Wel"] * 235)
    assert p["Npl_k"] / 1e3 == pytest.approx(106.5, abs=0.1) and p["Vpl_k"] / 1e3 == pytest.approx(39.2, abs=0.1)
    assert EN.plasticas(48.3, 3.2, 235.0, None)["Mpl_k"] == pytest.approx(p["Wpl"] * 235)   # sem o teto de 1,25
    with pytest.raises(ValueError):
        EN.plasticas(48.3, 30.0, 235.0)


def test_equacao_9():
    p = EN.plasticas(48.3, 3.2, 235.0)
    Npl, Mpl = p["Npl_k"] / 1.1, p["Mpl_k"] / 1.1
    r = EN.verificar_secao(0.0, 0.5 * Mpl, 0.0, 48.3, 3.2, 235.0)
    assert r["MplN_d"] == pytest.approx(Mpl) and r["razao"] == pytest.approx(0.5) and r["governa"] == "(9)"
    r = EN.verificar_secao(-0.5 * Npl, 0.5 * Mpl, 0.0, 48.3, 3.2, 235.0)   # cos(π/4) = 0,7071
    assert r["MplN_d"] == pytest.approx(Mpl * math.cos(math.pi / 4)) and r["razao"] == pytest.approx(0.5 / 0.70711, rel=1e-4)
    r = EN.verificar_secao(1.2 * Npl, 0.1 * Mpl, 0.0, 48.3, 3.2, 235.0)    # |N| > Npl,d: fora, razão > 1
    assert r["MplN_d"] == 0.0 and r["razao"] == pytest.approx(1.3)
    r = EN.verificar_secao(0.0, 0.0, 0.4 * p["Vpl_k"] / 1.1, 48.3, 3.2, 235.0)
    assert "Vpl,d/3" in r["aviso"] and r["governa"] == "V" and r["razao"] == pytest.approx(0.4)
    assert EN.verificar_secao(0.0, 0.0, 0.3 * p["Vpl_k"] / 1.1, 48.3, 3.2, 235.0)["aviso"] == ""


def _balanco(tmp_path, H=200.0, P=10000.0):
    """Tubo solto Ø 48,3 × 3,2 (seção Pipe, fora de feature), 2 m em balanço: H no topo (N) e P de compressão."""
    m = M.novo_modelo()
    sec = A.secao_tubo(m, 48.3, 3.2)
    M.importar_linhas(m, [((0, 0, 0), (0, 0, 2000))], sec)
    base = next(n for n, c in m.juntas.items() if c[2] == 0)
    topo = next(n for n, c in m.juntas.items() if c[2] == 2000)
    M.definir_apoio(m, base, M.APOIOS["Engaste"])
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["L"] = M.Padrao("L", 0.0)
    M.carga_nodal(m, "L", topo, (H, 0, -P, 0, 0, 0))
    M.definir_combinacao(m, "C", [("L", 1.0)])
    return Projeto(tmp_path / "b.$2k", tmp_path / "t", m)


def test_tubo_em_balanco_conta_a_mao(tmp_path):
    """Base: N = 1,5·10 = 15 kN (compressão), M = 1,5·0,2·2 = 0,6 kN·m, V = 0,3 kN (cálculo, ×γF);
    razão = M / (Mpl,d·cos(π/2·N/Npl,d)) (1ª ordem)."""
    p = _balanco(tmp_path)
    res = TE.verificar(p, ["C"])
    assert len(res["tubos"]) == 1
    x = res["tubos"][0]
    fy = TE.dados_secao(p.sap, x["barra"])["fy"]
    pl = EN.plasticas(48.3, 3.2, fy)
    Npl, Mpl = pl["Npl_k"] / 1.1, pl["Mpl_k"] / 1.1
    esperado = 0.6e6 / (Mpl * math.cos(math.pi / 2 * 15e3 / Npl))
    assert x["N"] == pytest.approx(-15e3, rel=1e-3) and x["M"] == pytest.approx(0.6e6, rel=1e-3)
    assert x["V"] == pytest.approx(300.0, rel=1e-3) and x["razao"] == pytest.approx(esperado, rel=1e-3)
    assert x["estacao"] == pytest.approx(0.0) and x["papel"] == "montante" and x["aviso"] == ""
    assert "equação (9)" in TE.resumo(res) and "AISC E3" in TE.resumo(res)
    nome, cols, lin = TE.tabela(res)
    assert nome.startswith("Tubes") and len(cols) == len(lin[0]) and lin[0][12] == pytest.approx(esperado, rel=1e-3)
    assert TE.verificar(p, ["C"], gama_f=1.0)["tubos"][0]["M"] == pytest.approx(0.4e6, rel=1e-3)   # γF ajustável


def test_junto_com_as_abracadeiras(tmp_path):
    """AB.verificar devolve também os tubos (mesmos esforços); a barra de ligação não entra; sem tubos → erro."""
    p, _ = _contrav(tmp_path)
    res = AB.verificar(p, ["W"])
    te = res["tubos_en"]
    assert te and te["norma"] == EN.NOME and te["gama_f"] == 1.5
    so = TE.verificar(p, ["W"])
    assert [x["razao"] for x in te["tubos"]] == pytest.approx([x["razao"] for x in so["tubos"]])
    assert {x["papel"] for x in te["tubos"]} == {"montante", "travessa", "diagonal"}
    assert TE.mais_carregado(te)["razao"] == max(x["razao"] for x in te["tubos"])
    assert {x["papel"] for x in TE.piores_por_papel(te)} == {"montante", "travessa", "diagonal"}
    assert AB.verificar(p, ["W"], tubos=False)["tubos_en"] is None
    with pytest.raises(ValueError, match="nenhum tubo"):
        TE.verificar(Projeto(tmp_path / "v.$2k", tmp_path / "t2", M.novo_modelo()), ["W"])


def test_tubos_na_janela_das_abracadeiras(j, tmp_path):  # noqa: F811
    """Botão Analisar abraçadeiras: log e tabela dos tubos pela equação (9), e o tubo de maior razão na vista; a
    ajuda do diálogo cabe (quebra de linha) e cita a equação (9) e o escorregamento (abraçadeiras que giram, 16/dez:
    a errata da (10) só vale para a abraçadeira rígida, fora do padrão)."""
    p, _ = _contrav(tmp_path)
    p.salvar(tmp_path / "c.$2k")
    j.abrir(str(tmp_path / "c.$2k"))
    j._em_segundo_plano = lambda func, fim, *a, **k: fim(func(*a, **k))
    vistos = {}

    def escolher(d):
        from PySide6.QtWidgets import QLabel
        ajuda = d.findChildren(QLabel)[0]
        vistos["ajuda"] = ajuda.text()
        vistos["quebra"] = ajuda.wordWrap()
        d.marcar(["W"])
        return True
    j.abracadeiras(escolher)
    assert vistos["quebra"] and "equação (9)" in vistos["ajuda"] and "escorregamento" in vistos["ajuda"]
    te = j.abrac_res["tubos_en"]
    assert te and any(t[0].startswith("Tubes") for t in j.tabelas_fadiga_icamento())
    j._dlg_tabelas.close()
    j.cb_combo.setCurrentText("W")
    j.desenhar()
    assert "abrac_tubo_en" in j.vista.actors and "abrac_tubo_en_rot-labels" in j.vista.actors
    j.mostrar_abracadeiras("ponto")
    j.desenhar()
    assert "abrac_tubo_en" not in j.vista.actors                          # modo ponto: só a conexão clicada


def test_referencia_com_os_tubos_do_modelo(tmp_path):
    from nucleo.referencia import html_topico
    p = _balanco(tmp_path)
    h = html_topico(EN.NOME, p)
    assert "Resistências de cálculo dos tubos do modelo" in h and "TUBO 48.3x3.2" in h and "exemplo" not in h
