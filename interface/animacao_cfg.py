"""Animações da interface (pedido de 22/dez: "adicione animação, tudo tudo"): chave única para ligar/desligar
(⚙ Configurações › Animações, gravada em interface/animacoes, padrão ligada) e o "terminar já" dos testes.

animar(alvo, ms, ao_passo, ao_fim) cria uma QVariantAnimation de 0 a 1 com saída suave (OutCubic) e chama
ao_passo(t) a cada quadro; sem animação (desligada, OPENFRIM_SEM_ANIMACAO=1 ou instantaneo(True)) chama
ao_passo(1.0) e ao_fim() na hora. Nada de timer parado: a animação existe só enquanto roda."""
from __future__ import annotations

import os

from PySide6.QtCore import QEasingCurve, QTimer, QVariantAnimation

CHAVE = "interface/animacoes"
_estado = {"instantaneo": False}
_vivas: list = []
# alvos seguros pela animação: o passo (closure) costuma guardar o próprio widget; sem pai, a única referência ficava
# na conexão da animação, que sai junto com ela — o widget era apagado DENTRO da destruição do filho (a animação) e o
# Python caía (access violation, 24/dez: test_qa_concreto + test_renomear_cargas_ui, código 139). O alvo fica aqui e
# só é solto depois que a animação já foi destruída, num timer à parte.
_presos: list = []


def _cfg():
    from interface.config_janela import abrir
    return abrir("OPENFRIM_CONFIG" in os.environ)


def ligadas() -> bool:
    if _estado["instantaneo"] or os.environ.get("OPENFRIM_SEM_ANIMACAO") == "1":
        return False
    try:
        return str(_cfg().value(CHAVE, "1")) != "0"
    except Exception:  # noqa: BLE001 — sem configuração: liga
        return True


def definir(ligar: bool) -> None:
    _cfg().setValue(CHAVE, "1" if ligar else "0")


def instantaneo(sim: bool = True) -> None:
    """Testes: as animações terminam na hora (não dependem de tempo)."""
    _estado["instantaneo"] = bool(sim)
    if sim:
        terminar_todas()


def terminar_todas() -> None:
    for a in list(_vivas):
        try:
            a.setCurrentTime(a.duration())
            a.stop()
        except RuntimeError:                            # o alvo (pai) já foi destruído e levou a animação junto
            if a in _vivas:
                _vivas.remove(a)


def animar(alvo, ms: int, ao_passo, ao_fim=None):
    """Anima t de 0 a 1 em ms (saída suave). Devolve a animação (ou None, se foi instantânea)."""
    if not ligadas():
        ao_passo(1.0)
        if ao_fim:
            ao_fim()
        return None
    a = QVariantAnimation(alvo)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setDuration(int(ms))
    a.setEasingCurve(QEasingCurve.OutCubic)
    a.valueChanged.connect(lambda v: ao_passo(float(v)))

    def fim():
        if a in _vivas:
            _vivas.remove(a)
        if ao_fim:
            ao_fim()
    a.finished.connect(fim)
    preso = [alvo]
    _presos.append(preso)

    def destruida(*_):
        if a in _vivas:
            _vivas.remove(a)
        QTimer.singleShot(0, lambda: _presos.remove(preso) if preso in _presos else None)
    a.destroyed.connect(destruida)
    _vivas.append(a)
    a.start(QVariantAnimation.DeleteWhenStopped)
    return a


def acao_menu(j, menu) -> None:
    """Item "Animações" no menu ⚙ Configurações."""
    a = menu.addAction("Animações (desenhos, avisos, barras de razão)")
    a.setCheckable(True)
    a.setChecked(ligadas())
    a.toggled.connect(definir)
