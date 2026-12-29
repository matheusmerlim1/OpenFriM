"""Folha única na interface do detalhamento: as abas (folha única + prancha geral), mover a frontal leva a superior
alinhada, desfazer, Nova folha ▾ Folha única (nucleo/detalhe/unica)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import acoes, acoes_folhas as AF  # noqa: E402
from nucleo.detalhe import unica as UN  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

app, j = _U.app, _U.j                                       # fixtures


def test_folha_unica_na_tela(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    assert [f.tipo for f in ed.des.folhas] == ["unica", "geral"] and ed.abas.count() == 3     # + a aba "+"
    its = ed.cena.itens
    assert {"vista:" + v for v in UN.IDS} <= set(its) and "tabela:0" in its
    x0 = ed.des.folhas[0].vistas[2].centro[0]                          # superior
    acoes.mover_vista(ed, "u:frontal", (120.0, 220.0))
    assert ed.des.folhas[0].vistas[2].centro[0] == pytest.approx(120.0)  # a superior anda junto em x
    ed.desfazer()
    assert ed.des.folhas[0].vistas[2].centro[0] == pytest.approx(x0)
    AF.nova_folha(ed, "unica")                                       # Nova folha ▾ Folha única
    assert [r["tipo"] for r in ed.estado["folhas"]] == ["unica", "geral", "unica"]
    assert [f.tipo for f in ed.des.folhas][:3] == ["unica", "geral", "unica"]
    ed.desfazer()
    assert ed.estado["folhas"] == [] and [f.tipo for f in ed.des.folhas] == ["unica", "geral"]
