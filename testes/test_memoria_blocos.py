"""Blocos da memória de cálculo (20/dez): capa sem/com revisão, mesma pessoa, registro e ART, legenda "onde:" de toda
equação, resumo dos links, carregamento lado a lado (figura ≤ 7,5 cm, sem quebra entre título e figura), tabela por
perfil e texto justificado. Valores fictícios."""
from __future__ import annotations

from types import SimpleNamespace

from nucleo.memoria_calculo import blocos
from nucleo.memoria_calculo.constantes import EQ_GERAIS, EQ_KL_GLOBAL
from nucleo.memoria_calculo.documento import _Doc
from nucleo.memoria_calculo.simbolos import descricao, tokens

DADOS = {"numero": "MC-0", "titulo": "Teste", "cliente": "", "projeto": "", "elaborado": "Fulano de Tal"}


def _texto(doc) -> str:
    out = [p.text for p in doc.d.paragraphs]
    for t in doc.d.tables:
        for c in t._cells:
            out.append(c.text)
    return "\n".join(out)


def test_capa_sem_revisao_nao_tem_indice_nem_linha():
    doc = _Doc("Teste", "MC-0")
    blocos.capa(doc, dict(DADOS), "20/12/2026", "m.json")
    x = _texto(doc)
    assert "Índice de revisões" not in x and "Revisão" not in x
    assert len(doc.d.tables) == 1


def test_capa_com_revisao_mantem_indice():
    doc = _Doc("Teste", "MC-0")
    blocos.capa(doc, {**DADOS, "revisao": "0"}, "20/12/2026", "m.json")
    x = _texto(doc)
    assert "Índice de revisões" in x and "Revisão" in x and "Emissão original" in x
    assert len(doc.d.tables) == 2


def test_mesma_pessoa_e_registro_art_ficticios():
    p = dict(blocos.pessoas({**DADOS, "registro": "CREA-XX 000000", "art": "0000000000"}))
    assert p["Autor"] == "Fulano de Tal (CREA-XX 000000; ART nº 0000000000)"
    assert p["Verificador"] == p["Aprovador"] == p["Autor"]
    p = dict(blocos.pessoas({**DADOS, "verificado": "Beltrano"}))
    assert p["Verificador"] == "Beltrano" and p["Aprovador"] == "Fulano de Tal"


def _equacoes():
    for lst in EQ_GERAIS.values():
        for _, expr in lst:
            yield expr
    yield EQ_KL_GLOBAL[1]


def test_toda_variavel_das_equacoes_tem_legenda():
    falta = sorted({t for e in _equacoes() for t in tokens(e) if descricao(t) is None})
    assert not falta, falta


def test_onde_uma_linha_por_simbolo():
    doc = _Doc("Teste", "MC-0")
    blocos.onde(doc, EQ_KL_GLOBAL[1])
    linhas = [p.text for p in doc.d.paragraphs]
    assert linhas[0] == "onde:" and len(linhas) == 1 + len(tokens(EQ_KL_GLOBAL[1]))
    assert all(" — " in s for s in linhas[1:])


def test_resumo_links_agrupa():
    barras = {"1": {"i": "a", "j": "b", "secao": "U"}, "2": {"i": "c", "j": "d", "secao": "L"},
              "3": {"i": "e", "j": "f", "secao": "U"}, "4": {"i": "g", "j": "h", "secao": "L"}}
    links = {"k1": {"i": "a", "j": "c", "prop": "R"}, "k2": {"i": "e", "j": "g", "prop": "R"}}
    m = SimpleNamespace(barras=barras, links=links, props_link={"R": {"gdl": [True] * 6}})
    r = blocos.resumo_links(m)
    assert len(r) == 1 and r[0][0] == "Link rígido" and r[0][1] == 2 and "L" in r[0][2] and "U" in r[0][2]


def _figura(tmp_path):
    from PIL import Image
    arq = tmp_path / "fig.png"
    Image.new("RGB", (400, 600), "white").save(arq)                  # alta: tem de ser reduzida
    return arq


def test_carregamento_lado_a_lado_tres_casos(tmp_path):
    from docx.shared import Cm
    doc = _Doc("Teste", "MC-0")
    fig = _figura(tmp_path)
    for p in ("C1", "C2", "C3"):
        doc.titulo(f"Carregamento {p}", 2)
        doc.d.paragraphs[-1].paragraph_format.keep_with_next = True
        blocos.lado_a_lado(doc, fig, f"Carregamento {p}", f"{p} — forças", ["Nó", "F3 (kN)"], [["1", "-14,71"]])
    assert len(doc.d.tables) == 3
    for t in doc.d.tables:
        assert len(t.columns) == 2 and len(t.cell(0, 1).tables) == 1   # figura | tabela de forças
        for c in t._cells:
            for par in c.paragraphs:
                assert par.paragraph_format.keep_with_next
        for img in t.cell(0, 0)._element.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
                                              "extent"):
            assert int(img.get("cy")) <= Cm(blocos.ALTURA_FIG_CM) + 1
    titulos = [p for p in doc.d.paragraphs if p.text.startswith("Carregamento")]
    assert len(titulos) >= 3 and all(p.paragraph_format.keep_with_next for p in titulos[:3])


