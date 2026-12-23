"""Cargas pré-estabelecidas nos balões animados (23/dez): a cena do botão (o catálogo → o item escolhido → a carga
na viga) e um desenho por campo da janela — camada × γ, largura/área/comprimento de influência, vento (V0, S1, S3,
rugosidade, classe, z, Cp), aplicar em, direção, padrão, números, busca."""
from __future__ import annotations

from functools import partial

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase
from interface.dica_cena import Cena
from interface.dica_cena_util import etiqueta, janela, tabela
from interface.dica_quadro import COR, Proj, parte

LEG = QPointF(130, 130)
CARGA, VENTO = COR["carga"], "#0288d1"
_ITENS = [["Concreto armado", "24,52 kN/m³"], ["Contrapiso", "21 kN/m³"], ["Escritórios", "2,5 kN/m²"]]


def _viga(q, x0=30.0, x1=230.0, y=96.0, cor=COR["viga"]):
    q.linha(QPointF(x0, y), QPointF(x1, y), cor, 4.0)
    for x in (x0, x1):
        q.poligono([QPointF(x, y + 2), QPointF(x - 6, y + 12), QPointF(x + 6, y + 12)], "#455a64", 255)


def _dist(q, x0, x1, y, alt, cor=CARGA, n=9, s=1.0):
    """Carga distribuída: n setas de altura alt descendo até y."""
    if s <= 0 or alt <= 0:
        return
    q.linha(QPointF(x0, y - alt), QPointF(x0 + (x1 - x0) * s, y - alt), cor, 1.4)
    for k in range(n):
        x = x0 + (x1 - x0) * k / (n - 1)
        if x <= x0 + (x1 - x0) * s + 0.1:
            q.seta(QPointF(x, y - alt), QPointF(x, y - 2), cor, 1.3)


# ---- botão Cargas pré-estabelecidas ----------------------------------------------------------------------------------
CARGAS_PRE = Cena((("espera", 0.2), ("mostra", "cat", 0.5), ("ir", 0.25, 0.37), ("clique",), ("mostra", "conta", 0.6),
                   ("ir", 0.6, 0.62), ("clique",), ("mostra", "carga", 0.8)))


def cargas_pre(q):
    """Quadro do Cargas pré-estabelecidas: escolhe "Contrapiso" no catálogo; 21 × 0,04 × 2 m → kN/m na viga."""
    e = q.e
    area = janela(q, 6, 6, 128, 60, "Catálogo", e.s("cat"))
    if area is not None:
        tabela(q, area.x(), area.y() + 1, [72, 52], ["item", "valor"], _ITENS, destaque=1 if e.cliques else None)
    if e.tem("conta"):
        q.texto(QPointF(196, 20), "21 × 0,04 = 0,84 kN/m²", "#37474f")
        q.texto(QPointF(196, 40), "× 2 m = 1,68 kN/m", "#37474f")
    _viga(q, 150, 250, 112)
    _dist(q, 150, 250, 112, 22, s=e.s("carga"), n=6)
    if e.tem("carga"):
        etiqueta(q, QPointF(200, 74), "1,68 kN/m", CARGA)
    q.botao(0.6, 0.62, "Aplicar", apertado=e.cliques > 1)
    q.rotulo([("conta", LEG, "valor da norma × espessura"), ("carga", LEG, "a carga vai para a viga")])


CENAS = {"cargas_pre": (CARGAS_PRE, cargas_pre)}


# ---- campos ----------------------------------------------------------------------------------------------------------
def _camada(q, t):
    """Espessura da camada: γ × e = kN/m² — a camada engrossa e as setas na viga crescem."""
    s = fase(t)
    esp = round(0.02 + 0.06 * s, 2)
    h = 6 + 24 * s
    q.poligono([QPointF(30, 70 - h), QPointF(230, 70 - h), QPointF(230, 70), QPointF(30, 70)], "#bcaaa4", 255)
    _viga(q, y=100)
    _dist(q, 30, 230, 100, 8 + 20 * s)
    destacar(q, QPointF(236, 70), QPointF(236, 70 - h), dec(esp), -12)
    q.texto(QPointF(120, 14), f"21 × {dec(esp)} = {dec(21 * esp)} kN/m²", "#37474f")


def _valor(q, t):
    """Valor: a carga do item muda e as setas acompanham."""
    s = fase(t)
    v = 1.0 + 3.0 * s
    _viga(q, y=100)
    _dist(q, 30, 230, 100, 10 + 40 * s)
    q.destaque = dec(v, 1) + " kN/m²"
    etiqueta(q, QPointF(130, 20), q.destaque, CARGA)


