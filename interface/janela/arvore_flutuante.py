"""Árvore flutuante (flyout FeatureManager do SOLIDWORKS): com um PropertyManager aberto (esboço, membro, chapa,
canto, soldagem, plano, cargas…) a árvore do modelo aparece compacta e semitransparente no canto superior esquerdo da
vista 3D, recolhível pelo título. É a mesma ArvoreEstudo da árvore principal (mesmo conteúdo, sem duplicar lógica).
Olho / botão direito → Mostrar / Ocultar; clicar num item o usa como referência no PM aberto."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QToolButton, QVBoxLayout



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
        self.arvore.carregar(m)                                # olho e texto cinza: arvore_olho.pintar
        self._ajustar()

    def _ajustar(self):
        self.bt.setText(("▾ " if self.aberta else "▸ ") + self.titulo)
        pai = self.parentWidget()
        larg = min(300, max(180, pai.width() // 3))
        alt = min(380, max(120, pai.height() // 2)) if self.aberta else self.bt.sizeHint().height() + 8
        self.setGeometry(6, 6, larg, alt)


class ArvoreFlutuanteMixin:
    """Liga a árvore flutuante à janela: aparece com PM aberto, some ao fechar. (parte de Janela).

    Ocultar / mostrar (olho da árvore, 23/dez): o conjunto é do MODELO (m.ocultos_vista, nucleo/visibilidade) —
    gravado no .$2k e o mesmo nas duas árvores; a janela só o lê."""

    @property
    def ocultos_vista(self) -> set:
        proj = getattr(self, "proj", None)
        if not proj:
            return set()
        from nucleo.visibilidade import ocultos
        return ocultos(proj.sap)

    @ocultos_vista.setter
    def ocultos_vista(self, valor):
        proj = getattr(self, "proj", None)
        if proj:
            proj.sap.ocultos_vista = set(valor or ())

    def arvore_flutuante(self) -> ArvoreFlutuante:
        af = getattr(self, "_arvore_flut", None)
        if af is None:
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
    def alternar_oculto(self, ch, ocultar: bool | None = None, filhos=()) -> bool:
        """Ocultar ↔ mostrar o item da árvore na vista (olho, menu Mostrar / Ocultar). ocultar dado: define;
        filhos (Ctrl+clique na pasta): o mesmo para cada um. Devolve True se ficou oculto. Não muda a análise."""
        if not getattr(self, "proj", None):
            return False
        from nucleo import visibilidade as V
        m, ch = self.proj.sap, tuple(ch)
        filhos = [tuple(c) for c in filhos]
        if filhos:                                                      # Ctrl na pasta: cada filho, a pasta não
            alvo = (not all(V.oculto(m, c) for c in filhos)) if ocultar is None else bool(ocultar)
            for c in filhos:
                V.definir(m, c, alvo)
            V.definir(m, ch, False)
        else:
            alvo = (not V.oculto(m, ch)) if ocultar is None else bool(ocultar)
            pasta = V.pasta_de(ch)
            if not alvo and pasta in V.ocultos(m):                     # mostrar 1 de uma pasta oculta: os outros
                from interface.estudo_pm.arvore_olho import filhos_ocultaveis   # continuam ocultos
                V.definir(m, pasta, False)
                for c in filhos_ocultaveis(self.arvore, pasta):
                    V.definir(m, c, c != ch)
            V.definir(m, ch, alvo)
        self.modificado = True
        if ch == ("grupo_sapatas",) and getattr(self, "ac_mostrar_sapatas", None) is not None:
            self.ac_mostrar_sapatas.blockSignals(True)                  # Mostrar sapatas (aba 4) = o olho da pasta
            self.ac_mostrar_sapatas.setChecked(not alvo)
            self.ac_mostrar_sapatas.blockSignals(False)
            self.mostrar_sapatas = not alvo
        from interface.estudo_pm.arvore_olho import pintar
        pintar(self.arvore)
        af = getattr(self, "_arvore_flut", None)
        if af is not None:
            pintar(af.arvore)
        self.desenhar()
        return alvo

    def barras_ocultas(self) -> set:
        """Barras ocultas (membros, treliças, lingas): o sólido não é desenhado nem clicado."""
        if not getattr(self, "proj", None):
            return set()
        from nucleo.visibilidade import barras_ocultas
        return barras_ocultas(self.proj.sap)

    def esbocos_ocultos(self) -> set:
        """Nomes dos esboços e planos ocultos (as linhas deles não aparecem, menos as do esboço aberto)."""
        if not getattr(self, "proj", None):
            return set()
        from nucleo.visibilidade import esbocos_ocultos
        return esbocos_ocultos(self.proj.sap)

    def esconder_ocultos(self, pl) -> None:
        """Tira da vista os sólidos de chapas/lajes e acessórios ocultos (o esboço os desenha à parte)."""
        from interface.janela.olho_vista import olho_vale
        if not olho_vale(self, pl):                                     # figura de relatório: o modelo inteiro
            return
        from nucleo import visibilidade as V
        m = self.proj.sap
        nomes = [f"chapa_{n}" for n in V.chapas_ocultas(m)] + [f"acc_{n}" for n in V.acessorios_ocultos(m)]
        if not nomes:
            return
        for k in list(pl.renderer.actors):
            if any(k == n or k.startswith(n + "_") for n in nomes):
                pl.remove_actor(k)

    @staticmethod
    def modelo_visivel(m):
        """Cópia rasa do modelo sem o que está oculto (nucleo.visibilidade.filtrar) — só para desenhar."""
        from nucleo.visibilidade import filtrar
        return filtrar(m)
