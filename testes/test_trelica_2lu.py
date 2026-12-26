"""Treliça: 2 cantoneiras soldadas pelas pontas formando um U ("2LU", pedido de 18/dez — foto de treliça real com
montantes/diagonais assim): nome paramétrico e canônico, propriedades conferidas à mão (A, centroide, I33, I22) e
iguais às do U de alma 2b, contorno das 2 cantoneiras (vista 3D), seção no modelo gravada e reaberta, orientação e
inserção iguais às do U, análise + AISC, e o tipo próprio no seletor de perfil (interface)."""
import numpy as np
import pytest

from interface import seletor_grupos as G
from interface.seletor_perfil import SeletorPerfil
from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import perfis_sw as PS
from nucleo import trelica3d as T3
from nucleo import trelica_perfis as TP
from nucleo.perfil_3d import solido
from nucleo.projeto import Projeto
from testes.test_chapas import app  # noqa: F401
from testes.test_trelica_perfis import _rodar

U3 = 'U 3"x1.1/2"x1/8"'
L2U = '2LU 1.1/2"x1/8"'


def test_nome_parametrico_e_canonico():
    assert TP.canonico(L2U) == TP.canonico("2LU 38,1 × 38,1 × 3,175") == "2LU 38.1x38.1x3.175"
    assert TP.canonico('2lu 2"x1.1/2"x3/16"') == "2LU 50.8x38.1x4.762"          # d (mesa) × b (aba na alma) × t
    fam, v = TP.parametrico(L2U)
    assert fam == "2LU" and v == pytest.approx({"d": 38.1, "bf": 38.1, "t": 3.175})
    assert TP.parametrico("2LU 50x40x5x2") is None and TP.parametrico("2LU 50") is None
    assert TP.canonico('2L 1.1/2"x1/8"+8') == "2L 38.1x38.1x3.175+8"            # 2L e U continuam iguais
    assert TP.canonico(U3) == "U 76.2x38.1x3.175"
    assert TP.forma(None, L2U) == "Channel" and "2LU" in TP.FAMILIAS and L2U in TP.EXEMPLOS
    with pytest.raises(ValueError, match="2LU"):
        TP.secao_parametrica("2LU 50x5x5", "A36")


def test_propriedades_a_mao_e_iguais_ao_U_de_alma_2b():
    """2LU 50 × 40 × 5: U de alma 2b = 80 (eixo 2) e mesas d = 50 (eixo 3). A = 2·(d + b − t)·t = 850; centroide a
    15,735 mm do dorso; I33 = alma 5·80³/12 + 2 mesas (45·5³/12 + 225·37,5²); I22 por Steiner."""
    s = TP.secao_dict(None, "2LU 50x40x5")
    assert s["Shape"] == "Channel" and (s["t3"], s["t2"], s["tf"], s["tw"]) == (80, 50, 5, 5)
    assert s["Area"] == pytest.approx(2 * (50 + 40 - 5) * 5) == 850
    xc = (400 * 2.5 + 450 * 27.5) / 850
    I33 = 5 * 80 ** 3 / 12 + 2 * (45 * 5 ** 3 / 12 + 225 * 37.5 ** 2)
    I22 = 80 * 5 ** 3 / 12 + 400 * (xc - 2.5) ** 2 + 2 * (5 * 45 ** 3 / 12 + 225 * (27.5 - xc) ** 2)
    assert s["I33"] == pytest.approx(I33, rel=1e-9) and s["I22"] == pytest.approx(I22, rel=1e-9)
    assert s["S22Left"] == pytest.approx(I22 / xc, rel=1e-6)                      # dorso
    assert s["S22Right"] == pytest.approx(I22 / (50 - xc), rel=1e-6)              # pontas das mesas
    assert 0 < s["TorsConst"] < (2 * 50 + 70) * 5 ** 3 / 3 and s["Cw"] > 0       # U aberto (placas)
    p = PS.propriedades([np.asarray(a, float) for a in s["Contorno"]])           # pelo contorno das 2 cantoneiras
    assert p["A"] == pytest.approx(850) and p["I33"] == pytest.approx(I33) and p["I22"] == pytest.approx(I22)
    assert p["cx"] == pytest.approx(-25 + xc) and p["cy"] == pytest.approx(0, abs=1e-9)
    u = TP.secao_dict(None, "U 80x50x5")                                          # mesmo U de chapa dobrada
    for k in ("Area", "I33", "I22", "TorsConst", "Cw", "Z33", "Z22", "S33Top", "S22Left", "AS2", "AS3"):
        assert s[k] == pytest.approx(u[k]), k
    assert "Editado" not in s and s["Perfil"] == "2LU 50x40x5"


