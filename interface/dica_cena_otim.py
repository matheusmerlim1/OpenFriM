"""Cenas do balão animado da Análise otimizada e do Salvar resultados como (22/dez):

- Análise otimizada: a treliça muda de altura (3 versões, uma após a outra), cada versão vira um ponto no gráfico
  massa × razão e a mais leve abaixo do fator ganha o círculo de "ótima";
- Salvar resultados como: a página do relatório sai em Word, SMath e Excel, um depois do outro."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_quadro import EXISTE

# (altura relativa, massa 0–1, razão 0–1, atende)
_VERSOES = ((0.55, 0.30, 0.92, False), (0.75, 0.45, 0.66, True), (1.0, 0.70, 0.48, True))
OTIMIZADA = Cena((("espera", 0.2), ("mostra", "v0", 0.7), ("mostra", "v1", 0.7), ("mostra", "v2", 0.7),
                  ("mostra", "otima", 0.6)), cursor=False)


def _trelica(q, h, cor, alfa=255):
    x0, x1, yb = 14, 118, 100
    yt = yb - 60 * h
    q.linha(QPointF(x0, yb), QPointF(x1, yb), cor, 2.0, alfa=alfa)
    q.linha(QPointF(x0, yt), QPointF(x1, yt), cor, 2.0, alfa=alfa)
    n = 5
    for k in range(n):
        xa, xb = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        q.linha(QPointF(xa, yb), QPointF(xb, yt), cor, 1.2, alfa=alfa)
        q.linha(QPointF(xb, yt), QPointF(xb, yb), cor, 1.0, alfa=alfa)


def otimizada(q):
    """Quadro da Análise otimizada."""
    e = q.e
    atual = max((k for k in range(3) if e.tem(f"v{k}")), default=-1)
    for k in range(atual):
        _trelica(q, _VERSOES[k][0], EXISTE, alfa=90)
    if atual >= 0:
        _trelica(q, _VERSOES[atual][0] * (0.6 + 0.4 * e.s(f"v{atual}")) if atual == 0 else _VERSOES[atual][0],
                 "#1565c0")
    gx0, gx1, gy0, gy1 = 140, 250, 108, 18                         # gráfico massa × razão
    q.linha(QPointF(gx0, gy0), QPointF(gx1, gy0), "#607d8b", 1.2)
    q.linha(QPointF(gx0, gy0), QPointF(gx0, gy1), "#607d8b", 1.2)
    yf = gy0 - (gy0 - gy1) * 0.8
    q.linha(QPointF(gx0, yf), QPointF(gx1, yf), "#ef6c00", 1.2, tracejado=True)
    q.texto(QPointF(gx1 - 2, yf - 7), "0,80", "#ef6c00", alinh="d", fundo=False)
    q.texto(QPointF((gx0 + gx1) / 2, gy0 + 10), "massa", "#455a64", fundo=False)
    for k, (_, m, r, ok) in enumerate(_VERSOES):
        s = e.s(f"v{k}")
        if s > 0:
            p = QPointF(gx0 + (gx1 - gx0) * m, gy0 - (gy0 - gy1) * r)
            q.ponto(p, "#2e7d32" if ok else "#c62828", 3.5, s)
    if e.tem("otima"):
        _, m, r, _ = _VERSOES[1]
        p = QPointF(gx0 + (gx1 - gx0) * m, gy0 - (gy0 - gy1) * r)
        q.ponto(p, "#1565c0", 7 * e.s("otima"), 1.0)
        q.texto(QPointF(70, 122), "ótima: a mais leve ≤ 0,80", "#0d47a1", negrito=True)


SALVAR = Cena((("espera", 0.2), ("mostra", "word", 0.5), ("mostra", "smath", 0.5), ("mostra", "excel", 0.5)),
              cursor=False)


def salvar_como(q):
    """Quadro do Salvar resultados como."""
    e = q.e
    q.poligono([QPointF(20, 20), QPointF(80, 20), QPointF(80, 110), QPointF(20, 110)], "#eceff1", 255, "#90a4ae")
    for k in range(6):
        q.linha(QPointF(28, 34 + 12 * k), QPointF(72 - 10 * (k % 2), 34 + 12 * k), "#b0bec5", 1.2)
    for k, (ch, nome, cor) in enumerate((("word", "Word", "#1565c0"), ("smath", "SMath", "#ef6c00"),
                                         ("excel", "Excel", "#2e7d32"))):
        s = e.s(ch)
        if s > 0:
            y = 30 + 34 * k
            q.seta(QPointF(88, 65), QPointF(88 + 60 * s, y + 10), cor, 1.6)
            if s >= 1:
                q.poligono([QPointF(150, y), QPointF(230, y), QPointF(230, y + 22), QPointF(150, y + 22)], cor, 60, cor)
                q.texto(QPointF(190, y + 11), nome, cor, negrito=True, fundo=False)
