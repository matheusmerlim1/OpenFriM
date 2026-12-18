"""Símbolos de apoio numa malha só (17/dez): mesmos segmentos do desenho antigo (um símbolo por nó, merge um a um)
e o símbolo de cada tipo é montado uma vez só (contagem de chamadas, não tempo)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pv = pytest.importorskip("pyvista")

from interface import simbolos_apoio as S  # noqa: E402
from nucleo.modelador import APOIOS  # noqa: E402


def _segmentos(m):
    """Segmentos da malha (pontas ordenadas, arredondadas) — comparação sem depender da ordem dos pontos."""
    out = []
    ln = np.asarray(m.lines)
    k = 0
    while k < len(ln):
        n = ln[k]
        ids = ln[k + 1:k + 1 + n]
        for a, b in zip(ids[:-1], ids[1:]):
            pa, pb = tuple(np.round(m.points[a], 6)), tuple(np.round(m.points[b], 6))
            out.append(min(pa, pb) + max(pa, pb))
        k += n + 1
    return sorted(out)


def _apoios(n=60):
    rng = np.random.default_rng(5)
    tipos = list(APOIOS.values()) + [(True, False, True, False, True, False)]
    return [(tipos[k % len(tipos)], rng.uniform(-5000, 5000, 3)) for k in range(n)]


def test_mesmos_segmentos_que_o_desenho_antigo():
    ap = _apoios()
    antigo = S._juntar([S.simbolo_linhas(r, p, 300.0) for r, p in ap])
    novo, n = S.simbolos_linhas(ap, 300.0)
    assert n == sum(S.simbolo_linhas(r, p, 300.0) is not None for r, p in ap)
    assert _segmentos(novo) == _segmentos(antigo)


def test_um_simbolo_por_tipo(monkeypatch):
    chamadas = []
    orig = S.simbolo_linhas
    monkeypatch.setattr(S, "simbolo_linhas", lambda r, p, s: chamadas.append(r) or orig(r, p, s))
    ap = _apoios(500)
    S.simbolos_linhas(ap, 300.0)
    assert len(chamadas) == len({tuple(bool(x) for x in r) for r, _ in ap})


def test_sem_apoio_desenhavel():
    assert S.simbolos_linhas([((False,) * 6, (0, 0, 0))], 100.0) == (None, 0)


def _simbolos_linhas_17dez(apoios, s):
    """simbolos_linhas de 17/dez (translate + pv.merge), copiada como referência da rodada 9."""
    import pyvista as pv
    base, partes = {}, []
    for r, p in apoios:
        ch = tuple(bool(x) for x in r)
        if ch not in base:
            base[ch] = S.simbolo_linhas(ch, (0.0, 0.0, 0.0), s)
        b = base[ch]
        if b is not None and b.n_points:
            partes.append(b.translate(np.asarray(p, float), inplace=False))
    if not partes:
        return None, 0
    return (partes[0] if len(partes) == 1 else pv.merge(partes, merge_points=False)), len(partes)


@pytest.mark.parametrize("n", [1, 2, 3, 7, 600])
def test_malha_igual_a_de_17dez_bit_a_bit(n):
    """Rodada 9: pontos e linhas montados direto (sem translate/merge por apoio) — a MESMA malha (pontos, linhas,
    tipo das células), então o desenho é o mesmo pixel a pixel; e bem mais rápido."""
    import time
    ap = _apoios(n)
    a, na = _simbolos_linhas_17dez(ap, 300.0)
    b, nb = S.simbolos_linhas(ap, 300.0)
    assert na == nb and type(a) is type(b)
    if a is None:
        return
    assert a.points.dtype == b.points.dtype and np.array_equal(a.points, b.points)
    assert np.array_equal(np.asarray(a.lines), np.asarray(b.lines))
    assert (a.n_verts, a.n_faces, a.n_strips, a.n_cells) == (b.n_verts, b.n_faces, b.n_strips, b.n_cells)
    assert not a.point_data.keys() and not b.point_data.keys() and not b.cell_data.keys()
    if n == 600:
        ta = tb = 1e9
        for _ in range(3):
            t = time.perf_counter()
            _simbolos_linhas_17dez(ap, 300.0)
            ta = min(ta, time.perf_counter() - t)
            t = time.perf_counter()
            S.simbolos_linhas(ap, 300.0)
            tb = min(tb, time.perf_counter() - t)
        assert tb < 0.6 * ta, (tb, ta)
