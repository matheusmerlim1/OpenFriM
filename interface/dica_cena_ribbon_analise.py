"""Cenas dos botões das abas 5 Fixações e cargas e 6 Análise e ajustes que caíam na animação genérica (23/dez):

- Conferir entradas: o nó solto pisca em vermelho e a lista diz o que está errado; clicar no item mostra o nó;
- Padrões de carga: DEAD, LIVE e WIND na lista, cada um com o tipo; um padrão novo entra;
- Ver todas as cargas: todas as cargas do modelo aparecem juntas, na cor de cada padrão;
- Verificar modelo: o pilar sem apoio ganha a marca vermelha e o aviso;
- Norma e parâmetros: a norma muda (AISC 360-16 → NBR 8800) e o método/γ acompanha;
- Nós: a tabela de nós com as colunas de verdade (Nó, X, Y, Z, Apoio), o nó clicado realçado;
- Exibição: a escala da deformada sobe e a deformada cresce na vista;
- Opções do gráfico: casas decimais, unidade e legenda do diagrama de momento mudando na hora."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_cena_util import etiqueta, janela, tabela
from interface.dica_quadro import COR, EXISTE, cor_razao, parte, seta_painel

LEG = QPointF(130, 130)
_PORT = ((0.12, 0.85, 0.12, 0.25), (0.12, 0.25, 0.5, 0.25), (0.5, 0.25, 0.5, 0.85))


def _portico(q, cor=COR["viga"], dx=0.0, d=0.0, w=2.6):
    """Pórtico simples; d = deslocamento do topo (0–1 da largura) para a deformada."""
    for x0, y0, x1, y1 in _PORT:
        q.linha(q.px(dx + x0 + (d if y0 < 0.5 else 0), y0), q.px(dx + x1 + (d if y1 < 0.5 else 0), y1), cor, w)


def _apoio(q, c: QPointF, cor="#455a64"):
    q.poligono([c, c + QPointF(-6, 9), c + QPointF(6, 9)], cor, 255)


# ---- Conferir entradas -----------------------------------------------------------------------------------------------
CONFERIR = Cena((("espera", 0.2), ("mostra", "lista", 0.6), ("ir", 0.75, 0.33), ("clique",), ("mostra", "mostra", 0.8)))


def conferir_entradas(q):
    """Quadro do Conferir entradas."""
    e = q.e
    _portico(q)
    _apoio(q, q.px(0.12, 0.86))
    _apoio(q, q.px(0.5, 0.86))
    solto = q.px(0.32, 0.08)
    q.linha(q.px(0.32, 0.25), solto, EXISTE, 2.0, tracejado=True)
    if e.tem("mostra"):
        q.p.setOpacity(0.5 + 0.5 * (int(e.s("mostra") * 6) % 2))
        q.ponto(solto, "#e53935", 6.0)
        q.p.setOpacity(1.0)
    area = janela(q, 150, 8, 104, 70, "Conferir entradas", e.s("lista"))
    if area is not None:
        tabela(q, area.x(), area.y() + 2, [100], ["o que parece errado"],
               [["nó 7 solto"], ["padrão LIVE sem carga"], ["apoio: falta U1"]], destaque=0 if e.cliques else None)
    q.rotulo([("lista", LEG, "o que parece errado"), ("mostra", LEG, "clique: a vista mostra onde")])


# ---- Padrões de carga ------------------------------------------------------------------------------------------------
PADRAO = Cena((("espera", 0.2), ("mostra", "lista", 1.0), ("ir", 0.3, 0.88), ("clique",), ("mostra", "novo", 0.5)))
_PADROES = [["DEAD", "Dead", "1"], ["LIVE", "Live", "0"], ["WIND", "Wind", "0"]]


def padrao(q):
    """Quadro dos Padrões de carga: cada padrão com o tipo (usado nas combinações)."""
    e = q.e
    linhas = _PADROES + ([["SC-PISO", "Live", "0"]] if e.tem("novo") else [])
    tabela(q, 16, 10, [70, 60, 70], ["Padrão", "Tipo", "Peso próprio"], linhas, vis=e.s("lista"), h=13,
           destaque=3 if e.tem("novo") else None)
    q.botao(0.3, 0.88, "Novo padrão", apertado=e.cliques > 0)
    if e.tem("novo"):
        q.texto(QPointF(190, 123), "tipo → combinações", "#0d47a1")


# ---- Ver todas as cargas ---------------------------------------------------------------------------------------------
VER_CARGAS = Cena((("espera", 0.3), ("mostra", "dead", 0.6), ("mostra", "live", 0.6), ("mostra", "wind", 0.6)),
                  cursor=False)


def ver_cargas(q):
    """Quadro do Ver todas as cargas: as cargas de todos os padrões, cada um na sua cor."""
    e = q.e
    _portico(q)
    x0, x1, y = q.px(0.12, 0.25).x(), q.px(0.5, 0.25).x(), q.px(0.12, 0.25).y()
    for k in range(6):
        x = x0 + (x1 - x0) * k / 5
        if parte(e.s("dead"), k, 6) > 0:
            q.seta(QPointF(x, y - 18), QPointF(x, y - 2), "#5d4037", 1.3)
        if parte(e.s("live"), k, 6) > 0:
            q.seta(QPointF(x + 4, y - 34), QPointF(x + 4, y - 20), "#e53935", 1.3)
    for k in range(3):
        if parte(e.s("wind"), k, 3) > 0:
            yy = q.px(0, 0.4 + 0.15 * k).y()
            q.seta(QPointF(x0 - 26, yy), QPointF(x0 - 3, yy), "#0288d1", 1.6)
    for k, (nome, cor, parte_) in enumerate((("DEAD", "#5d4037", "dead"), ("LIVE", "#e53935", "live"),
                                             ("WIND", "#0288d1", "wind"))):
        if e.tem(parte_):
            etiqueta(q, QPointF(210, 30 + 24 * k), nome, cor)


# ---- Verificar modelo ------------------------------------------------------------------------------------------------
VERIFICAR = Cena((("espera", 0.3), ("mostra", "busca", 0.8), ("mostra", "marca", 0.5), ("mostra", "aviso", 0.5)),
                 cursor=False)


def verificar_modelo(q):
    """Quadro do Verificar modelo: varre o modelo e marca o pilar sem apoio."""
    e = q.e
    _portico(q, dx=0.05)
    _apoio(q, q.px(0.17, 0.86))
    if e.tem("busca") and not e.tem("marca"):
        x = q.px(0.05 + 0.6 * e.s("busca"), 0).x()
        q.linha(QPointF(x, 10), QPointF(x, 128), "#4da6ff", 1.4, tracejado=True)
    if e.tem("marca"):
        c = q.px(0.55, 0.87)
        r = 4 + 6 * e.s("marca")
        q.poligono([c + QPointF(-r, -r), c + QPointF(r, -r), c + QPointF(r, r), c + QPointF(-r, r)], "#e53935", 60,
                   borda="#e53935", w=2.0)
        q.texto(c + QPointF(0, -18), "?", "#c62828", negrito=True)
    if e.tem("aviso"):
        etiqueta(q, QPointF(200, 40), "nó 4 sem apoio", "#c62828")
        q.texto(LEG, "corrija antes de analisar", "#c62828")
    elif e.tem("busca"):
        q.texto(LEG, "apoios, nós soltos, liberações", "#37474f")


# ---- Norma e parâmetros ----------------------------------------------------------------------------------------------
_PNN = (0.04, 0.08, 0.52)
NORMA = Cena((("espera", 0.2), ("ir", *seta_painel(*_PNN)), ("clique",), ("mostra", "troca", 0.6), ("mostra", "combos",
                                                                                                         0.8)))


def norma_param(q):
    """Quadro do Norma e parâmetros: troca a norma; método, γ e as combinações acompanham."""
    e = q.e
    nbr = e.tem("troca")
    q.painel(*_PNN[:2], "Norma", "NBR 8800:2008" if nbr else "AISC 360-16", _PNN[2], destaque=nbr)
    q.painel(_PNN[0], 0.36, "Método", "γa1 = 1,10" if nbr else "LRFD", _PNN[2], seta=False)
    if e.tem("combos"):
        tabela(q, 150, 12, [100], ["combinações geradas"],
               [["1,25 G + 1,5 Q"], ["1,25 G + 1,4 V + 1,05 Q"], ["1,0 G + 1,4 V"]], vis=e.s("combos"))
    q.rotulo([("troca", LEG, "fatores da norma escolhida"), ("combos", LEG, "e as combinações dela")])


# ---- Nós -------------------------------------------------------------------------------------------------------------
NOS = Cena((("espera", 0.2), ("mostra", "tab", 0.8), ("ir", 0.6, 0.38), ("clique",), ("mostra", "real", 0.6)))
_NOS = [["1", "0", "0", "0", "Engaste"], ["2", "0", "0", "3000", ""], ["3", "4000", "0", "3000", ""],
        ["4", "4000", "0", "0", "Rótula"]]


def tabela_nos(q):
    """Quadro do Nós: a tabela de nós (como no painel Modelo) e o nó escolhido realçado na vista."""
    e = q.e
    tabela(q, 8, 8, [22, 34, 22, 36, 48], ["Nó", "X (mm)", "Y", "Z (mm)", "Apoio"], _NOS, vis=e.s("tab"), h=12,
           destaque=2 if e.cliques else None)
    for x0, y0, x1, y1 in _PORT:
        q.linha(q.px(0.62 + x0 * 0.7, y0), q.px(0.62 + x1 * 0.7, y1), COR["viga"], 2.0)
    if e.tem("real"):
        q.ponto(q.px(0.62 + 0.5 * 0.7, 0.25), "#c51162", 3 + 3 * e.s("real"))
        q.texto(q.px(0.88, 0.12), "nó 3", "#c51162")
    q.texto(LEG, "coordenadas e apoio de cada nó", "#37474f")


# ---- Exibição --------------------------------------------------------------------------------------------------------
_PNE = (0.56, 0.06, 0.4)
EXIBICAO = Cena((("espera", 0.2), ("ir", *seta_painel(*_PNE)), ("clique",), ("mostra", "escala", 1.2)))


def exibicao(q):
    """Quadro do Exibição: a escala da deformada sobe e a deformada cresce."""
    e = q.e
    esc = 10 + 40 * e.s("escala")
    _portico(q, EXISTE, w=1.6)
    _portico(q, "#1e88e5", d=0.02 + 0.12 * e.s("escala"), w=2.4)
    q.painel(*_PNE[:2], "Escala da deformada", f"× {esc:.0f}", _PNE[2], destaque=e.tem("escala"))
    q.texto(LEG, "vista, deformada, textos", "#37474f")


# ---- Opções do gráfico -----------------------------------------------------------------------------------------------
_PNO = (0.56, 0.04, 0.42)
OPCOES = Cena((("espera", 0.2), ("ir", *seta_painel(*_PNO)), ("clique",), ("mostra", "dec", 0.6),
               ("ir", *seta_painel(_PNO[0], 0.3, _PNO[2])), ("clique",), ("mostra", "unid", 0.6),
               ("mostra", "leg", 0.6)))


def opcoes_grafico(q):
    """Quadro do Opções do gráfico: o diagrama de momento com as casas, a unidade e a legenda mudando."""
    e = q.e
    casas = 3 if e.tem("dec") else 1
    tf = e.tem("unid")
    x0, x1, y = 16.0, 140.0, 60.0
    q.linha(QPointF(x0, y), QPointF(x1, y), COR["viga"], 2.6)
    pts = [QPointF(x0 + (x1 - x0) * i / 16, y + 44 * 4 * (i / 16) * (1 - i / 16)) for i in range(17)]
    for a, b in zip(pts, pts[1:]):
        q.poligono([QPointF(a.x(), y), a, b, QPointF(b.x(), y)], cor_razao(0.7), 120)
    v = 12.3456 / (9.80665 if tf else 1.0)
    txt = f"{v:.{casas}f}".replace(".", ",") + (" tf·m" if tf else " kN·m")
    q.texto(QPointF((x0 + x1) / 2, y + 54), txt, "#b71c1c", negrito=True)
    q.painel(*_PNO[:2], "Casas decimais", str(casas), _PNO[2], destaque=e.tem("dec") and not tf)
    q.painel(_PNO[0], 0.3, "Momento", "tf·m" if tf else "kN·m", _PNO[2], destaque=tf)
    if e.tem("leg"):
        n = 5
        for k in range(n):
            yy = 128 - 14 * (k + 1) * e.s("leg")
            q.poligono([QPointF(236, yy), QPointF(248, yy), QPointF(248, yy + 13), QPointF(236, yy + 13)],
                       cor_razao(k / n + 0.05), 255)
        q.texto(QPointF(214, 120), "legenda", "#37474f", fundo=False)


CENAS = {"conferir_entradas": (CONFERIR, conferir_entradas), "padrao": (PADRAO, padrao),
         "ver_cargas": (VER_CARGAS, ver_cargas), "verificar_modelo": (VERIFICAR, verificar_modelo),
         "norma_param": (NORMA, norma_param), "tabela_nos": (NOS, tabela_nos), "exibicao": (EXIBICAO, exibicao),
         "opcoes_grafico": (OPCOES, opcoes_grafico)}
