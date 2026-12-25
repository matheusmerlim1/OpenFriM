"""Cenas dos botões da aba 2 Perfil (e da barra de cima) que caíam na animação genérica (23/dez):

- Meus perfis…: a seção I é desenhada e cotada (h, bf) e entra na lista do catálogo "Meus perfis";
- Aparar/Estender: a viga que passa do pilar fica vermelha e é cortada na face do pilar;
- Girar perfil: a seção na ponta da barra gira 0 → 90° com o ângulo no painel;
- Lista de soldas: os cordões aparecem no encontro e a tabela ganha perna, garganta e comprimento;
- Cores das linhas…: as barras ganham uma cor por perfil, com a legenda;
- Seções: a tabela de seções do modelo; troca o perfil de uma seção e as barras dela mudam juntas (25/dez)."""
from __future__ import annotations

from PySide6.QtCore import QPointF

from interface.dica_cena import Cena
from interface.dica_cena_util import cota, etiqueta, janela, secao_i, tabela
from interface.dica_quadro import EXISTE, SELEC, seta_painel

LEG = QPointF(130, 130)

# ---- Meus perfis… ----------------------------------------------------------------------------------------------------
MEUS_PERFIS = Cena((("espera", 0.2), ("mostra", "mesa", 0.5), ("mostra", "alma", 0.5), ("mostra", "cota", 0.8),
                    ("ir", 0.42, 0.78), ("clique",), ("mostra", "lista", 0.5), ("mostra", "novo", 0.5)))


def meus_perfis(q):
    """Quadro do Meus perfis: desenha a seção, cota e ela entra no catálogo."""
    e = q.e
    c = QPointF(62, 64)
    h = 70 * (1.0 if e.tem("alma") else 0.12)
    secao_i(q, c, 54, 70, 8, 6, s=max(0.12, e.s("alma")) if e.tem("mesa") else 0.0)
    if e.tem("cota"):
        k = e.s("cota")
        cota(q, QPointF(c.x() - 27, c.y() + h / 2), QPointF(c.x() - 27, c.y() - h / 2), f"h = {150 + 50 * k:.0f}", 12)
        cota(q, QPointF(c.x() - 27, c.y() - 35), QPointF(c.x() + 27, c.y() - 35), "bf = 100", -8)
    q.botao(0.42, 0.78, "Salvar", apertado=e.cliques > 0)
    area = janela(q, 150, 8, 104, 96, "Meus perfis", e.s("lista"))
    if area is not None:
        linhas = [["W150x13", "150"], ["W200x15", "200"]]
        if e.tem("novo"):
            linhas.append(["MEU-I200", "200"])
        tabela(q, area.x(), area.y() + 2, [60, 40], ["Perfil", "h (mm)"], linhas, destaque=2 if e.tem("novo") else None)
    q.rotulo([("cota", LEG, "desenhe e cote a seção"), ("novo", LEG, "o perfil entra no seu catálogo")])


# ---- Aparar/Estender -------------------------------------------------------------------------------------------------
APARAR_PERFIL = Cena((("espera", 0.2), ("ir", 0.78, 0.3), ("clique",), ("mostra", "marca", 0.5), ("ir", 0.6, 0.75),
                      ("clique",), ("mostra", "corta", 0.7)))


def aparar_perfil(q):
    """Quadro do Aparar/Estender: a viga para na face do pilar."""
    e = q.e
    xp = 0.55                                                           # face do pilar
    q.linha(q.px(xp + 0.03, 0.95), q.px(xp + 0.03, 0.1), "#1e88e5", 9.0)        # pilar (perfil grosso)
    ponta = 0.88 - (0.88 - xp) * e.s("corta")
    q.linha(q.px(0.08, 0.3), q.px(xp, 0.3), "#1e88e5", 6.0)
    if ponta > xp + 0.005:
        cor = "#e53935" if e.tem("marca") else "#1e88e5"
        q.linha(q.px(xp, 0.3), q.px(ponta, 0.3), cor, 6.0, alfa=230 if e.tem("marca") else 255)
    if e.tem("corta"):
        q.linha(q.px(xp, 0.22), q.px(xp, 0.38), "#c51162", 1.6, tracejado=True)
    q.botao(0.6, 0.75, "✓ Aparar", apertado=e.cliques > 1)
    q.rotulo([("marca", LEG, "o trecho que passa fica vermelho"), ("corta", LEG, "cortado na face do pilar")])


# ---- Girar perfil ----------------------------------------------------------------------------------------------------
_PNG = (0.58, 0.05, 0.4)
GIRAR_PERFIL = Cena((("espera", 0.2), ("ir", 0.25, 0.55), ("clique",), ("ir", *seta_painel(*_PNG)), ("clique",),
                     ("mostra", "giro", 1.2)))


