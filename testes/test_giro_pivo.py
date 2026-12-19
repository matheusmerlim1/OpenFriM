"""Girar a vista em torno do perfil/chapa clicado (pedido de 19/dez): o ponto clicado fica parado na tela; no fundo
o giro continua em torno do ponto focal."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.giro_pivo import girar_em_torno  # noqa: E402


def test_girar_em_torno_mantem_o_pivo_e_as_distancias():
    pos, fp, up, P = np.array([0, -5000.0, 0]), np.zeros(3), np.array([0, 0, 1.0]), np.array([800.0, 0, 300])
    for az, el in ((30, 0), (0, 25), (-40, 15)):
        p2, f2, u2 = girar_em_torno(pos, fp, up, P, az, el)
        assert np.linalg.norm(p2 - P) == pytest.approx(np.linalg.norm(pos - P))
        assert np.linalg.norm(f2 - P) == pytest.approx(np.linalg.norm(fp - P))
        assert np.linalg.norm(f2 - p2) == pytest.approx(np.linalg.norm(fp - pos))
        assert abs(u2 @ (f2 - p2)) < 1e-9 and np.linalg.norm(u2) == pytest.approx(1.0)


def test_sem_giro_nao_muda():
    pos, fp, up = np.array([1.0, -9, 4]), np.array([1.0, 2, 3]), np.array([0, 0, 1.0])
    p2, f2, _u = girar_em_torno(pos, fp, up, (7, 7, 7), 0, 0)
    assert np.allclose(p2, pos) and np.allclose(f2, fp)


def test_centro_no_ponto_focal_igual_ao_vtk():
    """Com o centro no ponto focal, a conta é a do vtkCamera.Azimuth/Elevation."""
    from vtkmodules.vtkRenderingCore import vtkCamera
    c = vtkCamera()
    c.SetPosition(300, -4000, 900), c.SetFocalPoint(100, 50, 20), c.SetViewUp(0, 0, 1)
    c.OrthogonalizeViewUp()
    pos, fp, up = c.GetPosition(), c.GetFocalPoint(), c.GetViewUp()
    c.Azimuth(23.0)
    c.Elevation(-17.0)
    c.OrthogonalizeViewUp()
    p2, f2, u2 = girar_em_torno(pos, fp, up, fp, 23.0, -17.0)
    assert np.allclose(p2, c.GetPosition(), atol=1e-6) and np.allclose(f2, c.GetFocalPoint(), atol=1e-6)
    assert np.allclose(u2, c.GetViewUp(), atol=1e-6)


@pytest.fixture()
def janela():
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.edicao import nos_barras as NB
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    proj = Projeto.novo()
    m = proj.sap
    sec = next(iter(m.secoes)) if m.secoes else None
    if sec is None:
        from nucleo.edicao.secoes import catalogo, secao_catalogo
        sec = "W8X31" if "W8X31" in catalogo() else next(iter(catalogo()))
        m.secoes[sec] = secao_catalogo(sec, next(iter(m.materiais)))
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 6000, 0, 0)
    NB.adicionar_barra(m, a, b, sec)
    c = NB.adicionar_no(m, 0, 0, 3000)
    NB.adicionar_barra(m, a, c, sec)
    j._carregar(proj)
    j.vista.ren_win.SetSize(800, 600)
    j.camera("iso")
    j.desenhar()
    j.vista.render()
    yield j
    j.modificado = False
    j.close()


def _tela(j, P):
    ren = j.vista.renderer
    ren.SetWorldPoint(*P, 1.0)
    ren.WorldToDisplay()
    return np.array(ren.GetDisplayPoint()[:2])


def _pixel_na_barra(j):
    """Um pixel sobre a barra horizontal, longe do centro da tela."""
    for t in np.linspace(0.85, 0.6, 6):
        x, y = _tela(j, (6000 * t, 0, 0))
        if j.giro_pivo.ponto_do_modelo(int(round(x)), int(round(y))) is not None:
            return int(round(x)), int(round(y))
    pytest.skip("nenhum pixel da barra achado na vista fora da tela")


class _Estilo:
    def __init__(self, estado=1):
        self.estado = estado

    def GetState(self):
        return self.estado

    def GetMotionFactor(self):
        return 10.0


class _Interactor:
    """O que GiroPivo._mover lê do vtkRenderWindowInteractor (a janela fora da tela não tem interactor)."""

    def __init__(self, ini, fim, estado=1):
        self.ini, self.fim, self.st = ini, fim, _Estilo(estado)

    def GetInteractorStyle(self):
        return self.st

    def GetEventPosition(self):
        return self.fim

    def GetLastEventPosition(self):
        return self.ini


def test_arrasto_sobre_a_barra_gira_em_torno_dela(janela):
    j = janela
    x, y = _pixel_na_barra(j)
    P = j.giro_pivo.ponto_do_modelo(x, y)
    fp0 = np.array(j.vista.camera.focal_point)
    j.giro_pivo._mover(_Interactor((x, y), (x + 40, y + 15)), "MouseMoveEvent")
    assert j.giro_pivo.pivo is not None
    assert not np.allclose(j.vista.camera.focal_point, fp0)   # girou, e não em torno do ponto focal
    assert np.allclose(_tela(j, P), (x, y), atol=0.5)       # o ponto clicado ficou parado na tela
    j.giro_pivo._mover(_Interactor((x + 40, y + 15), (x + 60, y + 5)), "MouseMoveEvent")
    assert np.allclose(_tela(j, P), (x, y), atol=0.5)       # o centro vale o arrasto todo
    j.giro_pivo._soltar()
    assert j.giro_pivo.pivo is None                         # soltou: o próximo arrasto escolhe de novo


def test_arrasto_no_fundo_fica_com_o_giro_do_vtk(janela):
    j = janela
    x, y = 5, 5                                             # canto: fundo
    assert j.giro_pivo.ponto_do_modelo(x, y) is None
    pos0 = np.array(j.vista.camera.position)
    j.giro_pivo._mover(_Interactor((x, y), (x + 40, y + 15)), "MouseMoveEvent")
    assert j.giro_pivo.pivo is None
    assert np.allclose(j.vista.camera.position, pos0)       # nada feito aqui: o VTK gira em torno do ponto focal


def test_sem_girar_nao_faz_nada(janela):
    j = janela
    x, y = _pixel_na_barra(j)
    pos0 = np.array(j.vista.camera.position)
    j.giro_pivo._mover(_Interactor((x, y), (x + 40, y + 15), estado=0), "MouseMoveEvent")   # só passando o mouse
    assert j.giro_pivo.pivo is None and np.allclose(j.vista.camera.position, pos0)
