"""Vários esboços no mesmo plano (15/dez), como o FeatureManager do SOLIDWORKS: clicar no plano abre um esboço NOVO;
só o duplo clique num esboço da árvore abre ele para editar; as linhas dos outros esboços não se editam."""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import QtWidgets  # noqa: E402

from nucleo import esboco as S  # noqa: E402
from nucleo.esboco_modelo import esbocos as ES  # noqa: E402
from nucleo.projeto import Projeto  # noqa: E402

XY = "Plano XY (Z = 0)"


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    yield j
    j.modificado = False
    j.close()


def _linha(j, a, b):
    e = j.esb
    S.adicionar_linha(e.m, np.array(a, float), np.array(b, float), e.plano.nome)
    j.desenhar()


def test_plano_abre_esboco_novo_e_esboco_da_arvore_edita_ele(j):
    m = j.proj.sap
    j._arvore_editar(("plano", XY))                       # duplo clique no plano: Esboço1
    assert j.esb.ativo and j.esb.esboco_nome == "Esboço1"
    _linha(j, (0, 0, 0), (1000, 0, 0))
    j.esb.sair(True)
    j._arvore_editar(("plano", XY))                       # de novo no mesmo plano: Esboço2 (não reabre o 1)
    assert j.esb.esboco_nome == "Esboço2"
    _linha(j, (0, 500, 0), (1000, 500, 0))
    j.esb.sair(True)
    e = S.esboco_do_modelo(m)
    assert ES.nomes(e) == ["Esboço1", "Esboço2"] and [ln["esboco"] for ln in e["linhas"]] == ["Esboço1", "Esboço2"]
    itens = [j.arvore.topLevelItem(i).data(0, 0x0100) for i in range(j.arvore.topLevelItemCount())]
    assert ("esboco", "Esboço1") in itens and ("esboco", "Esboço2") in itens
    j._arvore_editar(("esboco", "Esboço1"))               # duplo clique no esboço: edita o 1
    assert j.esb.esboco_nome == "Esboço1" and j.esb.plano.nome == XY
    k2 = next(i for i, ln in enumerate(j.esb.linhas) if ln["esboco"] == "Esboço2")
    k1 = next(i for i, ln in enumerate(j.esb.linhas) if ln["esboco"] == "Esboço1")
    assert not j.esb._meu(j.esb.linhas[k2]) and j.esb._meu(j.esb.linhas[k1])   # a do Esboço2 não se edita
    _linha(j, (0, 0, 0), (0, 800, 0))
    j.esb.sair(True)
    assert len(ES.entidades(e, "Esboço1")["linhas"]) == 2 and len(ES.entidades(e, "Esboço2")["linhas"]) == 1


def test_esboco_novo_vazio_e_descartado_e_cancelar_nao_cria(j):
    j._arvore_editar(("plano", XY))
    j.esb.sair(True)                                      # saiu sem desenhar nada
    assert ES.nomes(S.esboco_do_modelo(j.proj.sap)) == []
    j._arvore_editar(("plano", XY))
    _linha(j, (0, 0, 0), (100, 0, 0))
    j.esb.sair(False)                                     # ✗: nada fica
    e = S.esboco_do_modelo(j.proj.sap)
    assert ES.nomes(e) == [] and not e["linhas"]


def test_excluir_esboco_apaga_so_as_entidades_dele(j):
    for y in (0, 500):
        j._arvore_editar(("plano", XY))
        _linha(j, (0, y, 0), (1000, y, 0))
        j.esb.sair(True)
    assert j.esb.excluir_esboco("Esboço1", perguntar=False) == 1
    e = S.esboco_do_modelo(j.proj.sap)
    assert ES.nomes(e) == ["Esboço2"] and [ln["esboco"] for ln in e["linhas"]] == ["Esboço2"]


def test_arquivo_antigo_vira_um_esboco_por_plano_e_gravar_mantem(tmp_path):
    import re
    from nucleo import modelador as M
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao.exportar_sap import escrever_s2k
    m = M.novo_modelo()
    S.adicionar_linha(m, np.zeros(3), np.array([1000.0, 0, 0]), XY)
    S.adicionar_linha(m, np.zeros(3), np.array([0, 0, 1000.0]), "Plano XZ (Y = 0)")
    e = S.esboco_do_modelo(m)
    assert ES.nomes(e) == []                              # desenhado fora de esboço: linha solta, sem migração
    arq = tmp_path / "m.$2k"
    escrever_s2k(m, arq)
    txt = arq.read_text(encoding="utf-8")                 # arquivo de antes de 15/dez: sem esboços
    txt = re.sub(r'TABLE:  "OPENSEES INTERFACE - ESBOCOS".*?(?=\nTABLE:|\nEND TABLE DATA)', "", txt, flags=re.S)
    txt = re.sub(r" Esboco=\S+", "", txt)
    arq.write_text(txt, encoding="utf-8")
    e = S.esboco_do_modelo(ler_sap(arq))
    assert [(s["nome"], s["plano"]) for s in ES.lista(e)] == [("Esboço1", XY), ("Esboço2", "Plano XZ (Y = 0)")]
    ES.novo(e, XY)                                        # um 2º esboço no XY, vazio, também é gravado
    m2 = ler_sap(arq)
    m2.esboco = e
    escrever_s2k(m2, arq)
    e2 = S.esboco_do_modelo(ler_sap(arq))
    assert ES.lista(e2) == ES.lista(e) and [ln["esboco"] for ln in e2["linhas"]] == ["Esboço1", "Esboço2"]
