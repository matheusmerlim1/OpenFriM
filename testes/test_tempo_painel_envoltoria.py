"""Rodada 30 de tempo — aba Resultados no modelo grande: envoltória das barras em numpy (saida_sap.
envoltoria_barras, ~97 mil estações: ~0,24 → ~0,08 s a cada troca de combinação), cargas da barra sem numpy quando
ela não tem carga e o clique numa barra acha a linha nas linhas guardadas do modelo de dados (~0,16 → ~0,01 s).
Mesmo resultado que o laço de antes (objeto e tipo de cada valor, ordem das chaves, NaN, inf, empates, zeros)."""
import os

import numpy as np
import pytest

from nucleo import saida_sap as SS

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _laco(linhas):
    env = {}
    for r in linhas:
        e = env.setdefault((r["Frame"], r["OutputCase"]), {c: 0.0 for c in ("P", "V2", "V3", "T", "M2", "M3")})
        for c in e:
            if abs(r[c]) > abs(e[c]):
                e[c] = r[c]
    return env


def _linhas(n=6000, seed=4):
    rng = np.random.default_rng(seed)
    vals = rng.integers(-5, 6, size=(n, 6)).astype(float)          # muitos empates e zeros
    vals[rng.random((n, 6)) < 0.02] = np.nan
    vals[rng.random((n, 6)) < 0.005] = -np.inf
    vals[rng.random((n, 6)) < 0.05] = -0.0
    fr = rng.integers(1, 400, n)
    caso = rng.choice(["C1", "C2"], n)
    out = []
    for k in range(n):
        d = {"Frame": int(fr[k]), "Station": float(k), "OutputCase": str(caso[k])}
        for j, c in enumerate(("P", "V2", "V3", "T", "M2", "M3")):
            d[c] = vals[k, j] if k % 3 else float(vals[k, j])             # np.float64 e float misturados
        out.append(d)
    out.append({**out[0], "Frame": 9999, **{c: 0.0 for c in ("P", "V2", "V3", "T", "M2", "M3")}})
    out.append({**out[0], "Frame": 9998, **{c: np.nan for c in ("P", "V2", "V3", "T", "M2", "M3")}})
    return out


def _iguais(a, b):
    assert list(a) == list(b)
    for k in a:
        assert list(a[k]) == list(b[k])
        for c in a[k]:
            x, y = a[k][c], b[k][c]
            assert type(x) is type(y) and (x == y or (x != x and y != y)), (k, c, x, y)
            assert not isinstance(x, float) or np.signbit(x) == np.signbit(y)


def test_envoltoria_lote_igual_ao_laco():
    lin = _linhas()
    assert len(lin) >= SS.ENV_LOTE
    _iguais(SS.envoltoria_barras(lin), _laco(lin))
    _iguais(SS.envoltoria_barras(lin[:50]), _laco(lin[:50]))         # poucas linhas: o laço


def test_envoltoria_inteiro_mantem_o_objeto():
    lin = _linhas(3000)
    lin[10]["P"] = 3                                                 # inteiro: o próprio objeto volta
    _iguais(SS.envoltoria_barras(lin), _laco(lin))


@pytest.fixture()
def painel():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.resultados_painel import PainelResultados
    return PainelResultados()


def test_selecionar_acha_a_mesma_linha(painel):
    from interface.resultados_painel import PainelResultados as PR
    t = painel.t_barras
    lin = [[f, "S", 100, "", "", 1.0 * f, 0, 0, 0, 0, 0, ""] for f in (5, 3, 9, 3, 7)]
    t.preencher(lin)
    t.modelo.sort(5)                                                 # ordem da tela ≠ ordem das linhas
    for v in (3, 7, 9, 5):
        PR._sel(t, v)
        i = t.currentRow() if t.currentRow() >= 0 else t.selectionModel().selectedRows()[0].row()
        esperado = next(k for k in range(t.rowCount()) if t.item(k, 0).data() == v)
        assert t.selectionModel().selectedRows()[0].row() == esperado == i
    PR._sel(t, 1234)                                                 # não há: nada muda
    assert t.selectionModel().selectedRows()[0].row() == next(k for k in range(t.rowCount())
                                                              if t.item(k, 0).data() == 5)
