"""Rodada 47 de tempo — a contagem de pixels pintados do test_legenda_faixa saiu do pixelColor pixel a pixel (~1 s
por figura de 2000 × 1250, ~4 s nos 4 casos grandes) para um array da imagem inteira: a mesma contagem, conferida
aqui contra a de antes em imagens pequenas (opaca, com transparência e caixas fora da imagem)."""
import pytest
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from testes.test_legenda_faixa import _pintados


def _antes(png, caixa, H):
    im = QImage(png)
    x0, y0, x1, y1 = (int(round(v)) for v in caixa)
    n = 0
    for x in range(max(x0, 0), min(x1, im.width())):
        for y in range(max(H - y1, 0), min(H - y0, im.height())):
            c = im.pixelColor(x, y)
            n += min(c.red(), c.green(), c.blue()) < 200
    return n


@pytest.mark.parametrize("fmt", [QImage.Format.Format_RGB32, QImage.Format.Format_ARGB32,
                                 QImage.Format.Format_ARGB32_Premultiplied])
def test_mesma_contagem(tmp_path, fmt):
    QApplication.instance() or QApplication([])
    W, H = 37, 23
    im = QImage(W, H, fmt)
    for x in range(W):
        for y in range(H):
            v = (x * 53 + y * 97) % 256
            im.setPixelColor(x, y, QColor(v, (v * 7) % 256, 255 - v, 255 if (x + y) % 5 else 90))
    png = str(tmp_path / "t.png")
    assert im.save(png)
    for caixa in ((0, 0, W, H), (3.4, 2.6, 20.5, 11.2), (-5, -5, 10, 8), (30, 15, 90, 60), (10, 10, 5, 5),
                  (50, 50, 60, 60)):
        assert _pintados(png, caixa, H) == _antes(png, caixa, H), caixa
