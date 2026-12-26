"""Esboço como no SOLIDWORKS — cotas (09/dez): cota desenhada como no SOLIDWORKS, clique arrasta, duplo clique
modifica, Del apaga, caixa Modificar (legível no tema escuro) e detalhes como nos prints. r43: saiu de
test_esboco_plano_ui.py (392 linhas), sem mudar os testes; fixtures e ajudantes vêm de lá."""
import numpy as np
import pytest

from testes.test_esboco_plano_ui import QtWidgets, XY, XZ, YZ, S, R, _tela, app, j  # noqa: F401


def _com_cota(j):  # noqa: F811
    m = j.proj.sap
    e = j.esb
    pxz = S.plano_base("XZ")
    S.adicionar_linha(m, pxz.para_3d((0, 0)), pxz.para_3d((0, 1270)), plano=XZ)
    e.entrar(plano=XZ, ferramenta="selecionar")
    ref = f"L{e.linhas[0]['id']}"
    R.adicionar_relacao(m, "vertical", [ref])
    R.adicionar_cota(m, "comprimento", [ref], 1270, pos=pxz.para_3d((-300, 635)))
    e.normal_a()
    j.desenhar()
    return m, e


def test_cota_desenhada_como_no_solidworks(j):  # noqa: F811
    """Regressão (09/dez): a cota era só o número numa caixa amarela. Agora: valor preto sem caixa, girado com a
    linha, setas cheias e linhas de chamada; nada de rótulo azul de comprimento ao lado das linhas."""
    from vtkmodules.vtkRenderingCore import vtkTextActor
    m, e = _com_cota(j)
    textos = [a for a in j.vista.renderer.actors.values() if isinstance(a, vtkTextActor)]
    cota = [a for a in textos if a.GetInput() == "1270"]
    assert len(cota) == 1
    tp = cota[0].GetTextProperty()
    assert tp.GetOrientation() == pytest.approx(90) and tp.GetColor() == (0.0, 0.0, 0.0)
    assert tp.GetBackgroundOpacity() == 0.0 and tp.GetFrame() == 0
    assert e._cotas_tela and e._cotas_tela[0][0] == 0
    assert j._sb_estado.text() == "Totalmente definido" and "Plano XZ" in j._sb_edit.text()   # barra de status
    e.sair(True)
    assert not j._sb_estado.isVisible()


def test_cota_clique_arrasta_duplo_clique_modifica_del_apaga(j, monkeypatch):  # noqa: F811
    m, e = _com_cota(j)
    k, q3, _ = e._cotas_tela[0]
    x, y = _tela(j, q3)
    assert e.cota_na_tela(x + 3, y - 2) == 0 and e.cota_na_tela(x + 200, y) is None
    e.clique(x, y)                                                               # clique no valor: seleciona
    assert e.cota_sel == 0 and e.arrasto["cota"] == 0
    x2, y2 = _tela(j, (-600, 0, 900))
    e.mover(x2, y2)                                                              # arrasta: a cota vai junto
    e.soltar(x2, y2)
    assert np.allclose(m.esboco["cotas"][0]["pos"], (-600, 0, 900), atol=1.0) and e.arrasto is None
    j.desenhar()
    k, q3, _ = e._cotas_tela[0]
    x, y = _tela(j, q3)
    monkeypatch.setattr(e, "_pedir_valor", lambda t, v, un=" mm": (2000.0, True))
    assert e.duplo_clique(x, y)                                                  # duplo clique: caixa Modificar
    assert m.esboco["cotas"][0]["valor"] == 2000 and np.allclose(m.esboco["cotas"][0]["pos"], (-600, 0, 900), atol=1)
    assert np.linalg.norm(e.linhas[0]["b"] - e.linhas[0]["a"]) == pytest.approx(2000, abs=1e-3)
    e.cota_sel = 0
    assert e.apagar_selecionadas() == 1 and not m.esboco["cotas"]               # Del apaga a cota
    e.sair(True)


def test_caixa_modificar(app):  # noqa: F811
    from interface.esboco_dialogos import DialogoModificar
    d = DialogoModificar(None, "Comprimento", 127.0)
    assert d.valor() == 127.0
    d.sp.setValue(130.5)
    d.bt_volta.click()                                                           # ↺ volta ao valor de antes
    assert d.valor() == 127.0
    d.sp.setValue(48.26)
    assert d.valor() == pytest.approx(48.26)


