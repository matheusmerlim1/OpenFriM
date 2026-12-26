from pathlib import Path
"""Relatório da análise em Word, SMath e PowerPoint (09/dez: "botão relatório, com a opção de gerar um relatório em
word e smath sobre a análise; opção de gerar um power point com imagens da análise")."""
import os
import re
import xml.etree.ElementTree as ET

import pytest

from nucleo import relatorio_analise as R
from testes.test_resultados_tensao import L, P, SEC, _balanco

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def sem_notacao_cientifica(xml: str) -> bool:
    """Nenhum número em notação científica ("1e-05") — fora dos GUID do arquivo (o <id> do SMath é uuid4 novo a cada
    relatório: "…e-0…" em ~0,8 % deles; erros-16, a falha "de vez em quando" de test_word_smath_pptx)."""
    x = GUID.sub("", xml)
    return "e-0" not in x and "e+0" not in x


def test_resumo_tem_maximos_e_barra_critica(tmp_path):
    pj, rod = _balanco(tmp_path)
    r = R.resumo_rodada(pj, rod)
    s = pj.sap.secoes[SEC]
    S33 = min(s["S33Top"], s["S33Bot"])
    assert r["esforcos"]["M3"]["valor"] == pytest.approx(-P * L / 1e6, rel=1e-6)       # kN·m no engaste
    assert r["critica"]["sigma"] == pytest.approx(P * L / S33, rel=1e-6)
    assert r["critica"]["fy"] == pytest.approx(248.2113)                             # A36 do SAP (36 ksi)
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
    assert sem_notacao_cientifica(xml)                                   # sem notação científica nos números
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
    d._ok()                                                     # identificação obrigatória (10/dez)
    assert "Título do relatório" in d.lb_erro.text() and "Aprovador" in d.lb_erro.text() and d.result() == 0
    for k, t in (("titulo", "MC teste"), ("elaborado", "A"), ("verificado", "B"), ("aprovado", "C")):
        d.ed[k].setText(t)
    d.ck["smath"].setChecked(False)
    d._ok()
    assert "formato" in d.lb_erro.text() and d.result() == 0


def test_relatorio_pede_identificacao_e_escolhe_conteudo(j, tmp_path):
    """10/dez: autor, verificador, aprovador, data de emissão e título no relatório; todos os casos aparecem e o
    usuário escolhe o conteúdo (completo ou só deslocamento, por exemplo)."""
    import docx
    from PySide6.QtCore import QDate, Qt
    from interface.relatorio_ui import DialogoRelatorio
    d = DialogoRelatorio(j, ["C1"], ["Deformada", "Esforço M3", "Tensão normal"], tmp_path, "rel", ("word",),
                         sem_analise=["C9"])
    assert d.lst_combos.count() == 2 and "sem análise" in d.lst_combos.item(1).text()
    assert not (d.lst_combos.item(1).flags() & Qt.ItemIsEnabled)
    d._marcar_combos(True)
    assert d.combos() == ["C1"]
    d.cb_conteudo.setCurrentText("Só deslocamentos")
    assert d.conteudo() == ["desloc", "imagens"] and d.vistas() == ["Deformada"]
    d.ck_cont["reacoes"].setChecked(True)
    assert d.cb_conteudo.currentText() == "Personalizado"
    d.ck_cont["reacoes"].setChecked(False)
    for k, t in (("titulo", "Memória da plataforma X"), ("elaborado", "Fulano"), ("verificado", "Beltrano"),
                 ("aprovado", "Sicrano")):
        d.ed[k].setText(t)
    d.dt_data.setDate(QDate(2026, 12, 10))
    d._ok()
    assert d.result() == 1
    dados = d.dados()
    assert dados["data"] == "10/12/2026" and dados["conteudo"] == ["desloc", "imagens"] and not dados["verificar"]
    feitos = j.gerar_relatorio({"word": tmp_path / "so_desloc.docx"}, d.combos(), d.vistas(), dados)
    doc = docx.Document(str(feitos["word"]))
    texto = "\n".join(p.text for p in doc.paragraphs)
    capa = "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    for v in ("Memória da plataforma X", "Fulano", "Beltrano", "Sicrano", "10/12/2026"):
        assert v in capa
    assert "Deslocamentos" in texto and "Esforços" not in [p.text.split(". ", 1)[-1] for p in doc.paragraphs]
    assert "MATERIAIS" not in texto and "Tensões máximas" not in capa and "Reações de apoio" not in texto
    assert "5. COMBINAÇÕES DE CARREGAMENTO" in texto and "6. RESULTADOS" in texto   # numeração refeita


def test_smath_e_pptx_com_identificacao(j, tmp_path):
    from pptx import Presentation
    dados = {"titulo": "Relatório Y", "elaborado": "Fulano", "verificado": "Beltrano", "aprovado": "Sicrano",
             "data": "10/12/2026", "conteudo": ["esforcos"]}
    feitos = j.gerar_relatorio({"smath": tmp_path / "y.sm", "pptx": tmp_path / "y.pptx"}, ["C1"], [], dados)
    sm = Path(feitos["smath"]).read_text(encoding="utf-8")
    assert "Relatório Y" in sm and "Fulano" in sm and "10/12/2026" in sm and "δ.max" not in sm
    pr = Presentation(str(feitos["pptx"]))
    capa = "\n".join(sh.text_frame.text for sh in pr.slides[0].shapes if sh.has_text_frame)
    assert "Relatório Y" in capa and "Aprovador: Sicrano" in capa
    tab = next(sh.table for sh in pr.slides[1].shapes if sh.has_table)
    cab = [tab.cell(0, k).text for k in range(len(tab.columns))]
    assert "M3 máx (kN·m)" in cab and "δmáx (mm)" not in cab


