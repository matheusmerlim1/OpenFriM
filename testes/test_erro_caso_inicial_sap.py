"""Erros-39: condição inicial dos casos de carga (InitialCond) do SAP2000 (nucleo/sap/caso_inicial). Antes o caso não
linear CB que continua de CA entrava só com PB: pilar engastado com U3 0 e reação vertical 0 × SAP2000 −0,985 mm e
300 kN (bateria_sap_erros39 "nl_ini"); com P-Δ U1 13,39 × 15,94 mm ("nl_ini_pd"). Agora CB = PB + as cargas de CA:
1ª ordem × "nl_ini" e P-Δ (2a) × "nl_ini_pd" a 1e-5. O caso LINEAR com a rigidez do fim do não linear
("lin_ini_pd") fica com as próprias cargas e um aviso. O .$2k gravado leva o InitialCond e o GeoNonLin (antes perdia
o P-Δ: sem a tabela o caso volta como GeoNonLin = None; agora o SAP2000 com o .$2k do programa,
"s2k_nl_ini_pd", = "nl_ini_pd")."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros39_sap.json").read_text(encoding="utf-8"))
CASOS = ("LOAD CASE DEFINITIONS", "CASE - STATIC 1 - LOAD ASSIGNMENTS", "CASE - STATIC 2 - NONLINEAR LOAD APPLICATION",
         "CASE - STATIC 4 - NONLINEAR PARAMETERS")


def s2k(pasta, nome) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    from testes.bateria_sap_erros39 import coluna
    tb = {k: [{c: v for c, v in r.items() if c not in ("GUID", "CaseStatus")} for r in SAP[nome]["tabelas"][k]]
          for k in CASOS if k in SAP[nome]["tabelas"]}
    return _trocar_tabelas(escrever_s2k(coluna(nome), Path(pasta) / f"{nome}.$2k", limpo=True), tb)


def _rodar(pasta, arq, analise):
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_reacoes
    pj = Projeto.abrir(str(arq), Path(pasta) / "of")
    r = pj.rodar("C1", analise, "interno")
    mp = pj.mapa("C1")
    nj = pj.sap.nome_junta
    d = {nj(x["Joint"]): [float(x[k]) for k in ("U1", "U2", "U3", "R1", "R2", "R3")]
         for x in tabela_deslocamentos(pj.sap, mp, r.final, "C1")}
    re = {nj(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
          for x in tabela_reacoes(pj.sap, mp, r.final, "C1")}
    return pj, d, re


@pytest.mark.parametrize("nome, analise, tol", [("nl_ini", "1a", 1e-5), ("nl_ini_pd", "2a", 1e-5)])
def test_nao_linear_continua_do_inicial(nome, analise, tol):
    with tempfile.TemporaryDirectory() as t:
        pj, d, re = _rodar(t, s2k(t, nome), analise)
    assert pj.sap.casos["CB"]["inicial"] == "CA" and not any("rigidez do fim" in a for a in pj.sap.avisos)
    s = SAP[nome]
    assert np.allclose(re["1"][:3], s["reacoes"]["1"][:3], atol=1e-3)
    assert abs(re["1"][4] - s["reacoes"]["1"][4]) < tol * abs(s["reacoes"]["1"][4])
    for k in (0, 2, 4):
        ref = s["desloc"]["2"][k]                      # o SAP2000 grava 6 casas (giro: 1e-6 rad)
        assert abs(d["2"][k] - ref) < max(tol * abs(ref), 6e-7), (k, d["2"], s["desloc"]["2"])


def test_linear_com_rigidez_do_nao_linear_avisa():
    with tempfile.TemporaryDirectory() as t:
        pj, d, re = _rodar(t, s2k(t, "lin_ini_pd"), "1a")
    assert any("rigidez do fim" in a for a in pj.sap.avisos)
    assert abs(re["1"][2]) < 1e-9 and abs(re["1"][0] - SAP["lin_ini_pd"]["reacoes"]["1"][0]) < 1e-6


def test_grava_o_caso_inicial():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.leitura import ler_sap
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(s2k(t, "nl_ini"))
        T = ler_tabelas(escrever_s2k(m, Path(t) / "g.$2k", limpo=True))
        m2 = ler_sap(Path(t) / "g.$2k")
    ini = {r["Case"]: r["InitialCond"] for r in T["LOAD CASE DEFINITIONS"]}
    assert ini["CB"] == "CA" and ini["CA"] == "Zero" and m2.casos["CB"]["inicial"] == "CA"
    for x in ("", "_pd"):                              # o SAP2000 com o .$2k gravado pelo programa: o mesmo
        a, b = SAP["nl_ini" + x], SAP["s2k_nl_ini" + x]
        assert a["desloc"]["2"] == b["desloc"]["2"] and a["reacoes"] == b["reacoes"]


def test_grava_o_p_delta_do_caso_nao_linear():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.leitura import ler_sap
    with tempfile.TemporaryDirectory() as t:
        T = ler_tabelas(escrever_s2k(ler_sap(s2k(t, "nl_ini_pd")), Path(t) / "g.$2k", limpo=True))
    assert {r["Case"]: r["GeoNonLin"] for r in T["CASE - STATIC 4 - NONLINEAR PARAMETERS"]} == {"CA": "P-Delta",
                                                                                                 "CB": "P-Delta"}
