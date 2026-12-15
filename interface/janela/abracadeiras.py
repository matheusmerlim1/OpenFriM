"""Abraçadeiras do andaime pela EN 12811-1:2003 (parte de Janela): diálogo, verificação em segundo plano, bolinhas
coloridas pela razão em cada cruzamento e tabela."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QDialog, QMessageBox

from nucleo import abracadeiras as AB


class AbracadeirasMixin:
    """Botão Abraçadeiras… da aba Resultados."""

    def abracadeiras(self, escolher=None):
        """escolher(diálogo) → bool: testes (sem exec)."""
        from interface.abracadeiras_ui import DialogoAbracadeiras
        if not self._pode_rodar():
            return None
        lst = AB.abracadeiras(self.proj.sap)
        if not lst:
            QMessageBox.information(self, "Abraçadeiras", "O modelo não tem Andaime nem Contraventamento com tubos "
                                                          "cruzados (abraçadeiras).")
            return None
        d = DialogoAbracadeiras(self, list(self.proj.combos), len(lst))
        ok = escolher(d) if escolher is not None else d.exec() == QDialog.Accepted
        if not ok:
            return None
        prm = d.parametros()
        if not prm["combos"]:
            self.log("Abraçadeiras: marque ao menos uma combinação.")
            return None
        self.log(f"Abraçadeiras ({AB.NORMA}, classe {prm['classe']}): {len(lst)} abraçadeira(s) em "
                 f"{len(prm['combos'])} combinação(ões)…")
        self._em_segundo_plano(AB.verificar, self._abracadeiras_ok, self.proj, prm["combos"], prm["classe"],
                               prm["gama_f"], prm["gama_m"], self.cb_motor.currentData())
        return prm

    def _abracadeiras_ok(self, res: dict):
        self.abrac_res = res
        self.log(AB.resumo(res))
        pior, forca = AB.mais_carregada(res)
        self.log("Abraçadeira mais carregada: " + AB.texto_abracadeira(pior))
        if forca is not pior:
            self.log("Maior força numa abraçadeira: " + AB.texto_abracadeira(forca))
        avisos = {x["aviso"] for x in res["abracadeiras"] if x["aviso"]}
        for a in sorted(avisos):
            self.log("Abraçadeiras: " + a)
        self.desenhar()
        self._mostrar_tabelas_extra([AB.tabela(res, self.proj.sap.nome_junta)])

    def desenhar_abracadeiras(self, pl):
        """Bolinha em cada nó com abraçadeira, na cor da faixa da pior razão do nó, com o valor ao lado."""
        import pyvista as pv
        from interface.janela.constantes import faixa_aisc
        m = self.proj.sap
        pior: dict = {}
        for x in self.abrac_res["abracadeiras"]:
            if x["no"] in m.juntas and x["razao"] > pior.get(x["no"], -1.0):
                pior[x["no"]] = x["razao"]
        if not pior:
            return
        nos = sorted(pior)
        pts = np.array([m.juntas[n] for n in nos], float)
        cores = [faixa_aisc(pior[n]) for n in nos]
        for c in dict.fromkeys(cores):
            sel = [k for k, cc in enumerate(cores) if cc == c]
            pl.add_mesh(pv.PolyData(pts[sel]), color=c, point_size=16, render_points_as_spheres=True,
                        pickable=False, name=f"abrac_{c}")
        pl.add_point_labels(pts, [f"{pior[n]:.2f}" for n in nos], font_size=11, point_size=1, shape_opacity=0.6,
                            always_visible=True, name="abrac_rot")
        x, _ = AB.mais_carregada(self.abrac_res)              # a mais carregada: anel vermelho + etiqueta
        if x["no"] in m.juntas:
            c = np.asarray(m.juntas[x["no"]], float)
            r = max(80.0, 0.02 * float(np.ptp(np.asarray(list(m.juntas.values()), float), axis=0).max()))
            pl.add_mesh(pv.Sphere(radius=r, center=c), color="#d50000", style="wireframe", line_width=2,
                        pickable=False, name="abrac_maior")
            ed = x["Ed"]
            pl.add_point_labels([c + np.array([0, 0, 1.6 * r])],
                                [f"MAIS CARREGADA — nó {x['no']}, {AB.TIPOS[x['tipo']]}: razão {x['razao']:.2f}\n"
                                 f"Fs1 {ed['Fs1']:.1f} · Fs2 {ed['Fs2']:.1f} · Fp {ed['Fp']:.1f} kN ({x['combo']})"],
                                font_size=13, text_color="#b71c1c", point_size=1, shape_color="white",
                                shape_opacity=0.85, always_visible=True, name="abrac_maior_rot")
