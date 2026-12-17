"""Cenas do balão de botões de resultado e de modelo que antes caíam na animação genérica (17/dez):

- Verificar norma: cada barra ganha a cor e o valor da razão; a que passa de 1 fica vermelha com ✗;
- Comparar normas: a razão da barra mais solicitada por norma, lado a lado, e o parecer;
- Filtro do resultado: "acima de 0,50" — as barras abaixo ficam cinza;
- Sem resultado: as cores do resultado saem, volta o modelo;
- Dividir a tela: a vista se parte em duas, cada uma com o seu resultado;
- Materiais: escolhe o material e clica nos perfis — cada um ganha o material."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_quadro import EXISTE, SELEC, cor_razao, parte, seta_painel

LEG = QPointF(130, 128)
# pórtico de exemplo (0–1): pilares, viga, diagonal; razão de cada barra
_BARRAS = (((0.15, 0.88, 0.15, 0.22), 0.46), ((0.15, 0.22, 0.6, 0.22), 1.08), ((0.6, 0.22, 0.6, 0.88), 0.71),
           ((0.15, 0.88, 0.6, 0.22), 0.28))


def _portico(q, cor_de, dx=0.0, esc=1.0, w=2.6):
    """Desenha o pórtico; cor_de(i, razão) → cor da barra i (None = não desenha)."""
    for i, ((x0, y0, x1, y1), r) in enumerate(_BARRAS):
        cor = cor_de(i, r)
        if cor:
            q.linha(q.px(dx + x0 * esc, y0), q.px(dx + x1 * esc, y1), cor, w)


# ---- Verificar norma -------------------------------------------------------------------------------------------------
VERIFICAR_NORMA = Cena((("espera", 0.3), ("mostra", "calc", 1.6), ("mostra", "pior", 0.5)), cursor=False)


def verificar_norma(q):
    """Quadro do Verificar norma."""
    e = q.e
    _portico(q, lambda i, r: cor_razao(min(r, 0.99)) if parte(e.s("calc"), i, 4) >= 1 else EXISTE)
    for i, ((x0, y0, x1, y1), r) in enumerate(_BARRAS):
        if parte(e.s("calc"), i, 4) >= 1:
            c = q.px((x0 + x1) / 2, (y0 + y1) / 2)
            ok = r <= 1
            q.texto(c + QPointF(0 if y0 != y1 else 0, -9 if y0 == y1 else 0), f"{r:.2f}".replace(".", ",")
                    + (" ✓" if ok else " ✗"), "#2e7d32" if ok else "#c62828", negrito=not ok)
    if e.tem("pior"):
        q.texto(q.px(0.82, 0.5), "viga: 1,08 > 1", "#c62828", negrito=True)
    q.rotulo([("calc", LEG, "razão de cada barra pela norma"), ("pior", LEG, "a que não passa fica vermelha")])


# ---- Comparar normas -------------------------------------------------------------------------------------------------
_NORMAS = (("AISC 360-16", 0.82), ("NBR 8800", 0.88), ("API RP 2A", 0.79))
COMPARAR = Cena((("espera", 0.3), ("mostra", "n0", 0.5), ("mostra", "n1", 0.5), ("mostra", "n2", 0.5),
                 ("mostra", "parecer", 0.5)), cursor=False)


def comparar(q):
    """Quadro do Comparar normas."""
    e = q.e
    x0, x1 = 0.36 * q.W, 0.9 * q.W
    q.linha(QPointF(x1, 12), QPointF(x1, 100), "#e53935", 1.2, tracejado=True)
    for k, (nome, r) in enumerate(_NORMAS):
        y = 24 + 28 * k
        q.texto(QPointF(x0 - 6, y), nome, "#37474f", alinh="d", fundo=False)
        s = e.s(f"n{k}")
        if s > 0:
            q.poligono([QPointF(x0, y - 8), QPointF(x0 + (x1 - x0) * r * s, y - 8), QPointF(x0 + (x1 - x0) * r * s, y + 8),
                        QPointF(x0, y + 8)], "#3949ab" if r == max(v for _n, v in _NORMAS) else "#90caf9", 230)
            if s >= 1:
                q.texto(QPointF(x0 + (x1 - x0) * r + 4, y), f"{r:.2f}".replace(".", ","), "#212121", alinh="e",
                        fundo=False)
    if e.tem("parecer"):
        q.texto(QPointF(q.W / 2, 112), "parecer: maior razão = NBR 8800", "#0d47a1", negrito=True)


# ---- Filtro do resultado ---------------------------------------------------------------------------------------------
_PNF = (0.6, 0.06, 0.38)
FILTRO = Cena((("espera", 0.3), ("ir", *seta_painel(*_PNF)), ("clique",), ("mostra", "filtra", 0.6),
               ("ir", 0.9, 0.95, 0.4)))


def filtro(q):
    """Quadro do Filtro do resultado."""
    e = q.e
    lim = 0.5
    _portico(q, lambda i, r: cor_razao(min(r, 0.99)) if r >= lim or not e.tem("filtra") else "#cfd8dc", esc=0.95)
    q.painel(*_PNF[:2], "Colorir acima de", "0,50" if e.tem("filtra") else "0,00", _PNF[2], destaque=e.tem("filtra"))
    q.rotulo([("filtra", LEG, "abaixo de 0,50 fica cinza")])


# ---- Sem resultado ---------------------------------------------------------------------------------------------------
SEM_RESULTADO = Cena((("espera", 0.8), ("mostra", "volta", 0.8)), cursor=False)


def sem_resultado(q):
    """Quadro do Sem resultado: as cores do resultado somem e fica o modelo."""
    e = q.e
    _portico(q, lambda i, r: "#1565c0" if e.s("volta") > 0.5 else cor_razao(min(r, 0.99)))
    q.rotulo([("volta", LEG, "só o modelo (seções)")])
    if not e.tem("volta"):
        q.texto(LEG, "resultado na vista", "#37474f")


# ---- Dividir a tela --------------------------------------------------------------------------------------------------
DIVIDIR_TELA = Cena((("espera", 0.5), ("mostra", "corta", 0.5), ("mostra", "dois", 0.8)), cursor=False)


def dividir_tela(q):
    """Quadro do Dividir a tela: duas vistas do mesmo modelo, cada uma com o seu resultado."""
    e = q.e
    if not e.tem("dois"):
        _portico(q, lambda i, r: "#1565c0", dx=0.2)
    else:
        _portico(q, lambda i, r: "#b0bec5", dx=0.04, esc=0.65, w=1.6)
        d = 0.05 * e.s("dois")                                          # deformada: o topo anda para o lado
        for (x0, y0, x1, y1), _r in _BARRAS:
            q.linha(q.px(0.04 + x0 * 0.65 + (d if y0 < 0.5 else 0), y0), q.px(0.04 + x1 * 0.65 + (d if y1 < 0.5 else 0),
                    y1), "#1e88e5", 2.4, e.s("dois"))
        _portico(q, lambda i, r: cor_razao(min(r, 0.99)) if e.s("dois") > 0.3 else EXISTE, dx=0.5, esc=0.65)
        q.texto(q.px(0.25, 0.08), "deformada", "#37474f", fundo=False)
        q.texto(q.px(0.75, 0.08), "razão", "#37474f", fundo=False)
    q.linha(q.px(0.5, 0.0), q.px(0.5, 1.0), "#455a64", 2.0, e.s("corta"))


# ---- Materiais -------------------------------------------------------------------------------------------------------
_PNM = (0.56, 0.04, 0.42)
MATERIAL = Cena((("espera", 0.2), ("ir", 0.15, 0.6), ("clique",), ("mostra", "m0", 0.3), ("ir", 0.38, 0.22),
                 ("clique",), ("mostra", "m1", 0.3)))


def material(q):
    """Quadro dos Materiais: os perfis clicados ganham o material escolhido."""
    e = q.e
    q.painel(*_PNM[:2], "Material", "A572 Gr 50", _PNM[2], seta=False)
    for i, nome in ((0, "m0"), (1, "m1")):
        (x0, y0, x1, y1), _r = _BARRAS[i]
        q.linha(q.px(x0, y0), q.px(x1, y1), "#6d4c41" if e.tem(nome) else EXISTE, 4.0 if e.tem(nome) else 2.6)
        if e.tem(nome):
            q.texto(q.px((x0 + x1) / 2 + 0.1, (y0 + y1) / 2 + 0.08), "A572", "#6d4c41", fundo=True)
    q.linha(q.px(0.6, 0.22), q.px(0.6, 0.88), EXISTE, 2.6)
    q.rotulo([("m0", LEG, "o perfil ganha o material"), ("m1", LEG, "um clique por perfil")])
    if e.cliques == 0:
        q.texto(LEG, "escolha o material", SELEC)
