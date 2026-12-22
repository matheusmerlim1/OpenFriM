"""Ícones adicionais (resultados, vistas, perfis…) desenhados com QPainter."""
from __future__ import annotations
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPolygonF
from interface.esboco.constantes import COR_LINK


def _icone_extra(nome, p, pen, ponto, azul, cinza, laranja):
    """Ícones das ferramentas novas (linha de centro, arcos, aparar, deslocar, espelhar, padrões…)."""
    tracejado = Qt.DashDotLine
    if nome == "linha_centro":
        pen(azul, 2.0, tracejado)
        p.drawLine(QPointF(5, 27), QPointF(27, 5))
    elif nome == "linha_meio":
        pen(azul, 2.4)
        p.drawLine(QPointF(5, 27), QPointF(27, 5))
        ponto(16, 16)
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
    elif nome == "rodar":
        p.setBrush(QColor("#2e7d32"))
        pen(QColor("#1b5e20"), 1.2)
        p.drawPolygon(QPolygonF([QPointF(9, 5), QPointF(27, 16), QPointF(9, 27)]))
        p.setBrush(Qt.NoBrush)
    elif nome == "norma":                                  # verificar: viga I + selo verde de aprovado
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.1)
        p.drawPolygon(QPolygonF([QPointF(2, 6), QPointF(20, 6), QPointF(20, 9), QPointF(12.5, 9), QPointF(12.5, 19),
                                 QPointF(20, 19), QPointF(20, 22), QPointF(2, 22), QPointF(2, 19), QPointF(9.5, 19),
                                 QPointF(9.5, 9), QPointF(2, 9)]))
        p.setBrush(QColor("#2e7d32"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(22, 21), 8, 8)
        pen(QColor("white"), 2.4)
        p.setBrush(Qt.NoBrush)
        p.drawPolyline(QPolygonF([QPointF(18, 21), QPointF(21, 24.5), QPointF(26.5, 17)]))
    elif nome == "comparar":                               # duas normas lado a lado, setas de comparação
        p.setBrush(QColor("#fff8e1"))
        pen(cinza, 1.3)
        p.drawRect(QRectF(2, 4, 11, 16))
        p.drawRect(QRectF(19, 4, 11, 16))
        f = p.font()
        f.setPixelSize(8)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(2, 4, 11, 16), Qt.AlignCenter, "A")
        p.drawText(QRectF(19, 4, 11, 16), Qt.AlignCenter, "B")
        pen(laranja, 1.8)
        p.drawLine(QPointF(7, 25), QPointF(25, 25))
        p.drawPolyline(QPolygonF([QPointF(10, 22), QPointF(7, 25), QPointF(10, 28)]))
        p.drawPolyline(QPolygonF([QPointF(22, 22), QPointF(25, 25), QPointF(22, 28)]))
    elif nome in ("vista_iso", "vista_xy", "vista_xz", "vista_yz"):   # cubo com a face vista + setas do plano
        F = QPolygonF([QPointF(4, 13), QPointF(18, 13), QPointF(18, 27), QPointF(4, 27)])        # frontal (XZ)
        T = QPolygonF([QPointF(4, 13), QPointF(11, 6), QPointF(25, 6), QPointF(18, 13)])         # superior (XY)
        D = QPolygonF([QPointF(18, 13), QPointF(25, 6), QPointF(25, 20), QPointF(18, 27)])       # direita (YZ)
        face = {"vista_xz": F, "vista_xy": T, "vista_yz": D}.get(nome)
        for poli in (F, T, D):
            p.setBrush(QColor(66, 165, 245, 170) if poli is face else QColor(236, 239, 241, 200))
            pen(cinza, 1.2)
            p.drawPolygon(poli)
        vx, vy, vz = QColor("#d32f2f"), QColor("#2e7d32"), QColor("#1565c0")
        o = QPointF(4, 27)

        def seta(cor, a, b):
            pen(cor, 2.0)
            p.drawLine(a, b)
            dx, dy = b.x() - a.x(), b.y() - a.y()
            n = (dx * dx + dy * dy) ** 0.5 or 1
            ux, uy = dx / n, dy / n
            p.setBrush(cor)
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([b, QPointF(b.x() - 4 * ux + 2.4 * uy, b.y() - 4 * uy - 2.4 * ux),
                                     QPointF(b.x() - 4 * ux - 2.4 * uy, b.y() - 4 * uy + 2.4 * ux)]))
            p.setBrush(Qt.NoBrush)
        eixos = {"vista_iso": "xyz", "vista_xy": "xy", "vista_xz": "xz", "vista_yz": "yz"}[nome]
        if "x" in eixos:
            seta(vx, o, QPointF(31, 27))
        if "y" in eixos:
            seta(vy, o, QPointF(15, 16) if nome != "vista_yz" else QPointF(14, 17))
        if "z" in eixos:
            seta(vz, o, QPointF(4, 1))
    elif nome == "razao":                                  # barra pintada pelas faixas do SAP (verde → vermelho)
        for k, c in enumerate(("#00e5ff", "#43a047", "#fdd835", "#fb8c00", "#e53935")):
            pen(QColor(c), 5.0)
            p.drawLine(QPointF(3 + k * 5.2, 26 - k * 4.4), QPointF(3 + (k + 1) * 5.2, 26 - (k + 1) * 4.4))
        f = p.font()
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        pen(QColor("#212121"))
        p.drawText(QRectF(0, 0, 18, 12), Qt.AlignLeft, "≤1")
    elif nome == "sem_resultado":                          # estrutura cinza, sem cores
        pen(cinza, 2.4)
        p.drawPolyline(QPolygonF([QPointF(5, 27), QPointF(5, 8), QPointF(27, 8), QPointF(27, 27)]))
        p.drawLine(QPointF(5, 17), QPointF(27, 17))
        pen(QColor("#c62828"), 2.0)
        p.drawEllipse(QPointF(22, 22), 6, 6)
        p.drawLine(QPointF(18, 26), QPointF(26, 18))
    elif nome == "filtro":                                 # funil
        p.setBrush(QColor(21, 101, 192, 70))
        pen(azul, 1.6)
        p.drawPolygon(QPolygonF([QPointF(3, 5), QPointF(29, 5), QPointF(19, 16), QPointF(19, 26), QPointF(13, 29),
                                 QPointF(13, 16)]))
    elif nome == "opcoes_grafico":                         # controles deslizantes
        for y, x in ((8, 10), (16, 22), (24, 14)):
            pen(cinza, 1.8)
            p.drawLine(QPointF(3, y), QPointF(29, y))
            p.setBrush(laranja)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(x, y), 3.2, 3.2)
        p.setBrush(Qt.NoBrush)
    elif nome == "dividir":                                # duas vistas lado a lado
        pen(cinza, 1.6)
        p.drawRect(QRectF(2, 6, 28, 20))
        p.drawLine(QPointF(16, 6), QPointF(16, 26))
        pen(azul, 1.8)
        p.drawLine(QPointF(5, 22), QPointF(13, 10))
        p.drawPolyline(QPolygonF([QPointF(19, 22), QPointF(23, 12), QPointF(27, 22)]))
    elif nome == "meus_perfis":                            # perfil I + sinal de mais
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.1)
        p.drawPolygon(QPolygonF([QPointF(2, 4), QPointF(20, 4), QPointF(20, 8), QPointF(13, 8), QPointF(13, 22),
                                 QPointF(20, 22), QPointF(20, 26), QPointF(2, 26), QPointF(2, 22), QPointF(9, 22),
                                 QPointF(9, 8), QPointF(2, 8)]))
        pen(QColor("#2e7d32"), 3.0)
        p.drawLine(QPointF(25, 14), QPointF(25, 28))
        p.drawLine(QPointF(18, 21), QPointF(32, 21))
    elif nome == "secao":
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        p.drawPolygon(QPolygonF([QPointF(6, 5), QPointF(26, 5), QPointF(26, 9), QPointF(18, 9), QPointF(18, 23),
                                 QPointF(26, 23), QPointF(26, 27), QPointF(6, 27), QPointF(6, 23), QPointF(14, 23),
                                 QPointF(14, 9), QPointF(6, 9)]))
        p.setBrush(Qt.NoBrush)
        ponto(16, 5)
    elif nome == "material":
        p.setBrush(QColor("#b0bec5"))
        pen(cinza, 1.2)
        p.drawPolygon(QPolygonF([QPointF(4, 22), QPointF(12, 14), QPointF(28, 14), QPointF(20, 22)]))
        p.drawPolygon(QPolygonF([QPointF(4, 22), QPointF(20, 22), QPointF(20, 27), QPointF(4, 27)]))
        p.setBrush(Qt.NoBrush)
    elif nome in ("combinacao", "padrao"):
        f = p.font()
        f.setPixelSize(12 if nome == "combinacao" else 14)
        f.setBold(True)
        p.setFont(f)
        pen(azul)
        p.drawText(QRectF(1, 4, 30, 24), Qt.AlignCenter, "Σγ" if nome == "combinacao" else "P")
    elif nome == "tabela":
        pen(cinza, 1.2)
        p.drawRect(QRectF(4, 6, 24, 20))
        for y in (11, 16, 21):
            p.drawLine(QPointF(4, y), QPointF(28, y))
        p.drawLine(QPointF(12, 6), QPointF(12, 26))
    elif nome == "relacao":
        pen(azul, 2.0)
        p.drawLine(QPointF(4, 22), QPointF(20, 22))
        f = p.font()
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        pen(laranja)
        p.drawText(QRectF(14, 2, 18, 16), Qt.AlignCenter, "⊥")
    elif nome == "fadiga":                                 # ciclos de tensão (senoide) + trinca vermelha
        pen(azul, 2.0)
        cam = QPainterPath(QPointF(2, 16))
        for k in range(4):
            x = 2 + 7 * k
            y = 6 if k % 2 == 0 else 26                    # meio ciclo para cima, meio para baixo
            cam.cubicTo(QPointF(x + 2, y), QPointF(x + 5, y), QPointF(x + 7, 16))
        p.drawPath(cam)
        pen(QColor("#c62828"), 2.0)
        p.drawPolyline(QPolygonF([QPointF(20, 20), QPointF(23, 24), QPointF(21, 27), QPointF(25, 30)]))
    elif nome == "animar":                                 # deformadas sucessivas + botão play
        for k, cor in enumerate(("#cfd8dc", "#90a4ae", "#1565c0")):
            pen(QColor(cor), 2.0)
            p.drawLine(QPointF(3, 8), QPointF(20, 8 + 5 * k))
        p.setBrush(laranja)
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(17, 18), QPointF(29, 24), QPointF(17, 30)]))
        p.setBrush(Qt.NoBrush)
    elif nome == "icamento":                               # gancho, 2 lingas e a peça içada
        pen(cinza, 2.0)
        p.drawArc(QRectF(13, 1, 6, 6), 180 * 16, 270 * 16)
        pen(azul, 1.6)
        p.drawLine(QPointF(16, 7), QPointF(5, 19))
        p.drawLine(QPointF(16, 7), QPointF(27, 19))
        p.setBrush(QColor("#ffca28"))
        pen(cinza, 1.4)
        p.drawRect(QRectF(3, 19, 26, 9))
        p.setBrush(Qt.NoBrush)
        ponto(5, 19)
        ponto(27, 19)
    elif nome == "diagnostico":                            # lupa sobre a barra vermelha + "!" (o que falha)
        pen(QColor("#c62828"), 3.0)
        p.drawLine(QPointF(2, 27), QPointF(14, 27))
        pen(cinza, 2.0)
        p.setBrush(QColor("#fff8e1"))
        p.drawEllipse(QPointF(17, 13), 9, 9)
        p.setBrush(Qt.NoBrush)
        pen(cinza, 3.0)
        p.drawLine(QPointF(23.5, 19.5), QPointF(29, 25))
        pen(QColor("#c62828"), 2.4)
        p.drawLine(QPointF(17, 8), QPointF(17, 14.5))
        ponto(17, 18, QColor("#c62828"))
