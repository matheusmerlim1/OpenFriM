"""Símbolo de solda (filete com a dimensão) e bloco de notas gerais (nucleo/detalhe/anotacoes): primitivas, lugar
padrão acima do carimbo, na folha e no DXF — núcleo (interface: test_detalhe_anotacoes_ui)."""
import pytest

from nucleo.detalhe import anotacoes as AN, estado as E, folha as FO, formatos as F, primitivas as PR
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")


def test_simbolo_de_solda():
    c = {"tipo": "solda", "ponta": [100.0, 100.0], "pos": [112.0, 112.0], "texto": "5"}
    ps = AN.prims_solda(c)
    assert ps[0] == ("l", 100.0, 100.0, 112.0, 112.0, ps[0][5])                 # linha de chamada
    assert ps[1][0] == "p" and ps[1][2] is True and ps[1][1][0] == (100.0, 100.0)   # seta cheia na junta
    ref = ps[2]
    assert ref[0] == "l" and ref[2] == ref[4] == 112.0 and ref[3] - ref[1] == pytest.approx(AN.REF)
    tri = next(p for p in ps if p[0] == "p" and p[2] is False)
    ys = [q[1] for q in tri[1]]
    assert max(ys) == 112.0 and min(ys) == pytest.approx(112.0 - AN.TRI)        # embaixo da referência
    t = next(p for p in ps if p[0] == "t")
    assert t[4] == "5" and t[1] < min(q[0] for q in tri[1])                     # dimensão à esquerda do triângulo
    assert not any(p[0] == "c" for p in ps)
    ps = AN.prims_solda(dict(c, contorno=True, pos=[88.0, 112.0]))              # todo o contorno; para a esquerda
    assert any(p[0] == "c" and p[1:3] == (88.0, 112.0) for p in ps)
    assert ps[2][3] < 88.0


def test_notas_gerais_padrao_e_lugar():
    t = AN.texto_padrao()
    ls = t.split("\n")
    assert len(ls) == len(AN.NOTAS_PADRAO) and ls[0].startswith("1. ")
    ps = AN.prims_gerais(t)
    assert ps[0][4] == "NOTAS GERAIS" and len(ps) == len(ls) + 1
    for fmt in ("A4", "A3", "A1", "A3R"):
        fo = FO.Folha(1, fmt, "conjunto")
        x, y = AN.lugar_gerais(fo, t)
        w, h = AN.tamanho_gerais(t)
        r = F.Ret(x, y + AN.H_TIT - h, w, h)
        assert F.moldura(fmt).contem(r) and not r.cruza(F.carimbo(fmt)), fmt


def test_na_folha_e_no_dxf(tmp_path):
    m = portico()
    est = E.novo()
    d = FO.gerar(m, est, pref={})
    fo = d.folhas[1]
    pos = AN.lugar_gerais(fo, AN.texto_padrao())
    est["notas"].append({"id": 1, "folha": fo.id, "pos": list(pos), "texto": AN.texto_padrao(), "gerais": True})
    est["chamadas"].append({"id": 3, "folha": fo.id, "tipo": "solda", "ponta": [150.0, 150.0],
                            "pos": [162.0, 162.0], "texto": "6"})
    d = FO.gerar(m, est, pref={})
    gs = {g.id: g for g in PR.grupos(d, 1)}
    assert gs["nota:1"].prims[0][4] == "NOTAS GERAIS"
    assert "6" in [p[4] for p in gs["chamada:3"].prims if p[0] == "t"]
    from nucleo.detalhe import dxf as DX
    arq = DX.exportar(d, str(tmp_path / "a.dxf"))
    txt = open(arq, encoding="utf-8", errors="ignore").read()
    assert "NOTAS GERAIS" in txt and "Dimensões em milímetros" in txt
