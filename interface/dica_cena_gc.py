"""Cena do balão do botão Guarda-corpo (22/dez), na ordem em que nucleo/guarda_corpo.py gera: clique na linha do piso
(aqui em L) → postes com vão máximo (nas pontas e no canto), corrimão no topo, travessa na meia altura e rodapé;
depois a altura muda no painel, Recarregar, e o guarda-corpo sobe."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_quadro import COR, ESBOCO, SELEC, Proj, alvo_recarregar, parte, seta_painel

LEG = QPointF(200, 128)
_GC = Proj((30, 100), (34, 6), (18, -12), (0, -46))
_LIN = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0))                   # linha do piso em L
_POSTES = ((0.0, 0.0), (1.333, 0.0), (2.667, 0.0), (4.0, 0.0), (4.0, 1.5), (4.0, 3.0))
_PN = (0.58, 0.02, 0.38)


def _px(*xyz):
    q = _GC(*xyz)
    return q.x() / 260, q.y() / 140


GUARDA_CORPO = Cena((("espera", 0.2), ("ir", *_px(2.0, 0.0, 0.0)), ("clique",), ("mostra", "sel", 0.25),
                     ("mostra", "poste", 0.7), ("mostra", "corr", 0.6), ("mostra", "trav", 0.5),
                     ("mostra", "rod", 0.5), ("espera", 0.3), ("ir", *seta_painel(*_PN)), ("clique",),
                     ("mostra", "campo", 0.2), ("ir", *alvo_recarregar(*_PN)), ("clique",), ("mostra", "alto", 0.6)))


def guarda_corpo(q):
    """Quadro do guarda-corpo sobre a linha em L."""
    e, P = q.e, _GC
    H = 1.0 + 0.25 * e.s("alto")
    lados = list(zip(_LIN[:-1], _LIN[1:]))
    for a, b in lados:
        q.linha(P(*a, 0), P(*b, 0), SELEC if e.tem("sel") else ESBOCO, 3.0 if e.tem("sel") else 1.6)
    for k, (s, t) in enumerate(_POSTES):
        q.linha(P(s, t, 0), P(s, t, H), COR["montante"], 2.0, parte(e.s("poste"), k, len(_POSTES)))
    vaos = list(zip(_POSTES[:-1], _POSTES[1:]))
    for nome, h, cor, w in (("corr", H, COR["longarina"], 2.2), ("trav", H / 2, COR["travessa"], 1.6),
                            ("rod", 0.12, COR["diagonal"], 2.0)):
        for k, (a, b) in enumerate(vaos):
            q.linha(P(*a, h), P(*b, h), cor, w, parte(e.s(nome), k, len(vaos)))
    if e.tem("rod"):
        q.painel(*_PN[:2], "Altura", "1250" if e.tem("campo") else "1100", _PN[2],
                 destaque=e.tem("campo") and not e.tem("alto"))
        q.recarregar(*_PN, aceso=e.tem("campo") and not e.tem("alto"), apertado=e.clicando and e.tem("campo"))
    q.rotulo([("poste", LEG, "postes: vão ≤ máximo"), ("corr", LEG, "corrimão no topo"),
              ("trav", LEG, "travessa na meia altura"), ("rod", LEG, "rodapé"), ("campo", LEG, "altura mudou"),
              ("alto", LEG, "Recarregar: sobe")])
