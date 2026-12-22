"""Tabela dos métodos do Qt trocados no modo inglês/espanhol (ver interface/idioma_qt.py).

Setters: traduzem o 1º argumento de texto (ou os indicados) e guardam o original no objeto. Getters: devolvem o
original em português. Estáticos (QMessageBox, QInputDialog, QFileDialog, QToolTip): título/texto/filtros
traduzidos; o que voltar escolhido pelo usuário (item, filtro) volta em português."""
from __future__ import annotations

from interface.idioma_qt import mostrar, voltar
from nucleo import idioma as I


def _primeiro(n: int = 1, listas: bool = False):
    """Setter: traduz os n primeiros argumentos posicionais de texto (listas de texto também, se listas)."""
    def fab(orig):
        def novo(self, *a, **k):
            if a:
                a, falta = list(a), n
                for i, v in enumerate(a):
                    if falta <= 0:
                        break
                    if isinstance(v, str):
                        a[i] = mostrar(self, v)
                        falta -= 1
                    elif listas and isinstance(v, (list, tuple)) and v and all(isinstance(x, str) for x in v):
                        a[i] = [mostrar(self, x) for x in v]
                        falta -= 1
            for kw in ("text", "title", "label", "toolTip"):
                if isinstance(k.get(kw), str):
                    k[kw] = mostrar(self, k[kw])
            return orig(self, *a, **k)
        return novo
    return fab


def _getter(orig):
    def novo(self, *a, **k):
        return voltar(self, orig(self, *a, **k))
    return novo


def _achar(orig):
    """findText/findItems: procura pelo texto traduzido; sem achar, pelo original."""
    def novo(self, s, *a, **k):
        r = orig(self, mostrar(None, s) if isinstance(s, str) else s, *a, **k)
        if (r == -1 or r == []) and isinstance(s, str):
            r = orig(self, s, *a, **k)
        return r
    return novo


def _estatico(posicoes, item_lista: int | None = None, volta=None):
    """Função estática: traduz os argumentos de texto nas posições (e a lista de itens); volta = índice do
    resultado (tupla) a devolver em português."""
    def fab(orig):
        def novo(*a, **k):
            a = list(a)
            for p in posicoes:
                if p < len(a) and isinstance(a[p], str):
                    a[p] = _filtro(a[p]) if ";;" in a[p] or "(*" in a[p] else mostrar(None, a[p])
            for kw in ("title", "text", "label", "caption"):
                if isinstance(k.get(kw), str):
                    k[kw] = mostrar(None, k[kw])
            if isinstance(k.get("filter"), str):
                k["filter"] = _filtro(k["filter"])
            if item_lista is not None and item_lista < len(a) and isinstance(a[item_lista], (list, tuple)):
                a[item_lista] = [mostrar(None, x) if isinstance(x, str) else x for x in a[item_lista]]
            r = orig(*a, **k)
            if volta is not None and isinstance(r, tuple) and len(r) > volta and isinstance(r[volta], str):
                r = (*r[:volta], voltar(None, r[volta]), *r[volta + 1:])
            return r
        return staticmethod(novo)
    return fab


def _filtro(f: str) -> str:
    return ";;".join(mostrar(None, p) for p in f.split(";;"))


def _item_dados(orig):
    """setItemData(i, valor, papel): só a dica (ToolTipRole) é texto exibido."""
    from PySide6.QtCore import Qt

    def novo(self, i, valor, papel=Qt.UserRole):
        if papel == Qt.ToolTipRole and isinstance(valor, str):
            valor = mostrar(None, valor)
        return orig(self, i, valor, papel)
    return novo


def _cabecalho(orig):
    """headerData dos modelos próprios (QAbstractTableModel): o título da coluna traduzido."""
    from PySide6.QtCore import Qt

    def novo(self, sec, ori, role=Qt.DisplayRole):
        r = orig(self, sec, ori, role)
        return I.texto(r) if isinstance(r, str) and role == Qt.DisplayRole else r
    return novo