def test_word_e_smath_tem_as_fotos_das_analises(j, tmp_path):
    """Pedido (09/dez): "tanto o smath quanto o word tem que conter fotos das analises" — as mesmas 4 vistas de cada
    resultado do PowerPoint (superior, frontal, perspectiva, isométrica) e a escala de cores, nos dois."""
    import docx
    saidas = {"word": tmp_path / "x.docx", "smath": tmp_path / "x.sm"}
    feitos = j.gerar_relatorio(saidas, ["C1"], ["Esforço M3", "Tensão de von Mises"])
    d = docx.Document(str(feitos["word"]))
    texto = "\n".join(p.text for p in d.paragraphs)
    assert "C1 — Esforço M3 — vistas superior, frontal, em perspectiva e isométrica" in texto
    tabelas_fotos = [t for t in d.tables if t.cell(0, 0)._tc.xml.count("<pic:pic") == 1 and len(t.columns) == 3]
    assert len(tabelas_fotos) == 2                                    # uma por análise: 2×2 + escala de cores
    cel = "".join(c.text for c in tabelas_fotos[0]._cells)
    assert all(n in cel for n in ("Superior", "Frontal", "Perspectiva", "Isométrica"))
    assert tabelas_fotos[0]._tbl.xml.count("<pic:pic") == 5          # 4 vistas + escala
    assert tabelas_fotos[0]._tbl.xml.count("<w:cantSplit") == 2      # não se divide entre páginas (escala cortada)
    assert os.path.exists(tmp_path / "imagens" / "C1 — Esforço M3 - escala de cores.png")
    xml = feitos["smath"].read_text(encoding="utf-8-sig")
    raiz = ET.fromstring(xml.encode("utf-8"))
    ns = "{http://smath.info/schemas/worksheet/1.0}"
    fotos = list(raiz.iter(ns + "picture"))
    assert len(fotos) == 2 * 5 and all(f.find(ns + "raw").get("format") == "png" for f in fotos)
    assert 'guid="06b5df04-393e-4be7-9107-305196fcb861"' in xml        # plugin de figura nas dependências
    assert "Imagens das análises" in xml and "Isométrica" in xml
    import base64
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(base64.b64decode(fotos[0].find(ns + "raw").text)))
    assert im.width <= 375                                             # 2 por linha na largura da página
    lefts = [int(r.get("left")) for r in raiz.iter(ns + "region") if r.find(ns + "picture") is not None]
    assert max(lefts) + 130 <= 750                                     # escala de cores ao lado, dentro da página
    tops = sorted(int(r.get("top")) for r in raiz.iter(ns + "region") if r.find(ns + "picture") is not None)
    assert len(set(tops)) < len(tops)                                  # lado a lado (mesma altura)


def test_relatorio_smath_leva_o_passo_a_passo(j, tmp_path):
    """O SMath também recebe o passo a passo da verificação (contas vivas, nucleo/smath_passo)."""
    j.aisc = {}
    feitos = j.gerar_relatorio({"smath": tmp_path / "x.sm"}, ["C1"], [], {"verificar": True})
    texto = feitos["smath"].read_text(encoding="utf-8-sig")
    assert "Verificação pela norma — passo a passo" in texto and "Dados da barra" in texto


def test_passo_a_passo_pior_caso_ou_cada_elemento(j, tmp_path):
    """Pedido (09/dez): "o sap gera um relatório de cada elemento da análise e no caso do pior caso tb" / "permitir
    escolher gerar uma análise de cada elemento ou do pior caso" — no Word, no PowerPoint e no SMath."""
    import docx
    from interface.relatorio_ui import DialogoRelatorio
    from nucleo.passo_a_passo import barras_do_passo
    d = DialogoRelatorio(j, ["C1"], ["Deformada"], tmp_path, "rel", ("word",))
    assert d.dados()["passo"] == "pior"
    d.cb_passo.setCurrentIndex(d.cb_passo.findData("todos"))
    assert d.dados()["passo"] == "todos"
    j.novo("portico")
    j.aisc = j.proj.verificar_aisc("1a", motor="interno")
    assert len({r["secao"] for r in j.aisc.values()}) < len(j.aisc)
    pior, todos = barras_do_passo(j.aisc, "pior"), barras_do_passo(j.aisc, "todos")
    assert [f for f, _ in todos] == sorted(j.aisc) and len(pior) == len({r["secao"] for r in j.aisc.values()})
    for modo, n in (("pior", len(pior)), ("todos", len(todos))):
        s = {"word": tmp_path / f"{modo}.docx", "smath": tmp_path / f"{modo}.sm", "pptx": tmp_path / f"{modo}.pptx"}
        feitos = j.gerar_relatorio(s, [], [], {"passo": modo})
        w = "\n".join(p.text for p in docx.Document(str(feitos["word"])).paragraphs)
        assert w.count("Resumo da verificação (como o Steel Stress Check Information") == n
        assert ("11.7. Verificação desenvolvida de cada elemento" in w) == (modo == "todos")
        sm = feitos["smath"].read_text(encoding="utf-8-sig")
        assert sm.count("ficha, flambagem e interação") == n
