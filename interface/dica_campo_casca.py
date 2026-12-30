"""Animações dos campos de Configurar cascas… e do "Face da casca" (casca-4, 29/dez: "não esqueça todas as
animações"). Cada campo com a sua cena: a casca com o elemento do campo mudando (tamanho nas barras e nas áreas,
tolerância de união, Fina/Espessa, superfície de referência, razão, forma do elemento, espessura, material,
malha da seleção, manter como barra) e a face lida (topo / fundo / meio) com a tensão na espessura."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_campo_pincel import campo, dec, degrau, destacar, fase, mm
from interface.dica_cena_util import etiqueta
from interface.dica_quadro import COR, Proj

_P = Proj((40, 84), (0.62, -0.16), (0.36, 0.2), (0.0, -1.0))
AZUL, ROSA, CINZA = "#1565c0", "#c51162", "#546e7a"


def _placa(q, h=8.0, cor="#cfd8dc"):
    """Chapa em perspectiva 200 × 120 com espessura h px; devolve os 4 cantos de cima."""
    P = _P
    c = [P(0, 0), P(200, 0), P(200, 120), P(0, 120)]
    for a, b in ((c[0], c[3]), (c[3], c[2])):
        q.poligono([a, b, b + QPointF(0, h), a + QPointF(0, h)], "#90a4ae", 255, borda="#78909c", w=0.8)
    q.poligono(c, cor, 255, borda="#78909c")
    return c


def _grade(q, nx, ny, cor=CINZA, w=0.8):
    for i in range(1, nx):
        q.linha(_P(200 * i / nx, 0), _P(200 * i / nx, 120), cor, w)
    for j in range(1, ny):
        q.linha(_P(0, 120 * j / ny), _P(200, 120 * j / ny), cor, w)


def _viga(q, n):
    """Perfil I em perspectiva com a alma partida em n elementos ao longo do eixo."""
    a, b = QPointF(30, 92), QPointF(230, 62)
    for dy in (-26, 0):
        q.poligono([a + QPointF(0, dy - 8), b + QPointF(0, dy - 8), b + QPointF(18, dy - 2), a + QPointF(18, dy - 2)],
                   "#90caf9" if dy else "#64b5f6", 255, borda="#1e88e5", w=0.8)
    q.poligono([a + QPointF(9, -31), b + QPointF(9, -31), b + QPointF(9, -5), a + QPointF(9, -5)], "#bbdefb", 255,
               borda="#1e88e5", w=0.8)
    for i in range(1, n):
        u = i / n
        p = a + (b - a) * u
        q.linha(p + QPointF(9, -31), p + QPointF(9, -5), AZUL, 0.9)
    return a, b


def _tam_barra(q, t):
    """Elemento das barras: a alma e as mesas partidas em mais ou menos elementos ao longo do perfil."""
    n = 3 + round(9 * (1 - fase(t)))
    a, b = _viga(q, n)
    destacar(q, a + QPointF(9, 8), a + (b - a) / n + QPointF(9, 8), mm(2000 / n), 10)


def _tam_area(q, t):
    """Elemento das áreas: a malha da chapa engrossa e afina."""
    n = 2 + round(8 * (1 - fase(t)))
    c = _placa(q)
    _grade(q, n, max(1, round(n * 0.6)))
    destacar(q, c[0], _P(200 / n, 0), mm(1000 / n), -10)


def _tol(q, t):
    """Tolerância de união: o nó da casca a menos da tolerância do eixo da barra é ligado a ela."""
    s = fase(t)
    tol = 2 + 14 * s
    q.linha(QPointF(30, 70), QPointF(230, 70), COR["viga"], 4.0)
    no = QPointF(140, 70 - 10)
    q.poligono([QPointF(110, 60 - 10), QPointF(170, 60 - 10), QPointF(170, 20), QPointF(110, 20)], "#cfd8dc", 255,
               borda="#78909c")
    liga = tol >= 10
    q.ponto(no, "#2e7d32" if liga else "#e53935", 4)
    if liga:
        q.linha(no, QPointF(140, 70), "#2e7d32", 2.0)
    destacar(q, QPointF(196, 70 - tol), QPointF(196, 70 + tol), dec(tol / 4, 1), 12)
    etiqueta(q, QPointF(130, 112), "ligado" if liga else "solto", "#2e7d32" if liga else "#e53935")


def _form(q, t):
    """Formulação: Espessa (Mindlin: a normal inclina com o cortante) ↔ Fina (Kirchhoff: a normal fica reta)."""
    espessa = degrau(t, 2, 1.5) == 0
    x0, x1, y = 30.0, 230.0, 50.0
    pts = [QPointF(x0 + (x1 - x0) * i / 12, y + 30 * (1 - ((i - 6) / 6) ** 2)) for i in range(13)]
    for a, b in zip(pts, pts[1:]):
        q.poligono([a, b, b + QPointF(0, 14), a + QPointF(0, 14)], "#b0bec5", 255)
    for i in (1, 3, 9, 11):
        q.linha(pts[i] + QPointF(0, -6), pts[i] + QPointF((5 if espessa else 0) * (1 if i < 6 else -1), 20), ROSA, 1.6)
    q.destaque = "Espessa (Mindlin)" if espessa else "Fina (Kirchhoff)"
    etiqueta(q, QPointF(130, 120), q.destaque, AZUL)


def _corte(q, pos):
    """Corte da chapa (espessura 30 px) com a linha dos nós em pos (0 fundo – 1 topo) e o eixo da viga."""
    y0, y1 = 80.0, 50.0
    q.poligono([QPointF(40, y1), QPointF(220, y1), QPointF(220, y0), QPointF(40, y0)], "#cfd8dc", 255,
               borda="#78909c")
    yn = y0 + (y1 - y0) * pos
    q.linha(QPointF(30, yn), QPointF(230, yn), ROSA, 2.0, tracejado=True)
    for x in (60, 130, 200):
        q.ponto(QPointF(x, yn), ROSA, 3)
    return yn


def _ref(q, t):
    """Superfície de referência: os nós no plano médio, na face de cima ou na de baixo."""
    k = degrau(t, 3, 1.2)
    _corte(q, (0.5, 1.0, 0.0)[k])
    q.destaque = ("plano médio", "topo", "fundo")[k]
    etiqueta(q, QPointF(130, 118), q.destaque, AZUL)


def _razao(q, t):
    """Razão: a linha dos nós de 0 (fundo) a 1 (topo) da espessura."""
    r = fase(t)
    yn = _corte(q, r)
    destacar(q, QPointF(228, 80), QPointF(228, yn), dec(r, 2), 10)


def _forma(q, t):
    """Forma do elemento: quadriláteros → triângulos → misto (quadriláteros com triângulos na transição)."""
    k = degrau(t, 3, 1.3)
    _placa(q)
    _grade(q, 5, 3)
    for i in range(5):
        for j in range(3):
            if k == 1 or (k == 2 and i >= 3):
                q.linha(_P(40 * i, 40 * j), _P(40 * i + 40, 40 * j + 40), "#ef6c00", 1.0)
    q.destaque = ("Quadriláteros", "Triângulos", "Misto")[k]
    etiqueta(q, QPointF(130, 122), q.destaque, AZUL)


def _espessura(q, t):
    """Espessura da casca: a chapa engrossa (vale para a parede ou a área marcada)."""
    s = fase(t)
    h = 4 + 18 * s
    c = _placa(q, h)
    destacar(q, c[3], c[3] + QPointF(0, h), mm(4 + 21 * s), 12)


def _material(q, t):
    """Material: a casca marcada troca de material (cor) — o resto fica com o do perfil."""
    k = degrau(t, 3, 1.2)
    cor, nome = (("#cfd8dc", "A36"), ("#ffe0b2", "A572-50"), ("#c8e6c9", "Inox 304"))[k]
    _placa(q, 8, cor)
    q.destaque = nome
    etiqueta(q, QPointF(130, 122), nome, AZUL)


def _malha_sel(q, t):
    """Malha (barra / área): só a casca marcada fica com malha própria, mais fina que a geral."""
    n = 3 + round(5 * fase(t))
    _placa(q)
    _grade(q, 3, 2, "#90a4ae")
    for i in range(1, n):
        q.linha(_P(200 / 3 * i / n, 0), _P(200 / 3 * i / n, 60), ROSA, 0.9)
        q.linha(_P(0, 60 * i / n), _P(200 / 3, 60 * i / n), ROSA, 0.9)
    destacar(q, _P(0, 0), _P(200 / 3 / n, 0), mm(1000 / 3 / n), -10)


def _barra(q, t):
    """Manter como barra: a barra marcada não vira casca (fica a linha do eixo); as outras viram."""
    barra = degrau(t, 2, 1.5) == 1
    _viga(q, 6)
    if barra:
        q.linha(QPointF(20, 120), QPointF(240, 88), COR["viga"], 5.0)
    q.destaque = "barra" if barra else "casca"
    etiqueta(q, QPointF(130, 18), q.destaque, AZUL)


def _face(q, t):
    """Face da casca: topo, fundo ou meio — a tensão de flexão muda de sinal na espessura e é nula no meio."""
    k = degrau(t, 3, 1.3)
    y1, y0, xm = 40.0, 90.0, 150.0
    q.poligono([QPointF(30, y1), QPointF(120, y1), QPointF(120, y0), QPointF(30, y0)], "#cfd8dc", 255,
               borda="#78909c")
    q.linha(QPointF(xm, y1), QPointF(xm, y0), CINZA, 1.0)                 # diagrama σ na espessura
    q.poligono([QPointF(xm, y1), QPointF(xm + 50, y1), QPointF(xm - 50, y0), QPointF(xm, y0)], "#ffcdd2", 200,
               borda="#e53935")
    y = (y1, y0, (y1 + y0) / 2)[k]
    q.linha(QPointF(24, y), QPointF(126, y), ROSA, 3.0)
    q.ponto(QPointF(xm + 50 * (1 - 2 * (y - y1) / (y0 - y1)), y), ROSA, 4)
    q.destaque = ("Superior (topo)", "Inferior (fundo)", "Meio (membrana)")[k]
    etiqueta(q, QPointF(130, 120), q.destaque, AZUL)


def _selecao(q, todas):
    _viga(q, 6)
    for i, x in enumerate((60, 110, 160, 210)):
        if todas or i == 0:
            q.ponto(QPointF(x, 70 - 5 * i), "#2e7d32", 5)


def _aplicar(q, t):
    """✓ Aplicar: as cascas marcadas ficam com os parâmetros (cor e espessura novas)."""
    s = fase(t)
    c = _placa(q, 6 + 10 * (s > 0.5), "#90caf9" if s > 0.5 else "#cfd8dc")
    q.destaque = "aplicado" if s > 0.5 else "marcada"
    etiqueta(q, QPointF(130, 122), "✓ " + q.destaque, "#2e7d32" if s > 0.5 else CINZA)
    q.ponto(c[0], "#2e7d32", 4)


def _excluir(q, t):
    """Excluir casca: a parede marcada sai da análise (as outras ficam)."""
    fora = degrau(t, 2, 1.5) == 1
    a, b = QPointF(30, 92), QPointF(230, 62)
    for dy, cor in ((-26, "#90caf9"), (0, "#64b5f6")):
        q.poligono([a + QPointF(0, dy - 8), b + QPointF(0, dy - 8), b + QPointF(18, dy - 2),
                    a + QPointF(18, dy - 2)], cor, 255, borda="#1e88e5", w=0.8)
    if not fora:
        q.poligono([a + QPointF(9, -31), b + QPointF(9, -31), b + QPointF(9, -5), a + QPointF(9, -5)], "#ef9a9a",
                   255, borda="#e53935", w=0.8)
    q.destaque = "alma excluída" if fora else "alma marcada"
    etiqueta(q, QPointF(130, 122), q.destaque, "#e53935")


def _criar(q, t):
    """Criar casca…: uma chapa nova desenhada pelo contorno (Chapa / Área da aba 2)."""
    s = fase(t)
    P = _P
    c = [P(0, 0), P(200 * s, 0), P(200 * s, 120 * s), P(0, 120 * s)]
    q.poligono(c, "#c8e6c9", 255, borda="#2e7d32")
    destacar(q, c[0], c[1], mm(1500 * s), -10)


def _regerar(q, t):
    """Regerar automático: todas as paredes voltam ao automático (ajustes e exclusões apagados)."""
    k = degrau(t, 2, 1.5)
    _viga(q, 4 if k else 9)
    q.destaque = "automático" if k else "ajustado"
    etiqueta(q, QPointF(130, 122), q.destaque, AZUL)


def _todas(q, t):
    """Selecionar todas: todas as cascas da lista ficam marcadas."""
    _selecao(q, True)
    q.destaque = "4 de 4"
    etiqueta(q, QPointF(130, 122), q.destaque, "#2e7d32")


def _nenhuma(q, t):
    """Nenhuma: tira a marcação de todas."""
    _viga(q, 6)
    q.destaque = "0 de 4"
    etiqueta(q, QPointF(130, 122), q.destaque, CINZA)


TIPOS = {"casca_tam_barra": campo(_tam_barra), "casca_tam_area": campo(_tam_area), "casca_tol": campo(_tol),
         "casca_form": campo(_form), "casca_ref": campo(_ref), "casca_razao": campo(_razao),
         "casca_forma": campo(_forma), "casca_espessura": campo(_espessura), "casca_material": campo(_material),
         "casca_malha_sel": campo(_malha_sel), "casca_barra": campo(_barra), "casca_face": campo(_face),
         "casca_aplicar": campo(_aplicar), "casca_excluir": campo(_excluir), "casca_criar": campo(_criar),
         "casca_regerar": campo(_regerar), "casca_todas": campo(_todas), "casca_nenhuma": campo(_nenhuma)}
