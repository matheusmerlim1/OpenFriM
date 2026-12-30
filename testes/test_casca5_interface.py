"""Casca-5: grupo "Análise inteligente" de Configurar cascas… — modo Inteligente no combo da faixa, ✓ Aplicar grava
o modo / limite / geometria (padrões não gravam nada no arquivo), "+ Barras escolhidas" passa ao modo Escolher partes
e "Mostrar o que vira casca" realça na vista as barras e os nós que viram casca antes de rodar."""
import pytest

from nucleo import casca_config as CC
from nucleo import casca_inteligente as CI
from nucleo import casca_ligacoes as CL
from testes.test_casca4_interface import app  # noqa: F401


@pytest.fixture()
def j(app, tmp_path):  # noqa: F811
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes.portico_u_casca5 import portico_u
    j = Janela(fora_da_tela=True)
    pj = Projeto.novo(tmp_path)
    pj.sap, j.n, j.fs = portico_u()
    j._carregar(pj)
    yield j
    j.modificado = False
    j.close()


def _dialogo(j):
    from interface.janela.casca_ribbon import abrir_config
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("inteligente"))
    assert CC.modelo(j.proj.sap) == "inteligente" and CC.em_cascas(j.proj.sap)
    return abrir_config(j)


def test_aplicar_grava_so_o_que_difere_do_padrao(j):
    d = _dialogo(j)
    d.aplicar()
    v = j.proj.sap.verificacao or {}
    assert not any(k in v for k in (CI.K_MODO, CI.K_LIM, CI.K_ITER, CL.K_REAL))
    g = d.intel
    g.cb_modo.setCurrentIndex(g.cb_modo.findData("barra"))
    g.sp_lim.setValue(0.6)
    g.cb_geo.setCurrentIndex(g.cb_geo.findData("rigida"))
    d.aplicar()
    c = CI.config(j.proj.sap)
    assert c["modo"] == "barra" and c["limite"] == pytest.approx(0.6) and not CL.ativo(j.proj.sap)
    assert CI.so_barras(j.proj.sap) and not CC.em_cascas(j.proj.sap)


def test_escolher_barras_e_mostrar(j):
    d = _dialogo(j)
    g = d.intel
    viga = j.fs[5]
    d.ctrl._ids = lambda tipo: [viga] if tipo == "barras" else []
    assert g.escolher("barras") == 1
    c = CI.config(j.proj.sap)
    assert c["modo"] == "manual" and str(viga) in c["partes"]["barras"]
    barras, nos = g.mostrar()
    assert barras == {viga} and j.destaque[2] == (viga,)
    g.limpar()
    assert not CI.config(j.proj.sap)["partes"]
    g.cb_modo.setCurrentIndex(g.cb_modo.findData("auto"))
    d.aplicar()
    barras, nos = g.mostrar()
    assert {j.n[2], j.n[3]} <= nos                              # cantos do pórtico viram ligação em casca
    assert "Viram casca" in d.lb_info.text()
