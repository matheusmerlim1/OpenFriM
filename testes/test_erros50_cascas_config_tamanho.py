"""Erros r50 (1): Configurar cascas… cabe numa tela de 1280×720. Antes os três grupos ficavam empilhados (altura
mínima ~784 px na plataforma do Windows): em notebook de 720 px os botões ✓ Aplicar / Excluir / Regerar ficavam
fora da tela. Agora Geral e Parâmetros ficam lado a lado; nenhum botão, caixa ou título fica cortado."""
import os
import shutil

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from PySide6.QtGui import QFontMetrics  # noqa: E402

from nucleo.projeto import Projeto  # noqa: E402

MODELO = os.path.join(os.path.dirname(__file__), "usuarios", "modelos", "portico.$2k")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_cabe_em_1280x720_sem_texto_cortado(app, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENFRIM_SEM_PARALELO", "1")
    from interface.app import Janela
    from interface.janela.casca_ribbon import abrir_config
    arq = tmp_path / "m.$2k"
    shutil.copy(MODELO, arq)
    j = Janela(fora_da_tela=True)
    j._carregar(Projeto.abrir(arq, tmp_path / "trab"))
    j.cb_modelo.setCurrentIndex(j.cb_modelo.findData("cascas"))
    d = abrir_config(j)
    app.processEvents()
    try:
        dica = d.minimumSizeHint()
        assert dica.height() <= 620, dica                   # 720 − barra de tarefas − título da janela
        assert dica.width() <= 1200, dica
        for k in range(d.abas.count()):                     # casca-5: Controle de malha / Análise inteligente
            d.abas.setCurrentIndex(k)
            app.processEvents()
            _sem_corte(d)
    finally:
        d.close()
        j.modificado = False
        j.close()


def _sem_corte(d):
    """Nenhum botão, caixa, título ou lista cortado nos widgets visíveis (os da outra aba se veem na vez dela)."""
    def vis(tipo):
        return [w for w in d.findChildren(tipo) if w.isVisible()]
    for w in vis(QtWidgets.QPushButton) + vis(QtWidgets.QCheckBox):
        assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.text()), w.text()
    for w in vis(QtWidgets.QGroupBox):
        assert w.width() >= QFontMetrics(w.font()).horizontalAdvance(w.title()), w.title()
    for w in vis(QtWidgets.QComboBox):
        maior = max(QFontMetrics(w.font()).horizontalAdvance(w.itemText(k)) for k in range(w.count()))
        assert w.width() >= maior, w.currentText()