def test_detalhes_como_nos_prints_do_solidworks(j):  # noqa: F811
    """Ajustes vindos dos prints do SOLIDWORKS 2023 (ferramentas/sw_referencia.py, 09/dez)."""
    from nucleo import arvore_modelo as A
    from interface.esboco_ui import COR_LINHA, COR_SEL
    m = j.proj.sap
    pxz = S.plano_base("XZ")
    S.adicionar_linha(m, pxz.para_3d((0, 0)), pxz.para_3d((1500, 0)), plano=XZ)
    # 1) árvore: planos antes da Origem; esboço subdefinido com "(-)"
    j.arvore.carregar(m)
    topo = [j.arvore.topLevelItem(k).text(0) for k in range(j.arvore.topLevelItemCount())]
    k_origem = topo.index("Origem")
    assert all(any(t.endswith(p) or p in t for t in topo[:k_origem]) for p in (XY, XZ, YZ))
    assert j.arvore.item_de(("plano", XZ)).text(0).startswith("(-) ")
    ref = f"L{m.esboco['linhas'][0]['id']}"
    R.adicionar_relacao(m, "horizontal", [ref])
    R.adicionar_cota(m, "comprimento", [ref], 1500)
    j.arvore.carregar(m)
    assert j.arvore.item_de(("plano", XZ)).text(0).startswith(XZ)                # totalmente definido: sem prefixo
    assert A.prefixo_definicao({"linhas": [0]}, {"linhas": {0: "conf"}, "arcos": {}, "pontos": {}}) == "(+) "
    # 2) cores: subdefinida azul puro, selecionada laranja (16/dez: o azul-claro sumia sobre a linha azul)
    assert COR_LINHA == "#0000ff" and COR_SEL == "#c66900"
    # 3) Esboço sem plano: PropertyManager "Editar esboço" com a mensagem amarela e os planos
    j.ac_esboco.trigger()
    pep = j.esb.pep
    assert j.pilha.currentWidget() is pep and "Selecione um plano" in pep.lb_msg.text()
    assert [pep.lista.item(k).text() for k in range(pep.lista.count())][-1] == S.ESBOCO_3D
    assert "Selecione um plano" in j.statusBar().currentMessage()
    pep.passou.emit(YZ)
    assert j.esb.plano_sob == YZ
    pep.lista.itemClicked.emit(pep.lista.item(1))                                # clique no plano da lista
    assert j.esb.ativo and j.esb.plano.nome == pep.lista.item(1).text()
    # 4) ajuda da ferramenta à esquerda na barra de status; nome da vista embaixo à esquerda
    j.esb.usar("linha")
    assert "clique no início" in j.statusBar().currentMessage()
    assert j.nome_vista() == "*Normal a"
    j.esb.sair(True)
    assert j.nome_vista() == "*Isométrica"
    j.esb.iniciar()
    pep.cancelar.emit()
    assert not j.esb.escolhendo and j.pilha.currentIndex() == 0


def test_caixa_modificar_legivel_no_tema_escuro(app, tmp_path):  # noqa: F811
    """Regressão (09/dez, print do usuário): no tema escuro o título e o "mm" saíam brancos sobre o fundo claro."""
    from PySide6.QtGui import QColor
    from interface.app import aplicar_estilo
    from interface.esboco_dialogos import DialogoModificar
    aplicar_estilo(app)
    d = DialogoModificar(None, "Comprimento", 4800.0)
    d.show()
    QtWidgets.QApplication.processEvents()
    img = d.grab().toImage()
    d.close()

    def lum(c: QColor):
        return 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
    fundo = lum(img.pixelColor(2, img.height() // 2))
    lb = d.findChild(QtWidgets.QLabel, "titulo")
    r = lb.geometry()
    escuros = [lum(img.pixelColor(x, y)) for x in range(r.left(), r.right()) for y in range(r.top(), r.bottom())]
    assert fundo > 200 and min(escuros) < 90                                 # texto escuro sobre a caixa clara
    sp = d.sp
    assert lum(sp.palette().color(sp.foregroundRole())) < 90 or "color: #000000" in d.styleSheet()