def instalar(trocar):
    """Troca os métodos (trocar = interface.idioma_qt.trocar, que lembra como desfazer)."""
    from PySide6 import QtGui, QtWidgets as W
    um, lista = _primeiro(1), _primeiro(1, listas=True)
    dois = _primeiro(2)
    setters = [
        (W.QWidget, ("setWindowTitle", "setToolTip", "setStatusTip", "setWhatsThis"), um),
        (W.QLabel, ("setText", "__init__"), um),
        (W.QAbstractButton, ("setText",), um),
        (W.QPushButton, ("__init__",), um), (W.QCheckBox, ("__init__",), um), (W.QRadioButton, ("__init__",), um),
        (W.QGroupBox, ("setTitle", "__init__"), um), (W.QDockWidget, ("__init__",), um),
        (W.QMenu, ("setTitle", "__init__", "addAction", "addMenu", "addSection"), um),
        (W.QMenuBar, ("addMenu", "addAction"), um), (W.QToolBar, ("addAction",), um),
        (QtGui.QAction, ("__init__", "setText", "setToolTip", "setStatusTip", "setIconText"), um),
        (W.QComboBox, ("addItem", "insertItem", "setItemText", "setCurrentText"), um),
        (W.QComboBox, ("addItems", "insertItems"), lista),
        (W.QListWidget, ("addItem", "insertItem"), um), (W.QListWidget, ("addItems", "insertItems"), lista),
        (W.QTabWidget, ("addTab", "insertTab", "setTabText", "setTabToolTip"), um),
        (W.QTabBar, ("addTab", "insertTab", "setTabText", "setTabToolTip"), um),
        (W.QTableWidget, ("setHorizontalHeaderLabels", "setVerticalHeaderLabels"), lista),
        (W.QTreeWidget, ("setHeaderLabels",), lista), (W.QTreeWidget, ("setHeaderLabel",), um),
        (W.QTreeWidgetItem, ("__init__",), lista), (W.QTreeWidgetItem, ("setText", "setToolTip"), um),
        (W.QTableWidgetItem, ("__init__", "setText", "setToolTip"), um),
        (W.QListWidgetItem, ("__init__", "setText", "setToolTip"), um),
        (W.QFormLayout, ("addRow", "insertRow"), um),
        (W.QLineEdit, ("setPlaceholderText",), um), (W.QTextEdit, ("setPlaceholderText",), um),
        (W.QPlainTextEdit, ("setPlaceholderText", "appendPlainText"), um),
        (W.QAbstractSpinBox, ("setSpecialValueText",), um),
        (W.QStatusBar, ("showMessage",), um), (W.QDialogButtonBox, ("addButton",), um),
        (W.QProgressDialog, ("__init__",), dois), (W.QProgressDialog, ("setLabelText",), um),
        (W.QMessageBox, ("__init__",), dois),
        (W.QMessageBox, ("setText", "setInformativeText", "setDetailedText", "setWindowTitle"), um),
    ]
    for cls, nomes, fab in setters:
        for nome in nomes:
            trocar(cls, nome, fab)
    getters = [
        (W.QComboBox, ("currentText", "itemText")), (W.QAbstractButton, ("text",)), (W.QLabel, ("text",)),
        (QtGui.QAction, ("text", "toolTip")), (W.QGroupBox, ("title",)), (W.QMenu, ("title",)),
        (W.QWidget, ("windowTitle", "toolTip")), (W.QTabBar, ("tabText",)), (W.QTabWidget, ("tabText",)),
        (W.QTreeWidgetItem, ("text", "toolTip")), (W.QTableWidgetItem, ("text",)), (W.QListWidgetItem, ("text",)),
    ]
    for cls, nomes in getters:
        for nome in nomes:
            trocar(cls, nome, _getter)
    for cls, nome in ((W.QComboBox, "findText"), (W.QListWidget, "findItems"), (W.QTreeWidget, "findItems")):
        trocar(cls, nome, _achar)
    trocar(W.QComboBox, "setItemData", _item_dados)
    estaticos = [
        (W.QMessageBox, ("information", "warning", "critical", "question", "about"), (1, 2), None, None),
        (W.QInputDialog, ("getText", "getInt", "getDouble", "getMultiLineText"), (1, 2), None, None),
        (W.QInputDialog, ("getItem",), (1, 2), 3, 0),
        (W.QFileDialog, ("getOpenFileName", "getSaveFileName", "getOpenFileNames"), (1, 3), None, 1),
        (W.QFileDialog, ("getExistingDirectory",), (1,), None, None),
        (W.QToolTip, ("showText",), (1,), None, None),
    ]
    for cls, nomes, pos, itens, volta in estaticos:
        for nome in nomes:
            trocar(cls, nome, _estatico(pos, itens, volta))
    from interface.editor_abas.tabela_modelo import _Modelo
    from interface.tabela_resultados import _Modelo as _ModeloRes
    for modelo in (_Modelo, _ModeloRes):                 # tabelas sobre modelo de dados: título das colunas
        trocar(modelo, "headerData", _cabecalho)
