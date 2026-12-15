"""Animar a deformada (como o Animar do SOLIDWORKS Simulation): a estrutura vai da forma original até a deformada
(na escala da vista) e volta, sem parar, até clicar de novo no botão."""
from __future__ import annotations
import math

from PySide6.QtCore import QTimer

VISTAS_SEM_DEFORMADA = ("Modelo (seções)", "Razão (norma)")


class AnimacaoMixin:
    """Botão Animar da aba Resultados. (parte de Janela)."""

    QUADROS = 16                       # quadros de ida (a volta usa os mesmos)
    INTERVALO_MS = 70

    def botao_animar(self, p, c):
        self.ac_animar = c("animar", "Animar", lambda: None,
                           "Animar a deformada, como no SOLIDWORKS Simulation: vai e volta da forma original até a "
                           "deformada (na escala escolhida); clique de novo para parar")
        self.ac_animar.setCheckable(True)
        self.ac_animar.toggled.connect(self.animar)
        p.grande(self.ac_animar)

    def animar(self, ligar: bool = True):
        """Liga/desliga a animação. Sem análise com deslocamentos, avisa e não liga."""
        if not hasattr(self, "_anim_timer"):
            self._anim_timer = QTimer(self)
            self._anim_timer.timeout.connect(self.passo_animacao)
        if ligar:
            rod = self.rodada() if self.proj else None
            if rod is None or rod.final.desloc is None:
                self.log("Animar: rode a análise (F5) para ter a deformada.")
                self._parar_botao()
                return False
            if self.cb_vista.currentText() in VISTAS_SEM_DEFORMADA:
                self.mostrar_resultado("Deformada")
            self._anim_k = 0
            self._anim_frac = 0.0
            self._anim_timer.start(self.INTERVALO_MS)
            self._parar_botao(True)
            return True
        self._anim_timer.stop()
        self._anim_frac = None
        self._parar_botao(False)
        self.desenhar()
        return False

    def _parar_botao(self, estado: bool = False):
        a = getattr(self, "ac_animar", None)
        if a is not None and a.isChecked() != estado:
            a.blockSignals(True)
            a.setChecked(estado)
            a.blockSignals(False)

    def passo_animacao(self):
        """Próximo quadro: fração da deformada 0 → 1 → 0 (cosseno: desacelera nas pontas, como no SW)."""
        rod = self.rodada() if self.proj else None
        if rod is None or rod.final.desloc is None:                # modelo mudou / análise apagada: para
            return self.animar(False)
        self._anim_k = (getattr(self, "_anim_k", 0) + 1) % (2 * self.QUADROS)
        self._anim_frac = (1 - math.cos(math.pi * self._anim_k / self.QUADROS)) / 2
        self.desenhar()

    def fator_animado(self, fator: float) -> float:
        """Escala da deformada no quadro atual (sem animação: a própria)."""
        f = getattr(self, "_anim_frac", None)
        return fator if f is None else fator * f
