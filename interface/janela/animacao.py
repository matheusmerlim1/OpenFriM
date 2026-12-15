"""Animar a deformada (como o Animar do SOLIDWORKS Simulation): a estrutura vai da forma original até a deformada
(na escala da vista) e volta, sem parar, até clicar de novo no botão. A seta do botão (16/dez) escolhe a velocidade e
quanto a deformada cresce na animação (× a escala da vista); fica gravado."""
from __future__ import annotations
import math

from PySide6.QtCore import QTimer
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QMenu, QToolButton

VISTAS_SEM_DEFORMADA = ("Modelo (seções)", "Razão (norma)")
VELOCIDADES = {"Lenta": 140, "Normal": 70, "Rápida": 35, "Muito rápida": 18}      # ms entre quadros
AMPLITUDES = (0.5, 1.0, 2.0, 5.0, 10.0)                                            # × a escala da deformada


class AnimacaoMixin:
    """Botão Animar da aba Resultados. (parte de Janela)."""

    QUADROS = 16                       # quadros de ida (a volta usa os mesmos)
    INTERVALO_MS = VELOCIDADES["Normal"]

    def botao_animar(self, p, c):
        self.ac_animar = c("animar", "Animar", lambda: None,
                           "Animar a deformada, como no SOLIDWORKS Simulation: vai e volta da forma original até a "
                           "deformada (na escala escolhida); clique de novo para parar")
        self.ac_animar.setCheckable(True)
        self.ac_animar.toggled.connect(self.animar)
        bt = p.grande(self.ac_animar)
        bt.setMenu(self._menu_animar(bt))
        bt.setPopupMode(QToolButton.MenuButtonPopup)              # clique = anima; seta = velocidade e deformação

    def _menu_animar(self, pai) -> QMenu:
        mn = QMenu(pai)
        self.ac_vel, self.ac_amp = {}, {}
        mn.addSection("Velocidade")
        gv = QActionGroup(mn)
        for nome in VELOCIDADES:
            a = mn.addAction(nome, lambda n=nome: self.velocidade_animacao(n))
            a.setCheckable(True)
            gv.addAction(a)
            self.ac_vel[nome] = a
        mn.addSection("Deformação na animação")
        ga = QActionGroup(mn)
        for x in AMPLITUDES:
            a = mn.addAction(f"× {x:g}".replace(".", ",") + (" (escala da vista)" if x == 1 else ""),
                             lambda x=x: self.amplitude_animacao(x))
            a.setCheckable(True)
            ga.addAction(a)
            self.ac_amp[x] = a
        self.ac_vel[self.velocidade_animacao()].setChecked(True)
        self.ac_amp[self.amplitude_animacao()].setChecked(True)
        return mn

    def velocidade_animacao(self, nome: str | None = None) -> str:
        """Lê (sem nome) ou grava a velocidade; com a animação rodando, já vale."""
        if nome is not None and nome in VELOCIDADES:
            self.cfg.setValue("animacao/velocidade", nome)
            t = getattr(self, "_anim_timer", None)
            if t is not None and t.isActive():
                t.setInterval(VELOCIDADES[nome])
        v = str(self.cfg.value("animacao/velocidade", "Normal"))
        return v if v in VELOCIDADES else "Normal"

    def amplitude_animacao(self, x: float | None = None) -> float:
        """Lê (sem x) ou grava o quanto a deformada cresce na animação (× a escala da vista)."""
        if x is not None and x in AMPLITUDES:
            self.cfg.setValue("animacao/amplitude", str(x))
        try:
            v = float(self.cfg.value("animacao/amplitude", "1.0"))
        except (TypeError, ValueError):
            v = 1.0
        return v if v in AMPLITUDES else 1.0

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
            self._anim_timer.start(VELOCIDADES[self.velocidade_animacao()])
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
        return fator if f is None else fator * f * self.amplitude_animacao()
