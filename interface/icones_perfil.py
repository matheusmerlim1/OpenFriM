"""Ícones da aba 2 Perfil (soldagem, pau de carga, andaime e tabelas) — um desenho para cada botão, para nenhum se
repetir na aba (pedido de 15/dez)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPolygonF

_CINZA_CLARO = QColor("#b0bec5")
_VERDE = QColor("#2e7d32")
_VERMELHO = QColor("#c62828")


def _pol(*pts) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in pts])


def _tubo(p, pen, cor, x0, y0, x1, y1, w=3.2):
    """Tubo = traço grosso com contorno."""
    pen(cor, w)
    p.drawLine(QPointF(x0, y0), QPointF(x1, y1))


def _mais(p, pen, x, y, cor=_VERDE):
    pen(cor, 2.6)
    p.drawLine(QPointF(x - 4, y), QPointF(x + 4, y))
    p.drawLine(QPointF(x, y - 4), QPointF(x, y + 4))


def _xis(p, pen, x, y, cor=_VERMELHO):
    pen(cor, 2.6)
    p.drawLine(QPointF(x - 4, y - 4), QPointF(x + 4, y + 4))
    p.drawLine(QPointF(x + 4, y - 4), QPointF(x - 4, y + 4))


def _andaime_mini(p, pen, cinza, azul, esc=1.0, dx=0.0, dy=0.0):
    """Dois lances de andaime em elevação (montantes, longarinas e uma diagonal por lance)."""
    def P(x, y):
        return QPointF(dx + x * esc, dy + y * esc)
    pen(cinza, 2.2)
    for x in (5, 16, 27):
        p.drawLine(P(x, 3), P(x, 29))
    pen(azul, 1.8)
    for y in (3, 16, 29):
        p.drawLine(P(5, y), P(27, y))
    pen(cinza, 1.2)
    p.drawLine(P(5, 29), P(16, 16))
    p.drawLine(P(16, 16), P(27, 3))


def _icone_perfil(nome, p, pen, ponto, azul, cinza, laranja) -> bool:
    """Desenha o ícone se for desta aba; False se não for (os outros módulos de ícones tentam)."""
    if nome == "chapa":                                       # chapa grossa em perspectiva
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.4)
        p.drawPolygon(_pol((3, 14), (13, 7), (29, 7), (19, 14)))
        p.setBrush(QColor("#90a4ae"))
        p.drawPolygon(_pol((3, 14), (19, 14), (19, 20), (3, 20)))
        p.setBrush(QColor("#78909c"))
        p.drawPolygon(_pol((19, 14), (29, 7), (29, 13), (19, 20)))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 1.6)
        p.drawLine(QPointF(24, 22), QPointF(24, 28))
        p.drawLine(QPointF(22, 26), QPointF(24, 28))
        p.drawLine(QPointF(26, 26), QPointF(24, 28))
    elif nome == "canto":                                     # dois perfis em meia-esquadria
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        p.drawPolygon(_pol((4, 6), (12, 6), (12, 20), (4, 28)))
        p.drawPolygon(_pol((4, 28), (12, 20), (28, 20), (28, 28)))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 1.8, Qt.DashLine)
        p.drawLine(QPointF(3, 29), QPointF(13, 19))
    elif nome == "aparar_perfil":                             # Trim/Extend: barra passando da chapa, corte e tesoura
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        p.drawRect(QRectF(18, 3, 6, 26))
        p.setBrush(QColor("#64b5f6"))
        p.drawRect(QRectF(3, 12, 15, 7))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 1.4, Qt.DashLine)
        p.drawRect(QRectF(24, 12, 6, 7))
        pen(laranja, 1.8)
        p.drawLine(QPointF(18, 8), QPointF(18, 24))
    elif nome == "aparar_membro":                             # barra levada até a outra (seta)
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        p.drawRect(QRectF(22, 3, 6, 26))
        p.drawRect(QRectF(3, 13, 12, 6))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 1.8)
        p.drawLine(QPointF(15, 16), QPointF(21, 16))
        p.drawLine(QPointF(18, 13), QPointF(21, 16))
        p.drawLine(QPointF(18, 19), QPointF(21, 16))
    elif nome == "tampa":                                     # tubo com a ponta fechada
        p.setBrush(QColor("#b0bec5"))
        pen(cinza, 1.4)
        p.drawRect(QRectF(3, 11, 18, 10))
        p.setBrush(QColor("#ffb74d"))
        pen(laranja, 1.4)
        p.drawRect(QRectF(21, 7, 5, 18))
        p.setBrush(Qt.NoBrush)
    elif nome == "reforco":                                   # mão-francesa: triângulo no canto de 2 barras
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        p.drawRect(QRectF(4, 4, 5, 25))
        p.drawRect(QRectF(4, 24, 25, 5))
        p.setBrush(QColor("#ffb74d"))
        pen(laranja, 1.4)
        p.drawPolygon(_pol((9, 9), (9, 24), (24, 24)))
        p.setBrush(Qt.NoBrush)
    elif nome == "solda":                                     # filete (triângulo) com as ondas do cordão
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        p.drawRect(QRectF(3, 22, 26, 6))
        p.drawRect(QRectF(13, 4, 6, 18))
        p.setBrush(QColor("#ff8a65"))
        pen(QColor("#d84315"), 1.2)
        p.drawPolygon(_pol((19, 22), (19, 14), (27, 22)))
        p.drawPolygon(_pol((13, 22), (13, 14), (5, 22)))
        p.setBrush(Qt.NoBrush)
    elif nome == "corte":                                     # chapa com recorte retangular
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.4)
        p.drawRect(QRectF(3, 6, 26, 20))
        p.setBrush(QColor("white"))
        pen(_VERMELHO, 1.6, Qt.DashLine)
        p.drawRect(QRectF(11, 11, 10, 10))
        p.setBrush(Qt.NoBrush)
    elif nome == "furo":                                      # chapa com dois furos
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.4)
        p.drawRect(QRectF(3, 8, 26, 16))
        p.setBrush(QColor("white"))
        pen(azul, 1.6)
        p.drawEllipse(QPointF(10, 16), 4, 4)
        p.drawEllipse(QPointF(22, 16), 4, 4)
        p.setBrush(Qt.NoBrush)
    elif nome == "chanfro":                                   # chapa com o canto cortado
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.4)
        p.drawPolygon(_pol((3, 6), (21, 6), (29, 14), (29, 26), (3, 26)))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 2.2)
        p.drawLine(QPointF(21, 6), QPointF(29, 14))
    elif nome == "trelica":                                   # banzos + diagonais em zigue-zague
        _tubo(p, pen, cinza, 3, 9, 29, 9, 2.6)
        _tubo(p, pen, cinza, 3, 23, 29, 23, 2.6)
        pen(azul, 1.6)
        p.drawPolyline(_pol((3, 23), (9.5, 9), (16, 23), (22.5, 9), (29, 23)))
        for x, y in ((3, 23), (16, 23), (29, 23), (9.5, 9), (22.5, 9)):
            ponto(x, y)
    elif nome == "torre":                                     # torre afunilando, X nas faces
        pen(cinza, 2.4)
        p.drawLine(QPointF(6, 29), QPointF(12, 3))
        p.drawLine(QPointF(26, 29), QPointF(20, 3))
        pen(azul, 1.4)
        for y0, y1 in ((29, 16), (16, 3)):
            xa0, xa1 = 6 + (29 - y0) * 6 / 26, 6 + (29 - y1) * 6 / 26
            p.drawLine(QPointF(xa0, y0), QPointF(32 - xa1, y1))
            p.drawLine(QPointF(32 - xa0, y0), QPointF(xa1, y1))
            p.drawLine(QPointF(xa1, y1), QPointF(32 - xa1, y1))
        p.drawLine(QPointF(6, 29), QPointF(26, 29))
    elif nome == "andaime":
        _andaime_mini(p, pen, cinza, azul)
    elif nome == "tubo_andaime":                              # linha do esboço → feixe de tubos + seção (3 círculos)
        pen(cinza, 1.2, Qt.DashLine)
        p.drawLine(QPointF(3, 8), QPointF(29, 8))
        for y in (15, 19.5):
            _tubo(p, pen, azul, 3, y, 22, y, 3.4)
        pen(cinza, 1.4)
        for cx in (22, 26.5):
            p.drawEllipse(QPointF(cx, 25), 2.4, 2.4)
        p.drawEllipse(QPointF(24.25, 21), 2.4, 2.4)
    elif nome == "plataforma":                                # piso em perspectiva sobre montantes + guarda-corpo
        pen(cinza, 2.2)
        for x0, y0 in ((4, 17), (20, 17), (12, 11), (28, 11)):
            p.drawLine(QPointF(x0, y0), QPointF(x0, y0 + 13))
        p.setBrush(QColor(120, 170, 230, 120))
        pen(azul, 1.6)
        p.drawPolygon(_pol((4, 17), (20, 17), (28, 11), (12, 11)))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 1.6)
        p.drawPolyline(_pol((4, 9), (20, 9), (28, 3)))
        for x0, y0 in ((4, 17), (20, 17), (28, 11)):
            p.drawLine(QPointF(x0, y0), QPointF(x0, y0 - 8))
    elif nome == "pega_viga":                                 # viga I em corte, tubos presos na mesa e grampos
        p.setBrush(QColor("#90a4ae"))
        pen(cinza, 1.2)
        p.drawPolygon(_pol((8, 2), (24, 2), (24, 4.5), (17, 4.5), (17, 15.5), (24, 15.5), (24, 18), (8, 18), (8, 15.5),
                           (15, 15.5), (15, 4.5), (8, 4.5)))
        p.setBrush(Qt.NoBrush)
        _tubo(p, pen, azul, 1, 21, 31, 21, 2.6)               # transversal por baixo da mesa
        _tubo(p, pen, azul, 1, 13, 13.5, 13, 2.6)             # partida na alma, por cima da mesa
        _tubo(p, pen, azul, 18.5, 13, 31, 13, 2.6)
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.2)
        for xc in (4.5, 27.5):                                # longarinas (em corte)
            p.drawEllipse(QPointF(xc, 26.5), 2.8, 2.8)
        p.setBrush(Qt.NoBrush)
        pen(laranja, 2.0)
        for x0, s_ in ((25.5, 1), (6.5, -1)):                 # grampos de viga na ponta da mesa
            p.drawPolyline(_pol((x0, 10.5), (x0 + 2.5 * s_, 10.5), (x0 + 2.5 * s_, 23.5), (x0, 23.5)))
    elif nome == "contrav":                                   # dois pilares com X e horizontais entre eles
        _tubo(p, pen, cinza, 6, 3, 6, 29, 3.0)
        _tubo(p, pen, cinza, 26, 3, 26, 29, 3.0)
        pen(azul, 1.6)
        for y in (4, 16, 28):
            p.drawLine(QPointF(6, y), QPointF(26, y))
        pen(laranja, 1.6)
        for y0, y1 in ((4, 16), (16, 28)):
            p.drawLine(QPointF(6, y0), QPointF(26, y1))
            p.drawLine(QPointF(26, y0), QPointF(6, y1))
    elif nome == "mao":                                       # mão francesa: torre, viga em feixe, escora e pendural
        _tubo(p, pen, cinza, 5, 2, 5, 30, 3.0)
        pen(azul, 1.6)
        for y in (7, 10.5):
            p.drawLine(QPointF(5, y), QPointF(29, y))
        pen(laranja, 2.2)
        p.drawLine(QPointF(5, 27), QPointF(27, 10.5))
        pen(cinza, 1.4)
        p.drawLine(QPointF(16, 6), QPointF(16, 21))
        ponto(26, 4)
    elif nome == "abracadeira":                               # dois tubos cruzados presos pela abraçadeira
        _tubo(p, pen, cinza, 16, 2, 16, 30, 4.0)
        _tubo(p, pen, cinza, 2, 18, 30, 18, 4.0)
        p.setBrush(QColor("#ffcc80"))
        pen(laranja, 1.8)
        p.drawRect(QRectF(10, 12, 12, 12))
        p.setBrush(Qt.NoBrush)
        pen(azul, 1.6)
        p.drawLine(QPointF(22, 15), QPointF(27, 10))
        p.drawLine(QPointF(25, 9), QPointF(29, 13))
    elif nome == "tubo":                                      # feixe de 3 tubos (seção) com a seta de ajuste
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.6)
        for x, y in ((10, 20), (20, 20), (15, 11.5)):
            p.drawEllipse(QPointF(x, y), 5, 5)
        p.setBrush(Qt.NoBrush)
        pen(laranja, 1.6)
        p.drawText(QRectF(18, 1, 14, 10), Qt.AlignCenter, "N")
    elif nome == "remover_tubo":
        _tubo(p, pen, cinza, 4, 26, 20, 10, 3.4)
        _xis(p, pen, 24, 24)
    elif nome == "incluir_tubo":
        _tubo(p, pen, cinza, 4, 26, 20, 10, 3.4)
        ponto(4, 26)
        ponto(20, 10)
        _mais(p, pen, 25, 24)
    elif nome == "cabo":                                      # estai: cabo do mastro até o chão, gancho com carga
        pen(cinza, 2.6)
        p.drawLine(QPointF(8, 29), QPointF(8, 3))
        pen(QColor("#6d4c41"), 1.4, Qt.DashLine)
        p.drawLine(QPointF(8, 4), QPointF(28, 29))
        pen(cinza, 1.6)
        p.drawLine(QPointF(4, 29), QPointF(30, 29))
    elif nome == "lista_soldas":                              # lista com o símbolo de filete
        pen(cinza, 1.6)
        p.setBrush(QColor("white"))
        p.drawRect(QRectF(5, 3, 22, 26))
        p.setBrush(QColor("#ff8a65"))
        pen(QColor("#d84315"), 1.0)
        for y in (8, 16, 24):
            p.drawPolygon(_pol((8, y + 2), (8, y - 2), (12, y + 2)))
        p.setBrush(Qt.NoBrush)
        pen(cinza, 1.4)
        for y in (9, 17, 25):
            p.drawLine(QPointF(15, y), QPointF(24, y))
    elif nome == "tabela_barras":                             # tabela com uma barra I no cabeçalho
        pen(cinza, 1.4)
        p.drawRect(QRectF(3, 9, 26, 20))
        for y in (15, 22):
            p.drawLine(QPointF(3, y), QPointF(29, y))
        p.drawLine(QPointF(13, 9), QPointF(13, 29))
        _tubo(p, pen, azul, 6, 4, 26, 4, 3.0)
    elif nome == "tabela_areas":                              # tabela com um painel no cabeçalho
        pen(cinza, 1.4)
        p.drawRect(QRectF(3, 13, 26, 16))
        for y in (18, 23):
            p.drawLine(QPointF(3, y), QPointF(29, y))
        p.setBrush(QColor(120, 170, 230, 140))
        pen(azul, 1.2)
        p.drawPolygon(_pol((5, 10), (10, 3), (28, 3), (23, 10)))
        p.setBrush(Qt.NoBrush)
    elif nome == "girar_perfil":                              # seção em L com a seta de giro em volta (19/dez)
        p.setBrush(QColor(120, 170, 230, 160))
        pen(azul, 1.4)
        p.drawPolygon(_pol((11, 9), (15, 9), (15, 19), (23, 19), (23, 23), (11, 23)))
        p.setBrush(Qt.NoBrush)
        pen(laranja, 2.4)
        p.drawArc(QRectF(4, 3, 24, 26), 40 * 16, 280 * 16)
        p.setBrush(laranja)
        p.setPen(Qt.NoPen)
        p.drawPolygon(_pol((27, 3), (28.5, 11), (21, 8.5)))
        p.setBrush(Qt.NoBrush)
    elif nome == "chumbador":                                 # placa de base no bloco de concreto, 2 chumbadores
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.2)
        p.drawRect(QRectF(2, 17, 28, 13))                     # bloco de concreto
        p.setBrush(QColor(120, 170, 230, 200))
        pen(azul, 1.4)
        p.drawRect(QRectF(6, 13, 20, 3.5))                    # placa de base
        _tubo(p, pen, azul, 16, 2, 16, 13, 3.0)               # pilar
        p.setBrush(Qt.NoBrush)
        pen(laranja, 2.0)
        for x in (9.5, 22.5):                                 # chumbadores com o gancho no concreto
            p.drawPolyline(_pol((x, 10.5), (x, 27), (x + (2.5 if x < 16 else -2.5), 27)))
    elif nome == "sapata":                                    # pilar no pedestal, sapata chanfrada e o solo (22/dez)
        pen(QColor("#8d6e63"), 1.4, Qt.DashLine)
        p.drawLine(QPointF(1, 30), QPointF(31, 30))           # solo
        p.setBrush(QColor("#cfd8dc"))
        pen(cinza, 1.3)
        p.drawPolygon(_pol((3, 28), (3, 23), (12, 18), (20, 18), (29, 23), (29, 28)))   # sapata com chanfro
        p.drawRect(QRectF(12.5, 13, 7, 5))                    # pedestal
        _tubo(p, pen, azul, 16, 2, 16, 13, 3.0)               # pilar
        p.setBrush(Qt.NoBrush)
        pen(laranja, 1.6)
        p.drawLine(QPointF(5, 26.5), QPointF(27, 26.5))       # armadura inferior
    elif nome == "guarda_corpo":                              # piso, postes, corrimão, travessa e rodapé (22/dez)
        pen(QColor("#1e88e5"), 2.0, Qt.DashLine)
        p.drawLine(QPointF(2, 29), QPointF(30, 29))           # linha do piso (esboço)
        pen(cinza, 2.4)
        for x in (4, 16, 28):
            p.drawLine(QPointF(x, 29), QPointF(x, 5))
        pen(azul, 2.6)
        p.drawLine(QPointF(3, 5), QPointF(29, 5))             # corrimão
        pen(azul, 1.8)
        p.drawLine(QPointF(4, 17), QPointF(28, 17))           # travessa
        pen(laranja, 2.6)
        p.drawLine(QPointF(4, 26), QPointF(28, 26))           # rodapé
    elif nome == "cores":                                     # três linhas de cores diferentes
        for k, c in enumerate(("#1565c0", "#ef6c00", "#2e7d32")):
            pen(QColor(c), 3.2)
            p.drawLine(QPointF(4, 8 + k * 8), QPointF(28, 8 + k * 8))
    else:
        return False
    return True
