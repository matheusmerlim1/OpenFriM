"""Figura de utilização (pedido de 09/dez: saída dos resultados como nas memórias — barras coloridas pela faixa de U,
valor na barra, apoios em triângulo, pilar como círculo, barra de cores em faixas e legenda)."""
import numpy as np
import pytest

pytest.importorskip("matplotlib")

from nucleo import figura_razao as F  # noqa: E402
from nucleo import modelador as M  # noqa: E402


def _plataforma():
    """Planta com vigas no nível 0 e dois pilares descendo (viram ponto na planta), apoiados embaixo."""
    m = M.novo_modelo()
    m.secoes["W"] = {"forma": "I"}
    n = lambda *p: M.adicionar_no(m, *p)  # noqa: E731
    pts = [n(0, 0, 0), n(3000, 0, 0), n(6000, 0, 0), n(6000, 2000, 0), n(0, 2000, 0)]
    vigas = [M.adicionar_barra(m, pts[k], pts[k + 1], "W") for k in range(4)] + \
        [M.adicionar_barra(m, pts[4], pts[0], "W")]
    b1, b2 = n(0, 0, -3000), n(6000, 0, -3000)
    pil = [M.adicionar_barra(m, b1, pts[0], "W"), M.adicionar_barra(m, b2, pts[2], "W")]
    m.restricoes[b1] = (True,) * 6
    m.restricoes[b2] = (True, True, True, False, False, False)
    U = dict(zip(vigas, [0.11, 0.41, 0.65, 0.95, 1.2])) | dict(zip(pil, [0.54, 0.23]))
    return m, U, vigas, pil


def test_faixas_e_texto():
    assert [F.cor_faixa(u) for u in (0, 0.5, 0.51, 0.7, 0.85, 1.0, 1.01)] == \
        [F.CORES[0], F.CORES[0], F.CORES[1], F.CORES[1], F.CORES[2], F.CORES[3], F.CORES[4]]
    assert F.br(0.654) == "0,65" and F.br(1.0, 1) == "1,0"
    assert F.texto_combos(["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8"]) == "das combinações C1 a C8"
    assert F.texto_combos(["C1", "C2"]) == "das combinações C1 e C2"
    assert F.texto_combos(["C1"]) == "da combinação C1"


def test_plano_automatico_e_rotulos():
    m, U, _, _ = _plataforma()
    assert F.plano_automatico(m) == "XY"                                       # espacial: planta
    m2 = M.novo_modelo()
    m2.secoes["W"] = {"forma": "I"}
    a, b, c = M.adicionar_no(m2, 0, 0, 0), M.adicionar_no(m2, 0, 0, 3000), M.adicionar_no(m2, 4000, 0, 3000)
    M.adicionar_barra(m2, a, b, "W"), M.adicionar_barra(m2, b, c, "W")
    assert F.plano_automatico(m2) == "XZ"                                      # pórtico plano: a elevação dele
    itens = [((0, 0), 0.2, "a"), ((0.1, 0), 0.9, "b"), ((5, 5), 0.1, "c")]
    assert [t for _, _, t in F._rotulos_sem_sobrepor(itens, 1.0)] == ["b", "c"]   # fica o maior U


def test_vista_desenha_barras_pilares_e_apoios():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    m, U, vigas, pil = _plataforma()
    fig, ax = plt.subplots()
    F._desenhar_vista(ax, m, U, None, "XY", "Planta", 9)
    linhas = ax.get_lines()
    assert len(linhas) == len(vigas)                                         # pilares não viram linha
    cores = {matplotlib.colors.to_hex(l.get_color()) for l in linhas}
    assert cores == {F.CORES[0], F.CORES[1], F.CORES[3], F.CORES[4]}
    textos = [t.get_text() for t in ax.texts]
    assert "1,20" in textos and "pilar 0,54" in textos and "0,95" in textos
    coll = ax.collections                                                    # pilares (círculos) + apoios (triângulos)
    assert len(coll) == 2 and len(coll[-1].get_offsets()) == 2
    plt.close(fig)


def test_figura_grava_png(tmp_path):
    m, U, _, _ = _plataforma()
    arq = F.figura_utilizacao(m, U, tmp_path / "u.png", combos=["C1", "C2", "C3", "C4"], dpi=60)
    assert arq.exists() and arq.stat().st_size > 5000
    arq2 = F.figura_utilizacao(m, U, tmp_path / "u2.png", dpi=60,
                               vistas=[{"titulo": "Geral", "barras": None},
                                       {"titulo": "Detalhe", "barras": list(U)[:3]},
                                       {"titulo": "Elevação", "barras": None, "plano": "XZ"}])
    assert arq2.exists()


def test_regiao_mais_solicitada():
    m, U, _, _ = _plataforma()
    assert F.regiao_mais_solicitada(m, U) is None                           # modelo pequeno: só a vista geral
    det = F.regiao_mais_solicitada(m, U, fracao=0.4, minimo=1)
    f_max = max(U, key=U.get)
    assert det is not None and f_max in det and len(det) < len(m.barras)


def test_detalhe_por_caixa_grupo_barras_e_maior_u():
    m, U, vigas, pil = _plataforma()
    assert set(F.barras_na_caixa(m, "XY", -1, 3001, -1, 1)) == {vigas[0], pil[0]}   # o pilar em planta é um ponto
    assert set(F.barras_na_caixa(m, "XZ", -1, 6001, -3001, 1)) >= set(pil)       # elevação pega os pilares
    m.grupos["Bombordo"] = [vigas[1], vigas[2], 999]
    assert F.barras_do_grupo(m, "Bombordo") == [vigas[1], vigas[2]]               # barra que não existe sai
    d = F.vista_detalhe(m, U, {"tipo": "grupo", "grupo": "Bombordo", "titulo": "Detalhe – plataforma de bombordo"})
    assert d == {"titulo": "Detalhe – plataforma de bombordo", "barras": [vigas[1], vigas[2]]}
    assert F.vista_detalhe(m, U, {"tipo": "caixa", "caixa": [9e5, 9e5 + 1, 0, 1], "plano": "XY"}) is None
    assert F.vista_detalhe(m, U, {"tipo": "barras", "barras": [vigas[3]]})["barras"] == [vigas[3]]
    assert max(U, key=U.get) in F.vista_detalhe(m, U, {"tipo": "maior_u", "fracao": 0.4})["barras"]
    with pytest.raises(ValueError):
        F.vista_detalhe(m, U, {"tipo": "?"})
