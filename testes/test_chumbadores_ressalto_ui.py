"""Ligação do chumbador na interface (21/dez): janela com Ligação (placa de base / ressalto de concreto), quantidade
da placa (atalho para a grade e total), quantidade e raio do ressalto, dimensões do ressalto e laje, textos sem
corte; painel Fixação com o resumo do ressalto e, depois da análise, o Analisar chumbador e o rótulo 3D."""
import os
from pathlib import Path

import pytest

from nucleo import chumbadores as CH
from nucleo import modelador as M
from testes.test_chumbadores_ui import _sem_corte

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    pes = [M.adicionar_no(m, x, 0, 0) for x in (0, 4000)]
    topo = [M.adicionar_no(m, x, 0, 3000) for x in (0, 4000)]
    for a, b in zip(pes, topo):
        M.adicionar_barra(m, a, b, "T")
    M.adicionar_barra(m, topo[0], topo[1], "T")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", topo[0], (3e3, 0, 2e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    m.arquivo = str(tmp_path / "portico.$2k")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto(Path(m.arquivo), tmp_path / "trab", m))
    j.logs = []
    j.log = lambda t: j.logs.append(t)
    j.pes = pes
    yield j
    j.modificado = False
    j.close()


def test_janela_placa_quantidade_e_ressalto(j):
    from interface.chumbador_ui import DialogoChumbador
    dlg = DialogoChumbador(j, None)
    _sem_corte(dlg)
    assert dlg.cb_lig.currentData() == "placa" and dlg.cb_qtd.isVisibleTo(dlg) and not dlg.sp_bx.isVisibleTo(dlg)
    assert dlg.cb_qtd.currentData() == 4 and dlg.lb_total.text() == "= 4 chumbadores"
    dlg.cb_qtd.setCurrentIndex(dlg.cb_qtd.findData(6))                    # atalho: 6 → 2 × 3
    assert (dlg.sp_linhas.value(), dlg.sp_colunas.value()) == (2, 3) and "6 chumbadores" in dlg.lb_total.text()
    assert CH.n_chumbadores(CH.normalizar(dlg.valores())) == 6
    dlg.cb_lig.setCurrentIndex(dlg.cb_lig.findData("ressalto"))
    _sem_corte(dlg)
    assert dlg.cb_tipo.currentData() == "pre"                            # concretado junto com o ressalto
    assert dlg.sp_bx.isVisibleTo(dlg) and dlg.cb_n.isVisibleTo(dlg) and not dlg.sp_sx.isVisibleTo(dlg)
    assert not dlg.sp_borda.isVisibleTo(dlg) and not dlg.ck_graute.isVisibleTo(dlg)
    dlg.cb_n.setCurrentIndex(dlg.cb_n.findData(3))
    dlg.ck_nauto.setChecked(True)
    assert not dlg.cb_n.isEnabled()
    v = CH.normalizar(dlg.valores())
    assert (v["ligacao"], v["n"], v["n_auto"], v["raio"], v["ha"]) == ("ressalto", 3, True, None, 450.0)
    assert "solda" not in dlg.lb_aviso.text() and dlg.sp_sb.isVisibleTo(dlg)   # solda verificada: dados na janela
    dlg2 = DialogoChumbador(j, v)                                          # reabrir mostra o ressalto
    assert dlg2.cb_lig.currentData() == "ressalto" and dlg2.ck_nauto.isChecked() and dlg2.sp_bx.isVisibleTo(dlg2)


def test_painel_fixacao_ressalto_e_resultado(j):
    from interface.janela import chumbador_res as JR
    j.abrir_carga_clique("apoio")
    j.cc_definir_selecao(j.pes)
    j.pcc.definir("apoio", "Engaste")
    j.pcc.definir("chumbador", "sim")
    j.cc_chumb_definir(CH.normalizar({"ligacao": "ressalto", "tipo": "pre", "d": "5/8", "hef": 250, "n": 4}))
    assert "em ressalto 300 × 300 × 300 mm" in j.lb_cc_chumb.text()
    assert j.cc_aplicar()
    assert all(c["ligacao"] == "ressalto" for c in j.proj.sap.chumbadores.values())
    rod = j.proj.rodar("C1", "1a", "interno")
    j._rodou(rod)
    dlg = JR.analisar_chumbador(j, executar=False)
    assert dlg.tabela.rowCount() == 2 and "soldados na barra" in dlg.tabela.item(0, 1).text()
    assert "(R 92 mm)" in dlg.tabela.item(0, 1).text()                    # tubo Ø168: 84 + 15,9/2
    assert j._desenhar_chumbadores(j.vista, rod) == 2
