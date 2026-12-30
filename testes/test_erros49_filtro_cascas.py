"""Erros r49 (1): modelo em CASCAS com o filtro do resultado ligado (Exibição › Filtro, limite) e "Resultados: perfis"
— a Deformada saía "(vista indisponível: attempt to get argmin of an empty sequence)": os rótulos de valor eram
procurados entre os elementos de barra, que no modelo em cascas não existem."""
import os
import shutil

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_rotulos_no_filtro_sem_elementos_de_barra():
    from interface.janela.grafico import GraficoMixin
    g = {"elementos": np.zeros((0, 2), int)}
    pts = np.zeros((3, 3))
    assert GraficoMixin._rotulos_no_filtro(pts, g, [(0, 0, 0), (1, 0, 0)], np.zeros(0, bool)) == [0, 1]


def test_rotulos_no_filtro_com_barras_continua_filtrando():
    from interface.janela.grafico import GraficoMixin
    g = {"elementos": np.array([[0, 1], [1, 2]])}
    pts = np.array([[0.0, 0, 0], [1, 0, 0], [2, 0, 0]])
    assert GraficoMixin._rotulos_no_filtro(pts, g, [(0.5, 0, 0), (1.5, 0, 0)], np.array([False, True])) == [1]


def test_deformada_em_cascas_com_filtro_e_perfis(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.app import Janela
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    j.cb_motor.setCurrentIndex(max(0, j.cb_motor.findData("interno")))
    combo = j.cb_combo.itemText(0)
    j.cb_combo.setCurrentText(combo)
    j._rodou(j.proj.rodar(combo, "1a", "interno"))
    j.ac_perfis_res.setChecked(True)
    j.filtro.setChecked(True)
    j.filtro.ck_lim.setChecked(True)
    j.filtro.sp_lim.setValue(1e6)
    for v in ("Deformada", "Deslocamento |U|"):
        if j.cb_vista.findText(v) < 0:
            continue
        j.cb_vista.setCurrentText(v)
        j.desenhar()
        assert "indispon" not in (j._cab_atual or ""), j._cab_atual
    j.modificado = False
    j.close()
