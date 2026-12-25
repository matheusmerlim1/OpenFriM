"""Botão "Lista de material" (aba 7, logo ao lado do Relatório — 25/dez): corpo = janela não modal com as listas
consolidada (abre primeiro), completa e de corte (ordenáveis; Copiar e CSV da aba visível; Excel com uma planilha por
lista); seta = Mostrar lista de material e Exportar para Excel… (salva sem abrir a janela). Funciona sem análise. Em
inglês/espanhol nada em português na janela."""
import os
import re

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from testes.test_lista_material import _portico  # noqa: E402

PT = ("Lista de material", "Quantidade", "Especificação", "Título", "Comprimento", "Massa", "Pilar", "Viga",
      "Chapa", "Juntar", "Copiar", "Exportar para", "Fechar", "peça", "pintura", "Peça no modelo", "Barra", "Barras",
      "Total de perfis", "Total geral", "Perfil", "Lista de corte")


IGUAL_ES = ("Pilar", "Viga", "Copiar", "Título", "pintura", "Perfil", "Barra", "Barras")          # iguais em espanhol
FOLHAS = ["Lista consolidada", "Lista completa", "Lista de corte"]


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    pr = Projeto.novo(tmp_path)
    pr.sap, _, _ = _portico()
    w._carregar(pr)
    yield w
    d = getattr(w, "_dlg_lista_material", None)
    if d is not None:
        d.close()
    w.modificado = False
    w.close()


def test_botao_logo_ao_lado_do_relatorio_com_menu(j):
    pag = j.cm.paginas["7 Resultados"]
    nomes = list(pag.botoes)
    assert nomes.index("Lista de material") == nomes.index("Relatório") + 1
    b = pag.botoes["Lista de material"]
    assert b.menu() is not None
    assert [a.text() for a in b.menu().actions()] == ["Mostrar lista de material",
                                                      "Exportar lista de material para Excel…"]
    assert "Lista de material" in j._acoes_cm                     # Procurar comando e Personalizar atalhos
    from interface import dica_animada as DA
    assert DA.chave_de(b) == "lista_material"


def test_janela_sem_analise_ordenavel_e_copia(j):
    assert not j.proj.rodadas
    j.cm.paginas["7 Resultados"].botoes["Lista de material"].defaultAction().trigger()
    d = j._dlg_lista_material
    assert d.isVisible() and not d.isModal()
    assert d.abas.currentIndex() == 0 and [d.abas.tabText(k) for k in range(3)] == [
        "Lista consolidada (3)", "Lista completa (5)", "Lista de corte (4)"]
    c = d.tabelas[0]                                                    # consolidada: I200, tubo, chapa + 2 totais
    assert c.rowCount() == 5 and c.item(0, 0).text() == "I200 — ASTM A36" and c.item(0, 2).text() == "3"
    assert c.item(0, 4).text() == "10,00" and c.item(2, 0).text() == "Total de perfis" and c.item(2, 0).font().bold()
    assert d.copiar().splitlines()[0].startswith("Especificação\tTítulo\tQuantidade de peças")
    d.abas.setCurrentIndex(1)                                           # completa: 1 linha por peça
    p = d.tabelas[1]
    assert p.rowCount() == 6 and [p.item(r, 1).text() for r in range(3)] == ["Barra 1", "Barras 2, 3", "Barra 4"]
    assert d.copiar().splitlines()[0].startswith("Item\tPeça no modelo")
    d.abas.setCurrentIndex(2)
    t = d.tabelas[2]
    assert t.isSortingEnabled() and t.rowCount() == 5                  # 4 itens + total
    cols = [t.horizontalHeaderItem(c).text() for c in range(t.columnCount())]
    assert cols[:4] == ["Item", "Quantidade", "Especificação", "Título"]
    assert t.item(0, 3).text() == "Pilar I200" and t.item(0, 4).text() == "3000"        # mm: 0 casas
    assert [t.item(0, c).text() for c in (6, 8)] == ["59,3", "2,37"]               # kg: 1 casa; m²: 2 casas
    assert [t.item(4, c).text() for c in (7, 9)] == ["278,3", "10,05"]   # total: mesmas casas
    assert "kg" in d.lb.text()
    txt = d.copiar()
    assert txt.splitlines()[0].startswith("Item\tQuantidade") and len(txt.splitlines()) == 6
    assert QtWidgets.QApplication.clipboard().text() == txt
    d.ck_juntar.setChecked(False)                                     # viga em 2 trechos: 2 peças de 2 m
    assert any(t.item(r, 3).text() == "Viga I200" and t.item(r, 1).text() == "2" for r in range(t.rowCount()))
    assert p.rowCount() == 7 and d.abas.tabText(1) == "Lista completa (6)"
    from interface.janela import lista_material as JL
    assert JL.mostrar(j) is d                                        # 2º clique: a mesma janela, refeita


