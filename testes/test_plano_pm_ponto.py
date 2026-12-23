"""Bug (23/dez): "ao criar um plano fala que pode clicar no nó mas não estou conseguindo. tem que realçar o nó para
permitir clicar nele". Só os nós do MODELO (de barras) eram aceitos; num esboço sem membros não há nó, e a ponta da
linha não era referência. Agora, com o PropertyManager Plano aberto, passar o mouse numa ponta de linha (de qualquer
esboço) ou num nó realça em laranja e o clique a põe no campo de referência; a prévia acompanha. Janela mostrada,
eventos pelo interator do VTK (movimento, apertar e soltar), como o usuário faz."""
import os

import numpy as np
import pytest

os.environ["OPENFRIM_SEM_ATUALIZACAO"] = "1"              # Janela() mostrada: sem procurar versão nova
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

XY = "Plano XY (Z = 0)"
TOPO = (2500.0, 0, 2000.0)


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela()
    j._carregar(Projeto.novo(tmp_path))
    scr = app.primaryScreen().availableGeometry()
    j.resize(1100, 750)
    j.move(scr.right() - 1100, scr.bottom() - 750)
    j.show()
    app.processEvents()
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":              # sem tela: a janela de render tem tamanho 0
        j.vista.ren_win.SetSize(1000, 700)
    m = j.proj.sap
    S.adicionar_linha(m, (0, 0, 0), (2500, 0, 0), XY)
    S.adicionar_linha(m, (2500, 0, 0), TOPO, S.ESBOCO_3D)
    j.esb.abrir_plano_pm()
    pl = j.vista
    pl.view_isometric()
    pl.reset_camera(bounds=(-500, 3000, -500, 3000, -500, 2500))
    pl.render()
    app.processEvents()
    yield j
    j.modificado = False
    j.close()


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return [int(round(v)) for v in ren.GetDisplayPoint()[:2]]


def _evento(j, app, x, y, *nomes):
    it = j.vista.iren.interactor if hasattr(j.vista.iren, "interactor") else j.vista.iren
    for n in nomes:
        it.SetEventInformation(x, y, 0, 0, "\0", 0)
        it.InvokeEvent(n)
    app.processEvents()


def test_passar_realca_e_clicar_escolhe_a_ponta(j, app):
    x, y = _tela(j, TOPO)
    _evento(j, app, x + 200, y + 150, "MouseMoveEvent")                 # longe: nada realçado
    assert j.esb.ref_sob_pm is None and "pick_sob" not in j.vista.actors
    _evento(j, app, x + 3, y - 2, "MouseMoveEvent")
    assert j.esb.ref_sob_pm == {"tipo": "ponto", "ref": "L2.b", "p": TOPO}
    assert "pick_sob" in j.vista.actors
    _evento(j, app, x + 3, y - 2, "LeftButtonPressEvent", "LeftButtonReleaseEvent")
    assert j.esb.pmp.refs[0].ref["ref"] == "L2.b" and j.esb.pmp.ativo == 1
    j.esb.referencia_plano_pm({"tipo": "plano", "nome": XY})
    j.esb.pmp.refs[1].bt_rel["paralelo"].setChecked(True)
    j.esb.atualizar_plano_pm()
    (p,) = j.esb.previa_planos
    assert np.allclose(p.origem, TOPO) and np.allclose(p.normal, (0, 0, 1))
    assert j.esb.aplicar_plano_pm()[0].refs[0]["ref"]["ref"] == "L2.b"     # o plano guarda a referência


def test_ref_na_tela_prefere_no_ponto_linha_plano(j, app):
    e = j.esb
    x, y = _tela(j, (1250, 0, 0))                                          # meio da linha do piso
    assert e.ref_na_tela(x, y) == {"tipo": "linha", "id": 1}
    x, y = _tela(j, (0, 0, 0))
    assert e.ref_na_tela(x, y)["ref"] == "L1.a"
    j.proj.sap.juntas[99] = np.array([0.0, 0, 0])                          # nó do modelo no mesmo lugar: ganha
    assert e.ref_na_tela(x, y) == {"tipo": "no", "id": 99}
    del j.proj.sap.juntas[99]
