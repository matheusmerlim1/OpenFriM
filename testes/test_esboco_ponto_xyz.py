"""Esboço 3D: clicar num ponto — solto ou ponta de linha — mostra as coordenadas X, Y, Z e deixa ajustar, como o
PropertyManager "Point" do SOLIDWORKS (pedido de 16/dez)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from nucleo import esboco_prop as PR  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def test_nucleo_ponta_de_linha_tem_xyz_e_anda():
    from nucleo import modelador as M
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    S.nova_linha(e, (0, 0, 0), (2000, 0, 0))
    ref = f"L{e['linhas'][0]['id']}.b"
    p = PR.propriedades_ponto(m, None, ref)
    assert p["tipo"] == "ponto" and p["xyz"] and np.allclose(p["p3"], (2000, 0, 0))
    assert PR.propriedades_ponto(m, None, ref[:-1] + "m") is None             # ponto médio não se edita
    PR.mover_ponto(m, None, ref, (2000, 300, 500))
    assert np.allclose(S.esboco_do_modelo(m)["linhas"][0]["b"], (2000, 300, 500))


def test_clicar_na_ponta_no_esboco_3d_mostra_xyz_e_ajusta(j):
    e = j.esb
    e.entrar(plano=S.ESBOCO_3D)
    e.pe.sp_grade.setValue(100)
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.clique(*_tela(j, (2000, 0, 0)))
    e.usar("selecionar")
    pl = j.vista
    pl.view_isometric()
    pl.reset_camera(bounds=(-500, 2500, -500, 2500, -500, 2000))
    pl.render()
    e.clique(*_tela(j, (2000, 0, 0)))                     # aperta e solta sem mexer = clique no ponto
    e.soltar(*_tela(j, (2000, 0, 0)))
    ln = j.proj.sap.esboco["linhas"][0]
    assert e.refs_sel() == [f"L{ln['id']}.b"]
    pr = e.pe.prop
    assert not pr.isHidden() and pr.p["tipo"] == "ponto"
    assert not pr.sp_z.isHidden() and pr.sp_au.isHidden() and not pr.sp_x.isReadOnly()
    assert (pr.sp_x.value(), pr.sp_y.value(), pr.sp_z.value()) == pytest.approx((2000, 0, 0))
    pr.sp_z.setValue(750)
    pr.sp_z.editingFinished.emit()
    ln = j.proj.sap.esboco["linhas"][0]
    assert np.allclose(ln["b"], (2000, 0, 750)) and np.allclose(ln["a"], (0, 0, 0))
    assert pr.sp_z.value() == pytest.approx(750)                           # o painel mostra o valor novo
    j.desfazer()
    assert np.allclose(j.proj.sap.esboco["linhas"][0]["b"], (2000, 0, 0))


def test_comprimento_digitado_com_enter_no_esboco_3d_muda_a_linha(j):
    """Erro (16/dez): no esboço 3D o campo Comprimento aceitava o valor, mas o Enter não mudava nada."""
    e = j.esb
    e.entrar(plano=S.ESBOCO_3D)
    e.pe.sp_grade.setValue(100)
    e.usar("linha")
    e.clique(*_tela(j, (0, 0, 0)))
    e.clique(*_tela(j, (2000, 0, 0)))
    e.usar("selecionar")
    e.selecionar([0])
    pr = e.pe.prop
    assert not pr.isHidden() and not pr.sp_comp.isReadOnly() and pr.sp_au.isReadOnly()
    pr.sp_comp.setValue(1250)
    pr.sp_comp.editingFinished.emit()
    ln = j.proj.sap.esboco["linhas"][0]
    assert np.allclose(ln["a"], (0, 0, 0)) and np.allclose(ln["b"], (1250, 0, 0))
