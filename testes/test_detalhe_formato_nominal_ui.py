"""Prancha geral com formato automático na interface: a aba mostra a folha no formato escolhido (A3 no pórtico de
teste, com o arranjo "largo" a 1:100 ou maior — nucleo/detalhe/arranjo_geral); Tamanho da folha A2 fixa o formato;
desfazer volta ao automático (nucleo/detalhe/geral.compor_formato)."""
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
    fo = ed.des.folhas[k]
    assert fo.formato == "A3" and max(v.escala for v in fo.vistas) <= 100
    acoes.formato(ed, "A2")                                      # Tamanho da folha: o do usuário fica
    assert ed.des.folhas[k].formato == "A2"
    W, _H = F.tamanho("A2")
    assert ed.cena.sceneRect().width() >= W                       # a folha na tela é a A2
    ed.desfazer()
    assert ed.des.folhas[k].formato == "A3"
