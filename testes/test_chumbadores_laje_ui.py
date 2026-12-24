"""Ligação "laje" na janela do chumbador (24/dez): opção Direto na laje com a circunferência e a solda do ressalto,
espessura da laje (ha) e borda digitada, sem campos do ressalto nem da placa; reabrir mantém; painel Fixação e
resultado com o texto "na laje de … mm"."""
import os
from pathlib import Path

import pytest

from nucleo import chumbadores as CH
from nucleo import modelador as M
from testes.test_chumbadores_ui import _sem_corte

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j(tmp_path):
    """Pórtico de tubos Ø168 com dois pés (o mesmo do teste do ressalto)."""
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
    M.carga_nodal(m, "DEAD", topo[0], (3e3, 0, -2e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    m.arquivo = str(tmp_path / "portico.$2k")
    jan = Janela(fora_da_tela=True)
    jan._carregar(Projeto(Path(m.arquivo), tmp_path / "trab", m))
    jan.logs = []
    jan.log = lambda t: jan.logs.append(t)
    jan.pes = pes
    yield jan
    jan.modificado = False
    jan.close()


def test_janela_direto_na_laje(j):
    from interface.chumbador_ui import DialogoChumbador
    dlg = DialogoChumbador(j, None)
    dlg.cb_lig.setCurrentIndex(dlg.cb_lig.findData("laje"))
    _sem_corte(dlg)
    assert dlg.cb_tipo.currentData() == "pre"
    assert dlg.cb_n.isVisibleTo(dlg) and dlg.sp_raio.isVisibleTo(dlg) and dlg.sp_sb.isVisibleTo(dlg)
    assert dlg.sp_borda.isVisibleTo(dlg) and dlg.sp_laje.isVisibleTo(dlg)
    assert not any(w.isVisibleTo(dlg) for w in (dlg.sp_bx, dlg.sp_by, dlg.sp_hp, dlg.sp_ha, dlg.sp_sx,
                                                 dlg.cb_qtd, dlg.ck_graute))
    assert dlg.f2.labelForField(dlg.sp_laje).text() == "Espessura da laje:"
    dlg.sp_laje.setValue(150)
    dlg.sp_hef.setValue(110)
    assert "sem cobrimento de 50 mm na laje de 150 mm" in dlg.lb_aviso.text()
    dlg.sp_hef.setValue(100)
    assert dlg.lb_aviso.text() == ""
    v = CH.normalizar(dlg.valores())
    assert (v["ligacao"], v["ha"], v["borda"], v["hef"]) == ("laje", 150.0, None, 100.0)
    dlg2 = DialogoChumbador(j, v)
    assert dlg2.cb_lig.currentData() == "laje" and dlg2.sp_laje.isVisibleTo(dlg2)
    dlg2.cb_lig.setCurrentIndex(dlg2.cb_lig.findData("ressalto"))         # volta ao ressalto: rótulo de antes
    assert dlg2.f2.labelForField(dlg2.sp_laje).text() == "Laje sob o ressalto:" and dlg2.sp_bx.isVisibleTo(dlg2)


def test_painel_fixacao_laje_e_resultado(j):
    from interface.janela import chumbador_res as JR
    j.abrir_carga_clique("apoio")
    j.cc_definir_selecao(j.pes)
    j.pcc.definir("apoio", "Engaste")
    j.pcc.definir("chumbador", "sim")
    j.cc_chumb_definir(CH.normalizar({"ligacao": "laje", "tipo": "pre", "d": "5/8", "hef": 100, "n": 4,
                                      "laje": 150}))
    assert "na laje de 150 mm" in j.lb_cc_chumb.text() and "ressalto" not in j.lb_cc_chumb.text()
    assert j.cc_aplicar()
    assert all(c["ligacao"] == "laje" for c in j.proj.sap.chumbadores.values())
    rod = j.proj.rodar("C1", "1a", "interno")
    j._rodou(rod)
    dlg = JR.analisar_chumbador(j, executar=False)
    assert dlg.tabela.rowCount() == 2
    assert "na laje de 150 mm (R 92 mm), soldados na barra" in dlg.tabela.item(0, 1).text()
    assert j._desenhar_chumbadores(j.vista, rod) == 2
