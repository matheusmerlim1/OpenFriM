"""Sapata na interface (22/dez): botão pelo botoes_sapata (ligado num painel de teste — a aba Concreto liga no
merge), painel de fixação no tipo "sapata" (clique nos nós, campos → dados, desenho animado que termina na hora),
janela "Dados da sapata…", sólidos na vista 3D, grupo "Sapatas — N" na árvore (editar/excluir), log e tabela com a
razão em vermelho acima de 1, balões/tradução dos campos e nenhum texto cortado nos temas claro e escuro."""
import os
from pathlib import Path

import pytest

from nucleo import modelador as M
from nucleo import sapatas_dados as D

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface import sapata_anim as AN
    from interface.app import Janela
    from nucleo.projeto import Projeto
    AN.ANIMAR = False                                           # testes não dependem de tempo
    m = M.novo_modelo()
    m.secoes["W"] = dict(M.secao_catalogo("W310X38.7", "A36"), SectionName="W")
    pes = [M.adicionar_no(m, x, 0, 0) for x in (0, 4000)]
    topo = [M.adicionar_no(m, x, 0, 3000) for x in (0, 4000)]
    for a, b in zip(pes, topo):
        M.adicionar_barra(m, a, b, "W")
        M.definir_apoio(m, a, (True,) * 6)
    M.adicionar_barra(m, topo[0], topo[1], "W")
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", topo[0], (15e3, 0, -200e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    m.arquivo = str(tmp_path / "portico.$2k")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto(Path(m.arquivo), tmp_path / "trab", m))
    j.logs = []
    j.log = lambda t: j.logs.append(t)
    j.pes, j.topo = pes, topo
    yield j
    AN.ANIMAR = True
    j.modificado = False
    j.close()


class _Painel:
    def __init__(self):
        self.botoes = []

    def grande(self, acao, menu=None):
        self.botoes.append((acao, menu))
        return acao


def _fabrica(j):
    from PySide6.QtGui import QAction
    from interface.icones import icone

    def c(ic, texto, func, dica, atalho=None):
        a = QAction(icone(ic), texto, j)
        a.setToolTip(dica)
        a.triggered.connect(lambda *_: func())
        return a
    return c


def test_botao_sapata_abre_o_painel_e_grava(j):
    from interface.janela.sapata_ribbon import botoes_sapata
    p = _Painel()
    botoes_sapata(j, p, _fabrica(j))
    (acao, menu), = p.botoes
    assert acao.text() == "Sapata" and not acao.icon().isNull()
    assert [a.text() for a in menu] == ["Sapata", "Mostrar sapatas", "Verificar sapatas"]
    acao.trigger()
    assert j.cc_tipo == "sapata" and j.pcc.lb_titulo.text() == "Sapata"
    j.cc_definir_selecao(j.pes)
    j.pcc.definir("sp_A", 1800)
    j.pcc.definir("sp_sigma", 250)
    assert j._cc_par["sapata"]["A"] == 1800 and j._cc_par["sapata"]["sigma"] == 250
    j.desenho_cc_sapata.terminar()
    assert not j.desenho_cc_sapata.animando() and j.desenho_cc_sapata.atual()["A"] == 1800
    assert j.cc_aplicar(False)
    m = j.proj.sap
    assert set(m.sapatas) == set(j.pes) and m.sapatas[j.pes[0]]["A"] == 1800
    assert any("Sapata em 2 nó(s)" in t for t in j.logs)


def test_sapata_em_no_sem_apoio_avisa(j):
    from interface.janela import sapata_painel as SPP
    erros = []
    j.cc_erro_hook = erros.append
    SPP.abrir(j)
    j.cc_definir_selecao([j.topo[0]])
    assert not j.cc_aplicar(False) and "sem apoio" in erros[0]


def test_janela_de_dados_volta_para_o_painel_e_desenho_anima(j):
    from interface.janela import sapata_painel as SPP
    SPP.abrir(j)
    j.cc_definir_selecao([j.pes[0]])
    dlg = SPP.editar_dados(j, executar=False)
    dlg.w["n_a"].setValue(6)
    dlg.w["sup"].setChecked(True)
    dlg.w["ped"].setChecked(True)
    assert dlg.w["s_a"].isEnabled() is False and dlg.w["hp"].isEnabled()
    dlg.terminar()
    assert "6 Ø10 (A)" in dlg.lb_arm.text() and "sup." in dlg.lb_arm.text()
    SPP.definir_dados(j, dlg.valores())
    assert j._cc_par["sapata"]["n_a"] == 6 and j._cc_par["sapata"]["ped"]
    assert "6 Ø10 (A)" in j.lb_cc_sapata.text()
    dlg.desenho.destacar("h")
    assert any(pr.get("destaque") for pr in dlg.desenho.geometria(500, 600))


