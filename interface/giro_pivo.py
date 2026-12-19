"""Girar a vista em torno do perfil ou da chapa clicada (pedido de 19/dez: "quando clica em uma chapa ou perfil para
girar, ele gira em torno daquele perfil ou chapa" — como o SOLIDWORKS).

Ao começar a girar (botão do meio, ou o esquerdo fora do esboço — o giro do estilo trackball do VTK), o ponto do
modelo sob o cursor vira o centro do giro: a câmera e o ponto focal giram em torno dele, então o ponto clicado fica
parado na tela. Sem nada sob o cursor (fundo), o giro é o de sempre, em torno do ponto focal.

As contas são as do vtkInteractorStyleTrackballCamera::Rotate (ângulo = −20/largura·dx·MotionFactor; azimute em
torno do "para cima" da câmera, elevação em torno de (−direção de projeção) × "para cima"), só que com o centro no
ponto clicado em vez do ponto focal."""
from __future__ import annotations

import numpy as np

ROTACAO = 1                          # VTKIS_ROTATE (estado do vtkInteractorStyle)


def _rodar(v, eixo, graus):
    """v girado de `graus` em torno de `eixo` (unitário), regra da mão direita (Rodrigues)."""
    k = np.asarray(eixo, float)
    k = k / np.linalg.norm(k)
    t = np.radians(graus)
    v = np.asarray(v, float)
    return v * np.cos(t) + np.cross(k, v) * np.sin(t) + k * (k @ v) * (1 - np.cos(t))


def girar_em_torno(pos, fp, up, P, azimute: float, elevacao: float):
    """Câmera (posição, ponto focal, para cima) girada em torno do ponto P: azimute em torno do "para cima" e
    elevação em torno de (−direção de projeção) × "para cima", como vtkCamera.Azimuth/Elevation, mas com centro P.
    Devolve (pos, fp, up) novos; a distância de P à câmera e ao ponto focal não muda."""
    pos, fp, up, P = (np.asarray(x, float) for x in (pos, fp, up, P))
    up = up / np.linalg.norm(up)
    if azimute:
        pos, fp = P + _rodar(pos - P, up, azimute), P + _rodar(fp - P, up, azimute)
    if elevacao:
        dop = fp - pos
        eixo = np.cross(-dop / np.linalg.norm(dop), up)
        if np.linalg.norm(eixo) > 1e-12:
            pos, fp = P + _rodar(pos - P, eixo, elevacao), P + _rodar(fp - P, eixo, elevacao)
            up = _rodar(up, eixo, elevacao)
    dop = fp - pos                                       # "para cima" ortogonal à direção de projeção (OrthogonalizeViewUp)
    dop = dop / np.linalg.norm(dop)
    up = up - dop * (up @ dop)
    return pos, fp, up / np.linalg.norm(up)


class GiroPivo:
    """Liga o giro em torno do ponto clicado à vista 3D da janela j (pyvista/VTK)."""

    def __init__(self, j):
        self.j = j
        self.pivo = None
        self._ativo = False                               # já decidiu o centro deste arrasto
        self._tag = None
        it = j.vista.iren.interactor if j.vista.iren is not None else None
        if it is not None:
            self._tag = it.AddObserver("MouseMoveEvent", self._mover, 25.0)
            for ev in ("LeftButtonReleaseEvent", "MiddleButtonReleaseEvent"):
                it.AddObserver(ev, self._soltar, 30.0)

    def ponto_do_modelo(self, x, y):
        """Ponto do modelo (perfil, chapa, área) sob o pixel (x, y) do VTK, ou None (fundo)."""
        from vtkmodules.vtkRenderingCore import vtkCellPicker   # não 'import vtk'
        pk = vtkCellPicker()
        pk.SetTolerance(0.004)
        if not pk.Pick(x, y, 0, self.j.vista.renderer) or pk.GetCellId() < 0:
            return None
        return np.array(pk.GetPickPosition(), float)

    def _soltar(self, obj=None, ev=None):
        self.pivo, self._ativo = None, False

    def _mover(self, obj, ev):
        st = obj.GetInteractorStyle()
        if st is None or st.GetState() != ROTACAO:
            self._soltar()
            return
        x, y = obj.GetEventPosition()
        x0, y0 = obj.GetLastEventPosition()
        if not self._ativo:                               # 1º movimento do arrasto: o centro é o ponto de partida
            self._ativo = True
            self.pivo = self.ponto_do_modelo(x0, y0)
        if self.pivo is None:
            return                                        # fundo: giro normal do VTK em torno do ponto focal
        if self._tag is not None:
            obj.GetCommand(self._tag).SetAbortFlag(1)        # o VTK não gira de novo em torno do ponto focal
        fator = st.GetMotionFactor() if hasattr(st, "GetMotionFactor") else 10.0
        self.arrastar(x - x0, y - y0, fator)

    def arrastar(self, dx, dy, fator: float = 10.0):
        """Gira a câmera em torno de self.pivo pelo deslocamento (dx, dy) do mouse, em pixels."""
        pl = self.j.vista
        w, h = pl.ren_win.GetSize()
        az = -20.0 / max(w, 1) * dx * fator
        el = -20.0 / max(h, 1) * dy * fator
        cam = pl.camera
        pos, fp, up = girar_em_torno(cam.position, cam.focal_point, cam.up, self.pivo, az, el)
        cam.position, cam.focal_point, cam.up = tuple(pos), tuple(fp), tuple(up)
        pl.renderer.ResetCameraClippingRange()
        pl.render()
