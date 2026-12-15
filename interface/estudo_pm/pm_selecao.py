"""Seleção no PropertyManager: barras, nós, painéis, apoios e links."""
from __future__ import annotations
import numpy as np
from PySide6.QtWidgets import QListWidgetItem
from nucleo import modelador as M


class SelecaoPMMixin:
    """Seleção no PropertyManager: barras, nós, painéis, apoios e links. (parte de PainelPM)."""

    def definir_selecao(self, ents):
        self.sel = list(dict.fromkeys(ents))
        self.lista.clear()
        for e in self.sel:
            if isinstance(e, tuple) and e[0] == "painel":
                txt = f"Painel fechado: nós {', '.join(map(str, e[1]))}"
            elif isinstance(e, tuple):                        # linha inteira (fixação numa aresta, como no SW)
                bb = self.m.barras[e[1]]
                txt = f"Linha (barra {e[1]}): nós {bb['i']}–{bb['j']}, L = {self._comprimento(e[1]):.0f} mm"
            elif self.alvo == "nos":
                x, y, z = self.m.juntas[e]
                txt = f"Nó {e}  ({x:.0f}; {y:.0f}; {z:.0f})"
            else:
                b = self.m.barras[e]
                txt = f"Barra {e}  {b['secao']}, L = {self._comprimento(e):.0f} mm"
            QListWidgetItem(txt, self.lista)
        if getattr(self, "g_norma", None) is not None and self.g_norma.isChecked():
            self._cn_memo()
        if self.modo == "area":
            self._area_resumo()
        if self.modo == "material":
            self._mat_resumo()
        if self.modo == "dist" and hasattr(self, "rb_pressao"):
            self._habilitar()
        self.selecao_mudou.emit()

    def contornos_area(self) -> tuple[list[list[int]], list[str]]:
        """Contornos que a seleção forma: painéis clicados por dentro + barras que fecham um contorno."""
        paineis = [list(e[1]) for e in self.sel if isinstance(e, tuple) and e[0] == "painel"]
        barras = [e for e in self.sel if not isinstance(e, tuple)]
        cs, av = M.contornos_das_barras(self.m, barras) if barras else ([], [])
        return paineis + cs, av

    def _area_habilitar(self):
        nova = not self.cb_area_sec.currentData()
        self.cb_area_tipo.setEnabled(nova)
        from nucleo import areas as AR
        self.sp_area_t.setEnabled(nova and self.cb_area_tipo.currentData() in AR.COM_RIGIDEZ)
        self.sp_area_q.setEnabled(self.ck_area_carga.isChecked())
        self.cb_area_dir.setEnabled(self.ck_area_carga.isChecked())
        self.g_pad.setEnabled(self.ck_area_carga.isChecked())
        self._area_resumo()

    def _area_resumo(self):
        if self.modo != "area" or self.m is None:
            return
        from nucleo import areas as AR
        cs, av = self.contornos_area()
        tot = sum(AR.area_poligono(np.array([self.m.juntas[j] for j in c])) for c in cs) / 1e6
        txt = (f"<b>{len(cs)} área(s) fechada(s)</b>, {tot:.2f} m²".replace(".", ",") if cs else
               "Nenhum contorno fechado ainda.")
        if av:
            txt += "<br><span style='color:#e65100'>" + "<br>".join(av) + "</span>"
        self.lb_area.setText(txt)

    def nos_selecionados(self) -> list:
        """Nós da seleção: os clicados e as pontas das linhas escolhidas (fixação em aresta)."""
        out = []
        for e in self.sel:
            if isinstance(e, tuple):
                bb = self.m.barras.get(e[1])
                if bb:
                    out += [bb["i"], bb["j"]]
            else:
                out.append(e)
        return list(dict.fromkeys(out))

    def alternar(self, ent):
        """Clique na vista 3D: entra na lista; se já estava, sai."""
        if ent is None:
            return
        self.definir_selecao([e for e in self.sel if e != ent] if ent in self.sel else self.sel + [ent])

    def _tirar(self):
        fora = {self.sel[i.row()] for i in self.lista.selectedIndexes()}
        self.definir_selecao([e for e in self.sel if e not in fora])

    def _apoio_mudou(self, nm):
        r = M.APOIOS.get(nm.replace(" (tirar fixação)", ""))
        if r is not None:
            for ck, x in zip(self.ck_gdl, r):
                ck.blockSignals(True)
                ck.setChecked(x)
                ck.blockSignals(False)
        self.apoio_mudou.emit()

    def _atrito_mudou(self, sim: bool):
        """Atrito: as translações ficam presas (o contato decide na análise)."""
        self.sp_mu.setEnabled(sim)
        if sim:
            for ck in self.ck_gdl[:3]:
                ck.setChecked(True)
        self.apoio_mudou.emit()

    def _gdl_mudou(self, _):
        r = tuple(ck.isChecked() for ck in self.ck_gdl)
        nm = next((k for k, v in M.APOIOS.items() if v == r), None)
        self.cb_apoio.blockSignals(True)
        self.cb_apoio.setCurrentText("Livre (tirar fixação)" if nm == "Livre" else (nm or "Personalizado"))
        self.cb_apoio.blockSignals(False)
        self.apoio_mudou.emit()

    def _link_tipo_mudou(self, nm):
        g = M.TIPOS_LINK.get(nm)
        if g is not None:
            for ck, x in zip(self.ck_link, g):
                ck.blockSignals(True)
                ck.setChecked(x is not None)
                ck.blockSignals(False)
        self.apoio_mudou.emit()

    def _link_gdl_mudou(self, _):
        self.cb_link.blockSignals(True)
        self.cb_link.setCurrentText(M.tipo_link(self.gdl_link()))
        self.cb_link.blockSignals(False)
        self.apoio_mudou.emit()

    def gdl_link(self) -> list:
        """GDL do link no painel: True = preso, None = livre."""
        return [True if ck.isChecked() else None for ck in self.ck_link]

    def pares_link(self) -> list[tuple]:
        """Pares de nós que o link vai ligar com a seleção atual (prévia na vista)."""
        nos = [e for e in self.sel if not isinstance(e, tuple)]
        if self.editando or self.rb_pares.isChecked():
            return list(zip(nos[0::2], nos[1::2]))
        return [(nos[0], n) for n in nos[1:]]

    def restricao(self) -> tuple:
        return tuple(ck.isChecked() for ck in self.ck_gdl)
