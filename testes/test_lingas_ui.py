"""Linga na interface (22/dez): campos no painel do içamento (sem seletor de perfil), grupo "Lingas" na árvore com
editar / voltar a barra / excluir, "Converter em linga" no membro, desenho na vista e textos sem corte."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QLabel

from interface.lingas_ui import GrupoLinga
from nucleo import icamento as I
from nucleo import lingas as LG
from testes.test_fadiga_icamento import _estrado
from testes.test_icamento_painel import _abrir
from testes.test_simulacoes import app, j  # noqa: F401


def test_grupo_linga_ea_tipico_e_editar(app):  # noqa: F811
    g = GrupoLinga()
    g.carregar({"tipo": "corrente", "d": 13, "wll": 5.3})
    assert g.dados()["tipo"] == "corrente" and "típico" in g.lb_ea.text() and not g.sp_ea.isVisibleTo(g)
    assert g.lb_d.text() == LG.TIPOS["corrente"]["dim"]
    g.ck_ea.setChecked(True)
    g.sp_ea.setValue(12345)
    assert g.dados()["EA"] == pytest.approx(12345e3) and "típico" not in g.lb_ea.text()
    g.carregar({"tipo": "cinta", "d": 60, "wll": 2})
    assert g.lb_d.text() == "Largura da cinta" and not g.ck_ea.isChecked()


def test_painel_do_icamento_pede_a_linga_e_nao_perfil(j, tmp_path):  # noqa: F811
    _abrir(j, tmp_path)
    p = j.icamento()
    textos = [c.currentText() for c in p.findChildren(QComboBox)] + [lb.text() for lb in p.findChildren(QLabel)]
    assert not any("perfil" in t.lower() for t in textos)
    p.linga.carregar({"tipo": "cabo", "d": 26, "wll": 6.5, "mbl": 420})
    prm = j.ic_parametros()
    assert prm["linga"]["d"] == 26 and prm["linga"]["mbl"] == 420 and prm["diametro"] == 26
    j.modificado = False
    j.ic_confirmar(gerar=True)
    n = j.proj.sap
    fs = I.config(n)["lingas"]
    assert all(n.barras[f]["linga"]["wll"] == 6.5 for f in fs)
    it = j.arvore.item_de(("grupo_lingas",))
    assert it is not None and it.childCount() == len(fs) and "WLL 6,5 t" in it.child(0).text(0)
    membros = [x for x in j.arvore._todos() if (x.data(0, Qt.UserRole) or ("",))[0] == "membro"]
    assert all(I.SECAO not in x.text(0) for x in membros)            # linga fora de "Membros estruturais"
    j.desenhar()
    assert "lingas" in j.vista.actors


def test_arvore_converter_editar_voltar_e_excluir(j, tmp_path):  # noqa: F811
    m, P = _abrir(j, tmp_path)
    ch = next(x.data(0, Qt.UserRole) for x in j.arvore._todos() if (x.data(0, Qt.UserRole) or ("",))[0] == "membro")
    acoes = {a.text(): a for a in j.arvore.montar_menu(None, j.arvore.item_de(ch)).actions()}
    assert "Converter em linga…" in acoes

    def escolher(d):
        d.grupo.carregar({"tipo": "cabo", "d": 16, "wll": 2})
        return True
    from interface import lingas_ui as LU
    fs = LU.converter(j, ch, escolher)
    m = j.proj.sap
    assert fs and all(m.barras[f]["linga"]["d"] == 16 and m.barras[f]["cabo"] for f in fs)
    it = j.arvore.item_de(("linga", fs[0]))
    acoes = {a.text() for a in j.arvore.montar_menu(None, it).actions()}
    assert {"Editar linga…", "Voltar a barra comum (perfil)", "Excluir linga (Del)"} <= acoes
    LU.converter(j, ("linga", fs[0]), lambda d: (d.grupo.sp_d.setValue(20), True)[1])
    assert m.barras[fs[0]]["linga"]["d"] == 20
    LU.desfazer(j, ("grupo_lingas",))
    assert not LG.lingas(m) and m.barras[fs[0]]["secao"] == "W"
    j.desfazer()                                                           # Ctrl+Z: volta a ser linga
    m = j.proj.sap
    assert LG.lingas(m)
    n0 = len(m.barras)
    j._arvore_excluir(("linga", LG.lingas(m)[0]))
    assert len(j.proj.sap.barras) == n0 - 1


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_campos_da_linga_sem_corte(j, tmp_path, tema):  # noqa: F811
    antes = j.tema
    j.definir_tema(tema)
    try:
        j.resize(1366, 768)
        j.show()
        _abrir(j, tmp_path)
        p = j.icamento()
        p.linga.ck_ea.setChecked(True)
        QApplication.processEvents()
        for lb in p.linga.findChildren(QLabel):
            if lb.isVisible() and lb.text():
                assert lb.wordWrap() or lb.width() >= lb.sizeHint().width() - 1, lb.text()
        for w in (p.linga.cb_tipo, p.linga.sp_d, p.linga.sp_wll, p.linga.sp_mbl, p.linga.sp_ea):
            assert w.isVisible() and w.width() >= min(w.minimumSizeHint().width(), 50) - 1
        for ck in p.linga.findChildren(QCheckBox):
            assert ck.width() >= ck.sizeHint().width() - 1, ck.text()
    finally:
        j.definir_tema(antes)


def test_lingas_frouxas_tracejadas_na_vista(j, tmp_path):  # noqa: F811
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    m, P = _estrado()
    ol = [P[(0, 0)], P[(6000, 0)], P[(0, 4000)], P[(6000, 4000)]]
    n, r = I.montar(m, ol, ["DEAD"], I.NORMAS[0])
    M.carga_nodal(n, "DEAD", P[(0, 4000)], (0, 0, 15000.0, 0, 0, 0))
    Projeto(tmp_path / "ic.$2k", tmp_path / "t", n).salvar()
    j.abrir(str(tmp_path / "ic.$2k"))
    rod = j.proj.rodar(I.COMBOS["estatico"], "1a", "interno")
    from interface import lingas_ui as LU
    assert LU.frouxas(j.proj, rod) and LU.desenhar(j, j.vista, rod) == 4
    assert "lingas_frouxas" in j.vista.actors
