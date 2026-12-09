"""Relatório da análise em Word, SMath e PowerPoint (09/dez: "botão relatório, com a opção de gerar um relatório em
word e smath sobre a análise; opção de gerar um power point com imagens da análise")."""
import os
import xml.etree.ElementTree as ET

import pytest

from nucleo import relatorio_analise as R
from testes.test_resultados_tensao import L, P, SEC, _balanco

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_resumo_tem_maximos_e_barra_critica(tmp_path):
    pj, rod = _balanco(tmp_path)
    r = R.resumo_rodada(pj, rod)
    s = pj.sap.secoes[SEC]
    S33 = min(s["S33Top"], s["S33Bot"])
    assert r["esforcos"]["M3"]["valor"] == pytest.approx(-P * L / 1e6, rel=1e-6)       # kN·m no engaste
    assert r["critica"]["sigma"] == pytest.approx(P * L / S33, rel=1e-6)
    assert r["critica"]["fy"] == pytest.approx(250.0)                                # A36
    assert r["tensoes"]["von_mises"]["valor"] >= r["tensoes"]["normal"]["valor"]
    assert r["desloc"]["total"] > 0 and r["reacoes"]["F3"] == pytest.approx(P / 1e3, rel=1e-6)


def test_word_smath_pptx(tmp_path):
    docx = pytest.importorskip("docx")
    pptx = pytest.importorskip("pptx")
    pj, rod = _balanco(tmp_path)
    res = R.resumos(pj)
    w = R.gerar_word(pj, tmp_path / "r.docx", res)
    texto = "\n".join(p.text for p in docx.Document(str(w)).paragraphs)
    assert "Resultados máximos por combinação" in texto
    sm = R.gerar_smath(pj, tmp_path / "r.sm", res)
    raiz = ET.parse(sm).getroot()                                      # XML válido
    xml = sm.read_text(encoding="utf-8")
    assert "SMath" in xml and "σ" in xml and "f.y" in xml and ">MPa<" in xml
    assert "e-0" not in xml and "e+0" not in xml                         # sem notação científica nos números
    assert len(list(raiz.iter())) > 50
    import pyvista as pv
    png = tmp_path / "i.png"
    pv.Plotter(off_screen=True, window_size=(300, 200)).screenshot(str(png))
    pp = R.gerar_pptx(pj, tmp_path / "r.pptx", res, [(str(png), "C1 — Deformada")])
    ap = pptx.Presentation(str(pp))
    assert len(ap.slides) == 3                                           # capa, resumo, 1 imagem
    assert any(sh.shape_type == 13 for sh in ap.slides[2].shapes)        # figura


def test_numero_smath():
    assert R._num(1.23456789, 4) == "1.2346"
    assert R._num(-0.00001) == "0" and R._num(2.0) == "2" and R._num(1e-7, 4) == "0"
    assert "e" not in R._num(123456789.123)


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    pj, rod = _balanco(tmp_path)
    j = Janela(fora_da_tela=True)
    j._carregar(pj)
    j.cb_combo.setCurrentText("C1")
    j._rodou(rod)
    yield j
    j.modificado = False
    j.close()


def test_botao_relatorio_gera_os_tres_com_imagens(j, tmp_path):
    assert j.combos_rodados() == ["C1"]
    assert j.ac_relatorio.text() == "Relatório"
    j.cb_vista.setCurrentText("Deformada")
    saidas = {"word": tmp_path / "x.docx", "smath": tmp_path / "x.sm", "pptx": tmp_path / "x.pptx"}
    feitos = j.gerar_relatorio(saidas, ["C1"], ["Esforço M3", "Tensão de von Mises"])
    assert set(feitos) == {"word", "smath", "pptx"} and all(os.path.exists(a) for a in feitos.values())
    imgs = sorted(os.listdir(tmp_path / "imagens"))
    assert {"Esforço M3 - C1.png", "Tensão de von Mises - C1.png", "iso.png", "planta.png", "elevacao.png",
            "numeracao.png", "apoios.png"} <= set(imgs)                # figuras da memória de cálculo (memoria_mc)
    assert j.cb_vista.currentText() == "Deformada" and j.cb_combo.currentText() == "C1"   # tela não mudou
    import pptx
    assert len(pptx.Presentation(str(feitos["pptx"])).slides) == 4


def test_dialogo_relatorio_valida(j, tmp_path):
    from interface.relatorio_ui import DialogoRelatorio
    d = DialogoRelatorio(j, ["C1", "C2"], ["Deformada", "Esforço M3"], tmp_path, "rel", ("smath",))
    assert d.formatos() == ["smath"] and d.combos() == ["C1", "C2"] and d.vistas() == ["Deformada", "Esforço M3"]
    assert d.saidas() == {"smath": tmp_path / "rel.sm"}
    d.ck["smath"].setChecked(False)
    d._ok()
    assert "formato" in d.lb_erro.text() and d.result() == 0
