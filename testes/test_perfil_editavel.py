"""Perfil editado à mão: dimensões → contorno → propriedades recalculadas."""
import math

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo import perfil_3d
from nucleo import perfil_editavel as E


def test_i_sem_raio_igual_a_secao_parametrica():
    s = E.secao("X", "A36", "I", dict(d=200, bf=100, tf=10, tw=6, r=0))
    ref = M.secao_parametrica("x", "I", "A36", 200, 100, 10, 6)
    assert s["Shape"] == "I/Wide Flange" and s["Editado"]["forma"] == "I"
    for k in ("Area", "I33", "I22", "Z33", "Z22", "S33Top"):
        assert s[k] == pytest.approx(ref[k], rel=1e-9), k


def test_raio_soma_a_area_das_concordancias():
    s0 = E.secao("X", "A36", "I", dict(d=200, bf=100, tf=10, tw=6, r=0))
    s1 = E.secao("X", "A36", "I", dict(d=200, bf=100, tf=10, tw=6, r=12))
    assert s1["Area"] - s0["Area"] == pytest.approx(4 * (1 - math.pi / 4) * 144, rel=2e-3)
    assert s1["I33"] > s0["I33"] and s1["Z33"] > s0["Z33"]


def test_mudar_dimensao_recalcula_tudo():
    a = E.secao("X", "A36", "I", dict(d=200, bf=100, tf=10, tw=6, r=0))
    b = E.secao("X", "A36", "I", dict(d=300, bf=100, tf=10, tw=6, r=0))
    assert b["I33"] > 2 * a["I33"] and b["Area"] == pytest.approx(a["Area"] + 100 * 6)
    assert b["I22"] == pytest.approx(a["I22"] + 100 * 6 ** 3 / 12)


@pytest.mark.parametrize("forma,v,shape", [
    ("C", dict(d=200, bf=75, tf=10, tw=6, r=8), "Channel"),
    ("T", dict(d=150, bf=100, tf=10, tw=8, r=6), "Tee"),
    ("L", dict(d=100, bf=100, tf=10, tw=10, r=8), "Angle"),
    ("Box", dict(d=150, bf=100, tf=8, tw=6, r=12), "Box/Tube"),
    ("Pipe", dict(d=168.3, tw=7.11), "Pipe"),
    ("O", dict(d=50), "Circle"),
    ("R", dict(d=100, bf=10), "Rectangular")])
def test_todas_as_formas(forma, v, shape):
    s = E.secao("X", "A36", forma, v)
    assert s["Shape"] == shape and s["Area"] > 0 and s["I33"] > 0 and s["I22"] > 0 and s["TorsConst"] > 0
    rs = perfil_3d.aneis(s)                                    # a vista 3D desenha o contorno editado
    assert np.vstack(rs)[:, 1].max() == pytest.approx(v["d"] / 2, rel=1e-3)


def test_redondos_exatos():
    s = E.secao("X", "A36", "Pipe", dict(d=168.3, tw=7.11))
    di = 168.3 - 2 * 7.11
    assert s["Area"] == pytest.approx(math.pi / 4 * (168.3 ** 2 - di ** 2))
    assert s["I33"] == pytest.approx(math.pi / 64 * (168.3 ** 4 - di ** 4))
    s = E.secao("X", "A36", "O", dict(d=50))
    assert s["Area"] == pytest.approx(math.pi * 625) and s["Z33"] == pytest.approx(50 ** 3 / 6)


def test_canal_e_cantoneira_na_convencao_do_programa():
    s = E.secao("X", "A36", "C", dict(d=200, bf=75, tf=10, tw=6, r=0))
    ref = M.secao_parametrica("x", "C", "A36", 200, 75, 10, 6)
    assert s["Area"] == pytest.approx(ref["Area"]) and s["I22"] == pytest.approx(ref["I22"])
    assert s["S22Left"] == pytest.approx(ref["S22Left"])
    l = E.secao("X", "A36", "L", dict(d=150, bf=100, tf=10, tw=10, r=0))
    assert l["CGOffset2"] < 0 and l["CGOffset3"] > 0 and l["I23"] > 0


@pytest.mark.parametrize("forma,v", [("I", dict(d=100, bf=100, tf=50, tw=6, r=0)),
                                      ("I", dict(d=200, bf=100, tf=10, tw=120, r=0)),
                                      ("I", dict(d=200, bf=100, tf=10, tw=6, r=60)),
                                      ("Pipe", dict(d=100, tw=50)), ("Box", dict(d=100, bf=100, tf=0, tw=5, r=0)),
                                      ("R", dict(d=0, bf=10))])
def test_dimensoes_invalidas(forma, v):
    with pytest.raises(ValueError):
        E.secao("X", "A36", forma, v)


def test_dimensoes_de_perfil_do_catalogo_estima_o_raio():
    c = M.catalogo()["W250X32.7"]
    f, v = E.dimensoes_de(M.secao_catalogo("W250X32.7", "A36"), c)
    assert f == "I" and v["d"] == c["d"] and v["r"] > 0
    assert E.entrada(f, v)["A"] == pytest.approx(c["A"], rel=2e-3)          # com o raio, a área do catálogo


def test_dimensoes_de_secao_editada_voltam_iguais():
    s = E.secao("X", "A36", "Box", dict(d=150, bf=100, tf=8, tw=6, r=12))
    assert E.dimensoes_de(s) == ("Box", dict(d=150, bf=100, tf=8, tw=6, r=12))


def test_exportacao_sap_tira_a_geometria_editada():
    s = E.secao("X", "A36", "I", dict(d=200, bf=100, tf=10, tw=6, r=12))
    out = M.secao_para_sap("X", s)
    assert "Editado" not in out and "Editado" in s
    assert out.get("AMod", 1.0) == pytest.approx(s["Area"] / M.secao_parametrica("x", "I", "A36", 200, 100, 10, 6)["Area"])


def test_resumo_massa_e_raios():
    r = E.resumo(E.secao("X", "A36", "R", dict(d=100, bf=10)))
    assert r["massa"] == pytest.approx(1000 * 7.69729e-5 * 1e3 / 9.80665)      # = 7,849 kg/m (γ do SAP)
    assert r["r33"] == pytest.approx(100 / math.sqrt(12))
