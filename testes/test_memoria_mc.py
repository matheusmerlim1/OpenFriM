"""Memória de cálculo completa (nucleo/memoria_mc) — formato das memórias da equipe (capa, listas, sumário,
metodologia, materiais, seções, apoios, modelo, carregamentos, combinações, resultados, verificação pela norma com as
fórmulas desenvolvidas, flechas, reações, conclusão, apêndices). Pórtico modelado pelo programa, analisado e
documentado por norma (NBR 8800, AISC 360, AISC ASD/API)."""
import zipfile

import numpy as np
import pytest

from testes.test_simulacoes import (XZ, analisar, app, combinacao, desenhar, distribuida, fixar, forca_nos, j)  # noqa: F401
from nucleo import memoria_mc

B, H = 6000.0, 3500.0


def portico(j, norma):
    pil = [((x, 0.0), H, 90) for x in (0, B)]
    m = desenhar(j, XZ, pil + [((0.0, H), B, 0)], "W250X32.7")
    fixar(j, [(0, 0, 0), (B, 0, 0)], "Engaste")
    distribuida(j, "SC", [(B / 2, 0, H)], 12.0)
    forca_nos(j, "VENTO", [(0, 0, H)], (10.0, 0, 0))
    ed = j.editor
    for nm, t in (("DEAD", "Dead"), ("SC", "Live"), ("VENTO", "Wind")):
        ed.m.padroes[nm].tipo = t
        ed._editou()
    ed.cb_norma.setCurrentText(norma)
    if norma.startswith("AISC 360"):                                   # sem gerador: a combinação é do usuário
        combinacao(j, "C1")
        combos = ["C1"]
    else:
        combos = ed._gerar_combos()
    analisar(j, combos + ["DEAD", "SC", "VENTO"])
    return m, combos


def texto_docx(arq) -> str:
    with zipfile.ZipFile(arq) as z:
        return z.read("word/document.xml").decode("utf-8")


@pytest.mark.parametrize("norma, marca, flamb", [("NBR 8800:2008", "5.5.1.2", "5.3.3.2"), ("AISC 360-16", "H1-1", "F2-5"),
                                                 ("AISC ASD 1989", "E2-", "F1-2")])
def test_memoria_completa_pela_janela(j, tmp_path, norma, marca, flamb):
    m, combos = portico(j, norma)
    dados = {"numero": "MC-TESTE-001", "titulo": "Pórtico de teste", "cliente": "Cliente X", "elaborado": "Fulano",
             "limite_flecha": 300, "documentos": "DE-001 Arranjo\nET-002 Especificação", "verificar": True}
    feitos = j.gerar_relatorio({"word": tmp_path / "mc.docx"}, combos, ["Deformada", "Esforço M3",
                                                                       "Tensão de von Mises"], dados)
    assert j.aisc and set(j.aisc) == set(m.barras)                     # verificou pela norma antes de escrever
    x = texto_docx(feitos["word"])
    for t in ("MC-TESTE-001", "Cliente X", "Fulano", "DE-001 Arranjo", "INTRODUÇÃO", "REFERÊNCIAS", "METODOLOGIA",
              "MATERIAIS", "SEÇÕES", "CONDIÇÕES DE CONTORNO", "MODELO ESTRUTURAL", "CARREGAMENTOS",
              "COMBINAÇÕES", "RESULTADOS", "Verificação de deformação", "Reações de apoio", "CONCLUSÃO",
              "APÊNDICE A", "APÊNDICE B", "W250X32.7", "Engaste", "L/350", "Anexo C", "Barras rotuladas"):
        assert t in x, t
    assert 'TOC \\o "1-3"' in x and 'TOC \\h \\z \\c "Figura"' in x and "SEQ Tabela" in x
    assert x.count("<m:oMath>") > 30                                   # fórmulas como equações do Word
    assert marca in x                                                  # equação própria da norma
    assert "Verificação desenvolvida" in x and "ATENDE" in x
    # passo a passo no Word (09/dez): ficha como a do SAP2000, flambagem e interação, tudo em equação do Word
    for t in ("Steel Stress Check Information", "Propriedades da seção", "Comprimentos e fatores",
              "Flambagem e resistências", flamb):
        assert t in x, t
    import re
    texto_normal = " ".join(re.findall(r"<m:t[^>]*>([^<]*)</m:t>", x))
    assert not re.search(r"[A-Za-z]\.[a-z]{1,3}", texto_normal)      # nenhuma fórmula caiu para texto cru (F.y)
    assert " nu" not in texto_normal
    if "NBR" in norma:
        assert "ν" in texto_normal                                         # G = E/(2·(1 + ν))
    elif "360" in norma:
        assert "11 200  ksi" in texto_normal           # G = 11 200 ksi como o SAP2000 (erros-29/30)
    with zipfile.ZipFile(feitos["word"]) as z:
        figs = [n for n in z.namelist() if n.startswith("word/media/")]
        assert len(figs) >= 6 + 3 + len(combos)                         # modelo, apoios, cargas, resultados
        assert "PAGE" in z.read("word/footer1.xml").decode()           # Folha X de Y
    pasta = tmp_path / "imagens"
    for k in ("iso", "planta", "elevacao", "numeracao", "apoios", "cargas - SC", "razao"):
        assert (pasta / f"{k}.png").exists(), k
    assert not (j.cb_vista.currentText() == "Cargas")                  # a tela não mudou