def test_contorno_sao_duas_cantoneiras_soldadas_pelas_pontas():
    s = TP.secao_dict(None, "2LU 50x40x5")
    a, b = (np.asarray(r, float) for r in s["Contorno"])
    for r in (a, b):
        assert PS.area_assinada(r) > 0                                            # anti-horário, cada uma uma L
        assert abs(PS.area_assinada(r)) == pytest.approx((50 + 40 - 5) * 5)
        assert np.ptp(r[:, 0]) == pytest.approx(50) and np.ptp(r[:, 1]) == pytest.approx(40)
    assert a[:, 1].max() == pytest.approx(0) and b[:, 1].min() == pytest.approx(0)  # a solda no meio da alma
    assert np.vstack([a, b])[:, 0].min() == pytest.approx(-25)                    # dorso em −3, abas para +3
    assert not any(str(x) == "-0.0" for r in s["Contorno"] for p in r for x in p)


def _nova(**par):
    m = M.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (3000, 0, 0))
    return m, T3.nova(m, "linha", [ln["id"]], painel=500.0, padrao="warren_m", pontas="nenhuma", **par)


@pytest.mark.parametrize("insercao", ["eixo", "vertice"])
def test_orientacao_e_insercao_iguais_as_do_U(insercao):
    """Banzos em U 3" e montantes/diagonais em 2LU 1 1/2" × 1/8" (a foto): cada barra com o ângulo e o ponto de
    inserção que um U de alma 76,2 teria; o sólido 3D tem as 2 cantoneiras."""
    par = dict(tubos=2, h0=300.0, p_banzo=U3, i_montante=insercao, i_diagonal=insercao)
    m1, t1 = _nova(p_montante=L2U, p_diagonal=L2U, **par)
    m2, t2 = _nova(p_montante=U3, p_diagonal=U3, **par)
    assert t1["p_montante"] == "2LU 38.1x38.1x3.175"
    assert {m1.barras[f]["secao"] for f in t1["barras"]} == {"U 76.2x38.1x3.175", "2LU 38.1x38.1x3.175"}
    assert len(t1["barras"]) == len(t2["barras"])
    for f1, f2 in zip(t1["barras"], t2["barras"]):
        b1, b2 = m1.barras[f1], m2.barras[f2]
        assert b1.get("ang", 0) == pytest.approx(b2.get("ang", 0))
        assert b1.get("cardinal", 10) == b2.get("cardinal", 10)
    lu = [f for f in t1["barras"] if m1.barras[f]["secao"].startswith("2LU")]
    assert lu and all(m1.barras[f]["cardinal"] == (6 if insercao == "vertice" else 10) for f in lu)
    rs, _ = solido(m1, lu[0])
    f2 = t2["barras"][t1["barras"].index(lu[0])]
    rs2, _ = solido(m2, f2)
    assert len(rs) == 2 and len(rs2) == 1
    caixa = lambda r: (np.vstack(r).min(axis=0), np.vstack(r).max(axis=0))       # noqa: E731
    assert np.allclose(caixa(rs), caixa(rs2), atol=1e-6)                          # mesma posição no espaço


