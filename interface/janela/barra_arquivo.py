"""Barra de arquivo no estilo do SOLIDWORKS: Início, Novo ▾, Abrir, Salvar ▾, Imprimir ▾, Desfazer, Refazer,
Selecionar e Analisar (semáforo). Só ícones, com dica; ▾ = seta com as variações (Salvar como, Exportar…)."""
from __future__ import annotations

from PySide6.QtWidgets import QMenu, QToolBar, QToolButton

from interface.icones_arquivo import icone_arquivo
from interface.janela.versao_modelo import avancar


class BarraArquivoMixin:
    """Barra de arquivo e desfazer/refazer (parte de Janela)."""

    def _barra_arquivo(self) -> QToolBar:
        ta = QToolBar("Arquivo")
        ta.setObjectName("arquivo")
        self.addToolBar(ta)
        self.acoes_arquivo = {}

        def botao(chave, dica, func, menu=None, atalho=None):
            a = self._acao(ta, dica, func, atalho)
            a.setIcon(icone_arquivo(chave))
            a.setToolTip(dica + (f" ({atalho})" if atalho else ""))
            self.acoes_arquivo[chave] = a
            if menu:
                m = QMenu(self)
                for rot, f in menu:
                    m.addAction(rot, f)
                a.setMenu(m)
                bt = ta.widgetForAction(a)
                if isinstance(bt, QToolButton):
                    bt.setPopupMode(QToolButton.MenuButtonPopup)   # clique = ação; seta = variações
            return a
        botao("inicio", "Início: voltar ao modelo e à vista 3D", self.inicio)
        botao("novo", "Novo modelo (assistente)", self.novo_assistente,
              [("Novo (assistente)…", self.novo_assistente), ("Novo em branco", lambda: self.novo())])
        self._ligar_recentes(botao("abrir", "Abrir (.$2k, .s2k, .sdb, .sldprt, .igs); a seta mostra os últimos 10 "
                                   "modelos", self._pedir_arquivo), ta)
        botao("salvar", "Salvar", lambda: self.salvar(),
              [("Salvar", lambda: self.salvar()), ("Salvar como…", lambda: self.salvar(como=True)),
               ("Exportar para o SAP2000…", lambda: self.exportar_sap()),
               ("Exportar para o SOLIDWORKS (.sldprt)…", lambda: self.exportar_sw())])
        botao("imprimir", "Print da janela", lambda: self.print_janela(),
              [("Print da janela", lambda: self.print_janela()), ("Relatório…", lambda: self.relatorio())])
        ta.addSeparator()
        botao("desfazer", "Desfazer", self.desfazer)
        botao("refazer", "Refazer", self.refazer)
        ta.addSeparator()
        botao("selecionar", "Selecionar (sai da ferramenta atual)", self.modo_selecionar)
        botao("rodar", "Analisar (F5)", lambda: self.rodar())
        self._atualizar_desfazer()
        return ta

    # ---- desfazer / refazer (a pilha é a do esboço: guarda o modelo inteiro antes de cada operação)
    def desfazer(self):
        avancar(self)                                     # tempo-57: guardados por versão do modelo
        r = self.esb.desfazer()
        self._atualizar_desfazer()
        return r

    def refazer(self):
        avancar(self)
        r = self.esb.refazer_()
        self._atualizar_desfazer()
        return r

    def marco(self):
        """Guarda o modelo antes de uma alteração feita fora do esboço (cargas, vento, árvore…)."""
        avancar(self)
        if getattr(self, "esb", None) is not None and self.proj:
            self.esb.marco()
            self._atualizar_desfazer()

    def marco_com(self, estado: dict):
        """Marco com o estado copiado ANTES de um diálogo que grava no OK (copia_rapida de vars(modelo)): Cancelar
        não deixa passo vazio no desfazer nem apaga o refazer (r49: combinação nova/editada)."""
        avancar(self)
        esb = getattr(self, "esb", None)
        if esb is None or not self.proj:
            return
        esb.historico.append(estado)
        del esb.historico[:-40]
        esb.refazer.clear()
        self._atualizar_desfazer()

    def _atualizar_desfazer(self):
        ac = getattr(self, "acoes_arquivo", {})
        esb = getattr(self, "esb", None)
        if "desfazer" in ac:
            ac["desfazer"].setEnabled(bool(esb and esb.historico))
            ac["refazer"].setEnabled(bool(esb and esb.refazer))

    # ----
    def inicio(self):
        if self.mostrando_resultado():
            self.voltar_ao_modelo()
        self.camera("iso")

    def modo_selecionar(self):
        """Como a seta do SOLIDWORKS: no esboço vira a ferramenta Selecionar; fora dele, sai do modo de desenho."""
        if self.esb.ativo:
            self.esb.usar("selecionar")
        elif self.desenhando:
            self.alternar_desenho(False)
