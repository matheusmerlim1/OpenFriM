"""Animações dos campos dos diálogos Pilar de concreto e Viga de concreto (23/dez: "se estou vendo um pilar de
concreto a animação deve mostrar as dimensões de um pilar de concreto mudando" — antes "Espaçamento s" mostrava
uma treliça com a cota crescendo).

Cada campo mostra a peça de concreto com a grandeza dele mudando: espaçamento dos estribos no pilar em elevação,
barras aparecendo na seção, cobrimentos, bitolas, ramos, grampos, zona das pontas, dmáx entre barras…"""
from __future__ import annotations

import math
from functools import partial

from PySide6.QtCore import QPointF, QRectF

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase, mm
from interface.dica_cena_util import ACO, CONCRETO, ESTRIBO, etiqueta, secao_concreto

SECAO = QRectF(96, 22, 68, 92)                 # seção padrão (px)


def _circ(c: QPointF, r: float, n: int = 36) -> list:
    """Pontos de um círculo (px) de centro c e raio r."""
    return [c + QPointF(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _rect(q, r: QRectF, cor=CONCRETO, borda="#78909c"):
    q.poligono([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()], cor, 255, borda=borda)


# ---- dimensões da seção ----------------------------------------------------------------------------------------------
def _dim(q, t, var):
    """b, h (retangular) ou D (circular): a seção cresce e diminui com a cota em destaque."""
    s = fase(t)
    if var == "D":
        d = 50 + 40 * s
        c = QPointF(q.W / 2, 68)
        q.poligono(_circ(c, d / 2), CONCRETO, 255, borda="#78909c")
        destacar(q, c + QPointF(-d / 2, d / 2 + 6), c + QPointF(d / 2, d / 2 + 6), mm(300 + 400 * s), 8)
        return
    b = 46 + 60 * s if var == "b" else 64
    h = 40 + 56 * s if var == "h" else 84
    r = QRectF(q.W / 2 - b / 2, 66 - h / 2, b, h)
    secao_concreto(q, r, 7, 3, 3)
    if var == "b":
        destacar(q, r.bottomLeft(), r.bottomRight(), mm(190 + 410 * s), 10)
    else:
        destacar(q, r.bottomRight(), r.topRight(), mm(300 + 500 * s), 12)


def _forma(q, t):
    """Forma da seção: retangular ↔ circular."""
    circ = degrau(t, 2, 1.5) == 1
    c = QPointF(q.W / 2, 66)
    if circ:
        q.poligono(_circ(c, 40), CONCRETO, 255, borda="#78909c")
        for b in _circ(c, 30, 6):
            q.ponto(b, ACO, 3.0)
    else:
        secao_concreto(q, QRectF(c.x() - 32, c.y() - 44, 64, 88), 7, 3, 3)
    q.destaque = "circular" if circ else "retangular"
    etiqueta(q, QPointF(c.x(), 126), "D" if circ else "b × h", "#c51162")


# ---- cobrimentos e agressividade -------------------------------------------------------------------------------------
def _cob(q, t, face):
    """Cobrimento (superior, inferior, lateral): o estribo se afasta da face."""
    s = fase(t)
    c = 4 + 12 * s
    r = SECAO
    _rect(q, r)
    cs = {"sup": (7, c, 7, 7), "inf": (7, 7, 7, c), "lat": (c, 7, c, 7)}[face]
    e = r.adjusted(cs[0], cs[1], -cs[2], -cs[3])
    q.poligono([e.topLeft(), e.topRight(), e.bottomRight(), e.bottomLeft()], "#ffffff", 0, borda=ESTRIBO, w=1.4)
    for x in (e.left() + 5, e.center().x(), e.right() - 5):
        for y in (e.top() + 5, e.bottom() - 5):
            q.ponto(QPointF(x, y), ACO, 3.0)
    v = mm(15 + 45 * s)
    if face == "sup":
        destacar(q, QPointF(r.right(), r.top()), QPointF(r.right(), e.top()), v, -12)
    elif face == "inf":
        destacar(q, QPointF(r.right(), e.bottom()), QPointF(r.right(), r.bottom()), v, -12)
    else:
        destacar(q, QPointF(r.left(), r.bottom()), QPointF(e.left(), r.bottom()), v, 10)


def _agressividade(q, t):
    """Classe de agressividade I–IV: o cobrimento da Tabela 7.2 (viga/pilar) cresce com a classe."""
    k = degrau(t, 4, 0.9)
    cob = (25, 30, 40, 50)[k]
    r = SECAO
    secao_concreto(q, r, 3 + cob / 5, 3, 3)
    destacar(q, QPointF(r.right(), r.top()), QPointF(r.right(), r.top() + 3 + cob / 5), mm(cob), -12)
    etiqueta(q, QPointF(50, 30), "classe " + ("I", "II", "III", "IV")[k], "#1565c0")


# ---- barras ----------------------------------------------------------------------------------------------------------
def _nbarras(q, t, face):
    """Barras na face b / h: as barras aparecem e somem (contando os cantos)."""
    n = 2 + degrau(t, 4, 0.8)
    r = QRectF(84, 22, 92, 92)
    secao_concreto(q, r, 7, n if face == "b" else 2, n if face == "h" else 2)
    q.destaque = str(n)
    if face == "b":
        etiqueta(q, QPointF(r.center().x(), 12), f"{n} na face b", "#c51162")
    else:
        etiqueta(q, QPointF(r.right() + 40, r.center().y()), f"{n} na face h", "#c51162")


def _phi(q, t, qual):
    """Ø dos cantos / das faces / do estribo: a bitola engorda na seção."""
    s = fase(t)
    pc = 2.2 + 3.0 * s if qual == "c" else 3.0
    pf = 1.8 + 2.6 * s if qual == "f" else 2.2
    pe = 0.8 + 2.4 * s if qual == "e" else 1.4
    secao_concreto(q, QRectF(88, 22, 84, 92), 7, 3, 3, phi_c=pc, phi_f=pf, phi_e=pe)
    v = {"c": 10 + 15 * s, "f": 8 + 12 * s, "e": 5 + 7.5 * s}[qual]
    q.destaque = "Ø " + dec(v, 1)
    etiqueta(q, QPointF(42, 30), q.destaque, "#c51162")


def _circular(q, t, var):
    """Seção circular: nº de barras (6 ou mais) ou Ø das barras."""
    c = QPointF(q.W / 2, 66)
    n = 6 + 2 * degrau(t, 3, 1.0) if var == "n" else 8
    s = fase(t)
    rr = 2.2 + 2.4 * s if var == "phi" else 3.0
    q.poligono(_circ(c, 44), CONCRETO, 255, borda="#78909c")
    for b in _circ(c, 33, n):
        q.ponto(b, ACO, rr)
    q.destaque = f"{n} barras" if var == "n" else "Ø " + dec(10 + 15 * s, 1)
    etiqueta(q, QPointF(40, 22), q.destaque, "#c51162")


def _camadas(q, t):
    """Camadas de barras (viga): a 2ª e a 3ª camada de baixo aparecem por dentro da 1ª."""
    n = 1 + degrau(t, 3, 1.0)
    r = QRectF(92, 14, 76, 110)
    _rect(q, r)
    e = r.adjusted(7, 7, -7, -7)
    q.poligono([e.topLeft(), e.topRight(), e.bottomRight(), e.bottomLeft()], "#ffffff", 0, borda=ESTRIBO, w=1.4)
    for x in (e.left() + 5, e.right() - 5):
        q.ponto(QPointF(x, e.top() + 5), ACO, 2.6)
    for k in range(n):
        y = e.bottom() - 5 - 10 * k
        for i in range(3):
            q.ponto(QPointF(e.left() + 5 + (e.width() - 10) * i / 2, y), ACO, 3.2 if k == 0 else 2.6)
    q.destaque = f"{n} camada" + ("s" if n > 1 else "")
    etiqueta(q, QPointF(210, 100), q.destaque, "#c51162")


def _dmax(q, t):
    """Agregado graúdo dmáx: o espaço livre mínimo entre barras (1,2·dmáx) acompanha a brita."""
    s = fase(t)
    d = 9.5 + 15.5 * s
    gap = 1.2 * d * 1.6
    cx, y = q.W / 2, 70
    for x in (cx - gap / 2 - 9, cx + gap / 2 + 9):
        q.ponto(QPointF(x, y), ACO, 9.0)
    q.poligono([QPointF(cx - d * 0.7, y - 4), QPointF(cx, y - d * 0.8), QPointF(cx + d * 0.7, y - 2),
                QPointF(cx + d * 0.3, y + d * 0.6), QPointF(cx - d * 0.5, y + d * 0.5)], "#a1887f", 255)
    destacar(q, QPointF(cx - gap / 2, y + 16), QPointF(cx + gap / 2, y + 16), mm(1.2 * d), 10)
    etiqueta(q, QPointF(cx, 20), "dmáx = " + dec(d, 1), "#6d4c41")


def _aco(q, t, estribo=False):
    """Aço CA-50 / CA-60: o patamar do diagrama σ × ε sobe com o fyk."""
    k = degrau(t, 2, 1.5)
    fy = (500, 600)[k]
    x0, y0 = 40.0, 118.0
    q.linha(QPointF(x0, y0), QPointF(x0 + 170, y0), "#455a64", 1.2)
    q.linha(QPointF(x0, y0), QPointF(x0, 14), "#455a64", 1.2)
    yy = y0 - fy / 6.5
    q.linha(QPointF(x0, y0), QPointF(x0 + 30, yy), ESTRIBO if estribo else "#1565c0", 2.4)
    q.linha(QPointF(x0 + 30, yy), QPointF(x0 + 160, yy), ESTRIBO if estribo else "#1565c0", 2.4)
    destacar(q, QPointF(x0 + 150, y0), QPointF(x0 + 150, yy), f"fyk {fy}", -12)
    etiqueta(q, QPointF(x0 + 60, 20), ("CA-50", "CA-60")[k], "#1565c0")


# ---- estribos em elevação --------------------------------------------------------------------------------------------
def _elev(q, t, var):
    """Pilar em elevação: espaçamento s no meio, espaçamento nas pontas ou comprimento das pontas mudando."""
    s = fase(t)
    x0, x1, y0, y1 = 92.0, 132.0, 8.0, 130.0
    _rect(q, QRectF(x0, y0, x1 - x0, y1 - y0))
    for x in (x0 + 6, x1 - 6):
        q.linha(QPointF(x, y0 + 2), QPointF(x, y1 - 2), ACO, 2.0)
    sm = 8 + 10 * s if var == "s" else 14.0
    sp = 3 + 5 * s if var == "sp" else 5.0
    lp = 12 + 22 * s if var == "lp" else 20.0
    if var == "s":
        sp, lp = sm, 0.0
    ys, y = [], y0 + 4
    while y < y1 - 3:
        ys.append(y)
        zona = y - y0 < lp or y1 - y < lp
        y += sp if zona else sm
    for y in ys:
        q.linha(QPointF(x0 + 3, y), QPointF(x1 - 3, y), ESTRIBO, 1.6)
    if var == "s":
        i = len(ys) // 2
        destacar(q, QPointF(x1 + 4, ys[i]), QPointF(x1 + 4, ys[i] + sm), mm(100 + 100 * s), -16)
    elif var == "sp":
        destacar(q, QPointF(x1 + 4, ys[0]), QPointF(x1 + 4, ys[0] + sp), mm(50 + 60 * s), -16)
    else:
        destacar(q, QPointF(x1 + 4, y0), QPointF(x1 + 4, y0 + lp), mm(300 + 600 * s), -16)
        q.linha(QPointF(x0 - 6, y1 - lp), QPointF(x1 + 6, y1 - lp), "#c51162", 1.0, tracejado=True)
    etiqueta(q, QPointF(48, 20), "Ø5 c/ " + (q.destaque if var != "lp" else mm(150)), ESTRIBO)


def _espiral(q, t):
    """Tipo de armadura transversal: estribos fechados ↔ espiral contínua."""
    esp = degrau(t, 2, 1.5) == 1
    x0, x1, y0, y1 = 100.0, 140.0, 8.0, 130.0
    _rect(q, QRectF(x0, y0, x1 - x0, y1 - y0))
    for k in range(10):
        y = y0 + 8 + 11.5 * k
        if esp:
            q.linha(QPointF(x0 + 3, y), QPointF(x1 - 3, y + 6), ESTRIBO, 1.6)
        else:
            q.linha(QPointF(x0 + 3, y), QPointF(x1 - 3, y), ESTRIBO, 1.6)
    q.destaque = "espiral" if esp else "estribos"
    etiqueta(q, QPointF(200, 66), q.destaque, ESTRIBO)


def _ramos(q, t, dirv):
    """Ramos do estribo (V2 verticais, V3 horizontais) e grampos."""
    n = 2 + degrau(t, 3, 1.0)
    r = QRectF(80, 18, 100, 100)
    if dirv == "g":
        secao_concreto(q, r, 7, 4, 3, grampos=n - 2)
        q.destaque = f"{n - 2} grampo" + ("s" if n - 2 != 1 else "")
    else:
        secao_concreto(q, r, 7, 4, 4, ramos_v=n if dirv == "v" else 2)
        if dirv == "h" and n > 2:
            e = r.adjusted(7, 7, -7, -7)
            for k in range(1, n - 1):
                y = e.top() + e.height() * k / (n - 1)
                q.linha(QPointF(e.left() + 1, y), QPointF(e.right() - 1, y), ESTRIBO, 1.4)
        q.destaque = f"{n} ramos"
    etiqueta(q, QPointF(40, 18), q.destaque, "#c51162")


def _check(q, t):
    """Armadura: Check (verifica a desenhada: razão) ↔ Design (dá o As necessário)."""
    design = degrau(t, 2, 1.5) == 1
    secao_concreto(q, QRectF(40, 22, 72, 92), 7, 3, 3)
    q.destaque = "As nec. = 12,4 cm²" if design else "razão 0,82 ✓"
    etiqueta(q, QPointF(186, 66), q.destaque, "#1565c0" if design else "#2e7d32")


def _clique(q, t):
    """Barras da seção: clique num ponto vazio põe uma barra; numa barra, tira."""
    k = degrau(t, 3, 1.0)
    r = QRectF(80, 18, 100, 100)
    secao_concreto(q, r, 7, 3, 3)
    alvo = QPointF(r.center().x(), r.center().y())
    if k == 1:
        q.ponto(alvo, "#c51162", 3.2)
    from interface.dica_desenho import cursor
    cursor(q.p, alvo + QPointF(2, 2), k == 1)
    q.destaque = ("9 barras", "10 barras", "9 barras ")[k]
    etiqueta(q, QPointF(40, 18), q.destaque.strip(), "#c51162")


def _nome(q, t):
    """Nome da seção: o nome digitado aparece na seção e na barra."""
    nome = "P30X50-C30"
    n = min(len(nome), int((t % 3.6) / 0.25))
    secao_concreto(q, QRectF(30, 22, 60, 92), 7, 3, 3)
    q.linha(QPointF(150, 120), QPointF(150, 30), "#1565c0", 6.0)
    q.destaque = nome[:n]
    etiqueta(q, QPointF(200, 66), q.destaque or "…", "#1565c0")


def _material(q, t):
    """Concreto (material da seção): a classe escolhida vai para a seção."""
    k = degrau(t, 3, 1.0)
    cor = ("#e0e0e0", "#cfd8dc", "#b0bec5")[k]
    r = QRectF(96, 22, 68, 92)
    _rect(q, r, cor)
    q.destaque = ("C25", "C30", "C40")[k]
    etiqueta(q, r.center(), q.destaque, "#455a64")


def _fissurada(q, t):
    """Seção fissurada: o modificador da inércia (1,0 / 0,8 / 0,4) aumenta a flecha da viga na análise."""
    k = degrau(t, 3, 1.0)
    f = (1.0, 0.8, 0.4)[k]
    x0, x1, y = 20.0, 240.0, 50.0
    q.linha(QPointF(x0, y), QPointF(x1, y), "#b0bec5", 1.2, tracejado=True)
    pts = [QPointF(x0 + (x1 - x0) * i / 20, y + (10 / f) * 4 * (i / 20) * (1 - i / 20)) for i in range(21)]
    for a, b in zip(pts, pts[1:]):
        q.linha(a, b, "#1565c0", 3.0)
    for x in (x0, x1):
        q.poligono([QPointF(x, y), QPointF(x - 6, y + 10), QPointF(x + 6, y + 10)], "#455a64", 255)
    q.destaque = "I × " + dec(f, 1)
    etiqueta(q, QPointF(130, 110), q.destaque, "#c51162")


def _majorada(q, t):
    """Combinação já majorada (ELU): desmarcada, o esforço da análise × γf 1,4; marcada, usado como sai (× 1,0)."""
    ja = degrau(t, 2, 1.5) == 1
    secao_concreto(q, QRectF(30, 22, 60, 92), 7, 3, 3)
    x0, y = 130.0, 96.0
    base = 60.0                                            # Md da análise (px)
    q.linha(QPointF(x0, y), QPointF(x0 + base, y), "#90a4ae", 8.0)
    if not ja:
        q.linha(QPointF(x0 + base, y), QPointF(x0 + base * 1.4, y), "#c51162", 8.0)
    etiqueta(q, QPointF(x0 + 45, y - 22), "M análise", "#455a64")
    q.destaque = "já majorada: × 1,0" if ja else "serviço: × γf 1,4"
    etiqueta(q, QPointF(180, 40), q.destaque, "#2e7d32" if ja else "#c51162")


TIPOS = {"conc_b": campo(partial(_dim, var="b")), "conc_h": campo(partial(_dim, var="h")),
         "conc_D": campo(partial(_dim, var="D")), "conc_forma": campo(_forma),
         "conc_cob_sup": campo(partial(_cob, face="sup")), "conc_cob_inf": campo(partial(_cob, face="inf")),
         "conc_cob_lat": campo(partial(_cob, face="lat")), "conc_caa": campo(_agressividade),
         "conc_nb": campo(partial(_nbarras, face="b")), "conc_nh": campo(partial(_nbarras, face="h")),
         "conc_phi_c": campo(partial(_phi, qual="c")), "conc_phi_f": campo(partial(_phi, qual="f")),
         "conc_phi_e": campo(partial(_phi, qual="e")), "conc_n_circ": campo(partial(_circular, var="n")),
         "conc_phi_circ": campo(partial(_circular, var="phi")), "conc_camadas": campo(_camadas),
         "conc_dmax": campo(_dmax), "conc_aco": campo(_aco), "conc_aco_estr": campo(partial(_aco, estribo=True)),
         "conc_s": campo(partial(_elev, var="s")), "conc_s_pontas": campo(partial(_elev, var="sp")),
         "conc_l_pontas": campo(partial(_elev, var="lp")), "conc_espiral": campo(_espiral),
         "conc_ramos2": campo(partial(_ramos, dirv="v")), "conc_ramos3": campo(partial(_ramos, dirv="h")),
         "conc_grampos": campo(partial(_ramos, dirv="g")), "conc_check": campo(_check),
         "conc_clique": campo(_clique), "conc_nome": campo(_nome), "conc_material": campo(_material),
         "conc_fiss": campo(_fissurada), "conc_majorada": campo(_majorada)}
