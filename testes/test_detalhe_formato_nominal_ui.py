"""Prancha geral com formato automático na interface: a aba mostra a folha no formato escolhido (A2 no pórtico de
teste); Tamanho da folha A3 fixa o formato; desfazer volta ao automático (nucleo/detalhe/geral.compor_formato)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import acoes  # noqa: E402
from nucleo.detalhe import formatos as F  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def test_formato_automatico_na_tela(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    k = [f.tipo for f in ed.des.folhas].index("geral")
    ed.mostrar_folha(k)
    assert ed.des.folhas[k].formato == "A2"
    W, _H = F.tamanho("A2")
    assert ed.cena.sceneRect().width() >= W                       # a folha na tela é a A2
    acoes.formato(ed, "A3")                                      # Tamanho da folha: o do usuário fica
    assert ed.des.folhas[k].formato == "A3"
    ed.desfazer()
    assert ed.des.folhas[k].formato == "A2"
