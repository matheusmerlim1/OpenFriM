"""Setas das cargas de área (pedido de 23/dez: "selecionei a área e não mostrou a seta indicando para onde é
aplicada a força dessa área"): grade de setas como no SAP2000, na direção da carga (−Z, +X, normal à área), mais
setas em área maior, num ator de glifo por cor; aparecem na vista Cargas, com a área escolhida na árvore e na
prévia do PM Carga de área — e o rótulo kN/m² continua."""
import numpy as np

from nucleo import areas as AR
from nucleo.sap.modelo_sap import Padrao
from interface.janela import setas_area as SA
from testes import test_chapas as _TC
from testes.test_carga_area_botao import _patamar

app, j = _TC.app, _TC.j                                              # fixtures da janela

QUAD = np.array([[0, 0, 0], [2000, 0, 0], [2000, 1000, 0], [0, 1000, 0]], float)


def test_grade_aponta_para_menos_z_com_a_ponta_na_area():
    caudas, vet = SA.grade(QUAD, (0, 0, -1), 100.0, 5000.0)
    assert len(caudas) > 4
    u = vet / np.linalg.norm(vet, axis=1)[:, None]
    assert np.allclose(u, [0, 0, -1])
    assert np.allclose((caudas + vet)[:, 2], 0.0)                 # a ponta encosta na área
    assert np.all(caudas[:, 2] > 0)                                # a seta vem de cima


def test_grade_mais_x_e_normal_a_area():
    _, vet = SA.grade(QUAD, (1, 0, 0), 100.0, 5000.0)
    assert np.allclose(vet / 100.0, [1, 0, 0])
    inclinada = np.array([[0, 0, 0], [1000, 0, 0], [1000, 1000, 1000], [0, 1000, 1000]], float)
    n = AR.plano(inclinada)[3]
    _, vet = SA.grade(inclinada, n, 50.0, 5000.0)
    assert np.allclose(vet / 50.0, n) and abs(n[2]) < 1 and abs(n[1]) > 0.5


def test_mais_setas_em_area_maior_e_sem_seta_no_furo():
    peq = len(SA.pontos(QUAD * 0.5, 8000.0))
    gr = len(SA.pontos(QUAD * 2.0, 8000.0))
    assert gr > peq >= 1
    furo = [np.array([[500, 200, 0], [1500, 200, 0], [1500, 800, 0], [500, 800, 0]], float)]
    X = SA.pontos(QUAD, 4000.0, furo)
    assert len(X) < len(SA.pontos(QUAD, 4000.0))
    assert not np.any((X[:, 0] > 500) & (X[:, 0] < 1500) & (X[:, 1] > 200) & (X[:, 1] < 800))


def test_carga_area_normal_vira_o_eixo_3():
    from nucleo import modelador as MD
    from nucleo.edicao.areas import carga_area
    from nucleo.projeto import Projeto
    import tempfile
    m = Projeto.novo(tempfile.mkdtemp()).sap
    ns = [MD.adicionar_no(m, *p) for p in [(0, 0, 0), (1000, 0, 0), (1000, 0, 1000), (0, 0, 1000)]]
    MD.definir_secao_area(m, "C", "carga")
    k = MD.adicionar_area(m, ns, "C")
    m.padroes["W"] = Padrao("W")
    carga_area(m, "W", k, AR.NORMAL, 1e-3)
    assert np.allclose(m.padroes["W"].areas[0].direcao, AR.plano(AR.cantos(m, k))[3])
    assert AR.NORMAL in AR.OPCOES_DIRECAO


def _area_com_carga(j, direcao="Gravidade (−Z)"):
    from nucleo import modelador as MD
    from nucleo.edicao.areas import carga_area
    m = j.proj.sap
    ns = [MD.adicionar_no(m, *p) for p in [(0, 0, 2500), (2500, 0, 2500), (2500, 3000, 2500), (0, 3000, 2500)]]
    from nucleo.edicao.secoes import secao_para
    sec = secao_para(m, "W200X26.6", "A36")
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        MD.adicionar_barra(m, ns[a], ns[b], sec)
    MD.definir_secao_area(m, "C", "carga")
    k = MD.adicionar_area(m, ns, "C")
    m.padroes["SC"] = Padrao("SC", tipo="Live")
    carga_area(m, "SC", k, direcao, 2e-3)
    j._lista_combos()                                                # o padrão novo entra na caixa de combinação
    return m, k


def _setas(j, nome="setas_area"):
    ks = [k for k in j.vista.actors if k.startswith(nome + "_") and "hastes" not in k]
    return sum(j.vista.actors[k].GetMapper().GetInput().GetNumberOfPoints() for k in ks), ks


def test_vista_cargas_desenha_as_setas_e_o_rotulo(j, monkeypatch):
    m, k = _area_com_carga(j)
    textos = []
    orig = j._rotulos
    monkeypatch.setattr(j, "_rotulos", lambda pl, p, t, *a, **kw: (textos.extend(t), orig(pl, p, t, *a, **kw)))
    j.cb_combo.setCurrentText("SC")
    j.cb_vista.setCurrentText("Cargas")
    j.desenhar()
    n, ks = _setas(j)
    assert n > 0 and len(ks) == 1                                    # um glifo para todas as setas da cor
    assert any("2,00 kN/m²" in t for t in textos)                    # o valor continua escrito


def test_escolher_a_carga_ou_a_area_na_arvore_mostra_as_setas(j):
    m, k = _area_com_carga(j, "+X")
    j._arvore_escolheu(("carga_area", "SC", 0))
    assert j.cb_vista.currentText() == "Cargas" and _setas(j)[0] > 0
    assert any(SA.COR_DESTAQUE in str(x) for x in [SA.itens_de(m, [("SC", 1.0)], j.destaque)[0][3]])
    j.cb_vista.setCurrentText("Modelo (seções)")
    j._arvore_escolheu(("area", k))
    assert _setas(j)[0] > 0
    d = SA.da_area(m, k)[0][1]
    assert np.allclose(d, [1, 0, 0])


def test_cor_do_padrao_usa_a_escolhida_se_houver(j):
    m, _ = _area_com_carga(j)
    assert SA.cor_do_padrao(m, "SC").startswith("#")
    m.padroes["SC"].cor = "#1e88e5"
    assert SA.cor_do_padrao(m, "SC") == "#1e88e5"


def test_previa_do_pm_carga_de_area_acompanha_valor_e_direcao(j, monkeypatch):
    _patamar(j, monkeypatch)
    j.esb.abrir_carga_area()
    for k in range(5):
        j.esb.clique_chapa(k, -1)
    j.desenhar()
    n, ks = _setas(j, "chapa_previa_setas")
    assert n > 0
    pch = j.esb.pch
    pch.cb_dir.setCurrentIndex(pch.cb_dir.findData("+X"))
    j.desenhar()
    dados = j.vista.actors["chapa_previa_setas_hastes_0"].GetMapper().GetInput()
    P = np.array([dados.GetPoint(i) for i in range(dados.GetNumberOfPoints())])
    h = len(P) // 2
    d = P[h:] - P[:h]
    assert np.allclose(d[:, 1:], 0.0, atol=1e-6) and np.all(d[:, 0] > 0)
    pch.g_carga.setChecked(False)
    j.desenhar()
    assert _setas(j, "chapa_previa_setas")[0] == 0
