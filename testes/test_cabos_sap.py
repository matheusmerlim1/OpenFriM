"""Cabos (só tração, nucleo/cabos.py) × SAP2000 26 (erros-19). Pórtico 4 × 3 m de W200X26.6 com bases rotuladas e X
de cabos Ø 16; 20 kN horizontal e 30 kN em cada topo: a diagonal comprimida afrouxa e a outra leva o horizontal.
No SAP2000 o limite de compressão 0 (FRAME TENSION AND COMPRESSION LIMITS) só vale em caso NÃO linear — os valores
de cabos_sap.json são do caso estático não linear com as cargas de C1 (instância própria oculta, malha 500 mm).
O programa (interno e OpenSees), com o cabo iterado, fica a 2·10⁻⁴ (tolerância do não linear do SAP2000: a soma
das reações verticais dele dá 59 997,5 N para 60 000 N aplicados)."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo import cabos as CB
from nucleo.conversor_sap import Padrao
from nucleo.edicao import nos_barras as NB
from nucleo.projeto import opensees_disponivel
from testes.bateria_sap_modelos import ROTULA, _base, _combo, _sec

SAP = json.loads(Path(__file__).with_name("cabos_sap.json").read_text(encoding="utf-8"))


def modelo():
    """Pórtico com X de cabos (barras 4 e 5), nós 1–4 como no SAP2000."""
    m = _base(0.0)
    _sec(m, "W", "W200X26.6")
    a, b = NB.adicionar_no(m, 0, 0, 0), NB.adicionar_no(m, 4000, 0, 0)
    c, d = NB.adicionar_no(m, 0, 0, 3000), NB.adicionar_no(m, 4000, 0, 3000)
    for i, j in ((a, c), (b, d), (c, d)):
        NB.adicionar_barra(m, i, j, "W")
    s = CB.secao_cabo(m, 16.0)
    for i, j in ((a, d), (b, c)):
        CB.definir(m, NB.adicionar_barra(m, i, j, s))
    m.restricoes[a] = m.restricoes[b] = ROTULA
    m.restricoes[c] = m.restricoes[d] = (False, True, False, False, False, False)     # fora do plano
    p = Padrao("P", 0.0)
    p.nos += [(c, np.array([20000.0, 0, -30000.0, 0, 0, 0])), (d, np.array([0, 0, -30000.0, 0, 0, 0]))]
    m.padroes["P"] = p
    _combo(m, [("DEAD", 1.0), ("P", 1.0)])
    return m


@pytest.mark.parametrize("motor", ["interno", "opensees"])
def test_cabo_frouxo_e_esticado_como_o_sap(tmp_path, motor):
    if motor == "opensees" and not opensees_disponivel():
        pytest.skip("OpenSees não instalado")
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(modelo(), tmp_path / "m.$2k"), tmp_path / "p")
    rod = pj.rodar("C1", "1a", motor=motor)
    nj, nb = pj.sap.nome_junta, pj.sap.nome_barra
    for r in pj.reacoes(rod):
        if str(nj(r["Joint"])) in SAP["reacoes"]:
            f1, f3 = SAP["reacoes"][str(nj(r["Joint"]))]
            assert r["F1"] * 1e3 == pytest.approx(f1, rel=5e-4)
            assert r["F3"] * 1e3 == pytest.approx(f3, rel=1e-4)
    P = {str(nb(r["Frame"])): r["P"] * 1e3 for r in pj.esforcos(rod) if r["Station"] == 0}
    assert P["4"] == pytest.approx(SAP["cabos"]["4"], rel=5e-4)                 # esticado
    assert abs(P["5"]) < 1.0 and abs(SAP["cabos"]["5"]) < 1.0                    # frouxo nos dois
    for r in pj.deslocamentos_juntas(rod):
        if str(nj(r["Joint"])) in SAP["desloc"]:
            u1, u3 = SAP["desloc"][str(nj(r["Joint"]))]
            assert r["U1"] == pytest.approx(u1, rel=5e-4) and r["U3"] == pytest.approx(u3, rel=5e-4)