def _influencia(q, t, tipo):
    """Largura (kN/m na viga), área (kN no nó) ou comprimento (kN no nó) de influência."""
    s = fase(t)
    P = Proj((20, 66), (0.75, -0.12), (0.25, 0.25), (0.0, -1.0))
    for y in (0, 100, 200):
        q.linha(P(0, y), P(240, y), COR["viga"], 2.0)
    if tipo == "larg":
        b = 30 + 70 * s
        q.poligono([P(0, 100 - b / 2), P(240, 100 - b / 2), P(240, 100 + b / 2), P(0, 100 + b / 2)], "#ffcc80", 170)
        q.linha(P(0, 100), P(240, 100), CARGA, 3.0)
        destacar(q, P(250, 100 - b / 2), P(250, 100 + b / 2), dec(1 + 2 * s, 1) + " m", 10)
    else:
        b = 40 + 80 * s if tipo == "area" else 60.0
        L = 40 + 80 * s if tipo == "comp" else 60.0
        q.poligono([P(120 - L / 2, 100 - b / 2), P(120 + L / 2, 100 - b / 2), P(120 + L / 2, 100 + b / 2),
                    P(120 - L / 2, 100 + b / 2)], "#ffcc80", 170)
        c = P(120, 100)
        q.seta(c + QPointF(0, -40), c, CARGA, 2.2)
        q.ponto(c, "#c51162", 3.5)
        v = (b * L) / 3600 * 4 if tipo == "area" else L / 60 * 2
        if tipo == "comp":
            destacar(q, P(120 - L / 2, 100 + b / 2 + 8), P(120 + L / 2, 100 + b / 2 + 8), dec(v, 1) + " m", 10)
        else:
            q.destaque = dec(v * 5, 1) + " m²"
            etiqueta(q, QPointF(200, 20), q.destaque, "#c51162")


def _vento(q, t, oque):
    """Vento NBR 6123: V0, S1, S3, rugosidade, classe, altura z e Cp mudando a pressão na parede."""
    s = fase(t)
    k = degrau(t, 3, 1.0)
    x = 190.0
    q.linha(QPointF(10, 120), QPointF(250, 120), "#6d4c41", 2.0)
    q.poligono([QPointF(x, 120), QPointF(x + 40, 120), QPointF(x + 40, 30), QPointF(x, 30)], "#cfd8dc", 255,
               borda="#78909c")
    fator = {"v0": 0.4 + 0.6 * s, "s1": (0.8, 1.0, 1.3)[k], "s3": (0.83, 1.0, 1.1)[k], "rug": (1.2, 1.0, 0.75)[k],
             "classe": (1.0, 0.95, 0.9)[k], "cp": (0.8, 0.4, -0.6)[k]}.get(oque, 1.0)
    for i in range(5):
        y = 110 - 18 * i
        alt = 1.0 if oque != "z" else 0.5 + 0.12 * i
        L = 60 * fator * alt * (0.7 + 0.08 * i if oque == "z" else 1.0)
        a, b = (QPointF(x - 4 - L, y), QPointF(x - 4, y)) if L >= 0 else (QPointF(x - 4, y), QPointF(x - 4 + L, y))
        q.seta(a, b, VENTO, 1.6)
    if oque == "s1":                                                    # relevo: vale, plano, morro
        h = (-8, 0, 26)[k]
        q.poligono([QPointF(40, 120), QPointF(110, 120 - h), QPointF(170, 120)], "#a1887f", 200)
    elif oque == "rug":
        for i in range(k + 1):
            q.poligono([QPointF(30 + 40 * i, 120), QPointF(48 + 40 * i, 120), QPointF(48 + 40 * i, 104 - 6 * k),
                        QPointF(30 + 40 * i, 104 - 6 * k)], "#90a4ae", 255)
    elif oque == "z":
        z = 30 + 80 * s
        destacar(q, QPointF(x + 46, 120), QPointF(x + 46, 120 - z), dec(5 + 25 * s, 0) + " m", -12)
        return
    txt = {"v0": dec(30 + 20 * s, 0) + " m/s", "s1": ("S1 0,9", "S1 1,0", "S1 > 1")[k],
           "s3": ("S3 0,83", "S3 1,00", "S3 1,10")[k], "rug": ("cat. I", "cat. III", "cat. V")[k],
           "classe": ("classe A", "classe B", "classe C")[k], "cp": ("Cp +0,8", "Cp +0,4", "Cp −0,6")[k]}[oque]
    q.destaque = txt
    etiqueta(q, QPointF(80, 16), txt, VENTO)


