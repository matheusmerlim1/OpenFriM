"""Teclado na vista (Esc, Enter, Del): fecha ou aplica o painel aberto (abraçadeiras, solda, canto, chapa, plano,
membro, esboço, içamento, carga por clique, PropertyManager), exclui o perfil ou plano marcado e termina a sequência
de barras. Saiu de mouse.py (organização r16, 398 linhas); base do MouseMixin."""
from __future__ import annotations
from PySide6.QtCore import Qt


class TecladoMixin:
    """Esc, Enter e Del na janela. (parte de Janela, pelo MouseMixin)."""

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape and self._abrac_visivel():              # Verificar abraçadeiras
            if getattr(self, "_abrac_pend", None) is not None:
                self._abrac_pend = None                    # 1º Esc desfaz a escolha do 1º tubo
                return self.desenhar()
            return self.verificar_abracadeiras(False)
        if self.esb.ferr_solda and ev.key() == Qt.Key_Delete:      # andaime/treliça aberto: tira os tubos marcados
            self.esb.apagar_tubos_marcados()
            return
        if self.esb.ferr_solda and ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            esc = ev.key() == Qt.Key_Escape or self.esb.ferr_solda == "aparar"
            self.esb.cancelar_pm("solda") if esc else self.esb.aplicar_solda()
            return
        if (self.esb.canto_pm or self.esb.escolhendo_canto) and ev.key() in (Qt.Key_Escape, Qt.Key_Return,
                                                                               Qt.Key_Enter):
            self.esb.fechar_canto() if ev.key() == Qt.Key_Escape or not self.esb.canto_pm else self.esb.aplicar_canto()
            return
        if self.esb.chapa_pm and ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.esb.cancelar_pm("chapa") if ev.key() == Qt.Key_Escape else self.esb.aplicar_chapa()
            return
        if self.esb.criando_plano and ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.esb.cancelar_pm("plano") if ev.key() == Qt.Key_Escape else self.esb.aplicar_plano_pm()
            return
        dest = getattr(self, "destaque", None)
        if ev.key() == Qt.Key_Delete and not self.esb.ativo and isinstance(dest, tuple) and dest[:1] == ("plano",):
            self.esb.excluir_plano(dest[1])                   # Del com o plano marcado na árvore
            return
        if not self.esb.ativo and not self.esb.membro and isinstance(dest, tuple) and dest[:1] == ("barra",) and \
                ev.key() in (Qt.Key_Delete, Qt.Key_Escape):        # um perfil só, clicado na vista
            if ev.key() == Qt.Key_Delete:
                return self.excluir_barras_vista([dest[1]])
            self.destaque = self.barra_sel = None
            self.arvore.marcar_barra(None)
            return self.desenhar()
        if not self.esb.ativo and not self.esb.membro and isinstance(dest, tuple) and \
                dest[:1] in (("membro",), ("membros",)):
            if ev.key() == Qt.Key_Delete:                       # Del: exclui o perfil marcado (árvore ou vista)
                return self._arvore_excluir(dest)
            if ev.key() == Qt.Key_Escape:                       # Esc: tira a marcação
                self.destaque = self.barra_sel = None
                self.arvore.marcar_barra(None)
                return self.desenhar()
        if self.esb.escolhendo and ev.key() == Qt.Key_Escape:
            self.esb.cancelar_escolha()
            return
        if self.esb.membro:
            if ev.key() == Qt.Key_Escape:
                self.esb.cancelar_pm("membro")
                return
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.esb.aplicar_membro()
                return
        if self.esb.ativo:
            if ev.key() == Qt.Key_Escape:
                if self.esb.arrasto is not None:
                    self.esb.arrasto = None
                elif self.esb.sair_convertendo():           # Converter: sai do modo de escolha / limpa a seleção
                    pass
                elif self.esb.ferramenta == "cota":        # Cota inteligente fica ativa até o Esc (SOLIDWORKS)
                    self.esb.usar("selecionar")
                elif self.esb.ini is not None or self.esb.pts or self.esb._cota_pend:
                    self.esb.fim_cadeia()
                elif self.esb.sel or self.esb.sel_ext:
                    self.esb.limpar_selecao()          # Esc tira a seleção (como no SOLIDWORKS)
                elif self.esb.ferramenta != "selecionar":
                    self.esb.usar("selecionar")
                return
            if ev.key() == Qt.Key_Delete:
                self.esb.apagar_selecionadas()
                return
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.esb.inserir_digitado()
                return
        if ev.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter) and self.ic_ativo():   # Içamento (18/dez)
            return self.ic_fechar() if ev.key() == Qt.Key_Escape else self.ic_confirmar(
                gerar=not ev.modifiers() & Qt.ControlModifier)
        if ev.key() == Qt.Key_Escape and self.cc_ativo():
            self.cc_fechar()
            return
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self.cc_ativo():
            self.cc_aplicar(continuar=bool(ev.modifiers() & Qt.ControlModifier))   # Ctrl+Enter = Recarregar
            return
        if ev.key() == Qt.Key_Escape and self.pm_ativo:
            self.fechar_pm()
            return
        if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and self.pm_ativo:
            ctrl = bool(ev.modifiers() & Qt.ControlModifier) and not self.pm.bt_aplicar.isHidden()
            self._pm_ok(continuar=ctrl)                         # Ctrl+Enter = ⟳ aplicar e continuar
            return
        if ev.key() == Qt.Key_Escape and self.desenhando:
            self._fim_sequencia()
            return
        super().keyPressEvent(ev)