def test_exporta_xlsx_e_csv(j, tmp_path):
    from openpyxl import load_workbook
    from interface.janela import lista_material as JL
    d = JL.mostrar(j)
    x = d.exportar_excel(str(tmp_path / "a.xlsx"))
    wb = load_workbook(x)
    assert wb.sheetnames == FOLHAS
    assert [c.value for c in wb["Lista consolidada"][2]][:3] == ["Especificação", "Título", "Quantidade de peças"]
    assert wb["Lista consolidada"].max_row == 2 + 5
    assert [c.value for c in wb["Lista completa"][2]][:2] == ["Item", "Peça no modelo"]
    assert wb["Lista completa"].max_row == 2 + 6
    ws = wb["Lista de corte"]
    assert [c.value for c in ws[2]][:4] == ["Item", "Quantidade", "Especificação", "Título"]
    d.abas.setCurrentIndex(2)                                           # CSV: a aba visível
    c = d.exportar_csv(str(tmp_path / "a.csv"))
    linhas = c.read_text(encoding="utf-8-sig").splitlines()
    assert linhas[1].startswith("Item;Quantidade") and len(linhas) == 7
    d.abas.setCurrentIndex(0)
    linhas = d.exportar_csv(str(tmp_path / "b.csv")).read_text(encoding="utf-8-sig").splitlines()
    assert linhas[1].startswith("Especificação;Título") and len(linhas) == 7
    assert linhas[2].split(";")[2:] == ["3", "10000", "10,00", "197,8", "7,90"]      # mesmas casas da tela
    ws = wb["Lista consolidada"]                                         # Excel: número exato, formato com as casas
    assert ws["D3"].value == pytest.approx(10000) and ws["D3"].number_format == "0"
    assert ws["E3"].number_format == "0.00" and ws["F3"].number_format == "0.0" and ws["G3"].number_format == "0.00"
    assert ws["F3"].value == pytest.approx(197.796, abs=1e-3)
    d.close()
    y = JL.exportar_excel(j, str(tmp_path / "direto.xlsx"))          # seta ▾ Exportar: sem abrir a janela
    assert y.exists() and load_workbook(y).sheetnames == FOLHAS


def test_modelo_vazio_avisa(tmp_path, monkeypatch):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from interface.janela import lista_material as JL
    from nucleo.projeto import Projeto
    w = Janela(fora_da_tela=True)
    w._carregar(Projeto.novo(tmp_path))
    avisos = []
    monkeypatch.setattr(JL.QMessageBox, "information", lambda *a: avisos.append(a[2]))
    assert JL.mostrar(w) is None and JL.exportar_excel(w, str(tmp_path / "x.xlsx")) is None
    assert len(avisos) == 2
    w.modificado = False
    w.close()


@pytest.mark.parametrize("cod", ["en", "es"])
def test_ingles_espanhol_sem_portugues(j, cod):
    """Com os ganchos do Qt ligados (como o programa em en/es): o que está NA TELA (idioma_qt.exibido)."""
    from interface import idioma_qt
    from interface.idioma_qt import exibido
    from interface.lista_material_ui import JanelaLista
    from nucleo import idioma as I
    velho = os.environ.get("OPENFRIM_IDIOMA")
    os.environ["OPENFRIM_IDIOMA"] = cod
    idioma_qt.iniciar()
    try:
        d = JanelaLista(j, j.proj.sap)
        textos = [exibido(d, "windowTitle"), exibido(d.lb, "text")]
        textos += [exibido(w, "text") for w in (d.ck_juntar, d.bt_copiar, d.bt_excel, d.bt_csv)]
        textos += [exibido(d.abas, "tabText", k) for k in range(3)]
        for t in d.tabelas:
            textos += [exibido(t.horizontalHeaderItem(c), "text") for c in range(t.columnCount())]
            textos += [exibido(t.item(r, c), "text") for r in range(t.rowCount()) for c in range(4) if t.item(r, c)]
        junto = " | ".join(textos)
        for pt in PT:
            if cod == "es" and pt in IGUAL_ES:
                continue
            assert not re.search(rf"\b{pt}\b", junto), (cod, pt, junto)
        assert I.decimal() == ("." if cod == "en" else ",")
        assert exibido(d.tabelas[2].item(0, 6), "text") == ("59.3" if cod == "en" else "59,3")
        assert ("10.00" if cod == "en" else "10,00") in exibido(d.tabelas[0].item(0, 4), "text")
        d.close()
    finally:
        os.environ.pop("OPENFRIM_IDIOMA", None)
        if velho:
            os.environ["OPENFRIM_IDIOMA"] = velho
        idioma_qt.desinstalar()


def test_especificacao_comprida_nao_rola_de_lado(j):
    """Chumbador (especificação comprida): a janela cresce até a tela deixar e, se não couber, Especificação e Título
    quebram a linha — a lista de corte (10 colunas) cabe sem rolagem horizontal."""
    from nucleo import chumbadores as CH
    from interface.lista_material_ui import JanelaLista
    m = j.proj.sap
    m.chumbadores = {j0: CH.normalizar({}) for j0 in list(m.juntas)[:1]}
    d = JanelaLista(j, m)
    for t in d.tabelas:
        assert t.horizontalHeader().length() + 2 * t.frameWidth() + t.verticalScrollBar().sizeHint().width() + 4 \
            <= d.width() - 30
    d.close()


def test_casas_pela_unidade():
    """Poucas casas (25/dez): mm/cm 0, m 2, pol 1, pé 2, kg 1, m² 2; sem unidade, 2."""
    from interface.lista_material_ui import casas
    got = [casas(f"Comprimento total ({u})") for u in ("mm", "cm", "m", "in", "ft")]
    assert got == [0, 0, 2, 1, 2]
    assert [casas("Massa (kg)"), casas("Área total (m²)"), casas("Outra")] == [1, 2, 2]
