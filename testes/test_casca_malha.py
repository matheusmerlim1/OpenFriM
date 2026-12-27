"""Ver malha (27/dez, nucleo/casca_malha): contagem de nós/elementos da malha de análise (cascas e barras) e qualidade
dos elementos de casca (razão de aspecto, jacobiano)."""
import numpy as np
import pytest

from nucleo import casca_malha as CM


def test_qualidade_quadrado_retangulo_trapezio_triangulo():
    P = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [3, 0, 0], [3, 1, 0], [0.9, 0.9, 0], [0.5, 0.866, 0]],
                 float)
    quads = np.array([[0, 1, 2, 3], [0, 4, 5, 3], [0, 1, 6, 3], [0, 1, 7, 7]])
    ar, jac = CM.qualidade(P, quads)
    assert ar[0] == pytest.approx(1.0) and jac[0] == pytest.approx(1.0)
    assert ar[1] == pytest.approx(3.0) and jac[1] == pytest.approx(1.0)
    assert jac[2] < 1.0
    assert ar[3] == pytest.approx(1.0, rel=1e-3) and jac[3] == 1.0
    dobrado = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)      # "gravata": inválido
    assert CM.qualidade(dobrado, np.array([[0, 1, 2, 3]]))[1][0] <= 0


def test_dados_laje_sobre_vigas(tmp_path):
    from nucleo import modelador as MD
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.edicao.secoes import secao_para
    from nucleo.projeto import Projeto
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    c = [MD.adicionar_no(m, x, y, 0.0) for x, y in ((0, 0), (2000, 0), (2000, 2000), (0, 2000))]
    for a, b in zip(c, c[1:] + c[:1]):
        MD.adicionar_barra(m, a, b, sec)
    for k in c:
        MD.definir_apoio(m, k, (True,) * 6)
    MD.definir_secao_area(m, "CH", "casca", "A36", 8.0)
    m.malha_area = 500.0
    MD.adicionar_area(m, c, "CH")
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "l.$2k"), tmp_path / "t")
    d = CM.dados(pj, pj.combos[0])
    assert d["n_cascas"] == 16 and d["n_nos_casca"] == 25
    assert d["n_barras"] == 16 and d["n_nos_barra"] == 16 and len(d["juntas"]) == 4   # borda partida nos nós da laje
    assert d["n_nos"] == 25 and d["ruins"] == 0
    txt = CM.resumo(d)
    assert "16 elementos, 25 nós" in txt and "4 de junta, 12 intermediários" in txt
