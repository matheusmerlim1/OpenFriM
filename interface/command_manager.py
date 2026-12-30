"""CommandManager como o do SOLIDWORKS: abas embaixo (na ordem do trabalho — Esboço → Perfil → Fixações e cargas →
Análise e ajustes) e, em cada aba, os comandos da esquerda para a direita: botões grandes (ícone + texto embaixo),
colunas de botões pequenos (ícone + texto ao lado) e botões com menu (▾) para as variantes (ex.: Retângulo de canto /
pelo centro / por 3 pontos)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QMenu, QScrollArea, QSizePolicy, QStackedWidget, QTabBar,
                               QToolButton, QVBoxLayout, QWidget)


# fim do fluxo e comandos principais: os últimos a perder o rótulo quando a faixa compacta (UX A04)
MANTER_ROTULO = ("Relatório", "Tabelas", "Verificar norma", "Analisar", "Membro estrutural", "Fixação", "Cargas",
                 "Configurar cascas…", "Ver malha", "Combinações")
HIFENIZAR = {"Contraventamento": "Contra-\nventamento", "Deslocamentos": "Desloca-\nmentos"}   # senão o Qt corta no meio ("Con…nto")


def duas_linhas(texto: str, max_linha: int = 10) -> str:
    """Rótulo de botão grande: texto longo quebra em 2 linhas no espaço mais perto do meio (nada de "Membro…utural")."""
    if texto in HIFENIZAR:                                   # palavra única longa: quebra na sílaba
        return HIFENIZAR[texto]
    if len(texto) <= max_linha or " " not in texto:
        return texto
    meio = len(texto) / 2
    k = min((i for i, c in enumerate(texto) if c == " "), key=lambda i: abs(i - meio))
    return texto[:k] + "\n" + texto[k + 1:]


def _rotular(b: QToolButton, acao: QAction):
    """Texto do botão grande em 2 linhas. Fora do português traduz a frase INTEIRA e só depois quebra (UX A02)."""
    from nucleo import idioma as I
    txt = acao.text()
    if I.ativo():
        from interface import idioma_qt
        idioma_qt.exibir(b, "setText", duas_linhas(I.texto(txt)), duas_linhas(txt))
    else:
        b.setText(duas_linhas(txt))


def _compacto(b: QToolButton, sim: bool):
    """Só ícone (texto na dica) ou o estilo normal do botão (grande: texto embaixo; pequeno: texto ao lado)."""
    normal = Qt.ToolButtonTextUnderIcon if isinstance(b, _BotaoGrande) else Qt.ToolButtonTextBesideIcon
    b.setToolButtonStyle(Qt.ToolButtonIconOnly if sim else normal)
    b.setProperty("compacto", sim)
    if sim and b.defaultAction() is not None and not b.defaultAction().toolTip():
        b.defaultAction().setToolTip(b.defaultAction().text())


class _BotaoGrande(QToolButton):
    """Botão grande que nunca fica mais estreito que o texto (a faixa espremia e cortava "Deslocamentos" em tela
    de 1366 px, 16/dez) — se a aba não couber, ela rola (_Rolagem)."""

    def minimumSizeHint(self) -> QSize:
        h = self.sizeHint()
        piso = h.width() if self.property("compacto") else max(58, h.width())     # só ícone: largura do ícone
        return QSize(piso, super().minimumSizeHint().height())


class _Rolagem(QScrollArea):
    """Aba que não cabe na largura da janela rola na horizontal (roda do mouse ou barra fina), sem cortar texto."""

    BARRA = 8

    def __init__(self, pagina: QWidget):
        super().__init__()
        self.setWidget(pagina)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.horizontalScrollBar().setStyleSheet(f"QScrollBar:horizontal {{ height: {self.BARRA}px; }}")

    def sizeHint(self) -> QSize:
        h = self.widget().sizeHint()
        return QSize(h.width(), h.height() + self.BARRA)

    def minimumSizeHint(self) -> QSize:
        return QSize(100, self.widget().sizeHint().height() + self.BARRA)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.compactar()

    def showEvent(self, ev):
        super().showEvent(ev)
        self.compactar()

    def compactar(self):
        """Faixa mais larga que a janela: botões viram só ícone (com a dica) até caber, os pequenos primeiro e, entre
        eles, os de texto mais largo (UX A04, 25/dez: com ~1100 px, Relatório/Tabelas/Valores ficavam atrás da
        rolagem). Nada some; a rolagem fica só para o que nem assim couber."""
        pagina, livre = self.widget(), self.viewport().width() or self.width()
        if livre <= 0 or getattr(self, "_livre", None) == livre:
            return
        self._livre = livre
        pagina.compactar(livre)

    def wheelEvent(self, ev):
        barra = self.horizontalScrollBar()
        if barra.maximum() > 0:                                # roda do mouse anda na faixa
            barra.setValue(barra.value() - ev.angleDelta().y())
            ev.accept()
        else:
            super().wheelEvent(ev)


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

    def compactar(self, livre: int) -> list[QToolButton]:
        """Botões só com ícone até a página caber em 'livre' px; devolve os que ficaram só com ícone."""
        bts = list(dict.fromkeys(self.botoes.values()))
        for b in bts:
            _compacto(b, False)
        if self.largura() <= livre:
            return []
        def ganho(b):
            antes = b.sizeHint().width()
            _compacto(b, True)
            g = antes - b.sizeHint().width()
            _compacto(b, False)
            return g
        manter = {b for k, b in self.botoes.items() if k in MANTER_ROTULO}
        ordem = sorted(bts, key=lambda b: (b in manter, isinstance(b, _BotaoGrande), -ganho(b)))
        feitos = []
        for b in ordem:
            _compacto(b, True)
            feitos.append(b)
            if self.largura() <= livre:
                break
        return feitos

    def largura(self) -> int:
        """Largura pedida agora (as colunas de botões pequenos guardam a medida: invalida antes)."""
        for c in self.findChildren(QWidget):
            if c.layout() is not None:
                c.layout().invalidate()
        self.h.invalidate()
        return self.sizeHint().width()

    def _botao(self, acao: QAction, grande: bool) -> QToolButton:
        b = _BotaoGrande() if grande else QToolButton()
        b.setDefaultAction(acao)
        b.setAutoRaise(True)
        from interface.dica_animada import instalar
        instalar(b)                                              # balão com mini animação ao parar o mouse
        if grande:
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(32, 32))
            b.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            _rotular(b, acao)
            acao.changed.connect(lambda b=b, a=acao: _rotular(b, a))   # texto que muda (ex.: perfis/linhas)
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
        """Até 3 botões pequenos empilhados (como as colunas do SOLIDWORKS); mais que 3 viram outra coluna — uma
        coluna de 4 deixava a faixa toda mais alta, com espaço vazio embaixo nas outras abas (16/dez)."""
        if len(acoes) > 3:
            w = self.coluna(acoes[:3])
            self.coluna(acoes[3:])
            return w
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
        self.pilha.addWidget(_Rolagem(p))
        k = self.abas.addTab(nome)
        if dica:
            self.abas.setTabToolTip(k, dica)
        return p

    def mostrar(self, nome: str):
        k = list(self.paginas).index(nome)
        self.abas.setCurrentIndex(k)

    def atual(self) -> str:
        return list(self.paginas)[self.abas.currentIndex()]
