"""Abrir o PropertyManager (link, área, vento, material) — força, distribuída, fixação e a carga segundo a norma
foram para o painel de cargas (interface/janela/carga_clique.py) em 18/dez."""
from __future__ import annotations
import numpy as np
from nucleo import modelador as M


MODOS_CONTINUAR = ("link", "girar")


class AbrirPMMixin:
    """Abrir o PropertyManager. (parte de PainelPM)."""

    def abrir(self, modo: str, m, padrao: str | None = None, editando=None):
        self.modo, self.m, self.editando = modo, m, editando
        self.bt_aplicar.setVisible(modo in MODOS_CONTINUAR)           # ⟳ só onde se aplica várias vezes
        self.lb_titulo.setText(self.TITULOS[modo] + (" — editar" if editando else ""))
        ajuda = {"nos": ("Clique nos NÓS a ligar na vista 3D (podem estar soltos ou no mesmo lugar) — clicar de novo "
                         "tira." if modo == "link" else "Clique nos NÓS na vista 3D (clicar de novo tira)."),
                 "barras": ("Clique nas BARRAS que fecham o contorno (a área aparece preenchida quando fecha) ou "
                            "clique DENTRO de um painel fechado para pegá-lo inteiro — clicar de novo tira."
                            if modo == "area" else
                            "Clique nas BARRAS que recebem o vento (clicar de novo tira); ✓ volta à janela do vento."
                            if modo == "vento" else
                            "Escolha o material e clique nos PERFIS (barras) que o recebem — clicar de novo tira."
                            if modo == "material" else
                            "Clique nos PERFIS (barras) a girar — clicar de novo tira. A prévia laranja mostra o "
                            "perfil girado." if modo == "girar" else
                            "Clique nas BARRAS na vista 3D (clicar de novo tira).")}[self.alvo]
        self.lb_ajuda.setText(ajuda + " ✓ aplica, ✗ cancela.")
        self.g_link.setVisible(modo == "link")
        self.g_area.setVisible(modo == "area")
        self.g_mat.setVisible(modo == "material")
        self.g_gir.setVisible(modo == "girar")
        if modo == "girar":
            self._gir_preencher()
        if modo == "material":
            self._mat_preencher()
        if modo == "area":
            self.cb_area_sec.clear()
            self.cb_area_sec.addItem("(nova seção)", "")
            for nm in m.secoes_area:
                self.cb_area_sec.addItem(nm, nm)
            self.ck_area_carga.setChecked(False)
            self._area_habilitar()
        self.g_pad.setVisible(modo == "area")
        self.rb_pares.setEnabled(not editando)
        self.rb_primeiro.setEnabled(not editando)
        self.cb_padrao.clear()
        self.cb_padrao.addItems(list(m.padroes))
        if padrao:
            self.cb_padrao.setCurrentText(padrao)
        self.cb_link.setCurrentText("Rígido")
        self._link_tipo_mudou("Rígido")
        self._cinta_preencher(m.links.get(editando[1]) if editando and editando[0] == "link" else None)
        self.rb_pares.setChecked(True)
        sel = []
        if editando:
            tipo = editando[0]
            if tipo == "link":
                lk = m.links[editando[1]]
                sel = [lk["i"], lk["j"]]
                gdl = m.props_link.get(lk["prop"], {}).get("gdl", [True] * 6)
                self.cb_link.setCurrentText(M.tipo_link(gdl))
                for ck, x in zip(self.ck_link, gdl):
                    ck.blockSignals(True)
                    ck.setChecked(x is not None)
                    ck.blockSignals(False)
        self.definir_selecao(sel)

    def _comprimento(self, f) -> float:
        b = self.m.barras[f]
        return float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))
