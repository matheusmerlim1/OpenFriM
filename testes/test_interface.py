"""Janela fora da tela (QT_QPA_PLATFORM=offscreen): abrir, rodar, verificar, selecionar barra, salvar figura, memória."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from nucleo.projeto import Projeto  # noqa: E402
from testes.test_projeto import S2K  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_fluxo_completo(app, tmp_path):
    from interface.app import Janela
    arq = tmp_path / "portico.$2k"
    arq.write_text(S2K, encoding="utf-8")
    j = Janela(fora_da_tela=True)
    j.proj = Projeto.abrir(arq, tmp_path / "trab")
    j.cb_combo.addItems(j.proj.combos)
    j.cb_motor.setCurrentIndex(1)                         # solver interno: não depende do OpenSees.exe
    j._rodou(j.proj.rodar("C1", "1a", "interno"))
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    j.selecionar(1)
    assert "razão" in j.lb_barra.text() and j.tb_est.rowCount() >= 2
    for v in ("Deformada", "Esforço M3", "Razão AISC"):
        j.cb_vista.setCurrentText(v)
        png = j.salvar_figura(legenda=v)
        assert os.path.getsize(png) > 10_000
    j.gerar_memoria(str(tmp_path / "m.docx"))
    assert (tmp_path / "m.docx").stat().st_size > 30_000
    j.close()
