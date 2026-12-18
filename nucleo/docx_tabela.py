"""Preencher tabela grande do Word (python-docx) depressa, com o MESMO XML do jeito simples.

O jeito simples — `t.cell(i, j).paragraphs[0].add_run(texto)`, `run.font.size`, `run.bold` — custava:
- t.cell(i, j) refaz a lista de TODAS as células da tabela a cada chamada: O(n²) — a memória do andaime de 4 391
  barras (tabela de razões com 35 mil células) ficou mais de 10 min sem terminar (18/dez);
- cada run com tamanho e negrito passa por ~10 buscas de XML (inserir na ordem do esquema): ~0,15 ms por célula.

Aqui: as células saem direto do XML de cada linha (<w:tc>, como row.cells numa tabela sem mesclas) e a run de
texto simples (sem tab/quebra/espaço nas pontas) é uma cópia de uma run-modelo feita pelo python-docx na primeira
célula de cada tipo (cabeçalho em negrito / corpo), só trocando o texto. Texto que não é simples vai pelo caminho normal. Resultado: o mesmo XML (testes/test_tempo_fluxo)."""
from __future__ import annotations

from copy import deepcopy


def _simples(s: str) -> bool:
    """Texto que o python-docx grava num único <w:t> sem xml:space (sem tab/quebra, sem espaço nas pontas)."""
    return bool(s) and s == s.strip() and all(ch >= " " for ch in s)


def preencher(t, linhas, tamanho_pt: float, larg=None, negrito_cabecalho: bool = True) -> None:
    """Escreve `linhas` (a 1ª = cabeçalho, em negrito) na tabela `t` recém-criada (add_table com o nº de linhas e
    colunas): uma run por célula, fonte `tamanho_pt`, negrito = (linha 0); larg = larguras (cm) por coluna."""
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt
    from docx.table import _Cell
    tam = Pt(tamanho_pt)
    larg_cm = [Cm(x) for x in larg] if larg else None
    modelos: dict = {}
    wt, wtc, wp = qn("w:t"), qn("w:tc"), qn("w:p")
    for i, (tr, lin) in enumerate(zip(t._tbl.tr_lst, linhas)):
        tcs = list(tr.iterchildren(wtc))      # tabela recém-criada, sem mesclas: 1 <w:tc> por coluna (= row.cells)
        neg = negrito_cabecalho and i == 0
        for j, v in enumerate(lin):
            tc = tcs[j]
            if larg_cm:
                tc.width = larg_cm[j]         # = _Cell.width
            s = str(v)
            m = modelos.get(neg)
            if m is not None and _simples(s):
                r = deepcopy(m)
                r.find(wt).text = s
                next(tc.iterchildren(wp)).append(r)
                continue
            r = _Cell(tc, t).paragraphs[0].add_run(s)
            r.font.size = tam
            r.bold = neg
            if m is None and _simples(s):
                modelos[neg] = deepcopy(r._r)