def test_gravar_reabrir_e_aisc(tmp_path):
    m, t = _nova(tubos=2, h0=300.0, p_banzo=U3, p_montante=L2U, p_diagonal=L2U)
    arq = tmp_path / "trel.$2k"
    M.escrever_s2k(m, arq)
    sap = Projeto.abrir(arq).sap
    assert S.esboco_do_modelo(sap)["trelicas"][0]["p_diagonal"] == t["p_diagonal"]
    s1, s2 = m.secoes["2LU 38.1x38.1x3.175"], sap.secoes["2LU 38.1x38.1x3.175"]
    assert s2["Shape"] == "Channel" and np.allclose(s2["Contorno"], s1["Contorno"])
    assert s2["Area"] == pytest.approx(s1["Area"]) and s2["I22"] == pytest.approx(s1["I22"], rel=1e-4)
    m, t, p, u = _rodar(tmp_path, tubos=2, h0=300.0, p_banzo=U3, p_montante=L2U, p_diagonal=L2U)
    assert 0.05 < u < 3.0
    res = p.verificar_aisc("1a", motor="interno")
    assert set(res) == set(m.barras) and all(0 <= r["razao"] < 1 for r in res.values())


def test_seletor_tem_o_tipo_2lu(app):  # noqa: F811
    g = G.grupos_por_tipo()
    assert list(g)[:5] == [G.TUBO, G.CAIXAO, G.L, G.L2, G.L2U]
    ns = g[G.L2U][G.PARAM]
    assert L2U in ns and all(n.startswith("2LU ") for n in ns)
    assert all(n.startswith("2L ") for n in g[G.L2][G.PARAM])                     # 2L não pega os 2LU
    d = [TP.parametrico(n)[1]["d"] for n in ns]
    assert d == sorted(d)

    class Mod:
        secoes = {"2LU 38.1x38.1x3.175": TP.secao_dict(None, "2LU 38.1x38.1x3.175"),
                  "U 76.2x38.1x3.175": TP.secao_dict(None, U3)}
    gm = G.grupos_por_tipo(Mod())
    assert gm[G.L2U][G.NO_MODELO] == ["2LU 38.1x38.1x3.175"] and gm[G.U][G.NO_MODELO] == ["U 76.2x38.1x3.175"]
    sel = SeletorPerfil(gm)
    sel.setText("2LU 38.1x38.1x3.175")
    assert (sel.cb_grupo.currentText(), sel.cb_sub.currentText()) == (G.L2U, G.PARAM)
    sel.setText('2LU 3"x1/4"')                                                    # digitado fora da lista
    assert sel.cb_grupo.currentText() == G.L2U


def test_solido_2l_no_eixo_nao_vai_ao_infinito():
    """Regressão (18/dez): na 2L e na 2LU os 2 anéis são peças, não externo + furo — o centroide da seção (inserção
    no eixo, a padrão) dividia por área zero e o sólido ia para x ≈ 1e17. Tubo/caixão continuam com furo. 2L com as
    abas horizontais em cima (+2, como o SAP2000; erros-10)."""
    from nucleo.perfil_3d import aneis, centroide_secao
    for nome, c in (("2L 38.1x38.1x3.175+8", (0, 8.3516)), ("2LU 50x40x5", (-25 + 13375 / 850, 0)),
                    ("SHS 50x3", (0, 0)), ("TUBO 48.3x3.2", (0, 0))):
        assert centroide_secao(aneis(TP.secao_dict(None, nome))) == pytest.approx(c, abs=1e-3), nome
    m, t = _nova(tubos=2, h0=300.0, p_banzo=U3, p_montante='2L 1.1/2"x1/8"', p_diagonal=L2U)
    for f in t["barras"]:
        rs, _ = solido(m, f)
        assert np.abs(np.vstack(rs)).max() < 4000, m.barras[f]["secao"]
