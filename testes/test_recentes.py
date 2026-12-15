"""Seta do botão Abrir com os últimos 10 modelos (pedido de 16/dez): núcleo (ordem, sem repetir, máximo 10) e
interface (salvar/abrir entram na lista, menu da seta, arquivo que sumiu fica apagado, clicar abre)."""
import os

import pytest

from nucleo import recentes as RC


def test_incluir_poe_no_topo_sem_repetir_e_corta_em_10():
    lst = []
    for k in range(12):
        lst = RC.incluir(lst, f"C:/m/modelo{k}.$2k")
    assert len(lst) == 10 and lst[0].endswith("modelo11.$2k") and not any("modelo1.$2k" in p for p in lst)
    lst = RC.incluir(lst, "c:\\M\\modelo5.$2k")                            # mesmo arquivo, outra caixa/barra
    assert lst[0].lower().endswith("modelo5.$2k") and sum("modelo5" in p for p in lst) == 1 and len(lst) == 10
    assert RC.de_texto(RC.para_texto(lst)) == lst and RC.de_texto("") == [] and RC.de_texto(None) == []


os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")
from nucleo.projeto import Projeto  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture()
def j(app, tmp_path):
    from interface.app import Janela
    j = Janela(fora_da_tela=True)
    j.limpar_recentes()
    j._carregar(Projeto.novo(tmp_path))
    yield j
    j.modificado = False
    j.close()


def test_salvar_e_abrir_entram_nos_recentes_e_a_seta_abre(j, tmp_path):
    a = tmp_path / "um.$2k"
    j.proj.salvar(a)
    b = tmp_path / "dois.$2k"
    j.proj.salvar(b)
    j.abrir(str(a))
    j.abrir(str(b))
    assert [os.path.basename(p) for p in j.recentes()] == ["dois.$2k", "um.$2k"]
    mn = j.menu_recentes
    mn.aboutToShow.emit()
    textos = [x.text() for x in mn.actions() if x.text()]
    assert textos[0] == "Abrir…" and "dois.$2k" in textos[1] and "um.$2k" in textos[2]
    os.remove(a)                                                          # sumiu: fica na lista, apagado
    mn.aboutToShow.emit()
    um = next(x for x in mn.actions() if "um.$2k" in x.text())
    assert not um.isEnabled() and "(não encontrado)" in um.text()
    j.abrir_recente(str(b))
    assert j.proj.arquivo.name == "dois.$2k"
    j.limpar_recentes()
    mn.aboutToShow.emit()
    assert any("nenhum modelo recente" in x.text() for x in mn.actions())
