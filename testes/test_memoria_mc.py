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
        ed._tipo_padrao(nm, t)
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
              "APÊNDICE A", "APÊNDICE B", "W250X32.7", "Engaste", "L/300"):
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
    if "ASD" not in norma:
        assert "ν" in texto_normal                                         # G = E/(2·(1 + ν))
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
