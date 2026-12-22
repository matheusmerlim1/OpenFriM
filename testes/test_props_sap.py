"""Propriedades que o SAP2000 recalcula pelas dimensões e os modificadores exportados (22/dez, comparação
SAP2000 × OpenFriM num modelo real): os valores do SAP2000 abaixo são os do GetSectProps do SAP2000 26 naquela
comparação (razões OF/SAP com 4 casas → tolerância 1·10⁻⁴), em seções de dimensões comuns."""
import math

import numpy as np
import pytest

from nucleo.edicao import nos_barras as NB
from nucleo.edicao.exportar_sap import escrever_s2k, secao_para_sap
from nucleo.sap.props_sap import CHAVES, modificadores, props_sap


def _sec(nome, forma, **kw):
    return {"SectionName": nome, "Material": "A36", "Shape": forma, **kw}


TUBO = _sec("TR 250x150x6,4", "Box/Tube", t3=250.0, t2=150.0, tf=6.4, tw=6.4)
CANT = _sec("L 50,8x4,76", "Angle", t3=50.8, t2=50.8, tf=4.7625, tw=4.7625)
CHAPA = _sec("PL 25,4x4,76", "Rectangular", t3=25.4, t2=4.76)


def test_tubo_retangular_de_canto_vivo():
    p = props_sap(TUBO)
    assert p["Area"] == pytest.approx(4885.721692 / 0.9858, rel=1e-4)
    assert p["I33"] == pytest.approx(41651806.33 / 0.9749, rel=1e-4)
    assert p["I22"] == pytest.approx(18882225.14 / 0.9803, rel=1e-4)
    assert p["TorsConst"] == pytest.approx(40451820.25, rel=1e-6)
    assert (p["AS2"], p["AS3"]) == pytest.approx((3200, 1920))


def test_cantoneira_de_canto_vivo_e_torcao_de_roark():
    p = props_sap(CANT)
    assert p["Area"] == pytest.approx(457.2829937 / 0.9915, rel=1e-4)
    assert p["I33"] == pytest.approx(108311.3663 / 0.9552, rel=1e-4) == p["I22"]
    assert p["TorsConst"] == pytest.approx(3270.734551 / 0.9732, rel=1e-4)
    assert (p["AS2"], p["AS3"]) == pytest.approx((241.935, 241.935), rel=1e-6)


def test_chapa_circulo_e_tubo():
    p = props_sap(CHAPA)
    assert p["Area"] == pytest.approx(25.4 * 4.76) and p["AS2"] == pytest.approx(5 / 6 * 25.4 * 4.76)
    assert p["TorsConst"] == pytest.approx(805.3355347, rel=1e-6)
    pl = props_sap(_sec("PL 60x6", "Rectangular", t3=60.0, t2=6.0))
    assert (pl["Area"], pl["I33"], pl["I22"]) == pytest.approx((360, 108000, 1080))
    assert 1 / pl["TorsConst"] == pytest.approx(0.0002, abs=5e-5)              # JMod do SAP2000 = 0,0002
    c = props_sap(_sec("Ø40", "Circle", t3=40.0))
    assert c["AS2"] == pytest.approx(0.9 * math.pi * 400) and c["TorsConst"] == pytest.approx(2 * c["I33"])
    t = props_sap(_sec("TB", "Pipe", t3=156.0, tw=12.0))
    assert t["Area"] == pytest.approx(5428.672105) and t["AS2"] == pytest.approx(2726.873402)
    assert props_sap(_sec("G", "General", t3=10.0, t2=10.0)) is None
    assert props_sap(_sec("I", "I/Wide Flange", t3=200.0, t2=100.0, tf=8.0, tw=5.0, t2b=120.0)) is None


@pytest.mark.parametrize("s, guardadas", [
    (TUBO, dict(Area=4885.721692, I33=41651806.33, I22=18882225.14, TorsConst=40451820.25, AS2=3200, AS3=1920)),
    (CANT, dict(Area=457.2829937, I33=108311.3663, I22=108311.3663, TorsConst=3270.734551, AS2=241.935,
                AS3=241.935)),
    (CHAPA, dict(Area=120.0441574, I33=6366.328164, I22=224.254214, TorsConst=805.3355347, AS2=100.0367978,
                 AS3=100.0367978)),
    (_sec("TRINCO", "Rectangular", t3=60.0, t2=6.0), dict(Area=0.01, I33=1.0, I22=1e8, TorsConst=1.0, AS2=1e6,
                                                         AS3=1e6)),
    (_sec("LINGA", "Circle", t3=40.0, t2=40.0), dict(Area=1256.637061, I33=125663.7061, I22=125663.7061,
                                                     TorsConst=251327.4123, AS2=942.4777961, AS3=942.4777961))])
def test_linha_do_s2k_x_modificadores_da_as_propriedades_do_programa(s, guardadas):
    s = dict(s, **guardadas)
    lin = secao_para_sap(s["SectionName"], s)
    for mk, k in CHAVES:
        assert lin[k] * lin.get(mk, 1.0) == pytest.approx(guardadas[k], rel=1e-9)
    assert lin.get("MMod", 1.0) == pytest.approx(lin.get("AMod", 1.0)) == pytest.approx(lin.get("WMod", 1.0))
    sem = {k: v for k, v in lin.items() if not k.endswith("Mod")}
    assert modificadores(sem, props_sap(lin)) == {}                     # a linha tem as do SAP2000


def test_modificadores_existentes_multiplicam():
    s = dict(TUBO, Area=props_sap(TUBO)["Area"] * 0.5, AMod=2.0, I3Mod=0.5)
    s.update({k: props_sap(TUBO)[k] for k in ("I33", "I22", "TorsConst", "AS2", "AS3")})
    m = modificadores(s, props_sap(TUBO))
    assert "AMod" not in m and m["I3Mod"] == pytest.approx(0.5) and m["MMod"] == pytest.approx(0.5)


def test_releitura_do_s2k_limpo_volta_as_propriedades_do_programa(tmp_path):
    """Arquivo só para o SAP2000 (sem a tabela própria de seções): linha (= SAP2000) × modificadores = o programa,
    também na análise (montar_mastan)."""
    from nucleo.conversor_sap import ler_sap, montar_mastan
    m = NB.novo_modelo()
    m.secoes.clear()
    s = dict(TUBO, Area=4885.721692, I33=41651806.33, I22=18882225.14, TorsConst=40451820.25, AS2=3200.0,
             AS3=1920.0)
    m.secoes[s["SectionName"]] = s
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 2000, 0, 0)
    NB.adicionar_barra(m, a, b, s["SectionName"])
    m.restricoes[a] = (True,) * 6
    arq = tmp_path / "l.$2k"
    escrever_s2k(m, arq, limpo=True)
    assert "AMod=" in arq.read_text(encoding="utf-8")
    m2 = ler_sap(arq)
    mod, _ = montar_mastan(m2, "DEAD")
    sec = next(x for x in mod.secoes if x.nome.startswith(s["SectionName"]))
    assert (sec.A, sec.Izz, sec.Iyy, sec.J) == pytest.approx((4885.721692, 41651806.33, 18882225.14, 40451820.25))
    assert np.isclose(sec.Ayy, 3200.0) and np.isclose(sec.Azz, 1920.0)
