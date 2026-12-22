"""Linha de fundo da Análise otimizada (22/dez): roda as variantes (nucleo/otimizacao/rodar.rodar_todas) fora da
linha da tela — a janela não trava — e avisa o progresso (k de n e o tempo que falta), cada variante pronta e o fim.
Cancelar = parar = True: para depois da variante que está rodando (ou entre as normas dela)."""
from __future__ import annotations

import traceback

from PySide6.QtCore import QObject, Signal


class Rodador(QObject):
    progresso = Signal(int, int, object)          # k, n, segundos que faltam (None no começo)
    variante = Signal(int, object)                # k, resumo
    terminou = Signal(object)                     # [resumos]
    falhou = Signal(str)

    def __init__(self, proj, variaveis, valores, normas, fator, motor, fonte, limite):
        super().__init__()
        self.args = (proj, variaveis, valores, normas, fator, motor, fonte, limite)
        self.parar = False

    def executar(self):
        from nucleo.otimizacao.rodar import rodar_todas
        proj, variaveis, valores, normas, fator, motor, fonte, limite = self.args
        try:
            res = rodar_todas(proj, variaveis, valores, normas, fator, motor, fonte, limite,
                              progresso=lambda k, n, eta: self.progresso.emit(k, n, eta),
                              cancelar=lambda: self.parar, cada=lambda k, r: self.variante.emit(k, r))
        except Exception:  # noqa: BLE001 — qualquer erro vai para a janela
            self.falhou.emit(traceback.format_exc())
            return
        self.terminou.emit(res)
