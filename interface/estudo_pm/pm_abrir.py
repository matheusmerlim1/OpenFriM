"""Abrir o PropertyManager e cargas por norma."""
from __future__ import annotations
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QLabel
from nucleo import cargas_norma as CN
from nucleo import modelador as M
from interface.estudo_pm.constantes import DIRECOES_TELA, texto_direcao
from interface.estudo_pm.textos import _spin, nome_apoio


MODOS_CONTINUAR = ("nodal", "dist", "fixacao", "link")


class AbrirPMMixin:
    """Abrir o PropertyManager e cargas por norma. (parte de PainelPM)."""

    def abrir(self, modo: str, m, padrao: str | None = None, editando=None):
        self.modo, self.m, self.editando = modo, m, editando
        self.bt_aplicar.setVisible(modo in MODOS_CONTINUAR)           # ⟳ só onde se aplica várias vezes
        self.lb_titulo.setText(self.TITULOS[modo] + (" — editar" if editando else ""))
        ajuda = {"nos": ("Clique nos NÓS ou nas LINHAS (fixa a linha inteira) na vista 3D — clicar de novo tira."
                         if modo == "fixacao" else
                         "Clique nos NÓS a ligar na vista 3D (podem estar soltos ou no mesmo lugar) — clicar de novo "
                         "tira." if modo == "link" else "Clique nos NÓS na vista 3D (clicar de novo tira)."),
                 "barras": ("Clique nas BARRAS que fecham o contorno (a área aparece preenchida quando fecha) ou "
                            "clique DENTRO de um painel fechado para pegá-lo inteiro — clicar de novo tira."
                            if modo == "area" else
                            "Clique nas BARRAS que recebem o vento (clicar de novo tira); ✓ volta à janela do vento."
                            if modo == "vento" else
                            "Escolha o material e clique nos PERFIS (barras) que o recebem — clicar de novo tira."
                            if modo == "material" else "Clique nas BARRAS na vista 3D (clicar de novo tira).")}[self.alvo]
        self.lb_ajuda.setText(ajuda + " ✓ aplica, ✗ cancela.")
        self.g_fix.setVisible(modo == "fixacao")
        self.g_link.setVisible(modo == "link")
        self.g_area.setVisible(modo == "area")
        self.g_mat.setVisible(modo == "material")
        if modo == "material":
            self._mat_preencher()
        if modo == "area":
            self.cb_area_sec.clear()
            self.cb_area_sec.addItem("(nova seção)", "")
            for nm in m.secoes_area:
                self.cb_area_sec.addItem(nm, nm)
            self.ck_area_carga.setChecked(False)
            self._area_habilitar()
        self.g_pad.setVisible(modo not in ("fixacao", "link", "vento", "material"))
        self.g_nod.setVisible(modo == "nodal")
        self.g_dist.setVisible(modo == "dist")
        self.g_norma.setVisible(modo in ("dist", "nodal") and not editando)
        self.g_norma.setChecked(False)
        self._cn_preencher()
        self.g_rep.setVisible(modo not in ("fixacao", "link", "area", "vento", "material") and not editando)
        self.rb_pares.setEnabled(not editando)
        self.rb_primeiro.setEnabled(not editando)
        self.cb_padrao.clear()
        self.cb_padrao.addItems(list(m.padroes))
        if padrao:
            self.cb_padrao.setCurrentText(padrao)
        for s in self.sp_F + self.sp_M + [self.sp_q, self.sp_qb, self.sp_a, self.sp_b]:
            s.setValue(0)
        self.ck_var.setChecked(False)
        self.ck_inteira.setChecked(True)
        self.rb_item.setChecked(True)
        self.cb_dir.setCurrentIndex(0)
        self.cb_apoio.setCurrentText("Engaste")
        self._apoio_mudou("Engaste")
        self.ck_atrito.setChecked(False)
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
            elif tipo == "fixacao":
                j = editando[1]
                sel = [j]
                nm = nome_apoio(m.restricoes[j])
                self.cb_apoio.setCurrentText(nm if nm in M.APOIOS else "Personalizado")
                for ck, x in zip(self.ck_gdl, m.restricoes[j]):
                    ck.setChecked(bool(x))
                mu = getattr(m, "atrito", {}).get(j)
                self.ck_atrito.setChecked(mu is not None)
                if mu is not None:
                    self.sp_mu.setValue(mu)
            elif tipo == "nodal":
                p, k = editando[1], editando[2]
                j, F = m.padroes[p].nos[k]
                sel = [j]
                self.cb_padrao.setCurrentText(p)
                for s, x in zip(self.sp_F, F[:3]):
                    s.setValue(x / 1e3)
                for s, x in zip(self.sp_M, F[3:]):
                    s.setValue(x / 1e6)
            elif tipo == "dist":
                p, k = editando[1], editando[2]
                c = m.padroes[p].barras[k]
                sel = [c.barra]
                self.cb_padrao.setCurrentText(p)
                a, b, qa, qb = c.trechos[0]
                txt = texto_direcao(M.direcao_nome(c.direcao), qa if qa else qb)   # X com q < 0 → "−X global"
                self.cb_dir.setCurrentText(txt)
                if DIRECOES_TELA[txt].startswith("-"):
                    qa, qb = -qa, -qb
                self.sp_q.setValue(qa)
                self.ck_var.setChecked(abs(qa - qb) > 1e-12)
                self.sp_qb.setValue(qb)
                L = self._comprimento(c.barra)
                self.ck_inteira.setChecked(a < 0.5 and abs(b - L) < 0.5)
                self.sp_a.setValue(a)
                self.sp_b.setValue(b)
        self.definir_selecao(sel)
        self._habilitar()

    # ---- carga segundo a norma ---------------------------------------------------------------------------------
    def cargas_norma_disponiveis(self) -> list:
        """Barras: todas; nós: só as que são uma força fixa (não dependem do vão)."""
        if self.modo == "nodal":
            return [c for c in CN.CARGAS if CN.pontual_fixa(c) is not None]
        return list(CN.CARGAS)

    def _cn_preencher(self):
        disp = self.cargas_norma_disponiveis()
        self.cb_cn_norma.blockSignals(True)
        self.cb_cn_norma.clear()
        self.cb_cn_norma.addItems(list(dict.fromkeys(c.norma for c in disp)))
        self.cb_cn_norma.blockSignals(False)
        self._cn_norma()

    def _cn_norma(self):
        n = self.cb_cn_norma.currentText()
        self.cb_cn_carga.blockSignals(True)
        self.cb_cn_carga.clear()
        for c in self.cargas_norma_disponiveis():
            if c.norma == n:
                self.cb_cn_carga.addItem(f"{c.item} — {c.titulo}", c.id)
                self.cb_cn_carga.setItemData(self.cb_cn_carga.count() - 1, f"{c.item} — {c.titulo}", Qt.ToolTipRole)
        fm = self.cb_cn_carga.fontMetrics()                   # lista aberta mostra o texto inteiro (16/dez)
        self.cb_cn_carga.view().setMinimumWidth(max([fm.horizontalAdvance(self.cb_cn_carga.itemText(k))
                                                     for k in range(self.cb_cn_carga.count())] or [0]) + 30)
        self.cb_cn_carga.blockSignals(False)
        self._cn_carga()

    def carga_norma(self):
        cid = self.cb_cn_carga.currentData()
        return CN.POR_ID.get(cid) if cid else None

    def _cn_carga(self):
        c = self.carga_norma()
        while self.f_cn_par.rowCount():
            self.f_cn_par.removeRow(0)
        self.w_cn_par_ws = {}
        if c is None:
            self.lb_cn_expl.setText("")
            self.lb_cn_memo.setText("")
            return
        self.cb_cn_carga.setToolTip(f"{c.item} — {c.titulo}")
        self.lb_cn_expl.setText(f"<b>{c.norma}, {c.item} — {c.titulo}</b><br>{c.explicacao}")   # título inteiro:
        # o combo estreito corta o nome da carga (16/dez)
        for par in c.parametros:
            if par.chave == "posicao" and self.modo == "nodal":
                continue
            if par.opcoes:
                from interface.esboco.paineis import estreitar
                w = QComboBox()
                estreitar(w)
                for rot, val in par.opcoes.items():
                    w.addItem(rot, val)
                w.currentIndexChanged.connect(lambda *_: self._cn_memo())
            else:
                w = _spin(par.unidade, 0, 1e6, 3)
                w.setValue(par.padrao)
                w.valueChanged.connect(lambda *_: self._cn_memo())
            lb = QLabel(par.rotulo)                            # rótulo longo quebra a linha (não alarga o painel)
            lb.setWordWrap(True)
            self.f_cn_par.addRow(lb, w)
            self.w_cn_par_ws[par.chave] = w
        self.cb_cn_dir.setCurrentText(next(t for t, d in DIRECOES_TELA.items() if d == c.direcao))
        self._cn_memo()

    def parametros_norma(self) -> dict:
        return {k: (w.currentData() if isinstance(w, QComboBox) else w.value()) for k, w in self.w_cn_par_ws.items()}

    def _cn_memo(self):
        c = self.carga_norma()
        if c is None:
            return
        barras = [e for e in self.sel if not isinstance(e, tuple)] if self.modo == "dist" else []
        L = self._comprimento(barras[0]) if barras and self.m is not None and barras[0] in self.m.barras else 1000.0
        _, _, memo = CN.calcular(c, L, self.parametros_norma())
        ref = f"barra {barras[0]}, L = {L / 1e3:.2f} m".replace(".", ",") if barras else "vão de exemplo 1 m"
        self.lb_cn_memo.setText(f"{memo}  ({ref})")

    def _cn_ligou(self, on: bool):
        self.g_dist.setEnabled(not on)
        self.g_nod.setEnabled(not on)
        self.g_rep.setEnabled(not on)
        if on:
            self._cn_memo()

    def _comprimento(self, f) -> float:
        b = self.m.barras[f]
        return float(np.linalg.norm(self.m.juntas[b["j"]] - self.m.juntas[b["i"]]))
