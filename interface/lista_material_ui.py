"""Janela "Lista de material" (aba 7 Resultados, ao lado do Relatório — pedidos de 25/dez), em três abas:
"Lista consolidada" (abre primeiro: uma linha por perfil, chapa e tipo de acessório, com quantidade de peças e
comprimento, massa e área totais), "Lista completa" (uma linha por peça, com a barra/nó/área do modelo) e "Lista de
corte" (peças iguais agrupadas, como a do SOLIDWORKS). Não modal; colunas ordenáveis; Copiar (Ctrl+C: as linhas
marcadas, ou a tabela inteira, com o cabeçalho, separadas por tabulação — cola direto no Excel) e Exportar para CSV
valem para a aba visível; Exportar para Excel leva as três listas, uma planilha cada. Números com o separador
decimal do idioma e o comprimento na unidade escolhida no canto da janela."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton, QTableWidget,
                               QTabWidget, QVBoxLayout)

from interface.numero_tela import num
from interface.tabelas_ui import _Item

CASAS = {"mm": 0, "cm": 0, "m": 2, "in": 1, "ft": 2, "kg": 1, "m²": 2}     # pedido de 25/dez: poucas casas


def casas(coluna: str) -> int:
    """Casas decimais da coluna pela unidade: mm/cm 0, m 2, pol 1, pé 2, kg 1, m² 2 (a mesma na tela, no Copiar,
    no CSV e no Excel; os totais são somados dos valores exatos)."""
    un = coluna.rsplit("(", 1)[-1].rstrip(")") if coluna.endswith(")") else ""
    return CASAS.get(un, 2)


def formatada(tab: tuple) -> tuple:
    """A tabela com os números já no texto (casas da coluna e separador do idioma) — para o CSV."""
    nome, cols, lin = tab
    return nome, cols, [[num(v, casas(c)) if isinstance(v, float) else v for v, c in zip(l, cols)] for l in lin]


def formatar_xlsx(arq, tabs) -> None:
    """Formato de célula com as casas de cada coluna (o valor na célula continua o número exato)."""
    from openpyxl import load_workbook
    wb = load_workbook(arq)
    for ws, (_, cols, lin) in zip(wb.worksheets, tabs):
        for j, c in enumerate(cols, 1):
            if not c.endswith(")"):                                  # Item, Quantidade: inteiros, sem formato
                continue
            fmt = "0" if casas(c) == 0 else "0." + "0" * casas(c)
            for i in range(3, 3 + len(lin)):
                cel = ws.cell(i, j)
                if isinstance(cel.value, (int, float)) and not isinstance(cel.value, bool):
                    cel.number_format = fmt
    wb.save(arq)


def montar(m, juntar: bool = True, opc=None) -> tuple[list, dict]:
    """(tabelas já na unidade escolhida, resultado do núcleo)."""
    from nucleo.lista_material import lista
    from nucleo.lista_material_tabela import tabelas
    from nucleo.unidades import converter_tabela
    res = lista(m, juntar)
    return [_sem_repetir(converter_tabela(t, opc)) for t in tabelas(m, juntar, res)], res


def _sem_repetir(tab: tuple) -> tuple:
    """Tira a coluna repetida: "Comprimento total (m)" quando a unidade escolhida já é o metro."""
    nome, cols, lin = tab
    ks = [k for k, c in enumerate(cols) if c not in cols[:k]]
    if len(ks) == len(cols):
        return tab
    return nome, [cols[k] for k in ks], [[l[k] for k in ks] for l in lin]


def texto_tabela(cols, linhas) -> str:
    """Cabeçalho + linhas separadas por tabulação (o que o Excel entende ao colar)."""
    def cel(v, c):
        if isinstance(v, float):
            return num(v, casas(c))
        return str(v)
    return "\n".join(["\t".join(cols)] + ["\t".join(cel(v, c) for v, c in zip(l, cols)) for l in linhas])


def _cabecalho(c: str) -> str:
    """Cabeçalho em 2 linhas ("Comprimento / unitário (mm)"): a tabela cabe sem rolar de lado."""
    from interface.command_manager import duas_linhas
    return duas_linhas(c, 12)


class JanelaLista(QDialog):
    def __init__(self, pai, m, pasta: Path | None = None, opc=None):
        super().__init__(pai)
        self.setWindowTitle("Lista de material")
        self.setModal(False)
        self.resize(1150, 560)
        self.m, self.opc = m, opc
        self.pasta = Path(pasta) if pasta else Path.home()
        v = QVBoxLayout(self)
        self.ck_juntar = QCheckBox("Juntar trechos alinhados numa peça só")
        self.ck_juntar.setChecked(True)
        self.ck_juntar.setToolTip("Barras alinhadas da mesma seção, ligadas num nó onde só as duas chegam com essa "
                                  "seção, contam como uma peça (a linha do esboço que a análise dividiu); desligado, "
                                  "cada barra da análise é uma peça")
        v.addWidget(self.ck_juntar)
        self.abas = QTabWidget()
        self.tabelas = [QTableWidget(), QTableWidget(), QTableWidget()]
        for t in self.tabelas:
            t.setEditTriggers(QTableWidget.NoEditTriggers)
            t.setSelectionBehavior(QTableWidget.SelectRows)
            t.setAlternatingRowColors(True)
            t.verticalHeader().setVisible(False)                 # o nº do item já é a 1ª coluna
            self.abas.addTab(t, "")
        v.addWidget(self.abas, 1)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        hb = QHBoxLayout()
        self.bt_copiar = QPushButton("Copiar")
        self.bt_copiar.setToolTip("Copia as linhas marcadas (ou a tabela inteira) com o cabeçalho, para colar no "
                                  "Excel (Ctrl+C)")
        self.bt_excel = QPushButton("Exportar para Excel…")
        self.bt_csv = QPushButton("Exportar para CSV…")
        bt_f = QPushButton("Fechar")
        for b in (self.bt_copiar, self.bt_excel, self.bt_csv):
            hb.addWidget(b)
        hb.addStretch(1)
        hb.addWidget(bt_f)
        v.addLayout(hb)
        self.bt_copiar.clicked.connect(lambda: self.copiar())
        self.bt_excel.clicked.connect(lambda: self.exportar_excel())
        self.bt_csv.clicked.connect(lambda: self.exportar_csv())
        bt_f.clicked.connect(self.close)
        QShortcut(QKeySequence.Copy, self, activated=self.copiar)
        self.ck_juntar.toggled.connect(lambda *_: self.atualizar())
        from interface.dica_campos import instalar
        instalar(self)
        self.atualizar()

    def atualizar(self):
        """Refaz a lista (modelo editado, unidade trocada, juntar ligado/desligado)."""
        from nucleo.lista_material_tabela import e_total, resumo
        self.tabs, self.res = montar(self.m, self.ck_juntar.isChecked(), self.opc)
        for k, (nome, cols, lin) in enumerate(self.tabs):
            self.abas.setTabText(k, f"{nome} ({sum(not e_total(l) for l in lin)})")
            self._preencher(self.tabelas[k], cols, lin)
        self.lb.setText(resumo(self.res) if self.res["itens"] else "O modelo não tem barras nem chapas.")
        self._alargar()

    def _alargar(self):
        """Especificação comprida (ex. chumbador) não faz a tabela rolar de lado: a janela cresce até caber (no máximo
        95 % da largura útil da tela); se ainda não couber, Especificação e Título estreitam e quebram a linha."""
        from nucleo import idioma as I

        def larg(t):
            return t.horizontalHeader().length() + 2 * t.frameWidth() + t.verticalScrollBar().sizeHint().width() + 4
        vp = self.width() - 30                                      # margens da janela e moldura das abas
        tela = self.screen().availableGeometry().width() if self.screen() else self.width()
        novo = min(self.width() + max(larg(t) for t in self.tabelas) - vp, int(tela * 0.95))
        if novo > self.width():
            vp += novo - self.width()
            self.resize(novo, self.height())
        for t, (_, cols, _) in zip(self.tabelas, self.tabs):
            # 2ª passada com mínimos menores (erros-22): no estilo windows11 as células têm mais respiro e, numa tela
            # estreita, 140/100 px ainda deixavam a lista de corte 13 px larga demais (as duas colunas quebram a linha)
            for nome, minimo in (("Especificação", 140), ("Título", 100), ("Especificação", 80), ("Título", 60)):
                sobra = larg(t) - vp
                if sobra > 0 and I.t(nome) in cols:
                    c = cols.index(I.t(nome))
                    t.setColumnWidth(c, max(minimo, t.columnWidth(c) - sobra))
            t.resizeRowsToContents()

    def _preencher(self, t: QTableWidget, cols, lin):
        from nucleo.lista_material_tabela import e_total
        t.setSortingEnabled(False)
        t.clear()
        t.setColumnCount(len(cols))
        t.setRowCount(len(lin))
        t.setHorizontalHeaderLabels([_cabecalho(c) for c in cols])
        for i, l in enumerate(lin):
            total = e_total(l)                                      # linhas de total em negrito
            for j, v in enumerate(l):
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    it = _Item(num(v, casas(cols[j])) if isinstance(v, float) else str(v))
                    it.setData(Qt.UserRole, float(v))
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                else:
                    it = _Item(str(v))
                    it.setData(Qt.UserRole, float("inf") if total else None)    # total fica no fim ao ordenar
                if total:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                t.setItem(i, j, it)
        t.setSortingEnabled(True)
        t.resizeColumnsToContents()

    def _atual(self) -> int:
        return max(self.abas.currentIndex(), 0)

    def copiar(self) -> str:
        """Linhas marcadas (na ordem da tela) ou a tabela toda → área de transferência."""
        k = self._atual()
        t = self.tabelas[k]
        cols = self.tabs[k][1]
        rows = sorted({i.row() for i in t.selectedIndexes()}) or range(t.rowCount())
        lin = [[t.item(r, c).text() if t.item(r, c) else "" for c in range(t.columnCount())] for r in rows]
        txt = texto_tabela(cols, lin)
        QGuiApplication.clipboard().setText(txt)
        return txt

    def exportar_excel(self, arq: str | None = None) -> Path | None:
        return exportar_excel(self, self.tabs, self.pasta, arq)

    def exportar_csv(self, arq: str | None = None) -> Path | None:
        nome, cols, lin = self.tabs[self._atual()]
        if arq is None:
            arq, _ = QFileDialog.getSaveFileName(self, "Exportar lista de material", str(self.pasta / f"{nome}.csv"),
                                                 "CSV (*.csv)")
            if not arq:
                return None
        from nucleo.tabelas_sap import exportar_csv
        return exportar_csv(formatada((nome, cols, lin)), arq)


def exportar_excel(pai, tabs, pasta: Path, arq: str | None = None) -> Path | None:
    """As três listas (consolidada, completa e de corte) num .xlsx, uma planilha cada."""
    if arq is None:
        arq, _ = QFileDialog.getSaveFileName(pai, "Exportar lista de material", str(Path(pasta) / "lista de material"
                                                                                       ".xlsx"), "Excel (*.xlsx)")
        if not arq:
            return None
    from nucleo.tabelas_sap import exportar_excel as gravar
    r = gravar(tabs, arq)
    formatar_xlsx(r, tabs)
    return r
