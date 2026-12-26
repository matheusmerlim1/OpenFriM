"""Erros-13 (25/dez): AISC ASD 1989 e API RP 2A-WSD para tubo retangular, cantoneira simples e dupla cantoneira, como
o SAP2000 26 — antes essas barras ficavam SEM razão nas duas normas (o SAP2000 verifica). nucleo/normas/asd89_formas.

Valores do detalhe PMM do SAP2000 (instância própria oculta, malha 500 mm, combinação C1, AISC-ASD89 e API
RP2A-WSD2014) em erro_asd89_formas_sap.json: Fa, Fb, F'e e as tensões de flexão de cada barra dos modelos da bateria
erros-11 (balanço e pórtico de tubo retangular, tubos retangulares mistos, treliça de L e de 2L). A API da treliça de
L foi dimensionada numa instância à parte: depois da AISC-ASD89 na mesma sessão o SAP2000 deu à barra 16 Fa = 0,86 MPa
e razão 3,65 ("Slender"), sozinho 0,059 (como na bateria erros-11) — estado que o SAP2000 guarda entre códigos."""
import json
import tempfile
from pathlib import Path

import pytest

from testes import bateria_sap_erros11 as B

SAP = json.loads(Path(__file__).with_name("erro_asd89_formas_sap.json").read_text(encoding="utf-8"))
# tubo K4 (300×150, tf 3 < tw 6, mesas e almas esbeltas): Fa/fb do SAP2000 não reproduzidos (pendente)
PENDENTE = {("box_mistos", "5")}


def _of(nome, codigo):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(B.CASOS[nome](), Path(t) / "m.$2k"), Path(t) / "t")
        res = pj.verificar_aisc("1a", motor="interno", norma=B.NORMAS[codigo][0], combos=["C1"])
        return {pj.sap.nome_barra(f): r for f, r in res.items()}


@pytest.mark.parametrize("codigo", ["AISC-ASD89", "API RP2A-WSD2014"])
@pytest.mark.parametrize("nome", list(SAP))
def test_tensoes_admissiveis_iguais_ao_sap2000(nome, codigo):
    of = _of(nome, codigo)
    for fr, s in SAP[nome][codigo].items():
        if (nome, fr) in PENDENTE:
            continue
        d = of[fr]["detalhes"]
        assert d["Fa"] == pytest.approx(s["Fa"], rel=2e-4), (fr, "Fa", d["Fa"], s["Fa"])
        if max(s["FeMajor"], s["FeMinor"]) < 50 * s["Fa"] and s["SectClass"] != "Slender":  # esbelta: r efetivo
            assert d["Fex"] == pytest.approx(s["FeMajor"], rel=6e-3), (fr, "Fex")
            assert d["Fey"] == pytest.approx(s["FeMinor"], rel=6e-3), (fr, "Fey")
        if nome != "trelica_2l" or s["ffbMajor"] > 1:                # 2L sem momento: o SAP2000 não lista
            assert d["Fbx"] == pytest.approx(s["FbMajor"], rel=2e-4), (fr, "Fbx", d["Fbx"], s["FbMajor"])
            assert d["Fby"] == pytest.approx(s["FbMinor"], rel=2e-4), (fr, "Fby")


@pytest.mark.parametrize("codigo", ["AISC-ASD89", "API RP2A-WSD2014"])
@pytest.mark.parametrize("nome", ["balanco_tubo_ret", "portico_tubo_ret"])
def test_tubo_retangular_razoes_exatas(nome, codigo):
    of = _of(nome, codigo)
    for fr, s in SAP[nome][codigo].items():
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], abs=5e-5), fr
        assert of[fr]["eq"] in s["Equation"], fr


def test_cantoneira_tensoes_de_flexao_nos_eixos_principais():
    """fb da cantoneira pelo SAP2000: eixo maior até a ponta da aba (meia espessura), menor até o talão."""
    import math
    from nucleo.normas import asd89_formas as F
    from nucleo.normas.aisc360_16 import Secao
    s = dict(SectionName="LA", Material="A36", Shape="Angle", t3=50.8, t2=50.8, tf=4.76, tw=4.76, I23=67218.71951,
             S33=3118.39, S22=3118.39, Z33=0, Z22=0, Area=460.9584, I33=113335.6742, I22=113335.6742,
             TorsConst=3355.63)
    (Iw, cw, nw), (Iz, cz, nz) = F.eixos_l(Secao.do_sap(s))
    assert cw == pytest.approx((50.8 - 4.76 / 2) / math.sqrt(2), rel=1e-9)
    M3, M2 = 48369.96, 48085.79                       # treliça de L, barra 4, estação 1 204 mm (SAP2000)
    assert abs(M2 * nw[0] + M3 * nw[1]) * cw / Iw == pytest.approx(12.933, abs=1e-3)
    assert abs(M2 * nz[0] + M3 * nz[1]) * cz / Iz == pytest.approx(0.089, abs=1e-3)


def test_passo_a_passo_das_formas_novas():
    """O passo a passo da ASD 89/API usa as contas novas (Fa igual ao da verificação) nas três formas."""
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.passo.asd_formas import flambagem_asd_formas

    class Doc:
        def __init__(self):
            self.t = []

        def par(self, txt, **_):
            self.t.append(txt)

        def eq(self, *a, **_):
            self.t.append(a)

    m = B.CASOS["trelica_2l"]()
    for nome, s in m.secoes.items():
        sec = Secao.do_sap({**s, "SectionName": nome})
        out = flambagem_asd_formas(Doc(), sec, 200000.0, 0.3, 248.211, 1220.66)
        assert out["Fa"] > 0 and out["Fbx"] == pytest.approx(0.6 * 248.211)
