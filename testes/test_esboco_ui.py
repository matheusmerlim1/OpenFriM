"""Esboço na tela (como o SOLIDWORKS): plano, linha por clique e digitada, retângulo, encaixes, cota inteligente,
apagar, ✗ descarta, Membro estrutural dá perfil às linhas, painel direito some no esboço."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def _tela(j, p):
    ren = j.vista.renderer
    ren.SetWorldPoint(*p, 1.0)
    ren.WorldToDisplay()
    return ren.GetDisplayPoint()[:2]


@pytest.fixture()
def janela(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    j.vista.ren_win.SetSize(1000, 700)                # sem tela a vista nasce com 0 × 0 px
    yield j
    j.modificado = False
    j.close()


def test_portico_por_cliques_e_membro(janela):
    j = janela
    e = j.esb
    e.entrar(plano="Plano XZ (Y = 0)")
    assert e.ativo and not j._docks["Modelo"].isVisibleTo(j)
    assert not j.ac_direita.isChecked()                                      # painel direito escondido no esboço
    assert j.pilha.currentWidget() is e.pe and j.canto.modo == "esboco"
    cam = j.vista.camera
    assert np.allclose(np.cross(np.subtract(cam.position, cam.focal_point), [0, -1, 0]), 0, atol=1e-6)  # normal a XZ
    e.pe.sp_grade.setValue(500)
    for p in [(0, 0, 0), (40, 0, 3020), (6000, 0, 2900), (5980, 0, 0)]:      # grade 500 + H/V automática
        e.clique(*_tela(j, p))
    ls = j.proj.sap.esboco["linhas"]
    assert len(ls) == 3
    assert np.allclose(ls[0]["b"], [0, 0, 3000]) and np.allclose(ls[1]["b"], [6000, 0, 3000])
    assert np.allclose(ls[2]["b"], [6000, 0, 0])
    e.fim_cadeia()
    # ponto digitado: travessa a meia altura por comprimento/ângulo a partir de (0, 1500)
    e.pe.sp_u0.setValue(0)
    e.pe.sp_v0.setValue(1500)
    e.pe.rb_polar.setChecked(True)
    e.pe.sp_comp.setValue(6000)
    e.pe.sp_ang.setValue(0)
    e.inserir_digitado()                                                     # início = (u0, v0) do painel
    assert np.allclose(ls[3]["a"], [0, 0, 1500]) and np.allclose(ls[3]["b"], [6000, 0, 1500])
    # encaixe na interseção (travessa × montante desenhado agora)
    e.fim_cadeia()
    e.usar("linha")
    e.clique(*_tela(j, (3000, 0, 3000)))                                     # meio da viga
    e.clique(*_tela(j, (3004, 0, 1497)))                                     # na travessa (sobre a linha)
    assert np.allclose(ls[4]["a"], [3000, 0, 3000]) and np.allclose(ls[4]["b"], [3000, 0, 1500])
    # cota inteligente: montante passa a 1000 mm
    assert e.cotar(4, 1000.0)
    assert np.allclose(ls[4]["b"], [3000, 0, 2000])
    # selecionar + apagar
    e.usar("selecionar")
    e.clique(*_tela(j, (3000, 0, 2500)))
    assert e.sel == [4]
    assert e.apagar_selecionadas() == 1 and len(j.proj.sap.esboco["linhas"]) == 4
    e.sair(True)
    assert not e.ativo and j.ac_direita.isChecked() and j.canto.modo is None
    assert len(j.proj.sap.esboco["linhas"]) == 4 and not j.proj.sap.barras
    # Membro estrutural: pilares e viga W250, travessa W150
    e.abrir_membro("W250X32.7")
    assert j.pilha.currentWidget() is e.pmb
    for p in [(0, 0, 700), (3000, 0, 3000), (6000, 0, 700)]:
        j._clique_tela(type("C", (), {"GetEventPosition": lambda s, q=_tela(j, p): q})(), None)
    assert len(e.sel) == 3
    r = e.aplicar_membro()
    assert len(r["novas"]) == 3 and not e.membro
    e.abrir_membro("W150X22.5")
    e._membro_sel([k for k, ln in enumerate(j.proj.sap.esboco["linhas"]) if not ln["perfil"]])
    e.aplicar_membro()
    m = j.proj.sap
    assert len(m.barras) == 6                                                # travessa partiu os 2 pilares
    assert sorted({b["secao"] for b in m.barras.values()}) == ["W150X22.5", "W250X32.7"]
    # trocar o perfil da viga depois
    viga = next(k for k, ln in enumerate(m.esboco["linhas"]) if ln["a"][2] == 3000 == ln["b"][2])
    e.abrir_membro("W310X38.7")
    e._membro_sel([viga])
    assert len(e.aplicar_membro()["trocadas"]) == 1


def test_retangulo_plano_novo_e_cancelar(janela):
    j = janela
    e = j.esb
    e.entrar()
    p = e.novo_plano(S.plano_deslocado(S.plano_base("XY"), 3000, "Topo"))
    assert e.plano.nome == "Topo" and e.pe.cb_plano.currentText() == "Topo"
    e.usar("retangulo")
    e.pe.rb_delta.setChecked(True)
    e.pe.sp_u0.setValue(0)
    e.pe.sp_v0.setValue(0)
    e.pe.sp_du.setValue(6000)
    e.pe.sp_dv.setValue(4000)
    e.inserir_digitado()
    ls = j.proj.sap.esboco["linhas"]
    assert len(ls) == 4 and all(abs(p.distancia(ln["a"])) < 1e-9 for ln in ls)
    assert all(ln["a"][2] == 3000 for ln in ls)
    e.sair(False)                                                            # ✗: descarta linhas e plano
    assert not j.proj.sap.esboco["linhas"] and not j.proj.sap.esboco["planos"]


def test_painel_direito_botao(janela):
    j = janela
    j.ac_direita.setChecked(False)
    assert all(not j._docks[n].isVisibleTo(j) for n in ("Modelo", "Barra selecionada"))
    j.ac_direita.setChecked(True)
    assert j._docks["Modelo"].isVisibleTo(j)


def test_painel_modelo_pode_ficar_estreito(app):
    """Regressão (08/dez): a aba Combinações travava o painel da direita em ~700 px."""
    from interface.editor import EditorModelo
    assert EditorModelo().minimumSizeHint().width() < 300
