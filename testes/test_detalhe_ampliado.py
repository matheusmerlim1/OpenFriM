"""Vista de detalhe ampliada ligada à chamada (nucleo/detalhe/ampliado): recorte no círculo, escala automática,
lugar livre, círculo preso à vista-mãe, edições (posição, escala, título), estado gravado no .$2k e DXF — núcleo
(interface: test_detalhe_ampliado_ui)."""
import numpy as np
import pytest

from nucleo.detalhe import ampliado as AM, chamadas as CH, estado as E, folha as FO, formatos as F
from nucleo.detalhe import primitivas as PR, projecao as P
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")


def _com_detalhe(m, est=None, raio=8.0):
    """Chamada de detalhe no nó do topo do pilar do meio, na frontal (folha 2)."""
    est = est or E.novo()
    fo = FO.gerar(m, est, pref={}).folhas[1]
    v = next(v for v in fo.vistas if v.id == "frontal")
    px, py = AM.no_papel(v, 4000.0, 3000.0)
    c = {"id": 1, "folha": fo.id, "tipo": "detalhe", "ponta": [px, py], "pos": [px + 16, py + 12], "raio": raio,
         "numero": CH.proxima_letra(est)}
    CH.ligar(c, v)
    est["chamadas"].append(c)
    return est, v


def test_recorte_no_circulo():
    seg = np.array([[[-10.0, 0], [10.0, 0]], [[0.0, -1], [0.0, 1]], [[20.0, 20], [30.0, 30]]])
    out, ix = AM._recortar(seg, np.array([0.0, 0.0]), 5.0)
    assert list(ix) == [0, 1]
    assert out[0] == pytest.approx(np.array([[-5.0, 0], [5.0, 0]]))           # cortado na borda
    assert out[1] == pytest.approx(seg[1])                                      # inteiro dentro
    g = P.vistas(portico())["frontal"]
    r = AM.recorte(g, (4000.0, 3000.0), 400.0)
    assert 0 < len(r.barras) < len(g.barras) and r.caixa == (3600.0, 2600.0, 4400.0, 3400.0)
    assert np.all(np.hypot(*(r.contorno.reshape(-1, 2) - [4000.0, 3000.0]).T) <= 400.0 + 1e-6)
    assert len(r.dono) == len(r.contorno) and max(r.dono) < len(r.barras)


def test_escala_automatica():
    assert AM.escala_auto(400.0, 50) == 10                     # 800 mm → 80 mm no papel
    assert AM.escala_auto(2000.0, 75) == 25                    # 1:50 seria ~1:37 da mãe; mínimo 2× a da mãe
    assert AM.escala_auto(50.0, 10) == 1 and AM.escala_auto(50.0, 1) == 0.5      # 1:1; mãe 1:1 → 2:1


def test_vista_de_detalhe_na_folha():
    m = portico()
    est, mae = _com_detalhe(m)
    assert est["chamadas"][0]["numero"] == "A" and est["chamadas"][0]["vista"] == "frontal"
    assert est["chamadas"][0]["centro"] == pytest.approx([4000.0, 3000.0])
    d = FO.gerar(m, est, pref={})
    fo = d.folhas[1]
    dv = next(v for v in fo.vistas if v.id == "d:1")
    assert dv.titulo == "DETALHE A" and dv.nome == "frontal" and dv.escala < mae.escala and dv.circulo > 0
    hw, hh = dv.meia
    caixa = F.Ret(dv.centro[0] - hw, dv.centro[1] - hh, 2 * hw, 2 * hh)
    assert F.moldura(fo.formato).contem(caixa) and not caixa.cruza(F.carimbo(fo.formato))
    for v in fo.vistas:
        if v.id != "d:1":
            vh, vv = v.meia
            assert not caixa.cruza(F.Ret(v.centro[0] - vh, v.centro[1] - vv, 2 * vh, 2 * vv))
    gs = PR.grupos(d, 1)
    gv = next(g for g in gs if g.id == "vista:d:1")
    assert any(p[0] == "c" and p[3] == pytest.approx(dv.circulo / dv.escala) for p in gv.prims)
    assert any(p[0] == "t" and p[4].startswith("DETALHE A") for p in gv.prims)
    # o círculo da chamada segue a vista-mãe
    est["vistas"]["frontal"] = {"pos": [mae.centro[0] + 10.0, mae.centro[1]]}
    g = next(g for g in PR.grupos(FO.gerar(m, est, pref={}), 1) if g.id == "chamada:1")
    assert g.dados["ponta"][0] == pytest.approx(est["chamadas"][0]["ponta"][0] + 10.0)


def test_edicoes_estado_e_dxf(tmp_path):
    m = portico()
    est, _ = _com_detalhe(m)
    est["vistas"]["d:1"] = {"pos": [300.0, 100.0], "escala": 5, "titulo": "NÓ TÍPICO"}
    d = FO.gerar(m, est, pref={})
    dv = next(v for v in d.folhas[1].vistas if v.id == "d:1")
    assert dv.centro == (300.0, 100.0) and dv.escala == 5 and dv.titulo == "NÓ TÍPICO"
    est["vistas"]["d:1"]["apagada"] = True
    assert "d:1" not in [v.id for v in FO.gerar(m, est, pref={}).folhas[1].vistas]
    m.detalhamento = est                                      # gravado no .$2k e lido de volta
    linhas = E.linhas_s2k(m)
    m2 = portico()
    E.ler_s2k(m2, linhas)
    assert m2.detalhamento["chamadas"][0]["raio_mod"] == pytest.approx(est["chamadas"][0]["raio_mod"])
    est["vistas"]["d:1"].pop("apagada")
    ezdxf = pytest.importorskip("ezdxf")
    from nucleo.detalhe import dxf
    arq = dxf.exportar(FO.gerar(m, est, pref={}), tmp_path / "d.dxf")
    msp = ezdxf.readfile(arq).modelspace()
    assert any(t.dxf.text.startswith("NÓ TÍPICO") for t in msp.query("TEXT"))
    assert len(msp.query('CIRCLE[layer=="VISTAS"]')) >= 1


def test_letras():
    est = E.novo()
    assert CH.proxima_letra(est) == "A"
    est["chamadas"] = [{"tipo": "detalhe", "numero": x} for x in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    assert CH.proxima_letra(est) == "AA"