def test_flecha_relativa_desconta_a_corda(j):
    """Viga biapoiada com carga uniforme: flecha relativa = 5qL⁴/384EI (+ cortante), igual à absoluta — e numa
    barra que só se desloca de corpo rígido a flecha relativa é zero."""
    from testes.test_simulacoes import props
    L, q = 6000.0, 10.0
    m = desenhar(j, XZ, [((0.0, 0.0), L, 0)], "W250X32.7")
    fixar(j, [(0, 0, 0)], "Rótula (fixo)")
    fixar(j, [(L, 0, 0)], "Rótula (fixo)")
    distribuida(j, "Q", [(L / 2, 0, 0)], q)
    rod, = analisar(j, ["Q"])
    s, E, _ = props(m, "W250X32.7")
    f = memoria_mc.flechas(j.proj, rod)
    (dlt, Lb, x), = f.values()
    G = E / 2.6
    esperado = 5 * q * L ** 4 / (384 * E * s["I33"]) + q * L ** 2 / (8 * G * s["AS2"])
    assert Lb == pytest.approx(L)
    assert dlt == pytest.approx(esperado, rel=2e-2)
    assert x == pytest.approx(L / 2, abs=L / 8)


def test_resultante_dos_padroes(j):
    m = desenhar(j, XZ, [((0.0, 0.0), 4000.0, 0)], "W250X32.7")
    distribuida(j, "Q", [(2000.0, 0, 0)], 5.0)
    forca_nos(j, "F", [(0, 0, 0)], (3.0, 0, -2.0))
    assert memoria_mc.resultantes_padrao(m, "Q") == pytest.approx([0, 0, -20.0], abs=1e-6)
    assert memoria_mc.resultantes_padrao(m, "F") == pytest.approx([3.0, 0, -2.0], abs=1e-6)
    assert memoria_mc.nome_apoio((True,) * 6) == "Engaste"
    assert memoria_mc.nome_apoio((True, False, True, False, False, False)) == "Restrito em U1 U3"


def test_dialogo_guarda_capa(j):
    from interface.relatorio_ui import DialogoRelatorio
    d = DialogoRelatorio(j, ["C1"], ["Deformada"], j.proj.pasta_trabalho if j.proj else ".", "x",
                         dados={"numero": "MC-9", "limite_flecha": 250, "verificar": False})
    assert d.ed["numero"].text() == "MC-9" and d.sp_flecha.value() == 250 and not d.ck_verificar.isChecked()
    d.ed["cliente"].setText("Y")
    assert d.dados()["cliente"] == "Y" and d.dados()["limite_flecha"] == 250
    d.ck["word"].setChecked(False)
    assert not d.gb_mc.isEnabled()


