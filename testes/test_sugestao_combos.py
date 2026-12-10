"""Sugestão de combinações (09/dez: "ao gerar os casos combinados adicione a opção de sugestão onde mostra como seria
os casos combinados com os carregamentos")."""
import os

import pytest
from PySide6.QtCore import Qt

from nucleo.conversor_sap import Padrao
from nucleo.modelador import novo_modelo
from nucleo.normas import combinacoes as C

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _m(norma="NBR 8800:2008"):
    m = novo_modelo()
    m.padroes.clear()
    for nm, tipo in (("DEAD", "Dead"), ("LIVE", "Live"), ("VX", "Wind")):
        m.padroes[nm] = Padrao(nm)
        m.padroes[nm].tipo = tipo
    m.verificacao["Norma"] = norma
    return m


@pytest.fixture()
def app():
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_explicacao_de_cada_carregamento_nbr():
    linhas = C.explicar("NBR 8800:2008", _m().padroes, psi0_uso=0.7)
    assert linhas[0].startswith("DEAD (Dead) → permanente: γg = 1,25")
    assert "LIVE (Live) → variável: γq = 1,50 (Tab. 1); ψ0 = 0,70" in linhas[1] and linhas[1].endswith("1,05")
    assert "VX (Wind)" in linhas[2] and "γq = 1,40" in linhas[2] and linhas[2].endswith("0,84")
    assert "4.7.7.2.1" in linhas[-1]


def test_explicacao_dnv_e_api():
    dnv = C.explicar("DNV-OS-C101 (LRFD)", _m().padroes, gama_gq_a=1.3, gama_e_b=1.15)
    assert "γf = 1,30 na a) e 1,00 na b)" in dnv[0] and "γf = 0,70 na a) e 1,15 na b)" in dnv[2]
    api = C.explicar("API RP 2A-WSD", _m().padroes)
    assert "+1/3" in api[2] and "Tab. 5.1" in api[-1]


def test_dialogo_mostra_fatores_por_padrao_e_cria_so_as_marcadas(app):
    from interface.sugestao_combos_ui import DialogoSugestao
    m = _m()
    d = DialogoSugestao(None, m)
    cols = [d.tab.horizontalHeaderItem(k).text() for k in range(d.tab.columnCount())]
    assert cols[:5] == ["Criar", "Nome", "DEAD", "LIVE", "VX"]
    n = len(d.geracao.combos)
    assert d.tab.rowCount() == n and n >= 4
    c0 = d.geracao.combos[0]
    assert d.tab.item(0, 2).text() == f"{dict(c0.casos)['DEAD']:g}".replace(".", ",")
    assert "4.7.7.2.1" in d.lb_expl.text()
    d.marcar({c0.nome, d.geracao.combos[1].nome})
    assert m.combos == {}                                             # nada criado antes de confirmar
    nomes = d.criar()
    assert nomes == [c0.nome, d.geracao.combos[1].nome] and set(m.combos) == set(nomes)
    assert all(m.combos[k]["aco"] == "Strength" for k in nomes)


def test_dialogo_troca_norma_e_parametro(app):
    from interface.sugestao_combos_ui import COM_GERADOR, DialogoSugestao
    assert "AISC 360-16" not in COM_GERADOR and "NBR 8800:2008" in COM_GERADOR
    m = _m("AISC 360-16")                                             # sem gerador: sugere por outra norma
    d = DialogoSugestao(None, m)
    assert "AISC 360-16" in d.lb_norma.text() and d.tab.rowCount() > 0
    d.cb_norma.setCurrentText("DNV-OS-C101 (LRFD)")
    assert all(c.nome.startswith("DNV-") for c in d.geracao.combos)
    d.cb_par["gama_e_b"].setCurrentIndex(1)                           # 1,15
    assert any(dict(c.casos).get("VX") == 1.15 for c in d.geracao.combos)
    d.cb_norma.setCurrentText("API RP 2A-WSD")
    k13 = [d.tab.horizontalHeaderItem(k).text() for k in range(d.tab.columnCount())].index("+1/3")
    assert any(d.tab.item(i, k13).text() == "sim" for i in range(d.tab.rowCount()))


def test_combinacao_preenchida_pela_sugestao(app):
    from interface.combinacao_ui import DialogoCombinacao
    m = _m()
    d = DialogoCombinacao(None, m)

    def escolher(s):
        s.tab.selectRow(1)
        return True

    c = d.sugestao(preencher=escolher)
    assert dict(d.casos()) == pytest.approx(dict(c.casos))
    assert "·DEAD" in d.lb_formula.text() and c.nome in d.lb_erro.text()


def test_sugestao_pelo_app_e_pela_aba_norma(tmp_path, app):
    pytest.importorskip("pyvistaqt")
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
        j.proj.sap.verificacao["Norma"] = "NBR 8800:2008"

        def um(d):
            d.marcar({d.geracao.combos[0].nome})
            return True

        nomes = j.sugestao_combinacoes(preencher=um)
        assert len(nomes) == 1 and nomes[0] in j.proj.sap.combos
        assert j.cb_combo.currentText() == nomes[0]
        assert "Sugestão de combinações…" in j._acoes_cm
        assert j.editor._sugestao_combos(preencher=lambda d: True)          # todas marcadas
    finally:
        j.modificado = False
        j.close()
