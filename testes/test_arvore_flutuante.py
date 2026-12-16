"""Árvore flutuante (flyout FeatureManager do SOLIDWORKS, 16/dez): com PM aberto aparece no canto superior esquerdo
da vista, recolhível; Ocultar/Mostrar esboço e perfil; clicar num item vira referência no PM; fechar o PM a esconde."""
import numpy as np
from PySide6.QtGui import QFontMetrics

from nucleo import chapas as CH
from nucleo import esboco as S
from nucleo.arvore_modelo import chave_membro
from testes.test_arvore_features import XZ, _ret
from testes.test_chapas import XY, app, j  # noqa: F401
from testes.test_soldagem_ui import _portico


def _visivel(j):
    return not j.arvore_flutuante().isHidden()


def test_aparece_com_pm_some_ao_fechar_e_recolhe(j):
    m, _, (f1, f2), _ = _portico(j)
    assert not _visivel(j)
    j.esb.abrir_membro()
    af = j.arvore_flutuante()
    assert _visivel(j) and af.parentWidget() is j.vista and af.x() < 20 and af.y() < 20
    assert af.arvore.item_de(("membro",) + chave_membro(m, f1)) is not None     # mesmo conteúdo da principal
    fm = QFontMetrics(af.bt.font())
    assert af.bt.sizeHint().width() >= fm.horizontalAdvance(af.bt.text())         # título inteiro
    h = af.height()
    af.bt.click()                                                                  # recolhe
    assert af.arvore.isHidden() and af.height() < h
    af.bt.click()
    j.esb.fechar_membro()
    assert not _visivel(j)
    j.ac_canto.trigger()                                                           # canto (sem PM) também mostra
    assert _visivel(j)
    j.esb.sair_canto()
    assert not _visivel(j)


def test_ocultar_e_mostrar_esboco_e_perfil(j):
    m, _, (f1, f2), _ = _portico(j)
    nome = _ret(m, XY, [(0, 0, 0), (500, 0, 0), (500, 300, 0), (0, 300, 0)])
    j.esb.abrir_membro()
    af = j.arvore_flutuante()
    ch = ("membro",) + chave_membro(m, f1)
    acoes = {a.text(): a for a in af.arvore.montar_menu(None, af.arvore.item_de(ch)).actions()}
    acoes["Ocultar"].trigger()
    assert {f1, f2} <= j.barras_ocultas()
    acoes = {a.text(): a for a in af.arvore.montar_menu(None, af.arvore.item_de(ch)).actions()}
    acoes["Mostrar"].trigger()
    assert not j.barras_ocultas()
    j.esb.fechar_membro()
    j.ck_perfis.setChecked(True)
    assert j.alternar_oculto(("esboco", nome)) and j.esbocos_ocultos() == {nome}
    j.desenhar()                                                                  # sem erro com o esboço oculto
    assert not j.alternar_oculto(("esboco", nome))


def test_clicar_no_item_vira_referencia(j):
    m = j.proj.sap
    e1 = _ret(m, XY, [(0, 0, 0), (1000, 0, 0), (1000, 500, 0), (0, 500, 0)])
    e2 = _ret(m, XZ, [(0, 0, 0), (800, 0, 0), (800, 0, 300), (0, 0, 300)])
    j.esb.abrir_chapa(esboco=e1)
    af = j.arvore_flutuante()
    it = af.arvore.item_de(("esboco", e2))
    af.arvore.itemClicked.emit(it, 0)                                             # Chapa: o "De" vira o Esboço2
    assert j.esb.pch.esboco() == e2
    j.esb.fechar_chapa()
    j._arvore_editar(("esboco", e1))                                              # editando o Esboço1
    n0 = len(S.esboco_do_modelo(m)["linhas"])
    lid = next(ln["id"] for ln in S.esboco_do_modelo(m)["linhas"] if ln.get("esboco") == e2 and ln["a"][2] == 300
               and ln["b"][2] == 300)
    af.arvore.carregar(m)
    assert j.esb.referencia_da_arvore(("linha", e2, lid)) == "converteu"        # linha de outro esboço: construção
    novas = S.esboco_do_modelo(m)["linhas"][n0:]
    assert len(novas) == 1 and novas[0]["construcao"] and novas[0]["esboco"] == e1
    assert np.allclose(novas[0]["a"], [800, 0, 0]) and np.allclose(novas[0]["b"], [0, 0, 0])   # projetada no XY
    j.esb.sair(True)
    assert not CH.lista(m.esboco)
