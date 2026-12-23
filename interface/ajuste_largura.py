"""Painéis da esquerda que se ajustam à largura (pedido de 23/dez: "quando eu comprimo ela parte do texto é escondido;
ele tem que se ajustar até um tamanho mínimo, depois só escondendo a barra mesmo").

Regras aplicadas a qualquer página da pilha da esquerda (PropertyManager de todas as ferramentas, sem editar painel a
painel), quando ela aparece e quando a largura muda:
- QLabel com texto: quebra linha (wordWrap);
- QCheckBox / QRadioButton: o texto quebra em linhas quando não cabe (o texto original volta quando cabe);
- QPushButton / QToolButton com texto: encolhem com o texto abreviado ("Excluir gr…") e o texto inteiro na dica;
- título de QGroupBox: abreviado do mesmo jeito (a caixa não fica mais larga que o título);
- QComboBox, campos, listas, tabelas e abas: largura mínima pequena (a lista aberta continua larga);
- QFormLayout: rótulo em cima do campo quando a linha não cabe (WrapLongRows) e, abaixo de ESTREITO px, em todas.
A doca tem largura mínima LARGURA_MIN; abaixo disso, só escondendo a doca (◂ ou ×), como antes."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QCheckBox, QComboBox, QFormLayout, QGroupBox,
                               QLabel, QLineEdit, QPushButton, QRadioButton, QSizePolicy, QStyle, QTabWidget,
                               QToolButton, QWidget)

LARGURA_MIN = 270              # px: a doca da esquerda não fica mais estreita que isto
_MIN_CAMPO = 40
_MIN_COMBO = 70
_MIN_LISTA = 120
_MIN_BOTAO = 36
_ORIG, _FEITO = "aj_orig", "aj_feito"


def _quebrar(fm, texto: str, larg: float) -> str:
    """Quebra o texto em linhas de no máximo larg px (por palavra)."""
    linhas = []
    for par in texto.split("\n"):
        atual = ""
        for w in par.split(" "):
            t = f"{atual} {w}" if atual else w
            if atual and fm.horizontalAdvance(t) > larg:
                linhas.append(atual)
                atual = w
            else:
                atual = t
        linhas.append(atual)
    return "\n".join(linhas)


def _original(w, atual: str) -> str:
    if w.property(_FEITO) != atual:                      # o programa (ou a tradução) trocou o texto: é o novo original
        w.setProperty(_ORIG, atual)
    return w.property(_ORIG) or atual


def _por(w, texto: str, setter):
    if texto != w.property(_FEITO) or texto != (w.title() if isinstance(w, QGroupBox) else w.text()):
        w.setProperty(_FEITO, texto)
        setter(texto)


def _ajustar_marcar(w):
    orig = _original(w, w.text())
    st = w.style()
    ind = st.pixelMetric(QStyle.PM_IndicatorWidth, None, w) + st.pixelMetric(QStyle.PM_CheckBoxLabelSpacing, None, w)
    disp = w.width() - ind - 6
    fm = w.fontMetrics()
    if disp <= 20 or max(fm.horizontalAdvance(t) for t in orig.split("\n")) <= disp:
        novo = orig
    else:
        novo = _quebrar(fm, orig, disp)
    _por(w, novo, w.setText)
    if novo != orig:
        w.setToolTip(w.toolTip() or orig)
    w.updateGeometry()


def _ajustar_botao(w):
    orig = _original(w, w.text())
    if not orig:
        return
    fm = w.fontMetrics()
    folga = 14 + (w.iconSize().width() + 4 if not w.icon().isNull() else 0)   # margens e ícone
    if isinstance(w, QPushButton) and w.menu() is not None:
        folga += 14
    disp = w.width() - folga
    novo = orig if fm.horizontalAdvance(orig) <= disp else fm.elidedText(orig, Qt.ElideRight, max(disp, 12))
    _por(w, novo, w.setText)
    if novo != orig and not w.toolTip():
        w.setToolTip(orig)


def _ajustar_caixa(g):
    orig = _original(g, g.title())
    fm = g.fontMetrics()
    disp = g.width() - 34                                                # seta de recolher e margens
    novo = orig if fm.horizontalAdvance(orig) <= disp else fm.elidedText(orig, Qt.ElideRight, max(disp, 12))
    if novo != orig and not g.toolTip():
        g.setToolTip(orig)
    if novo != g.title():
        g.setProperty(_FEITO, novo)
        g.setTitle(novo)


class _Filtro(QObject):
    def eventFilter(self, w, ev):
        if ev.type() in (QEvent.LayoutRequest, QEvent.Show) and w.property("aj_pagina"):
            adaptar(w)                                                   # campos criados depois (outra ferramenta)
        elif ev.type() == QEvent.Resize:
            try:
                if isinstance(w, (QCheckBox, QRadioButton)):
                    _ajustar_marcar(w)
                elif isinstance(w, (QPushButton, QToolButton)):
                    _ajustar_botao(w)
                elif isinstance(w, QGroupBox):
                    _ajustar_caixa(w)
                elif isinstance(w, QLabel) and w.wordWrap():                 # linha a mais: a altura acompanha
                    h = w.heightForWidth(w.width())                          # (rótulo dentro de linha de form)
                    if h > 0 and h != w.minimumHeight():
                        w.setMinimumHeight(h)
                elif isinstance(w, QWidget) and w.property("aj_pagina"):
                    adaptar(w)                                           # filhos criados depois
                    _formularios(w)
            except RuntimeError:                                         # widget já destruído
                pass
        return False


_FILTRO = _Filtro()


def _encolher(w, minimo):
    if w.minimumWidth() > minimo or w.minimumSizeHint().width() > minimo:
        w.setMinimumWidth(minimo)
    sp = w.sizePolicy()
    if sp.horizontalPolicy() == QSizePolicy.Fixed:
        sp.setHorizontalPolicy(QSizePolicy.Preferred)
        w.setSizePolicy(sp)


_SEM_LIMITE = 16777215
ESTREITO = 330                 # px: abaixo disto, rótulo sempre em cima do campo nos formulários


def _formularios(pagina: QWidget) -> None:
    """Estreito: rótulo em cima do campo em todas as linhas; largo: só nas linhas que não cabem (como antes)."""
    estreito = pagina.width() < ESTREITO
    pol = QFormLayout.WrapAllRows if estreito else QFormLayout.WrapLongRows
    for f in pagina.findChildren(QFormLayout):
        if f.rowWrapPolicy() != pol:
            f.setRowWrapPolicy(pol)
        pai = f.parentWidget()
        if pai is None:
            continue
        m = f.contentsMargins()
        lim = max(pai.width() - m.left() - m.right(), 40) if estreito else _SEM_LIMITE
        for r in range(f.rowCount()):                                    # no WrapAllRows o rótulo usa a largura
            it = f.itemAt(r, QFormLayout.LabelRole)                     # pedida, não a da caixa: limita
            lb = it.widget() if it is not None else None
            if isinstance(lb, QLabel) and lb.maximumWidth() != lim:
                lb.setMaximumWidth(lim)


def adaptar(pagina: QWidget) -> None:
    """Aplica as regras a todos os filhos ainda não ajustados da página (idempotente)."""
    if pagina is None:
        return
    if not pagina.property("aj_pagina"):
        pagina.setProperty("aj_pagina", True)
        pagina.installEventFilter(_FILTRO)
    for w in pagina.findChildren(QWidget):
        if w.property("aj_ok"):
            continue
        w.setProperty("aj_ok", True)
        if isinstance(w, QLabel):
            if w.wordWrap() or (w.text() and not w.pixmap() and " " in w.text().strip()):
                w.setWordWrap(True)
                _encolher(w, 40)
                w.installEventFilter(_FILTRO)
            elif w.text() and "<" not in w.text():                       # uma palavra: nunca cortada
                w.setMinimumWidth(w.fontMetrics().horizontalAdvance(w.text()) + 2)
        elif isinstance(w, (QCheckBox, QRadioButton, QPushButton, QToolButton, QGroupBox)):
            if isinstance(w, QToolButton) and not w.text():
                continue
            _encolher(w, min(_MIN_BOTAO, w.sizeHint().width()) if not isinstance(w, QGroupBox) else _MIN_LISTA)
            w.installEventFilter(_FILTRO)
        elif isinstance(w, QComboBox):
            w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            w.setMinimumContentsLength(min(w.minimumContentsLength() or 6, 6))
            if w.view().minimumWidth() < 260:
                w.view().setMinimumWidth(260)
            _encolher(w, _MIN_COMBO)
        elif isinstance(w, (QLineEdit, QAbstractSpinBox)):
            _encolher(w, _MIN_CAMPO)
        elif isinstance(w, QAbstractItemView) and isinstance(w.parentWidget() and w.parentWidget().parentWidget(),
                                                              QComboBox):
            continue                                  # lista aberta da QComboBox: continua larga (23/dez)
        elif isinstance(w, (QAbstractItemView, QTabWidget)):
            if isinstance(w, QTabWidget):
                w.tabBar().setUsesScrollButtons(True)
                w.tabBar().setElideMode(Qt.ElideRight)
            _encolher(w, _MIN_LISTA)
        lay = w.layout()
        if isinstance(lay, QFormLayout):
            lay.setRowWrapPolicy(QFormLayout.WrapLongRows)
    lay = pagina.layout()
    if isinstance(lay, QFormLayout):
        lay.setRowWrapPolicy(QFormLayout.WrapLongRows)


def ligar(pilha, doca=None, *outras) -> None:
    """Cada página da pilha da esquerda se ajusta ao aparecer; a doca não fica mais estreita que LARGURA_MIN.
    outras: docas da mesma área (abas ao lado, ex. Exibição) — também se ajustam, senão seguram a largura."""
    def pagina(i):
        w = pilha.widget(i)
        alvo = w.widget() if hasattr(w, "widget") and callable(w.widget) and w.widget() is not None else w
        adaptar(alvo)
    pilha.currentChanged.connect(pagina)
    for i in range(pilha.count()):
        pagina(i)
    pilha.setMinimumWidth(LARGURA_MIN - 10)
    for d in (doca, *outras):
        if d is not None:
            if d is not doca and d.widget() is not None:
                adaptar(d.widget())
            d.setMinimumWidth(LARGURA_MIN)
