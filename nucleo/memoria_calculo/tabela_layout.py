"""Leiaute das tabelas da memória no Word: largura de cada coluna pelo conteúdo, tabela estreita dividida em duas
lado a lado, ordem das linhas, cabeçalho repetido, linha que não se parte e tabela inteira na página (separado de
documento.py, que monta o _Doc)."""
from __future__ import annotations

import functools
import math
import re


LARGURA_UTIL_CM = 16.5          # A4 menos as margens (2,5 + 2,0 cm)
MIN_LINHAS_DIVIDIR = 10         # acima disto, tabela estreita vira duas lado a lado
LINHAS_DUPLA_FOLHA = 45        # linhas de cada metade da tabela lado a lado que cabem numa folha
LINHAS_CURTA = 25               # tabela até este nº de linhas não se divide entre folhas (21/dez)


def largura_estimada(cab, linhas, fonte: float) -> float:
    """Largura (cm) da tabela pelo texto mais longo de cada coluna (Arial: ~0,155 cm por caractere a 8 pt)."""
    cw = 0.155 * fonte / 8
    return sum(max(len(str(x)) for x in col) * cw + 0.25 for col in zip(cab, *linhas))


def fonte_para_dividir(cab, linhas, fonte: float, largura: float = LARGURA_UTIL_CM) -> float | None:
    """Fonte com que a tabela cabe em meia largura (a pedida ou 7 pt), ou None (fica inteira)."""
    if len(linhas) <= MIN_LINHAS_DIVIDIR:
        return None
    for f in dict.fromkeys((fonte, min(fonte, 7))):
        if largura_estimada(cab, linhas, f) <= largura / 2 - 0.2:
            return f
    return None


ORDENAR = ("Barra", "Nó", "Apoio", "Elemento", "Junta", "Nó/Barra")   # 1ª coluna: linhas em ordem crescente


def _num(x) -> float:
    m = re.search(r"\d+", str(x))
    return float(m.group()) if m else math.inf


def ordenar(cab, linhas) -> list:
    """Tabela de barras ou nós (1ª coluna em ORDENAR): linhas em ordem crescente do número (21/dez)."""
    if not cab or str(cab[0]).split(" (")[0].strip() not in ORDENAR:
        return list(linhas)
    return sorted(linhas, key=lambda lin: _num(lin[0]) if lin else math.inf)


def _cabecalho_repetido(t):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    trPr = t.rows[0]._tr.get_or_add_trPr()
    if trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


@functools.lru_cache(maxsize=1 << 16)
def _em(t: str) -> float:
    """Largura do texto em em (Arial): maiúsculas, algarismos e símbolos ~0,67; minúsculas ~0,52; i/l/. ~0,28.
    Guardada por texto (rodada 13 de tempo: as tabelas de barras repetem os mesmos textos milhares de vezes)."""
    return sum(0.28 if c in "il.,:;|'!" else 0.67 if (c.isupper() or c.isdigit() or not c.isalpha()) and c != " "
               else 0.3 if c == " " else 0.52 for c in t)


def larguras_conteudo(cab, linhas, fonte: float, util: float = LARGURA_UTIL_CM) -> list[float]:
    """Largura (cm) de cada coluna pelo conteúdo (21/dez): coluna de texto curto fica estreita e a de texto longo
    ganha o espaço, sem quebrar palavra. Cabe inteira: cada coluna no seu texto mais longo; não cabe: cada uma na
    sua palavra mais longa e a sobra repartida pelo que falta a cada uma para ficar numa linha só."""
    em, pad = 0.0353 * fonte, 0.45                     # 1 em (cm) na fonte; margens da célula + folga
    nat, mini = [], []
    for j, h in enumerate(cab):
        corpo = {str(lin[j]) for lin in linhas if j < len(lin)}     # cada texto uma vez: o máximo é o mesmo
        trechos = [(t, 1.0) for c in corpo for t in c.split("\n")] + [(t, 1.1) for t in str(h).split("\n")]
        nat.append(max(_em(t) * k for t, k in trechos) * em + pad)
        mini.append(max((_em(w) * k for t, k in trechos for w in t.split()), default=1) * em + pad)
    if sum(nat) <= util:
        return nat
    if sum(mini) >= util:
        return [x * util / sum(mini) for x in mini]
    folga = (util - sum(mini)) / sum(n - m for n, m in zip(nat, mini))
    return [m + (n - m) * folga for n, m in zip(nat, mini)]


def _fixar_larguras(t, larg):
    """Grade e largura da tabela iguais às das células (o Word e o LibreOffice usam a grade; layout fixo)."""
    from docx.shared import Cm
    t.autofit = False
    for g, x in zip(t._tbl.tblGrid.gridCol_lst, larg):
        g.w = Cm(x)


def _sem_quebra(t, inteira: bool):
    """Linha não se parte entre folhas; título, cabeçalho e 1ª linha juntos; inteira = a tabela toda na mesma folha."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from copy import deepcopy
    rows = t.rows
    n = len(rows)
    wtrpr, wtc, wcant = qn("w:trPr"), qn("w:tc"), qn("w:cantSplit")
    molde = OxmlElement("w:trPr")
    molde.append(OxmlElement("w:cantSplit"))
    for i, tr in enumerate(t._tbl.iterchildren(qn("w:tr"))):
        trPr = tr.find(wtrpr)
        if trPr is None and len(tr) and tr[0].tag == wtc:     # = get_or_add_trPr (antes das células) + cantSplit
            tr.insert(0, deepcopy(molde))                     # (rodada 13 de tempo: ~9 µs por linha a menos)
        else:
            trPr = tr.get_or_add_trPr()
            if trPr.find(wcant) is None:
                trPr.append(OxmlElement("w:cantSplit"))
        if i < n - 1 and (inteira or i == 0):
            for c in rows[i].cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True


def _tabela_inteira(t):
    """A tabela não se divide entre páginas (a escala de cores, célula mesclada, era cortada na quebra)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))
    for c in t._cells:
        for p in c.paragraphs:
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.keep_together = True
