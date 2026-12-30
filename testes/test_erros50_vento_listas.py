"""Erros r50 (7): Vento — ABNT NBR 6123: as listas Categoria, Classe, S3 e Ca cortavam o texto em 235 px
("II — campo aberto plano, poucos ob", "NBR 6123: faces planas Tab. 12 (Cx ir"). Agora o rótulo fica em cima do campo
e cada lista tem a largura do maior item (no idioma da tela); a janela continua cabendo em 1280×720."""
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


def test_listas_com_o_texto_inteiro(app, tmp_path):
    from interface.app import Janela
    from interface.vento_ui import DialogoVento
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    d = DialogoVento(j, j.proj.sap)
    d.show()
    app.processEvents()
    try:
        for cb in (d.cb_cat, d.cb_cls, d.cb_s3, d.cb_modo):
            fm = cb.fontMetrics()
            maior = max(fm.horizontalAdvance(cb.itemText(k)) for k in range(cb.count()))
            assert cb.minimumWidth() >= maior + 20, (cb.currentText(), cb.minimumWidth(), maior)   # mínimo: o
            assert cb.width() >= maior + 20                    # layout não encolhe a lista abaixo do maior item
        assert d.minimumSizeHint().height() <= 640           # largura: ~1 000 px na plataforma do Windows
    finally:
        d.close()
        j.modificado = False
        j.close()
