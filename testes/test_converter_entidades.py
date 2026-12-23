"""Pedido (23/dez, print): "botão converter não funciona… clicar numa linha em outro esboço que está em outro plano…
ela tem que ser planificada no plano que eu estou analisando… se eu modificar a linha de baixo a de cima muda também…
botão direito no esboço… referências… apagar a referência ou só revelar". Cena do print: Esboço1 = quadrado de 2500
no Plano XY; Esboço 3D = colunas de 2000; Plano 1 pela ponta de cima de uma coluna; editando o Esboço2 no Plano 1.
Janela mostrada, eventos pelo interator do VTK."""
import os

import numpy as np
import pytest

os.environ["OPENFRIM_SEM_ATUALIZACAO"] = "1"              # Janela() mostrada: sem procurar versão nova
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import dependencias as D  # noqa: E402
from nucleo import esboco as S  # noqa: E402
from nucleo import esboco_rel as R  # noqa: E402
from nucleo.esboco_modelo import esbocos as ES  # noqa: E402
from nucleo.esboco_modelo import plano_ref as PF  # noqa: E402
from nucleo.esboco_modelo import regenerar as RG  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

XY = "Plano XY (Z = 0)"
H = 2000.0
Q = ((0.0, 0.0), (2500.0, 0.0), (2500.0, 2500.0), (0.0, 2500.0))


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _cena(m):
    e = S.esboco_do_modelo(m)
    n1 = ES.novo(e, XY)
    for a, b in zip(Q, Q[1:] + Q[:1]):
        k = S.adicionar_linha(m, (*a, 0), (*b, 0), XY)
        e["linhas"][k]["esboco"] = n1
    for c in Q:
        S.adicionar_linha(m, (*c, 0), (*c, H), S.ESBOCO_3D)
    topo = {"tipo": "ponto", "ref": "L5.b", "p": (0.0, 0.0, H)}
    ps, _ = PF.resolver(m, [{"ref": topo}, {"ref": {"tipo": "plano", "nome": XY}, "rel": "paralelo"}])
    e["planos"].extend(ps)
    return e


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
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        j.vista.ren_win.SetSize(1000, 700)
    _cena(j.proj.sap)
    j.esb.entrar(plano="Plano 1", ferramenta="selecionar")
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


def _evento(j, app, p, *nomes):
    x, y = _tela(j, p)
    it = j.vista.iren.interactor if hasattr(j.vista.iren, "interactor") else j.vista.iren
    for n in nomes:
        it.SetEventInformation(x, y, 0, 0, "\0", 0)
        it.InvokeEvent(n)
    app.processEvents()


def _meios():
    return [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.0) for a, b in zip(Q, Q[1:] + Q[:1])]


def _convertidas(m):
    return [ln for ln in S.esboco_do_modelo(m)["linhas"] if ln.get("ref_linha")]


def _converter_pela_tela(j, app):
    for p in _meios():
        _evento(j, app, p, "MouseMoveEvent")
        assert j.esb.sob_fora is not None and "conv_sob" in j.vista.actors        # pré-realce
        _evento(j, app, p, "LeftButtonPressEvent", "LeftButtonReleaseEvent")
    assert len(j.esb.sel_fora) == 4 and "conv_sel" in j.vista.actors
    novas = j.esb.acao_converter()
    assert len(novas) == 4
    return novas


def test_selecionar_as_de_baixo_e_converter_no_plano_de_cima(j, app):
    m = j.proj.sap
    _converter_pela_tela(j, app)
    cs = _convertidas(m)
    assert all(ln["plano"] == "Plano 1" and ln["esboco"] == j.esb.esboco_nome for ln in cs)
    for ln in cs:
        assert ln["a"][2] == pytest.approx(H) and ln["b"][2] == pytest.approx(H)
    pontos = sorted({tuple(np.round(ln[k][:2])) for ln in cs for k in "ab"})
    assert pontos == sorted(Q)
    assert any(t == "⊏" for _, t in R.glifos(m))                                 # glifo "Em aresta"


def test_ordem_inversa_converter_e_depois_clicar(j, app):
    j.esb.acao_converter()                                                        # nada selecionado: modo de escolha
    assert j.esb.convertendo
    _evento(j, app, _meios()[0], "LeftButtonPressEvent", "LeftButtonReleaseEvent")
    assert len(_convertidas(j.proj.sap)) == 1
    assert j.esb.sair_convertendo() and not j.esb.convertendo


