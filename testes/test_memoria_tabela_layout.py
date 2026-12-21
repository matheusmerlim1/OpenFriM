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
    assert rel.count("chumbadores=True") == 1 and 'img("chumbadores"' in rel.split("chumbadores=True")[0][-200:]
    assert "_chumb_fig" in (src / "simbolos.py").read_text(encoding="utf-8")


def test_secao_do_chumbador_com_profundidade_contas_e_fator(tmp_path):
    """Detalhe do chumbador na memória: tabela do adotado (hef e fator), forças, contas do ACI e quadro de razões."""
    import math
    from pathlib import Path
    from nucleo import chumbadores as CH, modelador as M
    from nucleo.memoria_calculo import secao_chumbador as SC
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="T")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 3000)
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    m.padroes["DEAD"].peso_proprio = 0.0
    m.padroes["DEAD"].tipo = "Dead"
    M.carga_nodal(m, "DEAD", b, (2e3, 0, 5e3, 0, 0, 0))
    M.definir_combinacao(m, "C1", [("DEAD", 1.0)])
    CH.definir(m, a, {"ligacao": "ressalto", "n": 4, "tipo": "pre", "d": "5/8", "material": "F1554-36", "hef": 400,
                      "fc": 25, "bx": 300, "by": 300, "hp": 300, "laje": 150})
    m.arquivo = str(tmp_path / "tubo.$2k")
    p = Projeto(Path(m.arquivo), tmp_path / "trab", m)
    res = CH.resultados(p, [p.rodar("C1", "1a", "interno")])
    assert res[0]["R"] and math.isfinite(res[0]["razao"])
    d = _Doc("x", "MC")
    SC.escrever(d, p, res, {})
    texto = "\n".join(q.text for q in d.d.paragraphs)
    celulas = [c.text for t in d.d.tables for row in t.rows for c in row.cells]
    assert "Profundidade de embutimento adotada hef" in celulas and "400 mm" in celulas
    assert "Fator aplicado às reações" in celulas
    assert "entra 100 mm na laje" in texto and "Razão máxima" in texto
    assert any(c.startswith("aço à tração") for c in celulas)
    assert len(d.d.tables) == 2


def test_tabela_de_barras_e_nos_em_ordem_crescente():
    from nucleo.memoria_calculo.documento import ordenar
    lin = [["943", "a"], ["7", "b"], ["54–1023 (48 barras)", "c"], ["130", "d"]]
    assert [x[0] for x in ordenar(["Barra", "Seção"], lin)] == ["7", "54–1023 (48 barras)", "130", "943"]
    assert ordenar(["Comb.", "x"], lin) == lin                       # outras tabelas: ordem de quem gerou
    d = _Doc("x", "MC")
    t = d.tabela("nós", ["Nó", "Fz"], [["12", "1"], ["3", "2"]], dividir=False)
    assert [r.cells[0].text for r in t.rows[1:]] == ["3", "12"]


def test_tabela_dupla_curta_nao_quebra():
    d = _Doc("x", "MC")
    fora = d.tabela("props", ["Propriedade", "Valor"], [[f"P{k}", "1"] for k in range(14)])
    assert fora.rows[0]._tr.trPr.find(qn("w:cantSplit")) is not None


def test_metades_do_modelo():
    """Identificação em elevação: passada A (fatias em X, vista YZ: nós e barras fora de X), passada B (fatias em
    Y, vista XZ: só barras em X); cada nó/barra numerado numa figura só."""
    import numpy as np
    from types import SimpleNamespace
    from nucleo.figura_metades import barras_na_metade, metades, na_metade, texto_metade
    jn = {k: np.array([1000.0 * (k % 4), 1000.0 * (k // 4), 0.0]) for k in range(16)}
    br_ = {}
    for k in range(16):
        if k % 4 < 3:
            br_[len(br_) + 1] = {"i": k, "j": k + 1}                # em X
        if k < 12:
            br_[len(br_) + 1] = {"i": k, "j": k + 4}                # em Y
    m = SimpleNamespace(juntas=jn, barras=br_)
    partes = metades(m, max_rotulos=20)
    assert {p["camera"] for p in partes} == {"yz", "xz"} and len(partes) >= 3
    P = np.array(list(jn.values()))
    assert sum(na_metade(P, f) for f in partes).tolist() == [1] * 16            # cada nó numa figura
    a = np.array([jn[b["i"]] for b in br_.values()])
    b = np.array([jn[b["j"]] for b in br_.values()])
    assert sum(barras_na_metade(a, b, f) for f in partes).tolist() == [1] * len(br_)
    assert "elevação" in texto_metade(partes[0])


def test_apendices_cargas_e_identificacao():
    from nucleo import modelador as M
    from nucleo.memoria_calculo import secao_apendices as AP
    m = M.novo_modelo()
    m.secoes["S"] = dict(M.secao_catalogo("HSS168.3X6.4", "A36"), SectionName="S")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 3000, 0, 0)
    M.adicionar_barra(m, a, b, "S")
    M.carga_nodal(m, "DEAD", b, (0, 0, -5e3, 0, 0, 0))
    d = _Doc("x", "MC")
    AP.aplicacao_cargas(d, m, {}, "APÊNDICE B – APLICAÇÃO DOS CARREGAMENTOS")
    AP.identificacao(d, m, {}, "APÊNDICE A – IDENTIFICAÇÃO DOS ELEMENTOS")
    texto = "\n".join(q.text for q in d.d.paragraphs)
    assert "APLICAÇÃO DOS CARREGAMENTOS" in texto and "DEAD" in texto and "Resultante" in texto


def test_tabela_dupla_longa_pode_quebrar():
    """Regressão (21/dez): a lista de 2 500 barras sumia do PDF com a linha externa presa numa folha."""
    d = _Doc("x", "MC")
    fora = d.tabela("barras", ["Barra", "Nó I"], [[str(k), "1"] for k in range(200)])
    assert fora.rows[0]._tr.trPr is None or fora.rows[0]._tr.trPr.find(qn("w:cantSplit")) is None
