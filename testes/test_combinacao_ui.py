"""Criar / editar combinações escolhendo as cargas e os fatores (pedido de 09/dez: "na parte de combinações / padrão
tem que adicionar o botão para criar as combinações, escolher as cargas e tudo mais")."""
import os

import pytest
from PySide6.QtCore import Qt

from nucleo.conversor_sap import Padrao, combos_analisaveis, expandir
from nucleo.modelador import definir_combinacao, formula_combinacao, novo_modelo

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _m():
    m = novo_modelo()
    for p in ("DEAD", "LIVE", "VENTO"):
        m.padroes.setdefault(p, Padrao(p))
    return m


def test_definir_combinacao_e_formula():
    m = _m()
    assert definir_combinacao(m, "C1", [("DEAD", 1.2), ("LIVE", 1.6), ("VENTO", 0.0)]) == "C1"
    assert m.combos["C1"] == {"tipo": "Linear Add", "aco": "Strength", "casos": [("DEAD", 1.2), ("LIVE", 1.6)]}
    assert "C1" in combos_analisaveis(m)
    assert formula_combinacao([("DEAD", 1.2), ("VENTO", -0.5)]) == "1,2·DEAD − 0,5·VENTO"
    definir_combinacao(m, "C2", [("C1", 1.0), ("VENTO", 1.0)], aco=False)    # combinação de combinação
    assert dict(expandir(m, "C2")) == pytest.approx({"DEAD": 1.2, "LIVE": 1.6, "VENTO": 1.0})
    assert m.combos["C2"]["aco"] is None


@pytest.mark.parametrize("nome,casos,msg", [("", [("DEAD", 1)], "nome"), ("C 1", [("DEAD", 1)], "espaço"),
                                            ("DEAD", [("LIVE", 1)], "padrão"), ("C9", [], "ao menos"),
                                            ("C9", [("NADA", 1)], "não é padrão")])
def test_combinacao_invalida(nome, casos, msg):
    with pytest.raises(ValueError, match=msg):
        definir_combinacao(_m(), nome, casos)


def test_renomear_atualiza_quem_usa_e_circular_e_recusada():
    m = _m()
    definir_combinacao(m, "A", [("DEAD", 1.0)])
    definir_combinacao(m, "B", [("A", 1.0), ("LIVE", 1.0)])
    definir_combinacao(m, "A2", [("DEAD", 1.4)], antigo="A")
    assert "A" not in m.combos and m.combos["B"]["casos"][0] == ("A2", 1.0)
    with pytest.raises(ValueError, match="circular"):
        definir_combinacao(m, "A2", [("B", 1.0)], antigo="A2")
    assert m.combos["A2"]["casos"] == [("DEAD", 1.4)]                       # ficou como estava


def test_envoltoria_fica_gravada_mas_nao_e_analisada():
    m = _m()
    definir_combinacao(m, "ENV", [("DEAD", 1.0), ("LIVE", 1.0)], tipo="Envelope")
    assert m.combos["ENV"]["tipo"] == "Envelope" and "ENV" not in combos_analisaveis(m)


@pytest.fixture()
def j(tmp_path):
    QtWidgets = pytest.importorskip("PySide6.QtWidgets")
    pytest.importorskip("pyvistaqt")
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    from testes.test_projeto import S2K
    arq = tmp_path / "p.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    yield j
    j.modificado = False
    j.close()


def test_botao_cria_combinacao_escolhendo_cargas(j):
    m = j.proj.sap
    padroes = list(m.padroes)

    def preencher(d):
        assert set(d.marca) >= set(padroes)
        d.ed_nome.setText("ELU1")
        d.marcar({padroes[0]: 1.4})
        assert d.lb_formula.text() == f"ELU1 = 1,4·{padroes[0]}"
        d._ok()
        return True

    assert j.nova_combinacao(preencher=preencher) == "ELU1"
    assert m.combos["ELU1"]["casos"] == [(padroes[0], 1.4)]
    assert j.cb_combo.currentText() == "ELU1"                                   # já escolhida para rodar
    assert j.arvore.item_de(("combo", "ELU1")) is not None
    assert "ELU1" in [j.editor.t_comb.texto(i, 0) for i in range(j.editor.t_comb.rowCount())]
    j._rodou(j.proj.rodar("ELU1", "1a", "interno"))                             # roda


def test_editar_pelo_botao_e_pela_arvore_e_excluir(j):
    m = j.proj.sap
    p0 = next(iter(m.padroes))
    definir_combinacao(m, "X1", [(p0, 1.0)])
    j._modelo_mudou()

    def mudar(d):
        assert d.editando == "X1" and d.marca[p0].checkState() == Qt.Checked
        d.fator[p0].setValue(2.5)
        d.ck_aco.setChecked(False)
        d._ok()
        return True

    j.cb_combo.setCurrentText("X1")
    assert j.nova_combinacao(j.cb_combo.currentText(), preencher=mudar) == "X1"
    assert m.combos["X1"]["casos"] == [(p0, 2.5)] and m.combos["X1"]["aco"] is None
    vistos = []
    j.nova_combinacao = lambda ed=None, preencher=None: vistos.append(ed)
    j._arvore_editar(("combo", "X1"))                                            # duplo clique
    j._arvore_acao("nova_combo", None)                                           # menu da pasta
    assert vistos == ["X1", None]
    j._arvore_excluir(("combo", "X1"))
    assert "X1" not in m.combos


def test_erro_no_dialogo_nao_fecha(j):
    from interface.combinacao_ui import DialogoCombinacao
    d = DialogoCombinacao(j, j.proj.sap)
    d.marcar({})
    d._ok()
    assert d.nome is None and "ao menos" in d.lb_erro.text()


def test_acesso_na_aba_analise(j):
    bots = j.cm.paginas["4 Análise e ajustes"].botoes
    assert "Combinações" in bots                                       # botão com menu ao lado da caixa (09/dez)
    menu = [a.text() for a in bots["Combinações"].menu().actions()]
    assert "Nova combinação…" in menu and "Editar a combinação escolhida…" in menu
