"""Prancha geral na interface com a folha em A4 deitado (Propriedades da folha): as vistas não passam por cima da
tabela de quantidades nem do carimbo; desfazer volta ao A3."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import acoes_folhas as AF  # noqa: E402
from nucleo.detalhe import arranjo_geral as AR  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def test_prancha_geral_a4_nao_cruza_na_tela(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    k = [f.tipo for f in ed.des.folhas].index("geral")
    fid = ed.des.folhas[k].id
    AF.propriedades_folha(ed, fid, formato="A4")
    ed.mostrar_folha(k)
    fo = ed.des.folhas[k]
    assert fo.formato == "A4" and AR.cruzamento(fo) <= AR.TOL
    its = ed.cena.itens
    tab = its["tabela:quant"].sceneBoundingRect()
    for vid in ("g:portico", "g:iso", "g:superior", "g:lateral"):
        r = its["vista:" + vid].sceneBoundingRect()
        assert not r.adjusted(1, 1, -1, -1).intersects(tab), vid
    ed.desfazer()
    assert ed.des.folhas[k].formato != "A4"
