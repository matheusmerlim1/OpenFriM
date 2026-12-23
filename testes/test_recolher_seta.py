"""Seta de recolher das caixas (pedido de 23/dez: "o ícone para esconder cada caixa está muito ruim, está com a borda
passando por ele"): a seta tem fundo próprio (a linha da borda da caixa não a cruza) e fica longe da borda direita."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QGroupBox, QLabel, QVBoxLayout  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("marcavel", [False, True])
def test_seta_com_fundo_e_longe_da_borda(app, marcavel):
    from interface import recolher as RC
    g = QGroupBox("Carga segundo a norma")
    g.setCheckable(marcavel)
    QVBoxLayout(g).addWidget(QLabel("conteúdo"))
    RC.tornar_recolhivel(g)
    g.resize(400, 120)
    g.show()
    app.processEvents()
    s = RC.seta(g)
    assert "palette(window)" in s.styleSheet()                      # fundo da janela: a borda não cruza a seta
    assert s.geometry().right() <= g.width() - 4                    # não encosta no canto arredondado
    assert s.geometry().top() == 0
    g.close()
