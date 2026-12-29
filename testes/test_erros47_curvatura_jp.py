"""Regressão (erros-47): deformações impostas com PADRÃO DE NÓS (FRAME LOADS - STRAIN com JtPattern) contra o
SAP2000 26 (testes/bateria_sap_erros47, erros47_sap.json). Strain11/12/13 e Curvature1: a média dos dois nós;
Curvature2/3 (antes ignoradas com aviso): LINEAR ao longo da barra — a média dava 1,4 % a mais nas reações."""
import json
from pathlib import Path

import numpy as np
import pytest

from testes import bateria_sap_erros47 as B
from testes.test_erros46_sap import _confere

SAP = json.loads((Path(__file__).with_name("erros47_sap.json")).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def of(tmp_path_factory):
    return B.resultados_of(tmp_path_factory.mktemp("e47jp"), SAP["tabelas"])


def test_com_padrao_de_nos_como_o_sap(of):
    assert not of["avisos"], of["avisos"]
    assert abs(SAP["reacoes"]["CSJ|13"][4]) > 60           # Curvature2 × padrão: 70 kN·m na base
    _confere(of, "CSJ", tol=1e-3, sap=SAP)


def _forcas(m, combo="CSJ"):
    from nucleo.projeto import Projeto
    from nucleo.saida_sap import tabela_reacoes
    import tempfile
    from nucleo.edicao.exportar_sap import escrever_s2k
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(str(escrever_s2k(m, Path(t) / "c.$2k")), Path(t) / "of")
        r = pj.rodar(combo, "1a", "interno")
        return {pj.sap.nome_junta(x["Joint"]): [float(x[k]) for k in ("F1", "F2", "F3", "M1", "M2", "M3")]
                for x in tabela_reacoes(pj.sap, pj.mapa(combo), r.final, combo)}


def test_gravada_reaberta_e_partida(tmp_path):
    """Salvo pelo programa (padrão de nós próprio por barra), reaberto e com a barra partida: as mesmas reações."""
    from nucleo.conversor_sap import ler_sap
    from nucleo.edicao import nos_barras as NB
    m1 = ler_sap(B.s2k(tmp_path, SAP["tabelas"]))
    assert len(m1.padroes["SJ"].curvaturas_var) == 2
    r1 = _forcas(m1)
    from nucleo.edicao.exportar_sap import escrever_s2k
    m2 = ler_sap(escrever_s2k(m1, tmp_path / "b.$2k"))
    assert np.allclose(sorted(m2.padroes["SJ"].curvaturas_var), sorted(m1.padroes["SJ"].curvaturas_var), rtol=1e-9)
    for f in (6, 7):                                       # barras com Curvature2/3: em 3 e em 2 pedaços desiguais
        NB.dividir_barra(m2, f, 3) if f == 6 else NB.partir_barra(m2, f, NB.adicionar_no(m2, *(
            m2.juntas[m2.barras[f]["i"]] + 0.3 * (m2.juntas[m2.barras[f]["j"]] - m2.juntas[m2.barras[f]["i"]]))))
    r2 = _forcas(m2)
    for j in ("11", "13"):
        assert np.allclose(r1[j], r2[j], rtol=1e-6, atol=1e-6 * max(abs(x) for x in r1[j])), (j, r1[j], r2[j])
        assert np.allclose(r1[j], SAP["reacoes"][f"CSJ|{j}"], rtol=1e-3, atol=1e-3 * max(map(abs, r1[j])))
