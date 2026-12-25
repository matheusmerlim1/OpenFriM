"""Memória de cálculo do andaime (parte de Janela): Relatório › Memória do andaime (SMath)… — pior caso de cada tubo
e abraçadeira no formato da memória de andaime da equipe (SMath) e, no fim, as análises do programa (nucleo.memoria_andaime)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

VISTAS_MEMORIA = ("Deformada", "Esforço P", "Razão (norma)")


class MemoriaAndaimeMixin:
    """Gera a memória do andaime com o que já foi rodado (roda a verificação e as abraçadeiras se faltar)."""

    def memoria_andaime(self, saida: str | None = None, vistas=VISTAS_MEMORIA) -> Path | None:
        from nucleo import abracadeiras as AB
        from nucleo import memoria_andaime as MA
        from nucleo import memoria_andaime_sm as MS
        if not self.proj:
            return None
        if not self.proj.combos:
            QMessageBox.information(self, "Memória do andaime", "Defina as cargas e uma combinação primeiro.")
            return None
        if saida is None:
            nome = Path(str(self.proj.arquivo)).stem if getattr(self.proj, "arquivo", None) else "andaime"
            ini = self.proj.pasta_trabalho / "relatorio" / f"{nome} - memória do andaime.sm"
            saida, _ = QFileDialog.getSaveFileName(self, "Memória de cálculo do andaime", str(ini),
                                                   "SMath Studio (*.sm)")
            if not saida:
                return None
        motor = self.cb_motor.currentData()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if not getattr(self, "aisc", None):
                self.aisc = self.proj.verificar_aisc("1a", True, motor)
            if not getattr(self, "abrac_res", None) and AB.abracadeiras(self.proj.sap):
                self.abrac_res = AB.verificar(self.proj, list(self.proj.combos), motor=motor)
            d = MA.dados(self.proj, self.aisc, getattr(self, "abrac_res", None))
            combos = self.combos_rodados()
            analises = self.imagens_pptx(Path(saida).parent / "imagens", combos[:1], list(vistas)) if vistas else []
            arq = MS.gerar(self.proj, saida, d, self.aisc, analises, self._dados_relatorio())
        finally:
            from nucleo import png_fundo as PF
            PF.soltar_bytes()                     # PNG guardados para o Word: o SMath não os toma (até 300 MB)
            QApplication.restoreOverrideCursor()
        self.log(f"Memória do andaime: {arq} — FU máximo {d['fu_max']:.2f} "
                 f"({'atende' if d['atende'] else 'NÃO ATENDE'}; {len(d['quadro'])} verificações do pior caso)")
        self.desenhar()
        return arq
