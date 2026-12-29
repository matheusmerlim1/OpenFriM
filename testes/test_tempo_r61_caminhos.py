"""Tempo r61 (3): caminhos (QPainterPath) dos lotes de linhas do detalhamento — feitos com os floats do tolist (os
mesmos pontos que pelo laço nos escalares do numpy) e os lotes grandes guardados pelo conteúdo (trocar de folha,
arrastar, desfazer e o PDF não refazem): conteúdo igual = o mesmo caminho; outro conteúdo, outra forma ou -0.0 = outro;
teto de memória esvazia o guardado. Lotes pequenos não são guardados."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np  # noqa: E402
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtGui")
from PySide6.QtGui import QPainterPath  # noqa: E402

from interface.detalhe import pintura as PT  # noqa: E402


def _antigo(arr):
    p = QPainterPath()
    for (x1, y1), (x2, y2) in np.asarray(arr, float).reshape(-1, 2, 2):
        p.moveTo(x1, -y1)
        p.lineTo(x2, -y2)
    return p


def _pontos(p):
    return [(p.elementAt(k).x, p.elementAt(k).y, p.elementAt(k).isMoveTo()) for k in range(p.elementCount())]


@pytest.fixture(autouse=True)
def _limpo():
    PT._LOTES.clear()
    PT._lotes_bytes[0] = 0
    yield
    PT._LOTES.clear()
    PT._lotes_bytes[0] = 0


@pytest.mark.parametrize("n", [3, PT.LOTE_MIN + 5])
def test_mesmos_pontos_que_antes(n):
    a = np.random.default_rng(1).normal(0, 1e3, (n, 2, 2))
    a[0, 0, 1] = -0.0
    assert _pontos(PT.caminho_lote(a)) == _pontos(_antigo(a))
    assert _pontos(PT.caminho_lote(a.reshape(-1, 4))) == _pontos(_antigo(a))     # forma (n, 4) como (n, 2, 2)
    assert (len(PT._LOTES) == 1) == (n >= PT.LOTE_MIN)


def test_guardado_pelo_conteudo(monkeypatch):
    a = np.arange(PT.LOTE_MIN * 4, dtype=float).reshape(-1, 2, 2)
    PT.caminho_lote(a)
    feitos = [0]
    orig = PT._caminho
    monkeypatch.setattr(PT, "_caminho", lambda x: (feitos.__setitem__(0, feitos[0] + 1), orig(x))[1])
    p = PT.caminho_lote(a.copy())                                  # outro array, mesmo conteúdo
    assert feitos[0] == 0 and _pontos(p) == _pontos(_antigo(a))
    p.moveTo(1.0, 2.0)                                             # mexer na cópia não muda o guardado
    assert _pontos(PT.caminho_lote(a)) == _pontos(_antigo(a)) and feitos[0] == 0
    b = a.copy()
    b[0, 0, 0] = -0.0                                              # era +0.0: outro conteúdo
    assert _pontos(PT.caminho_lote(b)) == _pontos(_antigo(b)) and feitos[0] == 1


def test_teto_de_memoria(monkeypatch):
    monkeypatch.setattr(PT, "LOTES_MAX_BYTES", PT.LOTE_MIN * 32 * 2)
    for k in range(3):
        PT.caminho_lote(np.full((PT.LOTE_MIN, 2, 2), float(k)))
    assert len(PT._LOTES) == 1 and PT._lotes_bytes[0] == PT.LOTE_MIN * 32
