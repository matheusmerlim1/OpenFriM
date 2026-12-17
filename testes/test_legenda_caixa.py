"""Legendas de caixa (cor por perfil, faixas da razão) arrastáveis na vista — pedido de 17/dez: a legenda de
perfis ficava na frente do modelo e não dava para tirar."""
from __future__ import annotations
import pytest
from testes.test_simulacoes import app, j  # noqa: F401
from interface.janela import legenda_caixa as LC
from interface.janela.constantes import FAIXAS_AISC


def _iren(j):
    import vtk                                     # vista fora da tela não tem mouse: interactor próprio no teste
    iren = vtk.vtkRenderWindowInteractor()
    iren.SetRenderWindow(j.vista.ren_win)
    return iren


def test_posicao_guardar_esquecer(j):
    LC.esquecer(j.cfg)
    assert LC.posicao(j.cfg, "legenda_secoes") is None
    LC.guardar(j.cfg, "legenda_secoes", 0.02, 1.7)               # fora da vista: limitado
    assert LC.posicao(j.cfg, "legenda_secoes") == pytest.approx((0.02, 0.95))
    j.cfg.setValue("grafico/legenda_razao_pos", "lixo")
    assert LC.posicao(j.cfg, "legenda_razao") is None
    LC.esquecer(j.cfg)
    assert LC.posicao(j.cfg, "legenda_secoes") is None


def test_legenda_de_perfis_arrasta_e_guarda(j):
    LC.esquecer(j.cfg)
    j.novo("viga")
    j.desenhar()
    leg = LC.legenda_caixa(j, j.vista, [["A", "red"], ["B", "blue"]], "line", (0.2, 0.09), "legenda_secoes",
                           interactor=_iren(j))
    w = j._w_caixas["legenda_secoes"]
    assert w.GetEnabled() and not w.GetSelectable()
    rep = w.GetRepresentation()
    assert rep.GetPosition() == pytest.approx(leg.GetPosition())
    rep.SetPosition(0.03, 0.6)                                   # arrastou
    w.InvokeEvent("InteractionEvent")
    assert leg.GetPosition() == pytest.approx((0.03, 0.6))
    w.InvokeEvent("EndInteractionEvent")                          # soltou: fica salvo
    assert LC.posicao(j.cfg, "legenda_secoes") == pytest.approx((0.03, 0.6))
    leg2 = LC.legenda_caixa(j, j.vista, [["A", "red"]], "line", (0.2, 0.045), "legenda_secoes")
    assert leg2.GetPosition() == pytest.approx((0.03, 0.6))       # redesenho reusa a posição
    j._soltar_legenda()                                           # redesenho desliga os widgets
    assert j._w_caixas == {}
    j.mover_legenda(None, redesenhar=False)                       # "legenda padrão" vale para as caixas
    assert LC.posicao(j.cfg, "legenda_secoes") is None


def test_legenda_da_razao_arrastavel(j):
    LC.esquecer(j.cfg)
    j.novo("viga")
    j.desenhar()
    leg = LC.legenda_caixa(j, j.vista, [[t, c] for _, c, t in FAIXAS_AISC], "rectangle", (0.14, 0.2),
                           "legenda_razao", interactor=_iren(j))
    w = j._w_caixas["legenda_razao"]
    w.GetRepresentation().SetPosition(0.1, 0.1)
    w.InvokeEvent("EndInteractionEvent")
    assert LC.posicao(j.cfg, "legenda_razao") == pytest.approx((0.1, 0.1))
    assert leg.GetPosition() == pytest.approx((0.1, 0.1))
    LC.esquecer(j.cfg)


def test_desenho_do_modelo_usa_a_legenda_salva(j):
    """O desenho real (Modelo, cor por perfil) passa pela legenda de caixa: posição salva aplicada."""
    LC.esquecer(j.cfg)
    j.novo("viga")
    LC.guardar(j.cfg, "legenda_secoes", 0.04, 0.7)
    j.cb_vista.setCurrentText("Modelo (seções)")
    j.desenhar()
    import vtk
    vp = j.vista.renderer.GetViewProps()
    caixas = [a for a in (vp.GetItemAsObject(i) for i in range(vp.GetNumberOfItems()))
              if isinstance(a, vtk.vtkLegendBoxActor)]
    assert caixas and caixas[0].GetPosition() == pytest.approx((0.04, 0.7))
    LC.esquecer(j.cfg)
