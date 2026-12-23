"""Cenas dos botões da aba 4 Concreto (23/dez: antes caíam na animação genérica):

- Pilar de concreto: o pilar aparece em elevação, os estribos sobem um a um e a seção ganha as barras;
- Viga de concreto: a viga entre dois pilares, estribos e a seção com as camadas de cima e de baixo;
- Laje: clica dentro do contorno de vigas, a laje se preenche (h) e a malha aparece nas duas direções;
- Material concreto: o fck sobe de 25 a 40 MPa e o Ecs (NBR 6118 8.2.8, granito) é recalculado no cartão;
- Norma de concreto: NBR 6118 ↔ ACI 318, com os coeficientes de cada uma;
- Verificar lajes: momentos da casca em cores e a razão por direção e face."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF

from interface.dica_cena import Cena
from interface.dica_cena_util import CONCRETO, ESTRIBO, etiqueta, janela, secao_concreto, tabela
from interface.dica_quadro import COR, Proj, cor_razao, parte

LEG = QPointF(130, 130)


def _elevacao(q, x0, y0, x1, y1, n, s, horiz=False):
    """Peça de concreto em elevação (px) com n estribos que vão aparecendo (s 0–1)."""
    q.poligono([QPointF(x0, y0), QPointF(x1, y0), QPointF(x1, y1), QPointF(x0, y1)], CONCRETO, 255, borda="#78909c")
    for k in range(n):
        if parte(s, k, n) <= 0:
            continue
        u = (k + 0.5) / n
        if horiz:
            x = x0 + (x1 - x0) * u
            q.linha(QPointF(x, y0 + 3), QPointF(x, y1 - 3), ESTRIBO, 1.4)
        else:
            y = y1 - (y1 - y0) * u
            q.linha(QPointF(x0 + 3, y), QPointF(x1 - 3, y), ESTRIBO, 1.4)


# ---- Pilar de concreto -----------------------------------------------------------------------------------------------
PILAR = Cena((("espera", 0.2), ("mostra", "pilar", 0.5), ("mostra", "estribos", 1.0), ("mostra", "barras", 0.8),
              ("mostra", "nome", 0.4)), cursor=False)


def pilar_concreto(q):
    """Quadro do Pilar de concreto."""
    e = q.e
    if e.tem("pilar"):
        h = 110 * e.s("pilar")
        _elevacao(q, 50, 120 - h, 76, 120, 9, e.s("estribos"))
    q.linha(QPointF(30, 121), QPointF(96, 121), "#455a64", 2.0)
    if e.tem("barras"):
        secao_concreto(q, QRectF(150, 22, 64, 80), 7, 3, 4, aparece=e.s("barras"))
    if e.tem("nome"):
        etiqueta(q, QPointF(182, 112), "P30X50-C30", "#1565c0")
    q.rotulo([("estribos", LEG, "estribos a cada s"), ("barras", LEG, "barras nas faces b e h")])


# ---- Viga de concreto ------------------------------------------------------------------------------------------------
VIGA = Cena((("espera", 0.2), ("mostra", "viga", 0.5), ("mostra", "estribos", 1.0), ("mostra", "inf", 0.5),
             ("mostra", "sup", 0.5)), cursor=False)


def viga_concreto(q):
    """Quadro da Viga de concreto: estribos e camadas de cima e de baixo."""
    e = q.e
    for x in (14, 120):
        q.poligono([QPointF(x, 60), QPointF(x + 14, 60), QPointF(x + 14, 122), QPointF(x, 122)], "#b0bec5", 255)
    if e.tem("viga"):
        _elevacao(q, 14, 40, 14 + 120 * e.s("viga"), 60, 12, e.s("estribos"), horiz=True)
    if e.tem("inf"):
        q.linha(QPointF(18, 56), QPointF(18 + 112 * e.s("inf"), 56), "#212121", 2.0)
    if e.tem("sup"):
        q.linha(QPointF(18, 44), QPointF(18 + 112 * e.s("sup"), 44), "#212121", 2.0)
    r = QRectF(168, 20, 52, 84)
    q.poligono([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()], CONCRETO, 255, borda="#78909c")
    est = r.adjusted(6, 6, -6, -6)
    q.poligono([est.topLeft(), est.topRight(), est.bottomRight(), est.bottomLeft()], "#ffffff", 0, borda=ESTRIBO, w=1.4)
    for nome, y, n, rr in (("inf", est.bottom() - 4, 3, 3.2), ("sup", est.top() + 4, 2, 2.6)):
        if e.tem(nome):
            for i in range(n):
                x = est.left() + 4 + (est.width() - 8) * i / (n - 1)
                q.ponto(QPointF(x, y), "#37474f", rr)
    q.rotulo([("estribos", LEG, "estribos ao longo da viga"), ("inf", LEG, "camada de baixo: 3 Ø16"),
              ("sup", LEG, "camada de cima: 2 Ø12,5")])


# ---- Laje ------------------------------------------------------------------------------------------------------------
_PJ = Proj((22, 92), (0.5, -0.2), (0.4, 0.16), (0.0, -1.0))
LAJE = Cena((("espera", 0.2), ("ir", 0.42, 0.55), ("clique",), ("mostra", "laje", 0.6), ("mostra", "dir1", 0.6),
             ("mostra", "dir2", 0.6)))


def laje_concreto(q):
    """Quadro da Laje: contorno de vigas → casca com espessura e malha nas duas direções."""
    e = q.e
    P = _PJ
    cantos = [P(0, 0), P(240, 0), P(240, 180), P(0, 180)]
    if e.tem("laje"):
        q.poligono(cantos, "#b0bec5", int(200 * e.s("laje")), borda="#78909c")
        k = 10 * e.s("laje")
        for a, b in ((cantos[0], cantos[3]), (cantos[3], cantos[2])):      # faces da frente (espessura)
            q.poligono([a, b, b + QPointF(0, k), a + QPointF(0, k)], "#90a4ae", 255)
    for a, b in zip(cantos, cantos[1:] + cantos[:1]):
        q.linha(a, b, COR["viga"], 2.6)
    for nome, n, horiz in (("dir1", 7, True), ("dir2", 5, False)):
        s = e.s(nome)
        for i in range(n):
            u = (i + 1) / (n + 1)
            if parte(s, i, n) > 0:
                a, b = (P(240 * u, 8), P(240 * u, 172)) if horiz else (P(8, 180 * u), P(232, 180 * u))
                q.linha(a, b, "#37474f" if horiz else "#6d4c41", 1.0)
    if e.tem("laje"):
        etiqueta(q, QPointF(225, 40), "h = 120", "#c51162")
    q.rotulo([("laje", LEG, "laje (casca) no contorno"), ("dir1", LEG, "barras da direção 1"),
              ("dir2", LEG, "e da direção 2")])
    if not e.cliques:
        q.texto(LEG, "clique dentro do contorno", "#1565c0")


# ---- Material concreto -----------------------------------------------------------------------------------------------
MATERIAL = Cena((("espera", 0.3), ("mostra", "fck", 2.2)), cursor=False)


def ecs(fck: float, alfa_e: float = 1.0) -> float:
    """Ecs (MPa) da NBR 6118 8.2.8 para fck ≤ 50 MPa: αi·αE·5600·√fck."""
    return min(0.8 + 0.2 * fck / 80, 1.0) * alfa_e * 5600 * math.sqrt(fck)


def concreto_material(q):
    """Quadro do Material concreto: fck sobe, a curva σ×ε cresce e o Ecs é recalculado."""
    e = q.e
    fck = 25 + 5 * round(3 * e.s("fck"))
    x0, y0 = 20.0, 118.0
    q.linha(QPointF(x0, y0), QPointF(x0 + 120, y0), "#455a64", 1.2)
    q.linha(QPointF(x0, y0), QPointF(x0, 20), "#455a64", 1.2)
    topo = 85 * 0.85 * fck / 1.4 / 25
    pts = []
    for i in range(21):                                                 # parábola-retângulo (ε até 2‰, depois reto)
        u = i / 20
        pts.append(QPointF(x0 + 70 * u, y0 - topo * (1 - (1 - u) ** 2)))
    pts += [QPointF(x0 + 112, y0 - topo)]
    for a, b in zip(pts, pts[1:]):
        q.linha(a, b, "#1565c0", 2.2)
    area = janela(q, 150, 12, 104, 92, "Concreto C" + str(fck), 1.0)
    tabela(q, area.x(), area.y() + 2, [48, 52], ["", "valor"],
           [["fck", f"{fck} MPa"], ["Ecs", f"{ecs(fck):,.0f}".replace(",", ".")], ["γ", "25 kN/m³"], ["ν", "0,2"]],
           destaque=1)
    q.texto(QPointF(x0 + 60, 12), f"σ × ε, fck = {fck}", "#37474f", fundo=False)


# ---- Norma de concreto -----------------------------------------------------------------------------------------------
NORMA = Cena((("espera", 0.2), ("ir", 0.25, 0.52), ("clique",), ("mostra", "aci", 0.6), ("espera", 0.8),
              ("ir", 0.25, 0.25), ("clique",), ("mostra", "nbr", 0.6)))
_FAT = {"NBR 6118:2023": [["γc", "1,4"], ["γs", "1,15"], ["γf", "1,4"]],
        "ACI 318-19": [["φ flexão", "0,90"], ["φ cortante", "0,75"], ["φ pilar", "0,65"]]}


def norma_concreto(q):
    """Quadro da Norma de concreto: troca NBR ↔ ACI e os coeficientes mudam."""
    e = q.e
    aci = e.tem("aci") and not e.tem("nbr")
    for k, (nome, y) in enumerate((("NBR 6118:2023", 0.25), ("ACI 318-19", 0.52))):
        sel = (k == 1) == aci
        q.ponto(q.px(0.1, y), "#1565c0" if sel else "#ffffff", 4.0)
        q.texto(q.px(0.14, y) + QPointF(0, 0), nome, "#0d47a1" if sel else "#546e7a", alinh="e", fundo=False,
                negrito=sel)
    nome = "ACI 318-19" if aci else "NBR 6118:2023"
    area = janela(q, 140, 14, 114, 70, nome, 1.0)
    tabela(q, area.x(), area.y() + 2, [62, 48], ["coef.", "valor"], _FAT[nome], destaque=0)
    q.texto(LEG, "pilares, vigas e lajes por esta norma", "#37474f")


# ---- Verificar lajes -------------------------------------------------------------------------------------------------
VERIF_LAJES = Cena((("espera", 0.3), ("mostra", "mom", 1.0), ("mostra", "raz", 0.8)), cursor=False)


def verificar_lajes(q):
    """Quadro do Verificar lajes: mapa de momentos e razão por direção/face (Wood–Armer)."""
    e = q.e
    x0, y0, w, h, n = 16.0, 18.0, 112.0, 96.0, 8
    s = e.s("mom")
    for i in range(n):
        for j in range(n):
            u, v = (i + 0.5) / n - 0.5, (j + 0.5) / n - 0.5
            r = max(0.0, 1 - 2.6 * (u * u + v * v)) * 0.92 if s > 0 else 0.0
            cor = cor_razao(r * min(s * 1.4, 1.0)) if s > 0 else "#cfd8dc"
            xa, xb, ya, yb = x0 + w * i / n, x0 + w * (i + 1) / n, y0 + h * j / n, y0 + h * (j + 1) / n
            q.poligono([QPointF(xa, ya), QPointF(xb, ya), QPointF(xb, yb), QPointF(xa, yb)], cor, 210)
    q.poligono([QPointF(x0, y0), QPointF(x0 + w, y0), QPointF(x0 + w, y0 + h), QPointF(x0, y0 + h)], "#000000", 0,
               borda=COR["viga"], w=2.4)
    if e.tem("raz"):
        tabela(q, 138, 20, [52, 30, 36], ["direção/face", "razão", ""],
               [["1 inferior", "0,78", "✓"], ["2 inferior", "0,64", "✓"], ["1 superior", "0,31", "✓"],
                ["2 superior", "0,27", "✓"]], vis=e.s("raz"), h=12)
    q.rotulo([("mom", LEG, "momentos da casca"), ("raz", LEG, "flexão por direção e face")])


CENAS = {"pilar_concreto": (PILAR, pilar_concreto), "viga_concreto": (VIGA, viga_concreto),
         "laje_concreto": (LAJE, laje_concreto), "concreto_material": (MATERIAL, concreto_material),
         "norma_concreto": (NORMA, norma_concreto), "verificar_lajes": (VERIF_LAJES, verificar_lajes)}
