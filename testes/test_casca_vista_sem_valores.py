"""Modelo em CASCAS com "Resultados: perfis" ligado (29/dez: "resultado em perfil não está funcionando" — a vista
mostrava "(vista indisponível: zero-size array to reduction operation minimum which has no identity)"): vista sem
valor por barra nem por casca (ex.: modo de flambagem de uma análise de 1ª ordem) desenha o modelo e avisa."""
import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_todas_as_vistas_em_cascas_sem_erro(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.app import Janela
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.ac_perfis_res.setChecked(True)
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    j.cb_motor.setCurrentIndex(max(0, j.cb_motor.findData("interno")))
    combo = j.cb_combo.itemText(0)
    j.cb_combo.setCurrentText(combo)
    j._rodou(j.proj.rodar(combo, "1a", "interno"))
    vistas = [j.cb_vista.itemText(i) for i in range(j.cb_vista.count())]
    assert "Modo de flambagem" in vistas
    for v in vistas:
        j.cb_vista.setCurrentText(v)
        cab = j._desenhar(j.vista, v, combo, j.rodada(), j.sl_passo.value())
        if v == "Modo de flambagem":
            assert "sem valores desta vista no modelo em cascas" in cab
    j.modificado = False
    j.close()
