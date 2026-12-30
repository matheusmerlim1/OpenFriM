"""Ícones próprios (3ª parte, 29/dez: "verifica todo programa se existe ícones iguais… muda e deixa personalizado"):
fora da faixa de comandos — árvore do modelo (Origem, pastas Resultados e Concreto) e o botão Aplicar e continuar do
painel de cargas. Antes: Origem = "Normal a", Resultados = "Tensões", Concreto = "Pilar de concreto" e Aplicar e
continuar = "Recarregar". O teste testes/test_icones_unicos_programa acha os demais."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient

from interface.icones_detalhe_base import BRANCO, VERDE, linha, mais, pol, ponta, ret

PASTA = QColor("#ffca28")
PASTA_BORDA = QColor("#b28900")
CINZA_CONCRETO = QColor("#cfd8dc")


def _origem(k):
    """Origem do modelo (como a do SOLIDWORKS): setas X (vermelha) e Y (verde) saindo do círculo laranja, Z azul
    curta para trás."""
    vm, vd = QColor("#d32f2f"), QColor("#388e3c")
    linha(k, 12, 20, 24, 20, vm, 2.2)
    ponta(k, 12, 20, 29, 20, vm, 6.0)
    linha(k, 12, 20, 12, 8, vd, 2.2)
    ponta(k, 12, 20, 12, 3, vd, 6.0)
    linha(k, 12, 20, 7, 25, k.azul, 2.2)
    ponta(k, 12, 20, 3.5, 28.5, k.azul, 5.0)
    k.pen(k.laranja, 2.0)
    k.p.setBrush(BRANCO)
    k.p.drawEllipse(QPointF(12, 20), 4.2, 4.2)
    k.p.setBrush(k.laranja)
    k.p.drawEllipse(QPointF(12, 20), 1.6, 1.6)
    k.p.setBrush(Qt.NoBrush)


def _pasta(k, x=2, y=6, w=28, h=22):
    """Pasta amarela (aba em cima à esquerda) — fundo das pastas da árvore."""
    k.pen(PASTA_BORDA, 1.2)
    k.p.setBrush(PASTA.darker(108))
    k.p.drawRoundedRect(QRectF(x, y, w * 0.45, 5), 1.5, 1.5)
    k.p.setBrush(PASTA)
    k.p.drawRoundedRect(QRectF(x, y + 3, w, h - 3), 2, 2)
    k.p.setBrush(Qt.NoBrush)


def _pasta_resultados(k):
    """Pasta Resultados: pasta com a barra de cores (azul → vermelho) e a deformada por cima."""
    _pasta(k)
    g = QLinearGradient(6, 0, 26, 0)
    for t, c in ((0.0, "#1e40ff"), (0.35, "#00c8c8"), (0.6, "#30d030"), (0.8, "#ffd000"), (1.0, "#ff2020")):
        g.setColorAt(t, QColor(c))
    k.pen(QColor("#37474f"), 1.0)
    k.p.setBrush(g)
    k.p.drawRect(QRectF(6, 20, 20, 5))
    k.p.setBrush(Qt.NoBrush)
    k.pen(k.azul, 2.0)
    k.p.drawPolyline(pol((6, 13), (11, 16), (16, 17), (21, 16), (26, 13)))


def _pasta_concreto(k):
    """Pasta Concreto: pasta com a seção de concreto (cinza, estribo tracejado azul e 4 barras laranja)."""
    _pasta(k)
    ret(k, 9, 12, 14, 14, k.cinza, CINZA_CONCRETO, 1.2)
    ret(k, 11.5, 14.5, 9, 9, k.azul, None, 1.0, Qt.DashLine)
    for x, y in ((13, 16), (19, 16), (13, 22), (19, 22)):
        k.p.setBrush(k.laranja)
        k.p.setPen(Qt.NoPen)
        k.p.drawEllipse(QPointF(x, y), 1.5, 1.5)
    k.p.setBrush(Qt.NoBrush)


def _aplicar_continuar(k):
    """Aplicar e continuar (painel de cargas): visto verde que grava e a seta para a próxima carga (+)."""
    k.pen(VERDE, 3.6)
    k.p.drawPolyline(pol((2, 14), (8, 20), (16, 8)))
    linha(k, 6, 27, 18, 27, k.laranja, 2.6)
    ponta(k, 6, 27, 23, 27, k.laranja, 6.5)
    mais(k, 24.5, 9.5, 7.0)


DESENHOS = {"origem": _origem, "pasta_resultados": _pasta_resultados, "pasta_concreto": _pasta_concreto,
            "aplicar_continuar": _aplicar_continuar}
