"""Fora do esboço, Linha/Retângulo/Círculo pedem o plano E listam os esboços que já existem (pedido de 16/dez):
clicar num deles abre esse esboço para editar, já com a ferramenta escolhida."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo import esboco as S  # noqa: E402
from nucleo.esboco_modelo import esbocos as ES  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    yield j
    j.modificado = False
    j.close()


def test_sem_esboco_o_painel_so_mostra_os_planos(j):
    j.esb.iniciar("linha")
    assert j.esb.escolhendo == "linha"
    assert j.esb.pep.g_esb.isHidden() and "existente" not in j.esb.pep.lb_msg.text()


def test_esboco_existente_aparece_e_clique_abre_ele_com_a_ferramenta(j):
    j._arvore_editar(("plano", "Plano XY (Z = 0)"))
    S.adicionar_linha(j.esb.m, np.array((0, 0, 0), float), np.array((1000, 0, 0), float), j.esb.plano.nome)
    j.esb.sair(True)
    e = S.esboco_do_modelo(j.proj.sap)
    nome = e["linhas"][0].get("esboco")
    assert nome in ES.nomes(e)
    j.esb.iniciar("retangulo")
    pep = j.esb.pep
    assert not pep.g_esb.isHidden() and "esboço existente" in pep.lb_msg.text()
    itens = [pep.lista_esb.item(i).data(0x0100) for i in range(pep.lista_esb.count())]
    assert itens == [nome]
    pep.lista_esb.itemClicked.emit(pep.lista_esb.item(0))
    assert j.esb.ativo and not j.esb.escolhendo and j.esb.ferramenta == "retangulo"
