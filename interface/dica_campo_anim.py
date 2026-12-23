"""Mini animações das dicas dos campos de configuração (interface.dica_campos): parando o mouse em "Comprimento do
painel", a treliça do balão mostra o painel crescendo com a cota em destaque; em "Planta a cada N painéis", o X em
planta pulando de N em N; e assim por tipo (interface.dicas_campos_textos lista o tipo de cada campo). Mesmo balão da
barra de cima (interface.dica_animada.BalaoDemo, chave "campo:<tipo>"). Sem palavras no desenho (só números), para
servir em qualquer idioma."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPolygonF

from interface.dica_desenho import _pen, _pt, cursor

AZUL, COTA, ESBOCO, CINZA, FUNDO = "#1565c0", "#c51162", "#e53935", "#90a4ae", "#fbfcfe"
CICLO = 3.0                                                  # s de ida e volta


def fase(t: float) -> float:
    """0 → 1 → 0 suave a cada CICLO segundos."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * (t % CICLO) / CICLO)


def degrau(t: float, n: int, passo: float = 1.1) -> int:
    """0, 1, … n-1 trocando a cada `passo` segundos."""
    return int(t / passo) % n


def _p(x, y) -> QPointF:
    return QPointF(x, y)


def _cota(p, a: QPointF, b: QPointF, txt: str, lado: float = -10.0):
    """Cota em destaque entre a e b (afastada `lado` px na perpendicular), com setas e o número."""
    dx, dy = b.x() - a.x(), b.y() - a.y()
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    nx, ny = -uy * lado, ux * lado
    qa, qb = _p(a.x() + nx, a.y() + ny), _p(b.x() + nx, b.y() + ny)
    _pen(p, COTA, 1.0)
    p.drawLine(a, qa)
    p.drawLine(b, qb)
    _pen(p, COTA, 1.8)
    p.drawLine(qa, qb)
    s = min(6.0, L / 3)
    for q, sg in ((qa, 1), (qb, -1)):
        p.drawLine(q, _p(q.x() + sg * (ux * s) - uy * s * 0.5, q.y() + sg * (uy * s) + ux * s * 0.5))
        p.drawLine(q, _p(q.x() + sg * (ux * s) + uy * s * 0.5, q.y() + sg * (uy * s) - ux * s * 0.5))
    m = _p((qa.x() + qb.x()) / 2 + nx * 0.9, (qa.y() + qb.y()) / 2 + ny * 0.9)
    w = max(48.0, p.fontMetrics().horizontalAdvance(txt) + 8.0)         # caixa do tamanho do número (nunca corta)
    r = QRectF(m.x() - w / 2, m.y() - 8, w, 16)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(COTA))
    p.drawRoundedRect(r, 3, 3)
    p.setBrush(Qt.NoBrush)
    p.setPen(QColor("#ffffff"))
    p.drawText(r, Qt.AlignCenter, txt)


def _trelica(p, x0, x1, yb, h, paineis, padrao="x", mont_pontas=True, pontas=False, cor=AZUL):
    """Treliça plana de lado: banzos, montantes e diagonais. Devolve as estações (x)."""
    yt = yb - h
    xs = [x0 + (x1 - x0) * k / paineis for k in range(paineis + 1)]
    _pen(p, cor, 2.2)
    p.drawLine(_p(x0, yb), _p(x1, yb))
    p.drawLine(_p(x0, yt), _p(x1, yt))
    _pen(p, cor, 1.4)
    for k, x in enumerate(xs):
        if (0 < k < paineis and padrao != "warren") or ((k in (0, paineis)) and mont_pontas):
            p.drawLine(_p(x, yb), _p(x, yt))
    for k in range(paineis):
        a, b = xs[k], xs[k + 1]
        if padrao == "x":
            p.drawLine(_p(a, yb), _p(b, yt))
            p.drawLine(_p(a, yt), _p(b, yb))
        elif padrao == "pratt" and k < paineis / 2 or padrao == "warren" and k % 2 == 0:
            p.drawLine(_p(a, yt), _p(b, yb))
        else:
            p.drawLine(_p(a, yb), _p(b, yt))
    if pontas:
        _pen(p, cor, 2.2)
        for x, d in ((x0, -22), (x1, 22)):
            p.drawLine(_p(x, yb), _p(x + d, yb - h / 2))
            p.drawLine(_p(x, yt), _p(x + d, yb - h / 2))
            _pt(p, _p(x + d, yb - h / 2), ESBOCO, 3.0)
    return xs


