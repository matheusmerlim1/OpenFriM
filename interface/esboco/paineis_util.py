"""Utilitários de layout dos painéis (PropertyManager) — rodada 52 de organização: tirados de
interface/esboco/paineis.py (368 linhas). Cabeçalho com ✓/✗, confirmar o número digitado, botão Recarregar, campo
numérico, grupo, combo, lista estreita e rolagem. Mesmo texto de antes; os nomes continuam importáveis de
interface.esboco.paineis."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QToolButton,
                               QWidget)
from interface.icones import icone


def _cabecalho(titulo: str, ok, cancelar) -> tuple[QHBoxLayout, QLabel]:
    h = QHBoxLayout()
    lb = QLabel(titulo)
    lb.setStyleSheet("font-size: 12pt; font-weight: 600;")
    h.addWidget(lb, 1)
    for nome, sinal, dica in (("ok", ok, "OK (Enter)"), ("cancelar", cancelar, "Cancelar (Esc)")):
        b = QToolButton()
        b.setIcon(icone(nome, 24))
        b.setToolTip(dica)
        b.clicked.connect(lambda *_, s=sinal, b=b: (confirmar_campos(b.parentWidget()), s.emit()))
        h.addWidget(b)
    return h, lb


def confirmar_campos(painel):
    """Confirma o número ainda sendo digitado nos campos do painel (25/dez): o ✓/Recarregar é QToolButton e o clique
    não tira o foco do campo — com setKeyboardTracking(False) o valor digitado ("5" na distribuída) só entrava no
    editingFinished, DEPOIS de o painel aplicar e fechar, e a carga saía com o valor anterior (1,0 kN/m)."""
    from PySide6.QtWidgets import QAbstractSpinBox
    if painel is None:
        return
    for w in painel.findChildren(QAbstractSpinBox):
        if w.isVisibleTo(painel) and w.isEnabled() and not w.isReadOnly():
            w.interpretText()


DICA_RECARREGAR = "Recarregar — aplica as alterações no modelo sem fechar (Ctrl+B)"
# aceso (houve alteração): fundo âmbar translúcido — legível no tema claro e no escuro; apagado: ícone cinza do Qt
ESTILO_RECARREGAR = ("QToolButton#recarregar { background: rgba(255, 179, 0, 0.30); "
                     "border: 1px solid rgba(255, 143, 0, 0.85); border-radius: 4px; padding: 2px; }")


def botao_recarregar(h: QHBoxLayout, sinal) -> QToolButton:
    """Botão Recarregar (como o Reconstruir do SOLIDWORKS) logo à esquerda do ✓ do cabeçalho de _cabecalho: apagado
    até haver alteração no painel; o clique emite sinal."""
    b = QToolButton()
    b.setObjectName("recarregar")
    b.setIcon(icone("recarregar", 24))
    b.setToolTip(DICA_RECARREGAR)
    acender_recarregar(b, False)
    b.clicked.connect(lambda *_: (confirmar_campos(b.parentWidget()), sinal.emit()))
    b.setText("Recarregar")                                 # só ícone na tela; título do balão animado
    b.setProperty("demo", "recarregar")                     # balão: campo muda, acende, aplica (interface.dica_cenas)
    from interface.dica_animada import instalar
    instalar(b)
    h.insertWidget(h.count() - 2, b)                        # antes do ✓ e do ✗
    return b


def acender_recarregar(b: QToolButton, aceso: bool):
    """Aceso: habilitado e realçado; apagado: o botão comum desabilitado do tema (o estilo próprio só quando aceso —
    no tema escuro o desabilitado com folha de estilo ficava com fundo branco)."""
    b.setEnabled(aceso)
    b.setStyleSheet(ESTILO_RECARREGAR if aceso else "")


def _spin(minimo=-1e7, maximo=1e7, sufixo=" mm", dec=1, valor=0.0):
    """Campo numérico enxuto; em mm aceita vírgula ou ponto decimal e unidade ("2,5m", "1250.5") — SpinComprimento
    (19/dez: no andaime só entravam mm inteiros pelo teclado com o ponto)."""
    if sufixo.strip() == "mm":
        from interface.spin_unidades import SpinComprimento
        s = SpinComprimento()
    else:
        s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(dec)
    s.setSuffix(sufixo)
    s.setValue(valor)
    s.setKeyboardTracking(False)
    s.setButtonSymbols(QDoubleSpinBox.NoButtons)            # campo enxuto (como o PropertyManager do SOLIDWORKS)
    s.setMinimumWidth(50)
    from PySide6.QtWidgets import QSizePolicy
    s.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)  # a largura vem do painel, não do maior valor possível
    return s


def _grupo(titulo, layout_cls=QGridLayout):
    g = QGroupBox(titulo)
    lay = layout_cls(g)
    lay.setContentsMargins(6, 4, 6, 4)
    lay.setSpacing(4)
    return g, lay


def combo(itens: dict, atual) -> QComboBox:
    """QComboBox com (texto, dado) de itens {dado: texto}, no dado atual (o 1º se não houver) — do Relatório e do
    Chumbador (eram duas cópias iguais)."""
    cb = QComboBox()
    for k, t in itens.items():
        cb.addItem(t, k)
    cb.setCurrentIndex(max(0, cb.findData(atual)))
    return cb


def estreitar(cb) -> None:
    """Lista que não alarga o painel pelo maior item (texto longo cortava à direita, 15/dez): largura mínima pequena,
    a lista aberta mais larga e o texto inteiro na dica."""
    cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    cb.setMinimumContentsLength(8)
    cb.view().setMinimumWidth(320)
    cb.currentTextChanged.connect(cb.setToolTip)


def rolagem(w: QWidget) -> QWidget:
    """Painel com rolagem: nunca empurra a altura mínima da janela nem invade o painel de baixo; as listas do painel
    não alargam ele além da largura visível (estreitar)."""
    from PySide6.QtWidgets import QFrame, QScrollArea
    for cb in w.findChildren(QComboBox):
        if cb.sizeAdjustPolicy() == QComboBox.AdjustToContentsOnFirstShow:
            estreitar(cb)
    sa = QScrollArea()
    sa.setWidget(w)
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    return sa
