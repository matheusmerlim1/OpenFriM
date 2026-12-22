"""Personalizar atalhos de teclado (como Ferramentas › Personalizar › Teclado do SOLIDWORKS).

Todo comando do programa (menus e CommandManager) aparece numa tabela com a categoria, o nome e o atalho; dá para
criar atalho para comando que não tem, trocar, limpar e voltar ao padrão. Atalho repetido em dois comandos é
avisado e, se o usuário confirmar, passa para o comando novo. Os atalhos ficam salvos nas configurações
(chave "atalhos/<categoria>/<comando>") e são aplicados ao abrir o programa. "Importar do SOLIDWORKS…" traz os
atalhos de teclado e de busca do SW (interface/atalhos_sw_ui.py); os de busca ficam em "atalhos_busca/<texto>" e
valem na caixa Procurar comando (interface/procurar_comando.py)."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QKeySequenceEdit, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

PREFIXO = "atalhos/"
PREFIXO_BUSCA = "atalhos_busca/"


def limpar_nome(txt: str) -> str:
    return txt.replace("&", "").replace("…", "").strip()


def texto_seq(seq: QKeySequence | str) -> str:
    s = seq if isinstance(seq, str) else seq.toString(QKeySequence.PortableText)
    return s.strip()


@dataclass
class Comando:
    chave: str              # "Categoria/Nome" (estável: é o que vai para as configurações)
    categoria: str
    nome: str
    acao: QAction
    padrao: str             # atalho de fábrica


def _do_menu(menu, cat, out, vistos):
    for a in menu.actions():
        if not isinstance(a, QAction):                 # 22/dez: objeto de janela já fechada (endereço reaproveitado)
            continue
        if a.menu() is not None:
            _do_menu(a.menu(), f"{cat} › {limpar_nome(a.menu().title())}", out, vistos)
        elif not a.isSeparator() and a.text() and id(a) not in vistos:
            vistos.add(id(a))
            out.append((cat, limpar_nome(a.text()), a))


def coletar(j) -> list[Comando]:
    """Comandos da janela: menus (com submenus) e as ferramentas do CommandManager."""
    brutos, vistos = [], set()
    for a in j.menuBar().actions():
        if isinstance(a, QAction) and a.menu() is not None:
            _do_menu(a.menu(), limpar_nome(a.menu().title()), brutos, vistos)
    for nome, a in getattr(j, "_acoes_cm", {}).items():
        if id(a) not in vistos:
            vistos.add(id(a))
            brutos.append(("Ferramentas", limpar_nome(nome), a))
    out, chaves = [], set()
    for cat, nome, a in brutos:
        chave = f"{cat}/{nome}"
        if chave in chaves:
            continue
        chaves.add(chave)
        if a.property("atalho_padrao") is None:           # 1ª vez: guarda o atalho de fábrica
            a.setProperty("atalho_padrao", texto_seq(a.shortcut()))
        out.append(Comando(chave, cat, nome, a, a.property("atalho_padrao") or ""))
    return out


def conflitos(mapa: dict[str, str]) -> dict[str, list[str]]:
    """{atalho: [chaves]} só dos atalhos usados por mais de um comando (atalho vazio não conta)."""
    por = {}
    for ch, seq in mapa.items():
        if seq:
            por.setdefault(seq.lower(), []).append(ch)
    return {s: chs for s, chs in por.items() if len(chs) > 1}


def aplicar_salvos(j, cfg) -> int:
    """Aplica os atalhos salvos (chamado ao abrir). Devolve quantos foram trocados."""
    n = 0
    for c in coletar(j):
        v = cfg.value(PREFIXO + c.chave, None)
        if v is not None:
            c.acao.setShortcut(QKeySequence(str(v)))
            n += 1
    return n


def ler_busca(cfg) -> dict[str, str]:
    """Atalhos de busca salvos: {texto: chave do comando}."""
    chaves = cfg.allKeys() if hasattr(cfg, "allKeys") else list(cfg)
    return {k[len(PREFIXO_BUSCA):].lower(): str(cfg.value(k)) for k in chaves
            if k.startswith(PREFIXO_BUSCA) and cfg.value(k)}


def salvar_busca(cfg, busca: dict[str, str]):
    """Grava os atalhos de busca (e apaga os que saíram)."""
    for txt in set(ler_busca(cfg)) - {t.lower() for t in busca}:
        cfg.remove(PREFIXO_BUSCA + txt)
    for txt, ch in busca.items():
        cfg.setValue(PREFIXO_BUSCA + txt.lower(), ch)


def salvar(cfg, comandos: list[Comando], mapa: dict[str, str]):
    """Grava só o que difere do padrão (e apaga o que voltou ao padrão); aplica nas ações."""
    for c in comandos:
        seq = mapa.get(c.chave, c.padrao)
        c.acao.setShortcut(QKeySequence(seq))
        if seq == c.padrao:
            cfg.remove(PREFIXO + c.chave)
        else:
            cfg.setValue(PREFIXO + c.chave, seq)


class DialogoAtalhos(QDialog):
    def __init__(self, j, cfg):
        super().__init__(j)
        self.j, self.cfg = j, cfg
        self.setWindowTitle("Personalizar atalhos de teclado")
        self.resize(760, 620)
        self.cmds = coletar(j)
        self.mapa = {c.chave: texto_seq(c.acao.shortcut()) for c in self.cmds}
        self.atalhos_busca = ler_busca(cfg)                       # atalhos de busca ("pl" → Plano), como no SW
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        h.addWidget(QLabel("Buscar:"))
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("nome do comando ou tecla (ex.: linha, Ctrl+S)")
        self.busca.textChanged.connect(self._filtrar)
        h.addWidget(self.busca, 1)
        self.bt_sw = QPushButton("Importar do SOLIDWORKS…")
        self.bt_sw.setToolTip("Traz os atalhos de teclado e de busca do SOLIDWORKS deste computador ou de um .sldreg")
        self.bt_sw.clicked.connect(lambda: self.importar_sw())
        h.addWidget(self.bt_sw)
        v.addLayout(h)
        self.t = QTableWidget(len(self.cmds), 3)
        self.t.setHorizontalHeaderLabels(["Categoria", "Comando", "Atalho"])
        self.t.setEditTriggers(QTableWidget.NoEditTriggers)
        self.t.setSelectionBehavior(QTableWidget.SelectRows)
        self.t.setSelectionMode(QTableWidget.SingleSelection)
        self.t.verticalHeader().hide()
        hh = self.t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        for r, c in enumerate(self.cmds):
            self.t.setItem(r, 0, QTableWidgetItem(c.categoria))
            self.t.setItem(r, 1, QTableWidgetItem(c.nome))
            self.t.setItem(r, 2, QTableWidgetItem(self.mapa[c.chave]))
        self.t.currentCellChanged.connect(lambda *_: self._linha_mudou())
        v.addWidget(self.t, 1)
        h = QHBoxLayout()
        h.addWidget(QLabel("Atalho do comando selecionado:"))
        self.ed = QKeySequenceEdit()
        if hasattr(self.ed, "setMaximumSequenceLength"):    # Qt ≥ 6.5: uma combinação só (Ctrl+K, não Ctrl+K, X)
            self.ed.setMaximumSequenceLength(1)
        self.ed.editingFinished.connect(self._gravar_edicao)
        h.addWidget(self.ed, 1)
        self.bt_limpar = QPushButton("Remover atalho")
        self.bt_padrao = QPushButton("Padrão deste")
        self.bt_todos = QPushButton("Restaurar todos")
        self.bt_limpar.clicked.connect(lambda: self.definir(self._atual(), ""))
        self.bt_padrao.clicked.connect(lambda: self.definir(self._atual(), self._cmd(self._atual()).padrao)
                                       if self._atual() else None)
        self.bt_todos.clicked.connect(self.restaurar_todos)
        for b in (self.bt_limpar, self.bt_padrao, self.bt_todos):
            h.addWidget(b)
        v.addLayout(h)
        self.lb_aviso = QLabel("Clique num comando e pressione as teclas. Atalho repetido: o programa pergunta se passa "
                               "para o comando novo.")
        self.lb_aviso.setWordWrap(True)
        v.addWidget(self.lb_aviso)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        from interface.pt import botoes
        botoes(bb)
        bb.accepted.connect(self.aceitar)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        if self.cmds:
            self.t.setCurrentCell(0, 1)

    # --- estado -------------------------------------------------------------------------------------------------
    def _cmd(self, chave) -> Comando:
        return next(c for c in self.cmds if c.chave == chave)

    def _atual(self) -> str | None:
        r = self.t.currentRow()
        return self.cmds[r].chave if 0 <= r < len(self.cmds) else None

    def selecionar(self, chave):
        self.t.setCurrentCell(next(i for i, c in enumerate(self.cmds) if c.chave == chave), 1)

    def _linha_mudou(self):
        ch = self._atual()
        self.ed.blockSignals(True)
        self.ed.setKeySequence(QKeySequence(self.mapa.get(ch, "") if ch else ""))
        self.ed.blockSignals(False)

    def _gravar_edicao(self):
        ch = self._atual()
        if ch:
            self.definir(ch, texto_seq(self.ed.keySequence()))

    def _filtrar(self, txt):
        txt = txt.strip().lower()
        for r, c in enumerate(self.cmds):
            alvo = f"{c.categoria} {c.nome} {self.mapa[c.chave]}".lower()
            self.t.setRowHidden(r, bool(txt) and txt not in alvo)

    def _mostrar(self, chave):
        r = next(i for i, c in enumerate(self.cmds) if c.chave == chave)
        self.t.item(r, 2).setText(self.mapa[chave])
        if chave == self._atual():
            self._linha_mudou()

    def definir(self, chave, seq: str, perguntar=None) -> bool:
        """Dá o atalho `seq` ao comando. Se outro comando já usa, pergunta (perguntar(outro) → bool) e tira dele."""
        if chave is None:
            return False
        seq = texto_seq(seq)
        donos = [ch for ch, s in self.mapa.items() if seq and ch != chave and s.lower() == seq.lower()]
        if donos:
            nomes = ", ".join(f"“{self._cmd(d).nome}” ({self._cmd(d).categoria})" for d in donos)
            if perguntar is None:
                r = QMessageBox.question(self, "Atalho já usado",
                                         f"{seq} já é atalho de {nomes}.\nPassar para “{self._cmd(chave).nome}”?")
                ok = r == QMessageBox.Yes
            else:
                ok = perguntar(donos)
            if not ok:
                self._linha_mudou()
                return False
            for d in donos:
                self.mapa[d] = ""
                self._mostrar(d)
        self.mapa[chave] = seq
        self._mostrar(chave)
        self.lb_aviso.setText(f"“{self._cmd(chave).nome}”: {seq or 'sem atalho'}")
        return True

    def restaurar_todos(self):
        for c in self.cmds:
            self.mapa[c.chave] = c.padrao
            self._mostrar(c.chave)

    def importar_sw(self, exec_=True):
        """Prévia e importação dos atalhos do SOLIDWORKS (deste computador ou de um .sldreg)."""
        from interface.atalhos_sw_ui import DialogoImportarSW
        d = DialogoImportarSW(self)
        if exec_:
            d.exec()
        return d

    def aceitar(self):
        salvar(self.cfg, self.cmds, self.mapa)
        salvar_busca(self.cfg, self.atalhos_busca)
        self.accept()