def test_dialogo_registro_art_opcionais(j):
    """Registro profissional e ART (fictícios) são opcionais e vão para os dados da capa."""
    from interface.relatorio_ui import DialogoRelatorio
    d = DialogoRelatorio(j, ["C1"], ["Deformada"], ".", "x", dados={"registro": "CREA-XX 000000"})
    assert d.ed["registro"].text() == "CREA-XX 000000" and d.ed["art"].text() == ""
    d.ed["art"].setText("0000000000")
    assert d.dados()["art"] == "0000000000"
    assert d.dados()["criterio_flecha"] == "anexo_c" and not d.sp_flecha.isEnabled() and d.cb_viga.isEnabled()
    d.cb_crit.setCurrentIndex(d.cb_crit.findData("barra"))
    assert d.sp_flecha.isEnabled() and not d.cb_viga.isEnabled() and d.dados()["criterio_flecha"] == "barra"
    d.sp_razao.setValue(0.9)
    assert d.dados()["razao_rotulo"] == pytest.approx(0.9)


def test_numeros_inteiros_nao_perdem_zeros():
    """Regressão (09/dez): _n tirava os zeros de inteiros — E = 200000 saía '2' e L/360 saía 'L/36'."""
    assert memoria_mc._n(200000, 0) == "200000" and memoria_mc._n(6000, 0) == "6000"
    assert memoria_mc._n(360, 0) == "360" and memoria_mc._n(2.50, 2) == "2.5" and memoria_mc._n(-0.0) == "0"


def test_unidade_composta_com_ponto():
    """Regressão: 'kN*'m saía 'kN m'; agora 'kN·m'. E nada de |x| ou max(;) cru nas fórmulas da memória."""
    from nucleo.equacao_word import omml
    assert "·m" in omml("M = 2.5'kN*'m")
    import inspect
    fonte = inspect.getsource(memoria_mc)
    assert '"sigma = |' not in fonte and "max(V.2" not in fonte


@pytest.mark.parametrize("norma", ["NBR 8800:2008", "AISC 360-16", "AISC ASD 1989"])
def test_powerpoint_com_passo_a_passo(j, tmp_path, norma):
    """Pedido (09/dez): o passo a passo também no PowerPoint — ficha como a do SAP, flambagem e interação, em
    quantos slides precisar, com índices de verdade (subscrito) nas fórmulas."""
    import pptx
    from pptx.util import Inches
    m, combos = portico(j, norma)
    feitos = j.gerar_relatorio({"pptx": tmp_path / "r.pptx"}, combos, ["Deformada"], {"verificar": True})
    assert j.aisc                                                         # verificou antes, mesmo só com o pptx
    ap = pptx.Presentation(str(feitos["pptx"]))
    titulos = [s.shapes.title.text for s in ap.slides]
    passo = [k for k, t in enumerate(titulos) if t.startswith("Barra ")]
    assert passo and any("(cont.)" in titulos[k] for k in passo)          # mais de um slide por barra
    textos, sub = [], 0
    for k in passo:
        for sh in ap.slides[k].shapes:
            assert sh.top + sh.height <= ap.slide_height + Inches(0.05), (titulos[k], sh.name)   # nada fora do slide
            if sh.has_text_frame:
                textos.append(sh.text_frame.text)
                sub += sh.text_frame._txBody.xml.count('baseline="-25000"')
            if sh.has_table:
                textos.append(" ".join(c.text for r in sh.table.rows for c in r.cells))
    t = "\n".join(textos)
    for x in ("Propriedades da seção", "Comprimentos e fatores", "Flambagem e resistências", "ATENDE"):
        assert x in t, x
    assert sub > 20 and ".y" not in t                                     # Fy com y subscrito, não "F.y"
    secoes = {r["secao"] for r in j.aisc.values()}
    assert len({titulos[k].split(" — ")[1] for k in passo}) == len(secoes)   # uma barra por seção


