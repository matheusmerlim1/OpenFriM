"""Animações do grupo Controle de malha de Configurar cascas… (casca-4, 29/dez): a malha afinando no furo, no nó
ou ao longo da barra, a razão de transição (elementos crescendo para fora), atualizar e excluir o controle."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase, mm
from interface.dica_cena_util import etiqueta
from interface.dica_quadro import COR

LARANJA, CINZA, AZUL = "#ef6c00", "#78909c", "#1565c0"


def _aneis(q, c: QPointF, r0: float, h0: float, razao: float, cor=CINZA, rmax: float = 60.0):
    """Anéis em volta de c a partir do raio r0: o 1º com largura h0 e cada um `razao` vezes o anterior."""
    r, h = r0, h0
    while r < rmax:
        n = max(6, int(2 * math.pi * r / max(h, 1.0)))
        pts = [c + QPointF(r * math.cos(2 * math.pi * k / n), 0.6 * r * math.sin(2 * math.pi * k / n))
               for k in range(n)]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            q.linha(a, b, cor, 0.7)
        for k in range(0, n, max(1, n // 24)):
            u = QPointF(math.cos(2 * math.pi * k / n), 0.6 * math.sin(2 * math.pi * k / n))
            q.linha(c + u * r, c + u * (r + h), cor, 0.6)
        r, h = r + h, h * razao


def _chapa(q):
    q.poligono([QPointF(20, 22), QPointF(240, 22), QPointF(240, 112), QPointF(20, 112)], "#eceff1", 255,
               borda=CINZA)


def _tam(q, t):
    """Tamanho no controle: o elemento junto do furo fica menor ou maior."""
    s = fase(t)
    h0 = 2 + 8 * s
    c = QPointF(130, 67)
    _chapa(q)
    _aneis(q, c, 14, h0, 1.4)
    q.poligono([c + QPointF(14 * math.cos(a / 8 * math.pi), 8.4 * math.sin(a / 8 * math.pi)) for a in range(16)],
               "#ffffff", 255, borda=LARANJA)
    destacar(q, c + QPointF(14, 0), c + QPointF(14 + h0, 0), mm(h0 / 2), -14)


def _razao(q, t):
    """Razão de transição: cada elemento até r vezes o vizinho — perto de 1 a malha cresce devagar."""
    r = 1.1 + 0.9 * fase(t)
    x, h = 24.0, 3.0
    while x < 236:
        w = min(h, 236 - x)
        q.poligono([QPointF(x, 50), QPointF(x + w, 50), QPointF(x + w, 84), QPointF(x, 84)], "#cfd8dc", 255,
                   borda=CINZA)
        x, h = x + w, h * r
    q.linha(QPointF(24, 40), QPointF(24, 94), LARANJA, 3.0)
    q.destaque = dec(r, 1)
    etiqueta(q, QPointF(130, 116), "razão " + q.destaque, AZUL)


def _nos(q, t):
    """+ Nós selecionados: a malha afina em volta dos nós escolhidos (ligações, apoios)."""
    _chapa(q)
    c = QPointF(130, 67)
    _aneis(q, c, 2, 2 + 2 * fase(t), 1.5)
    q.ponto(c, LARANJA, 5)
    q.destaque = "nó"
    etiqueta(q, QPointF(130, 122), "+ nó", LARANJA)


def _barras(q, t):
    """+ Barras selecionadas: a malha afina ao longo do eixo das barras escolhidas."""
    _chapa(q)
    n = 4 + round(10 * fase(t))
    for i in range(n + 1):
        x = 20 + 220 * i / n
        q.linha(QPointF(x, 22), QPointF(x, 112), CINZA, 0.6)
    for y, w in ((67, 4), (60, 7), (74, 7), (50, 12), (84, 12)):
        q.linha(QPointF(20, y), QPointF(240, y), CINZA, 0.6)
    q.linha(QPointF(20, 67), QPointF(240, 67), COR["viga"], 4.0)
    q.destaque = f"{n} trechos"
    etiqueta(q, QPointF(130, 122), "+ barra", LARANJA)


def _furos(q, t):
    """+ Furos das áreas: a borda do furo das áreas marcadas fica com o elemento pequeno."""
    _chapa(q)
    c = QPointF(130, 67)
    k = degrau(t, 2, 1.5)
    _aneis(q, c, 18, 2.5 if k else 12, 1.4, LARANJA if k else CINZA)
    q.poligono([c + QPointF(18 * math.cos(a / 8 * math.pi), 10.8 * math.sin(a / 8 * math.pi)) for a in range(16)],
               "#ffffff", 255, borda="#37474f")
    q.destaque = "furo refinado" if k else "furo"
    etiqueta(q, QPointF(130, 122), q.destaque, LARANJA if k else CINZA)


def _linha_lista(q, txt, y, cor="#ffffff"):
    q.poligono([QPointF(30, y), QPointF(230, y), QPointF(230, y + 18), QPointF(30, y + 18)], cor, 255, borda=CINZA)
    q.texto(QPointF(130, y + 9), txt, "#263238", fundo=False)


def _atualizar(q, t):
    """Atualizar controle: o controle marcado na lista fica com o tamanho e a razão dos campos."""
    novo = degrau(t, 2, 1.5) == 1
    _linha_lista(q, "Furos · 1 · 10 mm · 1,5", 30)
    _linha_lista(q, "Nós · 3 · " + ("2 mm · 1,3" if novo else "8 mm · 1,5"), 54, "#fff3e0")
    q.destaque = "2 mm" if novo else "8 mm"
    etiqueta(q, QPointF(130, 110), "atualizado" if novo else "marcado", AZUL)


def _excluir(q, t):
    """Excluir controle: o controle marcado sai da lista e a malha volta ao tamanho geral ali."""
    fora = degrau(t, 2, 1.5) == 1
    _linha_lista(q, "Furos · 1 · 10 mm · 1,5", 30)
    if not fora:
        _linha_lista(q, "Nós · 3 · 8 mm · 1,5", 54, "#ffcdd2")
    q.destaque = "excluído" if fora else "marcado"
    etiqueta(q, QPointF(130, 110), q.destaque, "#e53935")


TIPOS = {"ctrl_tam": campo(_tam), "ctrl_razao": campo(_razao), "ctrl_nos": campo(_nos),
         "ctrl_barras": campo(_barras), "ctrl_furos": campo(_furos), "ctrl_atualizar": campo(_atualizar),
         "ctrl_excluir": campo(_excluir)}
