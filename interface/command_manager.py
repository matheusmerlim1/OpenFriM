"""CommandManager como o do SOLIDWORKS: abas embaixo (na ordem do trabalho — Esboço → Perfil → Fixações e cargas →
Análise e ajustes) e, em cada aba, os comandos da esquerda para a direita: botões grandes (ícone + texto embaixo),
colunas de botões pequenos (ícone + texto ao lado) e botões com menu (▾) para as variantes (ex.: Retângulo de canto /
pelo centro / por 3 pontos)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMenu, QSizePolicy, QStackedWidget, QTabBar, QToolButton,
                               QVBoxLayout, QWidget)


HIFENIZAR = {"Contraventamento": "Contra-\nventamento"}   # senão o Qt corta no meio ("Con…nto")


def duas_linhas(texto: str, max_linha: int = 10) -> str:
    """Rótulo de botão grande: texto longo quebra em 2 linhas no espaço mais perto do meio (nada de "Membro…utural")."""
    if texto in HIFENIZAR:                                   # palavra única longa: quebra na sílaba
        return HIFENIZAR[texto]
    if len(texto) <= max_linha or " " not in texto:
        return texto
    meio = len(texto) / 2
    k = min((i for i, c in enumerate(texto) if c == " "), key=lambda i: abs(i - meio))
    return texto[:k] + "\n" + texto[k + 1:]


class Pagina(QWidget):
    """Uma aba do CommandManager."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(4, 2, 4, 2)
        self.h.setSpacing(2)
        self.h.addStretch(1)
        self.botoes: dict[str, QToolButton] = {}

    def _inserir(self, w):
        self.h.insertWidget(self.h.count() - 1, w)

    def _botao(self, acao: QAction, grande: bool) -> QToolButton:
        b = QToolButton()
        b.setDefaultAction(acao)
        b.setAutoRaise(True)
        from interface.dica_animada import instalar
        instalar(b)                                              # balão com mini animação ao parar o mouse
        if grande:
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(32, 32))
            b.setMinimumWidth(58)
            b.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            b.setText(duas_linhas(acao.text()))
            acao.changed.connect(lambda b=b, a=acao: b.setText(duas_linhas(a.text())))   # texto que muda (ex.: perfis/linhas)
        else:
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.setIconSize(QSize(18, 18))
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.botoes[acao.text()] = b
        return b

    def grande(self, acao: QAction, menu: list[QAction] | None = None) -> QToolButton:
        """Botão grande; com menu = variantes (o clique no corpo usa a ação principal, a seta abre as outras)."""
        b = self._botao(acao, True)
        if menu:
            mn = QMenu(b)
            for a in menu:
                mn.addAction(a)
            b.setMenu(mn)
            b.setPopupMode(QToolButton.MenuButtonPopup)
        self._inserir(b)
        return b

    def coluna(self, acoes: list[QAction]) -> QWidget:
        """Até 3 botões pequenos empilhados (como as colunas do SOLIDWORKS)."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        for a in acoes:
            v.addWidget(self._botao(a, False))
        v.addStretch(1)
        self._inserir(w)
        return w

    def widget(self, w: QWidget, rotulo: str | None = None) -> QWidget:
        if rotulo:
            c = QWidget()
            v = QVBoxLayout(c)
            v.setContentsMargins(2, 0, 2, 0)
            v.setSpacing(0)
            lb = QLabel(rotulo)
            lb.setStyleSheet("font-size: 8pt; color: #78909c;")
            v.addWidget(lb)
            v.addWidget(w)
            v.addStretch(1)
            w = c
        self._inserir(w)
        return w

    def separador(self):
        f = QFrame()
        f.setFrameShape(QFrame.VLine)
        f.setFrameShadow(QFrame.Sunken)
        self._inserir(f)


class CommandManager(QWidget):
    """Abas embaixo, comandos em cima (QTabBar + QStackedWidget)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.pilha = QStackedWidget()
        self.abas = QTabBar()
        self.abas.setExpanding(False)
        self.abas.setDrawBase(True)
        self.abas.setShape(QTabBar.RoundedSouth)               # abas embaixo, como no SOLIDWORKS
        v.addWidget(self.pilha)
        v.addWidget(self.abas)
        self.paginas: dict[str, Pagina] = {}
        self.abas.currentChanged.connect(self.pilha.setCurrentIndex)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def aba(self, nome: str, dica: str = "") -> Pagina:
        p = Pagina()
        self.paginas[nome] = p
        self.pilha.addWidget(p)
        k = self.abas.addTab(nome)
        if dica:
            self.abas.setTabToolTip(k, dica)
        return p

    def mostrar(self, nome: str):
        k = list(self.paginas).index(nome)
        self.abas.setCurrentIndex(k)

    def atual(self) -> str:
        return list(self.paginas)[self.abas.currentIndex()]
