"""Cenas do balão da Mão francesa e do Pega viga (17/dez: a animação mostra o que a ferramenta gera, na ordem de
nucleo/mao_francesa.py e nucleo/pega_viga.py — não só o cursor clicando).

Mão francesa: clique na linha do braço → viga (feixe de 3 tubos), inclinada (escora, feixe), pendural, transversal no
ponto de carga e as abraçadeiras; no PropertyManager a Quantidade sobe de 1 para 3 e as mãos francesas repetidas
aparecem ao longo da torre, com a transversal atravessando todas.

Pega viga: clique na viga de aço → transversais embaixo da mesa de baixo, fileira de dentro (partida na alma),
grampos de viga nas pontas da mesa, longarinas ao longo da viga, montantes ao lado da mesa e as abraçadeiras."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_quadro import COR, ESBOCO, EXISTE, SELEC, Proj, alvo_recarregar, parte, seta_painel

# ---- Mão francesa --------------------------------------------------------------------------------------------------
_MF = Proj((34, 40), (28, 9), (40, 0), (0, -36))       # braço para a frente, repetições lado a lado
_L, _H, _XP, _XT, _DIST = 1.5, 1.5, 0.75, 1.4, 1.5          # braço, altura da inclinada, pendural, transversal
_PAINEL = (0.63, 0.02, 0.36)
_LEGENDA = QPointF(196, 126)
_SETA = seta_painel(*_PAINEL)
_REC = alvo_recarregar(*_PAINEL)                                 # Recarregar: aplica sem fechar o painel
_BRACO = (_MF(0.75).x() / 260, _MF(0.75).y() / 140)

MAO = Cena((("espera", 0.2), ("ir", *_BRACO), ("clique",), ("mostra", "sel", 0.2), ("ir", 0.93, 0.6, 0.35),
            ("mostra", "viga", 0.5), ("mostra", "inc", 0.6), ("mostra", "pend", 0.4), ("mostra", "trans", 0.4),
            ("mostra", "abr", 0.35), ("ir", *_SETA), ("clique",), ("mostra", "v2", 0.2), ("clique",),
            ("mostra", "v3", 0.2), ("ir", *_REC), ("clique",), ("mostra", "rec", 0.15), ("mostra", "q2", 0.6),
            ("mostra", "q3", 0.6)))


def _torre(q):
    """A torre que já existe (cinza): montantes onde as mãos se apoiam e as horizontais."""
    P = _MF
    for y in (0.0, _DIST, 2 * _DIST):
        for x in (0.0, -0.6):
            q.linha(P(x, y, 0.25), P(x, y, -1.75), EXISTE, 1.3)
    for z in (0.25, -0.7, -1.75):
        for x in (0.0, -0.6):
            q.linha(P(x, -0.25, z), P(x, 2 * _DIST + 0.25, z), EXISTE, 1.0)
        for y in (0.0, _DIST, 2 * _DIST):
            q.linha(P(-0.6, y, z), P(0, y, z), EXISTE, 1.0)


def _mao(q, y: float, s: float, abr: float, partes=None):
    """Uma mão francesa no plano y; s = progresso da mão inteira (repetição) ou partes = progressos de cada papel."""
    P, (sv, si, sp) = _MF, partes or (parte(s, 0, 3), parte(s, 1, 3), parte(s, 2, 3))
    vert = QPointF(0, 1)
    q.feixe(P(0, y, 0), P(_L, y, 0), 3, COR["viga"], 1.5, sv, 2.4, vert)
    q.feixe(P(0, y, -_H), P(_L, y, 0), 3, COR["diagonal"], 1.5, si, 2.4)
    q.linha(P(_XP, y, -_H * (1 - _XP / _L) - 0.08), P(_XP, y, 0.08), COR["pendural"], 1.8, sp)
    for k, (x, z) in enumerate(((0, 0), (0, -_H), (_XP, 0), (_XP, -_H * (1 - _XP / _L)))):
        q.ponto(P(x, y, z), r=2.6, s=parte(abr, k, 4))


def mao(q):
    """Quadro da Mão francesa."""
    e, P = q.e, _MF
    _torre(q)
    n = 1 + (e.s("q2") > 0) + (e.s("q3") > 0)
    v = 1 + e.tem("v2") + e.tem("v3")                               # valor no painel (antes de recarregar)
    for k, nome in ((2, "q3"), (1, "q2")):                          # as de trás primeiro
        if e.tem(nome):
            _mao(q, k * _DIST, e.s(nome), e.s(nome))
    yfim = 0.3 + _DIST * (e.s("q2") + e.s("q3"))                    # a transversal cresce com as repetições
    q.linha(P(_XT, -0.3, 0.05), P(_XT, yfim, 0.05), COR["transversal"], 2.2, e.s("trans"))
    if e.tem("abr"):
        for k in range(n):
            q.ponto(P(_XT, k * _DIST, 0.05), r=2.6, s=e.s("abr") if k == 0 else e.s(("q2", "q3")[k - 1]))
    if not e.tem("viga"):
        q.linha(P(0, 0, 0), P(_L, 0, 0), SELEC if e.tem("sel") else ESBOCO, 3.0 if e.tem("sel") else 1.6)
    _mao(q, 0.0, 1.0, e.s("abr"), (e.s("viga"), e.s("inc"), e.s("pend")))
    if e.cliques >= 1:
        q.painel(*_PAINEL[:2], "Quantidade", str(v), _PAINEL[2], destaque=e.tem("v2") and not e.tem("rec"))
        q.recarregar(*_PAINEL, aceso=e.tem("v2") and not e.tem("rec"), apertado=e.clicando and e.tem("v3"))
    q.rotulo([("viga", _LEGENDA, "viga: feixe de 3 tubos"), ("inc", _LEGENDA, "inclinada (escora)"),
              ("pend", _LEGENDA, "pendural"), ("trans", _LEGENDA, "transversal no ponto de carga"),
              ("abr", _LEGENDA, "abraçadeiras"), ("v2", _LEGENDA, "Quantidade 3: Recarregar acende"),
              ("q2", _LEGENDA, "repetidas ao longo da torre")])


# ---- Pega viga -----------------------------------------------------------------------------------------------------
_PV = Proj((76, 60), (24, -9), (66, 0), (0, -48))      # olhando ao longo da viga
_D, _BF, _TF, _TW, _PROJ, _R = 1.0, 0.8, 0.12, 0.08, 0.55, 0.07
_X0, _X1, _XS = -0.04, 2.75, (0.0, 1.2, 2.4)     # a 1ª estação fica na seção da frente                       # viga e estações (transversais)
_ZF = -_D / 2 - _R                                                # fileira de fora (embaixo da mesa de baixo)
_ZD = -_D / 2 + _TF + _R                                          # fileira de dentro (entre as mesas)
_ZL = _ZF - 2 * _R                                                # longarinas, por fora das transversais
_YL = _BF / 2 + _PROJ - 0.12
_YT = _BF / 2 + _PROJ
_ALMA = (_PV(1.0, 0.25, 0.5).x() / 260, _PV(1.0, 0.25, 0.5).y() / 140)   # mesa de cima

_PN_PV = (0.6, 0.56, 0.38)                                         # painel: Montantes

PEGA_VIGA = Cena((("espera", 0.2), ("ir", *_ALMA), ("clique",), ("mostra", "sel", 0.25),
                  ("mostra", "fora", 0.7), ("mostra", "dentro", 0.7), ("mostra", "grampo", 0.5),
                  ("mostra", "long", 0.6), ("mostra", "abr", 0.4), ("ir", *seta_painel(*_PN_PV)), ("clique",),
                  ("mostra", "lado", 0.2), ("ir", *alvo_recarregar(*_PN_PV)), ("clique",), ("mostra", "rec", 0.15),
                  ("mostra", "mont", 0.6), ("mostra", "abr2", 0.3)))


def _viga(q, sel: bool, secao: bool):
    """Perfil I já modelado, ao longo de x (para o fundo): mesas e alma; secao = só a seção na ponta da frente."""
    P = _PV
    cor, borda = ("#bbdefb", SELEC) if sel else ("#cfd8dc", "#78909c")
    for z0 in (() if secao else (-_D / 2, _D / 2 - _TF)):
        z1 = z0 + _TF
        q.poligono([P(_X0, -_BF / 2, z1), P(_X1, -_BF / 2, z1), P(_X1, _BF / 2, z1), P(_X0, _BF / 2, z1)],
                   cor, 235, borda, 1.0)
        q.poligono([P(_X0, _BF / 2, z0), P(_X1, _BF / 2, z0), P(_X1, _BF / 2, z1), P(_X0, _BF / 2, z1)],
                   cor, 255, borda, 1.0)
        if z0 < 0:                                                  # alma, por cima da mesa de baixo
            q.poligono([P(_X0, 0, z1), P(_X1, 0, z1), P(_X1, 0, _D / 2 - _TF), P(_X0, 0, _D / 2 - _TF)],
                       cor, 200, borda, 1.0)
    if not secao:
        return
    sec = [(-_BF / 2, -_D / 2), (_BF / 2, -_D / 2), (_BF / 2, -_D / 2 + _TF), (_TW / 2, -_D / 2 + _TF),
           (_TW / 2, _D / 2 - _TF), (_BF / 2, _D / 2 - _TF), (_BF / 2, _D / 2), (-_BF / 2, _D / 2),
           (-_BF / 2, _D / 2 - _TF), (-_TW / 2, _D / 2 - _TF), (-_TW / 2, -_D / 2 + _TF), (-_BF / 2, -_D / 2 + _TF)]
    q.poligono([P(_X0, y, z) for y, z in sec], "#64b5f6" if sel else "#90a4ae", 255, borda, 1.0)


def _estacao(q, i: int, x: float):
    """Tubos e grampos de uma estação (transversal) — fileira de fora, de dentro, grampos e montantes."""
    e, P = q.e, _PV
    q.linha(P(x, -_YT, _ZF), P(x, _YT, _ZF), COR["travessa"], 2.2, parte(e.s("fora"), i, 3))
    for sg in (-1, 1):
        q.linha(P(x, sg * (_TW / 2 + 0.06), _ZD), P(x, sg * _YT, _ZD), COR["travessa"], 2.0,
                parte(e.s("dentro"), i, 3))
        y = sg * (_BF / 2 + 0.09)
        q.linha(P(x + 0.12, y, _ZL - 0.3), P(x + 0.12, y, _ZD + 0.3), COR["montante"], 2.0, parte(e.s("mont"), i, 3))
        gr = parte(e.s("grampo"), i, 3)
        if gr > 0:                                                  # grampo: aperta a ponta da mesa
            a, b = P(x, sg * _BF / 2, -_D / 2 - 0.12), P(x, sg * _BF / 2, -_D / 2 + _TF + 0.12)
            q.linha(a, b, COR["grampo"], 3.4, gr)
        q.ponto(P(x, sg * _YL, _ZL + _R), s=e.s("abr"), r=2.4)
        q.ponto(P(x + 0.12, y, _ZF), s=e.s("abr2"), r=2.4)


def pega_viga(q):
    """Quadro do Pega viga."""
    e, P = q.e, _PV
    for sg in (-1, 1):
        q.linha(P(-0.3, sg * _YL, _ZL), P(_X1, sg * _YL, _ZL), COR["longarina"], 2.0, e.s("long"))
    for i in (2, 1):                                                # as de trás: a viga esconde o que fica atrás
        _estacao(q, i, _XS[i])
    _viga(q, e.tem("sel"), False)
    _viga(q, e.tem("sel"), True)
    _estacao(q, 0, _XS[0])                                          # a da frente, na seção: em cima e embaixo da mesa
    if e.tem("abr"):
        q.painel(*_PN_PV[:2], "Montantes", "dois lados da alma" if e.tem("lado") else "nenhum", _PN_PV[2],
                 destaque=e.tem("lado") and not e.tem("rec"))
        q.recarregar(*_PN_PV, aceso=e.tem("lado") and not e.tem("rec"), apertado=e.clicando and e.tem("lado"))
    leg = QPointF(70, 128)
    q.rotulo([("fora", leg, "transversais embaixo da mesa"), ("dentro", leg, "fileira de dentro (alma)"),
              ("grampo", leg, "grampos de viga"), ("long", leg, "longarinas ao longo da viga"),
              ("abr", leg, "abraçadeiras"), ("lado", leg, "campo mudou: Recarregar"),
              ("mont", leg, "montantes ao lado da mesa")])
