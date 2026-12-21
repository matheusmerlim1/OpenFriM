"""Relatório personalizável — interface (21/dez): diálogo em abas, opções ligadas ao gerador, predefinições salvas,
nada cortado e cabendo em 1366×768."""
import os

import pytest

from nucleo.memoria_calculo import opcoes as OP
from testes.test_relatorio_analise import j  # noqa: F401 (fixture)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _dlg(j, **kw):  # noqa: F811
    from interface.relatorio_ui import DialogoRelatorio
    return DialogoRelatorio(j, ["C1"], ["Deformada", "Esforço M3"], ".", "x", ("word",), **kw)


def test_abas_e_padrao_igual_a_memoria_aprovada(j):  # noqa: F811
    from nucleo.normas import norma_do_modelo
    d = _dlg(j)
    assert [d.abas.tabText(k) for k in range(d.abas.count())] == ["Identificação", "Conteúdo", "Seções",
                                                                  "Verificação", "Figuras", "Formatação", "Saída"]
    p = d.dados()
    assert p["normas"] == [norma_do_modelo(j.proj.sap)] and d.normas() == p["normas"]
    for k, v in OP.PADRAO.items():
        assert p[k] == v, k
    assert set(d.ck_verif) == {"barras", "flechas"}


def test_secoes_verificacoes_dependencias_e_formatacao(j):  # noqa: F811
    d = _dlg(j, verificacoes=["barras", "flechas", "chumbadores"])
    d.marcar_secoes(False)
    assert set(d.dados()["secoes_off"]) == set(OP.SECOES) | set(OP.INDICES)
    d.marcar_secoes(True)
    d.ck_simbolos.setChecked(True)
    d.marcar_verif(False)
    assert set(d.dados()["verificacoes_off"]) == {"barras", "flechas", "chumbadores"} and d.dados()["lista_simbolos"]
    d.ck_cont["modelo"].setChecked(False)
    assert not d.ck_sec["materiais"].isEnabled() and d.ck_sec["introducao"].isEnabled()
    d.ck_cont["modelo"].setChecked(True)
    assert d.ck_sec["materiais"].isEnabled()
    # ABNT trava a fonte e mostra os valores da ABNT; personalizado libera e guarda o que o usuário pôs
    assert not d.cb_fonte.isEnabled() and d.cb_fonte.currentText() == "Arial"
    d.rb_pers.setChecked(True)
    assert d.cb_fonte.isEnabled()
    d.cb_fonte.setCurrentText("Calibri")
    d.cb_alin.setCurrentIndex(d.cb_alin.findData("centro"))
    assert d.dados()["formatacao"] == "personalizado" and d.dados()["fonte"] == "Calibri"
    d.rb_abnt.setChecked(True)
    assert d.cb_fonte.currentText() == "Arial" and d.dados()["alinhamento"] == "justificado"
    d.rb_pers.setChecked(True)
    assert d.cb_fonte.currentText() == "Calibri" and d.cb_alin.currentData() == "centro"
    for nome, w, v in (("nivel", d.cb_nivel, "pior"), ("detalhe_secoes", d.cb_det_sec, "resumido"),
                       ("papel", d.cb_papel, "A3"), ("orientacao", d.cb_orient, "paisagem"),
                       ("largura_fig", d.cb_tam_fig, 11.0), ("passo", d.cb_passo, "nenhum")):
        w.setCurrentIndex(w.findData(v))
        assert d.dados()[nome] == v, nome
    d.sp_max_lin.setValue(30)
    d.ck_deformada.setChecked(True)
    assert d.dados()["max_linhas"] == 30 and d.dados()["deformada_fig"]
    # sem norma marcada, com a verificação pedida: avisa na aba Verificação
    for k, t in (("titulo", "T"), ("elaborado", "A"), ("verificado", "B"), ("aprovado", "C")):
        d.ed[k].setText(t)
    d.marcar_verif(True)
    for c in d.ck_norma.values():
        c.setChecked(False)
    d._ok()
    assert "norma" in d.lb_erro.text() and d.abas.currentIndex() == 3 and d.result() == 0


def test_predefinicoes_salvar_aplicar_padrao_excluir(j):  # noqa: F811
    from interface import relatorio_predef as P
    d = _dlg(j)
    d.cb_nivel.setCurrentIndex(d.cb_nivel.findData("pior"))
    d.ck_sec["capa"].setChecked(False)
    d.ck_norma["NBR 8800:2008"].setChecked(True)
    d.predef.salvar_como("Leve")
    assert "Leve" in P.todas(j.cfg) and d.predef.cb.currentText() == "Leve"
    d.aplicar_opcoes(None)                                            # memória aprovada
    assert d.dados()["nivel"] == "todos" and d.dados()["secoes_off"] == [] and len(d.normas()) == 1
    d.predef.aplicar("Leve")
    assert d.dados()["nivel"] == "pior" and "capa" in d.dados()["secoes_off"] and "NBR 8800:2008" in d.normas()
    d.predef.como_padrao()
    d2 = _dlg(j)                                                      # abre já com o padrão do usuário
    assert d2.predef.cb.currentText() == P.PADRAO_USUARIO and d2.dados()["nivel"] == "pior"
    d2.predef.excluir()
    assert P.padrao(j.cfg) is None
    d2.predef.cb.setCurrentText("Leve")
    d2.predef.excluir()
    assert "Leve" not in P.todas(j.cfg)


