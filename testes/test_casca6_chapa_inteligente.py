"""Casca-6 (1): chapa sobre vigas no INTELIGENTE automático (nucleo/casca_int_chapas).

Chapa de 8 mm sobre duas W200X26.6 de 3 m (testes/bateria_sap_casca5), DEAD, U3 do centro da chapa:

| modelo                     | antes (casca-5) | agora      | × SAP2000 (−1,66833) |
|----------------------------|-----------------|------------|----------------------|
| Cascas                     | −1,63978 mm     | −1,63978   | −1,7 %               |
| Inteligente (automático)   | −1,10790 mm     | −1,63978   | −1,7 % (antes −34 %) |
| Barras                     | −1,28930 mm     | −1,28930   | (não muda)           |

Antes a viga ficava barra e a chapa "como em barras" (borda presa pela torção da barra, vão de torção encurtado
pelos trechos de casca das pontas); agora a viga sob a chapa vira casca e a chapa encosta na mesa."""
import json
from pathlib import Path

import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import casca_int_chapas as CIC
from nucleo import casca_inteligente as CI
from nucleo import modelador as MD
from nucleo.conversor_sap import montar_mastan
from nucleo.solver import resolver_1a_ordem
from testes import bateria_sap_casca5 as B

SAP = json.loads(Path(__file__).with_name("casca5_sap.json").read_text(encoding="utf-8"))["chapa_vigas"]["SAP"]


def _u_centro(m, centro, modo):
    from nucleo.casca_conversao import converter
    from nucleo.saida_sap import tabela_deslocamentos
    CC.definir_modelo(m, modo)
    mc = CI.modelo_misto(m, ["DEAD"]) if modo == "inteligente" else converter(m)
    mod, mapa = montar_mastan(mc, "DEAD")
    U = {int(x["Joint"]): float(x["U3"]) for x in tabela_deslocamentos(mc, mapa, resolver_1a_ordem(mod), "DEAD")}
    return mc, U[centro]


def test_viga_sob_chapa_vira_casca_e_bate_com_cascas_e_sap():
    m, centro, _ = B.modelo()
    mc, ui = _u_centro(m, centro, "inteligente")
    m2, c2, _ = B.modelo()
    _, uc = _u_centro(m2, c2, "cascas")
    assert ui == pytest.approx(uc, rel=0.01)
    assert ui == pytest.approx(SAP["U_centro"], rel=0.03)          # antes −1,108 (−34 %)
    assert all(t == "casca" for v in mc.casca_partes.values() for *_, t, _d in v)
    assert not any("como em barras" in a for a in mc.avisos_casca)


def test_trecho_so_onde_a_chapa_cobre():
    m, _, _ = B.modelo()
    tr, porque = CIC.trechos_chapas(m)
    assert set(tr) == set(m.barras) and porque
    for v in tr.values():
        assert v == [(0.0, pytest.approx(B.L))]
    for a in m.areas.values():                                     # chapa só na metade esquerda (x ≤ 1500)
        if a.get("chapa"):
            a["nos"] = [j if m.juntas[j][0] < 1 else MD.adicionar_no(m, B.L / 2, *m.juntas[j][1:]) for j in a["nos"]]
    tr, _ = CIC.trechos_chapas(m)
    assert set(tr) == set(m.barras)
    for (a, b), in tr.values():
        assert a == 0.0 and b == pytest.approx(B.L / 2, abs=B.L / CIC.AMOSTRAS)


def test_chapa_longe_das_vigas_nao_converte():
    m, _, _ = B.modelo()
    for a in m.areas.values():
        if a.get("chapa"):
            a["nos"] = [MD.adicionar_no(m, *(np.asarray(m.juntas[j], float) + [0, 0, 1000.0])) for j in a["nos"]]
    assert CIC.trechos_chapas(m) == ({}, [])


def test_sem_chapa_nada_muda():
    m, _, _ = B.modelo()
    for k in [k for k, a in m.areas.items() if a.get("chapa")]:
        del m.areas[k]
    assert CIC.trechos_chapas(m) == ({}, [])