def _secao(p, c: QPointF, n: int, b: float, h: float, giro: float = 0.0, cor=AZUL):
    """Seção da treliça vista de frente: n banzos (bolinhas) ligados."""
    if n == 2:
        pts = [(0.0, h / 2), (0.0, -h / 2)]
    elif n == 3:
        pts = [(-b / 2, h / 3), (b / 2, h / 3), (0.0, -2 * h / 3)]
    else:
        ang = [math.pi / 2 + 2 * math.pi * k / n for k in range(n)]
        pts = [(b / 2 * math.cos(a), h / 2 * math.sin(a)) for a in ang]
        if n == 4:
            pts = [(-b / 2, h / 2), (b / 2, h / 2), (b / 2, -h / 2), (-b / 2, -h / 2)]
    g = math.radians(giro)
    Q = [_p(c.x() + x * math.cos(g) - y * math.sin(g), c.y() + x * math.sin(g) + y * math.cos(g)) for x, y in pts]
    _pen(p, cor, 1.6)
    for i in range(len(Q)):
        if len(Q) > 2 or i == 0:
            p.drawLine(Q[i], Q[(i + 1) % len(Q)])
    for q in Q:
        _pt(p, q, cor, 4.0)
    return Q


def _num(v: float) -> str:
    return f"{v:.0f}"


# ---- cada tipo -------------------------------------------------------------------------------------------------------
def _comprimento(p, W, H, t):
    s = fase(t)
    w = 34 + 26 * s
    n = max(1, int((W - 40) / w))
    xs = _trelica(p, 20, 20 + n * w, H - 30, 46, n)
    _cota(p, _p(xs[0], H - 76), _p(xs[1], H - 76), _num(600 + 500 * s), -12)


def _altura(p, W, H, t):
    s = fase(t)
    h = 28 + 50 * s
    _trelica(p, 100, W - 16, H - 18, h, 4)
    _cota(p, _p(100, H - 18), _p(100, H - 18 - h), _num(400 + 800 * s), -34)


def _largura(p, W, H, t):
    s = fase(t)
    b = 40 + 90 * s
    Q = _secao(p, _p(W / 2, H / 2 - 4), 3, b, 70)
    _cota(p, Q[0], Q[1], _num(300 + 700 * s), -14)


def _planta(p, W, H, t):
    n = 1 + degrau(t, 3, 1.3)
    x0, x1, y0, y1, m = 16, W - 16, 40, 100, 6
    xs = [x0 + (x1 - x0) * k / m for k in range(m + 1)]
    _pen(p, CINZA, 1.2)
    for x in xs:
        p.drawLine(_p(x, y0), _p(x, y1))
    _pen(p, AZUL, 2.2)
    p.drawLine(_p(x0, y0), _p(x1, y0))
    p.drawLine(_p(x0, y1), _p(x1, y1))
    _pen(p, COTA, 2.0)
    for k in sorted({*range(0, m + 1, n), m}):
        x = xs[k]
        p.drawLine(_p(x - 7, y0 + 4), _p(x + 7, y1 - 4))
        p.drawLine(_p(x + 7, y0 + 4), _p(x - 7, y1 - 4))
    _cota(p, _p(xs[0], y0), _p(xs[n], y0), f"N = {n}", -12)


def _pontas(p, W, H, t):
    fechada = degrau(t, 2, 1.5) == 0
    _pen(p, ESBOCO, 1.2, Qt.DashLine)
    p.drawLine(_p(14, H / 2 + 5), _p(W - 14, H / 2 + 5))
    _trelica(p, 40, W - 40, H / 2 + 30, 50, 5, pontas=fechada)


