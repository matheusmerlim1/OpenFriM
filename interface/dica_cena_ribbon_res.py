"""Cenas dos botões das abas 7 Resultados e 8 Referência que caíam na animação genérica (23/dez):

- Analisar chumbador: a placa de base nos chumbadores, as reações (tração e cortante) e a razão;
- Diagnóstico: a barra que não passa fica vermelha e a lista diz por quê e o que fazer;
- Relatório: o resultado vira documento (Word, SMath, Excel) com tabela e figura;
- Lista de material: as peças do pórtico viram itens com quantidade, título, comprimento e massa;
- Tabelas: as tabelas do SAP2000 (Joint Displacements: Joint, OutputCase, U1, U2, U3);
- Como o programa calcula: esforço ÷ resistência → o fator 0 a 1 da escala de cores;
- Cada norma da aba Referência: a página daquela norma (título, método/γ e a equação de interação) e o passo a
  passo da barra mais solicitada."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt

from interface.dica_cena import Cena
from interface.dica_cena_util import CONCRETO, celula, etiqueta, janela, tabela
from interface.dica_quadro import COR, EXISTE, cor_razao, parte

LEG = QPointF(130, 130)
_PORT = (((0.1, 0.88, 0.1, 0.2), 0.42), ((0.1, 0.2, 0.5, 0.2), 1.12), ((0.5, 0.2, 0.5, 0.88), 0.66))


def _portico(q, cor_de, dx=0.0, esc=1.0, w=2.6):
    for i, ((x0, y0, x1, y1), r) in enumerate(_PORT):
        q.linha(q.px(dx + x0 * esc, y0), q.px(dx + x1 * esc, y1), cor_de(i, r), w)


# ---- Analisar chumbador ----------------------------------------------------------------------------------------------
CHUMBADOR = Cena((("espera", 0.2), ("mostra", "reacao", 0.7), ("mostra", "cone", 0.7), ("mostra", "razao", 0.4)),
                 cursor=False)


def chumbador(q):
    """Quadro do Analisar chumbador."""
    e = q.e
    q.poligono([QPointF(10, 84), QPointF(160, 84), QPointF(160, 132), QPointF(10, 132)], CONCRETO, 255,
               borda="#78909c")
    q.linha(QPointF(40, 82), QPointF(130, 82), "#455a64", 5.0)                     # placa de base
    q.linha(QPointF(85, 80), QPointF(85, 12), COR["viga"], 9.0)                    # pilar
    for x in (52, 118):
        q.linha(QPointF(x, 74), QPointF(x, 118), "#37474f", 2.4)
        q.linha(QPointF(x, 118), QPointF(x + 6, 118), "#37474f", 2.4)
    if e.tem("reacao"):
        s = e.s("reacao")
        q.seta(QPointF(85, 46), QPointF(85, 46 - 26 * s), COR["carga"], 2.2)
        q.seta(QPointF(110, 70), QPointF(110 + 30 * s, 70), COR["carga"], 2.2)
        q.texto(QPointF(85, 14), "T", COR["carga"], fundo=False)
    if e.tem("cone"):
        s = e.s("cone")
        for x in (52, 118):
            q.poligono([QPointF(x, 118), QPointF(x - 28 * s, 84), QPointF(x + 28 * s, 84)], "#e53935", 60)
    if e.tem("razao"):
        etiqueta(q, QPointF(210, 40), "razão 0,64 ✓", "#2e7d32")
        q.texto(QPointF(210, 64), "ACI 318-19 Cap. 17", "#37474f")
    q.rotulo([("reacao", LEG, "reações do apoio"), ("cone", LEG, "arrancamento do concreto")])


# ---- Diagnóstico -----------------------------------------------------------------------------------------------------
DIAGNOSTICO = Cena((("espera", 0.2), ("mostra", "pior", 0.6), ("mostra", "lista", 0.6), ("mostra", "sugere", 0.6)),
                   cursor=False)


def diagnostico(q):
    """Quadro do Diagnóstico: o que falha e o que fazer."""
    e = q.e
    _portico(q, lambda i, r: ("#e53935" if r > 1 else cor_razao(r)) if e.tem("pior") else EXISTE, esc=0.9)
    if e.tem("pior"):
        q.texto(q.px(0.27, 0.1), "1,12", "#c62828", negrito=True)
    linhas = [["viga: 1,12 > 1"], ["flexão (F2)"]]
    if e.tem("sugere"):
        linhas.append(["W200x22 passa (0,86)"])
    area = janela(q, 140, 10, 114, 76, "Diagnóstico", e.s("lista"))
    if area is not None:
        tabela(q, area.x(), area.y() + 2, [110], ["o que falha / o que fazer"], linhas,
               destaque=2 if e.tem("sugere") else 0)
    q.rotulo([("pior", LEG, "a barra que não passa"), ("sugere", LEG, "e o próximo perfil que passa")])


# ---- Relatório -------------------------------------------------------------------------------------------------------
RELATORIO = Cena((("espera", 0.2), ("mostra", "word", 0.5), ("mostra", "smath", 0.5), ("mostra", "excel", 0.5)),
                 cursor=False)
_DOCS = (("word", "Word", "#1565c0"), ("smath", "SMath", "#6a1b9a"), ("excel", "Excel", "#2e7d32"))


def relatorio(q):
    """Quadro do Relatório: o resultado vira documento nos formatos escolhidos."""
    e = q.e
    _portico(q, lambda i, r: cor_razao(min(r, 0.99)), esc=0.6, w=2.0)
    for k, (nome, rot, cor) in enumerate(_DOCS):
        s = e.s(nome)
        if s <= 0:
            continue
        x, y = 100 + 50 * k, 30 + 10 * (1 - s)
        r = QRectF(x, y, 42, 56)
        q.poligono([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()], "#ffffff", 255, borda=cor, w=1.4)
        for i in range(3):
            q.linha(QPointF(x + 5, y + 10 + 6 * i), QPointF(x + 37, y + 10 + 6 * i), "#b0bec5", 1.0)
        q.poligono([QPointF(x + 6, y + 30), QPointF(x + 36, y + 30), QPointF(x + 36, y + 48), QPointF(x + 6, y + 48)],
                   cor_razao(0.3 + 0.3 * k), 160)
        etiqueta(q, QPointF(x + 21, y + 66), rot, cor)
    q.texto(LEG, "nos formatos escolhidos por último", "#37474f")


# ---- Lista de material -----------------------------------------------------------------------------------------------
LISTA = Cena((("espera", 0.2), ("mostra", "tab", 1.0), ("mostra", "total", 0.5)), cursor=False)


def lista_material(q):
    """Quadro da Lista de material: as peças do pórtico viram itens (quantidade, título, comprimento, massa)."""
    e = q.e
    _portico(q, lambda i, r: EXISTE, esc=0.45, w=2.2)
    area = janela(q, 92, 6, 162, 92, "Lista de material", 1.0)
    tabela(q, area.x(), area.y() + 2, [18, 58, 40, 42], ["Qtd", "Título", "L (mm)", "kg"],
           [["2", "Pilar W150", "3000", "67,5"], ["1", "Viga W150", "4000", "90,0"]], vis=e.s("tab"), h=12)
    if e.tem("total"):
        etiqueta(q, QPointF(200, 112), "Total 225 kg · 8,9 m²", "#2e7d32")
    q.texto(QPointF(10, 124), "como a lista de corte do SOLIDWORKS", "#37474f", fundo=False)


# ---- Tabelas ---------------------------------------------------------------------------------------------------------
TABELAS = Cena((("espera", 0.2), ("mostra", "tab", 1.0), ("mostra", "excel", 0.5)), cursor=False)


def tabelas_res(q):
    """Quadro do Tabelas: Joint Displacements com as colunas do SAP2000."""
    e = q.e
    area = janela(q, 6, 6, 248, 104, "Joint Displacements", 1.0)
    tabela(q, area.x(), area.y() + 2, [34, 64, 48, 48, 50], ["Joint", "OutputCase", "U1 (mm)", "U2 (mm)", "U3 (mm)"],
           [["1", "COMB1", "0,00", "0,00", "0,00"], ["2", "COMB1", "3,41", "0,02", "-0,85"],
            ["3", "COMB1", "3,39", "0,01", "-1,12"], ["4", "COMB1", "0,00", "0,00", "0,00"]], vis=e.s("tab"), h=12)
    if e.tem("excel"):
        etiqueta(q, QPointF(210, 124), "exporta para Excel", "#2e7d32")
    q.texto(QPointF(80, 124), "nomes e campos do SAP2000", "#37474f", fundo=False)


# ---- Como o programa calcula -----------------------------------------------------------------------------------------
COMO = Cena((("espera", 0.2), ("mostra", "esf", 0.6), ("mostra", "conta", 0.6), ("mostra", "cor", 0.8)), cursor=False)


def como_calcula(q):
    """Quadro do Como o programa calcula: esforço ÷ resistência = fator 0–1 → cor da barra."""
    e = q.e
    _portico(q, lambda i, r: cor_razao(min(r * 0.8, 0.99)) if parte(e.s("cor"), i, 3) > 0 else EXISTE, esc=0.8)
    if e.tem("esf"):
        q.texto(QPointF(180, 22), "esforço Sd = 85 kN·m", "#b71c1c")
    if e.tem("conta"):
        q.texto(QPointF(180, 44), "resistência Rd = 120 kN·m", "#1565c0")
        q.texto(QPointF(180, 66), "Sd / Rd = 0,71", "#263238", negrito=True)
    if e.tem("cor"):
        for k in range(5):
            q.poligono([QPointF(140 + 22 * k, 84), QPointF(162 + 22 * k, 84), QPointF(162 + 22 * k, 96),
                        QPointF(140 + 22 * k, 96)], cor_razao(k / 5 + 0.05), 255)
        q.texto(QPointF(140, 106), "0", "#37474f", fundo=False)
        q.texto(QPointF(250, 106), "1", "#37474f", fundo=False)


# ---- Referência: uma cena por norma ----------------------------------------------------------------------------------
_EQ = {"AISC 360-16": "H1-1: Pr/Pc + 8/9·Mr/Mc ≤ 1", "AISC 360-22": "H1-1: Pr/Pc + 8/9·Mr/Mc ≤ 1",
       "NBR 8800:2008": "5.5.1.2: NSd/NRd + 8/9·MSd/MRd ≤ 1", "NBR 14762:2010": "9.9: N/NRd + Mx/MxRd + My/MyRd ≤ 1",
       "NBR 8800 + NBR 14762": "vale a maior razão das duas", "AISC ASD 1989": "H1: fa/Fa + fb/Fb ≤ 1",
       "API RP 2A-WSD": "6.3: fa/Fa + fb/Fb ≤ 1 (tubos)", "DNV-OS-C101 (LRFD)": "Rd = Rk / γm",
       "EN 12811-1:2003": "abraçadeiras: Tabela C.1"}
REFERENCIA = Cena((("espera", 0.2), ("mostra", "pagina", 0.5), ("mostra", "fator", 0.5), ("mostra", "eq", 0.5),
                   ("mostra", "barra", 0.8)), cursor=False)


def _referencia(q, nome: str, titulo: str, metodo: str):
    """Quadro da página de referência da norma `nome`."""
    e = q.e
    area = janela(q, 6, 6, 160, 116, titulo, e.s("pagina"))
    if area is not None:
        y = area.y() + 4
        for k, (parte_, txt, cor) in enumerate((("fator", "fatores: " + metodo, "#0d47a1"),
                                                ("eq", _EQ.get(nome, "equações da norma"), "#263238"),
                                                ("barra", "passo a passo da barra mais solicitada", "#37474f"))):
            if e.tem(parte_):
                celula(q, QRectF(area.x() + 2, y + 22 * k, area.width() - 4, 16), txt, cor, alinh=Qt.AlignLeft)
    _portico(q, lambda i, r: ("#e53935" if r > 1 and e.tem("barra") else EXISTE), dx=0.68, esc=0.6, w=2.2)
    if e.tem("barra"):
        etiqueta(q, q.px(0.82, 0.08), "1,12", "#c62828")


def cenas_referencia() -> dict:
    """Uma cena por botão da aba 8 Referência (nome do botão → chave "ref:<nome>")."""
    from functools import partial
    from nucleo.normas import NORMAS
    from nucleo.normas import en12811 as EN
    d = {f"ref:{n}": (REFERENCIA, partial(_referencia, nome=n, titulo=v["titulo"], metodo=v["metodos"][0]))
         for n, v in NORMAS.items()}
    d[f"ref:{EN.NOME}"] = (REFERENCIA, partial(_referencia, nome=EN.NOME, titulo=EN.NOME, metodo="γM da EN 12811-1"))
    return d


CENAS = {"chumbador": (CHUMBADOR, chumbador), "diagnostico": (DIAGNOSTICO, diagnostico),
         "relatorio": (RELATORIO, relatorio), "tabelas_res": (TABELAS, tabelas_res),
         "lista_material": (LISTA, lista_material),
         "como_calcula": (COMO, como_calcula)}
