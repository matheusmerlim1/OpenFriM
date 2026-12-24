"""Memória de cálculo resumida (.docx) do que foi rodado na interface: modelo, análises, reações, verificação AISC
360-16 por barra e as figuras salvas da vista 3D."""
from __future__ import annotations

from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Cm, Pt

from .projeto import ANALISES, Projeto
from . import projeto_rodadas as PR


def br(v, casas: int = 2) -> str:
    if v is None:
        return "–"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _tabela(d, cab, linhas, larg=None):
    t = d.add_table(rows=1, cols=len(cab))     # as linhas: preencher
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    from nucleo.docx_tabela import preencher       # mesmo XML, sem o O(n²) de t.cell (18/dez)
    preencher(t, [cab] + linhas, 8.5, larg)
    d.add_paragraph()
    return t


def gerar(proj: Projeto, saida: str | Path, aisc: dict | None = None, figuras: list[tuple[str, str]] = (),
          titulo: str = "Memória de cálculo estrutural", secoes_extra=None) -> Path:
    """figuras = [(arquivo .png, legenda)]; secoes_extra(doc) = seções a mais antes das figuras (relatório da análise)."""
    saida = Path(saida)
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = "Arial"
    st.font.size = Pt(10)
    for s in d.sections:
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.0)
    d.add_heading(titulo, 0)
    d.add_paragraph(f"Modelo: {proj.resumo()}.")
    d.add_paragraph("Análise feita no OpenSees (Pacific Earthquake Engineering Research Center, UC Berkeley) pela "
                    "interface de código aberto opensees-interface; modelo lido do arquivo do SAP2000 (.$2k) — mesma "
                    "geometria, seções, liberações, cargas e combinações. Esforços e deslocamentos no padrão do SAP2000 "
                    "(eixos locais 1-2-3; kN, kN·m, mm).")

    d.add_heading("1. Análises", 1)
    lin = []
    for (c, a), rod in PR.em_ordem(proj):
        extra = ""
        if a == "flamb" and rod.modos:
            extra = "λ = " + "; ".join(br(l) for l, _ in rod.modos[:3])
        elif a == "inel2":
            extra = f"carga limite (critério 20 %) = {br(rod.fator_limite())}"
        elif rod.final.desloc is not None:
            extra = f"δmáx = {br(abs(proj.deslocamentos_sap(rod)[:, :3]).max())} mm"
        lin.append([c, ANALISES.get(a, a), "OpenSees" if rod.motor == "opensees" else "solver interno",
                    br(rod.segundos, 1), extra])
    if lin:
        _tabela(d, ["Comb.", "Análise", "Motor", "Tempo (s)", "Resultado"], lin, [1.6, 4.5, 2.8, 1.8, 6.3])
    else:
        d.add_paragraph("Nenhuma análise rodada.")

    reac = [(c, proj.reacoes(rod)) for (c, a), rod in PR.em_ordem(proj) if a == "1a"]
    if reac:
        d.add_heading("2. Reações de apoio (1ª ordem)", 1)
        for c, rr in reac:
            d.add_paragraph(f"Combinação {c}").runs[0].bold = True
            _tabela(d, ["Junta", "F1 (kN)", "F2 (kN)", "F3 (kN)", "M1 (kN·m)", "M2 (kN·m)", "M3 (kN·m)"],
                    [[r["Joint"]] + [br(r[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")] for r in rr])

    if aisc:
        d.add_heading(f"3. Verificação {next(iter(aisc.values())).get('norma', 'AISC 360-16')}", 1)
        metodo = next(iter(aisc.values()))["metodo"]
        d.add_paragraph(f"Método {metodo}; interação força normal + flexão pelo Capítulo H (H1-1a/b), compressão pelo "
                        "Capítulo E, flexão pelo Capítulo F; comprimento destravado = comprimento da barra no SAP2000.")
        _tabela(d, ["Barra", "Seção", "L (mm)", "Razão", "Equação", "Comb.", "Estação (mm)", "Situação"],
                [[f, r["secao"], br(r["L"], 0), br(r["razao"], 3), r["eq"], r["combo"], br(r["estacao"], 0),
                  "OK" if r["razao"] <= 1.0 else "NÃO ATENDE"] for f, r in sorted(aisc.items())],
                [1.2, 2.6, 1.6, 1.4, 1.8, 1.3, 2.0, 2.2])
        pior = max(aisc.items(), key=lambda kv: kv[1]["razao"])
        d.add_paragraph(f"Maior razão: {br(pior[1]['razao'], 3)} na barra {pior[0]} ({pior[1]['secao']}, "
                        f"combinação {pior[1]['combo']}).")

    if secoes_extra is not None:
        secoes_extra(d)
    if figuras:
        d.add_heading("4. Figuras", 1)
        for arq, leg in figuras:
            d.add_picture(str(arq), width=Cm(16))
            d.add_paragraph(leg).runs[0].italic = True
    saida.parent.mkdir(parents=True, exist_ok=True)
    from nucleo.idioma.documentos import traduzir_docx
    traduzir_docx(d)                                   # outro idioma (nucleo/idioma); português: nada
    from nucleo.docx_salvar import salvar
    salvar(d, str(saida))                              # PNG sem recompressão (r28)
    return saida
