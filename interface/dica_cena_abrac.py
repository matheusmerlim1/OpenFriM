"""Cenas do balão das verificações do andaime (17/dez):

- Analisar abraçadeiras (EN 12811-1, Tabela C.1): OK no diálogo → cada abraçadeira ganha a cor do fator de 0 a 1
  (legenda ao lado) e a maior aparece com o valor;
- Detalhes da verificação: clique na barra e no botão → a barra empilhada das parcelas da razão (força normal,
  flexão M33 e M22) cresce parte por parte até o total, com a linha do limite 1,0;
- Cargas EN 12811-1: a classe de carga muda (2 → 3) e aparecem a carga de serviço no piso, o vento e a imperfeição,
  que viram padrões EN_ e combinações ENU/ENK."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor

from interface.dica_cena import Cena
from interface.dica_cena_tubos import _DIAG, _XV, _YV, _quadro_andaime
from interface.dica_quadro import COR, EXISTE, SELEC, cor_razao, parte, seta_painel

LEG = QPointF(150, 128)

# ---- Analisar abraçadeiras -------------------------------------------------------------------------------------------
_FATOR = (0.12, 0.31, 0.22, 0.45, 0.87, 0.58, 0.18, 0.66, 0.39, 0.52, 0.28)
ANALISAR = Cena((("espera", 0.2), ("ir", 0.83, 0.62), ("clique",), ("mostra", "ok", 0.2), ("ir", 0.9, 0.95, 0.4),
                 ("mostra", "cores", 1.2), ("mostra", "maior", 0.5)))


def analisar_abrac(q):
    """Quadro do Analisar abraçadeiras."""
    e = q.e
    _quadro_andaime(q, _XV, _YV)
    for x0, y0, x1, y1 in _DIAG:
        q.linha(q.px(x0, y0), q.px(x1, y1), COR["diagonal"], 2.0)
    pts = [(x, y) for y in _YV for x in _XV] + [(0.26, 0.70), (0.54, 0.34)]
    for i, (c, f) in enumerate(zip(pts, _FATOR)):
        s = parte(e.s("cores"), i, len(pts))
        q.ponto(q.px(*c), cor_razao(f) if s > 0 else "#cfd8dc", 3.8 if s > 0 else 3.0)
    if e.tem("cores"):                                            # legenda 0 a 1
        for k in range(5):
            q.p.fillRect(QRectF(q.W - 16, 22 + (4 - k) * 16, 9, 16), QColor(cor_razao(k / 5 + 0.1)))
        q.texto(QPointF(q.W - 19, 22), "1", alinh="d", fundo=False)
        q.texto(QPointF(q.W - 19, 102), "0", alinh="d", fundo=False)
    if e.tem("maior"):
        c = q.px(*pts[4])
        q.p.setPen(QColor("#b71c1c"))
        q.p.drawEllipse(c, 8, 8)
        q.texto(c + QPointF(30, -12), "0,87 maior", "#b71c1c", negrito=True)
    if not e.tem("ok"):
        q.painel(0.62, 0.30, "Classe de carga", "3", 0.3, seta=False)
        q.botao(0.83, 0.62, "OK")
    q.rotulo([("cores", LEG, "fator de 0 a 1 em cada abraçadeira"), ("maior", LEG, "a mais carregada")])


# ---- Detalhes da verificação -----------------------------------------------------------------------------------------
_PARC = (("P", 0.21, "#1e88e5"), ("M33", 0.48, "#fb8c00"), ("M22", 0.13, "#43a047"))
DETALHES = Cena((("espera", 0.2), ("ir", 0.2, 0.22), ("clique",), ("mostra", "sel", 0.2), ("ir", 0.2, 0.86),
                 ("clique",), ("mostra", "abre", 0.2), ("mostra", "P", 0.5), ("mostra", "M33", 0.6),
                 ("mostra", "M22", 0.4), ("mostra", "total", 0.4)))


def detalhes_verif(q):
    """Quadro do Detalhes da verificação (parcelas da razão)."""
    e = q.e
    q.linha(q.px(0.06, 0.7), q.px(0.06, 0.22), EXISTE, 2.4)
    q.linha(q.px(0.34, 0.7), q.px(0.34, 0.22), EXISTE, 2.4)
    q.linha(q.px(0.06, 0.22), q.px(0.34, 0.22), cor_razao(0.82) if e.tem("sel") else EXISTE,
            4.0 if e.tem("sel") else 2.4)
    if e.tem("sel"):
        q.texto(q.px(0.2, 0.12), "barra 7", SELEC)
    q.botao(0.22, 0.86, "Detalhes…", apertado=e.tem("abre"))
    if not e.tem("abre"):
        return
    x0, x1, y = 0.45 * q.W, 0.95 * q.W, 0.44 * q.H              # escala 0 → 1,0
    q.p.fillRect(QRectF(x0 - 4, 14, x1 - x0 + 10, q.H - 18), QColor("#ffffff"))
    q.texto(QPointF((x0 + x1) / 2, 22), "parcelas da razão", "#37474f", negrito=True)
    q.linha(QPointF(x0, y + 14), QPointF(x1, y + 14), "#b0bec5", 1.0)
    q.linha(QPointF(x1, y - 16), QPointF(x1, y + 18), "#e53935", 1.4, tracejado=True)
    q.texto(QPointF(x1, y + 24), "1,0", "#e53935", fundo=False)
    acc = 0.0
    for k, (nome, v, cor) in enumerate(_PARC):
        s = e.s(nome)
        if s <= 0:
            continue
        a = x0 + (x1 - x0) * acc
        q.poligono([QPointF(a, y - 10), QPointF(a + (x1 - x0) * v * s, y - 10), QPointF(a + (x1 - x0) * v * s, y + 10),
                    QPointF(a, y + 10)], cor, 230)
        q.texto(QPointF(x0, y + 26 + 12 * k), f"{nome} {v:.2f}".replace(".", ","), cor, alinh="e", fundo=False)
        acc += v * s
    if e.tem("total"):
        q.texto(QPointF((x0 + x1) / 2, 0.92 * q.H), "razão = 0,82 ≤ 1 ✓", "#2e7d32", negrito=True)


# ---- Cargas EN 12811-1 -----------------------------------------------------------------------------------------------
_PN = (0.56, 0.04, 0.42)
_XE, _YE = (0.1, 0.3, 0.5), (0.9, 0.58, 0.28)
CARGAS_EN = Cena((("espera", 0.2), ("ir", *seta_painel(*_PN)), ("clique",), ("mostra", "classe", 0.2),
                  ("ir", 0.9, 0.95, 0.4), ("mostra", "serv", 0.6), ("mostra", "vento", 0.6), ("mostra", "imp", 0.5),
                  ("mostra", "padroes", 0.5)))


def cargas_en(q):
    """Quadro das Cargas EN 12811-1."""
    e = q.e
    _quadro_andaime(q, _XE, _YE)
    q.linha(q.px(_XE[0] - 0.03, _YE[-1] - 0.03), q.px(_XE[-1] + 0.03, _YE[-1] - 0.03), "#795548", 3.4)   # piso
    if e.tem("imp"):
        for x in _XE:                                             # imperfeição: o andaime inclinado
            q.linha(q.px(x, _YE[0]), q.px(x + 0.05, _YE[-1]), "#8e24aa", 1.2, e.s("imp"), tracejado=True)
    for k in range(6):
        x = _XE[0] + (_XE[-1] - _XE[0]) * (k + 0.5) / 6
        q.seta(q.px(x, 0.06), q.px(x, _YE[-1] - 0.05), COR["carga"], 1.5, e.s("serv"))
    for y in (0.4, 0.7):
        q.seta(q.px(0.0, y), q.px(_XE[0] - 0.01, y), "#0288d1", 1.6, e.s("vento"))
    q.painel(*_PN[:2], "Classe de carga", "3 — 2,0 kN/m²" if e.tem("classe") else "2 — 1,5 kN/m²", _PN[2],
             destaque=e.tem("classe"))
    if e.tem("padroes"):
        for k, s in enumerate(("EN_Serviço", "EN_Vento", "EN_Imperfeição", "→ ENU / ENK")):
            q.texto(q.px(0.6, 0.42 + 0.12 * k), s, "#37474f", alinh="e", fundo=False)
    q.rotulo([("serv", LEG, "carga de serviço no piso"), ("vento", LEG, "vento"), ("imp", LEG, "imperfeição")])
