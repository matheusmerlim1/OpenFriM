"""Tesoura (Cortar) e prévia vermelha do Aparar, como o Aparar entidades do SOLIDWORKS: passando o mouse, o trecho
que vai sair fica VERMELHO; clique corta; arrastando com o botão apertado, corta tudo o que o mouse cruzar (Power
trim)."""
from __future__ import annotations
import numpy as np
import pyvista as pv
from nucleo import esboco_geo as G

COR_CORTE = "#e53935"
ATOR_CORTE = "esb_corte"
CORTAM = ("aparar", "tesoura")


class TesouraMixin:
    """Tesoura e prévia do corte. (parte de ControleEsboco)."""

    def trecho_sob_cursor(self, x, y):
        """(ref, polilinha 3D do trecho que sai) sob o cursor, ou (None, None)."""
        if self.plano is None or self.modo3d:
            return None, None
        ref = self.entidade_na_tela(x, y)
        q = self.plano.raio(*self._raio(x, y))
        if ref is None or q is None or ref == "O" or ref[0] == "P":
            return None, None
        ref = ref.split(".")[0]
        return ref, G.trecho_aparar(self.m, self.plano, ref, q)

    def previa_corte(self, x, y) -> bool:
        """Mostra em vermelho o trecho que o clique tiraria. Devolve True se há trecho."""
        pl = self.j.vista
        _, pts = self.trecho_sob_cursor(x, y)
        self.trecho_vermelho = pts
        if pts is None or len(pts) < 2:
            pl.remove_actor(ATOR_CORTE)
            self.j.statusBar().showMessage("Cortar: passe o mouse numa linha ou arco — o trecho que sai fica vermelho")
            pl.render()
            return False
        segs = np.array([(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]).reshape(-1, 3)
        pl.add_mesh(pv.line_segments_from_points(segs), color=COR_CORTE, line_width=6, pickable=False,
                    name=ATOR_CORTE, reset_camera=False)
        L = float(sum(np.linalg.norm(pts[i + 1] - pts[i]) for i in range(len(pts) - 1)))
        self.j.statusBar().showMessage(f"Cortar: clique para tirar o trecho vermelho (L = {L:.0f} mm); arraste "
                                       "com o botão apertado para cortar vários")
        pl.render()
        return True

    def limpar_corte(self):
        self.trecho_vermelho = None
        self.j.vista.remove_actor(ATOR_CORTE)

    def clique_tesoura(self, x, y):
        """Botão apertado: corta o trecho sob o cursor e começa o arrasto (Power trim)."""
        self.arrasto = {"tesoura": True, "xy": (x, y), "cortes": 0}
        if self._aparar_estender(x, y):
            self.arrasto["cortes"] += 1
        self.previa_corte(x, y)

    def arrastar_tesoura(self, x, y):
        """Mouse apertado andando: cada linha cruzada perde o trecho tocado."""
        ref, pts = self.trecho_sob_cursor(x, y)
        if ref is not None and pts is not None and self._aparar_estender(x, y):
            self.arrasto["cortes"] += 1
        self.previa_corte(x, y)

    def soltar_tesoura(self, a):
        if a.get("cortes", 0) > 1:
            self.j.log(f"Aparar: {a['cortes']} trechos tirados arrastando")
