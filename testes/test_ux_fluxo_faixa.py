"""UX A16 (25/dez): a faixa segue o fluxo do projeto — geometria → seções/material → norma → apoios → cargas →
combinações → análise → verificação → relatório. A Norma só aparecia na aba 6 (depois de cargas e combinações) e as
Seções não tinham botão na faixa; agora as duas ficam na aba 2, junto dos Materiais."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

FLUXO = ["Membro estrutural", "Materiais", "Seções", "Norma e parâmetros", "Fixação", "Cargas", "Combinações",
         "Analisar", "Verificar norma", "Relatório"]


@pytest.fixture()
def j(tmp_path):
    QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    from interface.app import Janela
    from nucleo.projeto import Projeto
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.novo(tmp_path))
    yield j
    j.modificado = False
    j.close()


def _posicoes(j):
    """nome do botão → (nº da aba, ordem na aba) da 1ª vez que aparece."""
    pos = {}
    for k, pag in enumerate(j.cm.paginas.values()):
        for i, nome in enumerate(pag.botoes):
            pos.setdefault(nome, (k, i))
    return pos


def test_faixa_na_ordem_do_projeto(j):
    pos = _posicoes(j)
    seq = [pos[n] for n in FLUXO]
    assert seq == sorted(seq), list(zip(FLUXO, seq))


def test_norma_e_secoes_na_aba_2_sem_repetir(j):
    perfil = j.cm.paginas["2 Perfil"].botoes
    assert {"Seções", "Norma e parâmetros", "Materiais"} <= set(perfil)
    vezes = sum("Norma e parâmetros" in p.botoes for p in j.cm.paginas.values())
    assert vezes == 1
    perfil["Seções"].defaultAction().trigger()
    QtWidgets.QApplication.processEvents()
    assert j._docks["Estudo"].windowTitle() == "Seções"