def _montantes(p, W, H, t):
    com = degrau(t, 2, 1.5) == 0
    xs = _trelica(p, 30, W - 30, H - 25, 60, 5, mont_pontas=com)
    if com:
        _pen(p, COTA, 3.0)
        for x in (xs[0], xs[-1]):
            p.drawLine(_p(x, H - 25), _p(x, H - 85))


def _linha(p, W, H, t):
    k = degrau(t, 3, 1.3)
    y = H / 2                                                # a linha do esboço fica; a treliça anda
    _trelica(p, 30, W - 30, y + (25, 0, 50)[k], 50, 5)
    _pen(p, ESBOCO, 2.0, Qt.DashLine)
    p.drawLine(_p(14, y), _p(W - 14, y))


def _diagonais(p, W, H, t):
    _trelica(p, 24, W - 24, H - 30, 60, 6, padrao=("x", "warren", "pratt")[degrau(t, 3, 1.3)])


def _giro(p, W, H, t):
    a = 180 * fase(t)
    _pen(p, ESBOCO, 1.0, Qt.DashLine)
    p.drawEllipse(_p(W / 2, H / 2), 4, 4)
    _secao(p, _p(W / 2, H / 2), 3, 90, 70, a)
    _cota(p, _p(W / 2 + 70, H / 2 + 40), _p(W / 2 + 70, H / 2 - 40), f"{a:.0f}°", 14)


def _recuo(p, W, H, t):
    s = fase(t)
    r = 40 * s
    _pen(p, ESBOCO, 1.6, Qt.DashLine)
    p.drawLine(_p(20, H - 55), _p(W - 20, H - 55))
    _pt(p, _p(20, H - 55), ESBOCO, 3.0)
    _trelica(p, 20 + r, W - 20, H - 30, 50, 4)
    if r > 3:
        _cota(p, _p(20, H - 30), _p(20 + r, H - 30), _num(500 * s), 12)


def _perfil(p, W, H, t):
    k = degrau(t, 4, 1.0)
    c = _p(W / 2, H / 2 - 8)
    _pen(p, AZUL, 3.0)
    if k == 0:
        p.drawEllipse(c, 30, 30)
        p.drawEllipse(c, 24, 24)
    else:
        pts = {1: [(-25, -35), (25, -35), (0, -35), (0, 35), (-25, 35), (25, 35)],
               2: [(20, -35), (-20, -35), (-20, -35), (-20, 35), (-20, 35), (20, 35)],
               3: [(-25, -35), (-25, 35), (-25, 35), (25, 35), (-25, 35), (-25, 35)]}[k]
        for i in range(0, 6, 2):
            p.drawLine(_p(c.x() + pts[i][0], c.y() + pts[i][1]), _p(c.x() + pts[i + 1][0], c.y() + pts[i + 1][1]))
    _cota(p, _p(c.x() - 30, c.y() + 46), _p(c.x() + 30, c.y() + 46), ("48,3", "W150", "U75", "L50")[k], 6)


def _insercao(p, W, H, t):
    c = _p(W / 2, H / 2)
    _pen(p, AZUL, 3.0)
    p.drawLine(_p(c.x() - 20, c.y() - 35), _p(c.x() - 20, c.y() + 35))
    p.drawLine(_p(c.x() - 20, c.y() + 35), _p(c.x() + 30, c.y() + 35))
    no = c if degrau(t, 2, 1.5) == 0 else _p(c.x() - 20, c.y() + 35)
    _pt(p, no, COTA, 5.5)


def _excentricidade(p, W, H, t):
    s = fase(t)
    e = 26 * s
    x, y = 70, H / 2 + 20                                      # banzo em pé; o nó e a diagonal afastada e mm
    _pen(p, AZUL, 2.4)
    p.drawLine(_p(x, 10), _p(x, H - 10))
    _pt(p, _p(x, y), ESBOCO, 4)
    _pen(p, AZUL, 1.8)
    p.drawLine(_p(x + e, y), _p(W - 30, 20))
    if e > 2:
        _cota(p, _p(x, y), _p(x + e, y), _num(60 * s), 16)