def test_powerpoint_analises_de_varios_angulos_em_pecas_editaveis(j, tmp_path, monkeypatch):
    """Pedido (09/dez): no PowerPoint, cada análise com imagens de vários ângulos (superior, frontal, perspectiva,
    isométrica) e as peças separadas — título, texto do resultado, cada imagem e a escala de cores — para editar."""
    import hashlib

    import pptx
    import pyvista as pv
    m, combos = portico(j, "NBR 8800:2008")
    barras_de_cor, cabecalhos = [], []
    orig_bar, orig_cab = pv.Plotter.add_scalar_bar, j._cabecalho
    monkeypatch.setattr(pv.Plotter, "add_scalar_bar", lambda *a, **k: (barras_de_cor.append(1), orig_bar(*a, **k))[1])
    monkeypatch.setattr(j, "_cabecalho", lambda pl, cab: (cabecalhos.append(cab), orig_cab(pl, cab))[1])
    huds, orig_hud = [], j.hud.desenhar                                  # barra de vista (lupa, cubos) fora da imagem
    monkeypatch.setattr(j.hud, "desenhar", lambda pl: (huds.append(pl is not j.vista) if pl is not j.vista else None,
                                                       orig_hud(pl))[1])
    vistas = ["Deformada", "Tensão de von Mises"]
    feitos = j.gerar_relatorio({"pptx": tmp_path / "r.pptx"}, combos[:1], vistas, {"verificar": False})
    assert not barras_de_cor and set(cabecalhos) == {""}                 # nada "queimado" nas imagens
    assert not huds
    ap = pptx.Presentation(str(feitos["pptx"]))
    sl = [s for s in ap.slides if s.shapes.title.text in {f"{combos[0]} — {v}" for v in vistas}]
    assert len(sl) == 2
    for s in sl:
        nomes = [sh.name for sh in s.shapes]
        fotos = [sh for sh in s.shapes if sh.shape_type == 13]
        assert [f.name for f in fotos] == [f"Imagem — {n}" for n in ("Superior", "Frontal", "Perspectiva", "Isométrica")]
        assert len({hashlib.md5(f.image.blob).hexdigest() for f in fotos}) == 4      # ângulos diferentes
        assert all(f"Legenda da imagem — {n}" in nomes for n in ("Superior", "Frontal", "Perspectiva", "Isométrica"))
        assert "Resultado (texto)" in nomes
        tt = s.shapes.title                                               # título visível, na largura do slide
        assert tt.width > ap.slide_width * 0.8 and tt.text_frame.text
        txt = next(sh for sh in s.shapes if sh.name == "Resultado (texto)").text_frame.text
        assert combos[0] in txt
        g = next(sh for sh in s.shapes if sh.name == "Legenda (escala de cores)")
        internos = [x.name for x in g.shapes]
        assert sum(n.startswith("Legenda — faixa") for n in internos) >= 8 and "Legenda — máx./mín." in internos
        assert any(n.startswith("Legenda — valor") for n in internos)
        for sh in s.shapes:                                               # tudo dentro do slide
            assert sh.left >= 0 and sh.left + sh.width <= ap.slide_width and sh.top + sh.height <= ap.slide_height
    assert not j._limpa_fig and j._titulo_fig is None                    # a tela volta ao normal


def test_aparar_margens(tmp_path):
    from PIL import Image, ImageDraw

    from nucleo.pptx_analises import aparar_margens
    arq = tmp_path / "a.png"
    im = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(im).rectangle((100, 120, 199, 159), fill="red")
    im.save(arq)
    w, h = aparar_margens(arq, folga=0.0)
    assert (w, h) == (108, 48)                       # 100×40 do desenho + 4 px de cada lado
    branco = tmp_path / "b.png"
    Image.new("RGB", (50, 40), "white").save(branco)
    assert aparar_margens(branco) == (50, 40)         # sem desenho: não corta


def test_figura_da_razao_rotula_so_acima_do_limite(j, tmp_path):
    """Memória (20/dez): rótulo "barra: razão" em cada barra com razão > limite e em nenhuma outra; a tela não muda."""
    portico(j, "NBR 8800:2008")
    j.aisc = j.proj.verificar_aisc("1a", True, "interno")
    raz = sorted(r["razao"] for r in j.aisc.values())
    lim = (raz[0] + raz[-1]) / 2
    j.imagem_analise(tmp_path / "razao.png", j.cb_combo.currentText(), "Razão (norma)", (800, 500), "iso",
                     razao_limite=lim)
    acima = {f for f, r in j.aisc.items() if r["razao"] > lim}
    assert acima and {f for f, _ in j._rotulos_razao} == acima
    assert j._razao_limite_fig is None and j._tam_rotulo_fig is None


