"""Tabelas de resultados no formato do SAP2000 (09/dez: "analise novamente cada tipo de dado que o sap gera, para
fazer o mesmo com o programa") — nomes/campos do "Table and Field Keys.xml" do SAP2000 26."""
import os

import numpy as np
import pytest

from nucleo import tabelas_sap as T
from testes.test_resultados_tensao import L, P, _balanco

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def balanco(tmp_path):
    return _balanco(tmp_path)


def _tab(tabs, prefixo):
    return next(t for t in tabs if t[0].startswith(prefixo))


def test_forcas_nas_pontas_iguais_a_reacao_no_engaste(balanco):
    """Balanço em X, carga −Z na ponta: eixo local 2 = +Z, 3 = −Y. Na ponta I (engaste) a força que o nó aplica
    na barra é a própria reação (F2 = +P; M3 = +P·L, pois MY global = −P·L); na ponta J, a carga (F2 = −P)."""
    pj, rod = balanco
    fi, fj = T.forcas_nas_pontas(pj, rod)
    assert (fi["Joint"], fj["Joint"]) == (1, 2)
    assert fi["F2"] == pytest.approx(P / 1e3) and fi["M3"] == pytest.approx(P * L / 1e6)
    assert fj["F2"] == pytest.approx(-P / 1e3) and fj["M3"] == pytest.approx(0, abs=1e-9)
    r = pj.reacoes(rod)[0]
    assert r["F3"] == pytest.approx(fi["F2"]) and r["M2"] == pytest.approx(-fi["M3"])


def test_reacao_na_base_soma_e_momento_na_origem(balanco):
    pj, rod = balanco
    FX, FY, FZ, MX, MY, MZ = T.reacao_base(pj, rod)
    assert FZ == pytest.approx(P / 1e3) and FX == pytest.approx(0, abs=1e-9)
    assert MY == pytest.approx(-P * L / 1e6)                  # engaste na origem: só o momento do apoio


def test_reacao_na_base_inclui_braco_das_forcas(tmp_path):
    """Duas rodadas iguais, apoio deslocado: o momento na origem soma r × F."""
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    from testes.test_resultados_tensao import SEC
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.secoes[SEC] = M.secao_catalogo(SEC, "A36")
    a, b = M.adicionar_no(m, 1000, 0, 0), M.adicionar_no(m, 1000 + L, 0, 0)
    M.adicionar_barra(m, a, b, SEC)
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    m.padroes["P"] = M.Padrao("P")
    M.carga_nodal(m, "P", b, [0, 0, -P, 0, 0, 0])
    m.combos["C1"] = {"tipo": "Linear Add", "aco": None, "casos": [("P", 1.0)]}
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "b.$2k"), tmp_path / "trab")
    rod = pj.rodar("C1", "1a", "interno")
    MY = T.reacao_base(pj, rod)[4]
    assert MY == pytest.approx(-P * (1000 + L) / 1e6)         # = −(momento da carga em torno da origem)


def test_todas_as_tabelas_com_nomes_do_sap(balanco):
    pj, rod = balanco
    aisc = pj.verificar_aisc()
    tabs = T.todas(pj, aisc=aisc)
    nomes = [t[0] for t in tabs]
    for n in ("Joint Displacements", "Joint Reactions", "Base Reactions", "Element Forces - Frames",
              "Element Joint Forces - Frames", "Steel Design 1 - Summary Data - AISC 360-16",
              "Steel Design 2 - PMM Details - AISC 360-16"):
        assert n in nomes
    for nome, cols, lin in tabs:
        assert all(len(l) == len(cols) for l in lin), nome
    s1 = _tab(tabs, "Steel Design 1")[2][0]
    assert s1[:4] == [1, "W150X29.8", "Beam", "No Messages"] and s1[6] == pytest.approx(aisc[1]["razao"])
    cols, s2 = _tab(tabs, "Steel Design 2")[1], _tab(tabs, "Steel Design 2")[2][0]
    d = dict(zip(cols, s2))
    assert d["MrMajor (kN·m)"] == pytest.approx(P * L / 1e6)
    assert d["MMajRatio"] == pytest.approx(d["MrMajor (kN·m)"] / d["McMajor (kN·m)"])
    assert d["PRatio"] / 2 + d["MMajRatio"] + d["MMinRatio"] == pytest.approx(d["TotalRatio"])    # H1-1b
    cols10, lin10 = _tab(tabs, "Steel Design 10")[1:]
    d10 = dict(zip(cols10, lin10[0]))
    assert d10["Ratio"] == pytest.approx(d10["Deflection (mm)"] / d10["Limit (mm)"])
    assert d10["Limit (mm)"] == pytest.approx(L / 360)


