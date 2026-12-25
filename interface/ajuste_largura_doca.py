"""Piso e largura da doca da esquerda (separado de interface/ajuste_largura em 23/dez): a doca nunca fica mais
estreita que o painel aberto (LARGURA_MIN ou o mínimo dele, com os formulários de rótulo em cima e as listas
abreviáveis — nada passa da borda) e, quando o painel abre ou troca de conteúdo, alarga até as listas mostrarem o
texto escolhido inteiro (no máximo 45 % da janela). Não briga com quem arrasta a borda: só mexe quando o conteúdo
muda, e acompanha o mínimo quando a doca está encostada nele."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFormLayout

from interface.ajuste_largura import LARGURA_MIN, _Filtro, _ajustar_combo, _texto_combo


def pagina_de(w):
    """A página de verdade (dentro da QScrollArea, quando há)."""
    return w.widget() if hasattr(w, "widget") and callable(w.widget) and w.widget() is not None else w


_MEDINDO: list = []


def _larguras_pagina(alvo) -> tuple[int, int]:
    """(piso, cheio): mínimo da página com as listas abreviáveis e quanto ela pede para o texto escolhido de cada
    lista caber inteiro (a lista que mais falta manda — as do mesmo formulário dividem a coluna). Sem mexer duas vezes
    nos mínimos (senão um pedido de layout puxa outro sem fim)."""
    falta = 0
    for cb in alvo.findChildren(QComboBox):
        _ajustar_combo(cb)
        if cb.isVisibleTo(alvo):
            t = _texto_combo(cb)
            lado = [o for o in cb.parentWidget().findChildren(QComboBox) if o.parentWidget() is cb.parentWidget()
                    and o.isVisibleTo(alvo) and abs(o.y() - cb.y()) < 4]          # listas lado a lado dividem
            falta = max(falta, t - cb.minimumWidth() + _coluna_rotulos(cb), (t - cb.width()) * max(len(lado), 1))
    atual = alvo.minimumSizeHint().width()
    return max(atual - _folga_formularios(alvo), 0), atual + falta


def _folga_formularios(alvo) -> int:
    """Quanto a página estreita quando os formulários põem o rótulo em cima do campo (o que acontece abaixo de
    ESTREITO px): o piso é medido já assim, senão ele dependeria da largura atual."""
    folga = 0
    for f in alvo.findChildren(QFormLayout):
        pai = f.parentWidget()
        if f.rowWrapPolicy() == QFormLayout.WrapAllRows or pai is None or not pai.isVisibleTo(alvo):
            continue
        lab = fld = 0
        for r in range(f.rowCount()):
            for papel, atual in ((QFormLayout.LabelRole, "lab"), (QFormLayout.FieldRole, "fld")):
                it = f.itemAt(r, papel)
                if it is None or it.isEmpty():
                    continue
                w = it.minimumSize().width()
                if atual == "lab":
                    lab = max(lab, w)
                else:
                    fld = max(fld, w)
        m = f.contentsMargins()
        folga = max(folga, f.minimumSize().width() - (max(lab, fld) + m.left() + m.right()))
    return folga


def _coluna_rotulos(cb) -> int:
    """Largura da coluna de rótulos do formulário da lista (larga, o rótulo fica ao lado do campo)."""
    lay = cb.parentWidget().layout() if cb.parentWidget() is not None else None
    if not isinstance(lay, QFormLayout) or lay.indexOf(cb) < 0:
        return 0
    rots = [lay.itemAt(r, QFormLayout.LabelRole) for r in range(lay.rowCount())]
    return max((it.sizeHint().width() for it in rots if it is not None and not it.isEmpty()), default=0) + \
        max(lay.horizontalSpacing(), 0)


def _assinatura(alvo) -> tuple:
    """As listas do painel e seus textos, sem a largura: muda quando abre/troca o conteúdo."""
    return tuple(cb.currentText() for cb in alvo.findChildren(QComboBox))   # visíveis ou não: mostrar uma linha
                                                                            # ao estreitar não é conteúdo novo


def pisos() -> None:
    """Cada doca ligada: largura mínima = LARGURA_MIN ou o mínimo do painel aberto (listas abreviáveis), o que for
    maior — nada passa da borda; abaixo disso, só escondendo a doca. E quando o painel muda de conteúdo (abriu,
    trocou a lista) e não cabe com os textos inteiros, a doca alarga até caber (no máximo 45 % da janela)."""
    if _MEDINDO:
        return
    _MEDINDO.append(1)
    try:
        for pilha, doca in list(_Filtro.docas):
            try:
                _piso(pilha, doca)
            except RuntimeError:                                         # janela fechada
                _Filtro.docas.remove((pilha, doca))
        for d in list(_Filtro.outras):
            try:
                if d.minimumWidth() != LARGURA_MIN:                      # o layout da doca refaz o mínimo pelo
                    d.setMinimumWidth(LARGURA_MIN)                       # conteúdo antes de ele estreitar
            except RuntimeError:
                _Filtro.outras.remove(d)
    finally:
        _MEDINDO.clear()


def _piso(pilha, doca) -> None:
    pag = pilha.currentWidget()
    if pag is None:
        return
    alvo = pagina_de(pag)
    barra = pag.verticalScrollBar().sizeHint().width() + 2 if hasattr(pag, "verticalScrollBar") else 0
    piso, cheio = (v + barra for v in _larguras_pagina(alvo))
    pilha.setMinimumWidth(max(LARGURA_MIN - 10, piso))
    if doca is None:
        return
    antes, novo = doca.minimumWidth(), max(LARGURA_MIN, piso + 10)
    doca.setMinimumWidth(novo)
    janela = doca.parentWidget()
    if novo < antes and doca.width() <= antes + 1 and hasattr(janela, "resizeDocks"):
        janela.resizeDocks([doca], [novo], Qt.Horizontal)               # estava encostada no mínimo: acompanha
    sig = (id(alvo), _assinatura(alvo))
    if getattr(doca, "_aj_sig", None) != sig and hasattr(janela, "resizeDocks"):
        doca._aj_sig = sig                                              # só quando o conteúdo muda: não briga
        larg = (_alargar(doca, cheio) or doca.width(),)                 # com quem arrasta a borda da doca
        from PySide6.QtCore import QTimer                               # e de novo com o layout já assentado
        QTimer.singleShot(0, doca, lambda: _depois(pilha, doca, sig, larg))


def _alargar(doca, cheio: int) -> int:
    """Alarga a doca até `cheio` (no máximo 45 % da janela); devolve a largura pedida (0 = não mexeu)."""
    janela = doca.parentWidget()
    quer = min(cheio + 10, int(janela.width() * 0.45))
    if doca.isVisible() and doca.width() < quer:
        janela.resizeDocks([doca], [quer], Qt.Horizontal)
        return quer
    return 0


def _depois(pilha, doca, sig, larg: tuple, vezes: int = 3) -> None:
    """Confere com o layout assentado: falta para alguma lista? alarga pelo que falta (até 3 vezes). Se a doca
    mudou de largura nesse meio-tempo (o usuário arrastou), não mexe."""
    from PySide6.QtCore import QTimer
    try:
        pag = pilha.currentWidget()
        if pag is None or getattr(doca, "_aj_sig", None) != sig or min(abs(doca.width() - x) for x in larg) > 2:
            return
        alvo = pagina_de(pag)
        falta = max((_texto_combo(cb) - cb.width() for cb in alvo.findChildren(QComboBox)
                     if cb.isVisibleTo(alvo) and not cb.isEditable()), default=0)
        nova = (_alargar(doca, doca.width() + 2 * falta),) if falta > 0 else (0,)
        if nova[0] and vezes > 1:
            QTimer.singleShot(0, doca, lambda: _depois(pilha, doca, sig, nova, vezes - 1))
    except RuntimeError:                                                 # janela fechada
        pass