def girar_perfil(q):
    """Quadro do Girar perfil: a seção gira em torno do eixo da barra."""
    e = q.e
    ang = 90 * e.s("giro")
    q.linha(q.px(0.05, 0.75), q.px(0.42, 0.45), SELEC if e.cliques else EXISTE, 3.0)
    q.linha(q.px(0.42, 0.45), q.px(0.42, 0.95), EXISTE, 2.0, tracejado=True)
    secao_i(q, q.px(0.25, 0.6), 22, 34, 4, 3, "#1e88e5", ang, alfa=170)
    q.painel(*_PNG[:2], "Ângulo de rotação", f"{ang:.0f}°", _PNG[2], destaque=e.tem("giro"))
    etiqueta(q, q.px(0.78, 0.55), f"{ang:.0f}°", "#c51162")
    q.rotulo([("giro", LEG, "o perfil gira no eixo da barra")])
    if not e.cliques:
        q.texto(LEG, "clique nos perfis", SELEC)


# ---- Lista de soldas -------------------------------------------------------------------------------------------------
LISTA_SOLDAS = Cena((("espera", 0.2), ("mostra", "c1", 0.5), ("mostra", "c2", 0.5), ("mostra", "tab", 0.4),
                     ("mostra", "lin", 0.8)), cursor=False)


def lista_soldas(q):
    """Quadro da Lista de soldas: cordões no encontro → tabela com perna, garganta e comprimento."""
    e = q.e
    q.linha(QPointF(20, 110), QPointF(110, 110), "#1e88e5", 8.0)              # chapa de base
    q.linha(QPointF(65, 106), QPointF(65, 30), "#1e88e5", 7.0)                # perfil soldado em pé
    for k, (dx, nome) in enumerate(((-1, "c1"), (1, "c2"))):
        s = e.s(nome)
        if s > 0:
            x = 65 + dx * 4
            q.poligono([QPointF(x, 106), QPointF(x + dx * 9 * s, 106), QPointF(x, 106 - 9 * s)], "#ef6c00", 255)
    area = janela(q, 126, 10, 128, 88, "Lista de soldas", e.s("tab"))
    if area is not None:
        tabela(q, area.x(), area.y() + 2, [22, 30, 36, 38], ["Nº", "perna", "garg.", "compr."],
               [["1", "6", "4,2", "200"], ["2", "6", "4,2", "200"]], vis=e.s("lin"))
    q.rotulo([("c1", LEG, "cordões do modelo"), ("lin", LEG, "perna, garganta, comprimento, massa")])


# ---- Cores das linhas… -----------------------------------------------------------------------------------------------
_PERFIS = (("W150", "#1e88e5"), ("W200", "#43a047"), ("L50", "#ef6c00"))
_BAR = (((0.08, 0.9, 0.08, 0.2), 1), ((0.5, 0.9, 0.5, 0.2), 1), ((0.08, 0.2, 0.5, 0.2), 0), ((0.08, 0.9, 0.5, 0.2), 2),
        ((0.5, 0.2, 0.7, 0.2), 0))
CORES = Cena((("espera", 0.4), ("mostra", "cor", 1.0), ("mostra", "leg", 0.5)), cursor=False)


def cores(q):
    """Quadro do Cores das linhas: mesma cor para o mesmo perfil."""
    e = q.e
    for i, ((x0, y0, x1, y1), k) in enumerate(_BAR):
        cor = _PERFIS[k][1] if e.s("cor") * len(_BAR) > i else EXISTE
        q.linha(q.px(x0, y0), q.px(x1, y1), cor, 2.8)
    if e.tem("leg"):
        for k, (nome, cor) in enumerate(_PERFIS):
            etiqueta(q, QPointF(205, 30 + 22 * k), nome, cor)
    q.rotulo([("cor", LEG, "uma cor por perfil")])
    if not e.tem("cor"):
        q.texto(LEG, "todas da mesma cor", "#37474f")


# ---- Seções ---------------------------------------------------------------------------------------------------------
SECOES = Cena((("espera", 0.2), ("mostra", "lista", 0.5), ("ir", 0.45, 0.52), ("clique",), ("mostra", "escolhe", 0.4),
               ("mostra", "troca", 0.6)))


def secoes(q):
    """Quadro do Seções: a tabela das seções do modelo; a escolhida troca de perfil."""
    e = q.e
    area = janela(q, 30, 8, 210, 96, "Seções", e.s("lista"))
    if area is not None:
        linhas = [["V1", "W150x13", "12"], ["P1", "W200x19" if e.tem("troca") else "W200x15", "8"]]
        tabela(q, area.x(), area.y() + 2, [44, 80, 50], ["Seção", "Perfil", "Barras"], linhas,
               destaque=1 if e.tem("escolhe") else None)
    q.rotulo([("escolhe", LEG, "clique na seção para editar"), ("troca", LEG, "as barras dela mudam juntas")])


CENAS = {"meus_perfis": (MEUS_PERFIS, meus_perfis), "secoes": (SECOES, secoes), "aparar_perfil": (APARAR_PERFIL, aparar_perfil),
         "girar_perfil": (GIRAR_PERFIL, girar_perfil), "lista_soldas": (LISTA_SOLDAS, lista_soldas),
         "cores": (CORES, cores)}
