"""Cota do campo em foco (pedido de 22/dez: "cliquei no comprimento que é 800, ele mostrar onde fica esse 800 — a
cota só aparece enquanto a caixa de texto está selecionada"): geometria de cada medida da Treliça/Torre/Andaime com
as fórmulas do gerador, o ator da cota entra no foco, sai ao trocar de caixa, acompanha o valor e não mexe na câmera.
Offscreen não há pixels: confere a geometria (pontos 3D e texto)."""
import numpy as np
import pytest

from interface import cota_campo as CC
from interface.esboco import cotas_trelica as CT
from nucleo import esboco as S
from nucleo import trelica3d as T3
from testes.test_chapas import app, j  # noqa: F401


# ---- geometria (sem Qt) ----------------------------------------------------------------------------------------------
def test_painel_e_o_primeiro_painel_do_primeiro_banzo():
    v = {**T3.PADRAO, "tubos": 3, "painel": 800.0, "b0": 600.0, "h0": 600.0}
    g = CT.cota_trelica("painel", v, (0, 0, 0), (8000, 0, 0))
    assert np.linalg.norm(g["p2"] - g["p1"]) == pytest.approx(800.0)
    assert g["p2"][0] - g["p1"][0] == pytest.approx(800.0)
    assert g["texto"] == "800"
    g = CT.cota_trelica("painel", {**v, "painel": 790.0}, (0, 0, 0), (8000, 0, 0))   # 10 painéis de 800
    assert g["texto"] == "800 ≈ 790"


def test_altura_largura_e_planta():
    v = {**T3.PADRAO, "tubos": 4, "painel": 1000.0, "b0": 500.0, "h0": 700.0, "planta_n": 3}
    h = CT.cota_trelica("h0", v, (0, 0, 0), (6000, 0, 0))
    assert h["p2"] - h["p1"] == pytest.approx([0, 0, 700])
    b = CT.cota_trelica("b0", v, (0, 0, 0), (6000, 0, 0))
    assert np.linalg.norm(b["p2"] - b["p1"]) == pytest.approx(500.0) and abs(b["p2"][2] - b["p1"][2]) < 1e-9
    p = CT.cota_trelica("planta_n", v, (0, 0, 0), (6000, 0, 0))
    assert np.linalg.norm(p["p2"] - p["p1"]) == pytest.approx(3000.0) and p["texto"].startswith("3 ×")
    assert CT.cota_trelica("b0", {**v, "tubos": 2}, (0, 0, 0), (6000, 0, 0)) is None   # plana: sem largura
    assert CT.cota_trelica("recuo0", v, (0, 0, 0), (6000, 0, 0)) is None               # recuo 0: nada a mostrar


def test_torre_e_andaime():
    ret = [np.array(p, float) for p in ((0, 0, 0), (2500, 0, 0), (2500, 1200, 0), (0, 1200, 0))]
    g = CT.cota_torre("painel", {"altura": 6000.0, "painel": 2000.0}, ret)
    assert g["p2"] - g["p1"] == pytest.approx([0, 0, 2000])
    g = CT.cota_andaime("vao_l", {"altura": 4000.0, "nivel": 2000.0, "vao_l": 700.0}, ret)
    assert np.linalg.norm(g["p2"] - g["p1"]) == pytest.approx(600.0)                # 1200 em 2 vãos iguais
    g = CT.cota_andaime("nivel", {"altura": 4000.0, "nivel": 2000.0}, ret)
    assert g["p2"] - g["p1"] == pytest.approx([0, 0, 2000])


def test_linhas_da_cota_tem_chamadas_linha_e_setas():
    g = {"p1": (0, 0, 0), "p2": (800, 0, 0), "dir": (0, 0, 1), "off": 200.0, "texto": "800"}
    P = CC.linhas_da_cota(g)
    assert P.shape == (14, 3)                                  # 2 chamadas + linha + 2 × 2 traços de seta
    assert P[4] == pytest.approx([0, 0, 200]) and P[5] == pytest.approx([800, 0, 200])


# ---- interface -------------------------------------------------------------------------------------------------------
def _trelica_aberta(j):
    e = S.esboco_do_modelo(j.proj.sap)
    ln = S.nova_linha(e, (0, 0, 0), (8000, 0, 0))
    j.esb.iniciar_solda("trelica")
    j.esb._fs = {"linhas": [ln["id"]]}
    j.esb.pfs.definir("painel", 800.0)
    j.desenhar()
    return j.esb.pfs.campos


def _atores(pl):
    """Nomes dos atores da vista (o texto do pyvista ganha "-labels"; a linha vai para a camada de cima)."""
    nomes = {k.removesuffix("-labels") for k in pl.actors}
    return nomes | ({CC.NOME} if getattr(pl, "_ofm_cota_ator", None) is not None else set())


def test_foco_mostra_troca_tira_e_acompanha_o_valor(app, j):  # noqa: F811
    cs = _trelica_aberta(j)
    pl = j.vista
    cam = pl.camera_position
    G = CC.gerente()
    G.foco(None, cs["painel"].lineEdit())                       # foco na caixa interna do spin
    assert G.campo is cs["painel"] and CC.NOME in _atores(pl) and CC.NOME + "_txt" in _atores(pl)
    assert np.linalg.norm(G.geo["p2"] - G.geo["p1"]) == pytest.approx(800.0) and G.geo["texto"] == "800"
    assert pl.camera_position == cam
    cs["painel"].setValue(1000.0)                               # muda o valor: a cota acompanha
    app.processEvents()
    assert np.linalg.norm(G.geo["p2"] - G.geo["p1"]) == pytest.approx(1000.0)
    G.digitando(cs["painel"], "2000")                           # digitando (antes do Enter)
    G.mostrar(2000.0)
    assert G.geo["texto"] == "2000"
    j.desenhar()                                                # redesenho completo: a cota volta
    assert CC.NOME + "_txt" in _atores(pl)
    G.foco(cs["painel"], cs["h0"])                              # outra caixa: troca para a altura
    assert G.campo is cs["h0"] and G.geo["p2"] - G.geo["p1"] == pytest.approx([0, 0, 600.0])
    G.foco(cs["h0"], cs["padrao"])                              # caixa sem cota: some
    assert G.campo is None and CC.NOME not in _atores(pl) and CC.NOME + "_txt" not in _atores(pl)
    assert pl.camera_position == cam
    assert len(j.proj.sap.barras) == 0                          # só visual: o modelo não muda


def test_campos_registrados_da_trelica(j):  # noqa: F811
    cs = _trelica_aberta(j)
    for k in ("painel", "h0", "b0", "planta_n", "e_banzo"):
        assert getattr(cs[k], "_ofm_cota", None) is not None, k
    assert getattr(cs["padrao"], "_ofm_cota", None) is None
