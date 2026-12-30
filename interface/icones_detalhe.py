"""Ícones da aba 9 Detalhamento (29/dez: "ícones iguais tem que trocar"): grupos Folha, Editar e Exportar aqui; Vistas
em interface/icones_detalhe2 e Anotação em interface/icones_detalhe3. Todos com o prefixo "dt_"; _icone_detalhe
devolve True quando desenhou (cadeia de interface/icones._desenhar)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainterPath

from interface.icones_detalhe_base import (AMARELO, AZUL_CLARO, BRANCO, K, VERMELHO, carimbo, deitada, folha, linha,
                                           mais, olho, pol, ponta, ret, seta, seta_curva, texto)


# ---- Folha --------------------------------------------------------------------------------------------------------
def _conjunto(k):                     # folha com o pórtico em isométrica e a lista de corte embaixo
    folha(k, 3, 2, 24, 28)
    k.pen(k.azul, 1.6)
    k.p.drawPolyline(pol((7, 18), (7, 9), (14, 6), (21, 9), (21, 18)))
    linha(k, 7, 9, 21, 9, k.azul, 1.2)
    linha(k, 14, 6, 14, 14, k.azul, 1.0)
    ret(k, 12, 21, 12, 7, k.cinza, AZUL_CLARO, 1.0)
    linha(k, 12, 24.5, 24, 24.5, k.cinza, 0.9)
    linha(k, 16, 21, 16, 28, k.cinza, 0.9)


def _automatico(k):                   # folha + raio
    folha(k, 2, 2, 22, 28)
    for y in (10, 15, 20):
        linha(k, 6, y, 17, y, k.cinza, 1.2)
    k.p.setBrush(AMARELO)
    k.pen(k.laranja, 1.2)
    k.p.drawPolygon(pol((24, 9), (17, 21), (22, 21), (19, 31), (29, 16), (24, 16), (28, 9)))
    k.p.setBrush(Qt.NoBrush)


def _nova(k):                         # folha em branco + selo de +
    folha(k, 3, 2, 21, 27)
    mais(k, 23, 24, 6.5)


def _prancha(k):                      # prancha deitada com a malha de eixos e as bolhas
    deitada(k, 2, 5, 28, 22)
    for x in (9, 16, 23):
        linha(k, x, 13, x, 25, k.cinza, 0.9, Qt.DashDotLine)
        k.pen(k.azul, 1.3)
        k.p.setBrush(BRANCO)
        k.p.drawEllipse(QPointF(x, 10.5), 2.8, 2.8)
        k.p.setBrush(Qt.NoBrush)
    linha(k, 5, 20, 27, 20, k.laranja, 1.6)


def _unica(k):                        # folha deitada com 4 vistas
    deitada(k, 2, 5, 28, 22)
    for x, y in ((5, 8), (17, 8), (5, 17), (17, 17)):
        ret(k, x, y, 10, 7, k.azul, AZUL_CLARO, 1.2)


def _tamanho(k):                      # retângulos encaixados (A4 ⊂ A3 ⊂ A2) e a diagonal de medida
    for w, h in ((28, 24), (20, 17), (13, 11)):
        ret(k, 2, 30 - h, w, h, k.cinza, BRANCO if w == 28 else None, 1.3)
    seta(k, 5, 27, 27, 9, k.azul, 1.6, 4.5, duas=True)


def _formato(nome):                   # folha deitada do tamanho relativo (A0 a maior) com A0…A4 escrito
    i = int(nome[1])

    def f(k):
        w, h = 28 - 3 * i, 22 - 2 * i
        deitada(k, 2, 29 - h, w, h)
        texto(k, 2, 29 - h, w, h, nome, 12, k.azul)
    return f


def _paisagem(k):
    ret(k, 2, 8, 28, 17, k.cinza, AZUL_CLARO, 1.5)
    seta(k, 6, 16.5, 26, 16.5, k.azul, 1.8, 5.0, duas=True)


def _retrato(k):
    ret(k, 8, 2, 16, 28, k.cinza, AZUL_CLARO, 1.5)
    seta(k, 16, 6, 16, 26, k.azul, 1.8, 5.0, duas=True)


def _modelo(k):                       # moldura + carimbo
    carimbo(k, 2, 5, 28, 22)


def _modelo_padrao(k):                # moldura + seta de voltar
    carimbo(k, 2, 9, 28, 21)
    c = QPainterPath(QPointF(20, 7))
    c.quadTo(QPointF(14, -2), QPointF(7, 6))
    k.pen(k.laranja, 2.2)
    k.p.drawPath(c)
    ponta(k, 10, 2, 6, 8, k.laranja, 5.0)


def _modelo_abrir(k):                 # moldura + pasta amarela
    carimbo(k, 6, 2, 24, 19)
    k.pen(k.laranja, 1.3)
    k.p.setBrush(AMARELO)
    k.p.drawPolygon(pol((2, 15), (8, 15), (10, 17), (18, 17), (18, 30), (2, 30)))
    k.p.setBrush(Qt.NoBrush)


def _modelo_salvar(k):                # moldura + disquete
    carimbo(k, 2, 2, 24, 19)
    ret(k, 16, 15, 14, 15, k.cinza, QColor("#e3f2fd"), 1.3)
    ret(k, 19, 15, 8, 5, k.azul, k.azul, 1.0)
    ret(k, 19, 24, 8, 6, k.cinza, BRANCO, 1.0)



# ---- Editar -------------------------------------------------------------------------------------------------------
def _desfazer(k):
    folha(k, 8, 4, 18, 25)
    seta_curva(k, True, k.laranja)


def _refazer(k):
    folha(k, 6, 4, 18, 25)
    seta_curva(k, False, k.azul)


def _apagar(k):                       # folha + X vermelho
    folha(k, 3, 2, 20, 27)
    for y in (10, 15, 20):
        linha(k, 7, y, 17, y, k.cinza, 1.2)
    linha(k, 18, 18, 29, 29, VERMELHO, 3.2)
    linha(k, 29, 18, 18, 29, VERMELHO, 3.2)


def _mostrar_ocultos(k):              # olho sobre um traço tracejado
    linha(k, 3, 26, 29, 26, k.cinza, 1.4, Qt.DashLine)
    olho(k, 16, 14, 13)


# ---- Exportar -----------------------------------------------------------------------------------------------------
def _faixa(k, rotulo, cor, y=14):
    ret(k, 1, y, 24, 11, cor, cor, 1.0)
    texto(k, 1, y, 24, 11, rotulo, 9, BRANCO)


def _pdf(k):
    folha(k, 6, 2, 22, 28)
    _faixa(k, "PDF", VERMELHO)


def _pdf_sem_ass(k):                  # PDF com a linha da assinatura vazia (riscada)
    folha(k, 6, 2, 22, 28)
    _faixa(k, "PDF", VERMELHO, 6)
    linha(k, 9, 26, 25, 26, k.cinza, 1.2)
    c = QPainterPath(QPointF(10, 23))
    c.cubicTo(QPointF(13, 17), QPointF(15, 27), QPointF(18, 21))
    c.cubicTo(QPointF(20, 18), QPointF(21, 25), QPointF(24, 22))
    k.pen(k.azul, 1.4)
    k.p.drawPath(c)
    linha(k, 9, 29, 26, 17, VERMELHO, 2.2)


def _dxf(k):
    folha(k, 6, 2, 22, 28)
    _faixa(k, "DXF", k.azul)
    linha(k, 10, 28, 24, 28, k.cinza, 1.0)
    linha(k, 24, 28, 24, 26, k.cinza, 1.0)


DESENHOS = {"dt_conjunto": _conjunto, "dt_automatico": _automatico, "dt_nova": _nova, "dt_prancha": _prancha,
            "dt_unica": _unica, "dt_tamanho": _tamanho, "dt_paisagem": _paisagem, "dt_retrato": _retrato,
            "dt_modelo": _modelo, "dt_modelo_padrao": _modelo_padrao, "dt_modelo_abrir": _modelo_abrir,
            "dt_modelo_salvar": _modelo_salvar, "dt_desfazer": _desfazer, "dt_refazer": _refazer, "dt_apagar": _apagar,
            "dt_mostrar_ocultos": _mostrar_ocultos, "dt_pdf": _pdf, "dt_pdf_sem_ass": _pdf_sem_ass, "dt_dxf": _dxf}
DESENHOS.update({f"dt_formato_{f}": _formato(f) for f in ("A0", "A1", "A2", "A3", "A4")})


def _todos() -> dict:
    from interface.icones_detalhe2 import DESENHOS as D2
    from interface.icones_detalhe3 import DESENHOS as D3
    return {**DESENHOS, **D2, **D3}


def _icone_detalhe(nome, p, pen, ponto, azul, cinza, laranja) -> bool:
    if not nome.startswith("dt_"):
        return False
    f = _todos().get(nome)
    if f is None:
        return False
    f(K(p, pen, ponto, azul, cinza, laranja))
    return True
