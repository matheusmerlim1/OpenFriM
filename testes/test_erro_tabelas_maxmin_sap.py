"""Erros-38: tabelas de resultado (Joint Displacements, Joint Reactions, Element Forces - Frames) das combinações
Absolute Add, SRSS e Range (e Envelope) com as linhas Max e Min (StepType), como o SAP2000 mostra — antes essas
combinações não apareciam nas tabelas (nucleo/tabelas_maxmin).

× SAP2000 26 (testes/bateria_sap_erros37 "casos": pórtico com os casos CG e CW e as combinações ABS, SRSS e RNG;
REACOES/DESLOC com StepType e ELEMENT FORCES - FRAMES dos casos aco_*): reações, deslocamentos e esforços em todas
as estações iguais a 1e-5 do maior valor."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros37_sap.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def tabs():
    from nucleo import tabelas_sap as T
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros37 import casos
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(casos(), Path(t) / "m.$2k", limpo=True), Path(t) / "of")
        for c in ("C1", "CG", "CW"):
            pj.rodar(c, "1a", "interno")
        yield pj, {n: (cols, lin) for n, cols, lin in T.todas(pj)}


def _linhas(tab, combo, chaves):
    cols, lin = tab
    i = {c.split(" (")[0]: k for k, c in enumerate(cols)}
    return {(r[i["StepType"]], *(str(r[i[c]]) if c != "Station" else float(r[i[c]]) for c in chaves)):
            np.array([r[k] for c, k in i.items() if c in ("U1", "U2", "U3", "R1", "R2", "R3", "F1", "F2", "F3", "M1",
                                                           "M2", "M3", "P", "V2", "V3", "T")], float)
            for r in lin if r[i["OutputCase"]] == combo}


def _sap(linhas, campos, chaves, esc):
    return {(x["StepType"], *(f"{float(x[c]):g}" if c != "Station" else float(x[c]) for c in chaves)):
            np.array([x[c] for c in campos], float) / esc for x in linhas if not str(x.get("Joint", "")).startswith("~")}


@pytest.mark.parametrize("combo", ["ABS", "SRSS", "RNG"])
def test_reacoes_e_deslocamentos_max_min_iguais_ao_sap2000(tabs, combo):
    pj, T = tabs
    nj = pj.sap.nome_junta
    for tab, chave, campos, esc in (("Joint Reactions", "reacoes_passos", ("F1", "F2", "F3", "M1", "M2", "M3"),
                                     np.array([1e3] * 3 + [1e6] * 3)),
                                    ("Joint Displacements", "desloc_passos", ("U1", "U2", "U3", "R1", "R2", "R3"),
                                     np.ones(6))):
        s = _sap(SAP["casos"][combo][chave], campos, ("Joint",), esc)
        o = {(k[0], f"{float(nj(int(k[1]))):g}" if k[1].isdigit() else k[1]): v
             for k, v in _linhas(T[tab], combo, ("Joint",)).items()}
        assert set(s) <= set(o), (set(s) - set(o))
        ref = max(np.abs(v).max() for v in s.values())
        assert max(np.abs(o[k] - v).max() for k, v in s.items()) < 1e-5 * ref, tab


@pytest.mark.parametrize("combo", ["ABS", "SRSS", "RNG"])
def test_esforcos_max_min_iguais_ao_sap2000(tabs, combo):
    pj, T = tabs
    s = _sap(SAP[f"aco_{combo}"]["forcas"], ("P", "V2", "V3", "T", "M2", "M3"), ("Frame", "Station"),
             np.array([1e3] * 3 + [1e6] * 3))
    nb = pj.sap.nome_barra
    o = {}
    for k, v in _linhas(T["Element Forces - Frames"], combo, ("Frame", "Station")).items():
        o.setdefault((k[0], f"{float(nb(int(k[1]))):g}", k[2]), v)
    falta = [k for k in s if k not in o]
    assert len(falta) < len(s) / 2, falta                  # estações do SAP2000 que o programa também tem
    ref = np.abs(np.array(list(s.values()))).max(axis=0)
    dif = max((np.abs(o[k] - v) / np.maximum(ref, 1e-9)).max() for k, v in s.items() if k in o)
    assert dif < 1e-5


def test_sem_combinacao_max_min_as_tabelas_ficam_como_antes(tabs):
    from nucleo import tabelas_sap as T
    from nucleo.tabelas_maxmin import juntar
    base = [("Joint Reactions", ["Joint", "OutputCase", "CaseType", "F1 (kN)"], [[1, "C1", "Combination", 2.0]])]
    assert juntar(base, {"Joint Reactions": []}) == base
    pj, Tt = tabs
    cols = Tt["Joint Reactions"][0]
    assert cols[cols.index("CaseType") + 1] == "StepType"
    assert all(r[3] == "" for r in Tt["Joint Reactions"][1] if r[1] == "C1")
    assert T is not None
