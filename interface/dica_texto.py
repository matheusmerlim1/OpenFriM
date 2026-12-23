"""Texto que nunca sai cortado nos desenhos dos balões animados (23/dez: o título "Meus perfis…" aparecia como
"s perfis…" — a caixa de 80 px era centrada perto da borda e o começo ficava fora da área).

caixa_dentro(p, q, s): caixa do tamanho do texto, empurrada para dentro da área do pintor; se o texto é mais largo
que a área, a fonte diminui (até 4 pt). caber(p, s, largura): fonte que faz s caber em `largura` px e, se nem assim,
o texto encurtado com "…" (QFontMetrics.elidedText) — para células de tabela e títulos de janelinha."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont

MIN_PT = 4.0


def _area(p) -> tuple[float, float]:
    d = p.device()
    try:
        return float(d.width()), float(d.height())
    except (AttributeError, RuntimeError):
        return 1e6, 1e6


def encolher(p, s: str, largura: float) -> QFont:
    """Diminui a fonte do pintor até s caber em `largura` px (mínimo MIN_PT). Devolve a fonte de antes."""
    antes = QFont(p.font())
    f = QFont(antes)
    while p.fontMetrics().horizontalAdvance(s) > largura and f.pointSizeF() > MIN_PT:
        f.setPointSizeF(f.pointSizeF() - 0.5)
        p.setFont(f)
    return antes


def caber(p, s: str, largura: float) -> tuple[str, QFont]:
    """(texto que cabe em `largura` px, fonte de antes). Encolhe a fonte; se ainda não cabe, encurta com "…"."""
    antes = encolher(p, s, largura)
    fm = p.fontMetrics()
    if fm.horizontalAdvance(s) > largura:
        s = fm.elidedText(s, Qt.ElideRight, int(largura))
    return s, antes


def caixa_dentro(p, q, s: str, alinh: str = "c", dy: float = -10.0) -> tuple[QRectF, QFont]:
    """(caixa do texto, fonte de antes): centrada em q (ou começando em q.x, alinh "e"), dentro da área do pintor.
    A fonte do pintor fica a que cabe; quem chama restaura com p.setFont(fonte de antes)."""
    W, H = _area(p)
    antes = encolher(p, s, W - 4.0)
    fm = p.fontMetrics()
    w, h = fm.horizontalAdvance(s) + 4.0, float(fm.height())
    x = q.x() - w / 2 if alinh == "c" else q.x()
    x = min(max(x, 1.0), W - 1.0 - w)
    y = min(max(q.y() + dy - h / 2, 1.0), H - 1.0 - h)
    return QRectF(x, y, w, h), antes
