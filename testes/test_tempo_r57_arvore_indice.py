"""Tempo r57: marcar_barra da árvore por um índice das chaves dos Membros estruturais (era uma busca linear nos
itens a cada seleção, ~3 ms no andaime de 11 mil barras). O item marcado é o mesmo da busca de antes para cada
barra, também depois de recarregar a árvore (itens apagados pelo Qt), de mudar o modelo e de tirar um item."""
import pytest
from PySide6.QtCore import Qt

from nucleo.arvore_modelo import chave_membro
from testes.modelos_grandes import andaime_grande


@pytest.fixture
def arv():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.estudo_pm.arvore import ArvoreEstudo
    a = ArvoreEstudo()
    yield a
    a.deleteLater()


def _antigo(a, f):
    ch = ("membro",) + chave_membro(a.m, f)
    return next((i for i in a._todos() if i.data(0, Qt.UserRole) == ch), None)


def _confere(a):
    achados = 0
    for f in sorted(a.m.barras):
        esperado = _antigo(a, f)
        a.marcar_barra(f)
        if esperado is not None:
            assert a.currentItem() is esperado
            achados += 1
        else:
            assert a._item_membro(("membro",) + chave_membro(a.m, f)) is None
    assert achados == len(a.m.barras)


def test_mesmo_item_da_busca_linear(arv):
    m = andaime_grande(3, 1, 2, 1)
    arv.carregar(m)
    arv.carregar_adiados()
    _confere(arv)
    arv.carregar(m)                                     # itens novos (os antigos apagados)
    arv.carregar_adiados()
    _confere(arv)
    f = sorted(m.barras)[0]
    m.barras[f]["secao"] = sorted(m.secoes)[-1] if len(m.secoes) > 1 else m.barras[f]["secao"]
    m.barras[f]["ang"] = 30.0                           # membro novo
    arv.carregar(m)
    arv.carregar_adiados()
    _confere(arv)
    it = _antigo(arv, f)
    if it is not None and it.parent() is not None:
        it.parent().removeChild(it)                     # item tirado: não vale mais
        assert arv._item_membro(("membro",) + chave_membro(m, f)) is _antigo(arv, f)
    arv.marcar_barra(None)
    assert arv.currentItem() is None
