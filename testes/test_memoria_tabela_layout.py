"""Tabelas da memória (21/dez): largura das colunas pelo conteúdo, cabeçalho repetido em toda folha e tabela curta
sem quebra entre folhas; rótulo do chumbador só na figura dos apoios."""
from __future__ import annotations

from docx.oxml.ns import qn

from nucleo.memoria_calculo.documento import LINHAS_CURTA, _Doc, larguras_conteudo


def test_coluna_curta_estreita_e_longa_larga():
    cab = ["L (mm)", "Tipo"]
    lin = [["6.000", "Pilar de galpão (topo × base)"], ["300", "Viga de piso"]]
    a, b = larguras_conteudo(cab, lin, 8)
    assert a < b                                     # não é tudo igual
    assert sum((a, b)) <= 16.5


def test_tabela_larga_reparte_sem_quebrar_palavra():
    cab = ["Elemento", "Seção", "Tipo", "Comb.", "Situação"]
    lin = [["54–1023 (48 barras)", "U 4 x 1/8 + L 1-1/2 x 1/8", "Viga de piso", "ELS-26", "ATENDE"]] * 3
    lg = larguras_conteudo(cab, lin, 8, util=8.0)
    assert abs(sum(lg) - 8.0) < 1e-6
    cw = 0.16
    assert lg[4] >= len("Situação") * cw            # palavra mais longa da coluna inteira


def _tc(t):
    return [r._tr.trPr for r in t.rows]


def test_cabecalho_repetido_e_curta_inteira():
    d = _Doc("x", "MC")
    t = d.tabela("curta", ["A", "B"], [["1", "2"]] * 5, dividir=False)
    assert t.rows[0]._tr.trPr.find(qn("w:tblHeader")) is not None
    assert all(pr.find(qn("w:cantSplit")) is not None for pr in _tc(t))
    assert t.rows[-2].cells[0].paragraphs[0].paragraph_format.keep_with_next
    assert not t.rows[-1].cells[0].paragraphs[0].paragraph_format.keep_with_next


def test_longa_quebra_mas_repete_cabecalho():
    d = _Doc("x", "MC")
    t = d.tabela("longa", ["A", "B"], [["1", "2"]] * (LINHAS_CURTA + 5), dividir=False)
    assert t.rows[0]._tr.trPr.find(qn("w:tblHeader")) is not None
    assert t.rows[0].cells[0].paragraphs[0].paragraph_format.keep_with_next      # cabeçalho junto da 1ª linha
    assert not t.rows[5].cells[0].paragraphs[0].paragraph_format.keep_with_next


def test_grade_igual_as_larguras():
    d = _Doc("x", "MC")
    t = d.tabela("t", ["Curta", "Coluna com texto bem mais longo"], [["1", "texto longo da segunda coluna"]],
                 dividir=False)
    w = [g.w for g in t._tbl.tblGrid.gridCol_lst]
    assert w[0] < w[1]


def test_rotulo_chumbador_so_na_figura_dos_apoios():
    from pathlib import Path
    src = Path(__file__).resolve().parents[1] / "interface" / "janela"
    rel = (src / "relatorio.py").read_text(encoding="utf-8")
    assert rel.count("chumbadores=True") == 1 and 'img("apoios"' in rel.split("chumbadores=True")[0][-200:]
    assert "_chumb_fig" in (src / "simbolos.py").read_text(encoding="utf-8")
