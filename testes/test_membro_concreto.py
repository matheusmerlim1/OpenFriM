"""Pilar / Viga de concreto no painel Membro estrutural (23/dez: "cliquei em pilar de concreto tem que mostrar a aba
na esquerda igual os outros … tem que ser igual da seleção de perfil, alguns tipos já definidos e um botão para algo
mais específico"): biblioteca de tamanhos típicos com armadura que passa no detalhamento, linhas do esboço, rotação,
Editar… (diálogo da seção), Material… (concreto), busca, caminho antigo e traduções."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S, esboco_geo as G  # noqa: E402
from nucleo.concreto import biblioteca as B, detalhamento as DT, secoes as SC  # noqa: E402
from testes.test_interface_solidworks import app, j  # noqa: E402,F401  (fixtures)


def _quatro_linhas(j):
    m = j.proj.sap
    pl = S.plano_base("XZ")
    for x in (0, 4000, 8000, 12000):
        G.linha(m, pl, (x, 0), (x, 3000))
    return m


@pytest.mark.parametrize("fck", [20, 25, 30, 40, 50])
def test_tamanhos_passam_no_detalhamento(fck):
    """Cada tamanho da biblioteca sai com armadura sem aviso de detalhamento da NBR 6118 (só o γn de pilar < 19 cm,
    que é do tamanho)."""
    from types import SimpleNamespace

    from nucleo.concreto import materiais as MA
    m = SimpleNamespace(materiais={"C": MA.concreto(fck), "CA-50": MA.armadura()}, verificacao={})
    assert len(B.ITENS) == 13 + 3 + 11
    for nome in B.ITENS:
        s = B.montar(nome, "C", fck)
        ruins = [a for a in DT.avisos(s, m) if a["item"] != "13.2.3"]
        assert not ruins, (nome, ruins)
        if min(s["t2"], s["t3"]) >= 190 or s["Shape"] == "Circle":
            assert not DT.avisos(s, m), nome
    assert SC.resumo(B.montar("P20X20", "C", 25)) == "Pilar 200 × 200 — 4Ø10 · Ø5 c/12"


def test_nomes_e_tipos():
    t = B.tipos()
    assert list(t) == [B.PILAR_RET, B.PILAR_CIRC, B.VIGA_RET]
    assert "P20X20" in t[B.PILAR_RET] and t[B.PILAR_CIRC] == ["PD30", "PD40", "PD50"] and "V12X30" in t[B.VIGA_RET]
    assert B.base_de("P20X20-C25") == "P20X20" and B.base_de("W250X32.7") is None


def test_pilar_de_concreto_abre_o_painel_e_cria_as_barras(j):
    """Botão Pilar de concreto: painel Membro estrutural em Concreto armado; 4 linhas → ✓ → 4 barras P20X20-C25 com
    sólido de concreto."""
    from interface.janela import concreto_acoes as A
    m = _quatro_linhas(j)
    assert A.membro(j, "pilar") is None
    pm = j.esb.pmb
    assert j.esb.membro and j.pilha.currentWidget() is j.esb.area_pmb
    assert pm.cb_norma.currentText() == B.NORMA and pm.cb_tipo.currentText() == B.PILAR_RET
    assert pm.cb_perfil.currentText() == "P20X20" and pm.material() == "C25"
    assert "pilar de concreto" in pm.lb_titulo.text() and "fck 25" in pm.lb_material.text()
    assert "4Ø10" in pm.lb_perfil.text()
    assert j.cm.abas.tabText(j.cm.abas.currentIndex()) == "4 Concreto"
    j.esb._membro_sel([0, 1, 2, 3])
    r = j.esb.aplicar_membro()
    assert len(r["novas"]) == 4 and {b["secao"] for b in m.barras.values()} == {"P20X20-C25"}
    s = m.secoes["P20X20-C25"]
    assert SC.e_concreto(s) and m.materiais["C25"]["fck"] == 25 and s["Material"] == "C25"
    from interface.perfil_ui import malha_modelo
    assert malha_modelo(m, list(m.barras)).n_points > 0                     # sólido 3D da seção


def test_rotacao_muda_os_eixos_locais(j):
    m = _quatro_linhas(j)
    j.esb.abrir_membro(elemento="pilar")
    pm = j.esb.pmb
    pm.definir_perfil("P20X40")
    j.esb._membro_sel([0])
    j.esb.aplicar_membro()
    f0 = next(iter(m.barras))
    e0 = m.eixos(f0)
    j.esb.abrir_membro(elemento="pilar")
    j.esb.pmb.definir_perfil("P20X40")
    j.esb.pmb.sp_ang.setValue(90)
    j.esb._membro_sel([1])
    j.esb.aplicar_membro()
    f1 = [f for f in m.barras if f != f0][0]
    e1 = m.eixos(f1)
    assert not np.allclose(e0[1], e1[1]) and np.allclose(abs(np.dot(e0[1], e1[1])), 0, atol=1e-6)


def test_editar_muda_a_secao_no_painel_e_nas_barras(j):
    m = _quatro_linhas(j)
    j.esb.abrir_membro(elemento="viga")
    pm = j.esb.pmb
    assert pm.cb_tipo.currentText() == B.VIGA_RET and pm.cb_perfil.currentText() == "V15X40"
    j.esb._membro_sel([0, 1])
    j.esb.aplicar_membro()
    j.esb.abrir_membro(elemento="viga")
    pm = j.esb.pmb
    pm.definir_perfil("V15X40-C25")
    assert pm.cb_perfil.currentText() == "V15X40-C25"

    def mexer(d):
        d.sp_h.setValue(500)
        return True
    assert pm.editar_perfil(mexer) == "V15X40-C25"
    assert m.secoes["V15X40-C25"]["t3"] == 500 and pm.cb_perfil.currentText() == "V15X40-C25"
    assert {b["secao"] for b in m.barras.values()} == {"V15X40-C25"}
    j.esb.fechar_membro()


def test_material_concreto_pelo_botao(j):
    _quatro_linhas(j)
    j.esb.abrir_membro(elemento="pilar")
    pm = j.esb.pmb

    def c40(d):
        d.cb_fck.setCurrentIndex(d.cb_fck.findData(40.0))
        return True
    assert pm.escolher_material(c40) == "C40" and pm.material() == "C40"
    assert "P20X20-C40" in pm.lb_perfil.text()
    pm.definir_perfil("W250X32.7")                                           # volta ao aço: material de aço
    assert pm.material() == "A36"
    j.esb.fechar_membro()


def test_busca_acha_concreto():
    from interface.busca_perfil import procurar
    from interface.esboco.painel_membro import grupos_perfis
    g = grupos_perfis()
    assert procurar(g, "P20")[0][0] == "P20X20"
    assert "P30X50" in [n for n, *_ in procurar(g, "30x50")]
    achou = [n for n, *_ in procurar(g, "viga 20")]
    assert achou and all(n.startswith("V") for n in achou) and "V20X40" in achou


def test_aba_perfil_comeca_no_aco(j):
    _quatro_linhas(j)
    j.esb.abrir_membro(elemento="pilar")
    j.esb.fechar_membro()
    j.esb.abrir_membro()
    assert j.esb.pmb.cb_norma.currentText() != B.NORMA and j.esb.pmb.lb_titulo.text() == "Membro estrutural"
    j.esb.fechar_membro()


def test_caminho_antigo_com_barras_selecionadas(j):
    """Barras já selecionadas e sem esboço: o diálogo atribui direto (como antes)."""
    from interface.janela import concreto_acoes as A
    from nucleo import modelador as M
    m = j.proj.sap
    m.secoes["W"] = M.secao_catalogo("W150X29.8", "A36")
    n = [M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000))]
    f = M.adicionar_barra(m, n[0], n[1], "W")
    j._modelo_mudou()
    j.selecionar(f)
    nome = A.membro(j, "pilar", preencher=lambda d: True)
    assert nome and m.barras[f]["secao"] == nome and SC.e_concreto(m.secoes[nome])


def test_traducoes():
    from nucleo import idioma as I
    for cod in ("en", "es"):
        t = I._ler(cod)
        for s in ("Membro estrutural — pilar de concreto", "Membro estrutural — viga de concreto",
                  "Pilar 200 × 200 — 4Ø10 · Ø5 c/12 — cria P20X20-C25; Editar… muda a armadura",
                  "Pilar retangular", "Pilar circular", "Viga retangular", "Concreto armado"):
            assert t.t(s) != s, (cod, s)


@pytest.mark.parametrize("tema", ["claro", "escuro"])
@pytest.mark.parametrize("elemento", ["pilar", "viga"])
def test_sem_texto_cortado(j, tema, elemento):
    from PySide6.QtWidgets import QApplication, QLabel
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        _quatro_linhas(j)
        j.esb.abrir_membro(elemento=elemento)
        QApplication.processEvents()
        pm = j.esb.pmb
        for lb in pm.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
                assert lb.height() >= lb.heightForWidth(lb.width()) - 1 if lb.wordWrap() else True, lb.text()
        for cb in (pm.cb_norma, pm.cb_tipo, pm.cb_perfil):
            assert cb.width() >= cb.fontMetrics().horizontalAdvance(cb.currentText()), cb.currentText()
        j.esb.fechar_membro()
    finally:
        j.definir_tema(antes)
