"""Chamada termina na peça que nomeia e a seta da solda não atravessa peça (29/dez, coordenador, detalhe B do EC:
o "Item 4" (tubo vertical) apontava a borda de cima do tubo HORIZONTAL, o "Item 2" terminava na linha de centro e
a seta da solda cruzava a seção até o centro do círculo)."""
import numpy as np

from nucleo.detalhe import conferir_detalhe as CD, conferir_textos as CTX, detalhe_lugar as DL, detalhe_rota as DR
from testes.test_detalhe_base_tipica import _bases


def _vistas(d):
    return [(fo, v) for fo, v in CD._detalhes(d)]


def test_toda_chamada_termina_na_aresta_da_peca_e_o_check_pega():
    _m, d, _vs = _bases("ressalto")
    assert CTX.chamada_na_peca(d) == []
    fo, v = next((fo, v) for fo, v in _vistas(d) if any(c["tipo"] == "drot" and c.get("barra") in v.geo.barras
                                                          for c in v.cotas))
    c = next(c for c in v.cotas if c["tipo"] == "drot" and c.get("barra") in v.geo.barras)
    k = list(v.geo.barras).index(c["barra"])
    a, b = (np.asarray(v.geo.eixos[k], float) - [v.cx, v.cy]) / v.escala
    c["ponta"] = tuple((a + b) / 2)                               # na linha de centro
    assert any("não termina na peça" in x for x in CTX.chamada_na_peca(d))


def test_seta_da_solda_nao_atravessa_peca():
    _m, d, _vs = _bases("ressalto")
    n = 0
    for _fo, v in _vistas(d):
        C = (np.asarray(v.geo.contorno, float).reshape(-1, 2, 2) - [v.cx, v.cy]) / v.escala
        for c in v.cotas:
            if c["tipo"] == "dsolda" and "pos" in c:
                n += 1
                for p in [c["ponta"]] + list(c.get("pontas2") or ()):
                    assert not DL.cruzamentos(c["pos"], p, C).any(), (v.titulo, c["texto"])
    assert n


def test_aparar_para_na_primeira_aresta():
    C = np.array([[[-5, -1], [5, -1]], [[-5, 1], [5, 1]]], float)     # duas arestas de um tubo horizontal
    assert DR._primeira(np.array([0.0, 10.0]), (0.0, 0.0), C) == (0.0, 1.0)
    assert DR._primeira(np.array([0.0, 10.0]), (0.0, 5.0), C) == (0.0, 5.0)   # nada no caminho: fica
