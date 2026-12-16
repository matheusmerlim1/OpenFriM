"""Reforço na interface (pedido de 16/dez): no canto de dois perfis I o reforço "não aparecia" — o clique só valia
a 12 px do nó, escondido dentro dos perfis 3D, e sem prévia nada indicava o que ia sair. Agora: nó OU as duas
barras, prévia amarela a cada mudança, ✗ tira a prévia sem mudar nada, ✓ cria, editar pela árvore."""
import numpy as np
import pytest
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QComboBox, QLabel

from nucleo import cantos as K
from nucleo import esboco as S
from testes.test_chapas import app, j  # noqa: F401
from testes.test_soldagem_ui import _portico


def _vista(j, monkeypatch, nos=(), barras=()):
    """A vista devolve, clique a clique, o nó (alvo "nos") e a barra (alvo "barras") dados."""
    fila = {"nos": list(nos), "barras": list(barras)}
    monkeypatch.setattr(j, "entidade_na_tela", lambda x, y, alvo, tol_px=12.0: fila[alvo].pop(0) if fila[alvo]
                        else None)


def _previa(j):
    return j.vista.actors.get("previa_reforco")


def _abrir_no_canto(j, monkeypatch):
    m, (a, b, c), (f1, f2), _ = _portico(j)
    K.definir(m, S.esboco_do_modelo(m), b, "esquadria")           # canto em L tratado, como no pedido
    j.ac_reforco.trigger()
    return m, b, (f1, f2)


def test_duas_barras_mostram_previa_e_cancelar_tira(j, monkeypatch):
    m, b, (f1, f2) = _abrir_no_canto(j, monkeypatch)
    _vista(j, monkeypatch, barras=[f1, f2])
    assert j.esb.clique_solda(10, 10) and _previa(j) is None       # 1ª barra: falta a 2ª
    assert j.esb.clique_solda(10, 10)                               # 2ª: acha o nó do canto sozinho
    assert j.esb._fs["no"] == b and _previa(j) is not None
    j.esb.fechar_solda()                                            # ✗
    assert _previa(j) is None and not S.esboco_do_modelo(m).get("acessorios")


def test_no_e_duas_barras_dao_o_mesmo_e_cria(j, monkeypatch):
    m, b, (f1, f2) = _abrir_no_canto(j, monkeypatch)
    _vista(j, monkeypatch, nos=[b])
    j.esb.clique_solda(0, 0)
    pelo_no = dict(j.esb._fs)
    j.esb.fechar_solda()
    j.ac_reforco.trigger()
    _vista(j, monkeypatch, barras=[f2, f1])
    j.esb.clique_solda(0, 0)
    j.esb.clique_solda(0, 0)
    assert j.esb._fs["no"] == pelo_no["no"] and set(j.esb._fs["barras"]) == set(pelo_no["barras"])
    j.esb.aplicar_solda()                                           # ✓
    (a,) = S.esboco_do_modelo(m)["acessorios"]
    assert a["nome"] == "Reforço1" and _previa(j) is None and "acc_Reforço1" in j.vista.actors


def test_posicao_e_forma_mudam_a_previa(j, monkeypatch):
    m, b, (f1, f2) = _abrir_no_canto(j, monkeypatch)
    _vista(j, monkeypatch, nos=[b])
    j.esb.clique_solda(0, 0)
    y0 = _previa(j).GetBounds()[2:4]
    j.esb.pfs.definir("posicao", "cima")                            # pórtico no plano XZ: "cima" = +Y
    y1 = _previa(j).GetBounds()[2:4]
    assert y1[0] > y0[0] + 1 and y1[1] == pytest.approx(133 / 2, abs=0.5)
    assert not j.esb.pfs.campos["lado"].isEnabled() and not j.esb.pfs.campos["raio"].isEnabled()
    j.esb.pfs.definir("forma", "curva")
    assert j.esb.pfs.campos["raio"].isEnabled() and j.esb.pfs.campos["d3"].isEnabled()
    j.esb.pfs.definir("raio", 10.0)                                 # raio impossível: some a prévia, diz o motivo
    assert _previa(j) is None and "raio" in j.esb.pfs.lb_sel.text()
    j.esb.pfs.definir("raio", 300.0)
    assert _previa(j) is not None


def test_editar_pela_arvore_muda_d1(j, monkeypatch):
    m, b, (f1, f2) = _abrir_no_canto(j, monkeypatch)
    _vista(j, monkeypatch, nos=[b])
    j.esb.clique_solda(0, 0)
    j.esb.pfs.definir("forma", "poligonal")
    j.esb.aplicar_solda()
    j.arvore.carregar(m)
    it = j.arvore.item_de(("acessorio", "Reforço1"))
    assert it is not None
    textos = [a.text() for a in j.arvore.montar_menu(None, it).actions()]
    assert "Editar Reforço1…" in textos
    j._arvore_editar(("acessorio", "Reforço1"))                    # duplo clique
    assert j.esb.ferr_solda == "reforco" and j.esb.pfs.valores()["forma"] == "poligonal"
    assert _previa(j) is not None and "acc_Reforço1" not in j.vista.actors   # a prévia fica no lugar
    j.esb.pfs.definir("d1", 420.0)
    j.esb.aplicar_solda()
    (a,) = S.esboco_do_modelo(j.proj.sap)["acessorios"]
    assert a["d1"] == 420.0 and a["nome"] == "Reforço1" and a["forma"] == "poligonal"
    j._arvore_editar(("acessorio", "Reforço1"))
    j.esb.pfs.definir("d1", 100.0)
    j.esb.fechar_solda()                                            # ✗ na edição: nada muda
    assert S.esboco_do_modelo(j.proj.sap)["acessorios"][0]["d1"] == 420.0
    j._arvore_excluir(("acessorio", "Reforço1"))
    assert not S.esboco_do_modelo(j.proj.sap)["acessorios"]


def test_painel_do_reforco_sem_texto_cortado(j, monkeypatch):
    j.resize(1400, 800)
    j.show()
    _abrir_no_canto(j, monkeypatch)
    QApplication.processEvents()
    pfs = j.esb.pfs
    for w in pfs.grupo.findChildren(QLabel):
        if w.text():
            assert QFontMetrics(w.font()).boundingRect(0, 0, w.width(), 10000, 0x1000, w.text()).height() <= \
                w.height() + 1, w.text()
    for cb in pfs.findChildren(QComboBox):
        for i in range(cb.count()):
            larg = QFontMetrics(cb.font()).horizontalAdvance(cb.itemText(i)) + cb.iconSize().width() + 30
            assert larg <= cb.width(), (cb.itemText(i), cb.width())
    sa = pfs.parentWidget().parentWidget()
    assert pfs.width() <= sa.viewport().width() + 1
    assert not np.isnan(pfs.width())
