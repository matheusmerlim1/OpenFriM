"""Cenas do balão do Membro estrutural e das Combinações (17/dez: o roteiro antigo do Membro só engrossava a linha;
as Combinações caíam na animação genérica):

- Membro estrutural: com o perfil escolhido no PropertyManager, os cliques nas linhas do esboço — cada linha vira
  barra com o perfil de verdade (mesas e alma), uma depois da outra;
- Combinações: padrões de carga × fator — a combinação nova ganha os fatores linha a linha e o total aparece;
- Recarregar (Ctrl+B, botão de setas dos PropertyManagers): o campo muda, o botão acende e o clique aplica."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor

from interface.dica_cena import Cena
from interface.dica_quadro import ESBOCO, SELEC, alvo_recarregar, seta_painel

LEG = QPointF(130, 128)

# ---- Membro estrutural -----------------------------------------------------------------------------------------------
_LINHAS = ((0.14, 0.88, 0.14, 0.3), (0.14, 0.3, 0.64, 0.3), (0.64, 0.3, 0.64, 0.88))
MEMBRO = Cena((("espera", 0.2), ("ir", 0.14, 0.6), ("clique",), ("mostra", "b0", 0.35), ("ir", 0.4, 0.3), ("clique",),
               ("mostra", "b1", 0.35), ("ir", 0.64, 0.6), ("clique",), ("mostra", "b2", 0.35),
               ("ir", 0.9, 0.95, 0.4)))


def _perfil(q, a: QPointF, b: QPointF, s: float):
    """Perfil I visto de lado ao longo de a–b: alma (faixa) e as duas mesas (linhas grossas nas bordas)."""
    d = b - a
    L = (d.x() ** 2 + d.y() ** 2) ** 0.5 or 1.0
    n = QPointF(-d.y() / L, d.x() / L) * 6.0
    b = a + d * s
    q.poligono([a + n, b + n, b - n, a - n], "#90a4ae", 200)
    for k in (1, -1):
        q.linha(a + n * k, b + n * k, "#455a64", 2.4)


def membro(q):
    """Quadro do Membro estrutural."""
    e = q.e
    for i, (x0, y0, x1, y1) in enumerate(_LINHAS):
        s = e.s(f"b{i}")
        a, b = q.px(x0, y0), q.px(x1, y1)
        if s > 0:
            _perfil(q, a, b, s)
        q.linha(a, b, SELEC if s > 0 else ESBOCO, 1.4)
    q.painel(0.62, 0.04, "Perfil", "W250X38.5", 0.36, seta=False)
    q.rotulo([("b0", LEG, "a linha vira barra com o perfil"), ("b2", LEG, "uma barra por linha clicada")])


# ---- Combinações -----------------------------------------------------------------------------------------------------
_PADROES = (("PP (peso próprio)", "1,25"), ("SC (sobrecarga)", "1,50"), ("V (vento)", "0,84"))
COMBINACAO = Cena((("espera", 0.3), ("ir", 0.82, 0.3), ("clique",), ("mostra", "f0", 0.4), ("ir", 0.82, 0.48),
                   ("clique",), ("mostra", "f1", 0.4), ("ir", 0.82, 0.66), ("clique",), ("mostra", "f2", 0.4),
                   ("mostra", "total", 0.4)))


def combinacao(q):
    """Quadro das Combinações: padrões × fatores."""
    e = q.e
    x0, x1 = 0.06 * q.W, 0.94 * q.W
    q.texto(QPointF(x0, 0.12 * q.H), "Combinação C1", "#37474f", alinh="e", fundo=False, negrito=True)
    q.linha(QPointF(x0, 0.2 * q.H), QPointF(x1, 0.2 * q.H), "#b0bec5", 1.0)
    for k, (nome, fator) in enumerate(_PADROES):
        y = (0.3 + 0.18 * k) * q.H
        q.texto(QPointF(x0, y), nome, "#37474f", alinh="e", fundo=False)
        q.p.fillRect(QRectF(0.72 * q.W, y - 8, 0.2 * q.W, 16), QColor("#fff59d" if e.tem(f"f{k}") else "#eceff1"))
        if e.tem(f"f{k}"):
            q.texto(QPointF(0.82 * q.W, y), "× " + fator, "#0d47a1", fundo=False)
            q.n += 1
    if e.tem("total"):
        q.texto(QPointF(q.W / 2, 0.88 * q.H), "C1 = 1,25 PP + 1,50 SC + 0,84 V", "#2e7d32", negrito=True)


# ---- Recarregar (Ctrl+B) ---------------------------------------------------------------------------------------------
_PN_RE = (0.6, 0.04, 0.38)
_XR = (0.08, 0.3, 0.52)
RECARREGAR = Cena((("espera", 0.3), ("ir", *seta_painel(*_PN_RE)), ("clique",), ("mostra", "campo", 0.3),
                   ("ir", *alvo_recarregar(*_PN_RE)), ("clique",), ("mostra", "rec", 0.15), ("mostra", "nivel", 0.8)))


def recarregar(q):
    """Quadro do Recarregar: o campo muda (Altura 1,8 → 2,7 m), o botão acende, o clique aplica no modelo — o
    nível novo aparece com o painel ainda aberto (como o Reconstruir do SOLIDWORKS)."""
    e = q.e
    ys = [0.88, 0.6, 0.32]
    s = e.s("nivel")
    for x in _XR:                                                   # montantes crescem até o nível novo
        q.linha(q.px(x, ys[0]), q.px(x, ys[-1] - 0.28 * s), "#455a64", 2.0)
    for k, y in enumerate(ys + [0.04]):
        for j in range(2):
            q.linha(q.px(_XR[j], y), q.px(_XR[j + 1], y), "#1e88e5", 2.0, 1.0 if k < 3 else s)
    q.painel(*_PN_RE[:2], "Altura", "2 700 mm" if e.tem("campo") else "1 800 mm", _PN_RE[2],
             destaque=e.tem("campo") and not e.tem("rec"))
    q.recarregar(*_PN_RE, aceso=e.tem("campo") and not e.tem("rec"), apertado=e.clicando and e.tem("campo"))
    q.rotulo([("campo", LEG, "campo mudou: Recarregar acende"), ("rec", LEG, "aplicado, painel continua aberto")])
