"""Ícones próprios (2ª parte, 29/dez): esforços (P, V2, V3, T, M2, M3) e tensões (normal, axial, flexão, von Mises)
da aba 7, combinar em treliça, cargas EN 12811-1 e as abraçadeiras da aba 3, sapata, cascas e malha, os formatos do
Relatório e Mostrar lista de material."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath

from interface.icones_detalhe_base import BRANCO, VERDE, VERMELHO, folha, linha, olho, pol, ponta, ret, seta, texto
from interface.icones_unicos import tabela, visto

AZ = QColor(21, 101, 192, 110)
LA = QColor(239, 108, 0, 120)
VE = QColor(46, 125, 50, 120)
RX = QColor(106, 27, 154, 120)


def _area(k, pts, cor, borda):
    k.pen(borda, 1.4)
    k.p.setBrush(cor)
    k.p.drawPolygon(pol(*pts))
    k.p.setBrush(Qt.NoBrush)


def _eixo(k, y=16):
    linha(k, 3, y, 29, y, k.cinza, 2.0)


# ---- esforços e tensões ---------------------------------------------------------------------------------------------
def _esf_P(k):                        # normal: faixa constante
    _eixo(k)
    _area(k, ((3, 16), (3, 7), (29, 7), (29, 16)), AZ, k.azul)
    texto(k, 3, 18, 26, 12, "P", 11, k.azul)


def _esf_V2(k):                       # cortante: reta passando pelo zero (+ em cima, − embaixo)
    _eixo(k)
    _area(k, ((3, 16), (3, 6), (16, 16)), LA, k.laranja)
    _area(k, ((16, 16), (29, 26), (29, 16)), LA, k.laranja)


def _esf_V3(k):                       # a outra cortante: degrau
    _eixo(k)
    _area(k, ((3, 16), (3, 9), (16, 9), (16, 16)), VE, VERDE)
    _area(k, ((16, 16), (16, 23), (29, 23), (29, 16)), VE, VERDE)


def _esf_T(k):                        # torção: barra com as setas girando em volta
    linha(k, 2, 16, 30, 16, k.azul, 4.0)
    for x in (9, 23):
        k.pen(k.laranja, 1.8)
        k.p.drawArc(QRectF(x - 4, 8, 8, 16), 60 * 16, 240 * 16)
        ponta(k, x - 1, 24.5, x + 3, 23, k.laranja, 4.0)


def _esf_M(cor, borda, cima):
    def f(k):
        _eixo(k)
        c = QPainterPath(QPointF(3, 16))
        c.quadTo(QPointF(16, 16 + (-22 if cima else 22)), QPointF(29, 16))
        k.pen(borda, 1.4)
        k.p.setBrush(cor)
        k.p.drawPath(c)
        k.p.setBrush(Qt.NoBrush)
    return f


def _secao(k):                        # a seção (traço vertical) onde as tensões atuam
    linha(k, 8, 4, 8, 28, k.cinza, 2.4)


def _ten_normal(k):                   # trapézio (axial + flexão)
    _secao(k)
    _area(k, ((8, 4), (28, 4), (16, 28), (8, 28)), AZ, k.azul)


def _ten_axial(k):                    # setas iguais
    _secao(k)
    for y in (7, 13, 19, 25):
        seta(k, 9, y, 27, y, k.azul, 1.6, 4.0)


def _ten_flexao(k):                   # gravata: tração de um lado em cima, compressão do outro embaixo
    linha(k, 16, 3, 16, 29, k.cinza, 2.4)
    _area(k, ((16, 16), (29, 3), (16, 3)), LA, k.laranja)
    _area(k, ((16, 16), (3, 29), (16, 29)), LA, k.laranja)


def _ten_mises(k):                    # anéis de cor (mancha de tensão equivalente)
    for r, cor in ((13, "#1e88e5"), (9, "#43a047"), (5.5, "#fdd835"), (2.5, "#e53935")):
        k.p.setPen(Qt.NoPen)
        k.p.setBrush(QColor(cor))
        k.p.drawEllipse(QPointF(16, 16), r, r * 0.85)
    k.p.setBrush(Qt.NoBrush)


# ---- aba 3: treliça, andaime, abraçadeiras ---------------------------------------------------------------------------
def _combinar_trelica(k):             # barras soltas → uma treliça (banzos + diagonais)
    for y in (6, 12):
        linha(k, 3, y, 13, y, k.cinza, 2.0)
    seta(k, 14, 9, 20, 9, k.laranja, 1.6, 4.0)
    linha(k, 3, 20, 29, 20, k.azul, 2.0)
    linha(k, 3, 29, 29, 29, k.azul, 2.0)
    k.pen(k.azul, 1.3)
    k.p.drawPolyline(pol((3, 29), (9.5, 20), (16, 29), (22.5, 20), (29, 29)))


def _cargas_andaime(k):               # plataforma do andaime com as setas de carga
    for x in (5, 27):
        linha(k, x, 14, x, 30, k.cinza, 1.8)
    linha(k, 3, 14, 29, 14, k.azul, 3.0)
    linha(k, 5, 30, 27, 14, k.cinza, 1.0)
    for x in (8, 16, 24):
        seta(k, x, 1, x, 12, k.laranja, 1.6, 4.0)


def _cruz(k):
    """Dois tubos que se cruzam (nó de andaime)."""
    linha(k, 3, 16, 29, 16, k.cinza, 3.4)
    linha(k, 16, 3, 16, 29, k.cinza, 3.4)


def _abrac(k, x=16, y=16, cor=None, r=4.0):
    k.pen(cor or k.laranja, 2.0)
    k.p.setBrush(BRANCO)
    k.p.drawEllipse(QPointF(x, y), r, r)
    k.p.setBrush(Qt.NoBrush)


def _abrac_verificar(k):
    _cruz(k)
    _abrac(k, 11, 16)
    visto(k, 23, 24, 0.9)


def _abrac_analisar(k):               # abraçadeira + barra de fator (verde → vermelho)
    linha(k, 3, 12, 29, 12, k.cinza, 3.0)
    linha(k, 12, 3, 12, 22, k.cinza, 3.0)
    _abrac(k, 12, 12)
    for i, cor in enumerate(("#43a047", "#fdd835", "#fb8c00", "#e53935")):
        ret(k, 4 + 6 * i, 25, 6, 5, QColor(cor), QColor(cor), 0.8)


def _abrac_todas(k):                  # uma abraçadeira por nó, cada uma com a sua cor de fator
    for x in (8, 24):
        linha(k, x, 3, x, 29, k.cinza, 2.4)
    for y in (8, 24):
        linha(k, 3, y, 29, y, k.cinza, 2.4)
    for (x, y), cor in zip(((8, 8), (24, 8), (8, 24), (24, 24)), ("#43a047", "#fdd835", "#43a047", "#fb8c00")):
        _abrac(k, x, y, QColor(cor), 3.2)


def _abrac_maior(k):                  # só uma, em vermelho, com o destaque
    _cruz(k)
    _abrac(k, 16, 16, VERMELHO, 5.0)
    k.pen(VERMELHO, 1.0, Qt.DashLine)
    k.p.drawEllipse(QPointF(16, 16), 10, 10)


def _abrac_ponto(k):                  # o cursor clicando na conexão
    _cruz(k)
    _abrac(k, 16, 16)
    k.pen(k.cinza, 1.0)
    k.p.setBrush(BRANCO)
    k.p.drawPolygon(pol((19, 19), (19, 31), (22, 28), (25, 32), (27, 31), (24, 27), (28, 27)))
    k.p.setBrush(Qt.NoBrush)


def _abrac_ocultar(k):
    _cruz(k)
    _abrac(k, 8, 16, None, 3.2)
    olho(k, 20, 23, 8, riscado=True)


# ---- concreto, cascas -----------------------------------------------------------------------------------------------
def _sapata(k, fundo="#cfd8dc", x=0):
    ret(k, 12 + x, 3, 8, 14, k.cinza, QColor("#b0bec5"), 1.4)
    k.pen(k.cinza, 1.4)
    k.p.setBrush(QColor(fundo))
    k.p.drawPolygon(pol((3 + x, 25), (12 + x, 17), (20 + x, 17), (29 + x, 25), (29 + x, 29), (3 + x, 29)))
    k.p.setBrush(Qt.NoBrush)


def _sapata_mostrar(k):               # sapata realçada em azul (o que fica na vista) e o olho grande
    _sapata(k, "#90caf9")
    olho(k, 22, 9, 9.5)


def _sapata_verificar(k):             # sapata (verde: passou na verificação) e o visto grande
    _sapata(k, "#a5d6a7", -2)
    visto(k, 24, 8, 1.1)


def _casca_config(k):                 # casca com a malha e a engrenagem
    k.pen(k.azul, 1.4)
    k.p.setBrush(QColor(120, 170, 230, 90))
    k.p.drawPolygon(pol((2, 22), (9, 10), (26, 10), (19, 22)))
    k.p.setBrush(Qt.NoBrush)
    for t in (0.33, 0.66):
        linha(k, 2 + 17 * t, 22, 9 + 17 * t, 10, k.azul, 0.8)
        linha(k, 2 + 7 * t, 22 - 12 * t, 19 + 7 * t, 22 - 12 * t, k.azul, 0.8)
    k.pen(k.cinza, 2.6)
    for i in range(8):
        a = i * math.pi / 4
        k.p.drawLine(QPointF(24 + 4 * math.cos(a), 24 + 4 * math.sin(a)),
                     QPointF(24 + 7 * math.cos(a), 24 + 7 * math.sin(a)))
    k.pen(k.cinza, 1.6)
    k.p.setBrush(BRANCO)
    k.p.drawEllipse(QPointF(24, 24), 4.5, 4.5)
    k.p.setBrush(Qt.NoBrush)


def _ver_malha(k):                    # malha triangular com uma região em laranja
    ret(k, 3, 3, 26, 26, k.azul, None, 1.6)
    for v in (11.7, 20.3):
        linha(k, v, 3, v, 29, k.azul, 0.9)
        linha(k, 3, v, 29, v, k.azul, 0.9)
    for x in (3, 11.7, 20.3):
        for y in (3, 11.7, 20.3):
            linha(k, x, y + 8.7, x + 8.7, y, k.azul, 0.6)
    k.p.setPen(Qt.NoPen)
    k.p.setBrush(LA)
    k.p.drawRect(QRectF(11.7, 11.7, 8.6, 8.6))
    k.p.setBrush(Qt.NoBrush)


# ---- relatório e lista ----------------------------------------------------------------------------------------------
REL = {"word": ("#1565c0", "W"), "smath": ("#43a047", "S"), "pptx": ("#d84315", "P"), "excel": ("#1b5e20", "X"),
       "sap": ("#6a1b9a", "SAP"), "andaime": ("#00838f", "A")}


def _rel_texto(k):                    # Word: linhas de texto
    for y in (8, 12, 17, 22, 26):
        linha(k, 19, y, 26, y, k.cinza, 1.2)


def _rel_grade(k):                    # Excel: planilha (grade)
    ret(k, 17, 6, 10, 21, QColor("#1b5e20"), QColor("#e8f5e9"), 1.0)
    for y in (11.25, 16.5, 21.75):
        linha(k, 17, y, 27, y, QColor("#1b5e20"), 0.8)
    linha(k, 22, 6, 22, 27, QColor("#1b5e20"), 0.8)


def _rel_formula(k):                  # SMath: fração e o "=" das equações
    linha(k, 18, 9, 26, 9, k.cinza, 1.2)
    linha(k, 18, 12, 26, 12, k.cinza, 1.2)
    linha(k, 18, 19, 26, 19, QColor("#43a047"), 1.6)
    k.ponto(22, 16, QColor("#43a047"))
    k.ponto(22, 22.5, QColor("#43a047"))


def _rel_slide(k):                    # PowerPoint: slide com a imagem (montanha e sol)
    ret(k, 17, 7, 10, 9, QColor("#d84315"), QColor("#fbe9e7"), 1.0)
    k.pen(QColor("#d84315"), 1.0)
    k.p.setBrush(QColor("#ff8a65"))
    k.p.drawPolygon(pol((17, 16), (21, 10), (24, 13), (27, 16)))
    k.p.setBrush(Qt.NoBrush)
    linha(k, 18, 21, 26, 21, k.cinza, 1.2)
    linha(k, 18, 25, 24, 25, k.cinza, 1.2)


def _rel_portico(k):                  # SAP2000: pórtico com os apoios
    for x in (19, 26):
        linha(k, x, 9, x, 25, QColor("#6a1b9a"), 1.8)
    linha(k, 19, 9, 26, 9, QColor("#6a1b9a"), 1.8)
    linha(k, 17, 26, 28, 26, k.cinza, 1.4)


def _rel_andaime(k):                  # Memória do andaime: montantes, travessas e a diagonal
    for x in (19, 26):
        linha(k, x, 6, x, 27, QColor("#00838f"), 1.6)
    for y in (6, 13.5, 21, 27):
        linha(k, 19, y, 26, y, QColor("#00838f"), 1.2)
    linha(k, 19, 21, 26, 13.5, k.laranja, 1.2)
    linha(k, 19, 13.5, 26, 6, k.laranja, 1.2)


CONTEUDO_REL = {"word": _rel_texto, "excel": _rel_grade, "smath": _rel_formula, "pptx": _rel_slide,
                "sap": _rel_portico, "andaime": _rel_andaime}


def _rel(chave):
    cor, letra = REL[chave]

    def f(k):
        folha(k, 8, 2, 21, 28)
        CONTEUDO_REL[chave](k)                   # o que tem na folha (30/dez: só a letra mudava)
        c = QColor(cor)
        k.pen(c.darker(120), 1.0)
        k.p.setBrush(c)
        k.p.drawRoundedRect(QRectF(2, 9, 15, 14), 2, 2)
        k.p.setBrush(Qt.NoBrush)
        texto(k, 2, 9, 15, 14, letra, 7 if len(letra) > 1 else 11, BRANCO)
    return f


def _lista_mostrar(k):
    tabela(k, 2, 2, 22, 20, 3, 6)
    olho(k, 21, 23, 9)


DESENHOS = {"esf_P": _esf_P, "esf_V2": _esf_V2, "esf_V3": _esf_V3, "esf_T": _esf_T,
            "esf_M2": _esf_M(VE, VERDE, False), "esf_M3": _esf_M(AZ, QColor("#1565c0"), True),
            "ten_normal": _ten_normal, "ten_axial": _ten_axial, "ten_flexao": _ten_flexao, "ten_mises": _ten_mises,
            "combinar_trelica": _combinar_trelica, "cargas_andaime": _cargas_andaime,
            "abrac_verificar": _abrac_verificar, "abrac_analisar": _abrac_analisar, "abrac_todas": _abrac_todas,
            "abrac_maior": _abrac_maior, "abrac_ponto": _abrac_ponto, "abrac_nenhum": _abrac_ocultar,
            "sapata_mostrar": _sapata_mostrar, "sapata_verificar": _sapata_verificar,
            "casca_config": _casca_config, "ver_malha": _ver_malha, "lista_mostrar": _lista_mostrar}
DESENHOS.update({"rel_" + c: _rel(c) for c in REL})
# variantes dos menus de Esforços e Tensões da aba 7 (texto do item → ícone)
VARIANTE = {"P — força normal": "esf_P", "V2 — cortante": "esf_V2", "V3 — cortante": "esf_V3", "T — torção": "esf_T",
            "M2 — momento (eixo 2)": "esf_M2", "M3 — momento (eixo 3)": "esf_M3", "Tensão normal": "ten_normal",
            "Tensão axial": "ten_axial", "Tensão de flexão": "ten_flexao", "Tensão de von Mises": "ten_mises"}
