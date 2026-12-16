"""Renomear padrão de carga, combinação e membro estrutural na árvore — interface (pedido de 16/dez): F2 / botão
direito › Renomear abrem a caixa; Enter aplica (Ctrl+Z desfaz) e os resultados já calculados ficam com o nome novo;
nome repetido ou vazio avisa e fica o antigo; DEAD tem nome fixo (Renomear desligado no menu)."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from nucleo import modelador as M
from nucleo.arvore_modelo import chave_membro
from testes.test_chapas import app, j  # noqa: F401
from testes.test_renomear_ui import _caixa, _digitar


def _portico(j):
    m = j.proj.sap
    n = [M.adicionar_no(m, *p) for p in ((0, 0, 0), (0, 0, 3000), (4000, 0, 3000))]
    sec = M.secao_para(m, "W150X29.8", "A36")
    fs = [M.adicionar_barra(m, n[0], n[1], sec), M.adicionar_barra(m, n[1], n[2], sec)]
    M.definir_apoio(m, n[0], M.APOIOS["Engaste"])
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    M.carga_distribuida(m, "LIVE", fs[1], "Gravity", 2.0)
    M.definir_combinacao(m, "C1", [("DEAD", 1.2), ("LIVE", 1.6)])
    j._modelo_mudou()
    return m, sec, fs


def _f2(j, ch, texto):
    j.arvore.setCurrentItem(j.arvore.item_de(ch))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    cx = _caixa(j)
    assert cx is not None
    _digitar(j, texto)
    return cx


def test_f2_renomeia_padrao_e_combinacao_e_ctrl_z_desfaz(j):
    m, _, _ = _portico(j)
    _f2(j, ("padrao", "LIVE"), "SOBRECARGA")
    m = j.proj.sap
    assert "SOBRECARGA" in m.padroes and m.combos["C1"]["casos"][1] == ("SOBRECARGA", 1.6)
    assert j.arvore.item_de(("padrao", "SOBRECARGA")) is not None and j.modificado
    mn = j.arvore.montar_menu(None, j.arvore.item_de(("combo", "C1")))
    next(a for a in mn.actions() if a.text() == "Renomear (F2)").trigger()
    assert _caixa(j).text() == "C1"
    _digitar(j, "ELU1")
    assert list(j.proj.sap.combos) == ["ELU1"] and j.cb_combo.findText("ELU1") >= 0
    j.desfazer()
    assert list(j.proj.sap.combos) == ["C1"]


def test_resultados_ficam_com_o_nome_novo(j):
    _portico(j)
    j.proj.rodar("C1", "1a", "interno")
    j.cb_combo.setCurrentText("C1")
    _f2(j, ("combo", "C1"), "ELU1")
    assert ("ELU1", "1a") in j.proj.rodadas and ("C1", "1a") not in j.proj.rodadas
    assert j.proj.rodadas[("ELU1", "1a")].combo == "ELU1" and j.cb_combo.currentText() == "ELU1"


def test_membro_renomeia_o_perfil(j):
    m, sec, fs = _portico(j)
    ch = ("membro",) + chave_membro(m, fs[0])
    _f2(j, ch, "Viga e pilar")
    m = j.proj.sap
    assert {b["secao"] for b in m.barras.values()} == {"Viga e pilar"} and sec not in m.secoes
    assert j.arvore.item_de(("membro", "Viga e pilar") + ch[2:]) is not None


def test_nome_repetido_vazio_e_dead_fixo(j):
    _portico(j)
    for ruim, trecho in (("DEAD", "Já existe"), ("   ", "vazio"), ("C1", "Já existe")):
        _f2(j, ("padrao", "LIVE"), ruim)
        assert trecho in j.arvore.renomeador.ultimo_aviso and "LIVE" in j.proj.sap.padroes
    mn = j.arvore.montar_menu(None, j.arvore.item_de(("padrao", "DEAD")))
    ac = next(a for a in mn.actions() if a.text().startswith("Renomear"))
    assert ac.text() == "Renomear (nome fixo)" and not ac.isEnabled() and "DEAD" in ac.toolTip()
    j.arvore.setCurrentItem(j.arvore.item_de(("padrao", "DEAD")))
    QTest.keyClick(j.arvore, Qt.Key_F2)
    assert _caixa(j) is None and "nome fixo" in j.arvore.renomeador.ultimo_aviso
