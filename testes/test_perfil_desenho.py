"""Perfil DESENHADO (núcleo): esboço 2D com cotas de comando, contorno fechado/aberto, regiões com furo,
propriedades pelo polígono, seção com "Contorno"/"Desenho", gravar/abrir .$2k e Meus perfis."""
import math

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import perfil_3d as P3
from nucleo import perfil_desenho as D
from nucleo import perfil_desenho_secao as S


def _tubo(b=100.0, t=5.0):
    e = D.vazio()
    ext = D.retangulo(e, (0, 0), (b, b))
    inn = D.retangulo(e, (t, t), (b - t, b - t))
    return e, ext, inn


def test_tubo_quadrado_formula_fechada():
    e, *_ = _tubo()
    v = S.verificar(e)
    assert v["fechado"] and not v["soltas"] and v["regioes"] == 2 and v["escolhidas"]     # externo − interno
    s = S.secao("TQ", "A36", e)
    assert s["Area"] == pytest.approx(100 ** 2 - 90 ** 2)
    assert s["I33"] == pytest.approx((100 ** 4 - 90 ** 4) / 12) and s["I22"] == pytest.approx(s["I33"])
    assert s["S33Top"] == pytest.approx(s["I33"] / 50) and s["Z33"] == pytest.approx((100 ** 3 - 90 ** 3) / 4)
    am = 95 ** 2
    assert s["TorsConst"] == pytest.approx(4 * am ** 2 * 5 / 380, rel=0.01)        # Bredt
    assert s["Shape"] == "Box/Tube" and len(s["Contorno"]) == 2 and s["Desenho"]["linhas"]
    rs = P3.aneis(s)                                                        # vista 3D: forma real, centrada
    assert np.allclose(np.vstack(rs).min(axis=0), [-50, -50]) and len(rs) == 2


def test_anel_circular_com_tolerancia():
    e = D.vazio()
    D.circulo(e, (0, 0), 50)
    D.circulo(e, (0, 0), 40)
    s = S.secao("ANEL", "A36", e)
    assert s["Area"] == pytest.approx(math.pi / 4 * (100 ** 2 - 80 ** 2), rel=2e-3)
    assert s["I33"] == pytest.approx(math.pi / 64 * (100 ** 4 - 80 ** 4), rel=2e-3)


def test_contorno_aberto_aponta_as_pontas():
    e = D.vazio()
    D.linha(e, (0, 0), (100, 0))
    D.linha(e, (100, 0), (100, 50))
    D.linha(e, (100, 50), (0, 50))
    v = S.verificar(e)
    assert not v["fechado"] and len(v["soltas"]) == 2 and "ABERTO" in v["msg"]
    assert sorted(tuple(np.round(p, 6)) for p in v["soltas"]) == [(0.0, 0.0), (0.0, 50.0)]
    with pytest.raises(ValueError, match="ABERTO"):
        S.secao("X", "A36", e)
    D.linha(e, (0, 50), (0, 0))                                             # fechou
    assert S.verificar(e)["fechado"] and S.secao("X", "A36", e)["Area"] == pytest.approx(5000)


def test_regiao_escolhida_com_clique():
    e, *_ = _tubo()
    sel = S.alternar(e, (50, 50))                       # miolo entra: seção cheia
    assert len(sel) == 2
    assert S.secao("C", "A36", e)["Area"] == pytest.approx(100 ** 2)
    S.alternar(e, (2, 50))                              # parede sai: só o miolo
    assert S.secao("C", "A36", e)["Area"] == pytest.approx(90 ** 2)


def test_cota_de_comando_move_o_desenho():
    e, ext, inn = _tubo()
    D.cotar(e, [ext[0]])                                # largura externa 100
    D.mudar_cota(e, 0, 120)
    assert D.valor_cota(e, "comprimento", [ext[0]]) == pytest.approx(120)
    assert D.valor_cota(e, "comprimento", [ext[2]]) == pytest.approx(120)          # retângulo continua retângulo
    D.cotar(e, [inn[3], ext[3]])                        # parede esquerda (distância entre linhas paralelas)
    D.mudar_cota(e, 1, 10)
    assert D.valor_cota(e, "distancia_linhas", [inn[3], ext[3]]) == pytest.approx(10)
    assert e["cotas"][0]["valor"] == 120 and D.texto_cota(e["cotas"][0]) == "120"
    D.cotar(e, [ext[1]], 120)
    with pytest.raises(ValueError):
        D.cotar(e, [ext[3]], 50)                        # conflita com as outras (lado esquerdo = direito)
    assert len(e["cotas"]) == 3                         # nada mudou


def test_apagar_e_arco():
    e = D.vazio()
    ls = D.retangulo(e, (0, 0), (100, 50))
    D.cotar(e, [ls[0]])
    D.apagar(e, ls[0])
    assert len(e["linhas"]) == 3 and not e["cotas"] and len(S.pontas_soltas(e)) == 2
    e = D.vazio()                                        # meio disco: arco + diâmetro
    D.arco(e, (0, 0), (50, 0), (-50, 0))
    D.linha(e, (-50, 0), (50, 0))
    s = S.secao("MD", "A36", e)
    assert s["Area"] == pytest.approx(math.pi * 50 ** 2 / 2, rel=2e-3)
    assert D.tipo_cota(e, [D.entidades(e)[1]]) == "raio"


def test_exportar_importar_e_gravar_s2k(tmp_path):
    e, ext, _ = _tubo()
    D.cotar(e, [ext[0]])
    S.alternar(e, (2, 50))                                   # escolha explícita (parede)
    e2 = D.importar(D.exportar(e))
    assert D.exportar(e2) == D.exportar(e)
    D.mudar_cota(e2, 0, 110)                                 # o esboço reaberto continua editável
    assert D.valor_cota(e2, "comprimento", [ext[2]]) == pytest.approx(110)
    m = M.novo_modelo()
    s = S.secao("TQ-DES", "A36", e)
    m.secoes["TQ-DES"] = s
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 2000, 0, 0)
    M.adicionar_barra(m, a, b, "TQ-DES")
    out = M.secao_para_sap("TQ-DES", s)
    assert "Desenho" not in out and "Contorno" not in out
    arq = tmp_path / "des.$2k"
    M.escrever_s2k(m, arq)
    from nucleo.projeto import Projeto
    s2 = Projeto.abrir(arq).sap.secoes["TQ-DES"]
    assert s2["Desenho"] == s["Desenho"] and s2["Area"] == pytest.approx(s["Area"])
    assert S.secao("TQ-DES", "A36", D.importar(s2["Desenho"]))["Area"] == pytest.approx(1900)


def test_meus_perfis_desenhado(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_CONFIG", str(tmp_path / "cfg.ini"))
    from nucleo import perfis_usuario as PU
    M.catalogo.cache_clear()
    try:
        e, *_ = _tubo()
        ent = PU.salvar_desenho("TQ-MEU", e)
        assert ent["familia"] == "Desenhado (Meus perfis)" and ent["forma"] == "G"
        s = M.secao_catalogo("TQ-MEU", "A36")
        assert s["Area"] == pytest.approx(1900) and s["Desenho"] and s["Contorno"]
        assert PU.remover("TQ-MEU")
    finally:
        M.catalogo.cache_clear()
