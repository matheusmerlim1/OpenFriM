"""Desenho dos resultados mais rápido (rodada 6 de tempo, 18/dez — andaime de 6 900 barras): os rótulos espaçados
(_espalhar) comparavam cada rótulo com todos os já escolhidos — 7 a 20 s por desenho de Deformada/Razão, selecionar
barra, Conferir entradas, Print — e agora só com os das células vizinhas de uma grade (mesmos índices, na mesma
ordem). Depois de rodar a vista era desenhada 3× e depois de verificar 2×: agora 1×."""
import time

import numpy as np
import pytest

from interface.janela.vista import VistaMixin


def _espalhar_antigo(pts, valores, dist):
    esc = []
    for k in np.argsort(-np.abs(np.asarray(valores))):
        if all(np.linalg.norm(pts[k] - pts[e]) >= dist for e in esc):
            esc.append(k)
    return esc


@pytest.mark.parametrize("semente", [1, 2, 3])
def test_espalhar_igual_ao_antigo(semente):
    r = np.random.default_rng(semente)
    pts = r.uniform(-3000, 3000, (800, 3)).round(0)
    pts[100:120] = pts[0]                                        # repetidos
    pts[200] = pts[1] + [50.0, 0, 0]                             # exatamente na distância
    pts[201] = pts[1] - [0, 49.999999, 0]
    pts[300:400, 2] = 0.0                                        # num plano
    val = r.normal(size=800)
    val[500:520] = val[0]                                        # empates no valor
    for dist in (50.0, 333.3, 1e-3, 1e5):
        assert VistaMixin._espalhar(pts, val, dist) == _espalhar_antigo(pts, val, dist)


def test_espalhar_casos_raros():
    pts = np.array([[0.0, 0, 0], [1.0, 0, 0], [np.nan, 0, 0], [5.0, 0, 0]])
    v = [3.0, 2.0, 1.0, 0.5]
    for dist in (2.0, 0.0, -1.0):
        assert VistaMixin._espalhar(pts, v, dist) == _espalhar_antigo(pts, v, dist)
    p2 = np.array([[0.0, 0], [0.5, 0], [3.0, 0]])                # pontos 2D
    assert VistaMixin._espalhar(p2, [1, 2, 3], 1.0) == _espalhar_antigo(p2, [1, 2, 3], 1.0)
    assert VistaMixin._espalhar(np.empty((0, 3)), [], 1.0) == []


def test_espalhar_tempo_folgado():
    r = np.random.default_rng(9)
    pts, val = r.uniform(0, 20000, (7000, 3)), r.normal(size=7000)
    t0 = time.perf_counter()
    VistaMixin._espalhar(pts, val, 200.0)
    assert time.perf_counter() - t0 < 10.0                       # medido: ~0,1 s (antes: ~10 s)


def test_espalhar_grade_enorme_e_grande_igual_ao_antigo():
    """23/dez: célula da grade como um inteiro (sem tuplas) — dist minúscula (inteiros do Python) e modelo grande."""
    r = np.random.default_rng(4)
    pts = r.uniform(-3e6, 3e6, (300, 3))
    val = r.normal(size=300)
    assert VistaMixin._espalhar(pts, val, 1e-9) == _espalhar_antigo(pts, val, 1e-9)
    pts = r.uniform(0, 4000, (1500, 3)).round(-1)
    val = r.normal(size=1500)
    assert VistaMixin._espalhar(pts, val, 120.0) == _espalhar_antigo(pts, val, 120.0)


def test_espalhar_maximo_sao_os_primeiros_e_float32_igual():
    """23/dez: maximo = os mesmos primeiros da lista completa; float32 (pontos do pyvista) segue a conta do numpy."""
    r = np.random.default_rng(6)
    pts, val = r.uniform(0, 3000, (2000, 3)), r.normal(size=2000)
    tudo = VistaMixin._espalhar(pts, val, 90.0)
    for n in (1, 12, 30, len(tudo) + 5):
        assert VistaMixin._espalhar(pts, val, 90.0, maximo=n) == tudo[:n]
    p32 = pts.astype(np.float32)
    assert VistaMixin._espalhar(p32, val, 90.0) == _espalhar_antigo(p32, val, 90.0)
    assert VistaMixin._espalhar(p32, val, 90.0, maximo=7) == _espalhar_antigo(p32, val, 90.0)[:7]
