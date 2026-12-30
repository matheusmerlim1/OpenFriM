"""Ícones adicionais (resultados, vistas, perfis…) desenhados com QPainter."""
from __future__ import annotations
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPolygonF
from interface.esboco.constantes import COR_LINK
from interface.icones_resultados import _icone_resultados


def _icone_extra(nome, p, pen, ponto, azul, cinza, laranja):
    """Ícones das ferramentas novas (linha de centro, arcos, aparar, deslocar, espelhar, padrões…)."""
    tracejado = Qt.DashDotLine
    if nome == "linha_centro":
        pen(azul, 2.0, tracejado)
        p.drawLine(QPointF(5, 27), QPointF(27, 5))
    elif nome == "linha_meio":                    # linha deitada que nasce do meio: o meio marcado e as duas metades
        pen(azul, 2.4)                            # iguais (tracinhos), a seta mostra o arraste a partir do meio
        p.drawLine(QPointF(3, 22), QPointF(29, 22))
        pen(cinza, 1.4)
        for x in (9.5, 22.5):
            p.drawLine(QPointF(x - 1.5, 25.5), QPointF(x + 1.5, 18.5))
        pen(laranja, 1.6, Qt.DashLine)
        p.drawLine(QPointF(16, 22), QPointF(16, 6))
        ponto(16, 22)
        pen(laranja, 1.8)
        p.drawLine(QPointF(16, 6), QPointF(27, 6))
        p.setBrush(laranja)
        p.drawPolygon(QPolygonF([QPointF(29, 6), QPointF(25, 3.5), QPointF(25, 8.5)]))
        p.setBrush(Qt.NoBrush)
    elif nome == "ret_centro":
        pen(azul, 2.0)
        p.drawRect(QRectF(5, 8, 22, 16))
        pen(cinza, 1.0, Qt.DashLine)
        p.drawLine(QPointF(5, 8), QPointF(27, 24))
        p.drawLine(QPointF(27, 8), QPointF(5, 24))
        ponto(16, 16)
    elif nome == "ret_3p":
        pen(azul, 2.0)
        p.drawPolygon(QPolygonF([QPointF(4, 20), QPointF(18, 6), QPointF(28, 16), QPointF(14, 30)]))
        for x, y in ((4, 20), (18, 6), (28, 16)):
            ponto(x, y)
    elif nome == "ponto":
        ponto(16, 16)
        pen(azul, 1.4)
        p.drawLine(QPointF(16, 6), QPointF(16, 11))
        p.drawLine(QPointF(16, 21), QPointF(16, 26))
        p.drawLine(QPointF(6, 16), QPointF(11, 16))
        p.drawLine(QPointF(21, 16), QPointF(26, 16))
    elif nome == "circulo":
        pen(azul, 2.2)
        p.drawEllipse(QPointF(16, 16), 11, 11)
        ponto(16, 16)
    elif nome in ("arco_centro", "arco_3p", "arco_tangente"):
        pen(azul, 2.2)
        p.drawArc(QRectF(5, 7, 22, 22), 0 * 16, 180 * 16)
        if nome == "arco_centro":
            ponto(16, 18)
            ponto(5, 18)
            ponto(27, 18)
        elif nome == "arco_3p":
            for x, y in ((5, 18), (27, 18), (16, 7)):
                ponto(x, y)
        else:
            pen(cinza, 2.0)
            p.drawLine(QPointF(27, 18), QPointF(27, 30))
            ponto(27, 18)
    elif nome == "aparar":
        pen(azul, 2.0)
        p.drawLine(QPointF(4, 16), QPointF(28, 16))
        p.drawLine(QPointF(10, 4), QPointF(10, 28))
        pen(QColor("#c62828"), 2.2)
        p.drawLine(QPointF(16, 10), QPointF(26, 22))
        p.drawLine(QPointF(26, 10), QPointF(16, 22))
    elif nome == "tesoura":                                # tesoura sobre a linha; o trecho cortado em vermelho
        pen(azul, 2.0)
        p.drawLine(QPointF(2, 26), QPointF(12, 26))
        pen(QColor("#e53935"), 3.0)
        p.drawLine(QPointF(12, 26), QPointF(30, 26))
        pen(cinza, 2.2)
        p.drawLine(QPointF(9, 15), QPointF(29, 3))
        p.drawLine(QPointF(9, 7), QPointF(29, 19))
        pen(laranja, 2.0)
        p.drawEllipse(QPointF(6, 6), 3.6, 3.6)
        p.drawEllipse(QPointF(6, 16), 3.6, 3.6)
    elif nome == "dividir":                                # linha partida em duas por um ponto
        pen(azul, 2.2)
        p.drawLine(QPointF(3, 22), QPointF(14, 14))
        pen(QColor("#00897b"), 2.2)
        p.drawLine(QPointF(18, 11), QPointF(29, 3))
        ponto(16, 12.5)
        pen(cinza, 1.2)
        p.drawLine(QPointF(16, 18), QPointF(16, 30))
    elif nome == "estender":
        pen(azul, 2.0)
        p.drawLine(QPointF(4, 16), QPointF(15, 16))
        p.drawLine(QPointF(27, 4), QPointF(27, 28))
        pen(laranja, 1.8, Qt.DashLine)
        p.drawLine(QPointF(15, 16), QPointF(26, 16))
    elif nome == "deslocar":
        pen(azul, 2.0)
        p.drawPolyline(QPolygonF([QPointF(4, 26), QPointF(4, 12), QPointF(20, 12)]))
        pen(laranja, 2.0)
        p.drawPolyline(QPolygonF([QPointF(10, 26), QPointF(10, 18), QPointF(20, 18)]))
    elif nome == "espelhar":
        pen(cinza, 1.6, tracejado)
        p.drawLine(QPointF(16, 3), QPointF(16, 29))
        pen(azul, 2.0)
        p.drawPolyline(QPolygonF([QPointF(13, 8), QPointF(5, 14), QPointF(12, 24)]))
        pen(laranja, 2.0)
        p.drawPolyline(QPolygonF([QPointF(19, 8), QPointF(27, 14), QPointF(20, 24)]))
    elif nome == "padrao_linear":
        for k, x in enumerate((5, 14, 23)):
            pen(azul if k == 0 else laranja, 2.0)
            p.drawRect(QRectF(x, 12, 5, 8))
    elif nome == "padrao_circular":
        import math as _m
        for k in range(6):
            t = k * _m.pi / 3
            pen(azul if k == 0 else laranja, 2.0)
            p.drawEllipse(QPointF(16 + 10 * _m.cos(t), 16 + 10 * _m.sin(t)), 2.5, 2.5)
        ponto(16, 16, cinza)
    elif nome == "converter":
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.2)
        p.drawPolygon(QPolygonF([QPointF(6, 10), QPointF(18, 4), QPointF(28, 10), QPointF(16, 16)]))
        p.setBrush(Qt.NoBrush)
        pen(azul, 2.4)
        p.drawLine(QPointF(6, 24), QPointF(26, 24))
        pen(laranja, 1.4, Qt.DashLine)
        p.drawLine(QPointF(16, 17), QPointF(16, 23))
    elif nome == "construcao":
        pen(laranja, 2.2, Qt.DashLine)
        p.drawLine(QPointF(5, 27), QPointF(27, 5))
    elif nome == "fixacao":                                   # engaste: base hachurada
        pen(cinza, 2.2)
        p.drawLine(QPointF(16, 4), QPointF(16, 20))
        p.setBrush(QColor("#2e7d32"))
        p.drawPolygon(QPolygonF([QPointF(16, 20), QPointF(8, 27), QPointF(24, 27)]))
        p.setBrush(Qt.NoBrush)
        pen(QColor("#2e7d32"), 1.4)
        for x in (6, 12, 18, 24):
            p.drawLine(QPointF(x, 30), QPointF(x + 4, 27))
    elif nome == "link":                                      # duas peças soltas presas por um link tracejado
        pen(cinza, 2.4)
        p.drawLine(QPointF(3, 25), QPointF(14, 25))
        p.drawLine(QPointF(18, 7), QPointF(29, 7))
        pen(QColor(COR_LINK), 2.2, Qt.DashLine)
        p.drawLine(QPointF(13, 24), QPointF(19, 8))
        ponto(13, 24, QColor(COR_LINK))
        ponto(19, 8, QColor(COR_LINK))
    elif nome in ("forca", "gravidade"):
        cor = QColor("#c62828") if nome == "forca" else QColor("#6a1b9a")
        pen(cor, 2.4)
        p.drawLine(QPointF(16, 4), QPointF(16, 22))
        p.setBrush(cor)
        p.drawPolygon(QPolygonF([QPointF(16, 28), QPointF(11, 20), QPointF(21, 20)]))
        p.setBrush(Qt.NoBrush)
        if nome == "gravidade":
            f = p.font()
            f.setPixelSize(10)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(18, 2, 14, 12), Qt.AlignLeft, "g")
    elif nome == "distribuida":
        pen(cinza, 2.0)
        p.drawLine(QPointF(4, 27), QPointF(28, 27))
        pen(QColor("#c62828"), 1.6)
        p.drawLine(QPointF(4, 8), QPointF(28, 8))
        for x in (6, 13, 20, 27):
            p.drawLine(QPointF(x, 8), QPointF(x, 22))
            p.drawPolyline(QPolygonF([QPointF(x - 2.5, 19), QPointF(x, 23), QPointF(x + 2.5, 19)]))
    elif nome == "valores_cargas":                        # setas de carga com o número em cima (16/dez)
        pen(QColor("#c62828"), 1.6)
        p.drawLine(QPointF(4, 16), QPointF(28, 16))
        for x in (6, 16, 26):
            p.drawLine(QPointF(x, 16), QPointF(x, 27))
            p.drawPolyline(QPolygonF([QPointF(x - 2.5, 24), QPointF(x, 28), QPointF(x + 2.5, 24)]))
        f = p.font()
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        pen(QColor("#ad1457"), 1.0)
        p.drawText(QRectF(2, 0, 28, 14), Qt.AlignCenter, "1,5")
    elif nome == "legenda":                               # 3 traços coloridos com o texto ao lado (22/dez)
        for y, cor in ((8, "#1f77b4"), (16, "#ff7f0e"), (24, "#2ca02c")):
            pen(QColor(cor), 3.0)
            p.drawLine(QPointF(3, y), QPointF(10, y))
            pen(QColor("#607d8b"), 1.6)
            p.drawLine(QPointF(14, y), QPointF(29, y))
    elif nome in ("area", "carga_area"):                  # painel em perspectiva (laje) entre vigas
        p.setBrush(QColor(102, 187, 106, 110))
        pen(QColor("#2e7d32"), 1.6)
        p.drawPolygon(QPolygonF([QPointF(4, 22), QPointF(14, 26), QPointF(28, 18), QPointF(18, 14)]))
        p.setBrush(Qt.NoBrush)
        if nome == "carga_area":
            pen(QColor("#c62828"), 1.5)
            for x, y in ((9, 4), (16, 2), (23, 4)):
                p.drawLine(QPointF(x, y), QPointF(x, y + 12))
                p.drawPolyline(QPolygonF([QPointF(x - 2, y + 9), QPointF(x, y + 12), QPointF(x + 2, y + 9)]))
        else:
            pen(cinza, 2.2)
            p.drawLine(QPointF(4, 22), QPointF(4, 8))
            p.drawLine(QPointF(28, 18), QPointF(28, 4))
            p.drawLine(QPointF(14, 26), QPointF(14, 12))
    elif nome == "vento":                                 # rajadas batendo numa coluna
        pen(cinza, 2.4)
        p.drawLine(QPointF(26, 4), QPointF(26, 28))
        pen(QColor("#1565c0"), 1.8)
        for y, x1 in ((9, 20), (16, 22), (23, 18)):
            p.drawLine(QPointF(3, y), QPointF(x1, y))
            p.drawPolyline(QPolygonF([QPointF(x1 - 3, y - 2.5), QPointF(x1, y), QPointF(x1 - 3, y + 2.5)]))
        p.drawArc(QRectF(2, 4, 6, 5), 90 * 16, 180 * 16)
    else:
        _icone_resultados(nome, p, pen, ponto, azul, cinza, laranja)
