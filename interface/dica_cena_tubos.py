"""Cenas do balão da edição tubo a tubo e do Cabo (17/dez), como as ferramentas fazem (interface/esboco/acoes_tubos.py,
interface/janela/abrac_editar.py):

- Ajustar tubo: clique no tubo e, no PropertyManager, Tubos juntos 1 → 3: o tubo vira um feixe de 3;
- Remover tubo: o tubo sob o mouse fica vermelho; o clique tira o tubo e as abraçadeiras dele;
- Incluir tubo: clique no meio de uma barra e no meio de outra → o tubo novo liga os dois, com abraçadeiras;
- Cabo: a linha clicada vira cabo — tracionado trabalha; comprimido fica frouxo (sai do cálculo);
- Verificar abraçadeiras: todas as abraçadeiras aparecem (bolinhas, com a contagem); clique numa remove; clique em
  dois tubos que se cruzam adiciona uma no cruzamento;
- Tubo de andaime: linhas do esboço clicadas, Tubos na linha 1 → 2 e ✓: as linhas viram feixes de tubo;
- Ligar tubos do andaime nas abraçadeiras: tubos soltos lado a lado ganham nó no eixo e abraçadeira em cada encontro."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_quadro import COR, ESBOCO, EXISTE, SELEC, alvo_recarregar, seta_painel

LEG = QPointF(196, 128)
_PN = (0.62, 0.06, 0.36)


def _quadro_andaime(q, xs, ys, cor=EXISTE, w=2.0, pular=()):
    """Pórtico de andaime em elevação: montantes em xs, longarinas em ys (0–1); pular = longarinas que a cena
    desenha à parte ((i, j): nível i, vão j)."""
    for x in xs:
        q.linha(q.px(x, ys[0]), q.px(x, ys[-1]), cor, w)
    for i, y in enumerate(ys):
        for j in range(len(xs) - 1):
            if (i, j) not in pular:
                q.linha(q.px(xs[j], y), q.px(xs[j + 1], y), cor, w)


# ---- Ajustar tubo ----------------------------------------------------------------------------------------------------
TUBO = Cena((("espera", 0.2), ("ir", 0.35, 0.5), ("clique",), ("mostra", "sel", 0.25), ("ir", *seta_painel(*_PN)),
             ("clique",), ("mostra", "n2", 0.2), ("clique",), ("mostra", "n3", 0.2), ("ir", *alvo_recarregar(*_PN)),
             ("clique",), ("mostra", "rec", 0.5)))


def tubo(q):
    """Quadro do Ajustar tubo."""
    e = q.e
    xs, ys = (0.12, 0.55), (0.88, 0.5, 0.14)
    _quadro_andaime(q, xs, ys, pular={(1, 0)})
    v = 1 + (e.s("n2") > 0) + (e.s("n3") > 0)                     # no painel
    n = v if e.tem("rec") else 1                                    # no modelo: só depois de Recarregar
    cor = SELEC if e.tem("sel") else EXISTE
    q.feixe(q.px(xs[0], ys[1]), q.px(xs[1], ys[1]), n, cor if n == 1 else COR["longarina"], 2.0, 1.0, 4.0)
    if e.cliques >= 1:
        q.painel(*_PN[:2], "Tubos juntos", str(v), _PN[2], destaque=e.tem("n2") and not e.tem("rec"))
        q.recarregar(*_PN, aceso=e.tem("n2") and not e.tem("rec"), apertado=e.clicando and e.tem("n3"))
        c = QPointF(q.px(0.8, 0.72))                               # seção do feixe: n círculos
        q._pen(COR["longarina"], 1.6)
        for k in range(n):
            q.p.drawEllipse(c + QPointF((k - (n - 1) / 2) * 10, 0), 4.5, 4.5)
    q.rotulo([("sel", LEG, "tubo escolhido"), ("n2", LEG, "campo mudou: Recarregar"), ("rec", LEG, "feixe de 3 tubos")])


# ---- Remover tubo ----------------------------------------------------------------------------------------------------
REMOVER = Cena((("espera", 0.2), ("ir", 0.62, 0.52), ("mostra", "passa", 0.6), ("clique",), ("mostra", "sai", 0.6)))


def remover_tubo(q):
    """Quadro do Remover tubo."""
    e = q.e
    xs, ys = (0.15, 0.45, 0.78), (0.88, 0.5, 0.12)
    _quadro_andaime(q, xs, ys)
    a, b = q.px(xs[1], ys[0]), q.px(xs[2], ys[1])
    q.linha(q.px(xs[0], ys[1]), q.px(xs[1], ys[2]), COR["diagonal"], 2.0)
    if e.tem("sai"):
        q.linha(a, b, EXISTE, 1.0, tracejado=True, alfa=160)
        q.linha(a, b, "#e53935", 2.6, alfa=int(255 * (1 - e.s("sai"))))
    else:
        q.linha(a, b, "#e53935" if e.tem("passa") else COR["diagonal"], 3.4 if e.tem("passa") else 2.0)
    for c in (a, b):                                              # as abraçadeiras do tubo saem junto
        q.ponto(c, r=3.0, s=1.0 - e.s("sai"))
    for c in (q.px(xs[0], ys[1]), q.px(xs[1], ys[2])):
        q.ponto(c, r=3.0)
    q.rotulo([("passa", LEG, "tubo sob o mouse"), ("sai", LEG, "removido (fica fora ao refazer)")])


# ---- Incluir tubo ----------------------------------------------------------------------------------------------------
_XI, _YI = (0.15, 0.75), (0.22, 0.82)
INCLUIR = Cena((("espera", 0.2), ("ir", 0.45, _YI[0]), ("clique",), ("mostra", "p1", 0.25), ("ir", 0.45, _YI[1]),
                ("clique",), ("mostra", "p2", 0.25), ("mostra", "novo", 0.6), ("mostra", "abr", 0.3)))


def incluir_tubo(q):
    """Quadro do Incluir tubo."""
    e = q.e
    _quadro_andaime(q, _XI, _YI)
    a, b = q.px(0.45, _YI[0]), q.px(0.45, _YI[1])
    for nome, c in (("p1", a), ("p2", b)):
        if e.tem(nome):                                           # meio da barra: a barra é dividida ali
            q.ponto(c, COR["novo"], 3.6)
    q.linha(a, b, COR["novo"], 3.0, e.s("novo"))
    for c in (a, b):
        q.ponto(c, r=3.0, s=e.s("abr"))
    q.rotulo([("p1", LEG, "meio da 1ª barra"), ("p2", LEG, "meio da 2ª barra"), ("novo", LEG, "tubo novo"),
              ("abr", LEG, "com abraçadeiras")])


# ---- Cabo ------------------------------------------------------------------------------------------------------------
_MA, _PO = (0.2, 0.1), (0.78, 0.55)                               # topo do mastro, ponta da lança
CABO = Cena((("espera", 0.2), ("ir", 0.5, 0.33), ("clique",), ("mostra", "cabo", 0.4), ("mostra", "tracao", 0.7),
             ("espera", 0.4), ("mostra", "frouxo", 0.7)))


def cabo(q):
    """Quadro do Cabo (só tração)."""
    e = q.e
    q.linha(q.px(0.2, 0.92), q.px(*_MA), EXISTE, 3.0)
    q.linha(q.px(0.2, 0.55), q.px(*_PO), EXISTE, 3.0)
    a, b = q.px(*_MA), q.px(*_PO)
    sobe = e.tem("frouxo")
    if not e.tem("cabo"):
        q.linha(a, b, ESBOCO, 1.6)
    elif sobe:                                                    # comprimido: frouxo (curva tracejada)
        q._pen(COR["cabo"], 1.6, True)
        from PySide6.QtGui import QPainterPath
        cam = QPainterPath(a)
        cam.quadTo((a + b) / 2 + QPointF(6, 16 * e.s("frouxo")), b)
        q.p.drawPath(cam)
        q.n += 1
    else:
        q.linha(a, b, COR["cabo"], 2.0 + 1.2 * e.s("tracao"))
    if e.tem("tracao"):
        y0, y1 = (0.92, 0.66) if sobe else (0.6, 0.86)
        q.seta(q.px(_PO[0], y0), q.px(_PO[0], y1), COR["carga"], 2.0, e.s("frouxo") if sobe else e.s("tracao"))
    q.rotulo([("cabo", LEG, "cabo: só tração"), ("tracao", LEG, "tracionado: trabalha"),
              ("frouxo", LEG, "comprimido: frouxo, sai")])


# ---- Verificar abraçadeiras ------------------------------------------------------------------------------------------
_XV, _YV = (0.12, 0.4, 0.68), (0.88, 0.52, 0.16)
_DIAG = ((0.12, 0.88, 0.4, 0.52), (0.4, 0.52, 0.68, 0.16))
_TRAV = (0.4, 0.34, 0.68, 0.34)                                  # travessa intermediária (cruza a 2ª diagonal)
_CRUZ = (0.54, 0.34)
_TIRA = (0.68, 0.52)
VERIFICAR = Cena((("espera", 0.15), ("mostra", "todas", 1.0), ("ir", *_TIRA), ("clique",), ("mostra", "tira", 0.4),
                  ("ir", 0.61, 0.25), ("clique",), ("mostra", "t1", 0.2), ("ir", 0.47, 0.34), ("clique",),
                  ("mostra", "poe", 0.4)))


def _abracadeiras():
    pts = [(x, y) for y in _YV for x in _XV]
    return pts + [(0.4, 0.34), (0.68, 0.34)]


def verificar_abrac(q):
    """Quadro do Verificar abraçadeiras."""
    e = q.e
    _quadro_andaime(q, _XV, _YV)
    for k, (x0, y0, x1, y1) in enumerate(_DIAG):
        sel = k == 1 and e.tem("t1") and not e.tem("poe")
        q.linha(q.px(x0, y0), q.px(x1, y1), SELEC if sel else COR["diagonal"], 3.0 if sel else 2.0)
    sel = e.tem("poe") and e.s("poe") < 1
    q.linha(q.px(*_TRAV[:2]), q.px(*_TRAV[2:]), SELEC if sel else EXISTE, 3.0 if sel else 2.0)
    pts = _abracadeiras()
    n = 0
    for i, c in enumerate(pts):
        s = min(max(e.s("todas") * len(pts) - i, 0.0), 1.0)
        if c == _TIRA:
            s *= 1.0 - e.s("tira")
        q.ponto(q.px(*c), r=3.4, s=s)
        n += s >= 1
    q.ponto(q.px(*_CRUZ), COR["novo"], 3.6, e.s("poe"))
    n += e.s("poe") >= 1
    q.texto(q.px(0.98, 0.08), f"{n} abraçadeiras", "#37474f", alinh="d", negrito=True)
    q.rotulo([("todas", LEG, "todas no modelo"), ("tira", LEG, "clique na bolinha: remove"),
              ("t1", LEG, "dois tubos: adiciona"), ("poe", LEG, "nova no cruzamento")])


# ---- Tubo de andaime (aba 3, 23/dez) ---------------------------------------------------------------------------------
_YT = (0.25, 0.5, 0.75)
TUBO_ANDAIME = Cena((("espera", 0.2), ("ir", 0.2, _YT[0]), ("clique",), ("mostra", "l1", 0.2), ("ir", 0.2, _YT[1]),
                     ("clique",), ("mostra", "l2", 0.2), ("ir", *seta_painel(*_PN)), ("clique",),
                     ("mostra", "n2", 0.25), ("espera", 0.2), ("mostra", "ok", 0.6)))


def tubo_andaime(q):
    """Quadro do Tubo de andaime: linhas do esboço clicadas, Tubos na linha 1 → 2, ✓ → feixes de tubo Ø48,3."""
    e = q.e
    n = 2 if e.tem("n2") else 1
    for k, y in enumerate(_YT):
        a, b = q.px(0.05, y), q.px(0.34, y)
        escolhida = k < 2 and e.tem(("l1", "l2")[k])
        if e.tem("ok") and escolhida:
            q.feixe(a, b, n, COR["longarina"], 2.2, e.s("ok"), 3.2)
        else:
            q.linha(a, b, SELEC if escolhida else ESBOCO, 2.4 if escolhida else 1.4, tracejado=not escolhida)
    if e.cliques >= 2:
        q.painel(*_PN[:2], "Tubos na linha", str(n), _PN[2], destaque=e.tem("n2") and not e.tem("ok"))
        q.painel(_PN[0], _PN[1] + 0.25, "Tubo", "Ø48,3 × 3,2", _PN[2], seta=False)
    q.rotulo([("l1", LEG, "linhas do esboço"), ("n2", LEG, "2 tubos juntos"), ("ok", LEG, "✓: tubos de andaime")])


# ---- Ligar tubos do andaime nas abraçadeiras (aba 3, grupo Ajustar; saiu do menu Arquivo, 23/dez) ------------------
_XL, _YL = (0.12, 0.42), (0.2, 0.5, 0.8)
LIGAR = Cena((("espera", 0.2), ("mostra", "soltos", 0.4), ("ir", 0.75, 0.45), ("clique",), ("mostra", "nos", 0.5),
              ("mostra", "abrac", 0.8)))


def ligar_tubos(q):
    """Quadro do Ligar tubos: tubos soltos lado a lado (do SOLIDWORKS) → uma abraçadeira em cada encontro."""
    e = q.e
    d = 0.02                                                         # o tubo horizontal passa ao lado do montante
    for x in _XL:
        q.linha(q.px(x, 0.08), q.px(x, 0.92), EXISTE, 2.2)
    n = 0
    for y in _YL:
        q.linha(q.px(0.04, y), q.px(0.5, y), COR["longarina"], 2.2, e.s("soltos"))
        for k, x in enumerate(_XL):
            if e.tem("nos"):
                q.linha(q.px(x, y), q.px(x, y + d), SELEC, 1.6, e.s("nos"))
            s = min(max(e.s("abrac") * len(_XL) * len(_YL) - n, 0.0), 1.0)
            q.ponto(q.px(x, y), r=3.4, s=s)
            n += 1
    feitas = int(e.s("abrac") * len(_XL) * len(_YL) + 1e-9)
    q.botao(0.75, 0.45, "Ligar tubos", apertado=e.cliques > 0)
    q.texto(q.px(0.98, 0.08), f"{feitas} abraçadeiras", "#37474f", alinh="d", negrito=True)
    q.rotulo([("soltos", LEG, "tubos soltos, lado a lado"), ("nos", LEG, "nó em cada eixo"),
              ("abrac", LEG, "abraçadeira em cada encontro")])
