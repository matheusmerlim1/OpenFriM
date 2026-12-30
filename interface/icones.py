"""Ícones desenhados no código (QPainter) para os comandos do programa."""
from __future__ import annotations
import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from interface.icones_concreto import _icone_concreto
from interface.icones_detalhe import _icone_detalhe
from interface.icones_extra import _icone_extra
from interface.icones_perfil import _icone_perfil
from interface.icones_unicos import _icone_unicos
from interface.icones_otimizada import _icone_novo


# ---- ícones desenhados (no estilo dos ícones do SOLIDWORKS: traço simples, ponto nas extremidades) --------------
_FEITOS: dict = {}               # (nome, tam) → QPixmap já desenhado (tempo r44)


def icone(nome: str, tam: int = 32) -> QIcon:
    """Ícone do comando nome (tam × tam px). O desenho só depende de (nome, tam): sai 1× por sessão — cada janela
    pedia ~220 (~19 ms de QPainter) e a árvore pede de novo a cada atualização. QIcon novo a cada chamada (quem o
    alterar não muda o dos outros)."""
    px = _FEITOS.get((nome, tam))
    if px is None:
        px = _FEITOS[(nome, tam)] = _desenhar(nome, tam)
    return QIcon(px)


def _desenhar(nome: str, tam: int) -> QPixmap:
    px = QPixmap(tam, tam)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    s = tam / 32.0
    p.scale(s, s)
    azul, cinza, laranja = QColor("#1565c0"), QColor("#455a64"), QColor("#ef6c00")

    def pen(cor, w=2.0, estilo=Qt.SolidLine):
        q = QPen(cor, w, estilo)
        q.setCapStyle(Qt.RoundCap)
        q.setJoinStyle(Qt.RoundJoin)
        p.setPen(q)

    def ponto(x, y, cor=laranja):
        p.setBrush(cor)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(x, y), 2.6, 2.6)
        p.setBrush(Qt.NoBrush)

    def plano(cor=QColor(120, 170, 230, 90)):
        p.setBrush(cor)
        pen(azul, 1.5)
        p.drawPolygon(QPolygonF([QPointF(3, 24), QPointF(11, 14), QPointF(29, 14), QPointF(21, 24)]))
        p.setBrush(Qt.NoBrush)

    if nome == "esboco":
        plano()
        pen(cinza, 2.2)
        p.drawLine(QPointF(12, 21), QPointF(26, 5))
        p.setBrush(QColor("#ffca28"))
        p.drawPolygon(QPolygonF([QPointF(24, 3), QPointF(28, 7), QPointF(26, 9), QPointF(22, 5)]))
        ponto(12, 21)
    elif nome == "res_desloc":                                # viga original tracejada + deformada
        pen(cinza, 1.6, Qt.DashLine)
        p.drawLine(QPointF(4, 10), QPointF(28, 10))
        pen(azul, 2.6)
        p.drawPolyline(QPolygonF([QPointF(4, 10), QPointF(10, 13), QPointF(16, 17), QPointF(22, 21), QPointF(28, 24)]))
        pen(laranja, 1.8)
        p.drawLine(QPointF(28, 11), QPointF(28, 22))
        p.drawLine(QPointF(26, 19), QPointF(28, 22))
        p.drawLine(QPointF(30, 19), QPointF(28, 22))
        p.setBrush(cinza)
        p.setPen(Qt.NoPen)
        p.drawRect(1, 5, 3, 12)
        p.setBrush(Qt.NoBrush)
    elif nome == "res_esforco":                               # diagrama de momento
        pen(cinza, 2.0)
        p.drawLine(QPointF(3, 22), QPointF(29, 22))
        p.setBrush(QColor(239, 108, 0, 110))
        pen(laranja, 1.8)
        p.drawPolygon(QPolygonF([QPointF(3, 22), QPointF(3, 6), QPointF(29, 22)]))
        p.setBrush(Qt.NoBrush)
        pen(azul, 1.4)
        for x in (9, 15, 21):
            p.drawLine(QPointF(x, 22), QPointF(x, 22 - (29 - x) * 16 / 26))
    elif nome == "res_tensao":                                # barra de cores (jet)
        for k, c in enumerate(("#d50000", "#ff6d00", "#ffd600", "#00c853", "#00b0ff", "#2962ff")):
            p.setBrush(QColor(c))
            p.setPen(Qt.NoPen)
            p.drawRect(6, 3 + k * 4.4, 9, 4.6)
        p.setBrush(Qt.NoBrush)
        pen(cinza, 1.2)
        p.drawRect(6, 3, 9, 26.4)
        for k in range(4):
            p.drawLine(QPointF(17, 4 + k * 8.4), QPointF(26, 4 + k * 8.4))
    elif nome == "relatorio":                                 # folha com linhas e um gráfico
        pen(cinza, 1.8)
        p.setBrush(QColor("white"))
        p.drawPolygon(QPolygonF([QPointF(7, 3), QPointF(21, 3), QPointF(26, 8), QPointF(26, 29), QPointF(7, 29)]))
        p.setBrush(Qt.NoBrush)
        pen(azul, 1.6)
        for y in (10, 14, 18):
            p.drawLine(QPointF(10, y), QPointF(22, y))
        pen(laranja, 2.0)
        p.drawPolyline(QPolygonF([QPointF(10, 26), QPointF(14, 22), QPointF(18, 24), QPointF(23, 20)]))
    elif nome == "figura_u":                                  # planta com barras em faixas de cor
        for x0, y0, x1, y1, cor in ((4, 8, 28, 8, "#ff8c00"), (4, 8, 4, 26, "#e00000"), (28, 8, 28, 26, "#22b14c"),
                                    (4, 26, 28, 26, "#00e5ff")):
            pen(QColor(cor), 3.2)
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        p.setBrush(QColor("#c0392b"))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(4, 26), QPointF(0, 31), QPointF(8, 31)]))
        p.setBrush(Qt.NoBrush)
    elif nome == "esboco3d":                                  # três eixos + linha no espaço
        pen(QColor("#d32f2f"), 2.0)
        p.drawLine(QPointF(8, 24), QPointF(22, 24))
        pen(QColor("#388e3c"), 2.0)
        p.drawLine(QPointF(8, 24), QPointF(8, 10))
        pen(azul, 2.0)
        p.drawLine(QPointF(8, 24), QPointF(2, 30))
        pen(cinza, 2.4)
        p.drawLine(QPointF(12, 18), QPointF(28, 5))
        ponto(12, 18)
        ponto(28, 5)
    elif nome == "linha":
        pen(azul, 2.4)
        p.drawLine(QPointF(6, 26), QPointF(26, 6))
        ponto(6, 26)
        ponto(26, 6)
    elif nome == "retangulo":
        pen(azul, 2.2)
        p.drawRect(QRectF(5, 8, 22, 16))
        for x, y in ((5, 8), (27, 8), (27, 24), (5, 24)):
            ponto(x, y)
    elif nome == "selecionar":
        p.setBrush(QColor("white"))
        pen(QColor("black"), 1.6)
        p.drawPolygon(QPolygonF([QPointF(8, 4), QPointF(8, 25), QPointF(13, 20), QPointF(17, 28), QPointF(20, 27),
                                 QPointF(16, 19), QPointF(23, 19)]))
    elif nome == "cota":
        pen(cinza, 1.4)
        p.drawLine(QPointF(5, 8), QPointF(5, 26))
        p.drawLine(QPointF(27, 8), QPointF(27, 26))
        pen(azul, 1.6)
        p.drawLine(QPointF(6, 18), QPointF(26, 18))
        p.setBrush(azul)
        p.drawPolygon(QPolygonF([QPointF(6, 18), QPointF(11, 15.5), QPointF(11, 20.5)]))
        p.drawPolygon(QPolygonF([QPointF(26, 18), QPointF(21, 15.5), QPointF(21, 20.5)]))
        p.setBrush(Qt.NoBrush)
        f = p.font()
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        pen(azul)
        p.drawText(QRectF(6, 3, 20, 12), Qt.AlignCenter, "25")
    elif nome == "apagar":
        pen(QColor("#c62828"), 3.0)
        p.drawLine(QPointF(8, 8), QPointF(24, 24))
        p.drawLine(QPointF(24, 8), QPointF(8, 24))
    elif nome == "plano":
        plano(QColor(120, 170, 230, 140))
        pen(azul, 1.2, Qt.DashLine)
        p.drawLine(QPointF(16, 2), QPointF(16, 13))
        f = p.font()
        f.setPixelSize(9)
        f.setBold(True)
        p.setFont(f)
        pen(cinza)
        p.drawText(QRectF(18, 1, 14, 11), Qt.AlignLeft, "+")
    elif nome == "normal":                        # plano visto de frente (quadrado) e a normal apontando para quem
        p.setBrush(QColor(120, 170, 230, 90))     # olha (⊙); 30/dez: era o plano em perspectiva, quase o "Plano"
        pen(azul, 1.5)
        p.drawRect(QRectF(5, 5, 22, 22))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 2.2)
        p.drawEllipse(QPointF(16, 16), 6, 6)
        p.setBrush(laranja)
        p.drawEllipse(QPointF(16, 16), 2.4, 2.4)
        p.setBrush(Qt.NoBrush)
    elif nome in ("estr_perfil", "res_perfil"):              # viga I em perspectiva (cinza ou colorida)
        frente = [QPointF(3, 12), QPointF(13, 12), QPointF(13, 14.5), QPointF(9.2, 14.5), QPointF(9.2, 23.5),
                  QPointF(13, 23.5), QPointF(13, 26), QPointF(3, 26), QPointF(3, 23.5), QPointF(6.8, 23.5),
                  QPointF(6.8, 14.5), QPointF(3, 14.5)]
        if nome == "res_perfil":
            from PySide6.QtGui import QLinearGradient
            g = QLinearGradient(QPointF(6, 0), QPointF(30, 0))
            for t, c in ((0, "#2962ff"), (0.35, "#00c853"), (0.65, "#ffd600"), (1, "#d50000")):
                g.setColorAt(t, QColor(c))
            p.setBrush(g)
        else:
            p.setBrush(QColor("#b0bec5"))
        pen(cinza, 1.1)
        p.drawPolygon(QPolygonF([QPointF(3, 12), QPointF(13, 12), QPointF(29, 4), QPointF(19, 4)]))   # mesa de cima
        p.drawPolygon(QPolygonF([QPointF(13, 12), QPointF(13, 14.5), QPointF(29, 6.5), QPointF(29, 4)]))
        p.setBrush(QColor("#78909c") if nome == "estr_perfil" else QColor("#90caf9"))
        p.drawPolygon(QPolygonF(frente))
        if nome == "res_perfil":                              # barra de cores da legenda (30/dez: ≠ Estrutura)
            for i, c in enumerate(("#d50000", "#ffd600", "#00c853", "#2962ff")):
                p.setBrush(QColor(c))
                pen(cinza, 0.8)
                p.drawRect(QRectF(22, 13 + 4 * i, 6, 4))
    elif nome in ("estr_linha", "res_linha"):                 # só o eixo (linhas), com nós
        if nome == "res_linha":
            for k, c in enumerate(("#2962ff", "#00c853", "#ffd600", "#ff6d00", "#d50000")):
                pen(QColor(c), 3.2)
                p.drawLine(QPointF(4 + k * 4.8, 26 - k * 4), QPointF(4 + (k + 1) * 4.8, 26 - (k + 1) * 4))
        else:
            pen(cinza, 2.6)
            p.drawLine(QPointF(4, 26), QPointF(28, 6))
        ponto(4, 26, azul)
        ponto(28, 6, azul)
    elif nome == "diagrama":                                  # diagrama de esforço preenchido (+/−), como no SAP
        pen(cinza, 2.0)
        p.drawLine(QPointF(3, 16), QPointF(29, 16))
        p.setBrush(QColor(213, 0, 0, 150))
        pen(QColor("#b71c1c"), 1.2)
        p.drawPolygon(QPolygonF([QPointF(3, 16), QPointF(3, 5), QPointF(16, 16)]))
        p.setBrush(QColor(41, 98, 255, 150))
        pen(QColor("#0d47a1"), 1.2)
        p.drawPolygon(QPolygonF([QPointF(16, 16), QPointF(29, 27), QPointF(29, 16)]))
        p.setBrush(Qt.NoBrush)
    elif nome == "valores":                                   # etiqueta com número
        p.setBrush(QColor("#fffde7"))
        pen(cinza, 1.4)
        p.drawRoundedRect(QRectF(2, 9, 28, 14), 3, 3)
        f = p.font()
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        pen(QColor("#212121"))
        p.drawText(QRectF(2, 9, 28, 14), Qt.AlignCenter, "1,23")
        pen(laranja, 1.6)
        p.drawLine(QPointF(9, 23), QPointF(6, 29))
    elif nome == "legenda":                                   # barra de cores com marcas
        for k, c in enumerate(("#d50000", "#ff6d00", "#ffd600", "#00c853", "#00b0ff", "#2962ff")):
            p.setBrush(QColor(c))
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(5, 3 + k * 4.4, 8, 4.6))
        pen(cinza, 1.2)
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(5, 3, 8, 26.4))
        for k in range(4):
            p.drawLine(QPointF(15, 4 + k * 8.4), QPointF(19, 4 + k * 8.4))
            p.drawLine(QPointF(21, 4 + k * 8.4), QPointF(29, 4 + k * 8.4))
    elif nome == "membro":
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        path = QPainterPath()
        path.addPolygon(QPolygonF([QPointF(5, 5), QPointF(27, 5), QPointF(27, 10), QPointF(18.5, 10),
                                   QPointF(18.5, 22), QPointF(27, 22), QPointF(27, 27), QPointF(5, 27),
                                   QPointF(5, 22), QPointF(13.5, 22), QPointF(13.5, 10), QPointF(5, 10)]))
        p.drawPath(path)
    elif nome == "ok":
        pen(QColor("#2e7d32"), 4.0)
        p.drawPolyline(QPolygonF([QPointF(6, 17), QPointF(13, 24), QPointF(26, 8)]))
    elif nome == "cancelar":
        pen(QColor("#c62828"), 4.0)
        p.drawLine(QPointF(8, 8), QPointF(24, 24))
        p.drawLine(QPointF(24, 8), QPointF(8, 24))
    elif nome == "recarregar":            # Recarregar (Ctrl+B) e o ⟳ do painel de carga: duas setas em círculo
        verde = QColor("#2e9d4f")
        for a0, cor in ((30, azul), (210, verde)):
            pen(cor, 3.0)
            p.drawArc(QRectF(6, 6, 20, 20), a0 * 16, 120 * 16)
            t = math.radians(a0 + 120)
            x, y = 16 + 10 * math.cos(t), 16 - 10 * math.sin(t)
            d = (-math.sin(t), -math.cos(t))                 # tangente no fim do arco (sentido anti-horário)
            n = (math.cos(t), -math.sin(t))
            p.setBrush(cor)
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([QPointF(x + 4.5 * d[0], y + 4.5 * d[1]), QPointF(x + 4 * n[0], y + 4 * n[1]),
                                     QPointF(x - 4 * n[0], y - 4 * n[1])]))
            p.setBrush(Qt.NoBrush)
    elif nome == "painel_direito":
        pen(cinza, 1.6)
        p.drawRect(QRectF(4, 6, 24, 20))
        p.setBrush(QColor("#90caf9"))
        p.drawRect(QRectF(19, 6, 9, 20))
    elif nome == "verificar_modelo":          # Verificar modelo (22/dez): pórtico com apoios + visto verde
        pen(azul, 2.2)
        p.drawPolyline(QPolygonF([QPointF(5, 26), QPointF(5, 8), QPointF(21, 8), QPointF(21, 26)]))
        pen(cinza, 1.4)
        for x in (5, 21):
            p.drawPolygon(QPolygonF([QPointF(x, 26), QPointF(x - 4, 30), QPointF(x + 4, 30)]))
        pen(QColor("#2e7d32"), 3.4)
        p.drawPolyline(QPolygonF([QPointF(15, 18), QPointF(21, 24), QPointF(30, 12)]))
    elif not _icone_detalhe(nome, p, pen, ponto, azul, cinza, laranja) and \
            not _icone_unicos(nome, p, pen, ponto, azul, cinza, laranja) and \
            not _icone_perfil(nome, p, pen, ponto, azul, cinza, laranja) and \
            not _icone_concreto(nome, p, pen, ponto, azul, cinza, laranja) and \
            not _icone_novo(nome, p, pen, ponto, azul, cinza, laranja):
        _icone_extra(nome, p, pen, ponto, azul, cinza, laranja)
    p.end()
    return px
