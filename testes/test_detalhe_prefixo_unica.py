"""Junção detalhamento-2 × erros-44: a 2ª folha única tem vistas próprias ("<id>/u:…"), e as vistas de detalhe e de
corte de uma vista com prefixo levam o prefixo da folha ("f5/d:1", "f5/s:2"); a chamada liga-se à vista com prefixo."""
import pytest

from nucleo.detalhe import ampliado as AM, chamadas as CH, estado as E, folha as FO, folhas as FL
from testes.detalhe_modelos import portico


@pytest.fixture()
def m():
    return portico()


def _vistas(d, fid):
    return {v.id: v for fo in d.folhas if fo.id == fid for v in fo.vistas}


def test_segunda_folha_unica_tem_vistas_proprias(m):
    est = E.novo()
    est["folhas"] = [dict(f) for f in FL.PADRAO_UNICA] + [{"id": "f4", "tipo": "unica"}]
    d = FO.gerar(m, est, {})
    assert {"u:iso", "u:frontal"} <= set(_vistas(d, "f1"))
    v4 = _vistas(d, "f4")
    assert {"f4/u:iso", "f4/u:frontal", "f4/u:superior", "f4/u:lateral"} <= set(v4)
    assert all(c["id"].startswith("f4/u:") for v in v4.values() for c in v.cotas)
    est["vistas"]["f4/u:frontal"] = {"apagada": True}
    d2 = FO.gerar(m, est, {})
    assert "f4/u:frontal" not in _vistas(d2, "f4") and "u:frontal" in _vistas(d2, "f1")


def test_detalhe_e_corte_na_folha_com_prefixo(m):
    est = E.novo()
    est["folhas"] = [dict(f) for f in FL.PADRAO] + [{"id": "f5", "tipo": "vistas"}]
    fo = next(f for f in FO.gerar(m, est, {}).folhas if f.id == "f5")
    fr = next(v for v in fo.vistas if v.id == "f5/frontal")
    px, py = AM.no_papel(fr, 4000.0, 3000.0)
    c = {"id": 1, "folha": "f5", "tipo": "detalhe", "ponta": [px, py], "pos": [px + 16, py + 12], "raio": 8.0,
         "numero": "A"}
    CH.ligar(c, fr)
    assert c["vista"] == "f5/frontal" and AM.id_vista(c) == "f5/d:1"
    est["chamadas"] += [c, {"id": 2, "folha": "f5", "tipo": "corte", "vista": "f5/superior",
                            "a": [-500.0, 1000.0], "b": [7500.0, 1000.0], "numero": "B"}]
    v5 = _vistas(FO.gerar(m, est, {}), "f5")
    assert v5["f5/d:1"].titulo == "DETALHE A" and v5["f5/s:2"].titulo == "CORTE B-B"
    assert not {"d:1", "s:2"} & set(v5)
    est["vistas"]["f5/d:1"] = {"escala": 5}
    assert _vistas(FO.gerar(m, est, {}), "f5")["f5/d:1"].escala == 5
