"""Erros-35: temperatura uniforme nas áreas (AREA LOADS - TEMPERATURE) como no SAP2000 (nucleo/sap/temperatura_area).

Antes a tabela só dava aviso ("a casca do programa não tem carga térmica") e a carga sumia da análise. Regra medida
no SAP2000 26 (testes/bateria_sap_erros34, caso "temp": quadrilátero torto, 4 nós presos, ΔT = 10 °C, A36 com
α = 1,17e-5): reação = −K·d_livre, d_livre = α·ΔT·(p − c), giros nulos; tensão σ = D·(ε − α·ΔT·[1, 1, 0]).
O programa reproduz as reações do SAP2000 a ~4e-9 (antes: zero)."""
import json
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros34_sap.json").read_text(encoding="utf-8"))
E, NU, EPS = 200000.0, 0.3, 1.17e-5 * 10.0


def _modelo(casos=(("DEAD", 1.0),)):
    from testes.bateria_sap_erros34 import modelo
    m, ids = modelo("quad", [])
    m.padroes["DEAD"].temp_areas.append((list(m.areas)[0], EPS))
    m.combos["C1"]["casos"] = list(casos)
    return m, ids


def _projeto(m, pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    return Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "t")


def _reacoes(pj, combo, ids):
    from nucleo.saida_sap import tabela_reacoes
    r = pj.rodar(combo, "1a", "interno")
    R = {pj.sap.nome_junta(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
         for x in tabela_reacoes(pj.sap, pj.mapa(combo), r.final, combo)}
    return np.array([R[pj.sap.nome_junta(i)] for i in ids]), r


def test_reacoes_iguais_as_do_sap2000(tmp_path):
    """Gravado no .$2k (AREA LOADS - TEMPERATURE, Temp = α·ΔT/α) e lido de volta: reações = as do SAP2000."""
    m, ids = _modelo()
    pj = _projeto(m, tmp_path)
    assert pj.sap.padroes["DEAD"].temp_areas == [(list(pj.sap.areas)[0], pytest.approx(EPS, rel=1e-12))]
    assert not any("temperatura" in str(a) for a in pj.sap.avisos)
    R, rod = _reacoes(pj, "C1", ids)
    FT = np.array(SAP["temp"]["FT"]) / 1000.0                       # N → kN
    assert np.abs(R - FT).max() <= 1e-7 * np.abs(FT).max()          # antes: reações nulas
    cs = pj.cascas("C1", rod)
    s0 = -E * EPS / (1 - NU)                                        # nós presos: toda a expansão impedida
    assert cs["s11"][0] == pytest.approx(s0, rel=1e-9) and cs["s22"][0] == pytest.approx(s0, rel=1e-9)
    assert abs(cs["s12"][0]) < 1e-9 * abs(s0)
    from nucleo.casca_tensoes import cascas
    lote = cascas(pj, "C1", rod)
    assert lote["s11"][0] == pytest.approx(s0, rel=1e-9) and lote["vm"][0] == pytest.approx(abs(s0), rel=1e-9)


def test_expansao_livre_sem_tensao(tmp_path):
    """Só o nó 1 preso no plano (u, v, θz; o giro normal segura o giro de corpo rígido): os nós andam
    α·ΔT·(p − p1) e a tensão some (a correção D·α·ΔT fecha)."""
    m, ids = _modelo()
    for k, i in enumerate(ids):
        m.restricoes[i] = (k == 0, k == 0, True, True, True, k == 0)
    pj = _projeto(m, tmp_path)
    from nucleo.saida_sap import tabela_deslocamentos
    r = pj.rodar("C1", "1a", "interno")
    U = {pj.sap.nome_junta(x["Joint"]): (float(x["U1"]), float(x["U2"]))
         for x in tabela_deslocamentos(pj.sap, pj.mapa("C1"), r.final, "C1")}
    xy = np.array(SAP["temp"]["xy"])
    for i, p in zip(ids, xy):
        esp = EPS * (p - xy[0])
        assert np.allclose(U[pj.sap.nome_junta(i)], esp, atol=1e-6 * EPS * 6000)
    cs = pj.cascas("C1", r)
    assert max(abs(cs[k][0]) for k in ("s11", "s22", "s12")) < 1e-6 * E * EPS


def test_malha_reaproveitada_igual_a_montagem(tmp_path):
    """A 2ª combinação sai do molde (malha_leve): as forças térmicas pela mesma conta — reações × 2 exatas."""
    m, ids = _modelo()
    m.combos["C2"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("DEAD", 2.0)]}
    pj = _projeto(m, tmp_path)
    R1, _ = _reacoes(pj, "C1", ids)
    R2, _ = _reacoes(pj, "C2", ids)
    assert np.abs(R2 - 2 * R1).max() <= 1e-9 * np.abs(R1).max()


def test_leitura_da_tabela_do_sap2000():
    """A tabela como o SAP2000 grava (lida pela OAPI); α = A1 do material; gradiente e joint pattern: aviso."""
    from nucleo.sap.temperatura_area import ler
    from testes.bateria_sap_erros34 import modelo
    m, _ = modelo("quad", [])
    k = list(m.areas)[0]
    sec = m.areas[k]["secao"]
    T = {"AREA LOADS - TEMPERATURE": SAP["temp"]["tab"]["AREA LOADS - TEMPERATURE"]
         + [{"Area": 1.0, "LoadPat": "PT", "Type": "Gradient", "TempGrad": 1.0, "JtPattern": "None"}],
         "MATERIAL PROPERTIES 02 - BASIC MECHANICAL PROPERTIES": [{"Material": m.secoes_area[sec]["Material"],
                                                                   "A1": 1.17e-5}]}
    av = []
    ler(m, T, av.append)
    assert m.padroes["PT"].temp_areas == [(k, pytest.approx(EPS))]
    assert len(av) == 1 and "gradiente" in av[0]


def test_tabela_gravada_pelo_programa_no_sap2000():
    """bateria_sap_erros35 "temp_s2k": a AREA LOADS - TEMPERATURE gravada pelo programa, aberta no SAP2000 26, dá as
    mesmas reações da carga feita pela OAPI (erros-34)."""
    s2k = json.loads(Path(__file__).with_name("erros35_sap.json").read_text(encoding="utf-8"))["temp_s2k"]["reacoes"]
    assert [s2k[str(k)] for k in range(4)] == SAP["temp"]["FT"]
