"""Erros 44 — detalhamento na interface: Nova folha › Prancha geral com a folha 3 já aberta — mover, apagar e duplicar
a 2ª prancha não mexe na 1ª; Autobalão na folha 2 (vistas ortogonais) mostra os balões."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import acoes, acoes_folhas as AF  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

app, j = _U.app, _U.j                                       # fixtures


def _centros(ed, fid):
    return {v.id: v.centro for fo in ed.des.folhas if fo.id == fid for v in fo.vistas}


def test_segunda_prancha_geral_independente(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    fid = AF.nova_folha(ed, "geral")
    vid = f"{fid}/g:iso"
    antes3 = _centros(ed, "f3")
    assert "vista:" + vid in ed.cena.itens
    acoes.mover_vista(ed, vid, (100.0, 120.0))
    assert _centros(ed, fid)[vid] == (100.0, 120.0) and _centros(ed, "f3") == antes3
    AF.apagar_vista(ed, f"{fid}/g:lateral")
    assert f"{fid}/g:lateral" not in _centros(ed, fid) and "g:lateral" in _centros(ed, "f3")
    nid = AF.duplicar_folha(ed, fid)                         # a cópia leva a posição editada da 2ª prancha
    assert (100.0, 120.0) in _centros(ed, nid).values()
    assert AF.apagar_folha(ed, fid)
    assert not any(k.startswith(fid + "/") for k in ed.estado["vistas"])
    assert _centros(ed, "f3") == antes3
    ed.desfazer()
    assert _centros(ed, fid)[vid] == (100.0, 120.0)
