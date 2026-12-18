"""Catálogo de perfis fora da abertura da janela (17/dez, rodada 2 de tempo): o catálogo do SOLIDWORKS (~25 MB,
~0,6–0,8 s) era lido ao criar a janela só para encher listas de perfis. Agora a lista é montada quando usada
(ComboPreguicoso), a leitura pode correr em 2º plano (secoes.precarregar) e é feita uma vez só. Por contagem."""
import json
import os
import threading
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from nucleo import modelador as M  # noqa: E402
from nucleo import perfis_sw as P  # noqa: E402
from nucleo.edicao import secoes as SE  # noqa: E402
from interface.editor_abas.util import ComboPreguicoso  # noqa: E402


@pytest.fixture(autouse=True)
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def catalogo_lento(tmp_path, monkeypatch):
    """Catálogo pequeno num arquivo temporário; conta e atrasa as leituras."""
    arq = tmp_path / "perfis_solidworks.json"
    arq.write_text(json.dumps({"X1": {"d": 1.0, "A": 2.0}}), encoding="utf-8")
    monkeypatch.setattr(P, "ARQ_CATALOGO", arq)
    n = {"leituras": 0}
    from nucleo import perfis_sw_indice as PI
    orig = PI.ler_e_indexar

    def ler(a, *x, **k):                                  # a leitura do arquivo (perfis_sw._ler → ler_e_indexar)
        n["leituras"] += 1
        time.sleep(0.2)
        return orig(a, *x, **k)
    monkeypatch.setattr(PI, "ler_e_indexar", ler)
    P.carregar.cache_clear()
    M.catalogo.cache_clear()
    yield n
    P.carregar.cache_clear()
    M.catalogo.cache_clear()


def test_leitura_uma_vez_com_duas_threads(catalogo_lento):
    res = []
    ts = [threading.Thread(target=lambda: res.append(P.carregar())) for _ in range(3)]
    for t in ts:
        t.start()
    res.append(P.carregar())
    for t in ts:
        t.join()
    assert catalogo_lento["leituras"] == 1 and all(r is res[0] for r in res) and "X1" in res[0]


def test_precarregar_e_depois_pedir_nao_le_de_novo(catalogo_lento):
    t = SE.precarregar()
    cat = M.catalogo()                                   # chega durante a leitura em 2º plano: espera a mesma
    t.join()
    assert "X1" in cat and catalogo_lento["leituras"] == 1


def test_combo_preguicoso_monta_a_lista_so_ao_usar():
    n = {"montou": 0}

    def lista(cb):
        n["montou"] += 1
        cb.addItems(["A", "B", "W150X29.8"])
    cb = ComboPreguicoso(lista)
    cb.setCurrentText("W150X29.8")
    assert n["montou"] == 0 and cb.currentText() == "W150X29.8"
    assert cb.count() == 3 and n["montou"] == 1           # pedir a lista monta (uma vez)
    assert cb.currentText() == "W150X29.8"
    cb.showPopup()
    cb.hidePopup()
    assert n["montou"] == 1
    cb.adiar(lista, "B")                                  # troca a lista: de novo só ao usar
    assert n["montou"] == 1 and cb.currentText() == "B"
    assert cb.itemText(0) == "A" and n["montou"] == 2 and cb.currentText() == "B"
