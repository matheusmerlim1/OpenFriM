"""Seta do botão Abrir com os últimos 10 modelos abertos/salvos (pedido de 16/dez): clique num deles abre de novo;
arquivo que sumiu aparece apagado. (parte de Janela)"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QMenu, QToolButton

from nucleo import recentes as RC

CHAVE = "arquivos/recentes"


class RecentesMixin:
    """Modelos recentes. (parte de Janela)"""

    def recentes(self) -> list[str]:
        return RC.de_texto(self.cfg.value(CHAVE, ""))

    def lembrar_arquivo(self, caminho):
        """Põe o arquivo no topo dos recentes (e lembra a pasta). Devolve o próprio caminho."""
        if caminho:
            self.cfg.setValue(CHAVE, RC.para_texto(RC.incluir(self.recentes(), caminho)))
            self.cfg.setValue("pasta", str(Path(caminho).parent))
        return caminho

    def limpar_recentes(self):
        self.cfg.setValue(CHAVE, "")

    def _ligar_recentes(self, acao, barra):
        """Menu da seta do Abrir, montado na hora de abrir (sempre com a lista atual)."""
        mn = QMenu(self)
        mn.aboutToShow.connect(lambda: self._montar_recentes(mn))
        acao.setMenu(mn)
        bt = barra.widgetForAction(acao)
        if isinstance(bt, QToolButton):
            bt.setPopupMode(QToolButton.MenuButtonPopup)       # clique = Abrir…; seta = recentes
        self.menu_recentes = mn
        return mn

    def _montar_recentes(self, mn: QMenu):
        mn.clear()
        mn.addAction("Abrir…", self._pedir_arquivo)
        mn.addSeparator()
        lista = self.recentes()
        if not lista:
            mn.addAction("(nenhum modelo recente)").setEnabled(False)
            return
        for k, p in enumerate(lista, 1):
            q = Path(p)
            existe = q.exists()
            a = mn.addAction(f"&{k % 10}  {q.name}  —  {q.parent}" + ("" if existe else "  (não encontrado)"),
                             lambda p=p: self.abrir_recente(p))
            a.setToolTip(p)
            a.setEnabled(existe)
        mn.addSeparator()
        mn.addAction("Limpar a lista", self.limpar_recentes)

    def abrir_recente(self, caminho: str):
        if not Path(caminho).exists():
            self.log(f"Recentes: {caminho} não existe mais.")
            return None
        if hasattr(self, "_descartar_ok") and not self._descartar_ok():
            return None
        return self.abrir(caminho)
