"""Cenas do balão animado dos botões da aba 9 Detalhamento (28/dez), cada uma na folha em miniatura:

- Folha de conjunto: a moldura, a isométrica, a lista de corte e o carimbo aparecem;
- Gerar automático: a vista arrastada volta para o lugar;  Tamanho da folha: a folha cresce de A4 para A3;
- Balão: o clique na barra põe o balão com o número do item;  Nota: o texto aparece onde se clicou;
- Desfazer/Refazer na folha: a vista volta / vai de novo;  Apagar da folha: a cota selecionada some;
- Mostrar ocultos: a cota volta;  Exportar PDF/DXF: a folha vira o arquivo."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_quadro import EXISTE

AZUL, SEL = "#1565c0", "#1e88e5"


def _folha(q, x0=20.0, y0=10.0, w=150.0, h=110.0, vis=1.0):
    """Moldura e carimbo da folha em miniatura."""
    a, b, c, d = QPointF(x0, y0), QPointF(x0 + w, y0), QPointF(x0 + w, y0 + h), QPointF(x0, y0 + h)
    for p1, p2 in ((a, b), (b, c), (c, d), (d, a)):
        q.linha(p1, p2, EXISTE, 1.4, s=vis)
    q.linha(QPointF(x0 + w * 0.55, y0 + h - 18), QPointF(x0 + w, y0 + h - 18), EXISTE, 1.0, s=vis)
    q.linha(QPointF(x0 + w * 0.55, y0 + h - 18), QPointF(x0 + w * 0.55, y0 + h), EXISTE, 1.0, s=vis)


def _iso(q, dx=0.0, dy=0.0, cor=AZUL, s=1.0):
    pts = [(40, 70), (70, 55), (100, 70), (70, 85)]
    P = [QPointF(x + dx, y + dy) for x, y in pts]
    for k in range(4):
        q.linha(P[k], P[(k + 1) % 4], cor, 1.6, s=s)
        q.linha(P[k], QPointF(P[k].x(), P[k].y() - 28), cor, 1.6, s=s)


def _cota(q, cor=EXISTE, s=1.0):
    q.linha(QPointF(40, 100), QPointF(100, 100), cor, 1.2, s=s)
    q.seta(QPointF(70, 100), QPointF(40, 100), cor, 1.2, s=s)
    q.seta(QPointF(70, 100), QPointF(100, 100), cor, 1.2, s=s)
    if s > 0.5:
        q.texto(QPointF(70, 92), "4000", cor, fundo=False)


CONJUNTO = Cena((("espera", 0.2), ("mostra", "folha", 0.5), ("mostra", "iso", 0.6), ("mostra", "lista", 0.6)),
                cursor=False)


def conjunto(q):
    e = q.e
    if e.tem("folha"):
        _folha(q, vis=e.s("folha"))
    if e.tem("iso"):
        _iso(q, s=e.s("iso"))
    for k in range(5):
        if e.s("lista") > k / 5:
            y = 18 + 9 * k
            q.linha(QPointF(110, y), QPointF(165, y), EXISTE, 1.0)
    if e.tem("lista"):
        q.linha(QPointF(110, 18), QPointF(110, 54), EXISTE, 1.0)


AUTO = Cena((("espera", 0.2), ("mostra", "volta", 0.9)), cursor=False)


def auto(q):
    _folha(q)
    s = q.e.s("volta")
    _iso(q, dx=-25 * (1 - s), dy=20 * (1 - s))
    if s >= 1:
        _cota(q)


TAMANHO = Cena((("espera", 0.2), ("mostra", "cresce", 0.9)), cursor=False)


def tamanho(q):
    s = q.e.s("cresce")
    _folha(q, w=105 + 60 * s, h=78 + 45 * s)
    q.texto(QPointF(205, 70), "A3" if s >= 1 else "A4", AZUL, negrito=True)


BALAO = Cena((("espera", 0.2), ("mostra", "clique", 0.3), ("mostra", "balao", 0.6)), cursor=False)


def balao(q):
    e = q.e
    _folha(q)
    _iso(q)
    if e.tem("clique"):
        q.ponto(QPointF(85, 62), "#ef6c00", 3.0, e.s("clique"))
    if e.tem("balao"):
        q.linha(QPointF(85, 62), QPointF(118, 40), EXISTE, 1.0, s=e.s("balao"))
        q.ponto(QPointF(122, 37), "#ffffff", 8.0 * e.s("balao"))
        q.texto(QPointF(122, 37), "3", EXISTE, fundo=False, negrito=True)


NOTA = Cena((("espera", 0.2), ("mostra", "clique", 0.3), ("mostra", "texto", 0.8)), cursor=False)


def nota(q):
    e = q.e
    _folha(q)
    _iso(q)
    if e.tem("clique"):
        q.ponto(QPointF(30, 102), "#ef6c00", 3.0, e.s("clique"))
    for k in range(2):
        if e.s("texto") > k / 2:
            q.linha(QPointF(30, 102 + 7 * k), QPointF(78 - 15 * k, 102 + 7 * k), AZUL, 2.0)


DESFAZER = Cena((("espera", 0.2), ("mostra", "volta", 0.9)), cursor=False)
REFAZER = Cena((("espera", 0.2), ("mostra", "vai", 0.9)), cursor=False)


def desfazer(q):
    _folha(q)
    s = q.e.s("volta")
    _iso(q, dx=30 * (1 - s))
    q.seta(QPointF(200, 60), QPointF(185, 60), AZUL, 2.0, s=max(s, 0.01))


def refazer(q):
    _folha(q)
    s = q.e.s("vai")
    _iso(q, dx=30 * s)
    q.seta(QPointF(185, 60), QPointF(200, 60), AZUL, 2.0, s=max(s, 0.01))


APAGAR = Cena((("espera", 0.2), ("mostra", "sel", 0.4), ("mostra", "some", 0.6)), cursor=False)
OCULTOS = Cena((("espera", 0.2), ("mostra", "volta", 0.8)), cursor=False)


def apagar(q):
    e = q.e
    _folha(q)
    _iso(q)
    if not e.tem("some"):
        _cota(q, SEL if e.tem("sel") else EXISTE)
    elif e.s("some") < 1:
        _cota(q, SEL, s=1 - e.s("some"))


def ocultos(q):
    _folha(q)
    _iso(q)
    s = q.e.s("volta")
    if s > 0:
        _cota(q, s=s)


PDF = Cena((("espera", 0.2), ("mostra", "arquivo", 0.9)), cursor=False)
DXF = Cena((("espera", 0.2), ("mostra", "arquivo", 0.9)), cursor=False)


def _arquivo(q, rot, cor):
    _folha(q, w=110, h=85)
    _iso(q, dx=-10, dy=-5)
    s = q.e.s("arquivo")
    if s > 0:
        x0 = 150 + 30 * (1 - s)
        P = [QPointF(x0, 30), QPointF(x0 + 50, 30), QPointF(x0 + 50, 100), QPointF(x0, 100)]
        q.poligono(P, cor, int(200 * s), borda=cor)
        if s >= 1:
            q.texto(QPointF(x0 + 25, 65), rot, "#ffffff", fundo=False, negrito=True)


def pdf(q):
    _arquivo(q, "PDF", "#c62828")


def dxf(q):
    _arquivo(q, "DXF", "#2e7d32")


NOVA = Cena((("espera", 0.2), ("mostra", "aba", 0.8)), cursor=False)


def nova(q):
    s = q.e.s("aba")
    _folha(q, w=150, h=95)
    for k, rot in enumerate(("1", "2")):
        q.texto(QPointF(35 + 30 * k, 122), rot, EXISTE)
    q.texto(QPointF(95, 122), "+", AZUL, negrito=True)
    if s > 0:
        q.linha(QPointF(185 - 10 * (1 - s), 15), QPointF(235, 15), AZUL, 1.4, s=s)
        q.linha(QPointF(235, 15), QPointF(235, 85), AZUL, 1.4, s=s)
        if s >= 1:
            q.texto(QPointF(210, 100), "3", AZUL, negrito=True)


INSERIR = Cena((("espera", 0.2), ("mostra", "clique", 0.3), ("mostra", "vista", 0.7)), cursor=False)


def inserir(q):
    e = q.e
    _folha(q)
    if e.tem("clique"):
        q.ponto(QPointF(70, 60), "#ef6c00", 3.0, e.s("clique"))
    if e.tem("vista"):
        _iso(q, s=e.s("vista"))


PROJ = Cena((("espera", 0.2), ("mostra", "filha", 0.8)), cursor=False)


def _ret(q, x0, y0, w, h, cor, s=1.0):
    P = [QPointF(x0, y0), QPointF(x0 + w, y0), QPointF(x0 + w, y0 + h), QPointF(x0, y0 + h)]
    for k in range(4):
        q.linha(P[k], P[(k + 1) % 4], cor, 1.6, s=s)


def proj(q):
    _folha(q)
    _ret(q, 35, 25, 50, 35, AZUL)
    s = q.e.s("filha")
    if s > 0:
        q.linha(QPointF(60, 25), QPointF(60, 75), "#9e9e9e", 0.8, s=s)
        _ret(q, 35, 75, 50, 25, AZUL, s=s)
        if s >= 1:
            q.linha(QPointF(85, 42), QPointF(115, 42), "#9e9e9e", 0.8)
            _ret(q, 115, 25, 25, 35, AZUL)


OCULTAR = Cena((("espera", 0.2), ("mostra", "some", 0.8)), cursor=False)


def ocultar(q):
    _folha(q)
    _ret(q, 40, 30, 80, 60, AZUL)
    q.linha(QPointF(40, 30), QPointF(120, 90), SEL if q.e.s("some") < 1 else AZUL, 1.6, s=1 - q.e.s("some"))


COTA = Cena((("espera", 0.2), ("mostra", "p1", 0.3), ("mostra", "p2", 0.3), ("mostra", "cota", 0.6)), cursor=False)


def cota(q):
    e = q.e
    _folha(q)
    _ret(q, 40, 50, 80, 45, AZUL)
    for k, x in (("p1", 40), ("p2", 120)):
        if e.tem(k):
            q.ponto(QPointF(x, 50), "#ef6c00", 3.0, e.s(k))
    if e.tem("cota"):
        s = e.s("cota")
        for x in (40, 120):
            q.linha(QPointF(x, 48), QPointF(x, 32), EXISTE, 1.0, s=s)
        q.seta(QPointF(80, 35), QPointF(40, 35), EXISTE, 1.2, s=s)
        q.seta(QPointF(80, 35), QPointF(120, 35), EXISTE, 1.2, s=s)
        if s >= 1:
            q.texto(QPointF(80, 27), "6000", EXISTE, fundo=False)


MODELO = Cena((("espera", 0.2), ("mostra", "troca", 0.9)), cursor=False)


def modelo(q):
    s = q.e.s("troca")
    _folha(q, vis=1.0 - 0.6 * s)
    if s > 0:
        x0, y0 = 20 + 150 * 0.45, 10 + 110 - 26
        _ret(q, x0, y0, 150 * 0.55, 26, AZUL, s=s)
        for k in range(1, 3):
            q.linha(QPointF(x0, y0 + 8.7 * k), QPointF(x0 + 150 * 0.55, y0 + 8.7 * k), AZUL, 1.0, s=s)
        if s >= 1:
            q.texto(QPointF(x0 + 40, y0 + 4), "$PRP", AZUL, fundo=False)


CENAS = {"det_conjunto": (CONJUNTO, conjunto), "det_auto": (AUTO, auto), "det_tamanho": (TAMANHO, tamanho),
         "det_balao": (BALAO, balao), "det_nota": (NOTA, nota), "det_desfazer": (DESFAZER, desfazer),
         "det_refazer": (REFAZER, refazer), "det_apagar": (APAGAR, apagar), "det_ocultos": (OCULTOS, ocultos),
         "det_pdf": (PDF, pdf), "det_dxf": (DXF, dxf), "det_nova": (NOVA, nova), "det_inserir": (INSERIR, inserir),
         "det_proj": (PROJ, proj), "det_ocultar": (OCULTAR, ocultar), "det_cota": (COTA, cota),
         "det_modelo": (MODELO, modelo)}
POR_NOME = {"Folha de conjunto": "det_conjunto", "Gerar automático": "det_auto", "Tamanho da folha": "det_tamanho",
            "Balão": "det_balao", "Nota": "det_nota", "Desfazer na folha": "det_desfazer",
            "Refazer na folha": "det_refazer", "Apagar da folha": "det_apagar", "Mostrar ocultos": "det_ocultos",
            "Exportar PDF": "det_pdf", "Exportar DXF": "det_dxf", "Nova folha": "det_nova",
            "Inserir vista": "det_inserir", "Vista projetada": "det_proj", "Ocultar barras": "det_ocultar",
            "Cota inteligente": "det_cota", "Modelo de folha": "det_modelo"}
