"""Ordem do Tab = posição na tela (UX A18, 25/dez): de cima para baixo e, na mesma linha, da esquerda para a direita.

A cadeia de foco do Qt segue a ordem em que os campos foram criados; nas Cargas a caixa "Carga segundo a norma" (no
fim do painel) vinha antes da lista de Grupos (no topo) e o botão de cor antes do Padrão de carga; no Link o Tab
descia a coluna U1→U2→U3 antes de ir a R1; no Vento ia pela coluna inteira. Aqui a ordem é refeita pela geometria,
por blocos: os filhos de cada caixa são postos em linhas (o que se sobrepõe na vertical é da mesma linha), cada
linha da esquerda para a direita, e dentro de cada caixa o mesmo (uma caixa inteira antes da caixa ao lado — o olho
lê a caixa toda). ligar() refaz a ordem quando o painel aparece ou muda de forma (caixa recolhida, modo trocado)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QAbstractItemView, QAbstractScrollArea, QPlainTextEdit, QTextEdit, QWidget

_FOLHA_ROLAGEM = (QAbstractItemView, QTextEdit, QPlainTextEdit)       # rolagens que são campo (não caixa)


def _foco(w: QWidget) -> bool:
    return (w.focusPolicy() & Qt.FocusPolicy.TabFocus) == Qt.FocusPolicy.TabFocus and w.isEnabled()


def _filhos(c: QWidget) -> list[QWidget]:
    if isinstance(c, QAbstractScrollArea) and not isinstance(c, _FOLHA_ROLAGEM):
        dentro = getattr(c, "widget", None)
        dentro = dentro() if callable(dentro) else None
        return [dentro] if dentro is not None else []
    return [w for w in c.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
            if not w.isWindow()]


def _linhas(raiz: QWidget, ws: list[QWidget]) -> list[QWidget]:
    """Os widgets em linhas (sobreposição vertical = mesma linha), cada linha da esquerda para a direita."""
    def ret(w):
        p = w.mapTo(raiz, w.rect().topLeft())
        return p.x(), p.y(), p.y() + max(w.height(), 1)
    itens = sorted(((ret(w), w) for w in ws), key=lambda t: (t[0][1], t[0][0]))
    saida, linha, fundo = [], [], None
    for (x, y, y2), w in itens:
        if linha and y >= fundo - 2:                  # começa abaixo do 1º da linha: linha nova
            saida += [v for _, v in sorted(linha, key=lambda t: t[0])]
            linha, fundo = [], None
        linha.append((x, w))
        fundo = y2 if fundo is None else fundo             # a linha vai até o fundo do 1º widget dela
    saida += [v for _, v in sorted(linha, key=lambda t: t[0])]
    return saida


def ordem(raiz: QWidget, c: QWidget | None = None) -> list[QWidget]:
    """Campos visíveis que recebem Tab, na ordem de leitura por blocos."""
    c = raiz if c is None else c
    vis = [w for w in _filhos(c) if w.isVisibleTo(raiz)]
    r = []
    for w in _linhas(raiz, vis):
        if _foco(w) and w.focusProxy() is None and not (isinstance(w, QAbstractScrollArea)
                                                        and not isinstance(w, _FOLHA_ROLAGEM)):
            r.append(w)
        else:
            r += ordem(raiz, w)
    return r


def aplicar(raiz: QWidget) -> list[QWidget]:
    """Refaz a cadeia de Tab dos campos visíveis de 'raiz' pela posição; devolve a ordem."""
    ws = ordem(raiz)
    for a, b in zip(ws, ws[1:]):
        QWidget.setTabOrder(a, b)
    return ws


class _Vigia(QObject):
    """Refaz a ordem (adiada, uma vez por rodada de eventos) quando a raiz aparece ou o layout de dentro muda."""

    EVENTOS = (QEvent.Type.Show, QEvent.Type.LayoutRequest)

    def __init__(self, raiz: QWidget):
        super().__init__(raiz)
        self.raiz = raiz
        self.t = QTimer(self, singleShot=True, interval=0)
        self.t.timeout.connect(self._refazer)
        self.vigiar()

    def vigiar(self):
        for w in [self.raiz, *self.raiz.findChildren(QWidget)]:
            if w.layout() is not None or w is self.raiz:
                w.installEventFilter(self)

    def _refazer(self):
        if self.raiz.isVisible():
            aplicar(self.raiz)

    def eventFilter(self, obj, ev):  # noqa: N802 — nome do Qt
        if ev.type() in self.EVENTOS:
            self.t.start()
        return False


def ligar(raiz: QWidget) -> QWidget:
    """A ordem do Tab de 'raiz' acompanha a posição na tela daqui em diante."""
    if getattr(raiz, "_vigia_tab", None) is None:
        raiz._vigia_tab = _Vigia(raiz)
    if raiz.isVisible():                            # e já agora (o Show pode ter passado antes de ligar)
        aplicar(raiz)
    raiz._vigia_tab.t.start()
    return raiz
