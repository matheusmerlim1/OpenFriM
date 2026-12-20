"""Sobrecarga alternada nas vigas = "Pattern Live Load Factor" do Steel Frame Design do SAP2000 (regressão 20/dez).

No galpão, o SAP2000 dimensionou o tubo 4" (barra 24) com M3 = 1 093 kN·mm, contra 783 da análise: nas vigas ele
verifica também M3' = M3_D + 0,75·(M3_L − parte linear das pontas de M3_L). O OpenFriM dava 0,317 × 0,371 do SAP;
com a regra, 0,383."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import modelador as M
from nucleo.normas import sobrecarga_alternada as SA
from nucleo.projeto import Projeto

L, QD, QL = 3000.0, 0.2, 2.0                      # mm, N/mm (D pequena: o vão alternado governa)


def _projeto(tmp_path: Path, vertical=False):
    """Viga biengastada de 3 m (tubo), D = 0,2 kN/m e sobrecarga (Live) = 2 kN/m; combinação C = D + SC."""
    m = M.novo_modelo()
    m.secoes["T"] = M.secao_parametrica("T", "Pipe", "A36", 114.3, tw=6.0)
    a = M.adicionar_no(m, 0, 0, 0)
    b = M.adicionar_no(m, 0, 0, L) if vertical else M.adicionar_no(m, L, 0, 0)
    f = M.adicionar_barra(m, a, b, "T")
    for j in (a, b):
        M.definir_apoio(m, j, M.APOIOS["Engaste"])
    m.padroes["D"] = M.Padrao("D", tipo="Dead")
    m.padroes["SC"] = M.Padrao("SC", tipo="Live")
    dirc = "X" if vertical else "Gravity"
    M.carga_distribuida(m, "D", f, dirc, QD)
    M.carga_distribuida(m, "SC", f, dirc, QL)
    m.combos.clear()
    m.combos["C"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("D", 1.0), ("SC", 1.0)]}
    m.combos["C2"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("D", 1.0)]}
    m.verificacao["Norma"] = "AISC 360-16"
    return Projeto(tmp_path / "v.$2k", tmp_path, m), f


def _dados(p):
    from nucleo.normas.lote import combo_da_rodada
    return [combo_da_rodada(p, p.rodar(c, "1a", "interno")) for c in ("C", "C2")]


def test_momento_da_sobrecarga_alternada(tmp_path):
    p, f = _projeto(tmp_path)
    extra = SA.combos(p, _dados(p), "AISC 360-16", "interno")
    assert [cd.nome for cd in extra] == ["C" + SA.MARCA]          # só a combinação com sobrecarga
    cd = extra[0]
    s = cd.pos[f]
    M3 = np.abs(cd.M3[cd.ini[s]:cd.fim[s]])
    assert M3[0] == pytest.approx(QD * L ** 2 / 12, rel=0.02)      # pontas: só a permanente
    meio = QD * L ** 2 / 24 + 0.75 * QL * L ** 2 / 8                # vão: + 0,75 × momento de viga simples
    assert M3.max() == pytest.approx(meio, rel=0.02)
    assert ("SC", "1a") not in p.rodadas                           # a rodada do padrão não vai para o relatório


def test_verificacao_marca_e_usa_nome_original(tmp_path):
    p, f = _projeto(tmp_path)
    r = p.verificar_aisc(motor="interno")[f]
    assert r["combo"] == "C" and r["detalhes"]["sobrecarga_alternada"] == 0.75
    p2, _ = _projeto(tmp_path)
    p2.sap.preferencias_aco["PatLLF"] = "0"                          # fator 0 = sem o 2º conjunto
    r2 = p2.verificar_aisc(motor="interno")[f]
    assert "sobrecarga_alternada" not in (r2["detalhes"] or {})
    assert r["razao"] > r2["razao"]


def test_so_vigas_e_so_aisc(tmp_path):
    p, f = _projeto(tmp_path, vertical=True)
    assert SA.combos(p, _dados(p), "AISC 360-16", "interno") == []   # pilar: o SAP2000 não alterna
    p, f = _projeto(tmp_path)
    assert SA.combos(p, _dados(p), "NBR 8800:2008", "interno") == []  # o SAP2000 não tem NBR 8800


def test_fator_das_preferencias():
    class S:
        preferencias_aco = {"PatLLF": "0,5"}
    assert SA.fator(S()) == 0.5
    S.preferencias_aco = {}
    assert SA.fator(S()) == 0.75
