"""Esboço como no SOLIDWORKS (pedidos de 09/dez): ao começar um esboço escolhe-se o plano (clique no plano da vista
ou da árvore; passar o mouse realça qual é), dentro do esboço só a origem com setas vermelhas (grade opcional),
esboços de planos diferentes se ligam pelas pontas, e clicar numa linha mostra as propriedades dela (relações,
estado — preta quando totalmente definida —, construção, comprimento, ângulo, pontas)."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtCore import QEvent  # noqa: E402

from nucleo import esboco as S  # noqa: E402
from nucleo import esboco_rel as R  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

XY, XZ, YZ = "Plano XY (Z = 0)", "Plano XZ (Y = 0)", "Plano YZ (X = 0)"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)
    yield j
    j.modificado = False
    j.close()


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


def _camera(j, foco=(0, 0, 0), pos=(0, -40000, 0), up=(0, 0, 1), escala=4000):
    c = j.vista.camera
    c.focal_point, c.position, c.up = foco, pos, up
    c.parallel_scale = escala
    j.vista.render()


def _esc(j):
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))


def test_botao_esboco_pede_o_plano_e_clique_na_vista_escolhe(j):
    j.ac_esboco.trigger()
    e = j.esb
    assert not e.ativo and e.escolhendo == "linha" and j.canto.modo == "plano"
    _camera(j)                                                                   # de frente para XZ
    j.desenhar()
    x, y = _tela(j, (300, 0, 400))
    e.mover(x, y)                                                                # passar o mouse realça o plano
    assert e.plano_sob == XZ
    assert any(n for n in j.vista.renderer.actors)                              # desenhou os planos sem erro
    j._clique_tela(type("Ev", (), {"GetEventPosition": lambda self: (x, y)})(), None)
    assert e.ativo and e.plano.nome == XZ and e.escolhendo is None and j.canto.modo == "esboco"
    e.sair(True)


def test_arvore_passar_o_mouse_realca_e_clique_escolhe(j):
    j.esb.iniciar("retangulo")
    j.arvore.passou.emit(("plano", YZ))
    assert j.esb.plano_sob == YZ
    j.arvore.passou.emit(None)
    assert j.esb.plano_sob is None
    j.arvore.escolheu.emit(("plano", XY))
    assert j.esb.ativo and j.esb.plano.nome == XY and j.esb.ferramenta == "retangulo"
    j.esb.sair(True)


def test_plano_destacado_na_arvore_entra_direto(j):
    j.arvore.escolheu.emit(("plano", YZ))                                       # selecionou o plano antes
    j.ac_esboco.trigger()
    assert j.esb.ativo and j.esb.plano.nome == YZ
    j.esb.sair(True)


def test_esc_e_x_cancelam_a_escolha(j):
    j.esb.iniciar()
    _esc(j)
    assert j.esb.escolhendo is None and not j.esb.ativo and j.canto.modo is None
    j.esb.iniciar()
    j.canto._x()
    assert j.esb.escolhendo is None and j.canto.modo is None


def test_esboco_3d_no_menu_do_botao(j):
    b = j.cm.paginas["1 Esboço"].botoes["Esboço"]
    nomes = [a.text() for a in b.menu().actions()]
    assert nomes == ["Esboço", "Esboço 3D"]
    b.menu().actions()[1].trigger()
    assert j.esb.ativo and j.esb.modo3d
    j.esb.sair(True)


def test_dentro_do_esboco_so_origem_vermelha_e_grade_opcional(j):
    e = j.esb
    e.entrar(plano=XZ)
    assert not e.pe.ck_ver_grade.isChecked()                                     # grade desligada (SOLIDWORKS)
    j.desenhar()
    n_sem = len(j.vista.renderer.actors)
    cores = [tuple(round(c, 2) for c in a.GetProperty().GetColor()) for a in j.vista.renderer.actors.values()
             if hasattr(a, "GetProperty") and hasattr(a.GetProperty(), "GetColor")]
    assert (0.83, 0.18, 0.18) in cores and (0.22, 0.56, 0.24) not in cores      # setas vermelhas; sem eixo verde
    e.pe.ck_ver_grade.setChecked(True)                                           # liga a grade: +1 malha
    assert len(j.vista.renderer.actors) == n_sem + 1
    e.pe.ck_ver_grade.setChecked(False)
    assert len(j.vista.renderer.actors) == n_sem
    e.sair(True)


def test_esbocos_em_planos_diferentes_se_ligam_pelas_pontas(j):
    """Esboço no XY e depois no XZ: a ponta da linha do XY que toca o XZ é ponto de encaixe no esboço XZ."""
    m = j.proj.sap
    pxy = S.plano_base("XY")
    S.adicionar_linha(m, pxy.para_3d((1000, 0)), pxy.para_3d((1000, 2000)), plano=XY)
    e = j.esb
    e.entrar(plano=XZ)
    e.pe.ck_grade.setChecked(False)
    _camera(j, foco=(1000, 0, 500))
    x, y = _tela(j, (1000, 0, 0))
    r = e.ponto(x + 4, y + 3)
    assert r is not None and r[2] == "ponta" and np.allclose(r[0], (1000, 0))
    e.usar("linha")
    e.clique(x + 4, y + 3)
    x2, y2 = _tela(j, (1000, 0, 3000))
    e.clique(x2, y2)
    nova = e.linhas[-1]
    assert np.allclose(nova["a"], (1000, 0, 0)) and nova["plano"] == XZ          # começou na ponta da outra
    e.sair(True)


def test_encaixe_na_origem(j):
    e = j.esb
    e.entrar(plano=XZ)
    e.pe.ck_grade.setChecked(False)
    _camera(j)
    x, y = _tela(j, (0, 0, 0))
    r = e.ponto(x + 5, y - 4)
    assert r is not None and r[2] == "origem" and np.allclose(r[0], 0)
    e.sair(True)


def test_clicar_na_linha_mostra_as_propriedades(j):
    m = j.proj.sap
    e = j.esb
    pxz = S.plano_base("XZ")
    S.adicionar_linha(m, pxz.para_3d((0, 0)), pxz.para_3d((1500, 0)), plano=XZ)
    e.entrar(plano=XZ, ferramenta="selecionar")
    _camera(j, foco=(750, 0, 0))
    assert e.pe.g_prop.isHidden()
    e.clique(*_tela(j, (750, 0, 0)))                                             # clique no meio da linha
    pp = e.pe.prop
    assert not e.pe.g_prop.isHidden() and pp.lb_titulo.text().startswith("Propriedades da linha")
    assert pp.sp_comp.value() == pytest.approx(1500) and pp.sp_ang.value() == pytest.approx(0)
    assert "Subdefinida" in pp.lb_estado.text() and pp.lista.item(0).text() == "(nenhuma)"
    # relação + cota → totalmente definida (preta), parâmetros só leitura
    ref = f"L{e.linhas[0]['id']}"
    R.adicionar_relacao(m, "horizontal", [ref])
    R.adicionar_cota(m, "comprimento", [ref], 1500)
    e._painel_rel()
    assert "Totalmente definida" in pp.lb_estado.text() and "#111111" in pp.lb_estado.styleSheet()
    assert pp.lista.count() == 2 and pp.sp_comp.isReadOnly()
    st = e.estado()
    assert st["linhas"][0] == "def"
    # apagar a cota pelo painel → volta a editável e o comprimento muda pelo campo
    pp.lista.setCurrentRow(1)
    pp._apagar()
    assert not pp.sp_comp.isReadOnly() and "Subdefinida" in pp.lb_estado.text()
    pp.sp_comp.setValue(2000)
    pp._editou()
    assert np.linalg.norm(e.linhas[0]["b"] - e.linhas[0]["a"]) == pytest.approx(2000, abs=1e-3)
    assert np.allclose(e.linhas[0]["a"], 0)
    # construção pelo painel
    pp.ck_construcao.setChecked(True)
    assert e.linhas[0].get("construcao")
    # dois itens selecionados: painel some
    e.alternar_ref("O")
    assert e.pe.g_prop.isHidden()
    e.sair(True)


def test_parametro_recusado_nao_muda_nada(j):
    m = j.proj.sap
    e = j.esb
    pxz = S.plano_base("XZ")
    S.adicionar_linha(m, pxz.para_3d((0, 0)), pxz.para_3d((1500, 0)), plano=XZ)
    e.entrar(plano=XZ, ferramenta="selecionar")
    ref = f"L{e.linhas[0]['id']}"
    R.adicionar_relacao(m, "horizontal", [ref])
    e.selecionar([0])
    antes = [ln["b"].copy() for ln in e.linhas]
    assert not e.mudar_parametros({"angulo": 45.0})
    assert all(np.allclose(a, ln["b"]) for a, ln in zip(antes, e.linhas))
    assert "⚠" in e.pe.rel.lb_sel.text()
    e.sair(True)
