"""Painel de edição do modelo na coluna da ESQUERDA (22/dez: a coluna da direita — painel Modelo — ficou só de
consulta). O editor (interface/editor_abas/edicao.py) monta o painel da aba (Nós, Barras, Seções, Materiais, Cargas,
Áreas, Combinações, Norma) e pede à janela para mostrá-lo na pilha da esquerda, no lugar da árvore, como os outros
PropertyManagers (fecha o que estiver aberto: esboço, membro, painel de cargas, PropertyManager antigo)."""
from __future__ import annotations


class EdicaoModeloMixin:
    """Mostrar / fechar o painel de edição do modelo à esquerda. (parte de Janela)."""

    def _areas_edicao(self) -> dict:
        return self.__dict__.setdefault("_areas_ed", {})

    def edicao_modelo_aberta(self) -> str | None:
        """Aba cujo painel de edição está na tela (None = nenhum)."""
        atual = self.pilha.currentWidget()
        return next((aba for aba, a in self._areas_edicao().items() if a is atual), None)

    def abrir_edicao_modelo(self, ed, aba: str):
        from interface.esboco.paineis import rolagem
        if self.edicao_modelo_aberta() != aba:
            if self.pm_ativo:
                self.fechar_pm(redesenhar=False)
            if self.esb.ativo:
                self.esb.sair(True)
            if self.esb.ferr_solda:
                self.esb.fechar_solda()
            if self.esb.membro:
                self.esb.fechar_membro(redesenhar=False)
            self.cc_fechar(redesenhar=False)
        areas = self._areas_edicao()
        if aba not in areas:
            areas[aba] = rolagem(ed.paineis[aba])
        if self.pilha.indexOf(areas[aba]) < 0:
            self.pilha.addWidget(areas[aba])
        self.pilha.setCurrentWidget(areas[aba])
        self._docks["Estudo"].show()
        self._docks["Estudo"].raise_()
        return areas[aba]

    def editar_padroes(self):
        """Faixa › Padrões de carga: painel Cargas à esquerda, já no padrão escolhido em Combinação / padrão."""
        if not self.proj:
            self.novo()
        p = self.cb_combo.currentText()
        return self.editor.editar("Cargas", ("padrao", p) if p in self.proj.sap.padroes else None)

    def fechar_edicao_modelo(self):
        if self.edicao_modelo_aberta() is not None:
            self.pilha.setCurrentIndex(0)
