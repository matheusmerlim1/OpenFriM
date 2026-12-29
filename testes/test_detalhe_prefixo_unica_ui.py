"""Junção detalhamento-2 × erros-44 na interface: detalhe e corte numa 2ª folha "vistas" (vistas "<id>/…") criam as
vistas "<id>/d:…"/"<id>/s:…"; Delete numa delas tira a chamada e desfazer traz de volta; a 2ª folha única tem
vistas próprias."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest  # noqa: E402

pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")

from interface.detalhe import acoes, acoes_folhas as AF  # noqa: E402
from nucleo.detalhe import ampliado as AM  # noqa: E402
from testes import test_detalhe_ui as _U  # noqa: E402

app, j = _U.app, _U.j                                       # fixtures


def _vistas(ed, fid):
    return {v.id: v for fo in ed.des.folhas if fo.id == fid for v in fo.vistas}


def test_detalhe_e_corte_em_folha_com_prefixo(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    AF.nova_folha(ed, "vistas")                              # a 1ª do tipo fica sem prefixo; a 2ª tem
    fid = AF.nova_folha(ed, "vistas")
    fr = _vistas(ed, fid)[f"{fid}/frontal"]
    x0, y0, x1, y1 = fr.geo.caixa
    acoes.nova_chamada(ed, fid, "detalhe", AM.no_papel(fr, (x0 + x1) / 2, y1), vista=fr)
    dv = [k for k in _vistas(ed, fid) if k.startswith(f"{fid}/d:")]
    assert len(dv) == 1 and "vista:" + dv[0] in ed.cena.itens
    su = _vistas(ed, fid)[f"{fid}/superior"]
    sx0, sy0, sx1, sy1 = su.geo.caixa
    ym = (sy0 + sy1) / 2
    assert acoes.novo_corte(ed, fid, su, AM.no_papel(su, sx0, ym), AM.no_papel(su, sx1, ym))
    sv = [k for k in _vistas(ed, fid) if k.startswith(f"{fid}/s:")]
    assert len(sv) == 1
    n = len(ed.estado["chamadas"])
    AF.apagar_vista(ed, dv[0])
    assert dv[0] not in _vistas(ed, fid) and len(ed.estado["chamadas"]) == n - 1
    AF.apagar_vista(ed, sv[0])
    assert sv[0] not in _vistas(ed, fid) and len(ed.estado["chamadas"]) == n - 2
    ed.desfazer()
    ed.desfazer()
    assert dv[0] in _vistas(ed, fid) and sv[0] in _vistas(ed, fid)


def test_segunda_folha_unica_na_interface(j, tmp_path):
    ed = _U._abrir(j, tmp_path)
    a = AF.nova_folha(ed, "unica")
    b = AF.nova_folha(ed, "unica")
    va, vb = _vistas(ed, a), _vistas(ed, b)
    assert va and vb and not set(va) & set(vb)
    acoes.mover_vista(ed, next(k for k in vb if k.endswith("u:iso")), (100.0, 120.0))
    assert {v.centro for v in _vistas(ed, a).values()} == {v.centro for v in va.values()}