def test_memoria_deformacao_anexo_c_lado_a_lado_sem_nota(j, tmp_path):
    m, combos = portico(j, "NBR 8800:2008")
    feitos = j.gerar_relatorio({"word": tmp_path / "mc.docx"}, combos, ["Deformada"],
                               {"numero": "MC-1", "titulo": "T", "elaborado": "Fulano", "verificar": True})
    assert any(c.startswith("ELS-") for c in m.combos)                 # combinação de serviço criada no modelo
    import docx
    d = docx.Document(str(feitos["word"]))
    x = texto_docx(feitos["word"])
    assert "Deslocamentos em serviço por elemento" in x and "NOTA" not in x and "rev." not in x
    lado = [t for t in d.tables if len(t.columns) == 2 and "<m:oMath" in t.cell(0, 1)._element.xml
            and "graphicData" in t.cell(0, 0)._element.xml]
    assert lado                                                        # figura | contas
    assert "Índice de revisões" not in x


def test_dialogo_relatorio_combos_novos_nao_cortam(j):
    """Critério de flecha e tipo de viga (Anexo C) cabem inteiros nos combos do diálogo do relatório."""
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication
    from interface.relatorio_ui import DialogoRelatorio
    d = DialogoRelatorio(j, ["C1"], ["Deformada"], ".", "x", dados={})
    d.show()
    QApplication.processEvents()
    for cb in (d.cb_crit, d.cb_viga):
        fm = QFontMetrics(cb.font())
        larg = max(fm.horizontalAdvance(cb.itemText(k)) for k in range(cb.count()))
        assert cb.width() >= larg + 20, (cb.width(), larg)
    d.close()


def test_seta_concentrada_em_destaque_so_na_memoria(j, tmp_path):
    """Memória (20/dez): força concentrada em vermelho forte, grossa, comprimento ≈ 9 % do modelo, rótulo
    "Q = … kN" e marca no nó; a tela continua com a seta fina."""
    from interface.janela.simbolos import COR_SETA_FIG
    portico(j, "NBR 8800:2008")
    j.imagem_analise(tmp_path / "cargas.png", "VENTO", "Cargas", (800, 500), "iso", marcar={"valores": True},
                     setas_memoria=True)
    info = j._setas_fig_info
    assert len(info) == 1 and info[0][1].startswith("Q = 10") and info[0][1].endswith("kN")
    assert np.allclose(info[0][0], (0, 0, H)) and COR_SETA_FIG == "#d50000"
    assert j._setas_fig is False
    j.cb_combo.setCurrentText("VENTO")
    j.cb_vista.setCurrentText("Cargas")
    j.desenhar()
    assert j._setas_fig_info == []


def test_conclusao_logo_depois_das_referencias(j, tmp_path):
    """20/dez: a CONCLUSÃO vem no início (depois das REFERÊNCIAS): se atende, fatores aplicados e resumo por perfil."""
    import docx
    m, combos = portico(j, "NBR 8800:2008")
    dados = {"numero": "MC-T", "titulo": "T", "verificar": True, "criterios": "Coeficiente dinâmico ψ = 1,15"}
    feitos = j.gerar_relatorio({"word": tmp_path / "mc.docx"}, combos, ["Deformada"], dados)
    d = docx.Document(str(feitos["word"]))
    h1 = [p.text for p in d.paragraphs if p.style.name == "Heading 1"]
    assert h1.index("3. CONCLUSÃO") == h1.index("2. REFERÊNCIAS") + 1 and "4. METODOLOGIA" in h1
    assert sum("CONCLUSÃO" in t for t in h1) == 1                      # não repete no fim
    ps = [p.text for p in d.paragraphs]
    i = ps.index("3. CONCLUSÃO")
    assert ps[i + 1].startswith("A estrutura ")
    x = texto_docx(feitos["word"])
    for t in ("Critérios e fatores aplicados", "γa1 = 1,10", "ψ = 1,15", "Resumo dos resultados", "W250X32.7"):
        assert t in x, t
    assert x.index("Critérios e fatores aplicados") < x.index("METODOLOGIA")
