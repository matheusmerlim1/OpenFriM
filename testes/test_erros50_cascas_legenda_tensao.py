"""Legenda da vista de tensão no modelo em CASCAS (r50, 29/dez): dizia "máxima 0 MPa" (a máxima saía só das barras,
que em cascas não têm valor) e, em inglês, ficava "casca: pior das faces" (o nome da face ia em minúsculas e não
achava a tradução). A máxima agora inclui as cascas e o nome da face é traduzido."""
import os
import re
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


def test_maxima_da_tensao_inclui_cascas_e_face_traduzida(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.app import Janela
    from nucleo import idioma as I
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    try:
        j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
        j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
        j.cb_motor.setCurrentIndex(max(0, j.cb_motor.findData("interno")))
        combo = j.cb_combo.itemText(0)
        j.cb_combo.setCurrentText(combo)
        j._rodou(j.proj.rodar(combo, "1a", "interno"))
        v = "Tensão de von Mises"
        j.cb_vista.setCurrentText(v)
        cab = j._desenhar(j.vista, v, combo, j.rodada(), j.sl_passo.value())
        assert "casca: Pior das faces" in cab
        m = re.search(r"máxima ([-\d.,]+)", cab)
        assert m and float(m.group(1).replace(".", "").replace(",", ".")) > 0, cab
        antes = I.atual()
        I.definir("en")
        try:
            en = I.texto(cab)
        finally:
            I.definir(antes)
        assert "pior das faces" not in en.lower() and "Worst of the faces" in en, en
        assert "maximum" in en
    finally:
        j.modificado = False
        j.close()
