"""Erro de 25/dez (usuários simulados): em Cargas › Padrões de carga, "Novo padrão" criava o padrão mas o painel
continuava no padrão anterior — "Peso próprio" e "Tipo (Design Type)", logo acima do botão, editavam o DEAD: o DEAD
virava Live, o padrão novo ficava sem tipo e a NBR 8800 gerava o peso próprio como ação variável. Agora o padrão
criado fica escolhido no painel (e o que estava pendente no anterior é gravado antes)."""
from testes.test_interface_solidworks import app, j  # noqa: F401


def _abrir(j):  # noqa: F811
    j.novo()
    ed = j.editor
    ed.editar("Cargas", ("padrao", "DEAD"))
    return ed, ed.paineis["Cargas"]


def test_novo_padrao_fica_escolhido(j):  # noqa: F811
    ed, p = _abrir(j)
    m = j.proj.sap
    assert "DEAD" in m.padroes and "Padrão DEAD" in p.lb_sel.text()
    ed.e_pad.setText("LIVE")
    ed._novo_padrao()
    assert "LIVE" in m.padroes and "Padrão LIVE" in p.lb_sel.text()
    p.definir("pp", 0.0)
    p.campos["tipo"].setCurrentIndex(p.campos["tipo"].findData("Live"))
    assert ed.aplicar_edicao()
    assert m.padroes["LIVE"].tipo == "Live"
    assert m.padroes["DEAD"].tipo != "Live" and m.padroes["DEAD"].peso_proprio == 1.0


def test_pendente_do_anterior_e_gravado(j):  # noqa: F811
    ed, p = _abrir(j)
    m = j.proj.sap
    p.campos["tipo"].setCurrentIndex(p.campos["tipo"].findData("Super Dead"))   # mudou o DEAD e não deu ✓
    ed.e_pad.setText("SC")
    ed._novo_padrao()
    assert m.padroes["DEAD"].tipo == "Super Dead" and "Padrão SC" in p.lb_sel.text()
    ed.e_pad.setText("DEAD")                                       # nome que já existe: só escolhe
    ed._novo_padrao()
    assert "Padrão DEAD" in p.lb_sel.text() and len(m.padroes) == 2
