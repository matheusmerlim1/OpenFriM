"""Erros-24: envoltória (Envelope) marcada para o aço nas outras normas × SAP2000 26 — AISC ASD 1989, API RP 2A-WSD e
AISC 360-22 (a 360-16 está em test_erro_envoltoria_sap). O SAP2000 dimensiona todas pelos passos Max/Min (esforços
não concomitantes, Cb do diagrama do passo), como o programa (nucleo/normas/envoltoria_aco): iguais, sem correção.
Pórtico testes/bateria_sap_erros23.envoltoria(); valores em erros24_sap.json "envoltoria_normas". Nos pilares a ASD
89/API param como o SAP2000 ("fa > Fe (ASD H1); Design can not proceed") — o programa dá razão 9,99 com o erro."""
import json
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros24_sap.json").read_text(encoding="utf-8"))["envoltoria_normas"]


@pytest.fixture(scope="module")
def proj(tmp_path_factory):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros23 import envoltoria
    p = tmp_path_factory.mktemp("envn")
    return Projeto.abrir(escrever_s2k(envoltoria(), p / "m.$2k", limpo=True), p / "p")


@pytest.mark.parametrize("norma", ["AISC ASD 1989", "API RP 2A-WSD", "AISC 360-22"])
def test_envoltoria_igual_ao_sap(proj, norma):
    from nucleo.normas import NORMAS
    met = NORMAS[norma]["metodos"][0]
    rz = proj.verificar_aisc("1a", motor="interno", norma=norma, metodo=met)
    nb = proj.sap.nome_barra
    for f, r in rz.items():
        s = SAP[norma][nb(f)]
        assert r["combo"].startswith("ENV "), (norma, f)
        assert r["detalhes"]["Cb"] == pytest.approx(s["Cb"], rel=1e-5), (norma, f)
        if s["ratio"] is None:                              # SAP2000: fa > Fe, não prossegue
            assert "fa > Fe" in s["erro"] and "fa > Fe" in r.get("erro", "") and r["razao"] == 9.99
        else:
            assert float(r["razao"]) == pytest.approx(s["ratio"], rel=1e-5), (norma, f)
        if "fa" in r["detalhes"]:                           # tensões do PMM (ASD 89 / API)
            assert abs(r["detalhes"]["fa"]) == pytest.approx(s["a"], rel=1e-4)
            assert abs(r["detalhes"]["fbx"]) == pytest.approx(s["b"], rel=1e-4)
