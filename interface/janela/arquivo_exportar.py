"""Arquivo › exportar (rodada 52 de organização: tirado de interface/janela/arquivo.py, 368 linhas): .sdb/.$2k para o
SAP2000 e peça soldada do SOLIDWORKS (.sldprt). Mesmo texto de antes; ArquivoMixin herda ExportarMixin, então os
métodos continuam em Janela e em ArquivoMixin."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox
from nucleo import registro_erros as R


class ExportarMixin:
    """Exportar para o SAP2000 e para o SOLIDWORKS (parte de Janela, por ArquivoMixin)."""

    def exportar_sap(self, arq: str | None = None) -> Path | None:
        """Arquivo para o SAP2000 com perfis, padrões, casos, cargas e combinações: .sdb (gerado pelo SAP2000
        instalado, numa instância própria e oculta) ou .$2k (texto; File › Open no SAP2000)."""
        from PySide6.QtWidgets import QApplication
        from nucleo.modelador import exportar_sap
        from nucleo.sap_api import disponivel
        if not self.proj:
            return None
        if arq is None:
            sug = str(self.proj.arquivo.with_suffix(".sdb" if disponivel() else ".s2k"))
            filtros = ("SAP2000 binário (*.sdb);;SAP2000 texto (*.s2k *.$2k)" if disponivel()
                       else "SAP2000 texto (*.s2k *.$2k)")
            arq, _ = QFileDialog.getSaveFileName(self, "Exportar para o SAP2000", sug, filtros)
            if not arq:
                return None
        sdb = str(arq).lower().endswith(".sdb")
        if sdb:
            self.log("Gerando o .sdb numa instância própria e oculta do SAP2000…")
            QApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        try:
            import copy
            p = exportar_sap(self.proj.sap, arq) if sdb else exportar_sap(copy.deepcopy(self.proj.sap), arq)
        except Exception as e:  # noqa: BLE001
            R.anotar("exportar para o SAP2000", str(arq))
            QMessageBox.critical(self, "Erro ao exportar", str(e))
            return None
        finally:
            if sdb:
                QApplication.restoreOverrideCursor()
        m = self.proj.sap
        self.log(f"Exportado para o SAP2000: {p} — {len(m.juntas)} nós, {len(m.barras)} barras, {len(m.secoes)} "
                 f"seções (AISC pela biblioteca AISC16M; demais com modificadores que reproduzem o catálogo), "
                 f"{len(m.padroes)} padrões, {len(m.combos)} combinações; sem as tabelas próprias do OpenFriM "
                 "(o SAP2000 abre sem avisos).")
        from nucleo.cintas import aviso_sap
        if aviso_sap(m):                                  # link-cinta → Hook do SAP2000
            self.log("  atenção: " + aviso_sap(m))
        from nucleo.abracadeira_giro import aviso_sap as aviso_abr
        if aviso_abr(m):                                  # abraçadeira que gira: partida e liberada no .$2k
            self.log("  " + aviso_abr(m))
        return p

    def exportar_sw(self, arq: str | None = None) -> None:
        """Peça soldada nativa do SOLIDWORKS (.sldprt): um esboço 3D e um membro estrutural por perfil, com o material
        e o datacard (nucleo.sw_gravar), feita no SOLIDWORKS próprio do OpenFriM, em segundo plano."""
        import copy
        import os
        from nucleo import sw_com, sw_gravar
        if not self.proj:
            return None
        if not sw_com.disponivel():
            QMessageBox.warning(self, "SOLIDWORKS", "O SOLIDWORKS não está instalado nesta máquina.")
            return None
        if arq is None:
            arq, _ = QFileDialog.getSaveFileName(self, "Salvar peça soldada do SOLIDWORKS",
                                                 str(self.proj.arquivo.with_suffix(".SLDPRT")),
                                                 "Peça soldada do SOLIDWORKS (*.sldprt)")
            if not arq:
                return None
        pid = int(os.environ["OPENFRIM_SW_PID"]) if os.environ.get("OPENFRIM_SW_PID") else None
        self.log(f"Gerando {Path(arq).name} no SOLIDWORKS próprio do OpenFriM (área de trabalho virtual separada; o "
                 "seu SOLIDWORKS não é tocado)…")
        self._em_segundo_plano(sw_gravar.gravar_sldprt, self._sw_gravado, copy.deepcopy(self.proj.sap), arq,
                               pid=pid)
        return None

    def _sw_gravado(self, r: dict):
        self.log(f"Peça soldada do SOLIDWORKS salva: {r['arquivo']} — {r['barras']} barra(s) em {r['membros']} "
                 f"membro(s) estrutural(is) ({', '.join(r['perfis'])}); material {r['material'] or '—'}; perfis de "
                 f"soldagem na pasta \"{Path(r['arquivo']).stem} - perfis SOLIDWORKS\".")
        return r
