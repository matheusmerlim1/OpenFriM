"""Árvore flutuante (flyout FeatureManager do SOLIDWORKS): com um PropertyManager aberto (esboço, membro, chapa,
canto, soldagem, plano, cargas…) a árvore do modelo aparece compacta e semitransparente no canto superior esquerdo da
vista 3D, recolhível pelo título. É a mesma ArvoreEstudo da árvore principal (mesmo conteúdo, sem duplicar lógica).
Botão direito → Ocultar / Mostrar num esboço ou perfil; clicar num item o usa como referência no PM aberto."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QFrame, QToolButton, QVBoxLayout

OCULTAVEIS = ("esboco", "membro")


class ArvoreFlutuante(QFrame):
    """Título recolhível (▾/▸ + nome do modelo) e a árvore do modelo embaixo."""

    def __init__(self, vista, j):
        super().__init__(vista)
        from interface.estudo_pm.arvore import ArvoreEstudo
        self.setObjectName("arvore_flutuante")
        self.setStyleSheet("#arvore_flutuante { background: rgba(250,252,255,215); border: 1px solid #b0bec5; "
                           "border-radius: 4px; } QTreeWidget { background: transparent; border: none; }"
                           "QToolButton { border: none; font-weight: 600; text-align: left; }")
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 2, 4, 4)
        v.setSpacing(0)
        self.bt = QToolButton()
        self.bt.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.bt.setToolTip("Recolher / abrir a árvore do modelo")
        self.bt.clicked.connect(self.alternar)
        v.addWidget(self.bt)
        self.arvore = ArvoreEstudo()
        self.arvore.setSelectionMode(ArvoreEstudo.SingleSelection)
        v.addWidget(self.arvore)
        self.arvore.ocultos_vista = j.ocultos_vista          # mesmo conjunto da janela (menu Ocultar/Mostrar)
        self.arvore.escolheu.connect(lambda ch: j.esb.referencia_da_arvore(ch) if ch else None)
        self.arvore.acao.connect(j._arvore_acao)
        self.aberta = True
        self.titulo = "Modelo"
        self.hide()

    def alternar(self):
        self.aberta = not self.aberta
        self.arvore.setVisible(self.aberta)
        self._ajustar()

    def carregar(self, m, titulo: str):
        self.titulo = titulo
        self.arvore.carregar(m)
        for it in self.arvore._todos():                        # oculto: texto cinza (como o SW)
            if it.data(0, Qt.UserRole) in self.arvore.ocultos_vista:
                it.setForeground(0, QBrush(QColor("#9e9e9e")))
        self._ajustar()

    def _ajustar(self):
        self.bt.setText(("▾ " if self.aberta else "▸ ") + self.titulo)
        pai = self.parentWidget()
        larg = min(300, max(180, pai.width() // 3))
        alt = min(380, max(120, pai.height() // 2)) if self.aberta else self.bt.sizeHint().height() + 8
        self.setGeometry(6, 6, larg, alt)


class ArvoreFlutuanteMixin:
    """Liga a árvore flutuante à janela: aparece com PM aberto, some ao fechar. (parte de Janela)."""

    ocultos_vista: set = set()

    def arvore_flutuante(self) -> ArvoreFlutuante:
        af = getattr(self, "_arvore_flut", None)
        if af is None:
            if not isinstance(self.__dict__.get("ocultos_vista"), set):
                self.ocultos_vista = set()
            af = self._arvore_flut = ArvoreFlutuante(self.vista, self)
        return af

    def pm_aberto(self) -> bool:
        """Algum PropertyManager à esquerda (a pilha fora da árvore) ou a ferramenta de canto ativa."""
        esb = getattr(self, "esb", None)
        return bool(getattr(self, "proj", None)) and (self.pilha.currentIndex() != 0 or
                                                      bool(esb is not None and esb.escolhendo_canto))

    def atualizar_arvore_flutuante(self, *_):
        """Mostra (recarregada) com PM aberto; esconde sem PM."""
        if not hasattr(self, "pilha") or not hasattr(self, "vista"):
            return
        af = self.arvore_flutuante()
        if self.pm_aberto():
            from pathlib import Path
            nome = Path(str(getattr(self.proj, "caminho", "") or "Modelo")).stem or "Modelo"
            af.carregar(self.proj.sap, nome)
            af.show()
            af.raise_()
        else:
            af.hide()

    # ---- ocultar / mostrar ------------------------------------------------------------------------------------------
    def alternar_oculto(self, ch) -> bool:
        """Ocultar ↔ mostrar o esboço ou o perfil (Membro estrutural) na vista. Devolve True se ficou oculto."""
        if not isinstance(self.__dict__.get("ocultos_vista"), set):
            self.ocultos_vista = set()
        ch = tuple(ch)
        if ch in self.ocultos_vista:
            self.ocultos_vista.discard(ch)
        else:
            self.ocultos_vista.add(ch)
        self.arvore.ocultos_vista = self.ocultos_vista
        if getattr(self, "_arvore_flut", None) is not None:
            self._arvore_flut.arvore.ocultos_vista = self.ocultos_vista
            if self._arvore_flut.isVisibleTo(self.vista):
                self.atualizar_arvore_flutuante()
        self.desenhar()
        return ch in self.ocultos_vista

    def barras_ocultas(self) -> set:
        """Barras dos Membros estruturais ocultos (o sólido não é desenhado)."""
        oc = [c[1:] for c in getattr(self, "ocultos_vista", set()) if c[0] == "membro"]
        if not oc or not getattr(self, "proj", None):
            return set()
        from nucleo.arvore_modelo import grupos_membros
        g = grupos_membros(self.proj.sap)
        return {f for c in oc for f in g.get(tuple(c), [])}

    def esbocos_ocultos(self) -> set:
        return {c[1] for c in getattr(self, "ocultos_vista", set()) if c[0] == "esboco"}
