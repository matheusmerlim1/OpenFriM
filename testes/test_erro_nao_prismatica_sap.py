"""Erros-37: seção NÃO PRISMÁTICA do SAP2000 (Shape = Nonprismatic, tabela FRAME SECTION PROPERTIES 05) num .$2k de
terceiros: a leitura só avisava "sem verificação de norma" e a análise caía (KeyError 'Area' em nucleo/sap/mastan).
Agora (nucleo/sap/nao_prismatica) cada trecho da malha da barra (÷ 4) tem as propriedades equivalentes (média
harmônica; I^(1/n) linear pelo EI33Var/EI22Var) — pilar cônico W200X35.9 → W200X26.6 de bateria_sap_erros37
"conica" = SAP2000 26 a 2e-4 (U2 do topo 66,532 × 66,524 mm); o .$2k gravado pelo programa (01 só com o nome, 05 e
SectionType=Nonprismatic) abre no SAP2000 com os mesmos resultados (rodado à parte, abertura limpa)."""
import json
import tempfile
from pathlib import Path

import numpy as np

from testes.bateria_sap_util import diferencas
from testes.test_erro_momento_barra_sap import _of

SAP = json.loads(Path(__file__).with_name("erros37_sap.json").read_text(encoding="utf-8"))


def test_pilar_conico_igual_ao_sap():
    from testes.bateria_sap_erros37 import conica_s2k
    with tempfile.TemporaryDirectory() as t:
        d = diferencas(_of(conica_s2k(t, SAP["conica"]), t), SAP["conica"])
    assert d and max(v for v, _ in d.values()) < 5e-4, d


def test_grava_e_rele_igual():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros37 import conica_s2k
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(conica_s2k(t, SAP["conica"]))
        s = m.secoes["NP"]
        assert s["Shape"] == "Nonprismatic" and s["np"][0]["ei33"] == "Parabolic"
        A = 0.5 * (m.secoes["P"]["Area"] * m.secoes["P"]["AMod"] + m.secoes["V"]["Area"] * m.secoes["V"]["AMod"])
        assert abs(s["Area"] - A) < 1e-6 and s.get("AMod", 1.0) == 1.0          # peso próprio: área média
        arq = escrever_s2k(m, Path(t) / "np.$2k", limpo=True)
        txt = arq.read_text(encoding="utf-8")
        assert "SectionName=NP   Shape=Nonprismatic\n" in txt and "SectionType=Nonprismatic" in txt
        d = diferencas(_of(arq, Path(t) / "b"), SAP["conica"])
    assert max(v for v, _ in d.values()) < 5e-4, d


def test_propriedades_do_trecho():
    from nucleo.sap.nao_prismatica import props_trecho
    sec = {"A": {"Area": 100.0, "I33": 1000.0, "I22": 10.0, "AS2": 50.0, "AS3": 50.0, "TorsConst": 5.0},
           "B": {"Area": 50.0, "I33": 4000.0, "I22": 10.0, "AS2": 50.0, "AS3": 50.0, "TorsConst": 5.0}}
    s = {"np": [{"ini": "A", "fim": "B", "tipo": "Variable", "comp": 1.0, "ei33": "Parabolic", "ei22": "Linear"}]}
    p = props_trecho(sec, s, 1000.0, 499.999, 500.001)          # no meio: A linear, √I33 linear
    assert abs(p["Area"] - 75.0) < 1e-3 and abs(p["I33"] - 1.5 ** 2 * 1000.0) < 1e-2 and "np" not in p
    q = props_trecho(sec, s, 1000.0, 0.0, 1000.0)               # inteira: média harmônica da área
    assert abs(q["Area"] - 1000.0 / (np.log(2.0) * 1000.0 / 50.0)) < 1e-2


def test_sem_tabela_05_le_como_prismatica_com_aviso():
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros37 import conica_s2k
    sap = {"tabelas": {k: v for k, v in SAP["conica"]["tabelas"].items() if "05" not in k}}
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(conica_s2k(t, sap))
    assert any("não prismática NP" in a and "sem propriedades" in a for a in m.avisos), m.avisos
    sap["tabelas"]["FRAME SECTION PROPERTIES 05 - NONPRISMATIC"] = [
        {"SectionName": "NP", "SegmentNum": 1, "StartSect": "P", "EndSect": "X", "VarLength": 1.0}]
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(conica_s2k(t, sap))
    assert m.secoes["NP"]["I33"] == m.secoes["P"]["I33"] and any("lida como a seção P" in a for a in m.avisos)
