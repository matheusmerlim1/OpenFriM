"""Importar os atalhos do SOLIDWORKS (botão do diálogo Personalizar atalhos de teclado).

Um botão só, com a origem à escolha: o SOLIDWORKS deste computador (procurado no registro do usuário; nomes dos
comandos na DLL de recursos do SW) ou um arquivo .sldreg exportado pelo assistente Copiar configurações do SW (para
trazer de outra máquina). Mostra a prévia — comando do SW, atalho, comando do OpenFriM, situação — com caixas para
marcar; os sem equivalente ficam numa parte recolhida (como as listas que suprimem do SW). Aplicar = mesmo
mecanismo do diálogo de atalhos (vale no OK dele). Nada é gravado no registro e o SOLIDWORKS não é aberto."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QRadioButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from nucleo import atalhos_sw as SW
from nucleo.atalhos_sw_mapa import previa

TIPOS = {"teclado": "Teclado", "busca": "Busca", "removido": "Removido no SW"}
COLUNAS = ["", "Tipo", "Comando no SOLIDWORKS", "Atalho", "Comando no OpenFriM", "Situação"]


class DialogoImportarSW(QDialog):
    def __init__(self, dlg_atalhos):
        super().__init__(dlg_atalhos)
        self.da = dlg_atalhos
        self.setWindowTitle("Importar atalhos do SOLIDWORKS")
        self.resize(1000, 580)
        self.linhas = []
        self.nomes = {c.chave: f"{c.nome} ({c.categoria})" for c in dlg_atalhos.cmds}
        self.nomes_curtos = {c.chave: c.nome for c in dlg_atalhos.cmds}
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.rb_pc = QRadioButton("SOLIDWORKS deste computador")
        self.rb_arq = QRadioButton("Arquivo .sldreg:")
        self.ed_arq = QLineEdit()
        self.ed_arq.setReadOnly(True)
        self.ed_arq.setPlaceholderText("exportado pelo assistente Copiar configurações do SOLIDWORKS")
        self.bt_arq = QPushButton("Procurar…")
        self.rb_pc.setChecked(True)
        self.rb_pc.toggled.connect(lambda on: on and self.usar_maquina())
        self.rb_arq.toggled.connect(lambda on: on and self.abrir_arquivo(self.ed_arq.text() or None))
        self.bt_arq.clicked.connect(lambda: self.abrir_arquivo())
        for w, e in ((self.rb_pc, 0), (self.rb_arq, 0), (self.ed_arq, 1), (self.bt_arq, 0)):
            h.addWidget(w, e)
        v.addLayout(h)
        self.lb = QLabel()
        self.lb.setWordWrap(True)
        v.addWidget(self.lb)
        self.t = QTableWidget(0, len(COLUNAS))
        self.t.setHorizontalHeaderLabels(COLUNAS)
        self.t.setEditTriggers(QTableWidget.NoEditTriggers)
        self.t.setSelectionBehavior(QTableWidget.SelectRows)
        self.t.verticalHeader().hide()
        self.t.setWordWrap(True)                            # situação longa (conflito) quebra em vez de cortar
        hh = self.t.horizontalHeader()
        for c in range(len(COLUNAS)):
            hh.setSectionResizeMode(c, QHeaderView.Stretch if c == len(COLUNAS) - 1 else QHeaderView.ResizeToContents)
        v.addWidget(self.t, 1)
        h = QHBoxLayout()
        self.ck_todos = QCheckBox("Mostrar também os sem efeito (sem equivalente, já iguais, removidos)")
        self.ck_todos.toggled.connect(lambda _: self._filtrar())
        h.addWidget(self.ck_todos, 1)
        for txt, val in (("Marcar todos", True), ("Desmarcar todos", False)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, x=val: self.marcar_todos(x))
            h.addWidget(b)
        v.addLayout(h)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        from interface.pt import botoes
        botoes(bb)
        bb.button(QDialogButtonBox.Ok).setText("Aplicar marcados")
        bb.accepted.connect(self.aplicar)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.usar_maquina()

    # --- origem -------------------------------------------------------------------------------------------------
    def usar_maquina(self):
        try:
            r = SW.ler_maquina()
        except OSError as e:
            r, erro = None, str(e)
        else:
            erro = ""
        if r is None:
            self.carregar(None, [], "")
            self.lb.setText("SOLIDWORKS não encontrado neste computador (nenhuma versão no registro do usuário). "
                            "Use “Arquivo .sldreg” com as configurações exportadas de outra máquina pelo assistente "
                            "Copiar configurações do SOLIDWORKS." + (f"\n{erro}" if erro else ""))
            return False
        self.carregar(r[0], r[1], "deste computador")
        return True

    def abrir_arquivo(self, caminho: str | None = None):
        if not caminho:
            caminho, _ = QFileDialog.getOpenFileName(self, "Configurações do SOLIDWORKS", "",
                                                     "Configurações do SOLIDWORKS (*.sldreg *.reg);;Todos (*)")
            if not caminho:
                if not self.ed_arq.text():
                    self.rb_pc.setChecked(True)                 # desistiu sem arquivo: volta para o computador
                return False
        self.ed_arq.setText(caminho)
        self.rb_arq.blockSignals(True)
        self.rb_arq.setChecked(True)
        self.rb_arq.blockSignals(False)
        try:
            r = SW.ler_arquivo(caminho)
        except OSError as e:
            self.carregar(None, [], "")
            self.lb.setText(f"Não deu para ler o arquivo: {e}")
            return False
        if r is None:
            self.carregar(None, [], "")
            self.lb.setText("O arquivo não tem configurações do SOLIDWORKS (chaves Software\\SolidWorks\\SOLIDWORKS "
                            "<ano>).")
            return False
        self.carregar(r[0], r[1], "do arquivo")
        return True

    # --- prévia -------------------------------------------------------------------------------------------------
    def carregar(self, ano, atalhos, origem: str):
        self.linhas = previa(atalhos, self.da.mapa, self.da.atalhos_busca, self.nomes_curtos)
        self.t.setRowCount(len(self.linhas))
        for r, ln in enumerate(self.linhas):
            ck = QTableWidgetItem()
            ck.setFlags((Qt.ItemIsUserCheckable | Qt.ItemIsEnabled) if ln.acao else Qt.ItemIsEnabled)
            if ln.acao:
                ck.setCheckState(Qt.Checked if ln.marcado else Qt.Unchecked)
            self.t.setItem(r, 0, ck)
            alvo = self.nomes.get(ln.chave, "—") if ln.chave else "—"
            for c, txt in enumerate((TIPOS[ln.tipo], ln.nome_sw, ln.atalho, alvo, ln.situacao), start=1):
                it = QTableWidgetItem(txt)
                if not ln.acao:
                    it.setForeground(self.palette().placeholderText())
                it.setToolTip(txt)
                self.t.setItem(r, c, it)
        if ano is not None:
            n = {t: sum(ln.tipo == t for ln in self.linhas) for t in TIPOS}
            eq = sum(ln.chave is not None for ln in self.linhas if ln.tipo != "removido")
            self.lb.setText(f"SOLIDWORKS {ano} ({origem}): {n['teclado']} atalho(s) de teclado, {n['busca']} de busca "
                            f"e {n['removido']} de fábrica removido(s); {eq} com comando equivalente no OpenFriM. "
                            "Os marcados entram ao clicar em Aplicar (e ficam salvos no OK do diálogo de atalhos).")
        sem = sum(not ln.acao for ln in self.linhas)
        self.ck_todos.setText(f"Mostrar também os {sem} sem efeito (sem equivalente, já iguais, removidos)")
        self._filtrar()
        self.t.resizeRowsToContents()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.t.resizeRowsToContents()                        # altura certa só com a largura final das colunas

    def _filtrar(self):
        todos = self.ck_todos.isChecked()
        for r, ln in enumerate(self.linhas):
            self.t.setRowHidden(r, not todos and not ln.acao)

    def marcado(self, r: int) -> bool:
        it = self.t.item(r, 0)
        return bool(self.linhas[r].acao) and it.checkState() == Qt.Checked

    def marcar(self, r: int, sim: bool):
        if self.linhas[r].acao:
            self.t.item(r, 0).setCheckState(Qt.Checked if sim else Qt.Unchecked)

    def marcar_todos(self, sim: bool):
        for r in range(len(self.linhas)):
            if not self.t.isRowHidden(r):
                self.marcar(r, sim)

    def aplicar(self) -> int:
        """Passa os marcados para o diálogo de atalhos. Devolve quantos foram aplicados."""
        n = 0
        for r, ln in enumerate(self.linhas):
            if not self.marcado(r):
                continue
            if ln.acao == "definir":
                n += self.da.definir(ln.chave, ln.atalho, perguntar=lambda donos: True)
            elif ln.acao == "limpar":
                n += self.da.definir(ln.chave, "")
            elif ln.acao == "busca":
                self.da.atalhos_busca[ln.atalho.lower()] = ln.chave
                n += 1
        self.da.lb_aviso.setText(f"{n} atalho(s) do SOLIDWORKS aplicado(s) — clique em OK para salvar.")
        self.accept()
        return n