def _sem_corte(w):
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QRadioButton
    for lb in w.findChildren(QLabel):
        if lb.isVisibleTo(w) and lb.text() and not lb.wordWrap():
            assert lb.width() >= QFontMetrics(lb.font()).horizontalAdvance(lb.text()) - 1, lb.text()
    for ck in w.findChildren(QCheckBox) + w.findChildren(QRadioButton):
        if ck.isVisibleTo(w):
            assert ck.width() >= QFontMetrics(ck.font()).horizontalAdvance(ck.text()) + 16, ck.text()
    for cb in w.findChildren(QComboBox):
        if cb.isVisibleTo(w) and cb.count():
            larg = QFontMetrics(cb.font()).horizontalAdvance(cb.currentText())
            assert cb.width() >= larg + 20, (cb.currentText(), cb.width(), larg)


def test_abas_sem_texto_cortado_e_cabem_em_1366x768(j):  # noqa: F811
    from PySide6.QtWidgets import QApplication
    d = _dlg(j, verificacoes=list(OP.VERIFICACOES))
    d.show()
    for k in range(d.abas.count()):
        d.abas.setCurrentIndex(k)
        d.adjustSize()
        QApplication.processEvents()
        assert d.width() <= 1366 and d.height() <= 768 - 60, (d.abas.tabText(k), d.width(), d.height())
        _sem_corte(d.abas.currentWidget())
    d.close()


def test_gerar_relatorio_usa_as_opcoes(j, tmp_path, monkeypatch):  # noqa: F811
    """Deformada nas figuras, barras desligadas e várias normas chegam ao gerador; a tela não muda."""
    import docx
    from nucleo import memoria_mc
    pedidos, gerados = [], []
    orig_img, orig_gerar = j.imagens_memoria, memoria_mc.gerar
    monkeypatch.setattr(j, "imagens_memoria", lambda *a, **k: pedidos.append(k) or orig_img(*a, **k))
    monkeypatch.setattr(memoria_mc, "gerar", lambda *a, **k: gerados.append(a[4]) or orig_gerar(*a, **k))
    j.aisc = j.proj.verificar_aisc("1a", True, "interno")
    antes = j.aisc
    j.gerar_relatorio({"word": tmp_path / "a.docx"}, ["C1"], [], {"deformada_fig": True,
                                                                  "verificacoes_off": ["barras"]})
    assert pedidos[-1]["deformada"] is True and gerados[-1] is None
    feitos = j.gerar_relatorio({"word": tmp_path / "b.docx"}, ["C1"], [],
                               {"normas": ["AISC 360-16", "NBR 8800:2008"]})
    assert j.aisc is antes and set(j.comparacao["normas"]) == {"AISC 360-16", "NBR 8800:2008"}
    tit = [p.text for p in docx.Document(str(feitos["word"])).paragraphs if p.style.name.startswith("Heading")]
    if all(j.comparacao["normas"][n]["barras"] for n in j.comparacao["normas"]):
        assert sum("Verificação das barras —" in x for x in tit) == 2


def test_varias_normas_nao_mexem_no_modelo_e_vao_ao_smath_e_pptx(j, tmp_path):  # noqa: F811
    """Gerar por várias normas não deixa nada no modelo (combinações, Combos13, rodadas, modificado, desfazer) e o
    SMath e o PowerPoint mostram cada norma marcada."""
    import copy
    import pptx
    m, pj = j.proj.sap, j.proj
    j.modificado = False
    antes = (copy.deepcopy(m.combos), copy.deepcopy(m.verificacao), set(pj.rodadas), set(pj._malhas),
             len(getattr(getattr(j, "esb", None), "historico", []) or []))
    normas = ["AISC 360-16", "NBR 8800:2008"]
    s = {"word": tmp_path / "v.docx", "smath": tmp_path / "v.sm", "pptx": tmp_path / "v.pptx"}
    feitos = j.gerar_relatorio(s, ["C1"], [], {"normas": normas, "criterio_flecha": "barra"})
    depois = (m.combos, m.verificacao, set(pj.rodadas), set(pj._malhas),
              len(getattr(getattr(j, "esb", None), "historico", []) or []))
    assert depois == antes and not j.modificado
    if not all(j.comparacao["normas"][n]["barras"] for n in normas):
        pytest.skip("modelo sem barras verificadas pelas duas normas")
    sm = feitos["smath"].read_text(encoding="utf-8-sig")
    tit = [sh.text for sl in pptx.Presentation(str(feitos["pptx"])).slides for sh in sl.shapes
           if sh.has_text_frame and sh == sl.shapes.title]
    for n in normas:
        assert f"Verificação das barras — {n}" in sm
        assert f"Verificação das barras — {n}" in tit
    assert "Governa a" in sm or "Esta norma governa" in sm


def test_por_norma_com_uma_norma_nao_muda_nada():
    from nucleo.relatorio_normas import por_norma
    aisc = {1: {"razao": 0.5, "secao": "S", "combo": "C"}}
    assert por_norma(aisc, {}) == [(None, aisc, [])]
    assert por_norma(aisc, {"normas_res": {"normas": {"A": {"barras": aisc}}}}) == [(None, aisc, [])]
    dois = {"normas": {"A": {"barras": aisc, "metodo": "x"},
                       "B": {"barras": {1: {"razao": 1.2, "secao": "S", "combo": "C"}}, "metodo": "y"}}}
    out = por_norma(aisc, {"normas_res": dois})
    assert [n for n, _, _ in out] == ["A", "B"] and "Governa a B" in out[0][2][-1] and "NÃO ATENDE" in out[1][2][2]
