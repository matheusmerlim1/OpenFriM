"""Esboço na tela como no SOLIDWORKS (Esboço › Linha / Retângulo / Cota inteligente, plano, Normal a, canto de
confirmação ✓ ✗) e Membro estrutural (linhas do esboço → barras com o perfil escolhido).

Fluxo: Esboço (escolhe o plano; a vista fica normal a ele e mostra a grade) → Linha: clique no início e nos pontos
seguintes (encadeia; botão direito ou Esc termina a cadeia); a linha "puxa" do último ponto até o cursor com o
comprimento e a relação H/V; o clique gruda nas pontas/meios das linhas e nos nós que estão no plano, senão na grade.
Valores exatos: digite Δu/Δv ou comprimento/ângulo no painel e Enter. Cota inteligente (ou duplo clique / botão
Cota…): desenhe a linha à mão e depois dê o comprimento e o ângulo, como no SOLIDWORKS. ✓ sai do esboço mantendo as linhas; ✗ descarta o que foi feito nesta edição.
Membro estrutural: escolha o perfil, clique nas linhas (ou use as selecionadas no esboço) → ✓ cria/troca as barras.
"""
from __future__ import annotations

import copy

import numpy as np
import pyvista as pv
from PySide6.QtCore import QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QDoubleSpinBox, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QRadioButton,
                               QStyle, QToolButton, QVBoxLayout, QWidget)

from nucleo import cota_geo as CG
from nucleo import esboco_prop as PR
from interface.esboco_dialogos import (COR_ESTADO, DialogoCotaSel, DialogoDeslocar, DialogoPadraoCircular,
                                       DialogoPadraoLinear, DialogoModificar, PainelMultiplo, PainelPropriedades,
                                       PainelRelacoes)
from nucleo import arvore_modelo as A
from nucleo import esboco as S
from nucleo import esboco_cliques as C
from nucleo import esboco_geo as G
from nucleo import esboco_rel as R

COR_LINHA = "#0000ff"          # linha de esboço sem perfil (azul, como esboço sub-definido no SOLIDWORKS)
COR_MEMBRO = "#37474f"         # linha que já é membro estrutural
COR_SEL = "#4da6ff"            # selecionada (azul-claro, como no SOLIDWORKS)
COR_PREVIA = "#00897b"
FERRAMENTAS = {"selecionar": "Selecionar", "linha": "Linha", "retangulo": "Retângulo", "cota": "Cota inteligente",
               **{k: v[0] for k, v in C.FERRAMENTAS.items()}, "aparar": "Aparar entidades",
               "estender": "Estender entidades"}
# ações sobre a seleção (botões, não modos)
ACOES = {"construcao": "Geometria de construção (liga/desliga nas selecionadas)", "deslocar": "Deslocar entidades…",
         "espelhar": "Espelhar entidades (eixo = linha de centro selecionada)", "padrao_linear": "Padrão linear…",
         "padrao_circular": "Padrão circular…", "converter": "Converter entidades (linhas/barras de outro plano → "
                                                             "projetadas neste)"}
LINHA_TIPO = ("linha", "linha_centro")            # ferramentas de linha encadeada
COR_LINK = "#8e24aa"                              # links (nós presos sem barra): roxo, tracejado


# ---- ícones desenhados (no estilo dos ícones do SOLIDWORKS: traço simples, ponto nas extremidades) --------------
def icone(nome: str, tam: int = 32) -> QIcon:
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
    elif nome == "normal":
        plano()
        pen(laranja, 2.2)
        p.drawLine(QPointF(16, 19), QPointF(16, 3))
        p.setBrush(laranja)
        p.drawPolygon(QPolygonF([QPointF(16, 2), QPointF(12.5, 8), QPointF(19.5, 8)]))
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
    elif nome == "painel_direito":
        pen(cinza, 1.6)
        p.drawRect(QRectF(4, 6, 24, 20))
        p.setBrush(QColor("#90caf9"))
        p.drawRect(QRectF(19, 6, 9, 20))
    else:
        _icone_extra(nome, p, pen, ponto, azul, cinza, laranja)
    p.end()
    return QIcon(px)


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


# ---- diálogos e painéis -------------------------------------------------------------------------------------------
class DialogoPlano(QDialog):
    """Plano novo: paralelo a XY/XZ/YZ numa cota, deslocado do plano atual, ou por 3 nós."""

    def __init__(self, pai, atual: S.Plano):
        super().__init__(pai)
        self.setWindowTitle("Plano")
        self.atual = atual
        v = QVBoxLayout(self)
        self.rb = [QRadioButton(t) for t in ("Paralelo a um plano base", f"Deslocado do plano atual ({atual.nome})",
                                            "Por 3 nós do modelo")]
        self.cb_base = QComboBox()
        self.cb_base.addItems(["XY (planta)", "XZ (elevação)", "YZ (elevação lateral)"])
        self.sp_cota = self._spin()
        self.sp_desl = self._spin()
        self.e_nos = QLineEdit()
        self.e_nos.setPlaceholderText("ex.: 1, 5, 9")
        self.e_nome = QLineEdit()
        self.e_nome.setPlaceholderText("opcional")
        f = QFormLayout()
        f.addRow(self.rb[0])
        f.addRow("   Base", self.cb_base)
        f.addRow("   Cota (Z, Y ou X)", self.sp_cota)
        f.addRow(self.rb[1])
        f.addRow("   Distância", self.sp_desl)
        f.addRow(self.rb[2])
        f.addRow("   Nós", self.e_nos)
        f.addRow("Nome", self.e_nome)
        v.addLayout(f)
        self.rb[0].setChecked(True)
        from interface.pt import botoes
        bb = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    @staticmethod
    def _spin():
        s = QDoubleSpinBox()
        s.setRange(-1e7, 1e7)
        s.setDecimals(1)
        s.setSuffix(" mm")
        return s

    def plano(self, m) -> S.Plano:
        nome = self.e_nome.text().strip() or None
        if self.rb[0].isChecked():
            p = S.plano_base(["XY", "XZ", "YZ"][self.cb_base.currentIndex()], self.sp_cota.value())
            if nome:
                p.nome = nome
            return p
        if self.rb[1].isChecked():
            return S.plano_deslocado(self.atual, self.sp_desl.value(), nome)
        try:
            ids = [int(x) for x in self.e_nos.text().replace(";", ",").split(",") if x.strip()]
        except ValueError:
            raise ValueError("Nós: escreva 3 números separados por vírgula.") from None
        if len(ids) != 3 or any(i not in m.juntas for i in ids):
            raise ValueError("Escolha 3 nós que existem no modelo.")
        return S.plano_3_pontos(*(m.juntas[i] for i in ids), nome=nome or f"Plano pelos nós {ids[0]}-{ids[1]}-{ids[2]}")


