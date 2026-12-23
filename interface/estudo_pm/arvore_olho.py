"""Olho da árvore do modelo (pedido de 23/dez: "em cada elemento tem que adicionar um olho para mostrar ou não aquele
elemento, no caso mostrar um esboço, um plano"), como o Mostrar / Ocultar do FeatureManager do SOLIDWORKS.

Coluna à esquerda do nome com o olho (aberto = visível; fechado e cinza = oculto, com o texto cinza). Clique no olho
alterna; Ctrl+clique no olho de uma pasta (Membros estruturais, Fixações, Sapatas, Lingas, Cargas, Áreas) alterna
cada item dela. Os padrões de carga usam a própria caixa de marcar como olho (como antes); o olho da pasta Cargas
externas liga/desliga todos. O conjunto fica no modelo (nucleo/visibilidade, gravado no .$2k) e não muda a análise."""
from __future__ import annotations

from collections.abc import MutableSet

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QHeaderView

from nucleo import visibilidade as V

COLUNA = 1
CINZA = "#9e9e9e"
DICA = "Mostrar / ocultar na vista (Ctrl+clique no olho da pasta: cada item dela)"
_ICONES: dict = {}
_CINZA_ROLE = Qt.UserRole + 7


def icone_olho(aberto: bool, tam: int = 16) -> QIcon:
    """Olho aberto (azul) ou fechado com risco (cinza)."""
    k = (aberto, tam)
    if k in _ICONES:
        return _ICONES[k]
    px = QPixmap(tam, tam)
    px.fill(Qt.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(tam / 16.0, tam / 16.0)
    cor = QColor("#1565c0" if aberto else CINZA)
    p.setPen(QPen(cor, 1.4))
    olho = QPainterPath(QPointF(1.5, 8))
    olho.quadTo(QPointF(8, 1.5), QPointF(14.5, 8))
    olho.quadTo(QPointF(8, 14.5), QPointF(1.5, 8))
    p.drawPath(olho)
    if aberto:
        p.setBrush(cor)
        p.drawEllipse(QPointF(8, 8), 2.4, 2.4)
    else:
        p.setPen(QPen(cor, 1.6))
        p.drawLine(QPointF(2.5, 13.5), QPointF(13.5, 2.5))
    p.end()
    _ICONES[k] = QIcon(px)
    return _ICONES[k]


def preparar(arv):
    """Duas colunas: o olho (lógica 1) aparece à esquerda do nome; a árvore (▸) continua na coluna do nome."""
    arv.setColumnCount(2)
    h = arv.header()
    h.setSectionResizeMode(COLUNA, QHeaderView.Fixed)
    h.resizeSection(COLUNA, 22)
    h.setMinimumSectionSize(16)
    if h.visualIndex(COLUNA) != 0:
        h.moveSection(h.visualIndex(COLUNA), 0)
    arv.setTreePosition(0)


def _ocultavel(ch) -> bool:
    return bool(ch) and V.ocultavel(ch) and ch[0] != "padrao"


def pintar(arv):
    """Olho de cada item e texto cinza no que está oculto (sem recarregar a árvore). Rodada 8 de tempo (23/dez):
    a árvore percorrida de cima para baixo levando "a pasta de cima está oculta" — o pai não é relido a cada filho
    e, sem nada oculto no modelo, nenhuma conta de oculto (a cada edição no andaime grande); o mesmo resultado."""
    m = getattr(arv, "m", None)
    if m is None:
        return
    algum = bool(getattr(m, "ocultos_vista", None))
    aberto, fechado = icone_olho(True), icone_olho(False)

    def item(it, herdado: bool) -> bool:
        """Pinta o item; devolve o "herdado" dos filhos (o item é ocultável e está oculto)."""
        ch = it.data(0, Qt.UserRole)
        if not ch:
            return False
        ocv = V.ocultavel(ch)
        oc = V.oculto(m, ch) if ocv and algum else False
        if ocv and ch[0] != "padrao":                                  # = _ocultavel(ch)
            it.setIcon(COLUNA, fechado if oc else aberto)
            it.setToolTip(COLUNA, DICA)
        if ch[0] == "padrao":
            it.setCheckState(0, Qt.Unchecked if oc else Qt.Checked)
        if oc or herdado:                                              # só mexe na cor que ele mesmo pôs (o
            it.setForeground(0, QBrush(QColor(CINZA)))                 # vermelho do erro fica)
            it.setData(COLUNA, _CINZA_ROLE, True)
        elif it.data(COLUNA, _CINZA_ROLE):
            it.setForeground(0, QBrush())
            it.setData(COLUNA, _CINZA_ROLE, False)
        return ocv and oc

    arv._carregando, antes = True, getattr(arv, "_carregando", False)
    try:
        pilha = [(arv.topLevelItem(k), False) for k in range(arv.topLevelItemCount())]
        while pilha:
            it, herdado = pilha.pop()
            h = item(it, herdado)
            pilha.extend((it.child(k), h) for k in range(it.childCount()))
    finally:
        arv._carregando = antes


def filhos_ocultaveis(arv, ch) -> list:
    """Chaves dos itens (ocultáveis) dentro da pasta ch."""
    it = arv.item_de(tuple(ch))
    if it is None:
        return []
    out = []
    for k in range(it.childCount()):
        c = it.child(k).data(0, Qt.UserRole)
        if c and V.ocultavel(c):
            out.append(tuple(c))
    return out


def clicou(arv, it, coluna: int) -> bool:
    """Clique no olho: alterna (Ctrl na pasta: os filhos). True = era o olho (não escolhe o item)."""
    if coluna != COLUNA:
        return False
    ch = it.data(0, Qt.UserRole)
    if not _ocultavel(ch):
        return ch is not None and ch[0] == "padrao"
    ctrl = bool(QApplication.keyboardModifiers() & Qt.ControlModifier)
    filhos = filhos_ocultaveis(arv, ch) if ctrl and ch[0] in V.PASTAS else []
    arv.acao.emit("ocultar_filhos" if filhos else "ocultar", (tuple(ch), filhos) if filhos else tuple(ch))
    return True


def menu(arv, mn, ch) -> None:
    """Botão direito: Mostrar / Ocultar (todos os tipos ocultáveis)."""
    m = getattr(arv, "m", None)
    if m is None or not V.ocultavel(ch or ()):
        return
    oc = V.oculto(m, ch)
    mn.addAction(icone_olho(oc), "Mostrar" if oc else "Ocultar", lambda: arv.acao.emit("ocultar", tuple(ch)))
    mn.addSeparator()


class PadroesOcultos(MutableSet):
    """Nomes dos padrões ocultos (a antiga arvore.ocultos), lidos e gravados no conjunto do modelo."""

    def __init__(self, arv):
        self.arv = arv

    def _m(self):
        return getattr(self.arv, "m", None)

    def __contains__(self, p):
        m = self._m()
        return m is not None and V.oculto(m, ("padrao", p))

    def __iter__(self):
        m = self._m()
        return iter(sorted(V.padroes_ocultos(m)) if m is not None else [])

    def __len__(self):
        return len(list(iter(self)))

    def add(self, p):
        m = self._m()
        if m is not None:
            V.definir(m, ("padrao", p), True)

    def discard(self, p):
        m = self._m()
        if m is None:
            return
        if V.oculto(m, ("grupo_cargas",)):                     # pasta oculta: mostra só este (os outros ficam)
            V.definir(m, ("grupo_cargas",), False)
            for q in m.padroes:
                if q != p:
                    V.definir(m, ("padrao", q), True)
        V.definir(m, ("padrao", p), False)

    def trocar(self, nomes):
        """arvore.ocultos = {…} (ex. Mostrar só este padrão)."""
        m = self._m()
        if m is None:
            return
        s = V.ocultos(m)
        for c in [c for c in s if c[0] == "padrao"] + [("grupo_cargas",)]:
            s.discard(c)
        for p in nomes:
            s.add(("padrao", p))
