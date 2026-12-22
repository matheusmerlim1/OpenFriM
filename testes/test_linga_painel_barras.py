"""Converter em linga pelo painel Barras da esquerda (22/dez): barras selecionadas na tabela → linga (só tração) e
de volta a barra comum, com Ctrl+Z."""
from nucleo import lingas as LG
from testes.test_icamento_painel import _abrir
from testes.test_simulacoes import app, j  # noqa: F401


def test_painel_barras_converte_selecao_em_linga_e_volta(j, tmp_path):  # noqa: F811
    _abrir(j, tmp_path)
    ed = j.editor
    m = j.proj.sap
    f = next(f for f, b in m.barras.items() if not b.get("linga"))
    secao = m.barras[f]["secao"]
    assert ed.bt_linga.text() == "Converter em linga…" and not ed.bt_linga.isHidden()
    ed.selecionar_barra(f)

    def escolher(d):
        d.grupo.carregar({"tipo": "cabo", "d": 16, "wll": 2})
        return True
    assert ed.linga_barras("converter", escolher) == [f]
    m = j.proj.sap
    assert m.barras[f]["linga"]["d"] == 16 and m.barras[f]["cabo"] and f in LG.lingas(m)
    ed.selecionar_barra(f)
    assert ed.linga_barras("desfazer") == [f]
    assert not j.proj.sap.barras[f].get("linga") and j.proj.sap.barras[f]["secao"] == secao
    j.desfazer()                                                           # Ctrl+Z: volta a ser linga
    assert j.proj.sap.barras[f].get("linga")


def test_sem_selecao_nao_converte_e_avisa(j, tmp_path):  # noqa: F811
    _abrir(j, tmp_path)
    j.editor.t_barras.clearSelection()
    assert j.editor.linga_barras("converter", lambda d: True) == []
    assert "selecione as barras" in j.txt_log.toPlainText()


def test_painel_esquerdo_com_varias_barras_converte_todas(j, tmp_path):  # noqa: F811
    _abrir(j, tmp_path)
    m = j.proj.sap
    fs = [f for f, b in m.barras.items() if not b.get("linga")][:2]
    j.editor.editar("Barras", ("barras", fs))
    p = j.editor.paineis["Barras"]
    assert p.isAncestorOf(j.editor.bt_linga)                     # o botão está no painel da esquerda

    def escolher(d):
        d.grupo.carregar({"tipo": "corrente", "d": 13, "wll": 5})
        return True
    assert sorted(j.editor.linga_barras("converter", escolher)) == sorted(fs)
    assert all(j.proj.sap.barras[f]["linga"]["tipo"] == "corrente" for f in fs)
