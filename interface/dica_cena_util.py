"""Peças comuns das cenas específicas dos botões da faixa (23/dez: "tem várias animações genéricas que mostram
clicando no botão e abrindo uma tabela genérica. isso precisa ser revisto para cada ícone"): janelinha com título
que nunca sai cortado, tabela com as colunas de verdade (células que encolhem a fonte ou encurtam com "…"),
etiqueta colorida, seção I e seção retangular de concreto com barras e estribo. Tudo desenha no Quadro
(interface.dica_quadro) e guarda os textos em q.textos — os testes conferem que nada passa da caixa."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPen, QPolygonF

from interface.dica_quadro import TEXTO
from interface.dica_texto import caber

CONCRETO, ACO, ESTRIBO, CABEC = "#cfd8dc", "#37474f", "#6d4c41", "#eceff1"


def celula(q, r: QRectF, s: str, cor: str = TEXTO, fundo: str | None = None, alinh=Qt.AlignCenter,
           negrito: bool = False, pt: float | None = None) -> QRectF:
    """Texto na caixa r: a fonte encolhe até caber; se nem assim, encurta com "…". Guarda em q.textos."""
    p = q.p
    base = QFont(p.font())
    f = QFont(base)
    f.setBold(negrito)
    if pt:
        f.setPointSizeF(pt)
    p.setFont(f)
    if fundo:
        p.fillRect(r, QColor(fundo))
    dentro = r.adjusted(2, 0, -2, 0)
    txt, _antes = caber(p, s, dentro.width())
    p.setPen(QColor(cor))
    p.drawText(dentro, alinh | Qt.AlignVCenter, txt)
    q.textos.append((dentro, txt, p.fontMetrics().horizontalAdvance(txt)))
    p.setFont(base)
    q.n += 1
    return r


def janela(q, x: float, y: float, w: float, h: float, titulo: str, s: float = 1.0) -> QRectF | None:
    """Janelinha (px) com barra de título; s < 1 = abrindo (cresce de cima). Devolve a área útil (ou None)."""
    if s <= 0:
        return None
    hh = max(h * min(s, 1.0), 14.0)
    r = QRectF(x, y, w, hh)
    q.p.fillRect(r, QColor("#ffffff"))
    q.p.setPen(QPen(QColor("#90a4ae"), 1))
    q.p.setBrush(Qt.NoBrush)
    q.p.drawRect(r)
    celula(q, QRectF(x + 1, y + 1, w - 2, 12), titulo, "#263238", CABEC, Qt.AlignLeft, negrito=True, pt=6.5)
    return QRectF(x + 2, y + 15, w - 4, hh - 17)


def tabela(q, x: float, y: float, larg: list, cab: list, linhas: list, vis: float = 1.0, h: float = 11.0,
           destaque: int | None = None, cor_dest: str = "#fff59d") -> float:
    """Tabela (px): cabeçalho e as linhas que já apareceram (vis = 0–1 de len(linhas)). Devolve o y do fim."""
    xs = [x]
    for w in larg:
        xs.append(xs[-1] + w)
    p = q.p
    for k, c in enumerate(cab):
        celula(q, QRectF(xs[k], y, larg[k], h), c, "#37474f", CABEC, negrito=True, pt=6.0)
    n = int(math.ceil(vis * len(linhas) - 1e-9)) if vis < 1 else len(linhas)
    for i, lin in enumerate(linhas[:n]):
        yy = y + h * (i + 1)
        fundo = cor_dest if destaque == i else ("#ffffff" if i % 2 == 0 else "#f5f7fa")
        for k, v in enumerate(lin):
            celula(q, QRectF(xs[k], yy, larg[k], h), str(v), TEXTO, fundo, pt=6.0)
    p.setPen(QPen(QColor("#cfd8dc"), 0.8))
    yf = y + h * (n + 1)
    for xx in xs:
        p.drawLine(QPointF(xx, y), QPointF(xx, yf))
    for i in range(n + 2):
        p.drawLine(QPointF(xs[0], y + h * i), QPointF(xs[-1], y + h * i))
    return yf


def etiqueta(q, c: QPointF, s: str, cor: str, texto: str = "#ffffff") -> QRectF:
    """Etiqueta colorida (fundo cheio) centrada em c, da largura do texto (dentro da área)."""
    p = q.p
    fm = p.fontMetrics()
    w = min(fm.horizontalAdvance(s) + 8.0, q.W - 4.0)
    r = QRectF(min(max(c.x() - w / 2, 2.0), q.W - 2.0 - w), min(max(c.y() - 7, 1.0), q.H - 15.0), w, 14)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(cor))
    p.drawRoundedRect(r, 3, 3)
    p.setBrush(Qt.NoBrush)
    return celula(q, r, s, texto)


def cota(q, a: QPointF, b: QPointF, s: str, lado: float = -10.0, cor: str = "#c51162") -> QRectF:
    """Cota em destaque de a até b (afastada `lado` px na perpendicular) com o valor numa etiqueta."""
    dx, dy = b.x() - a.x(), b.y() - a.y()
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    n = QPointF(-uy * lado, ux * lado)
    qa, qb = a + n, b + n
    q.linha(a, qa, cor, 0.8)
    q.linha(b, qb, cor, 0.8)
    q.linha(qa, qb, cor, 1.4)
    t = min(5.0, L / 3)
    for c, sg in ((qa, 1), (qb, -1)):
        q.linha(c, c + QPointF(sg * ux * t - uy * t * 0.5, sg * uy * t + ux * t * 0.5), cor, 1.2)
        q.linha(c, c + QPointF(sg * ux * t + uy * t * 0.5, sg * uy * t - ux * t * 0.5), cor, 1.2)
    m = (qa + qb) / 2 + n * 0.9
    return etiqueta(q, m, s, cor)


def secao_i(q, c: QPointF, b: float, h: float, tf: float, tw: float, cor: str = "#1565c0", ang: float = 0.0,
            alfa: int = 200, s: float = 1.0):
    """Seção I (px) centrada em c, girada `ang` graus; s < 1 desenha só a mesa de baixo e parte da alma."""
    pts = [(-b / 2, h / 2), (b / 2, h / 2), (b / 2, h / 2 - tf), (tw / 2, h / 2 - tf), (tw / 2, -h / 2 + tf),
           (b / 2, -h / 2 + tf), (b / 2, -h / 2), (-b / 2, -h / 2), (-b / 2, -h / 2 + tf), (-tw / 2, -h / 2 + tf),
           (-tw / 2, h / 2 - tf), (-b / 2, h / 2 - tf)]
    if s < 1:
        y_lim = h / 2 - h * min(max(s, 0.0), 1.0)
        pts = [(x, max(y, y_lim)) for x, y in pts]
    g = math.radians(ang)
    Q = [QPointF(c.x() + x * math.cos(g) - y * math.sin(g), c.y() + x * math.sin(g) + y * math.cos(g)) for x, y in pts]
    q.poligono(Q, cor, alfa, borda="#0d47a1", w=1.0)


def secao_concreto(q, r: QRectF, cob: float, nb: int, nh: int, phi_c: float = 3.2, phi_f: float = 2.6,
                   phi_e: float = 1.4, ramos_v: int = 2, grampos: int = 0, aparece: float = 1.0):
    """Seção retangular de concreto (px): contorno, estribo (cobrimento cob) e barras — nb por face b (largura) e
    nh por face h (altura), contando os cantos. ramos_v > 2 = estribo interno; grampos = ganchos nas barras do meio
    da face b. aparece < 1 = as barras vão aparecendo uma a uma."""
    q.poligono([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()], CONCRETO, 255, borda="#78909c")
    e = r.adjusted(cob, cob, -cob, -cob)
    p = q.p
    p.setPen(QPen(QColor(ESTRIBO), phi_e))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(e, 3, 3)
    inner = e.adjusted(phi_e + phi_c, phi_e + phi_c, -phi_e - phi_c, -phi_e - phi_c)
    pos = []
    nb, nh = max(nb, 2), max(nh, 2)
    for k in range(nb):
        x = inner.left() + inner.width() * k / (nb - 1)
        pos.append((QPointF(x, inner.top()), k in (0, nb - 1)))
        pos.append((QPointF(x, inner.bottom()), k in (0, nb - 1)))
    for k in range(1, nh - 1):
        y = inner.top() + inner.height() * k / (nh - 1)
        pos.append((QPointF(inner.left(), y), False))
        pos.append((QPointF(inner.right(), y), False))
    if ramos_v > 2:                                                 # estribo interno: ramos verticais a mais
        xs = [inner.left() + inner.width() * k / (ramos_v - 1) for k in range(1, ramos_v - 1)]
        for x in xs:
            q.linha(QPointF(x, e.top() + 1), QPointF(x, e.bottom() - 1), ESTRIBO, phi_e)
    for k in range(grampos):                                        # grampos: ramo vertical com ganchos
        x = inner.left() + inner.width() * (k + 1) / (grampos + 1)
        q.linha(QPointF(x, e.top()), QPointF(x, e.bottom()), "#d81b60", phi_e)
        for yy, sg in ((e.top(), 1), (e.bottom(), -1)):
            q.linha(QPointF(x, yy), QPointF(x + 4, yy + 4 * sg), "#d81b60", phi_e)
    n = len(pos)
    for i, (c, canto) in enumerate(pos):
        if aparece >= 1 or i < aparece * n:
            p.setPen(QPen(QColor("#212121"), 0.6))
            p.setBrush(QColor(ACO))
            rr = phi_c if canto else phi_f
            p.drawEllipse(c, rr, rr)
            p.setBrush(Qt.NoBrush)
            q.n += 1
    return e


def seta_poli(q, pts, cor: str, alfa: int = 255):
    """Polígono cheio (ex.: ponta de seta grossa)."""
    c = QColor(cor)
    c.setAlpha(alfa)
    q.p.setPen(Qt.NoPen)
    q.p.setBrush(c)
    q.p.drawPolygon(QPolygonF(list(pts)))
    q.p.setBrush(Qt.NoBrush)
