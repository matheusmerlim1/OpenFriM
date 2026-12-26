"""Erros-14 (25/dez): tubo retangular com paredes esbeltas pela AISC ASD 1989 e API RP 2A-WSD como o SAP2000 26 — o
K4 (300 × 150, mesas de 3 mm e almas de 6 mm, todas esbeltas) ficava 1,0 % ABAIXO do SAP2000 na ASD 89 (contra a
segurança) e 3,1 % acima na API. O SAP2000 usa a seção efetiva (A-B5-7, f = 0,60·Fy, trecho tirado do meio das duas
paredes) também na tensão de flexão e no F'e: mesas efetivas no eixo 33 (S33 só com compressão; F'e33 com
I33ef/Aef) nas duas normas; na ASD 89 o F'e22 usa o I22 cheio com a área das mesas efetivas; na API as almas
efetivas dão o S22 e o F'e22 (antes: uma alma com f = Fy). nucleo.normas.asd89_formas.efetiva_box.
Valores do detalhe PMM do SAP2000 em erro_asd89_formas_sap.json (box_mistos, bateria erros-11)."""
import json
import tempfile
from pathlib import Path

import pytest

from testes import bateria_sap_erros11 as B

SAP = json.loads(Path(__file__).with_name("erro_asd89_formas_sap.json").read_text(encoding="utf-8"))["box_mistos"]


@pytest.mark.parametrize("codigo", ["AISC-ASD89", "API RP2A-WSD2014"])
def test_tubos_mistos_iguais_ao_sap2000(codigo):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(B.CASOS["box_mistos"](), Path(t) / "m.$2k"), Path(t) / "t")
        res = pj.verificar_aisc("1a", motor="interno", norma=B.NORMAS[codigo][0], combos=["C1"])
        of = {pj.sap.nome_barra(f): r for f, r in res.items()}
    for fr, s in SAP[codigo].items():
        r = of[fr]
        assert r["razao"] == pytest.approx(s["TotalRatio"], rel=1e-4), (fr, r["razao"], s["TotalRatio"])
        d = r["detalhes"]
        if fr == "5":                                    # K4: antes ASD −1,0 %, API +3,1 %
            assert d["fbx"] == pytest.approx(s["ffbMajor"], rel=2e-4)
            assert d["fby"] == pytest.approx(s["ffbMinor"], rel=2e-4)
            assert d["Fex"] == pytest.approx(s["FeMajor"], rel=2e-4)
            assert d["Fey"] == pytest.approx(s["FeMinor"], rel=2e-4)


def test_secao_efetiva_do_k4():
    from nucleo.edicao.secoes import secao_parametrica
    from nucleo.normas.aisc360_16 import Secao
    from nucleo.normas.asd89_formas import efetiva_box
    s = secao_parametrica("K4", "Box", "A36", 300, 150, 3, 6)
    s["SectionName"] = "K4"
    sec = Secao.do_sap(s)
    Am, I33m, I22m, S33m, _ = efetiva_box(sec, 248.211, False)
    Aa, _, I22a, _, S22a = efetiva_box(sec, 248.211, True)
    assert S33m / sec.Sx == pytest.approx(29.8277 / 31.017, rel=2e-4)    # fb do SAP2000 com M igual
    assert Aa / sec.A == pytest.approx(0.8929, abs=1e-4)                   # Qa da API
    assert S22a / sec.Sy == pytest.approx(22.5144 / 25.674, rel=2e-4)
    s = secao_parametrica("R", "Box", "A36", 140, 80, 5.4, 5.4)
    s["SectionName"] = "R"
    sec = Secao.do_sap(s)
    assert efetiva_box(sec, 248.211, False)[0] == sec.A                   # parede não esbelta: seção cheia
