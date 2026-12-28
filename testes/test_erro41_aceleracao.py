"""Erros-41: cargas de aceleração (Accel UX/UY/UZ) × MASS SOURCE de um .$2k de terceiros (nucleo/sap/aceleracao).

Antes (bateria_sap_erros41, pórtico espacial com 1 g em X, Y e Z): as massas adicionais de nó ficavam fora (aviso) —
reação total 10,67 × 19,50 kN do SAP2000 ("el", −45 %); a massa das cascas e das cargas de área fora ("area":
44,4 × 89,9 kN); o peso próprio das barras na massa das cargas sem o WeightMod ("ca": 33,73 × 33,89 kN); e a massa
das barras entrava DISTRIBUÍDA — o SAP2000 a concentra nos nós da malha de análise: esforços nas pontas até 14 %
diferentes mesmo com a massa total certa. Agora reações e esforços nas pontas a 0,01 % ("pt", concentrada fora dos
nós da malha, e "area", membrana de um elemento: < 0,6 %)."""
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest

SAP = json.loads(Path(__file__).with_name("erros41_sap.json").read_text(encoding="utf-8"))


def _pior(of, sap, g):
    from testes.bateria_sap_erros41 import COMBOS, pior
    return max(pior(of, sap, g, c)[0] for c in COMBOS)


@pytest.mark.parametrize("var, tol", [("el", 2e-4), ("ca", 2e-4), ("ma", 2e-4), ("tudo", 2e-4), ("pt", 5e-3),
                                      ("area", 6e-3)])
def test_aceleracao_como_o_sap2000(var, tol):
    from testes.bateria_sap_erros41 import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(var, t)
    assert not [a for a in of["avisos"] if "acelera" in a]
    s = SAP[var]
    for c in ("CAX", "CAY", "CAZ"):                       # massa total exata
        tot = [sum(v[k] for n, v in d["reacoes"].items() if n.startswith(c + "|")) for d in (of, s) for k in range(3)]
        assert np.allclose(tot[:3], tot[3:], atol=1e-3), (c, tot)
    assert _pior(of, s, "reacoes") < tol
    assert _pior(of, s, "pontas") < tol


def test_massas_de_no_e_divisao_da_malha_gravadas():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.leitor_s2k import ler_tabelas
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros41 import s2k
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(s2k("tudo", t))
        T = ler_tabelas(escrever_s2k(m, Path(t) / "g.$2k", limpo=True))
        m2 = ler_sap(Path(t) / "g.$2k")
    assert m.massas_no and m2.massas_no == m.massas_no
    assert m2.massas_no[9]["m"] == (0.5, 0.3, 0.2)
    assert T["MASS SOURCE"][0]["Masses"] == "Yes"          # o SAP2000 26 liga as massas aos elementos
    assert all(b.get("malha_div") == (0, 500.0) for b in m2.barras.values())


def test_barra_sem_divisao_leva_a_massa_as_pontas():
    from nucleo.sap.aceleracao import padrao
    from nucleo.sap.leitura import ler_sap
    from testes.bateria_sap_erros41 import s2k
    with tempfile.TemporaryDirectory() as t:
        m = ler_sap(s2k("el", t))
    for b in m.barras.values():
        b.pop("malha_div", None)
    p = padrao(m, "@acel:UX")
    assert not p.barras and not p.pontos                  # sem divisão nem nó no meio: tudo nos nós
    tot = sum(F[0] for _, F in p.nos) * 9806.65
    assert abs(tot / 1e3 + sum(v[0] for n, v in SAP["el"]["reacoes"].items() if n.startswith("CAX|"))) < 1e-3
