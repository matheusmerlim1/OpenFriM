"""Largura pelo conteúdo das tabelas sobre um modelo de dados sem pedir ao delegado o tamanho de cada célula
(rodada 40 de tempo, 26/dez).

O QTableView::sizeHintForColumn (Qt 6, qtableview.cpp) passa por até resizeContentsPrecision() linhas (1 000) — as
visíveis e depois, alternando, as de cima e as de baixo — e pede ao delegado o sizeHint de cada célula: cada um lê
~8 papéis do modelo em Python e monta o texto (no galpão grande, 12 colunas × 1 000 linhas a cada ajuste). Aqui as
MESMAS linhas, na mesma ordem: o texto de cada uma sai do próprio delegado (displayText, com a localidade da opção
que o Qt usa), linhas com o mesmo texto têm o mesmo tamanho (a opção é a mesma para todas, sem retângulo: nada
quebra a linha) e o sizeHint de verdade só é pedido aos textos mais largos (pela largura da fonte), do maior para
o menor, até nenhum restante poder passar do maior já achado. Resultado = o do Qt (teste test_tempo_tabela_largura).

Só para modelos sem SizeHintRole, sem FontRole/DecorationRole/CheckStateRole por célula, sem spans e sem editores
persistentes (TabelaResultados; TabelaModelo do editor enquanto não tem caixa nas células); fora disso, a do Qt."""
from __future__ import annotations

from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

FOLGA = 3          # px: largura do texto no QTextLayout − horizontalAdvance (arredondamento, último glifo)


def linhas_amostra(tabela) -> list[int]:
    """Linhas lógicas que o QTableView::sizeHintForColumn examina, na mesma ordem."""
    vh = tabela.verticalHeader()
    maximo = tabela.horizontalHeader().resizeContentsPrecision()
    total = tabela.model().rowCount()
    top = max(0, vh.visualIndexAt(0))
    bottom = vh.visualIndexAt(tabela.viewport().height())
    if not tabela.isVisible() or bottom == -1:
        bottom = total - 1
    simples = not vh.sectionsMoved() and not vh.sectionsHidden()
    logica = (lambda r: r) if simples else vh.logicalIndex
    oculta = (lambda r: False) if simples else vh.isSectionHidden
    saida: list[int] = []
    feitas = 0
    row = top
    if simples and maximo > 0:                      # caminho rápido: o mesmo laço, sem chamar o cabeçalho
        fim = min(bottom, top + maximo - 1)
        saida.extend(range(top, fim + 1))
        feitas = len(saida)
        row = fim + 1 if fim >= top else top
    else:
        while row <= bottom:
            lg = logica(row)
            if not oculta(lg):
                saida.append(lg)
                feitas += 1
                if feitas == maximo:
                    break
            row += 1
    ultima = total - 1
    i_top, i_bot = top, row - 1
    if maximo == 0 or ultima < i_top:
        feitas = maximo
    while feitas != maximo and (i_top > 0 or i_bot < ultima):
        achada = -1
        if (feitas % 2 and i_top > 0) or i_bot == ultima:
            while i_top > 0:
                i_top -= 1
                lg = logica(i_top)
                if not oculta(lg):
                    achada = lg
                    break
        else:
            while i_bot < ultima:
                i_bot += 1
                lg = logica(i_bot)
                if not oculta(lg):
                    achada = lg
                    break
        if achada >= 0:
            saida.append(achada)
        feitas += 1
    return saida


def largura_coluna(tabela, coluna: int, valor) -> int | None:
    """O que QTableView.sizeHintForColumn(coluna) devolveria. valor(linha_lógica, coluna) = DisplayRole da célula.
    r48 (AttributeError em displayText): sem delegado — itemDelegate() é None quando ele já foi destruído e a
    tabela ainda pede a largura, como no fechamento da janela — devolve −1 (o que o Qt devolve sem modelo; o do
    Qt sem delegado lê memória solta e derruba o programa); delegado que não é QStyledItemDelegate (próprio, pode
    não ter displayText): None = use a do Qt."""
    delegado = tabela.itemDelegate()
    if delegado is None:
        return -1
    if not isinstance(delegado, QStyledItemDelegate):
        return None
    tabela.ensurePolished()
    linhas = linhas_amostra(tabela)
    opc = QStyleOptionViewItem()
    tabela.initViewItemOption(opc)
    texto = delegado.displayText
    loc = opc.locale
    por_valor: dict = {}
    por_texto: dict = {}
    for r in linhas:
        v = valor(r, coluna)
        k = (type(v), v) if v or type(v) is not float else (float, str(v))     # 0,0 × −0,0
        t = por_valor.get(k)
        if t is None:
            t = por_valor[k] = texto(v, loc)
        if t not in por_texto:
            por_texto[t] = r
    fm = QFontMetrics(opc.font)
    medidos = sorted(((fm.horizontalAdvance(t), r) for t, r in por_texto.items()), key=lambda x: -x[0])
    modelo = tabela.model()
    dica = 0
    extra = None                                     # sizeHint − largura da fonte (margens do estilo)
    for adv, r in medidos:
        if extra is not None and adv + extra + FOLGA < dica:
            break
        w = delegado.sizeHint(opc, modelo.index(r, coluna)).width()
        extra = max(extra if extra is not None else w - adv, w - adv)
        dica = max(dica, w)
    return dica + 1 if tabela.showGrid() else dica