def _tubos(p, W, H, t):
    n = 2 + degrau(t, 4, 1.0)
    _secao(p, _p(W / 2, H / 2 + 4), n, 90, 80)
    p.setPen(QColor(COTA))
    p.drawText(QRectF(8, 6, 40, 16), Qt.AlignLeft, str(n))


def _ligacoes(p, W, H, t):
    rot = degrau(t, 2, 1.5) == 0
    c = _p(W / 2, H / 2 + 10)
    _pen(p, AZUL, 2.4)
    p.drawLine(_p(20, c.y()), _p(W - 20, c.y()))
    p.drawLine(c, _p(c.x() - 50, 20))
    p.drawLine(c, _p(c.x() + 50, 20))
    if rot:
        p.setBrush(QColor(FUNDO))
        _pen(p, COTA, 2.2)
        p.drawEllipse(c, 7, 7)
    else:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(COTA))
        p.drawPolygon(QPolygonF([_p(c.x() - 9, c.y() - 1), _p(c.x() + 9, c.y() - 1), c + _p(0, -14)]))
    p.setBrush(Qt.NoBrush)


def _nivel(p, W, H, t):
    s = fase(t)
    n = 2 + int(round(2 * s))
    x0, x1, y0, y1 = W / 2 - 40, W / 2 + 40, H - 12, 14
    ys = [y0 + (y1 - y0) * k / n for k in range(n + 1)]
    _pen(p, AZUL, 2.2)
    p.drawLine(_p(x0, y0), _p(x0, y1))
    p.drawLine(_p(x1, y0), _p(x1, y1))
    _pen(p, AZUL, 1.4)
    for y in ys:
        p.drawLine(_p(x0, y), _p(x1, y))
    _cota(p, _p(x1, ys[0]), _p(x1, ys[1]), _num(4000 / n), 30)


def _vao(p, W, H, t):
    s = fase(t)
    v = 40 + 30 * s
    n = max(1, int((W - 40) / v))
    xs = [20 + k * v for k in range(n + 1)]
    _pen(p, AZUL, 2.2)
    for x in xs:
        p.drawLine(_p(x, H - 14), _p(x, 30))
    _pen(p, AZUL, 1.4)
    for y in (H - 40, 60):
        p.drawLine(_p(xs[0], y), _p(xs[-1], y))
    _cota(p, _p(xs[0], 30), _p(xs[1], 30), _num(1500 + 1500 * s), -10)


def _fixacao(p, W, H, t):
    k = degrau(t, 2, 1.5)
    b = _p(W / 2, H - 34)
    _pen(p, AZUL, 3.0)
    p.drawLine(b, _p(W / 2, 14))
    _pen(p, COTA, 2.0)
    if k == 0:
        p.drawPolygon(QPolygonF([b, _p(b.x() - 14, b.y() + 18), _p(b.x() + 14, b.y() + 18)]))
    else:
        p.drawLine(_p(b.x() - 20, b.y()), _p(b.x() + 20, b.y()))
        for i in range(5):
            x = b.x() - 18 + 9 * i
            p.drawLine(_p(x, b.y()), _p(x - 7, b.y() + 9))


def _opcao(p, W, H, t):
    T = t % 3.6
    caixa = QRectF(40, 18, W - 80, 20)
    _pen(p, CINZA, 1.2)
    p.drawRect(caixa)
    escolhido = 1 if T > 2.4 else 0
    _pen(p, AZUL, 3.0)
    p.drawLine(_p(caixa.left() + 8, caixa.center().y()), _p(caixa.left() + 50 + 30 * escolhido, caixa.center().y()))
    cur = _p(caixa.right() - 10, caixa.center().y())
    if 0.9 < T < 2.4:
        for i in range(3):
            r = QRectF(caixa.left(), caixa.bottom() + 20 * i, caixa.width(), 20)
            p.fillRect(r, QColor("#e3f2fd" if i == 1 and T > 1.6 else "#ffffff"))
            _pen(p, CINZA, 1.0)
            p.drawRect(r)
            _pen(p, AZUL, 3.0)
            p.drawLine(_p(r.left() + 8, r.center().y()), _p(r.left() + 50 + 30 * i, r.center().y()))
        if T > 1.6:
            cur = _p(caixa.center().x(), caixa.bottom() + 30)
    cursor(p, cur, 0.8 < T < 1.0 or 2.2 < T < 2.4)


