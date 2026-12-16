"""Um perfil só (pedido de 16/dez): clique na vista marca só a barra clicada, Del tira só ela, botão direito tem
"Remover perfil"; a linha do esboço perde o perfil só quando todas as barras dela saem."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import arvore_modelo as A  # noqa: E402
from nucleo import esboco as S  # noqa: E402
from nucleo import esboco_geo as G  # noqa: E402
from nucleo import modelador as M  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

PL = S.plano_base("XZ")


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    yield j
    j.modificado = False
    j.close()


def test_clicar_na_barra_marca_so_ela_e_del_tira_so_ela(j):
    """16/dez (2º pedido): o clique na vista marca SÓ o perfil clicado (o membro aparece na árvore); Del tira só ele;
    botão direito tem "Remover perfil"."""
    from nucleo.esboco_modelo.membros import membro_estrutural
    m = j.proj.sap
    G.linha(m, PL, (0, 0), (3000, 0))
    G.linha(m, PL, (0, 0), (0, 2000))
    G.linha(m, PL, (3000, 0), (3000, 2000))
    membro_estrutural(m, [0], "W250X38.5")
    membro_estrutural(m, [1, 2], "W200X15")                  # um membro com duas barras
    j.arvore.carregar(m)
    fs = [f for f, b in m.barras.items() if b["secao"] == "W200X15"]
    assert len(fs) == 2
    j.selecionar(fs[0])
    it = j.arvore.currentItem()
    assert it is not None and it.data(0, 0x0100)[:2] == ("membro", "W200X15")   # o membro dela na árvore
    assert j.destaque == ("barra", fs[0]) and j.barras_realcadas() == {fs[0]}   # só ela realçada
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent, Qt
    j.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Delete, Qt.NoModifier))
    assert fs[0] not in m.barras and fs[1] in m.barras and len(m.barras) == 2
    assert len(m.esboco["linhas"]) == 3
    menu = j.menu_barra(fs[1])
    rem = next(a for a in menu.actions() if a.text().startswith("Remover perfil"))
    rem.trigger()
    assert fs[1] not in m.barras and len(m.barras) == 1
    j.desfazer()
    assert len(j.proj.sap.barras) == 2                                    # Ctrl+Z volta


def test_excluir_barras_so_tira_o_perfil_da_linha_quando_todas_saem():
    from nucleo.edicao.nos_barras import dividir_barra
    from nucleo.esboco_modelo.membros import membro_estrutural
    m = M.novo_modelo()
    G.linha(m, PL, (0, 0), (3000, 0))
    membro_estrutural(m, [0], "W250X38.5")
    fs = dividir_barra(m, next(iter(m.barras)), 2)                       # 2 barras na mesma linha
    assert len(fs) == 2
    r = A.excluir_barras(m, fs[:1])
    assert r["barras"] == fs[:1] and r["linhas"] == 0 and m.esboco["linhas"][0]["perfil"]   # a outra continua
    r = A.excluir_barras(m, fs[1:])
    assert r["linhas"] == 1 and not m.esboco["linhas"][0]["perfil"]
