"""Regressão do merge de 23/dez (decisoes-usuario + cargas-grupos): interface/ajuste_largura punha a largura mínima de
campos e listas abaixo do mínimo deles (SpinComprimento a 40 px com mínimo 48, lista "Nova feature (Tubos-N)"
abreviada) e a doca parava a 270 px mesmo com o painel pedindo mais — texto cortado em 15 painéis. Regra do usuário:
"texto nunca cortado; a barra se ajusta até um tamanho mínimo, depois só escondendo a barra"."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtWidgets import (QApplication, QComboBox, QDoubleSpinBox, QFormLayout, QLineEdit,  # noqa: E402
                               QWidget)

from testes.test_ajuste_largura import BOTOES, _abrir, _largura, _modelo  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)

LONGO = "Afastados, ligados por abraçadeira (como na obra)"


def test_campos_nunca_abaixo_do_minimo_deles(app):  # noqa: F811
    from interface.ajuste_largura import adaptar
    w = QWidget()
    f = QFormLayout(w)
    sp = QDoubleSpinBox()
    sp.setRange(-1e6, 1e6)
    sp.setSuffix(" kN/m²")
    ed = QLineEdit("W310X38.7")
    cb = QComboBox()
    cb.addItems(["Curto", LONGO])
    f.addRow("Valor", sp)
    f.addRow("Perfil", ed)
    f.addRow("Ligação", cb)
    adaptar(w)
    w.resize(120, 200)
    w.show()
    QApplication.processEvents()
    for campo in (sp, ed):
        assert campo.width() >= campo.minimumSizeHint().width() - 1
        assert campo.minimumWidth() == 0                     # nada forçado abaixo do mínimo dele
    cb.setCurrentText(LONGO)
    QApplication.processEvents()
    assert cb.toolTip() and cb.minimumWidth() > 0          # abreviada só no mínimo, com o texto na dica
    w.close()


def test_doca_cobre_o_minimo_de_cada_painel_e_abre_com_o_texto_inteiro(j):  # noqa: F811
    """Piso da doca ≥ mínimo do painel aberto (nada passa da borda); ao abrir, as listas mostram o texto escolhido
    inteiro (a doca alarga, até 45 % da janela)."""
    from interface.ajuste_largura import LARGURA_MIN
    j.resize(1600, 900)
    j.show()
    _modelo(j)
    d = j._docks["Estudo"]
    vistos = 0
    for nome in BOTOES:
        if not _abrir(j, nome):
            continue
        for _ in range(4):
            QApplication.processEvents()
        pag = j.pilha.currentWidget()
        alvo = pag.widget()
        assert d.minimumWidth() >= max(LARGURA_MIN, alvo.minimumSizeHint().width()), nome
        if d.width() < int(j.width() * 0.45) - 12:             # coube: nenhuma lista abreviada
            for cb in alvo.findChildren(QComboBox):
                if cb.isVisibleTo(alvo) and not cb.isEditable() and cb.currentText():
                    assert cb.width() - 24 >= cb.fontMetrics().horizontalAdvance(cb.currentText()), \
                        (nome, cb.currentText(), cb.width())
        _largura(j, 120)                                        # o usuário aperta a doca até o fim
        assert d.width() >= d.minimumWidth() >= LARGURA_MIN, nome
        vp = pag.viewport()
        assert alvo.width() <= vp.width() + 1, nome            # o painel cabe: nada cortado à direita
        vistos += 1
    assert vistos >= 5
