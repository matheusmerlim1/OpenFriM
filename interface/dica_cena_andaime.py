"""Cenas do balão das ferramentas que geram andaime/torre a partir do esboço (17/dez), na ordem em que o núcleo gera:

- Andaime (nucleo/andaime.py): clique numa linha do retângulo em planta → montantes em cada vão, longarinas e
  travessas nível a nível, diagonais nas faces e abraçadeiras; depois a Forma muda para "Em volta de um objeto"
  (nucleo/andaime_envolve.py): montantes em volta do pilar, anéis a cada passo e diagonais nas faces;
- Torre (nucleo/trelica3d.py): pilares nos cantos do contorno, horizontais por nível e diagonais em X nas faces;
- Plataforma (nucleo/andaime_plataforma.py): contorno FECHADO qualquer (aqui em L) → montantes nos cantos e lados,
  longarinas (no pé e na plataforma), travessas no espaçamento, guarda-corpo e diagonais nas faces externas;
- Treliça: a linha vira treliça de 3 tubos (banzos, montantes em triângulo, diagonais);
- Contraventamento: duas linhas clicadas → horizontais e diagonais em X entre elas."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_quadro import COR, ESBOCO, EXISTE, SELEC, Proj, alvo_recarregar, parte, seta_painel

LEG = QPointF(200, 128)


def _px(P, *xyz):
    q = P(*xyz)
    return q.x() / 260, q.y() / 140


# ---- Andaime (retângulo) e Em volta de um objeto ---------------------------------------------------------------------
_AN = Proj((14, 112), (34, 5), (20, -12), (0, -27))
_SC, _TL, _NIV = (0.0, 1.0, 2.0, 3.0), (0.0, 1.0), (0.0, 0.9, 1.8, 2.7)
_PN_AN = (0.55, 0.02, 0.43)

ANDAIME = Cena((("espera", 0.2), ("ir", *_px(_AN, 1.5, 0, 0)), ("clique",), ("mostra", "sel", 0.2),
                ("mostra", "mont", 0.5), ("mostra", "n1", 0.35), ("mostra", "n2", 0.35), ("mostra", "n3", 0.35),
                ("mostra", "diag", 0.5), ("mostra", "abr", 0.3), ("espera", 0.4),
                ("ir", *seta_painel(*_PN_AN)), ("clique",), ("mostra", "campo", 0.2),
                ("ir", *alvo_recarregar(*_PN_AN)), ("clique",), ("mostra", "forma", 0.15),
                ("mostra", "env_m", 0.5), ("mostra", "env_a", 0.7), ("mostra", "env_d", 0.5)))


def _retangulo(q, P, s_, t_, sel):
    cor, w = (SELEC, 3.0) if sel else (ESBOCO, 1.6)
    c = [(s_[0], t_[0]), (s_[-1], t_[0]), (s_[-1], t_[-1]), (s_[0], t_[-1]), (s_[0], t_[0])]
    for a, b in zip(c, c[1:]):
        q.linha(P(*a, 0), P(*b, 0), cor, w)


def _grade(q):
    e, P = q.e, _AN
    if not e.tem("mont"):
        _retangulo(q, P, _SC, _TL, e.tem("sel"))
    for t in reversed(_TL):
        for s in _SC:
            q.linha(P(s, t, 0), P(s, t, _NIV[-1]), COR["montante"], 1.8, e.s("mont"))
    for k, nome in enumerate(("n1", "n1", "n2", "n3")):            # pé (longarinas e travessas no pé) e níveis
        z, sv = _NIV[k], e.s(nome)
        for t in _TL:
            q.linha(P(0, t, z), P(3, t, z), COR["longarina"], 1.8, sv)
        for s in _SC:
            q.linha(P(s, 0, z), P(s, 1, z), COR["travessa"], 1.8, sv)
    for k in range(3):                                          # zigue-zague nas faces externas (frente e lados)
        z0, z1 = _NIV[k], _NIV[k + 1]
        a, b = (0, 1) if k % 2 == 0 else (1, 0)
        q.linha(P(_SC[a], 0, z0), P(_SC[b], 0, z1), COR["diagonal"], 1.6, parte(e.s("diag"), k, 3))
        q.linha(P(3, _TL[a], z0), P(3, _TL[b], z1), COR["diagonal"], 1.6, parte(e.s("diag"), k, 3))
    for z in _NIV[1:]:
        for s in _SC:
            q.ponto(P(s, 0, z), r=2.2, s=e.s("abr"))
    q.rotulo([("mont", LEG, "montantes em cada vão"), ("n1", LEG, "longarinas e travessas"),
              ("n3", LEG, "nível a nível"), ("diag", LEG, "diagonais nas faces"), ("abr", LEG, "abraçadeiras")])


def _envolve(q):
    """Torre de 4 montantes em volta de um pilar: anéis (um tubo por face, pontas sobrando) e diagonais."""
    e, P = q.e, _AN
    c, r, H = (1.5, 0.5), 0.55, 3.0
    q.poligono([P(c[0] - 0.2, c[1], 0), P(c[0] + 0.2, c[1], 0), P(c[0] + 0.2, c[1], H + 0.3),
                P(c[0] - 0.2, c[1], H + 0.3)], "#b0bec5", 255, "#78909c")
    cant = [(c[0] - r, c[1] - r), (c[0] + r, c[1] - r), (c[0] + r, c[1] + r), (c[0] - r, c[1] + r)]
    for s, t in (cant[3], cant[2], cant[0], cant[1]):
        q.linha(P(s, t, 0), P(s, t, H), COR["montante"], 1.8, e.s("env_m"))
    niv = (0.3, 1.2, 2.1, 3.0)
    for k, z in enumerate(niv):
        sv = parte(e.s("env_a"), k, 4)
        for i in range(4):
            a, b = cant[i], cant[(i + 1) % 4]
            d = ((b[0] - a[0]) * 0.18, (b[1] - a[1]) * 0.18)             # pontas sobrando além do canto
            q.linha(P(a[0] - d[0], a[1] - d[1], z), P(b[0] + d[0], b[1] + d[1], z), COR["longarina"], 1.8, sv)
    for k in range(3):
        for i in (0, 1):
            a, b = cant[i], cant[i + 1]
            ab = (a, b) if k % 2 == 0 else (b, a)
            q.linha(P(*ab[0], niv[k]), P(*ab[1], niv[k + 1]), COR["diagonal"], 1.6, parte(e.s("env_d"), k, 3))
    q.rotulo([("env_m", LEG, "montantes em volta do pilar"), ("env_a", LEG, "anéis a cada passo"),
              ("env_d", LEG, "diagonais nas faces")])


def andaime(q):
    """Quadro do Andaime (retângulo; depois a forma Em volta de um objeto)."""
    e = q.e
    _envolve(q) if e.tem("forma") else _grade(q)
    if e.cliques >= 1:
        q.painel(*_PN_AN[:2], "Forma", "Em volta de um objeto" if e.tem("campo") else "Retângulo em planta",
                 _PN_AN[2], destaque=e.tem("campo") and not e.tem("forma"))
        q.recarregar(*_PN_AN, aceso=e.tem("campo") and not e.tem("forma"), apertado=e.clicando and e.tem("campo"))


# ---- Torre -----------------------------------------------------------------------------------------------------------
_TO = Proj((70, 118), (40, 8), (24, -14), (0, -28))
_TN = (0.0, 0.8, 1.6, 2.4, 3.2)

TORRE = Cena((("espera", 0.2), ("ir", *_px(_TO, 0, 0.6, 0)), ("clique",), ("mostra", "sel", 0.2),
              ("mostra", "pil", 0.6), ("mostra", "hor", 1.0), ("mostra", "diag", 1.0)))


def torre(q):
    """Quadro da Torre: o contorno em planta sobe — pilares, horizontais por nível, diagonais em X."""
    e, P = q.e, _TO
    if not e.tem("pil"):
        _retangulo(q, P, (0.0, 1.2), (0.0, 1.2), e.tem("sel"))
    cant = ((0, 1.2), (1.2, 1.2), (0, 0), (1.2, 0))
    for s, t in cant:
        q.linha(P(s, t, 0), P(s, t, _TN[-1]), COR["montante"], 2.2, e.s("pil"))
    for k, z in enumerate(_TN[1:]):
        sv = parte(e.s("hor"), k, 4)
        for a, b in (((0, 0), (1.2, 0)), ((1.2, 0), (1.2, 1.2)), ((1.2, 1.2), (0, 1.2)), ((0, 1.2), (0, 0))):
            q.linha(P(*a, z), P(*b, z), COR["longarina"], 1.6, sv)
    for k in range(4):
        sv = parte(e.s("diag"), k, 4)
        for a, b in (((0, 0), (1.2, 0)), ((1.2, 0), (1.2, 1.2))):     # X nas faces à vista
            q.linha(P(*a, _TN[k]), P(*b, _TN[k + 1]), COR["diagonal"], 1.4, sv)
            q.linha(P(*b, _TN[k]), P(*a, _TN[k + 1]), COR["diagonal"], 1.4, sv)
    q.rotulo([("pil", LEG, "pilares nos cantos"), ("hor", LEG, "horizontais por nível"),
              ("diag", LEG, "diagonais em X nas faces")])


# ---- Plataforma ------------------------------------------------------------------------------------------------------
_PL = Proj((30, 92), (30, 7), (17, -11), (0, -26))
_CONT = ((0, 0), (4, 0), (4, 1.5), (2, 1.5), (2, 3), (0, 3))
_HP, _GC = 1.2, 0.6

_PN_PL = (0.66, 0.02, 0.32)                                    # painel: Guarda-corpo

PLATAFORMA = Cena((("espera", 0.2), ("ir", *_px(_PL, 0, 2.2, 0)), ("clique",), ("mostra", "sel", 0.25),
                   ("mostra", "mont", 0.6), ("mostra", "long", 0.6), ("mostra", "trav", 0.8), ("mostra", "diag", 0.5),
                   ("mostra", "abr", 0.3), ("ir", *seta_painel(*_PN_PL)), ("clique",), ("mostra", "campo", 0.2),
                   ("ir", *alvo_recarregar(*_PN_PL)), ("clique",), ("mostra", "rec", 0.15), ("mostra", "gc", 0.7)))


def plataforma(q):
    """Quadro da Plataforma sobre um contorno fechado em L."""
    e, P = q.e, _PL
    lados = list(zip(_CONT, _CONT[1:] + _CONT[:1]))
    if e.tem("sel") and not e.tem("trav"):
        q.poligono([P(s, t, 0) for s, t in _CONT], "#90caf9", 70)
    if not e.tem("mont"):
        for a, b in lados:
            q.linha(P(*a, 0), P(*b, 0), SELEC if e.tem("sel") else ESBOCO, 3.0 if e.tem("sel") else 1.6)
    mont = list(_CONT) + [(2, 0), (0, 1.5)]
    for s, t in sorted(mont, key=lambda m: -m[1]):
        q.linha(P(s, t, 0), P(s, t, _HP + _GC * e.s("gc")), COR["montante"], 1.8, e.s("mont"))
    for z in (0.0, _HP):
        for t, s0, s1 in ((0, 0, 4), (1.5, 0, 4), (3, 0, 2)):
            q.linha(P(s0, t, z), P(s1, t, z), COR["longarina"], 1.8, e.s("long"))
    for k in range(9):                                          # travessas a cada 0,5, pontas sobrando
        s = k * 0.5
        t1 = 3.1 if s <= 2 else 1.6
        q.linha(P(s, -0.1, _HP), P(s, t1, _HP), COR["travessa"], 1.5, parte(e.s("trav"), k, 9))
    for z in (_HP + _GC / 2, _HP + _GC):
        for a, b in lados:
            q.linha(P(*a, z), P(*b, z), "#5c6bc0", 1.4, e.s("gc"))
    for k, (a, b) in enumerate(((_CONT[0], (2, 0)), ((2, 0), _CONT[1]), (_CONT[1], _CONT[2]))):
        q.linha(P(*a, 0), P(*b, _HP), COR["diagonal"], 1.5, parte(e.s("diag"), k, 3))
    for s, t in mont:
        q.ponto(P(s, t, _HP), r=2.2, s=e.s("abr"))
    if e.tem("abr"):
        q.painel(*_PN_PL[:2], "Guarda-corpo", "com" if e.tem("campo") else "sem", _PN_PL[2],
                 destaque=e.tem("campo") and not e.tem("rec"))
        q.recarregar(*_PN_PL, aceso=e.tem("campo") and not e.tem("rec"), apertado=e.clicando and e.tem("campo"))
    q.rotulo([("mont", LEG, "montantes nos cantos e lados"), ("long", LEG, "longarinas (pé e plataforma)"),
              ("trav", LEG, "travessas no espaçamento"), ("diag", LEG, "diagonais nas faces"),
              ("abr", LEG, "abraçadeiras"), ("campo", LEG, "campo mudou: Recarregar"),
              ("gc", LEG, "guarda-corpo nos lados")])


# ---- Treliça ---------------------------------------------------------------------------------------------------------
_TR = Proj((22, 92), (52, 4), (30, -14), (0, -44))
_SEC = ((0.0, 0.0), (0.5, 0.0), (0.25, 0.55))                  # 3 tubos: triângulo (y, z)
_PAIN = 6

_SEC4 = ((0.0, 0.0), (0.5, 0.0), (0.5, 0.5), (0.0, 0.5))      # 4 tubos: retângulo
_PN_TR = (0.62, 0.02, 0.36)

TRELICA = Cena((("espera", 0.2), ("ir", *_px(_TR, 2.0, 0, 0)), ("clique",), ("mostra", "sel", 0.2),
                ("mostra", "banzo", 0.5), ("mostra", "mont", 0.7), ("mostra", "diag", 0.7),
                ("ir", *seta_painel(*_PN_TR)), ("clique",), ("mostra", "campo", 0.2),
                ("ir", *alvo_recarregar(*_PN_TR)), ("clique",), ("mostra", "rec", 0.15), ("mostra", "novo", 0.9)))


def trelica(q):
    """Quadro da Treliça de 3 tubos (triângulo) ao longo da linha do esboço."""
    e, P, L = q.e, _TR, 4.0
    if not e.tem("banzo"):
        q.linha(P(0, 0, 0), P(L, 0, 0), SELEC if e.tem("sel") else ESBOCO, 3.0 if e.tem("sel") else 1.6)
    sec, sb, sm, sd = (_SEC4, *(parte(e.s("novo"), k, 3) for k in range(3))) if e.tem("rec") else \
        (_SEC, e.s("banzo"), e.s("mont"), e.s("diag"))
    for y, z in sorted(sec, key=lambda c: -c[0]):
        q.linha(P(0, y, z), P(L, y, z), COR["viga"], 2.2, sb)
    for i in range(_PAIN + 1):
        x, sv = L * i / _PAIN, parte(sm, i, _PAIN + 1)
        for a, b in zip(sec, sec[1:] + sec[:1]):
            q.linha(P(x, *a), P(x, *b), COR["montante"], 1.3, sv)
    for i in range(_PAIN):
        x0, x1, sv = L * i / _PAIN, L * (i + 1) / _PAIN, parte(sd, i, _PAIN)
        for a, b in zip(sec, sec[1:] + sec[:1]):
            q.linha(P(x0, *a), P(x1, *b), COR["diagonal"], 1.2, sv)
    if e.cliques >= 1:
        q.painel(*_PN_TR[:2], "Tubos na seção", "4 (retângulo)" if e.tem("campo") else "3 (triângulo)", _PN_TR[2],
                 destaque=e.tem("campo") and not e.tem("rec"))
        q.recarregar(*_PN_TR, aceso=e.tem("campo") and not e.tem("rec"), apertado=e.clicando and e.tem("campo"))
    q.rotulo([("banzo", LEG, "3 banzos"), ("mont", LEG, "montantes em cada painel"), ("diag", LEG, "diagonais"),
              ("campo", LEG, "campo mudou: Recarregar"), ("novo", LEG, "refeita com 4 tubos")])


# ---- Contraventamento ------------------------------------------------------------------------------------------------
_CX, _CY = (0.25, 0.72), (0.1, 0.86)

CONTRAV = Cena((("espera", 0.2), ("ir", _CX[0], 0.45), ("clique",), ("mostra", "s1", 0.2), ("ir", _CX[1], 0.55),
                ("clique",), ("mostra", "s2", 0.2), ("mostra", "hor", 0.8), ("mostra", "diag", 0.9)))


def contrav(q):
    """Quadro do Contraventamento entre duas linhas (pilares)."""
    e = q.e
    for x, nome in zip(_CX, ("s1", "s2")):
        q.linha(q.px(x, _CY[0]), q.px(x, _CY[1]), SELEC if e.tem(nome) else EXISTE, 3.4 if e.tem(nome) else 2.6)
    n = 4
    ys = [_CY[1] - (_CY[1] - _CY[0]) * k / n for k in range(n + 1)]
    for k, y in enumerate(ys):
        q.linha(q.px(_CX[0], y), q.px(_CX[1], y), COR["longarina"], 1.8, parte(e.s("hor"), k, n + 1))
    for k in range(n):
        sv = parte(e.s("diag"), k, n)
        q.linha(q.px(_CX[0], ys[k]), q.px(_CX[1], ys[k + 1]), COR["diagonal"], 1.5, sv)
        q.linha(q.px(_CX[1], ys[k]), q.px(_CX[0], ys[k + 1]), COR["diagonal"], 1.5, sv)
    q.rotulo([("s1", QPointF(130, 128), "1ª linha"), ("s2", QPointF(130, 128), "2ª linha"),
              ("hor", QPointF(130, 128), "horizontais"), ("diag", QPointF(130, 128), "diagonais em X")])
