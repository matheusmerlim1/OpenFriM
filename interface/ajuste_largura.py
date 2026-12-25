"""Painéis da esquerda que se ajustam à largura (pedido de 23/dez: "quando eu comprimo ela parte do texto é escondido;
ele tem que se ajustar até um tamanho mínimo, depois só escondendo a barra mesmo").

Regras aplicadas a qualquer página da pilha da esquerda (PropertyManager de todas as ferramentas, sem editar painel a
painel), quando ela aparece e quando a largura muda:
- QLabel com texto: quebra linha (wordWrap);
- QCheckBox / QRadioButton: o texto quebra em linhas quando não cabe (o texto original volta quando cabe);
- QPushButton / QToolButton com texto: encolhem com o texto abreviado ("Excluir gr…") e o texto inteiro na dica;
- título de QGroupBox: abreviado do mesmo jeito, mas a caixa nunca fica mais estreita que o conteúdo;
- QLineEdit / spin: nunca abaixo da largura mínima deles (merge de 23/dez: SpinComprimento a 40 px com mínimo 48
  cortava o número);
- QComboBox: ocupa a linha; a doca abre larga o bastante para o texto escolhido inteiro; só no mínimo da doca
  a lista abrevia (até _MIN_COMBO px), com o texto inteiro na dica e a lista aberta larga; lista que o painel
  pediu "ajustada ao conteúdo" fica sempre com o maior item;
- listas/tabelas: mínimo pequeno (elas rolam); abas: setas de rolagem;
- QFormLayout: rótulo em cima do campo quando a linha não cabe (WrapLongRows) e, abaixo de ESTREITO px, em todas.
A doca tem largura mínima LARGURA_MIN — ou a do painel aberto, se ele não couber (o painel mais largo manda); abaixo
disso, só escondendo a doca (◂ ou ×), como antes (piso e alargar: interface/ajuste_largura_doca). Regra do
usuário: "texto nunca cortado"."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QFormLayout,
                               QGroupBox, QLabel, QLineEdit, QPushButton, QRadioButton, QSizePolicy, QStyle,
                               QTabWidget, QToolButton, QWidget)

LARGURA_MIN = 290              # px: a doca da esquerda não fica mais estreita que isto (270 até o merge de 23/dez:
                               # o desenho do Alinhamento do perfil, 230 px, + margens + rolagem não cabia)
_MIN_LISTA = 120
_MIN_COMBO = 70                # px: lista no piso da doca (texto inteiro na dica)
_SETA_COMBO = 30               # px: seta e margens da QComboBox além do texto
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


def _texto_combo(cb) -> int:
    """px para o texto escolhido inteiro (texto + seta + ícone)."""
    ico = cb.iconSize().width() + 4 if not cb.itemIcon(cb.currentIndex()).isNull() else 0
    return cb.fontMetrics().horizontalAdvance(cb.currentText()) + _SETA_COMBO + ico


def _ajustar_combo(cb):
    """Largura mínima da QComboBox. Lista que o painel pediu "ajustada ao conteúdo": o maior item, sempre. As outras:
    o texto escolhido até _MIN_COMBO px, com o texto inteiro na dica — a doca abre larga o bastante para o texto
    inteiro (ajuste_largura_doca) e só no mínimo dela, arrastada pelo usuário, a lista abrevia."""
    try:
        pol = cb.sizeAdjustPolicy()
        if pol in (QComboBox.AdjustToContents, QComboBox.AdjustToContentsOnFirstShow):
            larg = cb.minimumSizeHint().width()
        else:
            larg = min(_texto_combo(cb), _MIN_COMBO)
        larg = max(larg, cb.property("aj_min_painel") or 0)            # mínimo que o próprio painel pôs
        if cb.currentText() and not cb.toolTip():
            cb.setToolTip(cb.currentText())
        if cb.minimumWidth() != larg:
            cb.setMinimumWidth(larg)
    except RuntimeError:                                                 # já destruída
        pass


def _lista_mudou(*_):
    from interface.ajuste_largura_doca import pisos
    pisos()


def _ajustar_conteudo(g):
    """A caixa (título abreviável) nunca fica mais estreita que o que está dentro dela."""
    lay = g.layout()
    larg = max(_MIN_LISTA, lay.totalMinimumSize().width() if lay is not None else 0)
    if g.minimumWidth() != larg:
        g.setMinimumWidth(larg)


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
    docas: list = []                                                     # (pilha, doca) ligadas
    outras: list = []                                                    # docas ao lado (abas): só o mínimo

    def eventFilter(self, w, ev):
        if ev.type() in (QEvent.LayoutRequest, QEvent.Show) and w.property("aj_pagina"):
            adaptar(w)                                                   # campos criados depois (outra ferramenta)
            from interface.ajuste_largura_doca import pisos
            pisos()
        elif ev.type() == QEvent.LayoutRequest and isinstance(w, QGroupBox):
            _ajustar_conteudo(w)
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
    """Só para o que quebra linha, abrevia com a dica ou rola (rótulos, botões, listas)."""
    if w.minimumWidth() > minimo or w.minimumSizeHint().width() > minimo:
        w.setMinimumWidth(minimo)
    _soltar(w)


def _soltar(w):
    """Política Fixed vira Preferred (o widget pode crescer/encolher até o mínimo dele)."""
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
                w.setWordWrap(True)                                      # quebra linha: pode estreitar
                _encolher(w, 40)
                w.installEventFilter(_FILTRO)
            elif w.text() and "<" not in w.text():                       # uma palavra: nunca cortada
                w.setMinimumWidth(w.fontMetrics().horizontalAdvance(w.text()) + 2)
        elif isinstance(w, QGroupBox):
            _soltar(w)
            _ajustar_conteudo(w)                                         # título abrevia; o conteúdo não
            w.installEventFilter(_FILTRO)
        elif isinstance(w, (QCheckBox, QRadioButton, QPushButton, QToolButton)):
            if isinstance(w, QToolButton) and not w.text():
                continue
            _encolher(w, min(_MIN_BOTAO, w.sizeHint().width()))         # texto quebra/abrevia com a dica
            w.installEventFilter(_FILTRO)
        elif isinstance(w, QComboBox):
            w.setProperty("aj_min_painel", w.minimumWidth())            # ex.: Link › cinta: o maior nome
            if w.view().minimumWidth() < 260:
                w.view().setMinimumWidth(260)
            if w.sizeAdjustPolicy() != QComboBox.AdjustToContents and w.sizeAdjustPolicy() != \
                    QComboBox.AdjustToContentsOnFirstShow:
                w.setMinimumContentsLength(0)                            # o mínimo é o texto escolhido (abaixo)
                QApplication.sendEvent(w, QEvent(QEvent.StyleChange))   # o Qt guarda o mínimo antigo em cache
            sp = w.sizePolicy()
            sp.setHorizontalPolicy(QSizePolicy.Expanding)               # ocupa a linha: texto inteiro se couber
            w.setSizePolicy(sp)
            _ajustar_combo(w)
            w.currentTextChanged.connect(_lista_mudou)
        elif isinstance(w, (QLineEdit, QAbstractSpinBox)):
            _soltar(w)                                                   # nunca abaixo do mínimo dele
        elif isinstance(w, QAbstractItemView) and isinstance(w.parentWidget() and w.parentWidget().parentWidget(),
                                                              QComboBox):
            continue                                  # lista aberta da QComboBox: continua larga (23/dez)
        elif isinstance(w, QTabWidget):
            w.tabBar().setUsesScrollButtons(True)
            w.tabBar().setElideMode(Qt.ElideRight)
            _soltar(w)
        elif isinstance(w, QAbstractItemView):
            _encolher(w, _MIN_LISTA)                                     # listas e tabelas rolam
        lay = w.layout()
        if isinstance(lay, QFormLayout):
            lay.setRowWrapPolicy(QFormLayout.WrapLongRows)
    lay = pagina.layout()
    if isinstance(lay, QFormLayout):
        lay.setRowWrapPolicy(QFormLayout.WrapLongRows)


def ligar(pilha, doca=None, *outras) -> None:
    """Cada página da pilha da esquerda se ajusta ao aparecer; a doca não fica mais estreita que LARGURA_MIN (nem que
    o painel aberto). outras: docas da mesma área (abas ao lado, ex. Exibição) — também se ajustam."""
    from interface.ajuste_largura_doca import pagina_de as _alvo, pisos as _pisos
    def pagina(i):
        adaptar(_alvo(pilha.widget(i)))
        _pisos()
    _Filtro.docas.append((pilha, doca))
    _Filtro.outras.extend(d for d in outras if d is not None)
    pilha.currentChanged.connect(pagina)
    for i in range(pilha.count()):
        adaptar(_alvo(pilha.widget(i)))
    for d in (doca, *outras):
        if d is not None:
            if d is not doca and d.widget() is not None:
                adaptar(_alvo(d.widget()))                # dentro da rolagem (Exibição, UX A01)
            d.setMinimumWidth(LARGURA_MIN)
    _pisos()
