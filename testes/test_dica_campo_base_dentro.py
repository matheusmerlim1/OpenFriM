"""Balões da placa de base (29/dez, "ajuste a animação"): a placa B × L crescia para fora do balão, a cota de tp
ficava sobre a placa e o chumbador atravessava a laje. Tudo tem de caber no balão em todos os quadros."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

W, H, M = 260, 140, 4


def _quadro(chave, t):
    from interface.dica_campo_anim import desenhar
    im = QImage(W, H, QImage.Format_ARGB32)
    im.fill(QColor("white"))
    p = QPainter(im)
    desenhar(p, W, H, chave, t)
    p.end()
    return im


@pytest.mark.parametrize("chave", ["base_tp", "base_placa", "base_sobre"])
def test_desenho_dentro_do_balao(chave):
    QApplication.instance() or QApplication([])
    for i in range(16):
        im = _quadro(chave, i * 0.37)
        fundo = im.pixelColor(W // 2, M)
        for y in (M, H - M):                                          # faixa junto da borda de cima e de baixo
            for x in range(M, W - M, 2):
                assert im.pixelColor(x, y) == fundo, (chave, i, x, y)
