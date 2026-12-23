"""Cor do padrão de carga (pedido de 23/dez: "selecionei o dead2 que tem um quadrado azul, então ao mostrar as forças
elas tem que seguir a mesma cor; e ao configurar as cargas tem que permitir editar a cor que vai mostrar a força e
a carga"). A cor fica no padrão (Padrao.cor, gravada no .$2k por nucleo/carga_grupos_s2k); sem cor escolhida vale a
da paleta da árvore. O painel de cargas tem o botão "Cor do padrão" logo abaixo do padrão; o quadrado do padrão na
árvore abre o mesmo seletor (interface/estudo_pm/arvore_grupos_carga). Ctrl+Z desfaz. (parte de Janela)"""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget


def cor_atual(m, p: str) -> str:
    from interface.janela.setas_area import cor_do_padrao
    return cor_do_padrao(m, p)


class CargaCorMixin:
    """Botão da cor no painel e troca da cor do padrão (com desfazer)."""

    cor_hook = None                               # testes: função(cor atual) → "#rrggbb" ou None (sem diálogo)

    def _cc_cor_mostrar(self):
        if getattr(self, "w_cc_cor", None) is None:
            self.w_cc_cor = QWidget()
            h = QHBoxLayout(self.w_cc_cor)
            h.setContentsMargins(0, 0, 0, 0)
            self.lb_cc_cor = QLabel("Cor do padrão")
            self.bt_cc_cor = QPushButton("")
            self.bt_cc_cor.setFixedWidth(56)
            self.bt_cc_cor.setToolTip("Cor das setas e dos valores deste padrão na vista (a mesma do quadrado na "
                                      "árvore). Clique para escolher.")
            self.bt_cc_cor.clicked.connect(lambda *_: self.cc_escolher_cor())
            h.addWidget(self.lb_cc_cor)
            h.addWidget(self.bt_cc_cor)
            h.addStretch(1)
        self._cc_cor_pintar()
        self.pcc.usar_extra(self.w_cc_cor, apos="padrao")

    def _cc_padrao_painel(self) -> str:
        v = self.pcc.valores() if getattr(self, "pcc", None) is not None else {}
        return str(v.get("padrao") or self._cc_par.get("padrao") or "").strip().replace(" ", "_")

    def _cc_cor_de(self, p: str) -> str:
        pend = getattr(self, "_cc_cor_pend", {})
        return pend.get(p) or cor_atual(self.proj.sap, p)

    def _cc_cor_pintar(self):
        if getattr(self, "bt_cc_cor", None) is None:
            return
        cor = self._cc_cor_de(self._cc_padrao_painel())
        self.bt_cc_cor.setStyleSheet(f"background-color: {cor}; border: 1px solid #555; min-height: 18px;")
        self.bt_cc_cor.setProperty("cor", cor)

    def cc_escolher_cor(self, p: str | None = None) -> str | None:
        """Seletor de cor do padrão p (o do painel se None); devolve a cor escolhida (None = cancelou)."""
        p = p or self._cc_padrao_painel()
        if not p:
            return None
        atual = self._cc_cor_de(p)
        if self.cor_hook is not None:
            cor = self.cor_hook(atual)
        else:
            from PySide6.QtGui import QColor
            from PySide6.QtWidgets import QColorDialog
            c = QColorDialog.getColor(QColor(atual), self, f"Cor do padrão {p}")
            cor = c.name() if c.isValid() else None
        if cor:
            self.cc_definir_cor(p, cor)
        return cor

    def cc_definir_cor(self, p: str, cor: str):
        """Cor do padrão: padrão que já existe muda na hora (Ctrl+Z desfaz); padrão novo fica para o ✓."""
        m = self.proj.sap
        if p in m.padroes:
            self.marco()
            m.padroes[p].cor = str(cor)
            self.modificado = True
            self.arvore.carregar(m)
            self.log(f"Cor do padrão {p}: {cor}")
        else:
            self._cc_cor_pend = {**getattr(self, "_cc_cor_pend", {}), p: str(cor)}
        self._cc_cor_pintar()
        self.desenhar()

    def _cc_cor_aplicar_pendentes(self):
        m = self.proj.sap
        for p, cor in list(getattr(self, "_cc_cor_pend", {}).items()):
            if p in m.padroes:
                m.padroes[p].cor = cor
                self._cc_cor_pend.pop(p)
