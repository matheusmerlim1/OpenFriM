"""Animações leves da sapata (pedido de 22/dez, "adicione animação, tudo"): transição do desenho quando um valor
muda (200 ms, ease-out), diagrama de tensões crescendo, pulso da cota do campo em foco, barras de razão enchendo e
avisos deslizando. Uma QVariantAnimation por efeito, criada só quando algo muda — nada roda parado.

Liga/desliga global: a configuração "animacoes" (QSettings do programa; padrão ligada) e a variável ANIMAR deste
módulo (testes: ANIMAR = False, ou terminar() no objeto, acabam tudo na hora — nenhum teste depende do tempo)."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QObject, QVariantAnimation

ANIMAR = True
DURACAO = 200                    # ms das transições do desenho
DURACAO_PRESSAO = 250
DURACAO_PULSO = 900


def ligado() -> bool:
    """Animações ligadas: ANIMAR e a configuração "animacoes" do programa (padrão: ligada)."""
    if not ANIMAR:
        return False
    try:
        from PySide6.QtCore import QSettings
        from interface.config_janela import APP, ORG
        v = QSettings(ORG, APP).value("animacoes", True)
    except Exception:  # noqa: BLE001 — sem configuração: ligada
        return True
    return str(v).strip().lower() not in ("false", "0", "no", "nao", "não")


class Animacao(QObject):
    """De 0 a 1 em `duracao` ms chamando passo(t); fim() no final. Desligada: passo(1) e fim() na hora."""

    def __init__(self, pai, duracao: int, passo, fim=None, curva=QEasingCurve.OutCubic, ida_volta: int = 0):
        super().__init__(pai)
        self.passo, self.fim, self.anim = passo, fim, None
        self.duracao, self.curva, self.ida_volta = duracao, curva, ida_volta

    def iniciar(self) -> None:
        self.parar()
        if not ligado():
            self.terminar()
            return
        a = self.anim = QVariantAnimation(self)
        a.setDuration(self.duracao)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(self.curva)
        if self.ida_volta:                                  # pulso: 0 → 1 → 0, n vezes
            a.setKeyValueAt(0.5, 1.0)
            a.setEndValue(0.0)
            a.setLoopCount(self.ida_volta)
        a.valueChanged.connect(lambda v: self.passo(float(v)))
        a.finished.connect(self._acabou)
        a.start()

    def _acabou(self) -> None:
        self.anim = None
        if self.fim is not None:
            self.fim()

    def ativa(self) -> bool:
        return self.anim is not None

    def parar(self) -> None:
        if self.anim is not None:
            a, self.anim = self.anim, None
            a.stop()
            a.deleteLater()

    def terminar(self) -> None:
        """Vai direto ao estado final (testes e animação desligada)."""
        self.parar()
        self.passo(0.0 if self.ida_volta else 1.0)
        if self.fim is not None:
            self.fim()
