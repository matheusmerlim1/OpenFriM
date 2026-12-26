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


def test_plano_sob_o_cursor_fica_nitido(j):
    """Pedido de 10/dez: com zoom a borda do plano some e não dava para saber qual era — o nome aparece na vista,
    a lista marca o mesmo plano e a vista enquadra os planos ao começar."""
    j._camera, j._sem_camera = "frente", False
    j.esb.iniciar("linha")
    assert j._camera == "iso"
    j.esb.passar_plano(XZ)
    assert "plano_sob" in j.vista.actors
    assert XZ in j.vista.actors["plano_sob"].GetInput()
    it = j.esb.pep.lista.currentItem()
    assert it is not None and it.text() == XZ
    j.esb.passar_plano(None)
    assert "plano_sob" not in j.vista.actors and j.esb.pep.lista.currentItem() is None
    j.esb.cancelar_escolha()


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
    # Adicionar relações da linha (como no SW): Horizontal / Vertical / Fixa…; clicar adiciona e a lista mostra
    assert not pp.lb_add.isHidden() and not pp.bt_add["horizontal"].isHidden() and not pp.bt_add["vertical"].isHidden()
    assert pp.bt_add["coincidente"].isHidden()
    pp.bt_add["horizontal"].click()
    assert [r["tipo"] for r in S.esboco_do_modelo(m)["relacoes"]] == ["horizontal"]
    assert "Horizontal" in pp.lista.item(0).text() and not e.pe.prop.isHidden()
    R.remover_relacao(m, 0)
    e._painel_rel()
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
    # dois itens selecionados: vira o "Propriedades" de várias entidades (como no SW)
    e.alternar_ref("O")
    assert not e.pe.g_prop.isHidden() and e.pe.prop.isHidden() and not e.pe.multi.isHidden()
    e.sair(True)


def test_linha_e_ponto_selecionados_mostram_propriedades_e_adicionar_relacoes(j):
    """Pedido (09/dez, print do SW): Linha1 + Point4 → Entidades selecionadas, Relações existentes, estado,
    Adicionar relações (Ponto médio, Coincidente) e Opções › Para construção."""
    m = j.proj.sap
    e = j.esb
    pxz = S.plano_base("XZ")
    S.adicionar_linha(m, pxz.para_3d((0, 0)), pxz.para_3d((0, 2000)), plano=XZ)
    S.adicionar_linha(m, pxz.para_3d((700, 1200)), pxz.para_3d((2000, 1000)), plano=XZ)
    e.entrar(plano=XZ, ferramenta="selecionar")
    l1, l2 = (f"L{o['id']}" for o in e.linhas)
    e.sel = [0]
    e.sel_ext = []
    e.alternar_ref(f"{l2}.a")
    mp = e.pe.multi
    assert not e.pe.g_prop.isHidden() and not mp.isHidden() and e.pe.prop.isHidden()
    assert [mp.lista_sel.item(i).text() for i in range(mp.lista_sel.count())] == [f"Ponto ({l2} início)",
                                                                                  f"Linha{l1[1:]}"]
    visiveis = [t for t, b in mp.bt_add.items() if not b.isHidden()]
    assert set(visiveis) == {"coincidente", "ponto_medio"} and mp.lista_rel.count() == 0
    assert "Subdefinida" in mp.lb_estado.text() and mp.ck_construcao.isEnabled()
    mp.bt_add["coincidente"].click()                                             # adicionar relação pelo painel
    rels = S.esboco_do_modelo(m)["relacoes"]
    assert [r["tipo"] for r in rels] == ["coincidente"]
    assert not mp.isHidden() and mp.lista_rel.count() == 1                     # seleção mantida, relação listada
    assert "Coincidente" in mp.lista_rel.item(0).text()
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
