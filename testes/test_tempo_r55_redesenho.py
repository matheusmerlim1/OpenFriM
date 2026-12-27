"""Rodada 55 de tempo — o que a vista refaz a cada desenho (selecionar barra, trocar combinação/vista) no andaime de
11 410 barras: os pares de nós das barras (interface/janela/simbolos._geo_sap_calc: colunas i e j direto num array,
2,5 → 1,1 ms), as lingas (nucleo/lingas.lingas: filtra antes de ordenar, 1,1 → 0,3 ms) e os feixes
(interface/janela/feixe_vista.tubos_por_barra: sem seção-feixe não passa pelas barras, 0,6 → ~0 ms). Os mesmos
arrays (tipo, forma, valores) e as mesmas listas/dicts de antes, com e sem lingas/feixes, e o mesmo erro com nó que
não existe."""
from types import SimpleNamespace

import numpy as np
import pytest

from interface.janela import feixe_vista as FV
from interface.janela.simbolos import SimbolosMixin
from nucleo import lingas as L
from nucleo import modelador as M
from testes.cronometro import mais_rapida
from testes.modelos_grandes import andaime_grande


def _geo_antigo(m):
    ids = sorted(m.juntas)
    idx = {j: k for k, j in enumerate(ids)}
    pts = np.array([m.juntas[j] for j in ids]) if ids else np.zeros((0, 3))
    fs = sorted(m.barras)
    elem = np.array([[idx[m.barras[f]["i"]], idx[m.barras[f]["j"]]] for f in fs], int).reshape(-1, 2)
    return pts, elem, np.array(fs, int), ids


def _geo(m):
    return SimbolosMixin._geo_sap_calc(SimpleNamespace(proj=SimpleNamespace(sap=m)))


def _lingas_antigo(m):
    return [f for f, b in sorted(m.barras.items()) if b.get("linga")]


def _feixes_antigo(m):
    por_secao = {nome: FV.n_tubos(s) for nome, s in m.secoes.items()}
    return {f: por_secao[b.get("secao")] for f, b in m.barras.items() if por_secao.get(b.get("secao"), 1) > 1}


@pytest.fixture(scope="module")
def grande():
    return andaime_grande(30, 10, 10, 1)


def _variantes(grande):
    vazio = M.novo_modelo()
    peq = andaime_grande(3, 1, 2, 1)
    com = andaime_grande(3, 1, 2, 1)
    fs = sorted(com.barras)
    for f in fs[::3]:
        com.barras[f]["linga"] = {"tipo": "cabo"}
    sec = dict(com.secoes[com.barras[fs[1]]["secao"]], Tubos=3)
    com.secoes["FEIXE x3"] = sec
    for f in fs[1::4]:
        com.barras[f]["secao"] = "FEIXE x3"
    return [vazio, peq, com, grande]


def test_mesmos_resultados(grande):
    for m in _variantes(grande):
        a, b = _geo(m), _geo_antigo(m)
        for x, y in zip(a[:3], b[:3]):
            assert x.dtype == y.dtype and x.shape == y.shape and np.array_equal(x, y) and x.flags.c_contiguous
        assert a[3] == b[3]
        assert L.lingas(m) == _lingas_antigo(m)
        assert FV.tubos_por_barra(m) == _feixes_antigo(m)
    assert L.lingas(_variantes(grande)[2]) and FV.tubos_por_barra(_variantes(grande)[2])   # o caso com os dois


def test_no_inexistente_mesmo_erro():
    m = andaime_grande(3, 1, 2, 1)
    m.barras[min(m.barras)]["j"] = 10 ** 9
    with pytest.raises(KeyError):
        _geo_antigo(m)
    with pytest.raises(KeyError):
        _geo(m)


def test_mais_rapido_no_andaime_grande(grande):
    mais_rapida(lambda: _geo(grande), lambda: _geo_antigo(grande), fator=0.8)
    mais_rapida(lambda: L.lingas(grande), lambda: _lingas_antigo(grande), fator=0.7)
    mais_rapida(lambda: FV.tubos_por_barra(grande), lambda: _feixes_antigo(grande), fator=0.5)
