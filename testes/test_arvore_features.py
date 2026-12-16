"""Árvore como o FeatureManager (16/dez): tudo que o usuário cria aparece nela e abre a edição com os valores atuais
por duplo clique ou botão direito → Editar — acessórios (tampa, reforço, solda), recursos da chapa (corte, furo,
chanfro), áreas, cargas pontuais/de área — e a chapa deixa escolher o esboço em "De"."""
import numpy as np
from PySide6.QtGui import QFontMetrics

from nucleo import acessorios as ACC
from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo.esboco_modelo import esbocos as ES
from testes.test_chapas import XY, app, j  # noqa: F401
from testes.test_soldagem_ui import _portico

XZ = "Plano XZ (Y = 0)"


def _ret(m, plano, P):
    e = S.esboco_do_modelo(m)
    nome = ES.novo(e, plano)
    for k in range(4):
        a, b = P[k], P[(k + 1) % 4]
        S.adicionar_linha(m, np.array(a, float), np.array(b, float), plano)
    ES.marcar(e, nome, plano)
    return nome


def test_chapa_escolhe_o_esboco_em_de(j):
    m = j.proj.sap
    e1 = _ret(m, XY, [(0, 0, 0), (1000, 0, 0), (1000, 500, 0), (0, 500, 0)])
    j.esb.abrir_chapa(esboco=e1)
    pc = j.esb.pch
    assert pc.esboco() == e1                                            # um esboço só: já vem escolhido
    j.esb.fechar_chapa()
    e2 = _ret(m, XZ, [(0, 0, 0), (800, 0, 0), (800, 0, 300), (0, 0, 300)])
    j.esb.abrir_chapa(esboco=e1)
    assert pc.cb_esboco.isEnabled() and [pc.cb_esboco.itemText(k) for k in range(pc.cb_esboco.count())] == [e1, e2, "Barras clicadas"]
    fm = QFontMetrics(pc.cb_esboco.font())
    assert pc.cb_esboco.sizeHint().width() >= fm.horizontalAdvance(e2) + 20   # texto da caixa não corta
    assert pc.escolher_esboco(e2) and pc.esboco() == e2                 # trocar recarrega os contornos
    assert pc.lista.count() == 1 and "0.240 m²" in pc.lista.item(0).text()
    j.canto._ok()
    c = CH.lista(m.esboco)[0]
    assert c["esboco"] == e2
    a = m.areas[CH.reconstruir(m, c["nome"])[c["nome"]][0]]
    assert np.allclose([m.juntas[n][1] for n in a["nos"]], 0.0)       # casca no plano XZ (y = 0)
    j._arvore_editar(("chapa", c["nome"]))                              # editar: o esboço dela vem escolhido
    assert pc.esboco() == e2
    j.esb.fechar_chapa()


def test_acessorio_na_arvore_duplo_clique_edita(j):
    m, (a, b, c), (f1, f2), _ = _portico(j)
    e = S.esboco_do_modelo(m)
    ACC.tampa(m, e, f2, "j", 8.0)
    ACC.solda(m, e, b, [f1, f2], 5.0)
    j.arvore.carregar(m)
    it = j.arvore.item_de(("acessorio", "Tampa1"))
    assert it is not None and "8 mm" in it.text(0) and j.arvore.item_de(("acessorio", "Solda1")) is not None
    j.arvore.itemDoubleClicked.emit(it, 0)
    assert j.esb.ferr_solda == "tampa" and j.esb.pfs.valores()["espessura"] == 8.0
    j.esb.pfs.definir("espessura", 12.0)
    j.esb.aplicar_solda()
    assert [(x["nome"], x.get("espessura")) for x in ACC.lista(e)] == [("Tampa1", 12.0), ("Solda1", None)]
    mn = j.arvore.montar_menu(None, j.arvore.item_de(("acessorio", "Solda1")))
    acoes = {x.text(): x for x in mn.actions()}
    acoes["Editar Solda1…"].trigger()
    assert j.esb.ferr_solda == "solda" and j.esb.pfs.valores()["perna"] == 5.0
    j.esb.fechar_solda()
    j.arvore.carregar(m)
    {x.text(): x for x in j.arvore.montar_menu(None, j.arvore.item_de(("acessorio", "Solda1"))).actions()}[
        "Excluir Solda1 (Del)"].trigger()
    assert [x["nome"] for x in ACC.lista(e)] == ["Tampa1"]


def test_recursos_da_chapa_e_cargas_na_arvore(j):
    m = j.proj.sap
    nome = _ret(m, XY, [(0, 0, 0), (1000, 0, 0), (1000, 500, 0), (0, 500, 0)])
    c = CH.nova(m.esboco, nome, 10.0, "A36")
    c["furos_assist"] = [[200.0, 200.0, 0.0, 22.0]]
    CH.reconstruir(m)
    j.arvore.carregar(m)
    it = j.arvore.item_de(("recurso_chapa", c["nome"], "furos_assist", 0))
    assert it is not None and "Ø22" in it.text(0) and it.parent().data(0, 0x0100) == ("chapa", c["nome"])
    j.arvore.itemDoubleClicked.emit(it, 0)
    assert j.esb.chapa_pm and "editar " + c["nome"] in j.esb.pch.lb_titulo.text()
    j.esb.fechar_chapa()
    j._arvore_excluir(("recurso_chapa", c["nome"], "furos_assist", 0))
    assert CH.lista(m.esboco)[0]["furos_assist"] == []
    j.desfazer()
    assert len(CH.lista(j.proj.sap.esboco)[0]["furos_assist"]) == 1
