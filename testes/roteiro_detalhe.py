"""Roteiro do detalhamento completo pela interface (testes/cenario_usuario_detalhe.Cenario): a pessoa abre a aba
9 Detalhamento, põe os balões e as notas gerais, chama os detalhes A (base do pilar) e B (nó do topo) na vista
frontal, cota, põe uma solda, liga os Detalhes de ligação, arrasta um detalhe e desfaz, apaga um balão e desfaz,
troca as linhas ocultas e exporta PDF e DXF. Genérico: serve para qualquer modelo com vista frontal (o galpão
sintético dos testes e as cópias locais dos projetos, na gravação do vídeo)."""
from __future__ import annotations

import os

import numpy as np
from PySide6.QtCore import Qt

from nucleo import idioma as I


def _frontal(ed):
    for k, fo in enumerate(ed.des.folhas):
        v = next((v for v in fo.vistas if v.id.endswith("frontal") and not getattr(v, "circulo", None)), None)
        if v is not None:
            return k, v
    raise LookupError("sem vista frontal")


def _no_perto(ed, v, rel):
    """Ponta de barra da vista mais perto do ponto relativo (0..1, 0..1) da caixa dela → papel."""
    from nucleo.detalhe import ampliado as AM
    pts = v.geo.eixos.reshape(-1, 2)
    x0, y0, x1, y1 = v.geo.caixa
    p = pts[np.argmin(((pts - [x0 + rel[0] * (x1 - x0), y0 + rel[1] * (y1 - y0)]) ** 2).sum(1))]
    return AM.no_papel(v, *p)


def roteiro_completo(c, pasta: str) -> dict:
    """Faz o roteiro na janela de c (Cenario); → {"pdf", "dxf", "folhas"}."""
    c.legenda(I.t("Aba 9 Detalhamento: as folhas saem do modelo"))
    c.aba()
    ed = c.ed
    c.legenda(I.t("Autobalão: um balão por item na isométrica"))
    c.botao("Balão", "Autobalão")
    c.legenda(I.t("Notas gerais na folha de conjunto"))
    c.botao("Nota", "Notas gerais")
    k, v = _frontal(ed)
    c.legenda(I.t("Folha das vistas ortogonais"))
    c.folha(k)
    c.botao("Nota", "Notas gerais")
    k, v = _frontal(ed)
    c.legenda(I.t("Chamada de detalhe A: base do pilar"))
    c.botao("Chamada de detalhe")
    c.clicar_papel(*_no_perto(ed, v, (0.0, 0.0)))
    k, v = _frontal(ed)
    c.legenda(I.t("Chamada de detalhe B: nó do topo (cotas, solda e rótulos automáticos)"))
    c.botao("Chamada de detalhe")
    c.clicar_papel(*_no_perto(ed, v, (0.5, 1.0)))
    c.tecla(Qt.Key_Escape)
    k, v = _frontal(ed)
    c.legenda(I.t("Cota inteligente entre dois nós"))
    c.botao("Cota inteligente")
    a, b = _no_perto(ed, v, (0.0, 0.5)), _no_perto(ed, v, (0.0, 1.0))
    c.clicar_papel(*a)
    c.clicar_papel(*b)
    c.clicar_papel(min(a[0], b[0]) - 6.0, (a[1] + b[1]) / 2)          # ao lado: cota vertical
    c.tecla(Qt.Key_Escape)
    k, v = _frontal(ed)
    c.legenda(I.t("Símbolo de solda na junta (perna 3 mm)"))
    c.botao("Símbolo de solda")
    with c.digitando("3"):
        c.clicar_papel(*_no_perto(ed, v, (1.0, 1.0)))
    c.tecla(Qt.Key_Escape)
    c.legenda(I.t("Detalhes de ligação: um detalhe típico por tipo de contraventamento"))
    c.botao("Detalhes de ligação")
    det = next((i for i, it in ed.cena.itens.items() if i.startswith("vista:d:")), None)
    if det is not None:
        c.legenda(I.t("Arrastar a vista de detalhe… e Ctrl+Z desfaz"))
        c.arrastar(ed.cena.itens[det], 20.0, -10.0)
        c.desfazer()
    bal = next((i for i in ed.cena.itens if i.startswith("balao:")), None)
    if bal is not None:
        c.legenda(I.t("Delete apaga o balão… Ctrl+Z traz de volta"))
        c.selecionar(ed.cena.itens[bal])
        c.tecla(Qt.Key_Delete)
        c.desfazer()
    c.legenda(I.t("Linhas ocultas tracejadas"))
    c.botao("Linhas ocultas", "Ocultas tracejadas")
    kl = next((i for i, fo in enumerate(ed.des.folhas) if any(v.id.startswith("lig:") for v in fo.vistas)), None)
    if kl is not None:
        c.legenda(I.t("Folha Detalhes de ligação"), segurar=10)
        c.folha(kl)
        if c.filme is not None:
            c.filme.quadro(8)
    c.legenda(I.t("Exportar PDF e DXF"))
    pdf = c.exportar("Exportar PDF", os.path.join(pasta, "detalhamento.pdf"))
    dxf = c.exportar("Exportar DXF", os.path.join(pasta, "detalhamento.dxf"))
    return {"pdf": pdf, "dxf": dxf, "folhas": [fo.tipo for fo in ed.des.folhas]}