def test_solidos_na_vista_previa_e_mostrar(j):
    from interface.janela import sapata_vista as SV
    m = j.proj.sap
    m.sapatas = {j.pes[0]: D.normalizar(dict(D.PADRAO, A=2000, B=1500, h=500, h0=250))}
    sol = SV.solidos(m, m.sapatas)
    x0, x1, y0, y1, z0, z1 = sol.bounds
    assert (x1 - x0, y1 - y0) == (pytest.approx(2000), pytest.approx(1500))
    assert (z0, z1) == (pytest.approx(-500), pytest.approx(0))
    j.desenhar()
    assert "sapatas" in j.vista.renderer.actors and not j.vista.renderer.actors["sapatas"].GetPickable()
    j.mostrar_sapatas = False
    j.desenhar()
    assert "sapatas" not in j.vista.renderer.actors
    from interface.janela import sapata_painel as SPP
    SPP.abrir(j)
    j.cc_definir_selecao([j.pes[1]])
    assert "sapatas_previa" in j.vista.renderer.actors


def test_arvore_grupo_editar_e_excluir(j):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QTreeWidgetItemIterator
    from interface.estudo_pm import arvore_features as AF
    m = j.proj.sap
    for a in j.pes:
        m.sapatas[a] = dict(D.PADRAO)
    j.arvore.carregar(m)
    chaves, it = {}, QTreeWidgetItemIterator(j.arvore)
    while it.value():
        chaves[tuple(it.value().data(0, Qt.UserRole) or ())] = it.value().text(0)
        it += 1
    assert chaves[("grupo_sapatas",)] == "Sapatas — 2"
    assert ("sapata", j.pes[0]) in chaves
    assert AF.editar(j, ("sapata", j.pes[1]))
    assert j.cc_tipo == "sapata" and j.cc_sel == [j.pes[1]]
    j.cc_fechar()
    assert AF.excluir(j, ("sapata", j.pes[0]))
    assert set(m.sapatas) == {j.pes[1]} and any(m.restricoes[j.pes[0]])


def test_depois_da_analise_log_tabela_e_vermelho(j):
    from interface.tabelas_ui import VERMELHO, DialogoTabelas
    m = j.proj.sap
    m.sapatas[j.pes[0]] = D.normalizar(dict(D.PADRAO, A=600, B=600, h=300, sigma=100))   # pequena: não atende
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    j._log_cintas(list(j.proj.rodadas.values()))
    assert any(t.startswith("Sapata no apoio") and "NÃO ATENDE" in t for t in j.logs)
    tabs = j.tabelas_resultados()
    k = next(i for i, t in enumerate(tabs) if t[0] == "Footings - Checks")
    d = DialogoTabelas(j, tabs, j.proj.pasta_trabalho)
    d.lista.setCurrentRow(k)
    cols = tabs[k][1]
    c = cols.index("Razão")
    assert d.tabela.item(0, c).foreground().color().name() == VERMELHO
    from interface.janela.sapata_ribbon import verificar
    assert "NÃO ATENDE" in verificar(j, executar=False)


def test_baloes_e_traducao_dos_campos():
    from interface.dicas_campos_sapata import DICAS_SAPATA
    from interface.dicas_campos_textos import dica
    from interface.janela.sapata_painel import CAMPOS, MARCAS
    from interface.sapata_ui import GEOMETRIA, MARCAR, PEDESTAL, SOLO
    from nucleo import idioma as I
    rotulos = [x[1] for x in GEOMETRIA + PEDESTAL + SOLO] + [x[1] for x in MARCAR] + [x[2] for x in CAMPOS]
    rotulos += [x[2] for x in MARCAS]
    for r in rotulos:
        assert dica(r) is not None, r
    for cod in ("en", "es"):
        tr = I._ler(cod)
        for rot, (_a, txt) in DICAS_SAPATA.items():
            assert tr.t(txt) != txt and tr.t(rot) != rot, (cod, rot)


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_nenhum_texto_cortado(j, tema):
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication, QCheckBox, QLabel
    from interface.janela import sapata_painel as SPP
    j.resize(1366, 768)
    j.show()
    j.definir_tema(tema)
    try:
        SPP.abrir(j)
        j.cc_definir_selecao([j.pes[0]])
        QApplication.processEvents()
        for lb in j.pcc.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
        dlg = SPP.editar_dados(j, executar=False)
        dlg.show()
        dlg.terminar()
        QApplication.processEvents()
        for lb in dlg.findChildren(QLabel):
            if lb.isVisible() and lb.text() and not lb.wordWrap():
                assert lb.width() >= QFontMetrics(lb.font()).horizontalAdvance(lb.text()) - 1, lb.text()
        for ck in dlg.findChildren(QCheckBox):
            assert ck.width() >= QFontMetrics(ck.font()).horizontalAdvance(ck.text()) + 16, ck.text()
        dlg.close()
    finally:
        j.definir_tema("claro")
