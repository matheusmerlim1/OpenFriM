"""Ícones próprios dos comandos que repetiam o ícone de outro (29/dez: "dois ícones iguais, precisa mudar" — Nós e
Exibição da aba 6 com a mesma tabela; o teste testes/test_icones_unicos acha os demais): cargas, combinações,
tabelas, normas e referências aqui; resultados, treliça/abraçadeiras, sapata, cascas e relatório em
interface/icones_unicos2. _icone_unicos devolve True quando desenhou (cadeia de interface/icones._desenhar)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor

from interface.icones_detalhe_base import (AMARELO, AZUL_CLARO, BRANCO, K, VERDE, LARANJA_CLARO, folha, linha, mais,
                                           pol, ponta, ret, seta, texto)

# capa do livro de cada norma da aba 8 Referência (na ordem de nucleo.normas.NORMAS); a mais vira cinza
VERMELHO_ESC = QColor("#b71c1c")
CORES_NORMA = ("#1565c0", "#6a1b9a", "#2e7d32", "#c62828", "#00838f", "#ef6c00", "#5d4037", "#ad1457", "#283593",
               "#9e9d24", "#00695c", "#4e342e")


def tabela(k, x=3, y=8, w=24, h=20, linhas=3, col=10):
    ret(k, x, y, w, h, k.cinza, BRANCO, 1.2)
    for i in range(1, linhas + 1):
        yy = y + h * i / (linhas + 1)
        linha(k, x, yy, x + w, yy, k.cinza, 1.0)
    linha(k, x + col, y, x + col, y + h, k.cinza, 1.0)


def livro(k, cor, x=6, y=3, w=18, h=25):
    """Livro (norma) com a capa colorida e a lombada."""
    c = QColor(cor)
    k.pen(c.darker(130), 1.3)
    k.p.setBrush(c)
    k.p.drawRoundedRect(QRectF(x, y, w, h), 1.5, 1.5)
    k.p.setBrush(BRANCO)
    k.p.drawRect(QRectF(x + 3, y + h - 4, w - 3, 3))
    k.p.setBrush(Qt.NoBrush)
    linha(k, x + 7, y + 6, x + w - 3, y + 6, BRANCO, 1.4)
    linha(k, x + 7, y + 10, x + w - 5, y + 10, BRANCO, 1.4)


def visto(k, x, y, s=1.0, cor=VERDE):
    k.pen(cor, 3.2 * s)
    k.p.drawPolyline(pol((x - 6 * s, y), (x - 2 * s, y + 4 * s), (x + 6 * s, y - 5 * s)))


def lapis(k, x, y):
    k.pen(k.cinza, 1.0)
    k.p.setBrush(AMARELO)
    k.p.drawPolygon(pol((x, y), (x + 3, y - 3), (x + 12, y - 12), (x + 15, y - 9), (x + 6, y), (x + 3, y + 3)))
    k.p.setBrush(k.laranja)
    k.p.drawPolygon(pol((x, y), (x + 3, y - 3), (x + 6, y), (x + 3, y + 3)))
    k.p.setBrush(Qt.NoBrush)


def viga(k, y=22, x0=3, x1=29):
    linha(k, x0, y, x1, y, k.azul, 2.6)
    k.ponto(x0, y)
    k.ponto(x1, y)


# ---- cargas e combinações -------------------------------------------------------------------------------------------
def _tabela_cargas(k):                # tabela com setas de carga em cima
    tabela(k, 3, 13, 26, 17, 2, 9)
    for x in (8, 16, 24):
        seta(k, x, 2, x, 11, k.laranja, 1.6, 4.0)


def _combo_nova(k):
    tabela(k, 2, 3, 24, 21, 3, 9)
    mais(k, 24, 24, 6.5)


def _combo_editar(k):
    tabela(k, 2, 3, 24, 21, 3, 9)
    lapis(k, 14, 29)


def _combo_norma(k):                  # livro da norma gerando as linhas da tabela
    livro(k, "#1565c0", 2, 3, 14, 20)
    tabela(k, 15, 14, 15, 15, 2, 5)
    seta(k, 12, 26, 15, 26, k.laranja, 1.4, 3.0)


def _combo_sugestao(k):               # lâmpada
    k.pen(k.laranja, 1.6)
    k.p.setBrush(AMARELO)
    k.p.drawEllipse(QPointF(16, 13), 9, 9)
    k.p.setBrush(Qt.NoBrush)
    ret(k, 12, 22, 8, 6, k.cinza, QColor("#b0bec5"), 1.2)
    linha(k, 12, 25, 20, 25, k.cinza, 1.0)
    for x0, y0, x1, y1 in ((3, 4, 6, 7), (29, 4, 26, 7), (2, 14, 5, 14), (30, 14, 27, 14)):
        linha(k, x0, y0, x1, y1, k.laranja, 1.4)


def _combo_tabela(k):                 # tabela com a coluna dos nomes e o cabeçalho em laranja
    tabela(k, 3, 5, 26, 22, 3, 9)
    k.p.setPen(Qt.NoPen)
    k.p.setBrush(LARANJA_CLARO)
    k.p.drawRect(QRectF(3, 5, 9, 22))
    k.p.drawRect(QRectF(12, 5, 17, 5.5))
    k.p.setBrush(Qt.NoBrush)


def _tabela_nos(k):                   # tabela com os nós (pontos) na 1ª coluna
    tabela(k, 3, 5, 26, 22, 3, 10)
    for y in (7.8, 13.3, 18.8, 24.3):
        k.ponto(8, y)


def _exibicao(k):                     # tela com os controles da vista (deslizadores)
    ret(k, 2, 4, 28, 20, k.cinza, BRANCO, 1.4)
    linha(k, 12, 28, 20, 28, k.cinza, 2.0)
    linha(k, 16, 24, 16, 28, k.cinza, 1.6)
    for y, x in ((10, 18), (17, 10)):
        linha(k, 6, y, 26, y, k.cinza, 1.4)
        k.pen(k.azul, 1.4)
        k.p.setBrush(AZUL_CLARO)
        k.p.drawEllipse(QPointF(x, y), 3, 3)
        k.p.setBrush(Qt.NoBrush)


def _cargas(k):                       # viga com a distribuída e uma concentrada
    viga(k, 26)
    linha(k, 3, 13, 20, 13, k.laranja, 1.2)
    for x in (4, 9, 14, 19):
        seta(k, x, 13, x, 24, k.laranja, 1.2, 3.2)
    seta(k, 26, 2, 26, 24, VERMELHO_ESC, 2.4, 6.0)



def _momento(k):                      # arco com seta em volta do nó
    k.ponto(16, 18)
    k.pen(k.laranja, 2.4)
    k.p.drawArc(QRectF(5, 7, 22, 22), 200 * 16, -250 * 16)
    ponta(k, 6, 9, 3, 16, k.laranja, 6.5)
    texto(k, 18, 1, 13, 10, "M", 9, k.cinza)


def _concentrada(k):                  # viga entre dois nós com a força no meio do vão
    viga(k, 24)
    seta(k, 13, 3, 13, 22, k.laranja, 2.4, 6.0)
    linha(k, 3, 28, 13, 28, k.cinza, 0.9)
    ponta(k, 6, 28, 3, 28, k.cinza, 3.0)
    ponta(k, 10, 28, 13, 28, k.cinza, 3.0)


def _conferir_entradas(k):            # prancheta com os vistos
    ret(k, 5, 4, 22, 26, k.cinza, BRANCO, 1.4)
    ret(k, 11, 2, 10, 4, k.cinza, QColor("#b0bec5"), 1.2)
    for y in (12, 19, 26):
        visto(k, 11, y - 1, 0.55)
        linha(k, 16, y - 1, 24, y - 1, k.cinza, 1.4)


def _cargas_pre(k):                   # laje com as setas de carga e o catálogo (linhas)
    k.pen(k.cinza, 1.4)
    k.p.setBrush(QColor("#cfd8dc"))
    k.p.drawPolygon(pol((2, 24), (9, 18), (30, 18), (23, 24)))
    k.p.setBrush(Qt.NoBrush)
    for x in (9, 16, 23):
        seta(k, x, 3, x, 19, k.laranja, 1.4, 3.6)
    for y in (27, 30):
        linha(k, 4, y, 26, y, k.azul, 1.2)


def _fatores(k):                      # barras de altura diferente (padrões × fator)
    for x, h, cor in ((4, 10, k.azul), (12, 18, k.laranja), (20, 14, VERDE)):
        ret(k, x, 28 - h, 6, h, cor, cor, 1.0)
    linha(k, 2, 28, 30, 28, k.cinza, 1.4)
    linha(k, 22, 3, 29, 10, k.cinza, 1.8)
    linha(k, 29, 3, 22, 10, k.cinza, 1.8)


def _como_calcula(k):                 # folha com a raiz e as linhas da conta
    folha(k, 4, 2, 24, 28)
    k.pen(k.azul, 1.8)
    k.p.drawPolyline(pol((7, 14), (9, 13), (11, 19), (14, 8), (24, 8)))
    for y, x1 in ((22, 23), (26, 18)):
        linha(k, 8, y, x1, y, k.cinza, 1.4)
    linha(k, 17, 13, 23, 13, k.laranja, 1.4)
    linha(k, 17, 16, 23, 16, k.laranja, 1.4)


def _verificar_norma(k):
    livro(k, "#455a64", 3, 3, 18, 25)
    visto(k, 22, 21, 1.1)


def _norma_andaime(k):                # livro + o andaime em miniatura
    livro(k, "#ef6c00", 2, 3, 16, 25)
    for x in (21, 29):
        linha(k, x, 6, x, 29, k.cinza, 1.6)
    for y in (6, 17, 28):
        linha(k, 21, y, 29, y, k.azul, 1.6)
    linha(k, 21, 17, 29, 6, k.cinza, 1.0)


def rotulo_norma(nome: str) -> tuple[str, str]:
    """Sigla e número curto na capa (30/dez: só a cor separava as capas): "NBR 14762:2010" → ("NBR", "14762")."""
    import re
    sigla = re.split(r"[ \-]", nome)[0]
    if "ASD" in nome and sigla == "AISC":
        return "ASD", "89"
    nums = re.findall(r"[A-Z]?\d+[A-Z]?", nome.split(":")[0])
    if "+" in nome:
        return sigla, nums[0] + "+"
    num = nums[-1] if nums else ""
    return sigla, (num[-2:] if sigla == "AISC" else num)


def _ref_norma(i):
    def f(k):
        livro(k, CORES_NORMA[i % len(CORES_NORMA)], 7, 3, 18, 26)
        from nucleo.normas import NORMAS
        nomes = list(NORMAS)
        if i < len(nomes):
            sigla, num = rotulo_norma(nomes[i])
            k.p.setPen(Qt.NoPen)
            k.p.setBrush(QColor(CORES_NORMA[i % len(CORES_NORMA)]))
            k.p.drawRect(QRectF(10, 4.5, 14, 18))               # tira as linhas do livro sob o texto
            k.p.setBrush(Qt.NoBrush)
            texto(k, 8, 5, 17, 8, sigla, 7 if len(sigla) > 3 else 8, BRANCO)
            texto(k, 8, 13, 17, 9, num, 6 if len(num) > 4 else 8, AMARELO)
        k.pen(k.cinza, 1.0)
        for j in range(i % 4 + 1):                     # marcadores: o 2º sinal da capa, além da cor
            k.p.drawLine(QPointF(10 + 3 * j, 29), QPointF(10 + 3 * j, 31))
    return f


DESENHOS = {"tabela_cargas": _tabela_cargas, "combo_nova": _combo_nova, "combo_editar": _combo_editar,
            "combo_norma": _combo_norma, "combo_sugestao": _combo_sugestao, "combo_tabela": _combo_tabela,
            "tabela_nos": _tabela_nos, "exibicao": _exibicao, "cargas": _cargas, "momento": _momento,
            "concentrada": _concentrada, "conferir_entradas": _conferir_entradas, "cargas_pre": _cargas_pre,
            "fatores_carga": _fatores, "como_calcula": _como_calcula, "verificar_norma": _verificar_norma,
            "norma_andaime": _norma_andaime}
DESENHOS.update({f"ref_norma_{i}": _ref_norma(i) for i in range(len(CORES_NORMA))})


def _todos() -> dict:
    from interface.icones_unicos2 import DESENHOS as D2
    from interface.icones_unicos3 import DESENHOS as D3
    return {**DESENHOS, **D2, **D3}


def _icone_unicos(nome, p, pen, ponto, azul, cinza, laranja) -> bool:
    f = _todos().get(nome)
    if f is None:
        return False
    f(K(p, pen, ponto, azul, cinza, laranja))
    return True

