"""Tempo r61 (3): 1ª geração das folhas do detalhamento — peças contínuas calculadas 1× (lista_material.
guardando_pecas: lista de corte e pontas das vistas; cópias a cada chamada) e o pórtico da prancha geral tirado da
geometria do modelo inteiro (projecao.parte) em vez de um 2º geo3d. Os mesmos grupos, anéis, pontas e tampas."""
import numpy as np

from nucleo import lista_material as LM
from nucleo.detalhe import folha as FO, projecao as P
from testes.modelos_grandes import andaime_grande


def test_pecas_uma_vez_e_copias(monkeypatch):
    m = andaime_grande(4, 2, 3)
    ref = LM.pecas(m, "continuo")
    n = [0]
    orig = LM._pecas
    monkeypatch.setattr(LM, "_pecas", lambda *a: (n.__setitem__(0, n[0] + 1), orig(*a))[1])
    with LM.guardando_pecas():
        a = LM.pecas(m, "continuo")
        a[0].append(-1)                                   # quem recebe pode mexer: o guardado não muda
        assert LM.pecas(m, "continuo") == ref and LM.pecas(m, True) == orig(m, True)
    assert n[0] == 2 and LM._PECAS.get() is None
    LM.pecas(m, "continuo")
    assert n[0] == 3                                      # fora do bloco: calcula sempre


def test_gerar_pede_as_pecas_continuas_uma_vez(monkeypatch):
    m = andaime_grande(3, 2, 2)
    n = []
    orig = LM._pecas
    monkeypatch.setattr(LM, "_pecas", lambda mm, j=True: (n.append(j), orig(mm, j))[1])
    FO.gerar(m, cache={})
    assert n.count("continuo") == 1


def test_parte_igual_ao_geo3d():
    m = andaime_grande(4, 2, 3)
    g = P.geo3d(m)
    sub = sorted(m.barras)[5:60:3] + [10 ** 9]            # com uma barra que não existe (geo3d a ignora)
    a, b = P.parte(m, g, sub), P.geo3d(m, sub)
    assert a.barras == b.barras and np.array_equal(a.xi, b.xi) and np.array_equal(a.xj, b.xj)
    assert a.tampas == b.tampas
    assert all((x is None and y is None) or np.array_equal(x, y) for x, y in zip(a.aneis, b.aneis))
    assert len(a.aneis) == len(b.aneis)
    va, vb = P.projetar(a, "frontal"), P.projetar(b, "frontal")
    assert np.array_equal(va.eixos, vb.eixos) and np.array_equal(va.contorno, vb.contorno)
    fora = P.parte(m, P.geo3d(m, sorted(m.barras)[:3]), sub)          # barra fora do g: calcula de novo
    assert fora.barras == b.barras
