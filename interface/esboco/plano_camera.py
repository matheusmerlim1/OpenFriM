"""Esboço 3D (plano base pelo último ponto, Tab troca XY → XZ → YZ → livre) e câmera de frente para o plano do
esboço — parte do PlanoMixin (interface/esboco/plano.py), separada dele na organização da rodada 15 (400 linhas)."""
from __future__ import annotations

import numpy as np

from nucleo import esboco as S


class PlanoCameraMixin:
    """Esboço 3D e câmera normal ao plano (base do PlanoMixin, parte de ControleEsboco)."""

    # ---- esboço 3D ----------------------------------------------------------------------------------------------
    def _ativar_3d(self, sim: bool = True):
        self.modo3d = sim
        self.ini = self.ini3d = self._snap3d = None
        if sim:
            self.plano = S.plano_3d(self.base3d)

    def _ancorar(self, q3=None):
        """Plano base do esboço 3D passando pelo ponto (o último da cadeia); a cadeia continua dele."""
        if q3 is None:
            q3 = self.ini3d
        self.plano = S.plano_3d(self.base3d, q3)
        self.ini = None if self.ini3d is None else self.plano.para_2d(self.ini3d)

    def tab_3d(self):
        """Tab no esboço 3D: XY → XZ → YZ → livre (só pontos existentes) → XY…"""
        if not (self.ativo and self.modo3d):
            return False
        self.base3d = S.proxima_base_3d(self.base3d)
        self._ancorar()
        self.usar(self.ferramenta, redesenhar=False, manter_cadeia=True)
        self.j.log(f"Esboço 3D: {self._txt_base()}")
        self.j.desenhar()
        return True

    def _txt_base(self) -> str:
        if self.base3d == "livre":
            return "plano LIVRE — o ponto só gruda em pontas, meios e nós existentes (Tab: volta a XY)"
        return f"seguindo o plano {self.base3d} pelo último ponto (Tab troca: XY → XZ → YZ → livre)"

    def normal_a(self):
        """Câmera olhando de frente para o plano (eixo u para a direita, v para cima)."""
        if self.plano is None:
            return
        if self.modo3d:                                  # esboço 3D: vista isométrica, como o SOLIDWORKS
            self.j._camera, self.j._sem_camera = "iso", True
            self.j.desenhar()
            return
        self.j._sem_camera = False
        self.j._camera = "esboco"
        self.j.desenhar()
        self.camera_normal(self.j.vista)
        self.j.vista.render()

    def camera_normal(self, pl):
        p = self.plano
        u0, u1, v0, v1 = self._extensao()
        c = p.para_3d(((u0 + u1) / 2, (v0 + v1) / 2))
        tam = max(u1 - u0, v1 - v0)
        pl.camera.focal_point = tuple(c)
        pl.camera.position = tuple(c + p.normal * 4 * tam)
        pl.camera.up = tuple(p.v)
        pl.enable_parallel_projection()
        pl.camera.parallel_scale = 0.6 * max(u1 - u0, (v1 - v0) * 1.2)
        pl.reset_camera_clipping_range()

    def _extensao(self):
        """Retângulo (u0, u1, v0, v1) do plano que cobre o modelo e o esboço, com folga."""
        p = self.plano
        P = [p.para_2d(q) for q in list(self.m.juntas.values()) + S.pontos_do_esboco(self.m)]
        if not P:
            return -3000.0, 3000.0, -3000.0, 3000.0
        P = np.array(P)
        lo, hi = P.min(axis=0), P.max(axis=0)
        folga = max(0.3 * float((hi - lo).max()), 20.0)          # ajusta ao esboço (pequeno ou grande)
        return lo[0] - folga, hi[0] + folga, lo[1] - folga, hi[1] + folga