def test_lado_a_lado_sem_figura_vira_tabela():
    doc = _Doc("Teste", "MC-0")
    blocos.lado_a_lado(doc, None, "x", "C1 — forças", ["Nó", "F3"], [["1", "2"]])
    assert len(doc.d.tables) == 1 and len(doc.d.tables[0].columns) == 2


def test_tabela_por_perfil_e_justificado():
    doc = _Doc("Teste", "MC-0")
    aisc = {"1": {"razao": 0.7, "secao": "C", "combo": "C1", "L": 1830.0,
                  "detalhes": {"razoes_normas": {"NBR 8800:2008": 0.7, "NBR 14762:2010": 0.88},
                               "kl_global": {"lambda": 3.86, "KL2": 1830.0}}},
            "2": {"razao": 0.2, "secao": "C", "combo": "C1", "L": 500.0, "detalhes": {}}}
    blocos.tabela_por_perfil(doc, aisc)
    x = _texto(doc)
    assert "flambagem global" in x and "0,88" in x
    doc.par("Texto corrido.")
    blocos.justificar(doc)
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    assert doc.d.paragraphs[-1].alignment == WD_ALIGN_PARAGRAPH.JUSTIFY



def test_tabela_longa_e_estreita_vira_duas_lado_a_lado():
    doc = _Doc("Teste", "MC-0")
    lin = [[str(k), "U 4x1/8", "0,512", "OK"] for k in range(30)]
    fora = doc.tabela("Razões", ["Barra", "Seção", "Razão", "Sit."], lin)
    assert len(fora.columns) == 2 and len(fora.rows) == 1
    a, b = fora.cell(0, 0).tables[0], fora.cell(0, 1).tables[0]
    assert len(a.rows) == len(b.rows) == 16 and a.cell(0, 0).text == b.cell(0, 0).text == "Barra"
    from docx.oxml.ns import qn
    assert a.rows[0]._tr.trPr.find(qn("w:tblHeader")) is not None     # cabeçalho repetido na quebra de página
    assert [a.cell(1, 0).text, b.cell(1, 0).text] == ["0", "15"]


def test_tabela_larga_ou_curta_fica_inteira():
    doc = _Doc("Teste", "MC-0")
    t = doc.tabela("Curta", ["Barra", "Razão"], [["1", "0,5"]] * 10)
    assert len(t.columns) == 2 and len(t.rows) == 11
    cab = [f"Coluna larga {k}" for k in range(9)]
    t = doc.tabela("Larga", cab, [[f"valor {k} comprido" for k in range(9)]] * 30)
    assert len(t.columns) == 9 and len(t.rows) == 31


def test_figura_e_contas_lado_a_lado(tmp_path):
    from docx.shared import Cm
    doc = _Doc("Teste", "MC-0")
    t = blocos.figura_e_contas(doc, _figura(tmp_path), "Deslocamento", [("Delta = 1'mm", "  (x)"),
                                                                          ("1'mm <= 2'mm", "  → ATENDE")])
    assert len(t.columns) == 2 and "<m:oMath" in t.cell(0, 1)._element.xml
    for img in t.cell(0, 0)._element.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
                                          "extent"):
        assert int(img.get("cy")) <= Cm(blocos.ALTURA_FIG_CM) + 1


def test_rotuladas_acima_do_limite_ou_5_maiores():
    from nucleo.memoria_calculo.razao_rotulos import rotuladas
    aisc = {f: {"razao": r} for f, r in zip(range(1, 9), (0.9, 0.81, 0.8, 0.5, 0.4, 0.3, 0.2, 0.1))}
    assert [f for f, _ in rotuladas(aisc, 0.80)] == [1, 2]
    assert [f for f, _ in rotuladas(aisc, 0.95)] == [1, 2, 3, 4, 5]


def test_regiao_ampliada_so_quando_rotulos_juntos():
    """20/dez: rótulos da razão amontoados numa parte do modelo → vista ampliada; espalhados ou poucos → não."""
    from types import SimpleNamespace
    import numpy as np
    from nucleo.memoria_calculo.razao_rotulos import regiao_ampliada
    juntas = {k: np.array([1000.0 * k, 0.0, 0.0]) for k in range(11)}
    barras = {k: {"i": k, "j": k + 1} for k in range(10)}
    m = SimpleNamespace(juntas=juntas, barras=barras)
    cx = regiao_ampliada(m, [0, 1, 2])
    assert cx is not None and cx[0] < 0 < 3000 < cx[1] < 10000
    assert regiao_ampliada(m, [0, 5, 9]) is None                     # espalhadas: a vista inteira basta
    assert regiao_ampliada(m, [0, 1]) is None                        # poucos rótulos
