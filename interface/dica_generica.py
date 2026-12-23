"""Animação genérica do balão (16/dez: "não está funcionando a animação quando deixo o mouse parado em cima do
ícone" — só 26 dos 94 ícones tinham roteiro próprio). Para os demais: o cursor clica no próprio ícone numa
barrinha, o painel da ferramenta abre ao lado do modelo, o cursor clica em ✓ e o modelo mostra o efeito
(resultados: barras coloridas/deformada; demais: barras realçadas)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen

from interface import dica_desenho as D

DURACAO = 3.8
RESULTADOS = {"res_desloc", "res_esforco", "res_tensao", "razao", "diagrama", "figura_u", "valores", "legenda",
              "res_perfil", "fadiga", "icamento", "abracadeira", "comparar", "norma", "filtro"}


def _suave(s: float) -> float:
    s = min(max(s, 0.0), 1.0)
    return s * s * (3 - 2 * s)


def _entre(a: QPointF, b: QPointF, s: float) -> QPointF:
    s = _suave(s)
    return QPointF(a.x() + (b.x() - a.x()) * s, a.y() + (b.y() - a.y()) * s)


def fases(t: float) -> dict:
    """Tempo (s, em laço) → o que aparece: cursor (0–1 do trajeto), painel aberto (0–1), aplicado (0–1)."""
    t %= DURACAO
    return {"ate_icone": t / 0.8, "clique1": 0.8 <= t < 1.05, "painel": (t - 1.05) / 0.4 if t < 2.6 else 0.0,
            "ate_ok": (t - 1.6) / 0.7, "clique2": 2.3 <= t < 2.55, "aplicado": (t - 2.55) / 0.5}


def _modelo(p, x0, y0, w, h, chave, s):
    """Pórtico de exemplo; s = quanto do efeito já apareceu (0–1)."""
    pts = [QPointF(x0, y0 + h), QPointF(x0, y0), QPointF(x0 + w, y0), QPointF(x0 + w, y0 + h)]
    res = chave in RESULTADOS
    cores = ["#1e88e5", "#43a047", "#fdd835", "#e53935"] if res else ["#1e88e5"] * 3
    for i in range(3):
        a, b = pts[i], pts[i + 1]
        if res and s > 0 and chave in ("res_desloc", "figura_u", "diagrama"):     # deformada
            dx = 10 * _suave(s)
            a = QPointF(a.x() + (dx if i > 0 else 0), a.y())
            b = QPointF(b.x() + (dx if i < 2 else 0), b.y())
        cor = QColor(cores[i + (1 if res else 0)]) if s > 0 else QColor("#78909c")
        if not res and s > 0:
            cor = QColor("#1e88e5")
        D._pen(p, cor.name(), 2.0 + 2.0 * _suave(s))
        p.drawLine(a, b)
    for q in (pts[0], pts[3]):                                       # apoios
        D._pen(p, "#455a64", 1.2)
        p.drawLine(QPointF(q.x() - 5, q.y() + 4), QPointF(q.x() + 5, q.y() + 4))


def desenhar(p, largura: int, altura: int, t: float, chave: str, icone, titulo: str):
    """Quadro da animação genérica (QPainter já com antialias). chave: "generico:<ícone>"."""
    chave = chave.split(":")[-1]
    f = fases(t)
    p.fillRect(QRectF(0, 0, largura, 24), QColor("#eceff1"))          # barrinha de ícones
    p.setPen(QPen(QColor("#cfd8dc"), 1))
    for k in range(5):
        if k != 1:
            p.drawRoundedRect(QRectF(8 + k * 26, 4, 16, 16), 3, 3)
    ic = QRectF(30, 2, 20, 20)
    if f["ate_icone"] >= 0.95:
        p.fillRect(ic.adjusted(-2, -2, 2, 2), QColor("#bbdefb"))
    if icone is not None and not icone.isNull():
        icone.paint(p, ic.toRect())
    else:
        p.drawRoundedRect(ic, 3, 3)
    mx, my, mw, mh = largura * 0.58, 46.0, largura * 0.32, altura - 70.0
    _modelo(p, mx, my, mw, mh, chave, max(f["aplicado"], 0.0))
    pw = largura * 0.44
    ok = QPointF(14 + pw - 30, 44)
    if f["painel"] > 0:
        x = -pw + (pw + 8) * _suave(f["painel"])
        caixa = QRectF(x, 30, pw, altura - 38)
        p.fillRect(caixa, QColor("#ffffff"))
        p.setPen(QPen(QColor("#90a4ae"), 1))
        p.drawRect(caixa)
        from interface.dica_texto import caber                     # título inteiro ou com "…", sem perder o começo
        tit, antes = caber(p, titulo, pw - 40)
        p.setPen(QColor("#263238"))
        p.drawText(QRectF(x + 4, 33, pw - 40, 16), Qt.AlignLeft | Qt.AlignVCenter, tit)
        p.setFont(antes)
        D._pen(p, "#43a047", 2.0)
        ok = QPointF(x + pw - 30, 44)
        p.drawLine(QPointF(ok.x() - 4, ok.y()), QPointF(ok.x() - 1, ok.y() + 3))
        p.drawLine(QPointF(ok.x() - 1, ok.y() + 3), QPointF(ok.x() + 5, ok.y() - 4))
        D._pen(p, "#e53935", 2.0)
        p.drawLine(QPointF(ok.x() + 11, ok.y() - 4), QPointF(ok.x() + 18, ok.y() + 3))
        p.drawLine(QPointF(ok.x() + 18, ok.y() - 4), QPointF(ok.x() + 11, ok.y() + 3))
        p.setPen(QPen(QColor("#cfd8dc"), 1))
        for k in range(3):
            p.drawRect(QRectF(x + 6, 56 + k * 18, pw - 14, 12))
    if f["aplicado"] > 0.3:
        D._txt(p, QPointF(mx - 6, altura - 8), "aplicado" if chave not in RESULTADOS else "resultado", "#2e7d32")
    ini, sobre_ic = QPointF(largura * 0.15, altura - 10), QPointF(40, 14)
    if f["ate_icone"] < 1:
        cur = _entre(ini, sobre_ic, f["ate_icone"])
    elif f["ate_ok"] < 0:
        cur = sobre_ic
    else:
        cur = _entre(sobre_ic, ok, f["ate_ok"])
    D.cursor(p, cur, f["clique1"] or f["clique2"])
    p.setPen(QPen(QColor("#b0bec5"), 1))
    p.drawRect(QRectF(0, 0, largura - 1, altura - 1))