def test_origem_muda_a_convertida_segue_desfazer_quebrar(j, app):
    m = j.proj.sap
    _converter_pela_tela(j, app)
    e = S.esboco_do_modelo(m)
    j.esb.marco()
    R.arrastar(m, np.array([2500.0, 0, 0]), np.array([2800.0, -300, 0]))          # canto do quadrado de baixo
    cs = {ln["ref_linha"]["id"]: ln for ln in _convertidas(m)}
    assert np.allclose(cs[1]["b"], (2800, -300, H)) and np.allclose(cs[2]["a"], (2800, -300, H))
    j.esb.desfazer()
    cs = {ln["ref_linha"]["id"]: ln for ln in _convertidas(m)}
    assert np.allclose(cs[1]["b"], (2500, 0, H))
    from interface.esboco.dialogo_referencias import abrir
    d = abrir(j, j.esb.esboco_nome, modal=False)
    assert len(d.refs) == 5 and d.refs[0]["tipo"] == "plano"                     # o plano + 4 convertidas
    d.lista.setCurrentRow(1)
    assert d.revelar() == 1 and "conv_revelar" in j.vista.actors                  # Revelar realça a origem
    assert d.quebrar(False) == 1                                                  # Quebrar só a de L1
    R.arrastar(m, np.array([2500.0, 0, 0]), np.array([2600.0, 0, 0]))
    e = S.esboco_do_modelo(m)                                                     # o desfazer trocou o esboço
    livre = next(ln for ln in e["linhas"] if ln["plano"] == "Plano 1" and not ln.get("ref_linha"))
    assert np.allclose(livre["b"], (2500, 0, H))                                  # a quebrada ficou
    cs = {ln["ref_linha"]["id"]: ln for ln in _convertidas(m)}
    assert np.allclose(cs[2]["a"], (2600, 0, H))                                  # as outras seguem
    d.close()


def test_origem_apagada_da_erro_e_ida_e_volta_no_s2k(j, app, tmp_path):
    m = j.proj.sap
    _converter_pela_tela(j, app)
    j.proj.salvar(tmp_path / "c.$2k")
    m2 = Projeto.abrir(tmp_path / "c.$2k").sap
    assert sorted(ln["ref_linha"]["id"] for ln in _convertidas(m2)) == [1, 2, 3, 4]
    R.arrastar(m2, np.array([0.0, 2500, 0]), np.array([0.0, 2700, 0]))
    assert any(np.allclose(ln["a"], (0, 2700, H)) for ln in _convertidas(m2))
    e = S.esboco_do_modelo(m)
    e["linhas"] = [ln for ln in e["linhas"] if ln["id"] != 3]
    itens = {x["item"][0] for x in D.erros(m)}
    assert "convertida" in itens
    RG.regenerar(m)                                                                # sem a origem: não quebra
    k = next(x["item"] for x in D.erros(m) if x["item"][0] == "convertida")
    assert D.reparar(m, k) and "convertida" not in {x["item"][0] for x in D.erros(m)}


def test_menu_referencias_na_arvore(j, app):
    j.arvore.carregar(j.proj.sap)
    mn = j.arvore.montar_menu(None, _item(j.arvore, ("esboco", "Esboço1")))
    assert "Referências…" in [a.text() for a in mn.actions()]


def _item(arv, ch):
    it = QtWidgets.QTreeWidgetItem()
    from PySide6.QtCore import Qt
    it.setData(0, Qt.UserRole, ch)
    return it


def test_origem_apagada_mostra_o_erro_na_arvore(j, app):
    m = j.proj.sap
    novas = _converter_pela_tela(j, app)
    e = S.esboco_do_modelo(m)
    e["linhas"] = [ln for ln in e["linhas"] if ln["id"] != 2]
    j.arvore.carregar(m)
    dono = j.esb.esboco_nome
    conv = next(ln["id"] for ln in _convertidas(m) if ln["ref_linha"]["id"] == 2)
    assert f"L{conv}" in novas and ("linha", dono, conv) in j.arvore.chaves_erro