class DialogoCota(QDialog):
    """Cota inteligente de uma linha: comprimento e ângulo (a partir do eixo u do plano ou em relação a outra linha).
    Desenha-se a linha à mão e depois se dá a medida, como no SOLIDWORKS."""

    def __init__(self, pai, m, plano: S.Plano, k: int, outras: list[int]):
        super().__init__(pai)
        self.m, self.plano, self.k = m, plano, k
        self.setWindowTitle(f"Cota inteligente — L{k + 1}")
        ln = S.esboco_do_modelo(m)["linhas"][k]
        fixa = S.ponta_fixa(m, k)
        livre = "b" if fixa == "a" else "a"
        self._abs = S.angulo_linha(plano, ln[fixa], ln[livre])
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.sp_L = _spin(1.0, 1e7, " mm", 1, float(np.linalg.norm(ln["b"] - ln["a"])))
        self.ck_ang = QCheckBox("Ângulo")
        self.sp_ang = _spin(-360, 360, "°", 2, self._abs)
        self.cb_ref = QComboBox()
        self.cb_ref.addItem("eixo u do plano (horizontal do esboço)", None)
        for i in outras:
            self.cb_ref.addItem(f"linha L{i + 1}", i)
        f.addRow("Comprimento", self.sp_L)
        f.addRow(self.ck_ang, self.sp_ang)
        f.addRow("   medido a partir de", self.cb_ref)
        v.addLayout(f)
        dica = QLabel(f"A ponta ligada a outras linhas fica parada ({'início' if fixa == 'a' else 'fim'} da linha); "
                      "a outra anda e leva junto as linhas presas nela.")
        dica.setWordWrap(True)
        dica.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        v.addWidget(dica)
        self.sp_ang.valueChanged.connect(lambda _: self.ck_ang.setChecked(True))
        self.cb_ref.currentIndexChanged.connect(self._ref_mudou)
        from interface.pt import botoes
        bb = botoes(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.sp_L.setFocus()
        self.sp_L.selectAll()

    def _ref_mudou(self, _):
        r = self.cb_ref.currentData()
        self.sp_ang.blockSignals(True)
        self.sp_ang.setValue(self._abs if r is None else S.angulo_entre(self.m, self.plano, self.k, r))
        self.sp_ang.blockSignals(False)

    def valores(self) -> dict:
        return {"comprimento": self.sp_L.value(), "angulo": self.sp_ang.value() if self.ck_ang.isChecked() else None,
                "ref": self.cb_ref.currentData() if self.ck_ang.isChecked() else None}


def _cabecalho(titulo: str, ok, cancelar) -> tuple[QHBoxLayout, QLabel]:
    h = QHBoxLayout()
    lb = QLabel(titulo)
    lb.setStyleSheet("font-size: 12pt; font-weight: 600;")
    h.addWidget(lb, 1)
    for nome, sinal, dica in (("ok", ok, "OK (Enter)"), ("cancelar", cancelar, "Cancelar (Esc)")):
        b = QToolButton()
        b.setIcon(icone(nome, 24))
        b.setToolTip(dica)
        b.clicked.connect(lambda *_, s=sinal: s.emit())
        h.addWidget(b)
    return h, lb


def _spin(minimo=-1e7, maximo=1e7, sufixo=" mm", dec=1, valor=0.0):
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(dec)
    s.setSuffix(sufixo)
    s.setValue(valor)
    s.setKeyboardTracking(False)
    s.setButtonSymbols(QDoubleSpinBox.NoButtons)            # campo enxuto (como o PropertyManager do SOLIDWORKS)
    s.setMinimumWidth(50)
    from PySide6.QtWidgets import QSizePolicy
    s.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # a largura vem do painel, não do maior valor possível
    return s


def _grupo(titulo, layout_cls=QGridLayout):
    g = QGroupBox(titulo)
    lay = layout_cls(g)
    lay.setContentsMargins(6, 4, 6, 4)
    lay.setSpacing(4)
    return g, lay


def rolagem(w: QWidget) -> QWidget:
    """Painel com rolagem: nunca empurra a altura mínima da janela nem invade o painel de baixo."""
    from PySide6.QtWidgets import QFrame, QScrollArea
    sa = QScrollArea()
    sa.setWidget(w)
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return sa


class PainelEsboco(QWidget):
    """PropertyManager do esboço (à esquerda, como no SOLIDWORKS) — compacto."""
    ok = Signal()
    cancelar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(4)
        h, self.lb_titulo = _cabecalho("Esboço", self.ok, self.cancelar)
        v.addLayout(h)
        self.lb_ajuda = QLabel()
        self.lb_ajuda.setWordWrap(True)
        self.lb_ajuda.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        v.addWidget(self.lb_ajuda)

        self.g_prop, gv = _grupo("Propriedades", QVBoxLayout)        # clicou numa entidade: Propriedades da linha
        self.prop = PainelPropriedades()
        gv.addWidget(self.prop)
        self.multi = PainelMultiplo()                                  # várias entidades / um ponto (como no SW)
        self.multi.hide()
        gv.addWidget(self.multi)
        self.g_prop.hide()
        v.addWidget(self.g_prop)

        g, gl = _grupo("Plano")
        self.cb_plano = QComboBox()
        self.cb_plano.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.cb_plano.setMinimumContentsLength(8)
        self.bt_novo_plano = QToolButton()
        self.bt_novo_plano.setIcon(icone("plano", 22))
        self.bt_novo_plano.setToolTip("Novo plano… (paralelo a XY/XZ/YZ numa cota, deslocado, por 3 nós)")
        self.bt_normal = QToolButton()
        self.bt_normal.setIcon(icone("normal", 22))
        self.bt_normal.setToolTip("Normal a (vista de frente para o plano)")
        gl.addWidget(self.cb_plano, 0, 0)
        gl.addWidget(self.bt_novo_plano, 0, 1)
        gl.addWidget(self.bt_normal, 0, 2)
        gl.setColumnStretch(0, 1)
        hf = QGridLayout()
        hf.setSpacing(1)
        self.grupo_ferr = QButtonGroup(self)
        self.bt_ferr = {}
        por_linha = 8
        for k, (chave, nome) in enumerate(FERRAMENTAS.items()):
            b = QToolButton()
            b.setIcon(icone(chave, 24))
            b.setToolTip(nome)
            b.setCheckable(True)
            b.setAutoRaise(True)
            self.grupo_ferr.addButton(b, k)
            self.bt_ferr[chave] = b
            hf.addWidget(b, k // por_linha, k % por_linha)
        n0 = len(FERRAMENTAS)
        self.bt_acao = {}
        for i, (chave, nome) in enumerate(ACOES.items()):
            k = (n0 // por_linha + 1) * por_linha + i
            b = QToolButton()
            b.setIcon(icone(chave, 24))
            b.setToolTip(nome)
            b.setAutoRaise(True)
            self.bt_acao[chave] = b
            hf.addWidget(b, k // por_linha, k % por_linha)
        self.grade_ferr = QWidget()                             # as ferramentas estão no CommandManager (aba Esboço);
        self.grade_ferr.setLayout(hf)                           # aqui ficam só as opções, como no PropertyManager
        self.grade_ferr.hide()
        gl.addWidget(self.grade_ferr, 1, 0, 1, 3)
        self.ck_construcao = QCheckBox("Para construção (o que for desenhado agora)")
        self.ck_construcao.setToolTip("Como no SOLIDWORKS: geometria de construção é tracejada e não vira membro")
        gl.addWidget(self.ck_construcao, 2, 0, 1, 3)
        v.addWidget(g)

        g, gl = _grupo("Valores exatos")
        self.sp_u0, self.sp_v0 = _spin(), _spin()
        self.bt_inicio = QToolButton()
        self.bt_inicio.setText("▶")
        self.bt_inicio.setToolTip("Começar a linha neste ponto (u, v)")
        gl.addWidget(QLabel("Início u, v"), 0, 0)
        gl.addWidget(self.sp_u0, 0, 1)
        gl.addWidget(self.sp_v0, 0, 2)
        gl.addWidget(self.bt_inicio, 0, 3)
        self.rb_delta = QRadioButton("Δu, Δv")
        self.rb_polar = QRadioButton("L, ângulo")
        self.rb_delta.setChecked(True)
        gl.addWidget(self.rb_delta, 1, 1)
        gl.addWidget(self.rb_polar, 1, 2)
        self.sp_du, self.sp_dv = _spin(), _spin()
        self.sp_comp = _spin(0, 1e7)
        self.sp_ang = _spin(-360, 360, "°", 2)
        self.lb_par = QLabel("Δu, Δv")
        gl.addWidget(self.lb_par, 2, 0)
        for c, w in ((1, self.sp_du), (2, self.sp_dv), (1, self.sp_comp), (2, self.sp_ang)):
            gl.addWidget(w, 2, c)
        self.bt_inserir = QToolButton()
        self.bt_inserir.setText("↵")
        self.bt_inserir.setToolTip("Inserir o ponto (Enter)")
        gl.addWidget(self.bt_inserir, 2, 3)
        gl.setColumnStretch(1, 1)
        gl.setColumnStretch(2, 1)
        self.rb_delta.toggled.connect(lambda _: self._modo_param())
        self._modo_param()
        v.addWidget(g)

        g, gl = _grupo("Encaixes")
        self.sp_grade = _spin(1, 1e5, " mm", 0, 100)
        self.ck_grade = QCheckBox("Encaixar na grade")
        self.ck_grade.setChecked(True)
        self.ck_ver_grade = QCheckBox("Mostrar grade")
        self.ck_ver_grade.setToolTip("Liga/desliga o desenho da grade (o SOLIDWORKS mostra só a origem)")
        self.ck_ver_grade.setChecked(False)
        self.ck_pontos = QCheckBox("Pontas, meios, nós")
        self.ck_pontos.setToolTip("Encaixar em pontas, meios, interseções, nós e sobre as linhas")
        self.ck_pontos.setChecked(True)
        self.ck_hv = QCheckBox("H/V automática")
        self.ck_hv.setChecked(True)
        gl.addWidget(self.ck_grade, 0, 0)
        gl.addWidget(self.sp_grade, 0, 1)
        gl.addWidget(self.ck_pontos, 1, 0, 1, 2)
        gl.addWidget(self.ck_hv, 2, 0, 1, 2)
        gl.addWidget(self.ck_ver_grade, 3, 0, 1, 2)
        v.addWidget(g)

        g, gv = _grupo("Relações e cotas", QVBoxLayout)
        self.rel = PainelRelacoes()
        gv.addWidget(self.rel)
        v.addWidget(g, 1)

        g, gv = _grupo("Linhas do esboço", QVBoxLayout)
        self.lista = QListWidget()
        self.lista.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lista.setMinimumHeight(70)
        gv.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        self.bt_apagar = QPushButton(icone("apagar", 16), "Apagar")
        self.bt_apagar.setToolTip("Apagar as linhas selecionadas (Del)")
        self.bt_membro = QPushButton(icone("membro", 16), "Membro…")
        self.bt_membro.setToolTip("Membro estrutural: dar perfil às linhas selecionadas")
        self.bt_cota = QPushButton(icone("cota", 16), "Cota…")
        self.bt_cota.setToolTip("Cota inteligente da linha selecionada: comprimento e ângulo (ou duplo clique na linha)")
        hb.addWidget(self.bt_apagar)
        hb.addWidget(self.bt_cota)
        hb.addWidget(self.bt_membro, 1)
        gv.addLayout(hb)
        v.addWidget(g, 1)
        for s in (self.sp_du, self.sp_dv, self.sp_comp, self.sp_ang):
            s.lineEdit().returnPressed.connect(self.bt_inserir.click)

    def _modo_param(self):
        delta = self.rb_delta.isChecked()
        for w in (self.sp_du, self.sp_dv):
            w.setVisible(delta)
        for w in (self.sp_comp, self.sp_ang):
            w.setVisible(not delta)
        self.lb_par.setText("Δu, Δv" if delta else "L, ângulo")


class PainelEscolherPlano(QWidget):
    """PropertyManager "Editar esboço" do SOLIDWORKS: só ✗, a mensagem amarela "Selecione um plano…" e os planos
    (como a árvore que abre por cima da vista): passar o mouse realça o plano; clique escolhe."""
    cancelar = Signal()
    passou = Signal(object)
    escolheu = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(6)
        h = QHBoxLayout()
        lb = QLabel("Editar esboço")
        lb.setStyleSheet("font-size: 12pt; font-weight: 600;")
        h.addWidget(lb, 1)
        b = QToolButton()
        b.setIcon(icone("cancelar", 24))
        b.setToolTip("Cancelar (Esc)")
        b.clicked.connect(lambda *_: self.cancelar.emit())
        h.addWidget(b)
        v.addLayout(h)
        g, gv = _grupo("Mensagem", QVBoxLayout)
        self.lb_msg = QLabel("Selecione um plano para criar o esboço (na vista ou na lista abaixo).")
        self.lb_msg.setWordWrap(True)
        self.lb_msg.setStyleSheet("background: #ffff8d; color: #212121; padding: 4px;")
        gv.addWidget(self.lb_msg)
        v.addWidget(g)
        g, gv = _grupo("Planos", QVBoxLayout)
        self.lista = QListWidget()
        self.lista.setMouseTracking(True)
        self.lista.itemEntered.connect(lambda it: self.passou.emit(it.data(Qt.UserRole)))
        self.lista.itemClicked.connect(lambda it: self.escolheu.emit(it.data(Qt.UserRole)))
        gv.addWidget(self.lista)
        v.addWidget(g, 1)

    def carregar(self, nomes: list[str]):
        self.lista.clear()
        for n in nomes:
            it = QListWidgetItem(icone("esboco3d" if n == S.ESBOCO_3D else "plano", 16), n)
            it.setData(Qt.UserRole, n)
            self.lista.addItem(it)

    def leaveEvent(self, ev):
        self.passou.emit(None)
        super().leaveEvent(ev)


class PainelMembro(QWidget):
    """PropertyManager do Membro estrutural: perfil + linhas do esboço."""
    ok = Signal()
    cancelar = Signal()
    perfil_mudou = Signal()          # norma / tipo / tamanho trocou: a prévia 3D acompanha

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        h, self.lb_titulo = _cabecalho("Membro estrutural", self.ok, self.cancelar)
        v.addLayout(h)
        lb = QLabel("Escolha o perfil e clique nas linhas do esboço na vista (clique de novo tira). Linha que já é "
                    "membro troca de perfil. ✓ cria as barras ligadas nas pontas e nos cruzamentos.")
        lb.setWordWrap(True)
        lb.setStyleSheet("color: #555;")
        v.addWidget(lb)
        # perfil que a linha clicada JÁ tem (10/dez: ver antes de trocar)
        self.g_atual = QGroupBox("Linha clicada — perfil atual")
        ga = QVBoxLayout(self.g_atual)
        self.lb_atual = QLabel("Clique numa linha na vista para ver o perfil que ela já tem.")
        self.lb_atual.setWordWrap(True)
        ga.addWidget(self.lb_atual)
        self.bt_usar = QPushButton("Usar este perfil no seletor")
        self.bt_usar.setToolTip("Põe o perfil (e o material) da linha clicada no seletor abaixo")
        self.bt_usar.setEnabled(False)
        self.bt_usar.clicked.connect(lambda: self.usar_atual())
        ga.addWidget(self.bt_usar)
        self._atual = None
        v.addWidget(self.g_atual)
        g = QGroupBox("Seleção (como no SOLIDWORKS: norma › tipo › tamanho)")
        f = QFormLayout(g)
        self.cb_norma, self.cb_tipo, self.cb_perfil = QComboBox(), QComboBox(), QComboBox()
        for cb in (self.cb_norma, self.cb_tipo, self.cb_perfil):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(8)
            cb.setMaxVisibleItems(25)
        self.cb_perfil.setEditable(True)                       # dá para digitar o nome direto (ex. W250X32.7)
        f.addRow("Norma", self.cb_norma)
        f.addRow("Tipo", self.cb_tipo)
        ht = QHBoxLayout()
        ht.addWidget(self.cb_perfil, 1)
        self.bt_editar = QPushButton("Editar…")
        self.bt_editar.setToolTip("Editar o perfil: forma, dimensões e raio de concordância — as propriedades (área, "
                                  "inércias, módulos, J, Cw) são recalculadas e o perfil vira uma seção nova do "
                                  "modelo")
        self.bt_editar.clicked.connect(lambda: self.editar_perfil())
        ht.addWidget(self.bt_editar)
        f.addRow("Tamanho", ht)
        hm = QHBoxLayout()                                     # material: como no SW, abre o diálogo Material
        self.lb_material = QLabel("A36")
        self.lb_material.setWordWrap(True)
        self.bt_material = QPushButton("Material…")
        self.bt_material.setToolTip("Escolher o material do perfil na biblioteca (aços das normas e as bibliotecas "
                                    "do SOLIDWORKS instalado). O mesmo perfil em outro material vira a seção "
                                    "<perfil>-<material>.")
        self.bt_material.clicked.connect(lambda: self.escolher_material())
        hm.addWidget(self.lb_material, 1)
        hm.addWidget(self.bt_material)
        f.addRow("Material", hm)
        self._material, self._mat_props, self._m = "A36", None, None
        self.lb_perfil = QLabel()
        self.lb_perfil.setWordWrap(True)
        self.lb_perfil.setStyleSheet("color: #9aa5ad; font-size: 8pt;")
        f.addRow(self.lb_perfil)
        v.addWidget(g)
        self.grupos: dict = {}
        self.cb_norma.currentTextChanged.connect(self._norma_mudou)
        self.cb_tipo.currentTextChanged.connect(self._tipo_mudou)
        self.cb_perfil.currentTextChanged.connect(self._perfil_mudou)
        # Localizar perfil (SOLIDWORKS): ponto da seção por onde passa a linha + ângulo de rotação
        from interface.perfil_ui import SeletorInsercao
        g = QGroupBox("Alinhamento do perfil")
        gv = QVBoxLayout(g)
        self.seletor = SeletorInsercao()
        gv.addWidget(self.seletor)
        h = QHBoxLayout()
        h.addWidget(QLabel("Rotação"))
        self.sp_ang = _spin(-360, 360, "°", 1, 0.0)
        self.sp_ang.setButtonSymbols(QDoubleSpinBox.UpDownArrows)
        self.sp_ang.setSingleStep(90)
        h.addWidget(self.sp_ang, 1)
        for a in (0, 90, 180, 270):
            b = QToolButton()
            b.setText(f"{a}°")
            b.clicked.connect(lambda *_, a=a: self.sp_ang.setValue(a))
            h.addWidget(b)
        gv.addLayout(h)
        self.ck_ver3d = QCheckBox("Mostrar o perfil em 3D (forma real)")
        self.ck_ver3d.setChecked(True)
        gv.addWidget(self.ck_ver3d)
        v.addWidget(g)
        self.sp_ang.valueChanged.connect(lambda a: self.seletor.definir(ang=a))
        g = QGroupBox("Linhas (grupo)")
        gv = QVBoxLayout(g)
        self.lista = QListWidget()
        gv.addWidget(self.lista, 1)
        hb = QHBoxLayout()
        self.bt_todas = QPushButton("Todas sem perfil")
        self.bt_limpar = QPushButton("Limpar")
        hb.addWidget(self.bt_todas)
        hb.addWidget(self.bt_limpar)
        gv.addLayout(hb)
        v.addWidget(g, 1)


    def mostrar_atual(self, k: int | None, ln: dict | None, m=None):
        """Mostra o perfil que a linha k já tem (nome, material, dimensões, rotação e alinhamento)."""
        self._atual = None
        if ln is None:
            self.lb_atual.setText("Clique numa linha na vista para ver o perfil que ela já tem.")
            self.bt_usar.setEnabled(False)
            return
        L = float(np.linalg.norm(ln["b"] - ln["a"]))
        nome = ln.get("perfil") or ""
        if not nome:
            self.lb_atual.setText(f"<b>L{k + 1}</b> ({L:.0f} mm): <i>sem perfil</i> — ainda não é membro.")
            self.bt_usar.setEnabled(False)
            return
        sec = (m.secoes.get(nome) if m is not None else None) or {}
        mat = sec.get("Material", "")
        dims = []
        if sec.get("t3"):
            dims.append(f"d = {sec['t3']:.0f} mm")
        if sec.get("t2"):
            dims.append(f"bf = {sec['t2']:.0f} mm")
        if sec.get("Area"):
            dims.append(f"A = {sec['Area'] / 100:.1f} cm²")
        extra = []
        if ln.get("ang"):
            extra.append(f"rotação {ln['ang']:g}°")
        if ln.get("cardinal") not in (None, 10):
            extra.append(f"ponto de inserção {ln['cardinal']}")
        self.lb_atual.setText(f"<b>L{k + 1}</b> ({L:.0f} mm): <b>{nome}</b>" + (f" ({mat})" if mat else "")
                              + ("<br>" + ", ".join(dims) if dims else "")
                              + ("<br>" + ", ".join(extra) if extra else ""))
        self._atual = (nome, mat, ln.get("ang") or 0.0)
        self.bt_usar.setEnabled(True)

    def usar_atual(self):
        if not self._atual:
            return False
        nome, mat, ang = self._atual
        if mat:
            self.definir_material(mat)
        self.definir_perfil(nome)
        self.sp_ang.setValue(float(ang))
        return True

    # ---- perfil em grupos --------------------------------------------------------------------------------------
    def carregar_materiais(self, m, atual: str | None = None):
        from nucleo.modelador import material_padrao
        self._m = m
        self.definir_material(atual or self._material or material_padrao(m))

    def definir_material(self, nome: str, props: dict | None = None):
        """Material do membro: nome no modelo (+ propriedades, se veio da biblioteca e ainda não está no modelo)."""
        from nucleo.materiais import procurar
        from nucleo.modelador import MATERIAIS_PADRAO
        self._material, self._mat_props = nome, props
        d = props or (self._m.materiais.get(nome) if self._m is not None else None) or MATERIAIS_PADRAO.get(nome)
        if d is None:
            mt = procurar(nome)
            d = mt.props() if mt is not None and mt.estrutural else {}
        fy = d.get("Fy")
        self.lb_material.setText(f"<b>{nome}</b>" + (f"  (Fy {fy:g} MPa)" if fy else ""))
        self.lb_material.setToolTip(d.get("origem", ""))

    def material(self) -> str | None:
        return self._material

    def material_props(self) -> dict | None:
        return self._mat_props

    def escolher_material(self, escolher=None):
        """Botão Material…: diálogo Material (biblioteca › classe › material); OK aplica ao membro."""
        from interface.material_ui import escolher_material
        mt = (escolher or escolher_material)(self, self._material, "Material do perfil")
        if mt is not None:
            self.definir_material(mt.nome_modelo, mt.props())
        return mt

    def editar_perfil(self, editar=None):
        """Botão Editar…: diálogo Editar perfil sobre o tamanho escolhido; OK cria a seção editada no modelo e a
        escolhe (os membros criados depois usam ela)."""
        from interface.perfil_editar_ui import editar_perfil, nome_livre
        from nucleo.modelador import catalogo, secao_catalogo
        m, nome = self._m, self.cb_perfil.currentText().strip()
        if m is None or not nome:
            return None
        sec = m.secoes.get(nome)
        if sec is None and nome in catalogo():
            sec = secao_catalogo(nome, self._material or "A36")
        if sec is None:
            return None
        mat = sec.get("Material") or self._material or "A36"
        gama = float((m.materiais.get(mat) or {}).get("gama", 7.849e-5) or 7.849e-5)
        r = (editar or editar_perfil)(self, sec, nome, mat, catalogo().get(sec.get("Perfil") or nome), gama)
        if not r:
            return None
        novo, s = r
        novo = nome_livre(m, novo)
        s["SectionName"] = novo
        m.secoes[novo] = s
        self.carregar_perfis(m, novo)
        return novo

    def carregar_perfis(self, m, atual: str = ""):
        self.grupos = grupos_perfis(m)
        self._sec_modelo = dict(m.secoes)
        self.carregar_materiais(m, (m.secoes.get(atual) or {}).get("Material"))
        self.cb_norma.blockSignals(True)
        self.cb_norma.clear()
        self.cb_norma.addItems(list(self.grupos))
        self.cb_norma.blockSignals(False)
        self.definir_perfil(atual or next(iter(m.secoes), ""))

    def definir_perfil(self, nome: str):
        """Posiciona norma/tipo/tamanho no perfil dado (prefere o grupo do catálogo ao "No modelo")."""
        alvo = None
        for norma, tipos in self.grupos.items():
            for tipo, nomes in tipos.items():
                if nome in nomes and (alvo is None or alvo[0] == NO_MODELO):
                    alvo = (norma, tipo)
        if alvo is None:
            alvo = (self.cb_norma.itemText(0), None)
        self.cb_norma.setCurrentText(alvo[0])
        self._norma_mudou(alvo[0])
        if alvo[1]:
            self.cb_tipo.setCurrentText(alvo[1])
            self._tipo_mudou(alvo[1])
        self.cb_perfil.setCurrentText(nome)

    def _norma_mudou(self, norma):
        self.cb_tipo.blockSignals(True)
        self.cb_tipo.clear()
        self.cb_tipo.addItems(list(self.grupos.get(norma, {})))
        self.cb_tipo.blockSignals(False)
        self._tipo_mudou(self.cb_tipo.currentText())

    def _tipo_mudou(self, tipo):
        nomes = self.grupos.get(self.cb_norma.currentText(), {}).get(tipo, [])
        atual = self.cb_perfil.currentText()
        self.cb_perfil.blockSignals(True)
        self.cb_perfil.clear()
        self.cb_perfil.addItems(nomes)
        if atual in nomes:
            self.cb_perfil.setCurrentText(atual)
        self.cb_perfil.blockSignals(False)
        self._perfil_mudou(self.cb_perfil.currentText())

    def _perfil_mudou(self, nome):
        from nucleo.modelador import catalogo
        c = catalogo().get(nome)
        sec = getattr(self, "_sec_modelo", {}).get(nome)
        if sec is not None and sec.get("Material") and hasattr(self, "lb_material"):   # seção do modelo
            self.definir_material(sec["Material"])
        if sec is None and c:
            from nucleo.modelador import secao_catalogo
            try:
                sec = secao_catalogo(nome, "A36")
            except Exception:
                sec = None
        if sec and hasattr(self, "seletor"):
            self.seletor.definir(secao=sec)
            self.perfil_mudou.emit()
        if c:
            self.lb_perfil.setText(f"{c.get('familia', '')}: d = {c['d']:.0f} mm, bf = {c.get('bf', 0):.0f} mm, "
                                   f"A = {c['A'] / 100:.1f} cm², massa ≈ {c['A'] * 7.85e-3:.1f} kg/m")
        elif nome in getattr(self, "_sec_modelo", {}):
            self.lb_perfil.setText("Seção definida no modelo (aba Seções).")
        else:
            self.lb_perfil.setText("")


NO_MODELO = "No modelo"


def grupos_perfis(m=None) -> dict:
    """{norma: {tipo: [perfis]}} — norma e tipo saem da família do catálogo ("W (AISC)" → AISC › W); os perfis em
    ordem de massa. Primeiro grupo: as seções que já estão no modelo."""
    import re

    from nucleo.modelador import catalogo
    g: dict = {}
    if m is not None and m.secoes:
        tipos: dict = {}
        for nome in m.secoes:
            t = re.match(r"[A-Za-z]+", nome)
            tipos.setdefault(t.group(0) if t else "Outros", []).append(nome)
        g[NO_MODELO] = dict(sorted(tipos.items()))
    por = {}
    for nome, c in catalogo().items():
        fam = c.get("familia", "Outros (catálogo)")
        mm = re.match(r"(.+?)\s*\((.+)\)", fam)
        tipo, norma = (mm.group(1), mm.group(2)) if mm else (fam, "Catálogo")
        por.setdefault(norma, {}).setdefault(tipo, []).append(((c.get("d", 0), c.get("A", 0)), nome))
    ordem = ["AISC", "Gerdau", "ArcelorMittal", "DIN 1025"]
    for norma in sorted(por, key=lambda n: (ordem.index(n) if n in ordem else 99, n)):
        g[norma] = {t: [n for _, n in sorted(v)] for t, v in sorted(por[norma].items())}
    return g


# ---- controle -------------------------------------------------------------------------------------------------------
def _tracejar(a, b, centro=False, n: int = 24) -> list:
    """Segmentos de uma linha tracejada (construção) ou traço-ponto (linha de centro)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    out = []
    padrao = (0.6, 0.15, 0.08, 0.17) if centro else (0.6, 0.4)      # frações de cada período: traço, vão, (ponto, vão)
    t = 0.0
    passo = 1.0 / n
    while t < 1.0 - 1e-9:
        s = t
        for i, f in enumerate(padrao):
            e = min(s + f * passo, 1.0)
            if i % 2 == 0 and e > s:
                out.append((a + (b - a) * s, a + (b - a) * e))
            s = e
        t += passo
    return out


def _txt_ponto(p):
    return "(" + ", ".join(f"{x:.0f}" for x in p) + ")"


class ControleEsboco(QObject):
    """Estado do esboço/membro estrutural ligado à janela principal (j)."""

    def __init__(self, j):
        super().__init__(j)
        self.j = j
        self.ativo = False            # editando um esboço
        self.membro = False           # PropertyManager do Membro estrutural aberto
        self.ferramenta = "linha"
        self.plano: S.Plano | None = None
        self.ini = None               # último ponto (uv) da cadeia de linhas / 1º canto do retângulo
        self.arrasto = None           # ponto sendo arrastado (ferramenta Selecionar)
        self.historico: list = []     # Ctrl+Z: estados do modelo antes de cada operação do esboço/membro
        self.refazer: list = []       # Ctrl+Y
        self.sel: list[int] = []      # linhas selecionadas (índices em m.esboco["linhas"])
        self._copia = None
        self._docs_direita = []
        self.cursor = None            # (uv, relação, encaixe) do último movimento do mouse
        self.modo3d = False           # Esboço 3D (SOLIDWORKS 3D Sketch): Tab troca o plano que o cursor segue
        self.base3d = "XY"            # XY / XZ / YZ / livre
        self.ini3d = None             # último ponto (3D) da cadeia no esboço 3D
        self._snap3d = None           # ponto 3D existente onde o cursor grudou (pode estar fora do plano ativo)
        self._snap_ref = None         # entidade onde o cursor grudou (meio/sobre a linha) → relação automática
        self._ini_info = None         # (encaixe, ref) do 1º clique da linha
        self.pts: list = []           # cliques já dados na ferramenta de vários cliques (círculo, arco, retângulos…)
        self.tang = None              # (direção uv, ref) do Arco tangente
        self.sel_ext: list[str] = []  # pontos/arcos selecionados (refs "L5.a", "P3", "A2", "A2.c", "O")
        self._est = (None, None)      # (assinatura, estado) — cache do estado de definição
        self._cota_pend: list[str] = []  # Cota inteligente: entidades já clicadas
        self.tipo_previa_cota = None     # tipo da cota que acompanha o cursor (prévia)
        self.cota_sel = None          # cota selecionada (clique no valor; Del apaga, arrastar move)
        self._cotas_tela = []         # [(k, posição 3D do texto, texto)] da última pintura — clique/duplo clique
        self.escolhendo = None        # ferramenta à espera do plano (SOLIDWORKS: Esboço → clique num plano)
        self.plano_sob = None         # plano sob o cursor (vista ou árvore) enquanto escolhe
        self.pe = PainelEsboco()
        self.pmb = PainelMembro()
        self.pep = PainelEscolherPlano()
        self.area_pe, self.area_pmb = rolagem(self.pe), rolagem(self.pmb)
        self.pep.cancelar.connect(lambda: self.cancelar_escolha())
        self.pep.passou.connect(lambda n: self.passar_plano(n) if self.escolhendo else None)
        self.pep.escolheu.connect(lambda n: self.escolher_plano(n))
        self.pe.ok.connect(lambda: self.sair(True))
        self.pe.cancelar.connect(lambda: self.sair(False))
        self.pmb.ok.connect(self.aplicar_membro)
        self.pmb.cancelar.connect(self.fechar_membro)
        self.pe.cb_plano.currentIndexChanged.connect(self._plano_escolhido)
        self.pe.bt_novo_plano.clicked.connect(lambda *_: self.novo_plano())
        self.pe.bt_normal.clicked.connect(lambda *_: self.normal_a())
        for chave, b in self.pe.bt_ferr.items():
            b.clicked.connect(lambda *_, c=chave: self.usar(c))
        self.pe.bt_inicio.clicked.connect(lambda *_: self.comecar_em((self.pe.sp_u0.value(), self.pe.sp_v0.value())))
        self.pe.bt_inserir.clicked.connect(lambda *_: self.inserir_digitado())
        self.pe.bt_apagar.clicked.connect(lambda *_: self.apagar_selecionadas())
        self.pe.bt_membro.clicked.connect(lambda *_: self.abrir_membro())
        self.pe.bt_cota.clicked.connect(lambda *_: self.dialogo_cota(self.sel[0]) if self.sel else
                                        QMessageBox.information(self.j, "Cota inteligente",
                                                                "Selecione uma linha (clique nela ou na lista)."))
        self.pe.lista.itemSelectionChanged.connect(self._lista_mudou)
        self.pe.rel.relacao.connect(self.adicionar_relacao)
        self.pe.rel.cotar.connect(self.cotar_selecao)
        self.pe.rel.apagar.connect(self.apagar_relacao)
        self.pe.rel.editar_cota.connect(self.editar_cota)
        for chave, b in self.pe.bt_acao.items():
            b.clicked.connect(lambda *_, c=chave: getattr(self, "acao_" + c)())
        self.pe.sp_grade.valueChanged.connect(lambda _: self.j.desenhar() if self.ativo else None)
        self.pe.ck_ver_grade.toggled.connect(lambda _: self.j.desenhar() if self.ativo else None)
        self.pe.prop.construcao.connect(lambda _: self.acao_construcao())
        self.pe.prop.parametros.connect(self.mudar_parametros)
        self.pe.prop.apagar_rel.connect(self._apagar_rel_prop)
        self.pe.multi.relacao.connect(self.adicionar_relacao)
        self.pe.prop.relacao.connect(self.adicionar_relacao)
        self.pe.multi.apagar_rel.connect(self._apagar_rel_prop)
        self.pe.multi.construcao.connect(lambda _: self.acao_construcao())
        self.pe.prop.editar_cota.connect(self.editar_cota)
        self.pmb.bt_todas.clicked.connect(lambda *_: self._membro_sel([k for k, ln in enumerate(self.linhas)
                                                                        if not ln["perfil"]]))
        self.pmb.bt_limpar.clicked.connect(lambda *_: self._membro_sel([]))
        self.pmb.seletor.mudou.connect(lambda _: self.j.desenhar() if self.membro else None)
        self.pmb.sp_ang.valueChanged.connect(lambda _: self.j.desenhar() if self.membro else None)
        self.pmb.ck_ver3d.toggled.connect(lambda _: self.j.desenhar() if self.membro else None)
        self.pmb.perfil_mudou.connect(lambda: self.j.desenhar() if self.membro else None)

    # ---- desfazer / refazer -------------------------------------------------------------------------------------
    def marco(self):
        """Guarda o estado do modelo antes de uma operação (Ctrl+Z volta para ele)."""
        self.historico.append(copy.deepcopy(vars(self.m)))
        del self.historico[:-40]
        self.refazer.clear()

    def _trocar_estado(self, de: list, para: list, nome: str):
        if not de or not self.j.proj:
            return False
        para.append(copy.deepcopy(vars(self.m)))
        vars(self.m).update(de.pop())
        self.sel, self.ini, self.arrasto, self.cursor = [], None, None, None
        self.sel_ext, self.pts, self._cota_pend = [], [], []
        self.cota_sel = None
        if self.ativo:
            self._recarregar_planos(self.plano.nome if self.plano else None)
            self._lista()
        if self.membro:
            self._membro_sel([])
        self.j.editor.recarregar()
        self.j._modelo_mudou()
        self.j.desenhar()
        self.j.log(f"{nome} ({len(self.historico)} para desfazer, {len(self.refazer)} para refazer)")
        return True

    def desfazer(self):
        return self._trocar_estado(self.historico, self.refazer, "Desfeito")

    def refazer_(self):
        return self._trocar_estado(self.refazer, self.historico, "Refeito")

    # ---- acesso ao modelo --------------------------------------------------------------------------------------
    @property
    def m(self):
        return self.j.proj.sap

    @property
    def linhas(self) -> list[dict]:
        return S.esboco_do_modelo(self.m)["linhas"]

    def _planos(self) -> list[S.Plano]:
        return S.planos_do_modelo(self.m)

    def _recarregar_planos(self, nome: str | None = None):
        cb = self.pe.cb_plano
        cb.blockSignals(True)
        cb.clear()
        ps = self._planos()
        for p in ps:
            cb.addItem(p.nome)
        cb.addItem(S.ESBOCO_3D)
        cb.setItemData(len(ps), "Esboço 3D: desenha no espaço; Tab troca o plano seguido (XY → XZ → YZ → livre)",
                       Qt.ToolTipRole)
        if nome == S.ESBOCO_3D:
            cb.setCurrentIndex(len(ps))
            cb.blockSignals(False)
            self._ativar_3d(True)
            return
        k = next((i for i, p in enumerate(ps) if p.nome == nome), 0)
        cb.setCurrentIndex(k)
        cb.blockSignals(False)
        self.modo3d = False
        self.plano = ps[k]

    # ---- escolher o plano (SOLIDWORKS: Esboço → "selecione um plano") ---------------------------------------------
    def iniciar(self, ferramenta: str = "linha"):
        """Botão Esboço / ferramenta fora do esboço: pede o plano (clique num plano da vista ou da árvore). Se um
        plano já está destacado na árvore, entra direto nele."""
        j = self.j
        if self.ativo:
            self.usar(ferramenta)
            return True
        if not j.proj:
            j.novo()
        dest = getattr(j, "destaque", None)
        if isinstance(dest, tuple) and len(dest) >= 2 and dest[0] == "plano":
            self.entrar(plano=dest[1], ferramenta=ferramenta)
            return True
        if self.membro:
            self.fechar_membro()
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        j.voltar_ao_modelo()
        self.escolhendo, self.plano_sob = ferramenta, None
        self.pep.carregar([p.nome for p in self._planos()] + [S.ESBOCO_3D])
        if j.pilha.indexOf(self.pep) < 0:
            j.pilha.addWidget(self.pep)
        j.pilha.setCurrentWidget(self.pep)
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("1 Esboço")
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("plano")
        j.log("Selecione um plano para criar o esboço — clique num plano da vista ou da lista (Esc cancela).")
        j.desenhar()
        return False

    def escolher_plano(self, nome: str | None):
        if not self.escolhendo or not nome:
            return False
        f = self.escolhendo
        self.escolhendo, self.plano_sob = None, None
        self.j.canto.mostrar(None)
        self.entrar(plano=nome, ferramenta=f)
        return True

    def cancelar_escolha(self):
        if not self.escolhendo:
            return False
        self.escolhendo, self.plano_sob = None, None
        self.j.canto.mostrar(None)
        self.j.pilha.setCurrentIndex(0)
        self.j.log("Esboço cancelado.")
        self.j.desenhar()
        return True

    def passar_plano(self, nome: str | None):
        """Cursor sobre um plano (vista ou árvore): o plano fica realçado, como no SOLIDWORKS."""
        if not self.escolhendo or nome == self.plano_sob:
            return
        self.plano_sob = nome
        self.j.desenhar()

    def plano_na_tela(self, x, y) -> str | None:
        return A.plano_no_raio(self.m, *self._raio(x, y), self._planos())

    def _desenhar_planos(self, pl):
        """Planos como no SOLIDWORKS: contorno azul com alças nos cantos e o nome na borda; o sob o cursor realçado."""
        fs = max(8, self.j._fonte() - 3)
        for p in self._planos():
            C4 = A.retangulo_plano(self.m, p)
            sob = p.nome == self.plano_sob
            cor = "#1e88e5" if sob else "#90caf9"
            segs = np.array([(C4[i], C4[(i + 1) % 4]) for i in range(4)]).reshape(-1, 3)
            pl.add_mesh(pv.line_segments_from_points(segs), color=cor, line_width=3 if sob else 1.5, pickable=False)
            if sob:
                pl.add_mesh(pv.PolyData(C4, faces=[4, 0, 1, 2, 3]), color="#bbdefb", opacity=0.25, pickable=False)
            pl.add_mesh(pv.PolyData(C4), color=cor, point_size=8, pickable=False)        # alças
            pl.add_point_labels(np.array([C4[3] + (C4[2] - C4[3]) * 0.04]), [p.nome], font_size=fs,
                                text_color="#0d47a1" if sob else "#5c8fbf", shape_opacity=0.0, show_points=False,
                                always_visible=True, pickable=False, bold=sob)
        o = np.zeros(3)
        pl.add_mesh(pv.PolyData(np.array([o])), color="#d32f2f", point_size=9, render_points_as_spheres=True,
                    pickable=False)

    # ---- entrar / sair -------------------------------------------------------------------------------------------
    def entrar(self, plano: str | None = None, ferramenta: str = "linha"):
        """Editar esboço no plano dado (nome; padrão: o último usado ou XY)."""
        j = self.j
        if not j.proj:
            j.novo()
        self.escolhendo, self.plano_sob = None, None
        if self.membro:
            self.fechar_membro()
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        if j.desenhando:
            j.alternar_desenho(False)
        n = S.linhas_das_barras(self.m)                       # barras do modelo viram linhas selecionáveis
        if n:
            j.log(f"Esboço: {n} barra(s) do modelo entraram como linhas (com o perfil de cada uma).")
        if plano is None and self.plano is None:            # 1ª vez: abre no plano com mais linhas do modelo
            sug = S.plano_sugerido(self.m)
            plano = sug.nome if sug is not None else None
        self._copia = copy.deepcopy(S.esboco_do_modelo(self.m))
        self._copia_modelo = copy.deepcopy({k: v for k, v in vars(self.m).items() if k != "esboco"})
        self._barras_mudaram = False
        self.ativo = True
        self._recarregar_planos(plano or (self.plano.nome if self.plano else None))
        self.sel, self.ini = [], None
        j.pilha.setCurrentWidget(self.area_pe)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        self._docs_direita = j.esconder_direita(True)            # SOLIDWORKS: o esboço ocupa a tela
        j.modo_tela_cheia_esboco(True)
        j.canto.mostrar("esboco")
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("1 Esboço")                          # o CommandManager acompanha o comando
        self.usar(ferramenta, redesenhar=False)
        self._lista()
        self.normal_a()

    def sair(self, manter: bool = True):
        if not self.ativo:
            return
        if not manter and self._copia is not None:
            mudou = len(self._copia["linhas"]) != len(self.linhas) or len(self._copia["planos"]) != \
                len(S.esboco_do_modelo(self.m)["planos"])
            self.m.esboco = self._copia
            if self._barras_mudaram:                          # ✗ também desfaz as barras apagadas no esboço
                vars(self.m).update(self._copia_modelo)
                self.j.editor.recarregar()
                self.j._modelo_mudou()
            if mudou or self._barras_mudaram:
                self.j.log("Esboço: alterações descartadas.")
        elif self._copia is not None and (len(self._copia["linhas"]) != len(self.linhas)):
            self.j.modificado = True
            self.j._titulo()
        self.ativo, self.ini, self.sel, self.cursor = False, None, [], None
        self.sel_ext, self.pts, self.tang, self._cota_pend = [], [], None, []
        self.cota_sel = None
        self._copia = None
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        self.j.barra_estado(None)
        self.j.esconder_direita(False, self._docs_direita)
        self.j.modo_tela_cheia_esboco(False)
        self.j._camera, self.j._sem_camera = "iso", True       # volta para a vista 3D enquadrada
        n = len(self.linhas)
        sem = sum(not ln["perfil"] for ln in self.linhas)
        if manter:
            self.j.log(f"Esboço fechado: {n} linha(s), {sem} sem perfil (use Membro estrutural para virar barra).")
        self.j.arvore.carregar(self.m)                         # FeatureManager mostra o que mudou
        self.j.desenhar()

    def usar(self, ferramenta: str, redesenhar: bool = True, manter_cadeia: bool = False):
        self.ferramenta = ferramenta
        self.pts, self.tang = [], None
        if ferramenta != "cota":
            self._cota_pend = []
        if not manter_cadeia:
            self.ini = self.ini3d = None
            if self.modo3d:
                self._ancorar(None)
        self.cursor = None
        self.pe.bt_ferr[ferramenta].setChecked(True)
        ajuda = {
            "linha": "Linha: clique no início e nos pontos seguintes (a linha continua do último ponto). Botão "
                     "direito ou Esc termina a cadeia. Desenhe à mão e depois dê a medida com a Cota inteligente "
                     "(ou digite Δu/Δv ou L/ângulo e Enter).",
            "retangulo": "Retângulo: clique em dois cantos opostos (ou digite Δu/Δv a partir do início e Enter).",
            "selecionar": "Selecionar: clique nas linhas (clique de novo tira); duplo clique dá a cota. Del apaga; "
                          "Membro estrutural dá perfil às selecionadas.",
            "cota": "Cota inteligente: clique numa entidade e num lugar vazio (comprimento, raio) ou em duas entidades "
                    "(distância entre pontos, entre linhas paralelas, ponto–linha, ângulo). Duplo clique numa linha: "
                    "comprimento e ângulo.",
            "aparar": "Aparar: clique no trecho que sai (entre cruzamentos). Trecho sem cruzamento é apagado.",
            "estender": "Estender: clique perto da ponta da linha; ela vai até a próxima entidade.",
            **{k: v[2] for k, v in C.FERRAMENTAS.items()},
        }[ferramenta]
        nome = (f"Esboço 3D, {self._txt_base()}" if self.modo3d else (self.plano.nome if self.plano else "–"))
        self.pe.lb_ajuda.setText(f"Plano: {nome}. {ajuda}")
        if self.ativo:
            self.j.statusBar().showMessage(ajuda.split(":", 1)[-1].strip())
        if redesenhar:
            self.j.desenhar()

    def _plano_escolhido(self, k):
        ps = self._planos()
        if k == len(ps):
            self._ativar_3d(True)
            self.usar(self.ferramenta, redesenhar=False)
            self.normal_a()
            return
        if 0 <= k < len(ps):
            self.modo3d = False
            self.plano = ps[k]
            self.ini = None
            self.usar(self.ferramenta, redesenhar=False)
            self.normal_a()

    # ---- esboço 3D ----------------------------------------------------------------------------------------------
    def _ativar_3d(self, sim: bool = True):
        self.modo3d = sim
        self.ini = self.ini3d = self._snap3d = None
        if sim:
            self.plano = S.plano_3d(self.base3d)

    def _ancorar(self, q3=None):
        """Plano base do esboço 3D passando pelo ponto (o último da cadeia); a cadeia continua dele."""
        if q3 is None:
            q3 = self.ini3d
        self.plano = S.plano_3d(self.base3d, q3)
        self.ini = None if self.ini3d is None else self.plano.para_2d(self.ini3d)

    def tab_3d(self):
        """Tab no esboço 3D: XY → XZ → YZ → livre (só pontos existentes) → XY…"""
        if not (self.ativo and self.modo3d):
            return False
        self.base3d = S.proxima_base_3d(self.base3d)
        self._ancorar()
        self.usar(self.ferramenta, redesenhar=False, manter_cadeia=True)
        self.j.log(f"Esboço 3D: {self._txt_base()}")
        self.j.desenhar()
        return True

    def _txt_base(self) -> str:
        if self.base3d == "livre":
            return "plano LIVRE — o ponto só gruda em pontas, meios e nós existentes (Tab: volta a XY)"
        return f"seguindo o plano {self.base3d} pelo último ponto (Tab troca: XY → XZ → YZ → livre)"

    def novo_plano(self, plano: S.Plano | None = None):
        if plano is None:
            d = DialogoPlano(self.j, self.plano)
            if not d.exec():
                return None
            try:
                plano = d.plano(self.m)
            except ValueError as e:
                QMessageBox.warning(self.j, "Plano", str(e))
                return None
        self.marco()
        nomes = {p.nome for p in self._planos()}
        base, k = plano.nome, 2
        while plano.nome in nomes:
            plano.nome = f"{base} ({k})"
            k += 1
        S.esboco_do_modelo(self.m)["planos"].append(plano)
        self._recarregar_planos(plano.nome)
        self.usar(self.ferramenta, redesenhar=False)
        self.j.log(f"Plano criado: {plano.nome} — origem {_txt_ponto(plano.origem)}, normal {_txt_ponto(plano.normal)}")
        self.normal_a()
        return plano

    def normal_a(self):
        """Câmera olhando de frente para o plano (eixo u para a direita, v para cima)."""
        if self.plano is None:
            return
        if self.modo3d:                                  # esboço 3D: vista isométrica, como o SOLIDWORKS
            self.j._camera, self.j._sem_camera = "iso", True
            self.j.desenhar()
            return
        self.j._sem_camera = False
        self.j._camera = "esboco"
        self.j.desenhar()
        self.camera_normal(self.j.vista)
        self.j.vista.render()

    def camera_normal(self, pl):
        p = self.plano
        u0, u1, v0, v1 = self._extensao()
        c = p.para_3d(((u0 + u1) / 2, (v0 + v1) / 2))
        tam = max(u1 - u0, v1 - v0)
        pl.camera.focal_point = tuple(c)
        pl.camera.position = tuple(c + p.normal * 4 * tam)
        pl.camera.up = tuple(p.v)
        pl.enable_parallel_projection()
        pl.camera.parallel_scale = 0.6 * max(u1 - u0, (v1 - v0) * 1.2)
        pl.reset_camera_clipping_range()

    def _extensao(self):
        """Retângulo (u0, u1, v0, v1) do plano que cobre o modelo e o esboço, com folga."""
        p = self.plano
        P = [p.para_2d(q) for q in list(self.m.juntas.values()) + S.pontos_do_esboco(self.m)]
        if not P:
            return -3000.0, 3000.0, -3000.0, 3000.0
        P = np.array(P)
        lo, hi = P.min(axis=0), P.max(axis=0)
        folga = max(0.3 * float((hi - lo).max()), 20.0)          # ajusta ao esboço (pequeno ou grande)
        return lo[0] - folga, hi[0] + folga, lo[1] - folga, hi[1] + folga

    # ---- da tela para o plano ------------------------------------------------------------------------------------
    def _tela(self, P):
        ren = self.j.vista.renderer
        out = []
        for q in P:
            ren.SetWorldPoint(*q, 1.0)
            ren.WorldToDisplay()
            out.append(ren.GetDisplayPoint()[:2])
        return np.array(out, float).reshape(-1, 2)

    def _raio(self, x, y):
        ren = self.j.vista.renderer
        r = []
        for z in (0.0, 1.0):
            ren.SetDisplayPoint(x, y, z)
            ren.DisplayToWorld()
            w = ren.GetWorldPoint()
            r.append(np.array(w[:3]) / w[3])
        return r

    def ponto(self, x, y, tol_px: float = 12.0, ignorar=None):
        """Clique/cursor (pixels) → (uv, relação "H"/"V"/"", encaixe "ponta"/"meio"/"nó"/"grade"/"")."""
        p = self.plano
        self._snap3d = None
        self._snap_ref = None
        q_cursor = p.raio(*self._raio(x, y))
        if q_cursor is None and not self.modo3d:
            return None
        uv = p.para_2d(q_cursor) if q_cursor is not None else np.zeros(2)
        enc = ""
        livre = self.modo3d and self.base3d == "livre"
        if self.pe.ck_pontos.isChecked() or livre:
            # encaixes como o OSNAP do CADCraft/AutoCAD: ponta > meio > interseção > nó > sobre a linha
            no_pl = [ln for ln in self.linhas if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
            cand = []
            if self.modo3d:                    # esboço 3D: gruda em pontas, meios e nós de qualquer plano
                for ln in self.linhas:
                    cand += [(ln["a"], "ponta", None), (ln["b"], "ponta", None),
                             ((ln["a"] + ln["b"]) / 2, "meio", f"L{ln['id']}")]
                cand += [(c, "nó", None) for c in self.m.juntas.values()]
            for ln in no_pl:
                cand += [(ln["a"], "ponta", None), (ln["b"], "ponta", None),
                         ((ln["a"] + ln["b"]) / 2, "meio", f"L{ln['id']}")]
            e = S.esboco_do_modelo(self.m)
            arcos_pl = [o for o in e["arcos"] if abs(p.distancia(o["c"])) < 1]
            for o in arcos_pl:                                      # arcos: centro e pontas
                cand.append((o["c"], "centro", f"A{o['id']}"))
                if not o.get("circulo"):
                    cand += [(o["a"], "ponta", None), (o["b"], "ponta", None)]
            cand += [(o["p"], "ponta", None) for o in e["pontos"] if abs(p.distancia(o["p"])) < 1]
            if not self.modo3d:                    # outros esboços (outros planos): pontas que tocam este plano
                ids_pl = {ln["id"] for ln in no_pl}
                for ln in self.linhas:
                    if ln["id"] not in ids_pl:
                        cand += [(ln[k], "ponta", None) for k in ("a", "b") if abs(p.distancia(ln[k])) < 1]
                for o in e["arcos"]:
                    if abs(p.distancia(o["c"])) >= 1 and not o.get("circulo"):
                        cand += [(o[k], "ponta", None) for k in ("a", "b") if abs(p.distancia(o[k])) < 1]
            if abs(p.distancia(np.zeros(3))) < 1:  # origem (coincidente com a origem, como no SOLIDWORKS)
                cand.append((np.zeros(3), "origem", "O"))
            seg = [(p.para_2d(ln["a"]), p.para_2d(ln["b"])) for ln in no_pl[:300]]
            for i in range(len(seg)):
                for k in range(i + 1, len(seg)):
                    q = S.intersecao_2d(*seg[i], *seg[k])
                    if q is not None:
                        cand.append((p.para_3d(q), "interseção", None))
            if not self.modo3d:
                cand += [(c, "nó", None) for c in self.m.juntas.values() if abs(p.distancia(c)) < 1]
            if ignorar is not None:                                   # arrastando: não gruda nele mesmo
                cand = [c for c in cand if np.linalg.norm(np.asarray(c[0]) - ignorar) > 0.5]
                no_pl = [ln for ln in no_pl if np.linalg.norm(ln["a"] - ignorar) > 0.5
                         and np.linalg.norm(ln["b"] - ignorar) > 0.5]
            prio = {"origem": 0, "ponta": 0, "meio": 1, "centro": 1, "interseção": 2, "nó": 3}
            if cand:
                T = self._tela([c[0] for c in cand])
                d = np.linalg.norm(T - np.array([x, y]), axis=1)
                perto = [k for k in range(len(cand)) if d[k] < tol_px]
                if perto:
                    k = min(perto, key=lambda i: (prio[cand[i][1]], d[i]))
                    uv, enc, self._snap_ref = p.para_2d(cand[k][0]), cand[k][1], cand[k][2]
                    if self.modo3d:
                        self._snap3d = np.asarray(cand[k][0], float)
            if not enc and no_pl:                                    # "mais próximo": cai sobre a linha
                A, B = self._tela([ln["a"] for ln in no_pl]), self._tela([ln["b"] for ln in no_pl])
                c = np.array([x, y], float)
                V = B - A
                s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
                d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
                k = int(np.argmin(d))
                if d[k] < tol_px * 0.6:
                    a2, b2 = p.para_2d(no_pl[k]["a"]), p.para_2d(no_pl[k]["b"])
                    uv = a2 + (b2 - a2) * float(np.clip((uv - a2) @ (b2 - a2) / ((b2 - a2) @ (b2 - a2)), 0, 1))
                    enc = "sobre a linha"
                    self._snap_ref = f"L{no_pl[k]['id']}"
        if livre and not enc:
            return None                        # plano livre: só pontos existentes
        if q_cursor is None and not enc:
            return None
        if not enc and self.pe.ck_grade.isChecked():
            g = self.pe.sp_grade.value()
            uv = np.round(uv / g) * g
            enc = "grade"
        rel = ""
        if self.ini is not None and self.pe.ck_hv.isChecked() and enc in ("grade", "") and \
                self.ferramenta in LINHA_TIPO:
            uv, rel = S.travar_hv(self.ini, uv)
        return np.asarray(uv, float), rel, enc

    def linha_na_tela(self, x, y, tol_px: float = 10.0):
        if not self.linhas:
            return None
        A = self._tela([ln["a"] for ln in self.linhas])
        B = self._tela([ln["b"] for ln in self.linhas])
        c = np.array([x, y], float)
        V = B - A
        s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
        d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
        k = int(np.argmin(d))
        return k if d[k] < tol_px else None

    # ---- ações ---------------------------------------------------------------------------------------------------
    def duplo_clique(self, x, y) -> bool:
        """Duplo clique numa linha (fora da ferramenta Linha/Retângulo): cota inteligente, como no SOLIDWORKS."""
        if self.ativo and not self.membro:
            kc = self.cota_na_tela(x, y)
            if kc is not None:
                self.arrasto = None
                self.cota_sel = kc
                self.editar_cota(kc)
                return True
        if not self.ativo or self.membro or self.ferramenta in ("linha", "retangulo"):
            return False
        k = self.linha_na_tela(x, y)
        if k is None:
            return False
        self.arrasto = None
        self.dialogo_cota(k)
        return True

    def dialogo_cota(self, k: int):
        p = self.plano
        outras = [i for i, ln in enumerate(self.linhas) if i != k and abs(p.distancia(ln["a"])) < 1
                  and abs(p.distancia(ln["b"])) < 1]
        d = DialogoCota(self.j, self.m, p, k, outras)
        if d.exec() == QDialog.Accepted:
            return self.cotar(k, **d.valores())
        return False

    def clique(self, x, y):
        if self.escolhendo:
            return self.escolher_plano(self.plano_na_tela(x, y))
        if self.membro:
            k = self.linha_na_tela(x, y)
            if k is not None:
                self.pmb.mostrar_atual(k, self._linha_com_barra(k), self.m)   # perfil que a linha já tem
                self._membro_sel([i for i in self.sel if i != k] if k in self.sel else self.sel + [k])
                return
            ref = self.entidade_na_tela(x, y) if self.plano is not None else None
            if ref and ref[0] == "A" and "." not in ref:                 # arco: membro curvo (trechos retos)
                self.sel_ext = [r for r in self.sel_ext if r != ref] if ref in self.sel_ext else self.sel_ext + [ref]
                self._membro_sel(self.sel)
            return
        kc = self.cota_na_tela(x, y) if self.ferramenta in ("selecionar", "cota") else None
        if kc is not None:                                          # clicou no valor: seleciona e arrasta a cota
            self.marco()
            self.cota_sel = kc
            self._cota_pend = []
            self.arrasto = {"cota": kc, "xy": (x, y), "mexeu": False}
            self.j.desenhar()
            return
        if self.cota_sel is not None:
            self.cota_sel = None
        if self.ferramenta == "selecionar":
            q = self.ponta_na_tela(x, y)
            if q is not None:                                         # botão apertado numa ponta: arrastar
                self.marco()
                self.arrasto = {"atual": q.copy(), "inicio": q.copy(), "xy": (x, y)}
                return
            ref = self.entidade_na_tela(x, y)
            if ref is not None:
                self.alternar_ref(ref)
            return
        if self.ferramenta == "cota":
            return self._clique_cota(x, y)
        if self.ferramenta in ("aparar", "estender"):
            return self._aparar_estender(x, y)
        r = self.ponto(x, y)
        if r is None:
            return
        if self.ferramenta in C.CLIQUES and self.ferramenta != "linha_centro":
            return self._clique_multiplo(r)
        self._ult = (r[1], r[2], self._snap_ref)
        if self.ini is None and not self.modo3d:
            self._ini_info = (r[2], self._snap_ref)
        self.colocar(r[0])

    def ponta_na_tela(self, x, y, tol_px: float = 9.0):
        """Ponta de linha do plano do esboço sob o cursor (3D) ou None."""
        p = self.plano
        pts = [ln[e] for ln in self.linhas for e in ("a", "b")
               if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
        esb = S.esboco_do_modelo(self.m)
        pts += [o["p"] for o in esb["pontos"] if abs(p.distancia(o["p"])) < 1]
        pts += [o[k] for o in esb["arcos"] if abs(p.distancia(o["c"])) < 1
                for k in (("c",) if o.get("circulo") else ("c", "a", "b"))]
        if not pts:
            return None
        d = np.linalg.norm(self._tela(pts) - np.array([x, y], float), axis=1)
        k = int(np.argmin(d))
        return np.asarray(pts[k], float) if d[k] < tol_px else None

    def arrastar(self, x, y):
        """Mouse com o botão apertado numa ponta: o ponto (e as linhas e o nó ligados nele) acompanha o cursor."""
        if "cota" in self.arrasto:                                  # arrastando a cota: muda onde ela fica
            q = self.plano.raio(*self._raio(x, y))
            if q is None:
                return
            c = S.esboco_do_modelo(self.m)["cotas"][self.arrasto["cota"]]
            c["pos"] = np.asarray(q, float)
            self.arrasto["mexeu"] = True
            self.j.desenhar()
            return
        r = self.ponto(x, y, ignorar=self.arrasto["atual"])
        if r is None:
            return
        novo = self.plano.para_3d(r[0])
        if np.linalg.norm(novo - self.arrasto["atual"]) < 1e-6:
            return
        try:
            res = R.arrastar(self.m, self.arrasto["atual"], novo)   # respeita relações e cotas
        except ValueError:
            return                                                   # preso por relação/cota: não anda
        self.arrasto["atual"] = novo
        if res.get("no") is not None:
            self.arrasto["no"] = res["no"]
        self.cursor = r
        self.j.desenhar()

    def soltar(self, x, y):
        """Fim do arrasto. Sem movimento = clique: seleciona a linha."""
        a, self.arrasto = self.arrasto, None
        if a is None:
            return None
        if "cota" in a:
            if not a["mexeu"] and self.historico:
                self.historico.pop()
            else:
                self.j.modificado = True
            self.j.desenhar()
            return None
        if np.linalg.norm(a["atual"] - a["inicio"]) < 1e-6:
            if self.historico:
                self.historico.pop()                                  # não mexeu: não conta para o Ctrl+Z
            ref = self.entidade_na_tela(*a["xy"])                     # como no SOLIDWORKS: seleciona o ponto
            if ref is not None:
                self.alternar_ref(ref)
            return None
        self.j.modificado = True
        self.j.log(f"Ponto movido: {_txt_ponto(a['inicio'])} → {_txt_ponto(a['atual'])}"
                   + (f" (nó {a['no']} e as barras ligadas a ele)" if a.get("no") is not None else ""))
        if a.get("no") is not None:
            self._barras_mudaram = True
            self.j.editor.recarregar()
            self.j._modelo_mudou()
        self._lista()
        self.cursor = None
        self.j.desenhar()
        return a["atual"]

    def limpar_selecao(self):
        self.selecionar([])

    def colocar(self, uv):
        """Ponto do esboço (clicado ou digitado) para a ferramenta ativa."""
        uv = np.asarray(uv, float)
        if self.modo3d:
            return self._colocar_3d(uv)
        if self.ini is None:
            self.ini = uv
            self.j.desenhar()
            return None
        self.marco()
        novas = []
        cons = self.pe.ck_construcao.isChecked()
        auto = []
        if self.ferramenta == "retangulo":
            try:
                ls = G.retangulo_canto(self.m, self.plano, self.ini, uv, construcao=cons)
            except ValueError:
                self.historico.pop()
                return None
            novas = [self.linhas.index(o) for o in ls]
            self.ini = None
        else:
            centro = self.ferramenta == "linha_centro"
            k = S.adicionar_linha(self.m, self.plano.para_3d(self.ini), self.plano.para_3d(uv), self.plano.nome,
                                  construcao=cons or centro, centro=centro)
            if k is not None:
                novas.append(k)
                ref = f"L{self.linhas[k]['id']}"
                rel, enc, sref = getattr(self, "_ult", ("", "", None))
                auto = C.relacoes_automaticas(enc, rel, "b", ref, sref)
                if self._ini_info is not None:
                    auto += [a for a in C.relacoes_automaticas(self._ini_info[0], "", "a", ref, self._ini_info[1])]
            self._ini_info = None
            self._ult = ("", "", None)
            self.ini = uv
        if novas:
            self._relacoes_auto(auto)
            pontas = {tuple(self.linhas[k][e]) for k in novas for e in ("a", "b")}
            lig = sum(S.ligar_ponto(self.m, q) for q in pontas if not self.linhas[novas[0]].get("construcao"))
            if lig:
                self.j.log(f"Esboço: linha ligada no meio de {lig} outra(s) (a outra foi dividida no ponto).")
            self.j.modificado = True
            self._lista()
        self.j.desenhar()
        return novas

    def _colocar_3d(self, uv):
        q3 = self._snap3d if self._snap3d is not None else self.plano.para_3d(uv)
        self._snap3d = None
        if self.ini3d is None:
            self.ini3d = np.asarray(q3, float)
            self._ancorar()
            self.j.desenhar()
            return None
        self.marco()
        novas = []
        if self.ferramenta == "retangulo":
            try:
                pares = S.retangulo(self.plano, self.ini, self.plano.para_2d(q3))
            except ValueError:
                return None
            self.ini3d = None
        else:
            pares = [(self.ini3d, q3)]
            self.ini3d = np.asarray(q3, float)
        for a, b in pares:
            k = S.adicionar_linha(self.m, a, b, S.ESBOCO_3D)
            if k is not None:
                novas.append(k)
        self._ancorar()
        if novas:
            for q in {tuple(self.linhas[k][e]) for k in novas for e in ("a", "b")}:
                S.ligar_ponto(self.m, q)
            self.j.modificado = True
            self._lista()
        self.j.desenhar()
        return novas

    def comecar_em(self, uv):
        self.ini = np.asarray(uv, float)
        self.j.desenhar()

    def inserir_digitado(self):
        if not self.ativo or self.ferramenta not in ("linha", "retangulo"):
            self.usar("linha")
        if self.ini is None:
            self.ini = np.array([self.pe.sp_u0.value(), self.pe.sp_v0.value()])
        if self.pe.rb_polar.isChecked() and self.ferramenta == "linha":
            uv = S.ponto_digitado(self.ini, comprimento=self.pe.sp_comp.value(), angulo=self.pe.sp_ang.value())
        else:
            uv = S.ponto_digitado(self.ini, du=self.pe.sp_du.value(), dv=self.pe.sp_dv.value())
        return self.colocar(uv)

    def fim_cadeia(self):
        self.ini = self.ini3d = None
        self.pts, self.tang, self._cota_pend = [], None, []
        self.j.desenhar()

    def cotar(self, k: int, comprimento: float | None = None, angulo: float | None = None, ref: int | None = None):
        """Cota inteligente: a linha k passa a ter o comprimento e/ou o ângulo dados (nucleo.esboco.cotar_linha)."""
        ln = self.linhas[k]
        if ln["perfil"]:
            QMessageBox.information(self.j, "Cota inteligente",
                                    f"A linha L{k + 1} já é membro ({ln['perfil']}): as barras não acompanham a cota. "
                                    "Apague o membro (aba Barras) ou desenhe outra linha.")
            return False
        self.marco()
        try:
            S.cotar_linha(self.m, self.plano, k, comprimento, angulo, ref)
        except ValueError as e:
            self.historico.pop()
            QMessageBox.information(self.j, "Cota inteligente", str(e))
            return False
        partes = ([f"{comprimento:g} mm"] if comprimento is not None else []) + \
                 ([f"{angulo:g}°" + (f" com L{ref + 1}" if ref is not None else "")] if angulo is not None else [])
        self.j.log(f"Cota: L{k + 1} = {', '.join(partes)}")
        self.j.modificado = True
        self._lista()
        self.j.desenhar()
        return True

    def selecionar(self, idx, ext: list[str] | None = None):
        self.sel = sorted(set(idx))
        if ext is not None:
            self.sel_ext = list(ext)
        elif not idx:
            self.sel_ext = []
        lst = self.pe.lista
        lst.blockSignals(True)
        for r in range(lst.count()):
            lst.item(r).setSelected(lst.item(r).data(Qt.UserRole) in self.sel)
        lst.blockSignals(False)
        self._painel_rel()
        self.j.desenhar()

    def _lista_mudou(self):
        self.sel = sorted(it.data(Qt.UserRole) for it in self.pe.lista.selectedItems())
        self._painel_rel()
        self.j.desenhar()

    def _lista(self):
        lst = self.pe.lista
        lst.blockSignals(True)
        lst.clear()
        for k, ln in enumerate(self.linhas):
            L = np.linalg.norm(ln["b"] - ln["a"])
            it = QListWidgetItem(f"L{k + 1}  {L:.0f} mm  {ln['perfil'] or '(sem perfil)'}  — "
                                 f"{_txt_ponto(ln['a'])} → {_txt_ponto(ln['b'])}")
            it.setData(Qt.UserRole, k)
            it.setToolTip(ln["plano"] or "")
            lst.addItem(it)
            it.setSelected(k in self.sel)
        lst.blockSignals(False)
        self._painel_rel()

    def apagar_selecionadas(self):
        if self.cota_sel is not None:
            k, self.cota_sel = self.cota_sel, None
            self.marco()
            R.remover_cota(self.m, k)
            self._depois_de_mudar("Cota apagada.")
            return 1
        ext = [x for x in self.sel_ext if x[0] in "AP" and "." not in x]
        if not self.sel and not ext:
            return 0
        self.marco()
        e = S.esboco_do_modelo(self.m)
        for x in ext:
            o = R.entidade(e, x)
            if o is not None:
                e["arcos" if x[0] == "A" else "pontos"].remove(o)
        R.limpar_referencias(e)
        self.sel_ext = []
        r = S.remover_linhas(self.m, self.sel, apagar_barras=True) if self.sel else {"linhas": 0, "barras": []}
        n = r["linhas"] + len(ext)
        self.j.log(f"Esboço: {n} linha(s) apagada(s)" + (f" e {len(r['barras'])} barra(s) do modelo"
                                                          if r["barras"] else ""))
        self.sel = []
        self.j.modificado = True
        if r["barras"]:
            self._barras_mudaram = True
            self.j.editor.recarregar()
            self.j._modelo_mudou()
        self._lista()
        self.j.desenhar()
        return n

    # ---- entidades, relações e cotas (como o PropertyManager Adicionar relações do SOLIDWORKS) ----------------------
    def _no_plano(self, *P) -> bool:
        return self.plano is not None and all(abs(self.plano.distancia(q)) < 1 for q in P)

    def entidade_na_tela(self, x, y, tol_px: float = 9.0) -> str | None:
        """Ref da entidade sob o cursor: ponto (ponta de linha/arco, centro, ponto de esboço, origem) > linha > arco."""
        e = S.esboco_do_modelo(self.m)
        pts = [(np.zeros(3), "O")]
        for ln in e["linhas"]:
            if self._no_plano(ln["a"], ln["b"]):
                pts += [(ln["a"], f"L{ln['id']}.a"), (ln["b"], f"L{ln['id']}.b")]
        for o in e["arcos"]:
            if self._no_plano(o["c"]):
                pts.append((o["c"], f"A{o['id']}.c"))
                if not o.get("circulo"):
                    pts += [(o["a"], f"A{o['id']}.a"), (o["b"], f"A{o['id']}.b")]
        pts += [(o["p"], f"P{o['id']}") for o in e["pontos"] if self._no_plano(o["p"])]
        c = np.array([x, y], float)
        d = np.linalg.norm(self._tela([q for q, _ in pts]) - c, axis=1)
        k = int(np.argmin(d))
        if d[k] < tol_px:
            return pts[k][1]
        k = self.linha_na_tela(x, y)
        if k is not None:
            return f"L{self.linhas[k]['id']}"
        melhor = None
        for o in e["arcos"]:
            if not self._no_plano(o["c"]):
                continue
            T = self._tela(G.pontos_arco(o, 4.0))
            A, B = T[:-1], T[1:]
            V = B - A
            t = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
            dd = float(np.min(np.linalg.norm(A + V * t[:, None] - c, axis=1)))
            if dd < tol_px and (melhor is None or dd < melhor[0]):
                melhor = (dd, f"A{o['id']}")
        return melhor[1] if melhor else None

    def alternar_ref(self, ref: str):
        """Clique de seleção: liga/desliga a entidade (linhas em self.sel; pontos e arcos em self.sel_ext)."""
        if ref[0] == "L" and "." not in ref:
            k = next(i for i, ln in enumerate(self.linhas) if f"L{ln['id']}" == ref)
            self.selecionar([i for i in self.sel if i != k] if k in self.sel else self.sel + [k], self.sel_ext)
        else:
            ext = [x for x in self.sel_ext if x != ref] if ref in self.sel_ext else self.sel_ext + [ref]
            self.selecionar(self.sel, ext)

    def refs_sel(self) -> list[str]:
        """Seleção em refs, na ordem que as relações esperam: pontos, linhas, arcos."""
        pts = [x for x in self.sel_ext if "." in x or x[0] in "PO"]
        arcos = [x for x in self.sel_ext if x[0] == "A" and "." not in x]
        return pts + [f"L{self.linhas[k]['id']}" for k in self.sel if k < len(self.linhas)] + arcos

    def estado(self):
        """Estado de definição (cache: só recalcula quando o esboço muda)."""
        e = S.esboco_do_modelo(self.m)
        if not (e["linhas"] or e["arcos"] or e["pontos"]):
            return None
        P = [ln[k] for ln in e["linhas"] for k in "ab"] + [o[k] for o in e["arcos"] for k in "cab"] + \
            [o["p"] for o in e["pontos"]]
        ass = (len(e["linhas"]), len(e["arcos"]), len(e["pontos"]), len(e["relacoes"]), len(e["cotas"]),
               round(float(np.sum(np.abs(P))), 4), len(self.m.juntas),
               tuple(bool(ln.get("perfil")) for ln in e["linhas"]))
        if self._est[0] != ass:
            try:
                self._est = (ass, R.estado(self.m))
            except Exception:                                       # nunca derruba o desenho
                self._est = (ass, None)
        return self._est[1]

    def _painel_rel(self):
        if not self.j.proj:
            return
        refs = self.refs_sel()
        try:
            tipos = R.relacoes_possiveis(self.m, refs)
        except Exception:
            tipos = []
        self.pe.rel.mostrar_possiveis(tipos, refs)
        self.pe.rel.carregar(S.esboco_do_modelo(self.m))
        st = self.estado()
        self.pe.rel.mostrar_estado(st)
        ents = [r for r in refs if "." not in r and r != "O"]
        pr = None
        if len(ents) == 1 and len(refs) == 1:
            try:
                pr = PR.propriedades(self.m, None if self.modo3d else self.plano, ents[0], st)
            except Exception:                                       # nunca derruba a seleção
                pr = None
        self.pe.prop.carregar(pr)
        self.pe.prop.mostrar_relacoes(tipos if pr is not None else [])
        self.pe.prop.setVisible(pr is not None)
        multi = pr is None and bool(refs)                            # 2+ entidades, ou uma ponta / a origem
        if multi:
            try:
                e = S.esboco_do_modelo(self.m)
                linarc = [r for r in refs if "." not in r and r[0] in "LA"]
                cons = (all(R.entidade(e, r).get("construcao") for r in linarc) if linarc else None)
                self.pe.multi.carregar([PR.nome_ref(r) for r in refs], PR.relacoes_da_selecao(self.m, refs),
                                       PR.estado_da_selecao(self.m, refs, st), tipos, cons)
            except Exception:  # noqa: BLE001 — painel é só informação
                multi = False
        self.pe.multi.setVisible(multi)
        self.pe.g_prop.setVisible(pr is not None or multi)

    def mudar_parametros(self, d: dict):
        """Propriedades da linha: comprimento/ângulo/pontas digitados → a linha muda respeitando as relações."""
        refs = [r for r in self.refs_sel() if r[0] == "L" and "." not in r]
        if len(refs) != 1 or self.plano is None or self.modo3d:
            return False
        self.marco()
        try:
            PR.mudar_linha(self.m, self.plano, refs[0], **d)
        except ValueError as ex:
            vars(self.m).update(self.historico.pop())
            self._painel_rel()                                   # volta os campos ao valor de antes
            self._aviso("Propriedades", str(ex))
            self.pe.prop.lb_info.setText(f"⚠ {ex}")
            self.j.desenhar()
            return False
        self._depois_de_mudar(f"{refs[0]}: " + ", ".join(f"{k} = {v}" for k, v in d.items()))
        return True

    def _apagar_rel_prop(self, tipo: str, k: int):
        self.marco()
        (R.remover_relacao if tipo == "rel" else R.remover_cota)(self.m, k)
        self._depois_de_mudar("Relação/cota apagada.")

    def _aviso(self, titulo, msg):
        """Mensagem sem janela modal (não trava o desenho nem os testes): vai para o log e para o painel."""
        self.j.log(f"{titulo}: {msg}")
        self.pe.rel.lb_sel.setText(f"⚠ {titulo}: {msg}")

    def _depois_de_mudar(self, texto: str | None = None):
        self.j.modificado = True
        if texto:
            self.j.log(texto)
        self._lista()
        self.j.desenhar()

    def _base_pl(self):
        p = self.plano
        return None if (p is None or self.modo3d) else (p.origem, p.u, p.v)

    def _relacoes_auto(self, auto):
        """Relações que o SOLIDWORKS põe sozinho ao desenhar (H/V, ponto médio, coincidente). Redundante/conflito:
        simplesmente não entra. Encaixe que virou ponta (linha dividida) não precisa de relação."""
        e = S.esboco_do_modelo(self.m)
        for tipo, refs in auto:
            alvo = R.entidade(e, refs[-1])
            if tipo in ("ponto_medio", "coincidente") and alvo is not None and refs[-1][0] == "L":
                q = R.coord(e, refs[0])
                if min(np.linalg.norm(q - alvo["a"]), np.linalg.norm(q - alvo["b"])) <= R.TOL:
                    continue
            try:
                R.adicionar_relacao(self.m, tipo, refs)
            except ValueError:
                pass

    def adicionar_relacao(self, tipo: str):
        refs = self.refs_sel()
        self.marco()
        try:
            R.adicionar_relacao(self.m, tipo, refs)
        except ValueError as ex:
            self.historico.pop()
            self._aviso(R.RELACOES.get(tipo, tipo), str(ex))
            return False
        self._depois_de_mudar(f"Relação {R.RELACOES[tipo]}: {', '.join(refs)}")
        self._painel_rel()                       # como no SW: a seleção fica e a relação aparece em "existentes"
        return True

    def apagar_relacao(self):
        x = self.pe.rel.escolhido()
        if x is None:
            return False
        self.marco()
        (R.remover_relacao if x[0] == "rel" else R.remover_cota)(self.m, x[1])
        self._depois_de_mudar("Relação/cota apagada.")
        return True

    def editar_cota(self, k: int, valor: float | None = None):
        c = S.esboco_do_modelo(self.m)["cotas"][k]
        if valor is None:
            un = "°" if c["tipo"] in ("angulo", "angulo_eixo") else " mm"
            valor, ok = self._pedir_valor(R.COTAS.get(c["tipo"], c["tipo"]), c["valor"], un)
            if not ok:
                return False
        return self._cotar(c["tipo"], c["refs"], valor, c.get("base"))

    def _cotar(self, tipo, refs, valor, base=None):
        base = base if base is not None else self._base_pl()
        self.marco()
        try:
            alvo = R.alvo_angulo(self.m, refs, valor, base) if tipo == "angulo" else None
            R.adicionar_cota(self.m, tipo, refs, valor, base=base, alvo=alvo)
        except ValueError as ex:
            self.historico.pop()
            self._aviso("Cota", str(ex))
            return False
        self._depois_de_mudar(f"Cota: {R.COTAS[tipo]} {', '.join(refs)} = {valor:g}")
        return True

    def cotar_selecao(self, refs: list[str] | None = None, tipo: str | None = None, valor: float | None = None):
        """Cota inteligente de 1 ou 2 entidades. Linha sozinha: diálogo de comprimento e ângulo."""
        refs = self.refs_sel() if refs is None else refs
        if not 1 <= len(refs) <= 2:
            self._aviso("Cota inteligente", "selecione 1 ou 2 entidades")
            return False
        if len(refs) == 1 and refs[0][0] == "L" and "." not in refs[0] and tipo is None:
            k = next(i for i, ln in enumerate(self.linhas) if f"L{ln['id']}" == refs[0])
            return self.dialogo_cota(k)
        if not R.cotas_possiveis(self.m, refs):
            self._aviso("Cota inteligente", f"não há cota entre {', '.join(refs)}")
            return False
        if tipo is None or valor is None:
            d = DialogoCotaSel(self.j, self.m, refs, self._base_pl())
            if d.exec() != QDialog.Accepted:
                return False
            tipo, valor = d.tipo(), d.valor()
        return self._cotar(tipo, refs, valor)

    def _clique_cota(self, x, y):
        """Cota inteligente (SOLIDWORKS): clique na entidade (ou em duas); o clique seguinte num lugar vazio coloca a
        cota ali e abre a caixa Modificar. Entre dois pontos o lugar escolhe: acima/abaixo horizontal, ao lado
        vertical, na diagonal alinhada."""
        ref = self.entidade_na_tela(x, y)
        q = self.plano.raio(*self._raio(x, y)) if self.plano is not None else None
        uv = None if q is None else self.plano.para_2d(q)
        colocar = ref is None or len(self._cota_pend) == 2 or (self._cota_pend and ref == self._cota_pend[-1])
        if colocar:
            if not self._cota_pend or uv is None:
                return None
            refs, self._cota_pend = self._cota_pend, []
            pts = [r for r in refs if "." in r or r[0] in "PO"]
            return self.cotar_em(pts + [r for r in refs if r not in pts], uv)
        self._cota_pend.append(ref)
        self.pe.rel.lb_sel.setText(f"Cota: {', '.join(self._cota_pend)} — clique onde a cota fica"
                                   + (" (ou noutra entidade)" if len(self._cota_pend) == 1 else ""))
        self.j.desenhar()
        return None

    def cotar_em(self, refs: list[str], uv, valor: float | None = None):
        """Cria a cota das entidades `refs` colocada em `uv` (plano). Valor: caixa Modificar com o valor atual."""
        try:
            tipo, refs = CG.tipo_e_refs(self.m, refs, self.plano, uv)   # o lugar do cursor escolhe (SOLIDWORKS)
        except ValueError:
            self._aviso("Cota inteligente", f"não há cota entre {', '.join(refs)}")
            return False
        base = self._base_pl()
        try:
            atual = R.valor_atual(self.m, tipo, refs, base)
        except Exception:                                           # noqa: BLE001
            atual = 0.0
        if valor is None:
            un = "°" if tipo in ("angulo", "angulo_eixo") else " mm"
            valor, ok = self._pedir_valor(R.COTAS[tipo], abs(atual) if tipo not in ("angulo", "angulo_eixo")
                                          else atual, un)
            if not ok:
                return False
        if not self._cotar(tipo, refs, valor):
            return False
        c = next(c for c in S.esboco_do_modelo(self.m)["cotas"] if c["tipo"] == tipo and c["refs"] == list(refs))
        c["pos"] = self.plano.para_3d(uv)
        self.j.desenhar()
        return True

    def _clique_multiplo(self, r):
        """Ferramentas de vários cliques (retângulos, círculo, arcos, ponto, linha pelo meio)."""
        uv = r[0]
        if self.modo3d:
            self._aviso(FERRAMENTAS[self.ferramenta], "use um plano (no esboço 3D só Linha e Retângulo)")
            return None
        if self.ferramenta == "arco_tangente" and not self.pts:
            self.tang = C.tangente_em(self.m, self.plano, uv)
            if self.tang is None:
                self._aviso("Arco tangente", "comece na ponta de uma linha ou de um arco")
                return None
        self.pts.append(np.asarray(uv, float))
        if len(self.pts) < C.CLIQUES[self.ferramenta]:
            self.j.desenhar()
            return None
        pts, self.pts = self.pts, []
        self.marco()
        try:
            novas = C.criar(self.m, self.plano, self.ferramenta, pts, self.pe.ck_construcao.isChecked(), self.tang)
        except ValueError as ex:
            self.historico.pop()
            self._aviso(FERRAMENTAS[self.ferramenta], str(ex))
            return None
        self.tang = None
        self._depois_de_mudar(f"{FERRAMENTAS[self.ferramenta]}: {', '.join(novas)}")
        return novas

    def _aparar_estender(self, x, y):
        ref = self.entidade_na_tela(x, y)
        q = self.plano.raio(*self._raio(x, y)) if self.plano is not None else None
        if ref is None or q is None or ref == "O" or ref[0] == "P":
            return None
        ref = ref.split(".")[0]
        self.marco()
        try:
            if self.ferramenta == "aparar":
                txt = G.aparar(self.m, self.plano, ref, q)
            else:
                txt = "estendida" if G.estender(self.m, self.plano, ref, q) else ""
        except ValueError as ex:
            self.historico.pop()
            self._aviso(FERRAMENTAS[self.ferramenta], str(ex))
            return None
        if not txt:
            self.historico.pop()
            self._aviso("Estender", "não há entidade na direção da linha")
            return None
        self.sel, self.sel_ext = [], []
        self._depois_de_mudar(f"{FERRAMENTAS[self.ferramenta]}: {ref} {txt}")
        return txt

    # ---- ações sobre a seleção ----------------------------------------------------------------------------------
    def _refs_entidades(self):
        return [r for r in self.refs_sel() if "." not in r and r[0] in "LA"]

    def _acao(self, nome, f):
        self.marco()
        try:
            novas = f()
        except ValueError as ex:
            self.historico.pop()
            self._aviso(nome, str(ex))
            return None
        self.sel, self.sel_ext = [], []
        self._depois_de_mudar(f"{nome}: {len(novas) if isinstance(novas, list) else novas} entidade(s)")
        return novas

    def acao_construcao(self):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Construção", "selecione linhas ou arcos")
        return self._acao("Construção", lambda: G.alternar_construcao(self.m, refs))

    def acao_deslocar(self, valores: dict | None = None):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Deslocar", "selecione as linhas/arcos (contorno)")
        if valores is None:
            d = DialogoDeslocar(self.j, len(refs))
            if d.exec() != QDialog.Accepted:
                return None
            valores = d.valores()
        return self._acao("Deslocar", lambda: G.deslocar(self.m, self.plano, refs, **valores))

    def acao_espelhar(self, eixo: str | None = None):
        refs = self._refs_entidades()
        if eixo is None:
            centros = [r for r in refs if r[0] == "L" and R.entidade(S.esboco_do_modelo(self.m), r).get("centro")]
            eixo = centros[0] if len(centros) == 1 else (refs[-1] if refs and refs[-1][0] == "L" and not centros
                                                          else None)
        if eixo is None or len([r for r in refs if r != eixo]) == 0:
            return self._aviso("Espelhar", "selecione as entidades e UMA linha de centro (o eixo)")
        return self._acao("Espelhar", lambda: G.espelhar(self.m, self.plano, [r for r in refs if r != eixo], eixo))

    def acao_padrao_linear(self, valores: dict | None = None):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Padrão linear", "selecione as entidades")
        if valores is None:
            d = DialogoPadraoLinear(self.j, len(refs))
            if d.exec() != QDialog.Accepted:
                return None
            valores = d.valores()
        return self._acao("Padrão linear", lambda: G.padrao_linear(self.m, self.plano, refs, **valores))

    def acao_padrao_circular(self, valores: dict | None = None):
        refs = self._refs_entidades()
        if not refs:
            return self._aviso("Padrão circular", "selecione as entidades (e, se quiser, um ponto = centro)")
        if valores is None:
            pts = [r for r in self.refs_sel() if "." in r or r[0] in "PO"]
            c = self.plano.para_2d(R.coord(S.esboco_do_modelo(self.m), pts[0])) if pts else (0.0, 0.0)
            d = DialogoPadraoCircular(self.j, len(refs), c)
            if d.exec() != QDialog.Accepted:
                return None
            valores = d.valores()
        return self._acao("Padrão circular", lambda: G.padrao_circular(self.m, self.plano, refs, **valores))

    def acao_converter(self):
        fora = [k for k in self.sel if not self._no_plano(self.linhas[k]["a"], self.linhas[k]["b"])]
        if not fora:
            return self._aviso("Converter entidades", "selecione linhas/barras de OUTRO plano (vista 3D) para "
                                                       "projetar neste plano")
        return self._acao("Converter entidades", lambda: G.converter_entidades(self.m, self.plano, linhas=fora))

    # ---- membro estrutural ---------------------------------------------------------------------------------------
    def abrir_membro(self, perfil: str | None = None):
        j = self.j
        if not j.proj:
            j.novo()
        pre = list(self.sel)
        self.pmb.lb_titulo.setText("Membro estrutural")
        if self.ativo:
            self.sair(True)
        S.linhas_das_barras(self.m)
        if j.pm_ativo:
            j.fechar_pm(redesenhar=False)
        atual = perfil or self.pmb.cb_perfil.currentText() or j.editor.cb_secao_nova.currentText()
        self.pmb.carregar_perfis(self.m, atual)
        self.membro = True
        j.pilha.setCurrentWidget(self.area_pmb)
        j._docks["Estudo"].show()
        j._docks["Estudo"].raise_()
        j.canto.mostrar("membro")
        if getattr(j, "cm", None) is not None:
            j.cm.mostrar("2 Perfil")
        self._docs_direita_membro = j.esconder_direita(True)
        j.modo_tela_cheia_esboco(True)
        self._membro_sel(pre)
        if not self.linhas:
            j.log("Membro estrutural: não há linhas de esboço — desenhe primeiro (Esboço › Linha) ou importe um IGES.")

    def editar_membro(self, secao: str, cardinal: int = 10, ang: float = 0.0):
        """Editar um membro estrutural da árvore: abre o PropertyManager com as linhas dele já escolhidas, o perfil e
        o alinhamento atuais (como Editar recurso no SOLIDWORKS)."""
        from nucleo.arvore_modelo import grupos_membros
        S.linhas_das_barras(self.m)
        alvo = set(grupos_membros(self.m).get((secao, int(cardinal), round(float(ang), 3)), []))
        ks = [k for k, ln in enumerate(self.linhas) if ln.get("perfil") and alvo & set(S.barras_das_linhas(self.m, [k]))]
        self.sel = ks
        self.abrir_membro(secao)
        self._membro_sel(ks)
        self.pmb.seletor.definir(cardinal=cardinal)
        self.pmb.sp_ang.setValue(float(ang))
        self.pmb.lb_titulo.setText(f"Membro estrutural — editar {secao}")
        return ks

    def _linha_com_barra(self, k: int) -> dict:
        """Linha k do esboço + rotação e ponto de inserção da barra que está sobre ela (se já é membro)."""
        ln = dict(self.linhas[k])
        if ln.get("perfil"):
            from nucleo.esboco import _no_segmento
            for f, b in self.m.barras.items():
                if b.get("secao") != ln["perfil"]:
                    continue
                pi, pj = self.m.juntas[b["i"]], self.m.juntas[b["j"]]
                if _no_segmento(pi, ln["a"], ln["b"], 1.0) and _no_segmento(pj, ln["a"], ln["b"], 1.0):
                    ln["ang"], ln["cardinal"], ln["barra"] = b.get("ang", 0.0), b.get("cardinal", 10), f
                    break
        return ln

    def _membro_sel(self, idx):
        self.sel = sorted(set(idx))
        lst = self.pmb.lista
        lst.clear()
        for k in self.sel:
            ln = self.linhas[k]
            lst.addItem(f"L{k + 1}  {np.linalg.norm(ln['b'] - ln['a']):.0f} mm  {ln['perfil'] or '(sem perfil)'}")
        for ref in self.sel_ext:
            if ref[0] == "A" and "." not in ref:
                lst.addItem(f"{ref}  arco (vira barras retas de até 10°)")
        self.j.desenhar()

    def aplicar_membro(self):
        esb = S.esboco_do_modelo(self.m)
        arcos = [k for k, o in enumerate(esb["arcos"]) if f"A{o['id']}" in self.sel_ext]
        if not self.sel and not arcos:
            QMessageBox.information(self.j, "Membro estrutural", "Clique nas linhas do esboço que viram barra.")
            return None
        perfil = self.pmb.cb_perfil.currentText().strip()
        self.marco()
        try:
            card, ang = self.pmb.seletor.cardinal, self.pmb.sp_ang.value()
            mat = self.pmb.material()
            from nucleo.modelador import garantir_material
            garantir_material(self.m, mat, self.pmb.material_props())
            r = S.membro_estrutural(self.m, self.sel, perfil, cardinal=card, ang=ang, material=mat) if self.sel                 else {"novas": [], "trocadas": []}
            if arcos:
                r["novas"] = list(r["novas"]) + list(G.membro_arcos(self.m, arcos, perfil, cardinal=card, ang=ang,
                                                                     material=mat))
        except ValueError as e:
            self.historico.pop()
            QMessageBox.warning(self.j, "Membro estrutural", str(e))
            return None
        self.sel_ext = []
        self.j.log(f"Membro estrutural {r.get('secao', perfil)} ({self.pmb.material()}): {len(self.sel)} linha(s) → {len(r['novas'])} barra(s) nova(s), "
                   f"{len(r['trocadas'])} trocada(s) de perfil.")
        self.fechar_membro(redesenhar=False)
        self.j.editor.recarregar()
        self.j._modelo_mudou()
        self.j.desenhar()
        return r

    def fechar_membro(self, redesenhar: bool = True):
        if self.membro:
            self.j.esconder_direita(False, getattr(self, "_docs_direita_membro", None))
            self.j.modo_tela_cheia_esboco(False)
        self.membro, self.sel, self.sel_ext = False, [], []
        self.j.pilha.setCurrentIndex(0)
        self.j.canto.mostrar(None)
        if redesenhar:
            self.j.desenhar()

    # ---- desenho -------------------------------------------------------------------------------------------------
    def desenhar(self, pl):
        """Linhas do esboço (sempre: sem perfil em azul) e, editando, grade do plano, pontas e cotas."""
        if not self.j.proj:
            return
        if not (self.ativo or self.membro or self.escolhendo) and self.j.mostrando_resultado():
            return                                    # resultado na tela: só o que foi modelado, sem o esboço
        ls = self.linhas
        fs = max(8, self.j._fonte() - 4)
        if self.escolhendo:
            self._desenhar_planos(pl)
        p = self.plano if self.ativo else None
        if p is not None:
            u0, u1, v0, v1 = self._extensao()
            tam_pl = max(u1 - u0, v1 - v0)
            atras = -p.normal * 0.002 * tam_pl
            if self.pe.ck_ver_grade.isChecked():           # grade só se pedida (um pouco atrás: linhas por cima)
                g = self.pe.sp_grade.value()
                passo = g * max(1, int(np.ceil(tam_pl / (40 * g))))
                us = np.arange(np.floor(u0 / passo) * passo, u1 + passo / 2, passo)
                vs = np.arange(np.floor(v0 / passo) * passo, v1 + passo / 2, passo)
                G = [(p.para_3d((u, vs[0])), p.para_3d((u, vs[-1]))) for u in us] + \
                    [(p.para_3d((us[0], v)), p.para_3d((us[-1], v))) for v in vs]
                pl.add_mesh(pv.line_segments_from_points(np.array(G).reshape(-1, 3) + atras), color="#d5dde5",
                            line_width=1, pickable=False)
            self._desenhar_origem(pl, p, 0.035 * tam_pl)
        st = self.estado() if self.ativo else None
        esb = S.esboco_do_modelo(self.m)
        if ls:
            cons = [k for k, ln in enumerate(ls) if ln.get("construcao") and not ln["perfil"]]
            sem = [k for k, ln in enumerate(ls) if not ln["perfil"] and not ln.get("construcao")]
            com = [k for k, ln in enumerate(ls) if ln["perfil"]]
            grupos = []
            if st is not None:                             # cores do SOLIDWORKS: azul sub, preto definido, vermelho conflito
                for chave in ("sub", "def", "conf"):
                    grupos.append(([k for k in sem if st["linhas"].get(k, "sub") == chave], COR_ESTADO[chave], 3))
            else:
                grupos.append((sem, COR_LINHA, 3))
            grupos += [(com if (self.ativo or self.membro) else [], COR_MEMBRO, 2)]
            for idx, cor, w in grupos + [(self.sel, COR_SEL, 7)]:
                idx = [k for k in idx if k < len(ls)]
                if idx:
                    P = np.array([[ls[k]["a"], ls[k]["b"]] for k in idx]).reshape(-1, 3)
                    pl.add_mesh(pv.line_segments_from_points(P), color=cor, line_width=w, pickable=False)
            if cons and (self.ativo or self.membro):       # construção tracejada; linha de centro traço-ponto
                por_cor = {}
                for k in cons:
                    cor = COR_ESTADO[st["linhas"].get(k, "sub")] if st is not None else COR_LINHA
                    por_cor.setdefault(cor, []).extend(_tracejar(ls[k]["a"], ls[k]["b"], ls[k].get("centro")))
                for cor, P in por_cor.items():
                    pl.add_mesh(pv.line_segments_from_points(np.array(P).reshape(-1, 3)), color=cor,
                                line_width=1.5, pickable=False)
        self._desenhar_arcos_pontos(pl, esb, st)
        if self.membro and self.pmb.ck_ver3d.isChecked():
            self._previa_perfil(pl)
        if p is None:
            if self.membro:
                self.j.statusBar().showMessage(
                    f"Membro estrutural ({self.pmb.cb_perfil.currentText()}): {len(self.sel)} linha(s) — clique nas "
                    "linhas; ✓ ou Enter aplica, Esc cancela")
            return
        no_plano = [k for k, ln in enumerate(ls) if abs(p.distancia(ln["a"])) < 1 and abs(p.distancia(ln["b"])) < 1]
        if no_plano:
            por_cor = {}
            for k in no_plano:
                cor = COR_MEMBRO if ls[k]["perfil"] else                     (COR_ESTADO[st["linhas"].get(k, "sub")] if st is not None else COR_LINHA)
                por_cor.setdefault(cor, []).extend((ls[k]["a"], ls[k]["b"]))
            for cor, pts in por_cor.items():
                pl.add_mesh(pv.PolyData(np.array(pts)), color=cor, point_size=6, render_points_as_spheres=True,
                            pickable=False)
        if self.ini is not None or self.pts:
            Q = [p.para_3d(q) for q in ([self.ini] if self.ini is not None else []) + list(self.pts)]
            pl.add_mesh(pv.PolyData(np.array(Q)), color=COR_PREVIA, point_size=12,
                        render_points_as_spheres=True, pickable=False)
        self._desenhar_relacoes_cotas(pl, esb, fs, tam_pl)
        self.j.barra_estado(st["texto"] if st is not None else "Subdefinido",
                            f"Editando esboço — {p.nome}",
                            COR_ESTADO["conf"] if st is not None and st["conflitos"] else
                            "#111111" if st is not None and st["gl"] == 0 else COR_ESTADO["sub"])
        self._previa(pl)

    def _desenhar_origem(self, pl, p, tam):
        """Origem do esboço como no SOLIDWORKS: só duas setas vermelhas (u e v) saindo do 0,0 e um ponto."""
        segs = []
        for d, n in ((np.array([1.0, 0.0]), np.array([0.0, 1.0])), (np.array([0.0, 1.0]), np.array([1.0, 0.0]))):
            ponta = d * tam
            segs += [(p.para_3d((0.0, 0.0)), p.para_3d(ponta)),
                     (p.para_3d(ponta), p.para_3d(ponta - d * 0.3 * tam + n * 0.15 * tam)),
                     (p.para_3d(ponta), p.para_3d(ponta - d * 0.3 * tam - n * 0.15 * tam))]
        pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color="#d32f2f", line_width=2.5,
                    pickable=False)
        pl.add_mesh(pv.PolyData(np.array([p.para_3d((0.0, 0.0))])), color="#d32f2f", point_size=7,
                    render_points_as_spheres=True, pickable=False)

    def _segs_previa(self) -> list:
        segs = [(self.linhas[k]["a"], self.linhas[k]["b"]) for k in self.sel if k < len(self.linhas)]
        esb = S.esboco_do_modelo(self.m)
        for o in esb["arcos"]:
            if f"A{o['id']}" in self.sel_ext:
                segs += G.segmentos_arco_membro(o)
        return segs

    def barras_em_previa(self, tol: float = 1.0) -> set:
        """Barras do modelo que estão sobre as linhas selecionadas no Membro estrutural (vão trocar de perfil): a vista
        não as desenha enquanto a prévia está à mostra — senão o perfil antigo esconde o novo."""
        if not (self.membro and self.pmb.ck_ver3d.isChecked()):
            return set()
        segs = [(np.asarray(a, float), np.asarray(b, float)) for a, b in self._segs_previa()]

        def sobre(p):
            for a, b in segs:
                ab = b - a
                L2 = float(ab @ ab)
                if L2 < 1e-12:
                    continue
                u = min(max(float((p - a) @ ab) / L2, 0.0), 1.0)
                if np.linalg.norm(a + u * ab - p) <= tol:
                    return True
            return False
        return {f for f, br in self.m.barras.items()
                if sobre(self.m.juntas[br["i"]]) and sobre(self.m.juntas[br["j"]])}

    def _previa_perfil(self, pl):
        """Membro estrutural: o perfil escolhido aparece nas linhas selecionadas, já no alinhamento e rotação."""
        from interface.perfil_ui import desenhar_solido, malha_perfis
        from nucleo import perfil_3d as P
        sec = self.pmb.seletor.secao
        card, ang = self.pmb.seletor.cardinal, self.pmb.sp_ang.value()
        segs = self._segs_previa()
        itens = [(P.aneis_3d(a, b, sec, card, ang), np.asarray(b) - np.asarray(a)) for a, b in segs
                 if np.linalg.norm(np.asarray(b) - np.asarray(a)) > 1e-6]
        desenhar_solido(pl, malha_perfis(itens), "#ffb74d", arestas="#4e342e", largura=1.6, nome="previa_perfil")

    def _desenhar_arcos_pontos(self, pl, esb, st):
        """Arcos/círculos (cor do estado; construção tracejada) e pontos de esboço."""
        sel_arcos = {x for x in self.sel_ext if x[0] == "A" and "." not in x}
        for k, o in enumerate(esb["arcos"]):
            Pa = G.pontos_arco(o, 4.0)
            ref = f"A{o['id']}"
            if ref in sel_arcos:
                cor, w = COR_SEL, 6
            elif o.get("perfil"):
                cor, w = COR_MEMBRO, 2
            elif o.get("construcao"):
                cor, w = "#78909c", 2
            else:
                cor, w = (COR_ESTADO[st["arcos"].get(k, "sub")] if st is not None else COR_LINHA), 3
            if o.get("construcao") and ref not in sel_arcos:
                segs = [(Pa[i], Pa[i + 1]) for i in range(0, len(Pa) - 1, 2)]
            else:
                segs = [(Pa[i], Pa[i + 1]) for i in range(len(Pa) - 1)]
            if segs:
                pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=cor, line_width=w,
                            pickable=False)
        if (self.ativo or self.membro) and esb["pontos"]:
            cores = [COR_ESTADO[st["pontos"].get(k, "sub")] if st is not None else COR_LINHA
                     for k in range(len(esb["pontos"]))]
            for cor in set(cores):
                Q = np.array([o["p"] for o, c in zip(esb["pontos"], cores) if c == cor])
                pl.add_mesh(pv.PolyData(Q), color=cor, point_size=9, render_points_as_spheres=True, pickable=False)
        if self.ativo:
            e = esb
            Q = [R.coord(e, x) for x in self.sel_ext + self._cota_pend if "." in x or x[0] in "PO"]
            if Q:
                pl.add_mesh(pv.PolyData(np.array(Q)), color=COR_SEL, point_size=14, render_points_as_spheres=True,
                            pickable=False)

    def _desenhar_relacoes_cotas(self, pl, esb, fs, tam_pl):
        """Glifos das relações (ao lado da entidade) e cotas de comando (valor em caixa), como no SOLIDWORKS."""
        p = self.plano
        gl = R.glifos(self.m)
        if gl:
            desl = p.v * 0.012 * tam_pl + p.u * 0.012 * tam_pl
            pl.add_point_labels(np.array([q + desl for q, _ in gl]), [t for _, t in gl], font_size=max(8, fs - 1),
                                text_color="#2e7d32", shape_color="#e8f5e9", shape_opacity=0.8, show_points=False,
                                always_visible=True, pickable=False)
        self._desenhar_cotas(pl, esb, fs)

    def _px(self, pl) -> float:
        """Tamanho de 1 pixel no mundo (no plano do esboço), para setas e folgas de tamanho fixo na tela."""
        cam = pl.camera
        h = max(1, int(pl.renderer.GetSize()[1]) or int(pl.window_size[1]))
        if cam.GetParallelProjection():
            return 2.0 * cam.GetParallelScale() / h
        return 2.0 * cam.GetDistance() * np.tan(np.radians(cam.GetViewAngle() / 2)) / h

    def _desenhar_cotas(self, pl, esb, fs):
        """Cotas como no SOLIDWORKS: linhas de chamada, linha de cota com setas cheias, valor no meio girado com a
        linha, preto e sem caixa (vermelho se em conflito; azul se selecionada)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        p = self.plano
        self._cotas_tela = []
        cs = esb.get("cotas", [])
        if not cs or p is None:
            return
        px = self._px(pl)
        st = self.estado()
        conf = {o[1] for o in (st or {}).get("conflitos", []) if o[0] == "cota"}
        por_cor: dict = {}
        for k, c in enumerate(cs):
            g = CG.geometria(self.m, c, p, px)
            if g is None:
                continue
            cor = "#1e88e5" if k == self.cota_sel else "#d32f2f" if k in conf else "#000000"
            segs, tris = por_cor.setdefault(cor, ([], []))
            segs += [(p.para_3d(a), p.para_3d(b)) for a, b in g["segs"]]
            tris += [[p.para_3d(q) for q in CG.triangulo_seta(a, d, px)] for a, d in g["setas"]]
            q3 = p.para_3d(g["pos"])
            self._cotas_tela.append((k, q3, g["texto"]))
            tx = vtkTextActor()
            tx.SetInput(g["texto"])
            tp = tx.GetTextProperty()
            tp.SetFontFamilyToArial()
            tp.SetFontSize(fs + 3)
            tp.SetColor(*[int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)])
            tp.SetJustificationToCentered()
            tp.SetVerticalJustificationToCentered()
            tp.SetOrientation(g["ang"])
            tx.GetPositionCoordinate().SetCoordinateSystemToWorld()
            tx.GetPositionCoordinate().SetValue(*q3)
            pl.add_actor(tx, reset_camera=False, pickable=False)
        for cor, (segs, tris) in por_cor.items():
            if segs:
                pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=cor, line_width=1.3,
                            pickable=False)
            if tris:
                V = np.array(tris).reshape(-1, 3)
                F = np.hstack([[3, 3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(tris))])
                pl.add_mesh(pv.PolyData(V, faces=F), color=cor, pickable=False, lighting=False)

    PREVIA_COTA = ("cota_prev_seg", "cota_prev_tri", "cota_prev_txt")

    def previa_cota(self, pl, uv):
        """Cota inteligente com a(s) entidade(s) já clicada(s): a cota acompanha o cursor e muda de tipo conforme o
        lugar (acima/abaixo = largura, ao lado = altura, na diagonal = comprimento), como no SOLIDWORKS. Devolve o
        tipo mostrado (ou None)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        for n in self.PREVIA_COTA:
            pl.remove_actor(n)
        self.tipo_previa_cota = None
        p = self.plano
        if not (self.ativo and self.ferramenta == "cota" and self._cota_pend and p is not None and uv is not None):
            return None
        try:
            tipo, refs = CG.tipo_e_refs(self.m, list(self._cota_pend), p, uv)
            base = self._base_pl()
            v = R.valor_atual(self.m, tipo, refs, base)
            c = {"tipo": tipo, "refs": refs, "valor": v if tipo in ("angulo", "angulo_eixo") else abs(v),
                 "pos": p.para_3d(uv), "base": base}
            px = self._px(pl)
            g = CG.geometria(self.m, c, p, px)
        except Exception:  # noqa: BLE001 — prévia é só visual
            return None
        if g is None:
            return None
        if g["segs"]:
            pl.add_mesh(pv.line_segments_from_points(np.array([(p.para_3d(a), p.para_3d(b)) for a, b in g["segs"]])
                                                     .reshape(-1, 3)), color=COR_PREVIA, line_width=1.6,
                        pickable=False, name=self.PREVIA_COTA[0])
        if g["setas"]:
            V = np.array([[p.para_3d(q) for q in CG.triangulo_seta(a, d, px)] for a, d in g["setas"]]).reshape(-1, 3)
            F = np.hstack([[3, 3 * i, 3 * i + 1, 3 * i + 2] for i in range(len(V) // 3)])
            pl.add_mesh(pv.PolyData(V, faces=F), color=COR_PREVIA, pickable=False, lighting=False,
                        name=self.PREVIA_COTA[1])
        tx = vtkTextActor()
        tx.SetInput(g["texto"])
        tp = tx.GetTextProperty()
        tp.SetFontFamilyToArial()
        tp.SetFontSize(max(8, self.j._fonte() - 3) + 3)
        tp.SetColor(*[int(COR_PREVIA[i:i + 2], 16) / 255 for i in (1, 3, 5)])
        tp.SetJustificationToCentered()
        tp.SetVerticalJustificationToCentered()
        tp.SetOrientation(g["ang"])
        tx.GetPositionCoordinate().SetCoordinateSystemToWorld()
        tx.GetPositionCoordinate().SetValue(*p.para_3d(g["pos"]))
        pl.add_actor(tx, reset_camera=False, pickable=False, name=self.PREVIA_COTA[2])
        self.tipo_previa_cota = tipo
        self.pe.rel.lb_sel.setText(f"Cota: {', '.join(self._cota_pend)} — {R.COTAS[tipo]} {g['texto']}: clique onde a "
                                   "cota fica (Esc encerra a Cota inteligente)")
        return tipo

    def cota_na_tela(self, x, y) -> int | None:
        """Índice da cota cujo valor está sob o cursor (como clicar no número da cota no SOLIDWORKS)."""
        if not self._cotas_tela:
            return None
        T = self._tela([q for _, q, _ in self._cotas_tela])
        melhor = None
        for (k, _, txt), (tx, ty) in zip(self._cotas_tela, T):
            dx, dy = abs(x - tx), abs(y - ty)
            if dx <= len(txt) * 4.5 + 8 and dy <= 11:
                d = dx + dy
                if melhor is None or d < melhor[0]:
                    melhor = (d, k)
        return None if melhor is None else melhor[1]

    def _pedir_valor(self, titulo: str, valor: float, sufixo: str = " mm"):
        """Caixa Modificar (SOLIDWORKS). Devolve (valor, ok)."""
        d = DialogoModificar(self.j, titulo, valor, sufixo)
        ok = d.exec() == QDialog.Accepted
        return d.valor(), ok

    def mover(self, x, y):
        """Movimento do mouse: linha/retângulo "elástico" até o cursor, com comprimento e H/V."""
        if self.escolhendo:
            self.passar_plano(self.plano_na_tela(x, y))
            return
        if self.ativo and self.arrasto:
            self.arrastar(x, y)
            return
        if self.ativo and self.ferramenta == "cota" and self._cota_pend and self.plano is not None:
            q = self.plano.raio(*self._raio(x, y))
            self.previa_cota(self.j.vista, None if q is None else self.plano.para_2d(q))
            self.j.vista.render()
            return
        if not self.ativo or self.ferramenta not in ("linha", "retangulo", *C.CLIQUES):
            return
        r = self.ponto(x, y)
        if r is None:
            return
        self.cursor = r
        self._previa(self.j.vista)
        self.j.vista.render()

    def _previa(self, pl):
        nomes = ("esb_prev", "esb_cursor", "esb_rot")
        if self.cursor is None or not self.ativo:
            for n in nomes:
                pl.remove_actor(n)
            return
        p = self.plano
        uv, rel, enc = self.cursor
        c3 = self._snap3d if (self.modo3d and self._snap3d is not None) else p.para_3d(uv)
        pl.add_mesh(pv.PolyData(np.array([c3])), color=COR_SEL if enc in ("origem", "ponta", "meio", "centro", "nó", "interseção", "sobre a linha") else COR_PREVIA,
                    point_size=11, render_points_as_spheres=True, pickable=False, name="esb_cursor")
        rot = f"({uv[0]:.0f}, {uv[1]:.0f})"
        if self.ferramenta in C.CLIQUES and self.ferramenta != "linha_centro":
            linhas = C.previa(p, self.ferramenta, self.pts, uv, self.tang) if self.pts else []
            if linhas:
                segs = [(L[i], L[i + 1]) for L in linhas for i in range(len(L) - 1)]
                pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=COR_PREVIA,
                            line_width=3, pickable=False, name="esb_prev")
            else:
                pl.remove_actor("esb_prev")
            rot = C.rotulo(p, self.ferramenta, self.pts, uv) or rot
        elif self.ini is not None:
            if self.ferramenta == "retangulo":
                try:
                    segs = S.retangulo(p, self.ini, uv)
                except ValueError:
                    segs = [(p.para_3d(self.ini), c3)]
                d = np.abs(uv - self.ini)
                rot = f"{d[0]:.0f} × {d[1]:.0f}"
            elif self.modo3d and self.ini3d is not None:
                segs = [(self.ini3d, c3)]
                dd = c3 - self.ini3d
                L = float(np.linalg.norm(dd))
                rot = f"L = {L:.0f}  Δ = ({dd[0]:.0f}, {dd[1]:.0f}, {dd[2]:.0f})" + (f"  [{rel}]" if rel else "")
            else:
                segs = [(p.para_3d(self.ini), c3)]
                L = float(np.linalg.norm(uv - self.ini))
                ang = float(np.degrees(np.arctan2(*(uv - self.ini)[::-1])))
                rot = f"L = {L:.0f}  {ang:.1f}°" + (f"  [{rel}]" if rel else "")
            pl.add_mesh(pv.line_segments_from_points(np.array(segs).reshape(-1, 3)), color=COR_PREVIA, line_width=3,
                        pickable=False, name="esb_prev")
        else:
            pl.remove_actor("esb_prev")
        if enc in ("origem", "ponta", "meio", "centro", "nó", "interseção", "sobre a linha"):
            rot += f"  ⟵ {enc}"
        pl.add_point_labels(np.array([c3]), [rot], font_size=max(8, self.j._fonte() - 3), text_color="#004d40",
                            shape_color="#e0f2f1", shape_opacity=0.85, show_points=False, always_visible=True,
                            pickable=False, name="esb_rot")


class CantoConfirmacao(QObject):
    """Canto de confirmação do SOLIDWORKS: ✓ e ✗ grandes e esmaecidos desenhados na própria vista (sem caixa nem
    fundo), no canto superior direito; ficam fortes com o mouse em cima. Atores 2D do VTK ancorados no canto, então
    acompanham o tamanho da janela sozinhos."""
    TAM = 34          # px de cada ícone
    MARGEM = 18       # px da borda
    ESPACO = 14       # px entre os ícones
    OPACO = 0.45      # esmaecido (sem o mouse)

    def __init__(self, pai, esb: ControleEsboco):
        super().__init__(pai)
        self.esb = esb
        self.modo = None
        self.sob = None                # "ok" | "x" | None — ícone sob o mouse
        self._atores = {}

    # geometria (pixels, origem no canto superior direito da vista; y para cima como no VTK)
    def _centros(self) -> dict:
        t, mg, es = self.TAM, self.MARGEM, self.ESPACO
        cx_x = -mg - t / 2
        c = {"x": (cx_x, -mg - t / 2)}
        if self.modo in ("esboco", "membro"):
            c["ok"] = (cx_x - t - es, -mg - t / 2)
        return c

    def _tracos(self, nome) -> list:
        t = self.TAM / 2
        cx, cy = self._centros()[nome]
        if nome == "ok":
            P = [(-0.8, 0.05), (-0.3, -0.5), (0.85, 0.7)]
            return [[(cx + a * t, cy + b * t) for a, b in P]]
        return [[(cx - 0.7 * t, cy + 0.7 * t), (cx + 0.7 * t, cy - 0.7 * t)],
                [(cx - 0.7 * t, cy - 0.7 * t), (cx + 0.7 * t, cy + 0.7 * t)]]

    def dicas(self) -> dict:
        if self.modo == "esboco":
            return {"ok": "Sair do esboço (manter)", "x": "Descartar as alterações do esboço"}
        if self.modo == "membro":
            return {"ok": "OK — criar as barras", "x": "Cancelar"}
        return {"x": "Cancelar a escolha do plano"}

    def mostrar(self, modo):
        self.modo, self.sob = modo, None
        v = getattr(self.esb.j, "vista", None)
        if v is not None:
            if modo is None:
                for n in ("canto_ok", "canto_x", "canto_dica"):
                    v.remove_actor(n)
            else:
                self.desenhar(v)
            v.render()

    def isVisible(self) -> bool:           # compatibilidade com quem perguntava se o canto estava na tela
        return self.modo is not None

    def desenhar(self, pl):
        """Acrescenta os ícones à vista (chamado no fim de cada desenho)."""
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkCoordinate, vtkPolyDataMapper2D, vtkTextActor
        if self.modo is None:
            return
        cores = {"ok": (0.26, 0.63, 0.28), "x": (0.90, 0.30, 0.30)}
        for nome in self._centros():
            pts, linhas = [], []
            for tr in self._tracos(nome):
                linhas.append([len(tr)] + list(range(len(pts), len(pts) + len(tr))))
                pts += [(a, b, 0.0) for a, b in tr]
            pd = pv.PolyData(np.array(pts, float), lines=np.hstack(linhas))
            mp = vtkPolyDataMapper2D()
            mp.SetInputData(pd)
            at = vtkActor2D()
            at.SetMapper(mp)
            at.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            at.GetPositionCoordinate().SetValue(1.0, 1.0)              # ancorado no canto superior direito
            pr = at.GetProperty()
            pr.SetColor(*cores[nome])
            pr.SetLineWidth(6 if nome == "ok" else 5)
            pr.SetOpacity(1.0 if self.sob == nome else self.OPACO)
            pl.add_actor(at, name=f"canto_{nome}", reset_camera=False, pickable=False)
            self._atores[nome] = at
        if self.sob is not None:
            tx = vtkTextActor()
            tx.SetInput(self.dicas()[self.sob])
            tp = tx.GetTextProperty()
            tp.SetFontSize(13)
            tp.SetColor(0.15, 0.2, 0.22)
            tp.SetJustificationToRight()
            tp.SetVerticalJustificationToTop()
            ref = vtkCoordinate()                                       # posição relativa ao canto superior direito
            ref.SetCoordinateSystemToNormalizedViewport()
            ref.SetValue(1.0, 1.0)
            c = tx.GetPositionCoordinate()
            c.SetCoordinateSystemToViewport()
            c.SetReferenceCoordinate(ref)
            c.SetValue(-self.MARGEM, -self.MARGEM - self.TAM - 8)
            pl.add_actor(tx, name="canto_dica", reset_camera=False, pickable=False)
        else:
            pl.remove_actor("canto_dica")

    def icone_em(self, x, y, tamanho) -> str | None:
        """Ícone sob o ponto (pixels do VTK, y para cima) numa vista de `tamanho` (w, h)."""
        if self.modo is None:
            return None
        w, h = tamanho
        r = self.TAM / 2 + 6
        for nome, (cx, cy) in self._centros().items():
            if abs(x - (w + cx)) <= r and abs(y - (h + cy)) <= r:
                return nome
        return None

    def _tamanho(self):
        return tuple(self.esb.j.vista.renderer.GetSize())

    def passar(self, x, y) -> bool:
        """Mouse andou: realça o ícone sob ele. True se está sobre um ícone."""
        nome = self.icone_em(x, y, self._tamanho())
        if nome != self.sob:
            self.sob = nome
            v = self.esb.j.vista
            self.desenhar(v)
            v.render()
        return nome is not None

    def clicar(self, x, y) -> bool:
        nome = self.icone_em(x, y, self._tamanho())
        if nome == "ok":
            self._ok()
        elif nome == "x":
            self._x()
        return nome is not None

    def _ok(self):
        if self.modo == "esboco":
            self.esb.sair(True)
        elif self.modo == "membro":
            self.esb.aplicar_membro()

    def _x(self):
        if self.modo == "esboco":
            self.esb.sair(False)
        elif self.modo == "membro":
            self.esb.fechar_membro()
        elif self.modo == "plano":
            self.esb.cancelar_escolha()
