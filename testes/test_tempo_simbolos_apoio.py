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
