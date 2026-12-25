"""UX A18 (25/dez): ordem do Tab = posição na tela (de cima para baixo; na mesma linha, da esquerda para a direita;
uma caixa inteira antes da caixa ao lado). Antes: nas Cargas (nó e distribuída) a caixa "Carga segundo a norma" (no
fim) vinha logo depois do Tipo, antes dos Grupos, e o botão de cor antes do Padrão de carga; no Link o Tab descia
U1→U2→U3 antes de R1; no Vento, a coluna inteira. O teste segue a cadeia de foco do Qt e confere pela geometria."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.resize(1500, 1700)
    j.show()
    yield j
    j.modificado = False
    j.close()


def _pe():
    for _ in range(4):
        QtWidgets.QApplication.processEvents()


def _cadeia(raiz):
    """Campos visíveis que recebem Tab, na ordem da cadeia de foco do Qt a partir do mais alto."""
    from PySide6.QtCore import Qt
    cands = [w for w in raiz.findChildren(QtWidgets.QWidget) if w.isVisibleTo(raiz) and w.isEnabled()
             and (w.focusPolicy() & Qt.TabFocus) == Qt.TabFocus and w.focusProxy() is None
             and not (isinstance(w, QtWidgets.QAbstractScrollArea) and not isinstance(w, QtWidgets.QAbstractItemView))]
    pos = {id(w): w.mapTo(raiz, w.rect().topLeft()) for w in cands}
    ini = min(cands, key=lambda w: (pos[id(w)].y(), pos[id(w)].x()))
    seq, x = [], ini
    ids = {id(w) for w in cands}
    for _ in range(5000):
        if id(x) in ids and x not in seq:
            seq.append(x)
        x = x.nextInFocusChain()
        if x is ini:
            break
    return [(w, pos[id(w)]) for w in seq]


def _inversoes(raiz):
    """Pares seguidos que voltam para cima (sem ir para outra coluna) ou para a esquerda na mesma linha."""
    r = []
    seq = _cadeia(raiz)
    for (a, pa), (b, pb) in zip(seq, seq[1:]):
        outra_coluna = pb.x() >= pa.x() + a.width() - 2
        if (pb.y() < pa.y() - 12 and not outra_coluna) or (abs(pb.y() - pa.y()) <= 4 and pb.x() < pa.x() - 4):
            r.append((type(a).__name__, pa.toTuple(), type(b).__name__, pb.toTuple()))
    return r


@pytest.mark.parametrize("modo", ["no", "dist"])
def test_cargas(j, modo):
    j.abrir_carga_clique(modo)
    _pe()
    raiz = j.pilha.currentWidget()
    assert _inversoes(raiz) == []
    cad = _cadeia(raiz)
    seq = [w for w, _ in cad]
    assert seq[-1] is j.cc_norma                               # a caixa da norma é a última da tela
    k = seq.index(j.bt_cc_cor)
    assert cad[k - 1][1].y() < cad[k][1].y() and isinstance(seq[k - 1], QtWidgets.QComboBox)   # Padrão, depois cor


def test_link_linha_a_linha(j):
    j.abrir_pm("link")
    _pe()
    raiz = j.pilha.currentWidget()
    assert _inversoes(raiz) == []
    nomes = [w.text() for w, _ in _cadeia(raiz) if isinstance(w, QtWidgets.QCheckBox)]
    u1, r1, u2 = (next(i for i, t in enumerate(nomes) if t.startswith(k)) for k in ("U1", "R1", "U2"))
    assert u1 < r1 < u2


def test_membro_continua_sem_inversao(j):
    j.esb.abrir_membro()
    _pe()
    assert _inversoes(j.pilha.currentWidget()) == []


def test_vento(j):
    from interface.vento_ui import DialogoVento
    from testes.modelos_grandes import portico
    d = DialogoVento(j, portico(1))
    d.show()
    _pe()
    try:
        assert _inversoes(d) == []
    finally:
        d.close()