def _numero(p, W, H, t):
    T = t % 3.6
    caixa = QRectF(50, H / 2 - 12, W - 100, 24)
    p.fillRect(caixa, QColor("#ffffff"))
    _pen(p, COTA if T > 0.6 else CINZA, 1.4)
    p.drawRect(caixa)
    txt = "1250"[:max(0, min(4, int((T - 0.8) / 0.35) + 1))] if T > 0.8 else ""
    p.setPen(QColor("#263238"))
    p.drawText(caixa.adjusted(6, 0, -6, 0), Qt.AlignVCenter | Qt.AlignRight, txt + ("|" if int(T * 3) % 2 else ""))
    cursor(p, _p(caixa.left() + 20, caixa.bottom() - 4), 0.4 < T < 0.6)


def _faixa(p, W, H, t):
    """Barra de faixa (Análise otimizada): as alças abrem e fecham; uma marca por valor que vai rodar."""
    f = fase(t)
    cy, x0, x1 = H / 2, 30.0, W - 30.0
    menos, mais = 1 + round(3 * f), 1 + round(4 * f)
    xk = lambda k: x0 + (x1 - x0) * (k + 6) / 12                      # noqa: E731
    _pen(p, CINZA, 6.0)
    p.drawLine(_p(x0, cy), _p(x1, cy))
    _pen(p, AZUL, 8.0)
    p.drawLine(_p(xk(-menos), cy), _p(xk(mais), cy))
    for k in range(-menos, mais + 1):
        _pen(p, COTA if k == 0 else "#37474f", 2.0 if k == 0 else 1.2)
        p.drawLine(_p(xk(k), cy + 10), _p(xk(k), cy + (22 if k == 0 else 16)))
    for k in (-menos, mais):
        p.setBrush(QColor("#ffffff"))
        _pen(p, AZUL, 1.6)
        p.drawEllipse(_p(xk(k), cy), 8, 8)
    p.setBrush(Qt.NoBrush)
    cursor(p, _p(xk(mais), cy + 4), True)


TIPOS = {"comprimento": _comprimento, "altura": _altura, "largura": _largura, "planta": _planta, "pontas": _pontas,
         "montantes": _montantes, "linha": _linha, "diagonais": _diagonais, "giro": _giro, "recuo": _recuo,
         "perfil": _perfil, "insercao": _insercao, "excentricidade": _excentricidade, "tubos": _tubos,
         "ligacoes": _ligacoes, "nivel": _nivel, "vao": _vao, "fixacao": _fixacao, "opcao": _opcao,
         "numero": _numero, "faixa": _faixa}


def _especificos() -> dict:
    """Tipos específicos de cada ferramenta (23/dez): concreto, laje, sapata, cargas pré-estabelecidas…"""
    from interface import (dica_campo_andaime, dica_campo_concreto, dica_campo_laje, dica_campo_perfil,
                           dica_cena_cargas_pre, dica_cena_sapata)
    d = {}
    for m in (dica_campo_concreto, dica_campo_laje, dica_cena_sapata, dica_cena_cargas_pre, dica_campo_perfil,
              dica_campo_andaime):
        d.update(m.TIPOS)
    return d


TIPOS.update(_especificos())


def desenhar(p, largura: int, altura: int, chave: str, t: float) -> str:
    """Quadro do tipo ("campo:<tipo>") no instante t (s, em laço). Devolve o tipo desenhado (testes)."""
    tipo = chave.split(":", 1)[-1]
    tipo = tipo if tipo in TIPOS else "numero"
    from interface import dica_campo_pincel
    dica_campo_pincel.ULTIMO = None                                   # tipos específicos guardam o quadro (testes)
    p.fillRect(QRectF(0, 0, largura, altura), QColor(FUNDO))
    TIPOS[tipo](p, largura, altura, t)
    _pen(p, "#b0bec5", 1.0)
    p.drawRect(QRectF(0, 0, largura - 1, altura - 1))
    return tipo
