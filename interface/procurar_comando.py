"""Caixa "Procurar comando": campo + lista filtrada de todos os comandos (menus e ferramentas); Enter executa.

Atalho padrão Ctrl+Shift+P (livre no programa; trocável em Personalizar atalhos, comando "Ferramentas/Procurar
comando"). Entende os atalhos de busca do SOLIDWORKS importados (configurações "atalhos_busca/<texto>"): digitar o
texto exato ("pl") põe o comando no topo e Enter o executa, como na busca de comandos do SW. A busca ignora acentos
e maiúsculas e aceita várias palavras em qualquer ordem."""
from __future__ import annotations

import unicodedata

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

NOME = "Procurar comando"
ATALHO = "Ctrl+Shift+P"


def _sem_acento(txt: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", txt.lower()) if unicodedata.category(c) != "Mn")


def instalar(j) -> QAction:
    """Cria a ação (atalho na janela toda) e a põe entre os comandos do diálogo de atalhos. Chamar antes de
    aplicar_salvos, para valer o atalho que o usuário escolheu."""
    a = QAction(NOME + "…", j)
    a.setShortcut(QKeySequence(ATALHO))
    a.setShortcutContext(Qt.WindowShortcut)
    a.setToolTip("Procura qualquer comando pelo nome (ou atalho de busca do SOLIDWORKS) e executa com Enter")
    a.triggered.connect(lambda: abrir(j))
    j.addAction(a)
    if not hasattr(j, "_acoes_cm"):
        j._acoes_cm = {}
    j._acoes_cm[NOME] = a
    j.ac_procurar_comando = a
    return a


def abrir(j, exec_=True):
    d = ProcurarComando(j)
    if exec_:
        d.exec()
    return d


class ProcurarComando(QDialog):
    def __init__(self, j):
        super().__init__(j)
        from interface.atalhos import coletar, ler_busca
        self.j = j
        self.setWindowTitle(NOME)
        self.setWindowFlag(Qt.FramelessWindowHint, True)
        self.cmds = [c for c in coletar(j) if c.acao is not getattr(j, "ac_procurar_comando", None)]
        cfg = getattr(j, "cfg", None)
        self.busca = ler_busca(cfg) if cfg is not None else {}
        from nucleo.idioma import texto as tr            # em inglês/espanhol acha também pelo nome traduzido
        self._alvo = {c.chave: _sem_acento(f"{c.nome} {c.categoria} {tr(c.nome)} {tr(c.categoria)}")
                      for c in self.cmds}
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        self.ed = QLineEdit()
        self.ed.setPlaceholderText("Procurar comando (nome ou atalho de busca do SOLIDWORKS, ex.: pl)")
        self.ed.textChanged.connect(self.filtrar)
        self.ed.installEventFilter(self)
        v.addWidget(self.ed)
        self.lista = QListWidget()
        self.lista.itemActivated.connect(lambda it: self.executar(it.data(Qt.UserRole)))
        v.addWidget(self.lista, 1)
        self.lb = QLabel("Enter executa · ↑↓ escolhe · Esc fecha")
        v.addWidget(self.lb)
        self.resize(560, 380)
        if j.isVisible():
            g = j.geometry()
            self.move(g.center().x() - self.width() // 2, g.top() + 80)
        self.filtrar("")
        self.ed.setFocus()

    def _texto(self, c, busca: str | None) -> str:
        seq = c.acao.shortcut().toString(QKeySequence.NativeText)
        marcas = [f"[{seq}]"] if seq else []
        atalhos_b = [t for t, ch in self.busca.items() if ch == c.chave]
        if atalhos_b:
            marcas.append("busca: " + ", ".join(sorted(atalhos_b)))
        topo = "★ " if busca else ""
        return f"{topo}{c.nome} — {c.categoria}" + (f"   {'  '.join(marcas)}" if marcas else "")

    def encontrados(self, txt: str) -> list:
        """Comandos que casam com o texto: o do atalho de busca exato primeiro, depois os que têm todas as palavras —
        nome igual ao digitado, nome que começa por ele, nome que tem as palavras e, por fim, só a dica (25/dez:
        "Analisar" trazia "Analisar abraçadeiras" antes de "Analisar")."""
        bruto = txt.strip().lower()
        q = _sem_acento(bruto)
        palavras = q.split()
        por_chave = {c.chave: c for c in self.cmds}
        topo = por_chave.get(self.busca.get(bruto)) if bruto else None
        out = [topo] if topo else []
        achados = [c for c in self.cmds if c is not topo and all(p in self._alvo[c.chave] for p in palavras)]

        from nucleo.idioma import texto as tr            # nome traduzido também (inglês/espanhol)
        q1 = " ".join(palavras)

        def ordem(c) -> int:
            nomes = {" ".join(_sem_acento(str(n).lower()).split()) for n in (c.nome, tr(c.nome))}
            return min(0 if n == q1 else 1 if n.startswith(q1) else 2 if all(p in n for p in palavras) else 3
                       for n in nomes)
        return out + sorted(achados, key=ordem) if palavras else out + achados

    def filtrar(self, txt: str):
        self.lista.clear()
        achados = self.encontrados(txt)
        bruto = txt.strip().lower()
        for i, c in enumerate(achados):
            it = QListWidgetItem(self._texto(c, i == 0 and self.busca.get(bruto) == c.chave))
            it.setData(Qt.UserRole, c.chave)
            if not c.acao.isEnabled():
                it.setFlags(it.flags() & ~Qt.ItemIsEnabled)
            self.lista.addItem(it)
        if achados:
            self.lista.setCurrentRow(0)

    def executar(self, chave: str | None = None) -> bool:
        """Executa o comando escolhido (ou o da linha atual). Fecha a caixa antes, para o comando abrir o painel."""
        if chave is None:
            it = self.lista.currentItem()
            chave = it.data(Qt.UserRole) if it is not None else None
        c = next((c for c in self.cmds if c.chave == chave), None)
        if c is None or not c.acao.isEnabled():
            return False
        self.accept()
        c.acao.trigger()
        return True

    def eventFilter(self, obj, ev):
        if obj is self.ed and ev.type() == QEvent.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Return, Qt.Key_Enter):
                self.executar()
                return True
            if k in (Qt.Key_Down, Qt.Key_Up):
                n = self.lista.count()
                if n:
                    r = self.lista.currentRow() + (1 if k == Qt.Key_Down else -1)
                    self.lista.setCurrentRow(max(0, min(n - 1, r)))
                return True
        return super().eventFilter(obj, ev)
