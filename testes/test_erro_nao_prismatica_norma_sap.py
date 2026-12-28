"""Erros-38: verificação AISC 360-16 da barra NÃO PRISMÁTICA (nucleo/normas/nao_prismatica). Antes a barra cônica
ficava "sem verificação de norma" (aviso da conferência). Agora cada estação usa a seção do ponto (propriedades
lineares, R33/R22 lineares, Cb da barra inteira), como o Steel Frame Design do SAP2000 26 — bateria_sap_erros38
"np_pilar" (pilar cônico W200X35.9 → W200X26.6, flexo-compressão biaxial, razão 1,55091 na base) e "np_viga"
(viga biapoiada de 6 m, 5 N/mm e 20 kN de compressão, razão 0,636128 a 3 500 mm; com √(I22/A) o Pc saía 6 % acima)."""
import json
import math
import tempfile
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros38_sap.json").read_text(encoding="utf-8"))
PMM = "STEEL DESIGN 2 - PMM DETAILS - AISC 360-16"
CORTE = "STEEL DESIGN 3 - SHEAR DETAILS - AISC 360-16"


def _projeto(t, nome):
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros38 import np_s2k
    return Projeto.abrir(str(np_s2k(t, nome, SAP[nome])), Path(t) / "of")


@pytest.mark.parametrize("nome", ["np_pilar", "np_viga"])
def test_razao_igual_ao_sap(nome):
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t, nome)
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
        assert not any("SEM verificação" in a for a in pj.sap.avisos), pj.sap.avisos
    r, s, v = res[1], SAP[nome]["aco"][PMM][0], SAP[nome]["aco"][CORTE][0]
    d = r["detalhes"]
    assert abs(r["razao"] - s["TotalRatio"]) < 2e-6 and r["estacao"] == s["Location"]
    for a, b in ((-d["Pc"], s["PcComp"]), (d["Mcx"], s["McMajor"]), (d["Mcy"], s["McMinor"]), (d["Cb"], s["Cb"])):
        assert abs(a / b - 1) < 1e-6, (a, b)
    c = d["cortante"]
    assert abs(c["Vc2"] / v["VnMajOmega"] - 1) < 1e-5 and abs(c["razao2"] - v["VMajorRatio"]) < 1e-5
    if v["VMinorRatio"]:                    # sem V3 o SAP2000 mostra a seção da estação 0 (aqui: a do V2 máximo)
        assert abs(c["Vc3"] / v["VnMinOmega"] - 1) < 1e-5 and abs(c["razao3"] - v["VMinorRatio"]) < 1e-5


def test_detalhes_e_combinacoes():
    from nucleo import detalhes_barra as DB
    with tempfile.TemporaryDirectory() as t:
        pj = _projeto(t, "np_viga")
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])
        out = DB.detalhes(pj, 1, res)
        from nucleo.memoria_calculo.detalhes import detalhe_barra
        from nucleo.memoria_calculo.documento import _Doc
        doc = _Doc("t", "1")
        detalhe_barra(doc, pj, 1, res[1])                  # memória: a seção da estação 3 500 mm, sem erro
    assert any("ATENDE" in p.text for p in doc.d.paragraphs)
    assert out["norma"]["parcelas"] and len(out["norma"]["combos"]) == 1
    assert abs(out["norma"]["combos"][0]["razao"] - res[1]["razao"]) < 1e-12


def test_secao_no_ponto_linear():
    from nucleo.normas.nao_prismatica import secao_norma, secao_no_ponto
    sec = {"A": {"Shape": "I/Wide Flange", "Area": 100.0, "I33": 1000.0, "I22": 40.0, "Z22": 10.0, "R22": 0.5},
           "B": {"Shape": "I/Wide Flange", "Area": 50.0, "I33": 4000.0, "I22": 10.0, "Z22": 4.0}}
    s = {"SectionName": "NP", "np": [{"ini": "A", "fim": "B", "tipo": "Variable", "comp": 1.0, "ei33": "Parabolic",
                                      "ei22": "Linear"}]}
    d = secao_no_ponto(sec, s, 1000.0, 250.0)
    assert d["SectionName"] == "NP" and abs(d["Area"] - 87.5) < 1e-9 and abs(d["Z22"] - 8.5) < 1e-9
    assert abs(d["I33"] - (0.75 * 1000 ** 0.5 + 0.25 * 4000 ** 0.5) ** 2) < 1e-9 and abs(d["I22"] - 32.5) < 1e-9
    assert abs(d["R22"] - (0.75 * 0.5 + 0.25 * math.sqrt(10.0 / 50.0))) < 1e-12      # sem R22: √(I/A) da ponta
    assert secao_norma.__doc__


def test_secao_prismatica_sem_raio_fixo():
    from nucleo.normas.aisc360_16 import Secao
    s = Secao("x", "I/Wide Flange", 200.0, A=100.0, Ix=4e4, Iy=900.0)
    assert s.rx == 20.0 and s.ry == 3.0 and s.r33 == 0.0 and s.r22 == 0.0