def test_tipo_de_projeto_como_o_sap(balanco):
    pj, _ = balanco
    assert T.tipo_projeto(pj, 1) == "Beam"
    pj.sap.juntas[2] = np.array([0.0, 0.0, L])
    assert T.tipo_projeto(pj, 1) == "Column"
    pj.sap.juntas[2] = np.array([L, 0.0, L])
    assert T.tipo_projeto(pj, 1) == "Brace"


def test_flambagem_vira_buckling_factors(balanco):
    pj, rod = balanco
    rod.passos[-1].modos = [(3.5, None), (7.0, None)]
    nome, cols, lin = T.flambagem(rod)
    assert nome == "Buckling Factors" and lin == [["C1", "Mode", 1, 3.5], ["C1", "Mode", 2, 7.0]]


def test_exportar_excel_e_csv(balanco, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    pj, rod = balanco
    tabs = T.todas(pj, aisc=pj.verificar_aisc())
    arq = T.exportar_excel(tabs, tmp_path / "t.xlsx")
    wb = openpyxl.load_workbook(arq)
    assert len(wb.sheetnames) == len(tabs) and all(len(n) <= 31 for n in wb.sheetnames)
    ws = wb["Joint Reactions"]
    assert ws["A1"].value == "TABLE:  Joint Reactions" and ws.cell(3, 6).value == pytest.approx(P / 1e3)
    c = T.exportar_csv(tabs[0], tmp_path / "t.csv").read_text(encoding="utf-8-sig").splitlines()
    assert c[0] == "TABLE:  Joint Displacements" and c[1].startswith("Joint;OutputCase")


def test_janela_tabelas_filtra_e_exporta(balanco, tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from interface.tabelas_ui import DialogoTabelas, texto
    pj, rod = balanco
    tabs = T.todas(pj, aisc=pj.verificar_aisc())
    d = DialogoTabelas(None, tabs, tmp_path)
    k = [t[0] for t in tabs].index("Element Forces - Frames")
    d.lista.setCurrentRow(k)
    assert d.tabela.rowCount() == len(tabs[k][2]) and d.tabela.columnCount() == len(tabs[k][1])
    assert d.cb_caso.count() == 2                                 # Todas + C1
    d.cb_caso.setCurrentIndex(1)
    assert len(d.linhas_mostradas()) == len(tabs[k][2])
    d.tabela.sortItems(9)                                         # M3: numérico, não alfabético
    m3 = [d.tabela.item(i, 9).data(256) for i in range(d.tabela.rowCount())]
    assert m3 == sorted(m3)
    assert texto(-1e-13) == "0" and texto(1.5) == "1,5"
    assert d.exportar_csv(str(tmp_path / "x.csv")).exists()
    assert d.exportar_excel(str(tmp_path / "x.xlsx")).exists()


def test_botao_tabelas_no_app(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    pj, rod = _balanco(tmp_path)
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(pj)
        j.cb_combo.setCurrentText("C1")
        j._rodou(rod)
        assert j._acoes_cm["Tabelas"].shortcut().toString() == "Ctrl+T"
        d = j.mostrar_tabelas()
        nomes = [t[0] for t in d.tabs]
        assert "Joint Reactions" in nomes and not any(n.startswith("Steel Design 1 -") for n in nomes)
        d.close()
        j.aisc = pj.verificar_aisc()
        assert any(t[0].startswith("Steel Design 2") for t in j.tabelas_resultados())
    finally:
        j.modificado = False
        j.close()
