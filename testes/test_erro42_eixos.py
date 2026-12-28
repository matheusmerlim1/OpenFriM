"""Erros-42: eixos locais avançados de barra (FRAME LOCAL AXES ASSIGNMENTS 2 - ADVANCED) × SAP2000 26
(testes/bateria_sap_erros42_eixos, valores em erros42_eixos_sap.json). Antes eram ignorados com aviso: 132 % nos
deslocamentos e 178 % nos esforços dos 8 balanços."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from testes.bateria_sap_erros42_eixos import s2k

SAP = json.loads((Path(__file__).with_name("erros42_eixos_sap.json")).read_text(encoding="utf-8"))


def _pior(of: dict, sap: dict) -> float:
    ch = [k for k in sap if k in of]
    a, b = np.array([np.ravel(of[k]) for k in ch]), np.array([np.ravel(sap[k]) for k in ch])
    return float((np.abs(a - b) / np.maximum(np.abs(b).max(axis=0), 1e-9)).max())


def test_eixos_iguais_aos_do_sap(tmp_path):
    from nucleo.sap.leitura import ler_sap
    m = ler_sap(s2k(tmp_path, SAP["tabelas"]))
    assert not any("avançados" in a for a in m.avisos)
    for f in m.barras:
        e = np.array(m.eixos_sap(f)).T.ravel()                   # GetTransformationMatrix: colunas = eixos 1, 2, 3
        assert np.allclose(e, SAP["matriz"][m.nome_barra(f)], atol=1e-4), f


def test_esforcos_iguais_aos_do_sap(tmp_path):
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_deslocamentos, tabela_esforcos
    pj = Projeto.abrir(str(s2k(tmp_path, SAP["tabelas"])), tmp_path / "of")
    m, c = pj.sap, "C1"
    r = pj.rodar(c, "1a", "interno")
    of = {"desloc": {}, "pontas": {}}
    for x in tabela_deslocamentos(m, pj.mapa(c), r.final, c):
        of["desloc"][f"{c}|{m.nome_junta(x['Joint'])}"] = [float(x[k]) for k in ("U1", "U2", "U3")]
    for x in tabela_esforcos(m, pj.mapa(c), r.final, c):
        v = [float(x[k]) for k in ("P", "V2", "V3", "T", "M2", "M3")]
        e = of["pontas"].setdefault(f"{c}|{m.nome_barra(x['Frame'])}", [v, v])
        e[1] = v
    assert _pior(of["desloc"], {k: v[:3] for k, v in SAP["desloc"].items()}) < 1e-3
    assert _pior(of["pontas"], SAP["pontas"]) < 1e-3


def test_sistema_desconhecido_avisa(tmp_path):
    from nucleo.sap.leitura import ler_sap
    tab = json.loads(json.dumps(SAP["tabelas"]))
    tab["FRAME LOCAL AXES ASSIGNMENTS 2 - ADVANCED"][0]["PlCoordSys"] = "NAO_EXISTE"
    m = ler_sap(s2k(tmp_path, tab))
    assert any("avançados de 1 barra(s) não lidos" in a for a in m.avisos)
