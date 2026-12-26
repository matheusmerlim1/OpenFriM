"""Botão "Lista de material" da aba 7 Resultados, logo ao lado do Relatório (pedido de 25/dez: "ao lado do relatório
adicione um botão para gerar uma lista de material utilizado … similar ao do SOLIDWORKS"). Como os outros botões
grandes com menu: o corpo mostra a lista numa janela não modal (interface/lista_material_ui: consolidada, completa
e de corte); a seta tem "Mostrar lista de material" e "Exportar lista de material para Excel…" (pede o arquivo e
salva as listas, uma planilha cada, sem abrir a janela). Não precisa de análise:
é só a geometria, as seções e os materiais do modelo (nucleo/lista_material)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QMessageBox

TITULO = "Lista de material"


def _modelo(j):
    m = getattr(getattr(j, "proj", None), "sap", None)
    if m is None or not (m.barras or getattr(m, "areas", None)):
        QMessageBox.information(j, TITULO, "O modelo não tem barras nem chapas: desenhe o modelo primeiro.")
        return None
    return m


def _pasta(j) -> Path:
    return Path(getattr(j.proj, "pasta_trabalho", None) or Path.home())


def mostrar(j):
    """Janela não modal com a lista (reaproveita a aberta, refeita com o modelo atual)."""
    m = _modelo(j)
    if m is None:
        return None
    from interface.lista_material_ui import JanelaLista
    d = getattr(j, "_dlg_lista_material", None)
    try:
        if d is not None and d.isVisible() and d.m is m:
            d.opc = getattr(j, "grafico", None)
            d.atualizar()
            d.raise_()
            d.activateWindow()
            return d
    except RuntimeError:                                     # janela já apagada pelo Qt
        pass
    d = JanelaLista(j, m, _pasta(j), getattr(j, "grafico", None))
    j._dlg_lista_material = d
    d.show()
    return d


def exportar_excel(j, arq: str | None = None):
    """Seta ▾ Exportar para Excel…: as três listas num .xlsx, sem abrir a janela."""
    m = _modelo(j)
    if m is None:
        return None
    from interface.lista_material_ui import exportar_excel as gravar, montar
    tabs, res = montar(m, True, getattr(j, "grafico", None))
    r = gravar(j, tabs, _pasta(j), arq)
    if r:
        from nucleo.lista_material_tabela import resumo
        j.log(f"Lista de material salva: {r} — {resumo(res)}")
    return r


def botao_lista(j, p, c):
    """Aba 7: Lista de material ▾ (corpo = mostrar; seta = mostrar / exportar para Excel)."""
    j.ac_lista_material = c("lista_material", TITULO, lambda: mostrar(j),
                            "Lista de material do modelo: consolidada (por perfil, com quantidade, comprimento, "
                            "massa e área totais), completa (cada peça separada) e de corte (como a do SOLIDWORKS), "
                            "com os totais; não precisa de análise")
    menu = [c("lista_material", "Mostrar lista de material", lambda: mostrar(j),
              "Abre a lista numa janela (ordenar, copiar, exportar para Excel ou CSV)"),
            c("excel_lista", "Exportar lista de material para Excel…", lambda: exportar_excel(j),
              "Salva as listas consolidada, completa e de corte num .xlsx (uma planilha cada), sem abrir a "
              "janela")]
    j.bt_lista_material = p.grande(j.ac_lista_material, menu)
    return j.bt_lista_material
