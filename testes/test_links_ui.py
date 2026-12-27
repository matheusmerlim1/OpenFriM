"""Comando Link na interface (09/dez: "no sap é possível colocar um link quando se deseja fixar uma peça com pontos não
conectados. adicione isso tb")."""
import os

import numpy as np
import pytest

from nucleo import modelador as M

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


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
    j.logs = []
    j.log = lambda t: j.logs.append(t)
    yield j
    j.modificado = False
    j.close()


def _solto(j, dz=300.0):
    """Nó solto acima do 1º nó com barra (a peça a prender)."""
    m = j.proj.sap
    j0 = next(iter(m.juntas))
    return j0, M.adicionar_no(m, *(m.juntas[j0] + [0, 0, dz]))


def test_botao_e_menu_existem(j):
    assert "Link" in j.cm.paginas["5 Fixações e cargas"].botoes


def test_criar_link_rigido_clicando_dois_nos(j):
    m = j.proj.sap
    a, b = _solto(j)
    j.abrir_pm("link")
    assert j.pm.g_link.isVisibleTo(j.pm) and not j.pm.g_pad.isVisibleTo(j.pm)
    assert j.pm.cb_link.currentText() == "Rígido" and all(ck.isChecked() for ck in j.pm.ck_link)
    j.pm.alternar(a)
    j.pm.alternar(b)
    assert j.pm.pares_link() == [(a, b)]
    j.desenhar()                                                       # prévia verde na vista, sem erro
    assert j._pm_ok()
    (k, lk), = m.links.items()
    assert (lk["i"], lk["j"], lk["prop"]) == (a, b, "LINK_RIGIDO")
    assert j.arvore.item_de(("link", k)) is not None
    assert j._desenhar_links(j.vista, [(a, b)]) == 1
    assert any("Link Rígido" in t for t in j.logs)


def test_todos_ao_primeiro_e_personalizado(j):
    m = j.proj.sap
    a, b = _solto(j, 300)
    c = M.adicionar_no(m, *(m.juntas[a] + [0, 0, 600]))
    j.abrir_pm("link")
    j.pm.rb_primeiro.setChecked(True)
    for n in (a, b, c):
        j.pm.alternar(n)
    j.pm.ck_link[4].setChecked(False)                                  # R2 livre → personalizado
    assert j.pm.cb_link.currentText() == "Personalizado"
    j.pm.cb_link.setCurrentText("Rotulado")
    assert [ck.isChecked() for ck in j.pm.ck_link] == [True, True, True, True, False, False]
    assert j._pm_ok()
    assert sorted((lk["i"], lk["j"]) for lk in m.links.values()) == sorted([(a, b), (a, c)])
    assert {lk["prop"] for lk in m.links.values()} == {"LINK_ROTULADO"}


def test_sem_gdl_preso_nao_aplica(j):
    a, b = _solto(j)
    j.abrir_pm("link")
    j.pm.alternar(a)
    j.pm.alternar(b)
    for ck in j.pm.ck_link:
        ck.setChecked(False)
    with pytest.raises(ValueError):
        j.pm.aplicar()


def test_editar_pela_arvore_e_excluir(j):
    m = j.proj.sap
    a, b = _solto(j)
    k = M.adicionar_link(m, a, b, M.prop_link_para(m, [True] * 6))
    j._modelo_mudou()
    j._arvore_editar(("link", k))
    assert j.pm_ativo and j.pm.modo == "link" and j.pm.sel == [a, b]
    assert not j.pm.rb_primeiro.isEnabled()
    j.pm.cb_link.setCurrentText("Rotulado")
    assert j._pm_ok()
    assert len(m.links) == 1 and next(iter(m.links.values()))["prop"] == "LINK_ROTULADO"
    k2 = next(iter(m.links))
    j._arvore_escolheu(("link", k2))
    j.desenhar()                                                       # realce do link escolhido
    j._arvore_excluir(("link", k2))
    assert not m.links and j.arvore.item_de(("link", k2)) is None


def test_analise_com_link_e_aviso_de_mola(j):
    """A peça solta presa por link recebe a carga e leva ao apoio. Erros-26: a mola do link com comprimento entra como
    mola (nucleo/links_comprimento) — sem a atenção "rigidez finita tratada como rígida" no log."""
    m = j.proj.sap
    a, b = _solto(j)
    M.definir_prop_link(m, "MOLA", [100.0, True, True, True, True, True])
    M.adicionar_link(m, a, b, "MOLA")
    p = next(iter(m.padroes))
    M.carga_nodal(m, p, b, [0, 0, -1000.0, 0, 0, 0])
    j._modelo_mudou()
    combo = j.proj.combos[0]
    rod = j.proj.rodar(combo, "1a", "interno")
    j._rodou(rod)
    assert not any("rigidez finita" in t for t in j.logs)
    _, mapa = j.proj.malha(combo)
    assert b not in mapa["inativos"]
    assert np.isfinite(rod.final.desloc).all()
