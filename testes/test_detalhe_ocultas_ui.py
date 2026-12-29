"""Linhas ocultas na interface do detalhamento: o botão troca removidas → tracejadas → visíveis (desfazer volta),
as vistas da folha 2 mudam e o PDF/DXF saem com o tracejado."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import aba as A, acoes, exportar  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

pytestmark = pytest.mark.usefixtures("folhas_separadas")

app, j = _U.app, _U.j                                       # fixtures


def _linhas(ed):
    return sum(len(p[1]) for it in ed.cena.itens.values() if it.tipo == "vista" for p in it.prims if p[0] == "ls")


def test_linhas_ocultas_troca_e_exporta(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    k = [f.tipo for f in ed.des.folhas].index("vistas")
    ed.mostrar_folha(k)
    n_rem = _linhas(ed)
    acoes.ocultas(ed)                                             # → tracejadas
    assert ed.estado["opcoes"]["ocultas"] == "tracejadas" and _linhas(ed) > n_rem
    acoes.ocultas(ed, "visiveis")
    n_vis = _linhas(ed)
    assert n_vis > n_rem
    ed.desfazer()
    assert ed.estado["opcoes"]["ocultas"] == "tracejadas"
    exportar.pdf(ed.des, tmp_path / "o.pdf")
    from nucleo.detalhe import dxf
    dxf.exportar(ed.des, tmp_path / "o.dxf")
    assert (tmp_path / "o.pdf").stat().st_size > 1000 and (tmp_path / "o.dxf").stat().st_size > 1000
    from PySide6.QtWidgets import QToolButton
    bt = next(b for b in j.cm.paginas[A.TITULO].findChildren(QToolButton)
              if b.defaultAction() and b.defaultAction().text() == "Linhas ocultas")
    assert max(bt.fontMetrics().horizontalAdvance(t) for t in bt.text().split("\n")) <= bt.sizeHint().width()
    assert [a.text() for a in bt.menu().actions()] == ["Ocultas removidas", "Ocultas tracejadas", "Todas visíveis"]