def _aplicar(q, t):
    """Aplicar em: barras (kN/m) → nós (kN) → áreas (kN/m²)."""
    k = degrau(t, 3, 1.1)
    P = Proj((20, 80), (0.75, -0.12), (0.25, 0.25), (0.0, -1.0))
    cantos = [P(0, 0), P(240, 0), P(240, 160), P(0, 160)]
    if k == 2:
        q.poligono(cantos, "#ffcc80", 170)
    for a, b in zip(cantos, cantos[1:] + cantos[:1]):
        q.linha(a, b, COR["viga"], 2.0)
    if k == 0:
        _dist(q, cantos[0].x(), cantos[1].x(), cantos[0].y(), 0)
        for i in range(6):
            a = cantos[0] + (cantos[1] - cantos[0]) * (i / 5)
            q.seta(a + QPointF(0, -18), a, CARGA, 1.3)
    elif k == 1:
        for c in cantos:
            q.seta(c + QPointF(0, -26), c, CARGA, 2.0)
    q.destaque = ("barras kN/m", "nós kN", "áreas kN/m²")[k]
    etiqueta(q, QPointF(130, 124), q.destaque, "#c51162")


def _direcao(q, t):
    """Direção: gravidade −Z, X ou Y."""
    k = degrau(t, 3, 1.1)
    c = QPointF(130, 70)
    P = Proj((130, 70), (0.9, 0.3), (-0.7, 0.35), (0.0, -1.0))
    for a, n in ((P(40, 0), "X"), (P(0, 40), "Y"), (P(0, 0, 40), "Z")):
        q.linha(c, a, "#90a4ae", 1.2)
        q.texto(a, n, "#546e7a", fundo=False)
    alvo = (P(0, 0, -50), P(60, 0), P(0, 60))[k]
    q.seta(c, alvo, CARGA, 3.0)
    q.destaque = ("Gravidade −Z", "X", "Y")[k]
    etiqueta(q, QPointF(52, 16), q.destaque, CARGA)


def _padrao(q, t):
    """Padrão de carga: DEAD, LIVE, WIND — a carga ganha a cor do padrão."""
    k = degrau(t, 3, 1.1)
    nome, cor = (("DEAD", "#5d4037"), ("LIVE", "#e53935"), ("WIND", VENTO))[k]
    _viga(q, y=100)
    _dist(q, 30, 230, 100, 30, cor)
    q.destaque = nome
    etiqueta(q, QPointF(130, 20), nome, cor)


def _numeros(q, t):
    """Números: digitando 1, 4, 7-10 as barras com esses números se acendem."""
    texto = "1, 4, 7-10"
    n = min(len(texto), int((t % 3.6) / 0.25))
    q.destaque = texto[:n]
    acesas = set()
    for parte_ in q.destaque.replace(" ", "").split(","):
        if "-" in parte_ and parte_.split("-")[1]:
            a, b = parte_.split("-")
            acesas.update(range(int(a), int(b) + 1))
        elif parte_.strip("-").isdigit():
            acesas.add(int(parte_.strip("-")))
    for i in range(1, 11):
        x = 14 + 23.5 * (i - 1)
        cor = "#c51162" if i in acesas else "#90a4ae"
        q.linha(QPointF(x, 110), QPointF(x + 20, 110), cor, 4.0)
        q.texto(QPointF(x + 10, 128), str(i), cor, fundo=False)
    etiqueta(q, QPointF(130, 30), q.destaque or "…", "#37474f", "#ffffff")


def _buscar(q, t):
    """Buscar: digitando "contra", a lista fica só com o que tem a palavra."""
    termo = "contra"
    n = min(len(termo), int((t % 3.6) / 0.3))
    q.destaque = termo[:n]
    itens = [i for i in _ITENS if q.destaque.lower() in i[0].lower()] if n >= 3 else _ITENS
    q.texto(QPointF(70, 14), "Buscar: " + (q.destaque or "…"), "#37474f", alinh="e")
    tabela(q, 40, 30, [110, 70], ["item", "valor"], itens)


def _escolher(q, t):
    """Escolher: clicando na vista (abre o painel Cargas) ↔ pelos números digitados."""
    clique = degrau(t, 2, 1.5) == 0
    _viga(q, y=96)
    if clique:
        from interface.dica_desenho import cursor
        cursor(q.p, QPointF(130, 96), parte(fase(t), 0, 1) > 0.5)
    else:
        q.texto(QPointF(130, 40), "Números: 4, 7", "#37474f")
    q.destaque = "na vista" if clique else "pelos números"
    etiqueta(q, QPointF(130, 16), q.destaque, "#c51162")


TIPOS = {"cp_camada": campo(_camada), "cp_valor": campo(_valor), "cp_aplicar": campo(_aplicar),
         "cp_direcao": campo(_direcao), "cp_padrao": campo(_padrao), "cp_numeros": campo(_numeros),
         "cp_buscar": campo(_buscar), "cp_escolher": campo(_escolher)}
TIPOS.update({"cp_" + k: campo(partial(_influencia, tipo=k)) for k in ("larg", "area", "comp")})
TIPOS.update({"cp_" + k: campo(partial(_vento, oque=k)) for k in ("v0", "s1", "s3", "rug", "classe", "z", "cp")})
