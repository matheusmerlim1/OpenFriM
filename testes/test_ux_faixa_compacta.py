"""UX A04 (25/dez): com ~1100 px de largura, Relatório/Tabelas/Valores (aba 7) e a parte de andaime da aba 3 ficavam
atrás da rolagem horizontal da faixa. Agora a faixa compacta (botões só com ícone e a dica, os pequenos e os de texto
mais largo primeiro; Relatório/Verificar norma por último) e nada fica fora da área visível."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j.show()
    yield j
    j.modificado = False
    j.close()


def _aba(j, k):
    from PySide6.QtWidgets import QApplication
    nome = list(j.cm.paginas)[k]
    j.cm.mostrar(nome)
    QApplication.processEvents()
    pag = j.cm.paginas[nome]
    return pag, pag.parentWidget().parentWidget()


@pytest.mark.parametrize("largura", [1100, 1280])
def test_aba_3_e_7_sem_rolagem(j, largura):
    from PySide6.QtWidgets import QApplication
    j.resize(largura, 800)
    QApplication.processEvents()
    for k in (2, 6):
        pag, rol = _aba(j, k)
        assert rol.horizontalScrollBar().maximum() == 0, (k, pag.sizeHint().width(), rol.viewport().width())
        for nome, b in pag.botoes.items():
            x = b.mapTo(rol.viewport(), b.rect().topRight()).x()
            assert x <= rol.viewport().width() + 1, (k, nome, x)
            if b.property("compacto"):
                assert b.toolTip() or b.defaultAction().toolTip(), nome


def test_relatorio_e_o_ultimo_a_perder_o_rotulo(j):
    pag, _ = _aba(j, 6)
    pag.compactar(10 ** 5)
    cheio = pag.largura()
    feitos = pag.compactar(int(cheio * 0.8))
    comp = {k for k, b in pag.botoes.items() if b.property("compacto")}
    assert feitos and pag.largura() <= cheio * 0.8
    assert comp and "Relatório" not in comp and "Verificar norma" not in comp
    assert len(comp) < len(pag.botoes)                                     # só o necessário


def test_janela_larga_volta_ao_normal(j):
    from PySide6.QtWidgets import QApplication
    j.resize(1100, 800)
    QApplication.processEvents()
    pag, _ = _aba(j, 6)
    pag.compactar(10 ** 5)
    cheio = pag.largura()
    j.resize(cheio + 400, 800)
    QApplication.processEvents()
    assert not any(b.property("compacto") for b in pag.botoes.values())
