"""Perfil em 3D e alinhamento do membro estrutural (ponto de inserção + rotação), árvore do modelo (FeatureManager)."""
import numpy as np
import pytest

from nucleo import arvore_modelo as A
from nucleo import esboco as S
from nucleo import esboco_geo as G
from nucleo import modelador as M
from nucleo import perfil_3d as P
from nucleo.conversor_sap import _offset_cardinal

PL = S.plano_base("XZ")


def _viga(cardinal=10, ang=0.0, perfil="W250X32.7"):
    m = M.novo_modelo()
    m.secoes[perfil] = M.secao_catalogo(perfil, "A36")
    i, j = M.adicionar_no(m, 0, 0, 3000), M.adicionar_no(m, 4000, 0, 3000)
    f = M.adicionar_barra(m, i, j, perfil)
    m.barras[f]["cardinal"], m.barras[f]["ang"] = cardinal, ang
    return m, f


@pytest.mark.parametrize("forma,n", [("I/Wide Flange", 12), ("Channel", 8), ("Angle", 6), ("Tee", 8),
                                     ("Box/Tube", 4), ("Rectangular", 4)])
def test_contornos_por_forma(forma, n):
    rs = P.aneis({"Shape": forma, "t3": 200, "t2": 100, "tf": 10, "tw": 6})
    assert len(rs[0]) == n
    tudo = np.vstack(rs)
    assert np.allclose(tudo.max(axis=0) - tudo.min(axis=0), (100, 200))   # caixa b × d
    assert len(P.aneis({"Shape": "Pipe", "t3": 100, "tw": 5})) == 2       # tubo: externo + furo
    assert len(P.aneis({"Area": 400})) == 1                               # só propriedades: quadrado equivalente


@pytest.mark.parametrize("cardinal", list(range(1, 12)))
def test_posicao_igual_a_da_analise(cardinal):
    """O desenho tem de bater com o deslocamento que a análise usa (nó → centroide), em todos os pontos."""
    m, f = _viga(cardinal, ang=30.0)
    b = m.barras[f]
    e1, e2, e3 = m.eixos(f)
    s = m.secoes[b["secao"]]
    centro_analise = m.juntas[b["i"]] + _offset_cardinal(cardinal, s, e2, e3)
    rs, _ = P.solido(m, f)
    tudo = np.vstack(rs)
    centro_desenho = (tudo.min(axis=0) + tudo.max(axis=0)) / 2          # I duplamente simétrico: caixa = centroide
    assert np.allclose(centro_desenho, centro_analise, atol=1e-6)


def test_topo_meio_encosta_a_mesa_na_linha():
    m, f = _viga(8)
    rs, vet = P.solido(m, f)
    assert rs[0][:, 2].max() == pytest.approx(3000) and np.allclose(vet, (4000, 0, 0))
    m, f = _viga(2)
    assert P.solido(m, f)[0][0][:, 2].min() == pytest.approx(3000)


def test_eixos_iguais_aos_do_modelo_com_rotacao():
    for ang in (0, 30, 90, 180):
        m, f = _viga(10, ang)
        b = m.barras[f]
        assert all(np.allclose(x, y) for x, y in zip(m.eixos(f), P.eixos_barra(m.juntas[b["i"]], m.juntas[b["j"]], ang)))
    x1, e2, _ = P.eixos_barra((0, 0, 0), (0, 0, 3000))                  # pilar: eixo 2 = +X
    assert np.allclose(e2, (1, 0, 0))


def test_membro_estrutural_com_ponto_de_insercao_e_rotacao(tmp_path):
    from nucleo.conversor_sap import ler_sap
    m = M.novo_modelo()
    G.linha(m, PL, (0, 3000), (4000, 3000))
    G.linha(m, PL, (0, 0), (0, 3000))
    r = S.membro_estrutural(m, [0], "W250X32.7", cardinal=8, ang=90)
    assert all(m.barras[f]["cardinal"] == 8 and m.barras[f]["ang"] == 90 for f in r["novas"])
    r2 = S.membro_estrutural(m, [0, 1], "W250X32.7", cardinal=2)          # editar: troca o alinhamento da viga
    assert all(m.barras[f]["cardinal"] == 2 for f in r2["trocadas"]) and m.barras[r2["trocadas"][0]]["ang"] == 90
    assert S.barras_das_linhas(m, [0]) == r["novas"]
    with pytest.raises(ValueError, match="inserção"):
        S.alinhar_barras(m, r["novas"], cardinal=12)
    m2 = ler_sap(M.escrever_s2k(m, tmp_path / "a.$2k"))                  # ida e volta no .$2k do SAP2000
    assert sorted((b["cardinal"], b.get("ang", 0.0)) for b in m2.barras.values()) == \
        sorted((b["cardinal"], b.get("ang", 0.0)) for b in m.barras.values())


def test_arco_vira_membro_alinhado():
    m = M.novo_modelo()
    G.arco_centro(m, PL, (0, 0), (3000, 0), (0, 3000))
    novas = G.membro_arcos(m, [0], "W250X32.7", cardinal=8, ang=0)
    assert novas and all(m.barras[f]["cardinal"] == 8 for f in novas)


def test_arvore_planos_linhas_e_membros():
    m = M.novo_modelo()
    G.linha(m, PL, (0, 0), (4000, 0))
    G.linha(m, PL, (0, 0), (0, 3000), centro=True)
    G.circulo(m, PL, (2000, 1500), (2300, 1500))
    G.linha(m, S.plano_base("XY"), (0, 0), (0, 2000))
    S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (100, 200, 300), S.ESBOCO_3D)
    planos = dict((p.nome, ents) for p, ents in A.planos_com_esboco(m))
    xz = planos["Plano XZ (Y = 0)"]
    assert len(xz["linhas"]) == 2 and len(xz["arcos"]) == 1
    assert len(planos["Plano XY (Z = 0)"]["linhas"]) == 1 and A.linhas_3d(m) == [3]   # cada linha no seu esboço
    S.nova_linha(S.esboco_do_modelo(m), (0, 0, 500), (900, 0, 500), "")                   # sem plano: pela geometria
    assert len(dict((p.nome, e) for p, e in A.planos_com_esboco(m))["Plano XZ (Y = 0)"]["linhas"]) == 3
    assert A.resumo(xz) == "2 linha(s), 1 arco(s)"
    assert "linha de centro" in A.texto_linha(S.esboco_do_modelo(m)["linhas"][1])
    S.membro_estrutural(m, [0], "W250X32.7", cardinal=8)
    gm = A.grupos_membros(m)
    (ch, fs), = gm.items()
    assert ch == ("W250X32.7", 8, 0.0)
    assert "Topo (meio)" in A.texto_membro(m, ch, fs) and "4.00 m" in A.texto_membro(m, ch, fs)


def test_todos_os_pontos_de_insercao_tem_nome():
    assert sorted(M.INSERCAO.values()) == list(range(1, 12))
    assert M.NOME_INSERCAO[8] == "Topo (meio)"
