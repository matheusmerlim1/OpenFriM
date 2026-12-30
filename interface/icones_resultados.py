"""Ícones de análise, resultados e vistas (rodar, norma, comparar, vistas, razão, filtro, dividir a tela, perfis,
material, combinação, tabela, relação, fadiga, animar, içamento, diagnóstico) desenhados com QPainter — parte de
interface/icones_extra._icone_extra."""
from __future__ import annotations
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPolygonF


def _icone_resultados(nome, p, pen, ponto, azul, cinza, laranja) -> bool:
    """Desenha o ícone de nome; False se não é um destes."""
    if nome == "rodar":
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
        cores_iso = {id(F): QColor(100, 181, 246, 170), id(T): QColor(129, 199, 132, 170),
                     id(D): QColor(239, 154, 154, 170)}               # 3D: as três faces, cada uma na cor do eixo
        for poli in (F, T, D):
            p.setBrush(cores_iso[id(poli)] if nome == "vista_iso" else
                       QColor(66, 165, 245, 170) if poli is face else QColor(236, 239, 241, 200))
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
        if nome == "vista_iso":                    # 3D: a órbita (girar à vontade) em volta do cubo
            pen(laranja, 2.0)
            p.drawArc(QRectF(1, 9, 30, 12), 200 * 16, 220 * 16)
            p.setBrush(laranja)
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([QPointF(29, 11), QPointF(24, 9.5), QPointF(27.5, 14.5)]))
            p.setBrush(Qt.NoBrush)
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
    elif nome == "dividir_tela":                           # duas vistas lado a lado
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
    elif nome == "material":          # corpo de prova de tração (osso) e o grau do aço — não lembra chapa (29/dez)
        p.setBrush(QColor("#90caf9"))
        pen(azul, 1.3)
        p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in (
            (2, 3), (9, 3), (12, 7), (20, 7), (23, 3), (30, 3), (30, 15), (23, 15), (20, 11), (12, 11), (9, 15),
            (2, 15))]))
        p.setBrush(Qt.NoBrush)
        f = p.font()
        f.setPixelSize(12)
        f.setBold(True)
        p.setFont(f)
        pen(laranja)
        p.drawText(QRectF(0, 16, 32, 15), Qt.AlignCenter, "A36")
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
    elif nome in ("lista_material", "excel_lista"):        # lista de corte: perfil I no topo + linhas com quantidade
        p.setBrush(QColor("white"))
        pen(cinza, 1.6)
        p.drawRect(QRectF(5, 3, 22, 26))
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 0.9)
        p.drawPolygon(QPolygonF([QPointF(9, 6), QPointF(23, 6), QPointF(23, 8), QPointF(17, 8), QPointF(17, 10),
                                 QPointF(23, 10), QPointF(23, 12), QPointF(9, 12), QPointF(9, 10), QPointF(15, 10),
                                 QPointF(15, 8), QPointF(9, 8)]))
        for y in (16, 20.5, 25):
            ponto(9.5, y, laranja)
            pen(azul, 1.6)
            p.drawLine(QPointF(12.5, y), QPointF(24, y))
        if nome == "excel_lista":                          # selo verde do Excel
            p.setBrush(QColor("#2e7d32"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(17, 17, 14, 14), 2, 2)
            pen(QColor("white"), 2.0)
            p.drawLine(QPointF(20.5, 20.5), QPointF(27.5, 27.5))
            p.drawLine(QPointF(27.5, 20.5), QPointF(20.5, 27.5))
    else:
        return False
    return True
