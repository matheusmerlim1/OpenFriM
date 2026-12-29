"""Hachura das seções cortadas na vista em corte (nucleo/detalhe/hachura): seção no plano de cada barra que o cruza,
linhas a 45° só dentro da seção (vazio do tubo sem hachura), primitivas na vista e no DXF — núcleo (interface:
test_detalhe_corte_hachura_ui)."""
import numpy as np
import pytest

from nucleo.detalhe import corte as CT, estado as E, folha as FO, hachura as H, primitivas as PR, projecao as P
from testes.detalhe_modelos import portico

pytestmark = pytest.mark.usefixtures("folhas_separadas")


def _quad(x0, y0, x1, y1):
    return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float)


def test_linhas_dentro_do_quadrado_a_45_graus():
    s = H.linhas([_quad(0, 0, 10, 10)], passo=1.0)
    assert len(s) > 10
    d = s[:, 1] - s[:, 0]
    assert np.allclose(np.abs(d[:, 0]), np.abs(d[:, 1]))                    # 45°
    assert s.min() >= -1e-9 and s.max() <= 10 + 1e-9                       # só dentro
    comp = np.hypot(d[:, 0], d[:, 1]).sum()
    assert comp == pytest.approx(100.0, rel=0.1)                           # área / passo


def test_furo_fica_sem_hachura():
    s = H.linhas([_quad(0, 0, 10, 10), _quad(3, 3, 7, 7)], passo=0.5)
    meio = (s[:, 0] + s[:, 1]) / 2
    dentro = (meio > 3.1) & (meio < 6.9)
    assert not np.any(dentro.all(axis=1))                                  # nenhum trecho no vazio
    comp = np.hypot(*(s[:, 1] - s[:, 0]).T).sum()
    assert comp == pytest.approx((100 - 16) / 0.5, rel=0.1)


def test_vazio():
    assert H.linhas([]).shape == (0, 2, 2)
    assert H.linhas([_quad(1, 0, 1.1, 0.1)], passo=5.0).shape == (0, 2, 2)


def test_secoes_no_plano_das_barras_cortadas():
    m = portico()
    g = P.geo3d(m)
    assert len(g.furos) == len(g.barras)
    p0, o = np.array([0.0, 1000.0, 0.0]), np.array([0.0, 1.0, 0.0])
    secs = H.secoes(g, p0, o, "frontal")
    cortam = int(np.sum(((g.xi - p0) @ o < 0) != ((g.xj - p0) @ o < 0)))
    assert cortam and len(secs) == cortam
    for aneis in secs:
        assert aneis[0].shape[1] == 2 and len(aneis[0]) >= 3


def test_vista_em_corte_tem_hachura_e_vai_ao_dxf(tmp_path):
    m = portico()
    est = E.novo()
    est["chamadas"].append({"id": 7, "folha": "f2", "tipo": "corte", "vista": "superior", "a": [-500.0, 1000.0],
                            "b": [7500.0, 1000.0], "numero": "A"})
    d = FO.gerar(m, est, pref={})
    sv = next(v for v in d.folhas[1].vistas if v.id == "s:7")
    assert sv.geo.secoes
    g = next(g for g in PR.grupos(d, 1) if g.id == "vista:s:7")
    n_ls = sum(len(p[1]) for p in g.prims if p[0] == "ls")
    sv.geo.secoes = []
    g0 = next(g for g in PR.grupos(d, 1) if g.id == "vista:s:7")
    assert n_ls > sum(len(p[1]) for p in g0.prims if p[0] == "ls")         # a hachura entrou
    mae = next(v for v in d.folhas[1].vistas if v.id == "superior")
    assert not mae.geo.secoes                                              # só na vista em corte
    from nucleo.detalhe import dxf as DX
    DX.exportar(FO.gerar(m, est, pref={}), str(tmp_path / "c.dxf"))
    sem = tmp_path / "s.dxf"
    est["chamadas"].clear()
    DX.exportar(FO.gerar(m, est, pref={}), str(sem))
    assert (tmp_path / "c.dxf").stat().st_size > sem.stat().st_size


def test_recortar_leva_os_furos():
    m = portico()
    g = P.geo3d(m)
    r = CT.recortar(g, np.array([0.0, 1000.0, 0.0]), np.array([0.0, 1.0, 0.0]))
    assert len(r.furos) == len(r.barras)
    k = P.parte(m, g, g.barras[:3])
    assert len(k.furos) == 3
