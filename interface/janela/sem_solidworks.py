"""Abrir .SLDPRT/.SLDASM sem o SOLIDWORKS instalado: nucleo.sldprt lê o próprio arquivo (geometria Parasolid,
lista de corte) e o resultado segue pelo mesmo caminho da leitura pelo SOLIDWORKS (_sw_lido)."""
from pathlib import Path

from PySide6.QtWidgets import QMessageBox


class SemSolidworksMixin:
    """Leitura direta do arquivo do SOLIDWORKS, em segundo plano."""

    def ler_sem_solidworks(self, arq: str):
        from nucleo.sldprt import sem_sw
        self.cfg.setValue("pasta", str(Path(arq).parent))
        self.log(f"SOLIDWORKS não disponível: lendo {Path(arq).name} direto do arquivo (só leitura)…")
        self._em_segundo_plano(sem_sw.ler, self._lido_sem_solidworks, arq)
        return None

    def _lido_sem_solidworks(self, dados: dict):
        for a in dados.get("avisos", []):
            self.log("Aviso (leitura sem SOLIDWORKS): " + a)
        if not dados.get("membros"):
            QMessageBox.warning(self, "SOLIDWORKS", "Nenhum membro estrutural lido do arquivo sem o SOLIDWORKS. "
                                "Alternativa: no SOLIDWORKS, Salvar como › IGES com os esboços e use Importar "
                                "linhas IGES.")
            return None
        return self._sw_lido(dados)
