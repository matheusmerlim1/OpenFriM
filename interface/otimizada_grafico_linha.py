"""Gráfico em linha da Análise otimizada (opções da lista "Gráfico:", 29/dez): as variantes no eixo x na ordem da
faixa, com o nome do perfil (ou o valor da cota) escrito no eixo, e uma linha por grandeza (nucleo/otimizacao/
grafico.serie). A linha cresce da esquerda para a direita com a animação do GraficoOtim; tracejado laranja = fator
(nas razões); a ótima ganha a faixa verde e o círculo azul; pontos verdes atendem, vermelhos não (numa linha só;
com várias normas, cada linha tem a sua cor e a legenda no canto)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen

from nucleo.otimizacao import grafico as G
from nucleo.otimizacao import relatorio as RL

VERDE, VERMELHO, AZUL, LARANJA = "#2e7d32", "#c62828", "#1565c0", "#ef6c00"
CORES = ("#1565c0", "#6a1b9a", "#00838f", "#ad1457", "#558b2f", "#4e342e", "#283593", "#f9a825")


def _casas(v1: float) -> int:
    return 0 if v1 >= 100 else 1 if v1 >= 10 else 2


def _curto(fm, txt: str, largura: float) -> str:
    return fm.elidedText(txt, Qt.ElideMiddle, int(largura))


def desenhar_linhas(g, p: QPainter):
    """Desenha no widget `g` (GraficoOtim) o modo em linha atual."""
    pal = g.palette()
    txt = pal.text().color()
    fm = p.fontMetrics()
    if not g.todos:
        caixa = QRectF(60, 12, g.width() - 74, g.height() - 48)
        p.setPen(QPen(pal.mid().color(), 1))
        p.drawRect(caixa)
        p.setPen(txt)
        p.drawText(caixa, Qt.AlignCenter, "Rode as variantes para ver o gráfico")
        return
    un, f_un = g.unidade()
    s = G.serie(g.todos, g.modo, g.normas, g.faixas, f_un)
    n = len(s["x"])
    larg_rot = max(fm.horizontalAdvance(x) for x in s["x"]) if s["x"] else 0
    passo_x = (g.width() - 80) / max(1, n)
    vertical = larg_rot + 6 > passo_x
    baixo = min(120, larg_rot + 12) if vertical else 22
    caixa = QRectF(60, 12, g.width() - 74, g.height() - 30 - baixo)
    p.setPen(QPen(pal.mid().color(), 1))
    p.drawRect(caixa)
    vals = [y for _, ys in s["linhas"] for y in ys if y is not None]
    y1 = max(vals + ([g.fator] if s["fator"] else []) + [1e-9]) * 1.1

    def X(j):
        return caixa.left() + (j + 0.5) / n * caixa.width()

    def Y(v):
        return caixa.bottom() - v / y1 * caixa.height()
    # eixo y: título com a unidade e as marcas 0, fator, máximo
    p.setPen(txt)
    p.save()
    p.translate(14, caixa.center().y())
    p.rotate(-90)
    tit = s["eixo_y"] + (f" ({un})" if un else "")
    p.drawText(QRectF(-caixa.height() / 2, -8, caixa.height(), 16), Qt.AlignCenter, _curto(fm, tit, caixa.height()))
    p.restore()
    cs = _casas(y1)
    marcas, usados = [0.0, y1 / 1.1, y1 / 2.2] + ([g.fator] if s["fator"] else []), []
    for v in sorted(marcas, key=lambda x: x != g.fator):          # o fator primeiro; marca colada nele sai
        if any(abs(Y(v) - u) < 14 for u in usados):
            continue
        usados.append(Y(v))
        p.drawText(QRectF(2, Y(v) - 7, 54, 14), Qt.AlignRight | Qt.AlignVCenter, RL.br(v, 2 if s["fator"] else cs))
    if s["fator"]:
        p.setPen(QPen(QColor(LARANJA), 1.4, Qt.DashLine))
        p.drawLine(QPointF(caixa.left(), Y(g.fator)), QPointF(caixa.right(), Y(g.fator)))
    # ótima: faixa verde na coluna dela
    j_ot = s["idx"].index(g.k_otimo) if g.k_otimo is not None and g.k_otimo in s["idx"] else None
    if j_ot is not None and g.t >= 0.999:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(46, 125, 50, 40))
        p.drawRect(QRectF(X(j_ot) - caixa.width() / n / 2, caixa.top(), caixa.width() / n, caixa.height()))
    # rótulos do eixo x (nome do perfil / valor da cota)
    p.setPen(txt)
    for j, rot in enumerate(s["x"]):
        if vertical:
            p.save()
            p.translate(X(j), caixa.bottom() + 4)
            p.rotate(-90)
            p.drawText(QRectF(-baixo + 4, -7, baixo - 4, 14), Qt.AlignRight | Qt.AlignVCenter,
                       _curto(fm, rot, baixo - 4))
            p.restore()
        else:
            p.drawText(QRectF(X(j) - passo_x / 2, caixa.bottom() + 2, passo_x, 16), Qt.AlignCenter,
                       _curto(fm, rot, passo_x))
    # linhas (crescem com a animação) e pontos
    uma = len(s["linhas"]) == 1
    lim = g.t * n
    for k, (nome, ys) in enumerate(s["linhas"]):
        cor = QColor(CORES[k % len(CORES)])
        p.setPen(QPen(cor, 1.8))
        ant = None
        for j, y in enumerate(ys):
            if j > lim:
                break
            if y is None:
                ant = None
                continue
            q = QPointF(X(j), Y(y))
            if ant is not None:
                p.drawLine(ant, q)
            ant = q
        for j, y in enumerate(ys):
            esc = max(0.0, min(1.0, lim - j))
            if y is None or esc <= 0:
                continue
            q = QPointF(X(j), Y(y))
            i = s["idx"][j]
            r = g.todos[i]
            p.setPen(QPen(QColor("#263238"), 0.8))
            p.setBrush(QColor(VERDE if r.get("atende") else VERMELHO) if uma else cor)
            raio = (6 if i == 0 else 4.5) * esc
            if i == 0:
                p.drawRect(QRectF(q.x() - raio, q.y() - raio, 2 * raio, 2 * raio))
            else:
                p.drawEllipse(q, raio, raio)
            g._pontos.append((q, i))
            if i == g.k_otimo and g.t >= 0.999:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(AZUL), 2.2))
                p.drawEllipse(q, 11, 11)
    if not uma:
        _legenda(p, caixa, [nome for nome, _ in s["linhas"]], txt)
    g._anel(p)


def _legenda(p, caixa, nomes, txt):
    fm = p.fontMetrics()
    w = max(fm.horizontalAdvance(x) for x in nomes) + 30
    h = 16 * len(nomes) + 6
    r = QRectF(caixa.right() - w - 6, caixa.top() + 6, w, h)
    fundo = QColor(txt)
    fundo.setAlpha(18)
    p.setPen(Qt.NoPen)
    p.setBrush(fundo)
    p.drawRect(r)
    for k, nome in enumerate(nomes):
        y = r.top() + 11 + 16 * k
        p.setPen(QPen(QColor(CORES[k % len(CORES)]), 2.2))
        p.drawLine(QPointF(r.left() + 6, y), QPointF(r.left() + 20, y))
        p.setPen(txt)
        p.drawText(QPointF(r.left() + 24, y + 4), nome)
