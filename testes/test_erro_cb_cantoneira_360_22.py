"""Erros-18 (26/dez): Cb da cantoneira simples na AISC 360-22 como o SAP2000 26 (pendência da erros-12: o Cb diferia em
13 das 39 barras da treliça de L, até 41 %). O programa tirava o Cb (F1-1) do momento no eixo principal maior
(Mw = M2·nw2 + M3·nw3); o SAP2000 26 o tira do M3, o momento no eixo GEOMÉTRICO — o mesmo eixo do S33 que ele usa
na F10-2/F10-3 da 360-22 —, com M3 interpolado a 1/4, 1/2 e 3/4 entre as estações e Mmax das pontas e dos quartos.
Medido no SAP2000 26 (instância própria oculta, malha 500 mm): erro_cb_cantoneira_360_22_sap.json traz o Cb de cada
barra e as estações de M2/M3 das que têm Cb < 1,5; com as estações DELE a regra dá o Cb dele em 2·10⁻⁶. O que sobra
(≤ 1,5 %, barra 26) vem dos momentos pequenos da análise (0,5 % entre o programa e o SAP2000), não da regra."""
import json
import math
from pathlib import Path

import pytest

from nucleo.normas.aisc360_16 import cb
from testes import bateria_sap_erros11 as B

SAP = json.loads(Path(__file__).with_name("erro_cb_cantoneira_360_22_sap.json").read_text(encoding="utf-8"))["barras"]


def test_cb_do_sap_sai_do_m3_e_nao_do_eixo_principal():
    n = 0
    for b, s in SAP.items():
        if "estacoes" not in s:
            continue
        est = s["estacoes"]
        L = est[-1][0]
        m3 = cb([(x, m) for x, _, m in est], L)
        mw = cb([(x, (m2 + m) / math.sqrt(2)) for x, m2, m in est], L)       # abas iguais: nw = (1/√2, 1/√2)
        assert min(m3, 1.5) == pytest.approx(s["Cb"], abs=5e-6), b
        n += abs(min(mw, 1.5) - s["Cb"]) > 1e-3
    assert n >= 10                                   # pelo eixo principal: o Cb errado na maioria


@pytest.fixture(scope="module")
def res(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    t = tmp_path_factory.mktemp("cbl")
    pj = Projeto.abrir(escrever_s2k(B.CASOS["trelica_l"](), t / "m.$2k"), t / "p")
    r = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-22", metodo="ASD", combos=["C1"])
    return {pj.sap.nome_barra(f): x for f, x in r.items() if x.get("razao") is not None}


def test_cb_e_razao_da_trelica_iguais_ao_sap(res):
    for b, s in SAP.items():
        d = res[b]["detalhes"]
        assert d["Cb"] == pytest.approx(s["Cb"], rel=0.016), b                 # antes até 41 % (barra 13)
        assert res[b]["razao"] == pytest.approx(s["razao"], rel=4e-3), b       # antes 1,0 % (barra 13)
    assert res["13"]["detalhes"]["Cb"] == pytest.approx(SAP["13"]["Cb"], rel=1e-4)
