"""Erros-18 (26/dez): Pc da AISC 360-16/360-22 do I soldado 0,05–0,21 % acima do SAP2000 26 (pendência da erros-14).
Causa: a largura efetiva da E7.1 usava os c2 arredondados da Tab. E7.1 (1,31 para c1 = 0,18; 1,49 para c1 = 0,22);
o SAP2000 usa a expressão c2 = (1 − √(1 − 4·c1))/(2·c1) = 1,3079 / 1,4854. O ajuste dos λ efetivos que dariam o Pc
do SAP2000 saiu 1,00159 na alma (1,31/1,3079) e 1,00308 na mesa (1,49/1,4854) em todas as barras.
Valores do SAP2000 26 em erro_i_soldado_sap.json (pilares em balanço de 10 I paramétricos, AISC 360-16 ASD)."""
import json
from pathlib import Path

import pytest

from nucleo.edicao.secoes import secao_parametrica
from nucleo.normas.aisc360_16 import Secao, compressao
from nucleo.normas.aisc_esbeltez import C2_ALMA, C2_MESA, c2_e7
from testes.test_erro_i_soldado_sap import SECS

SAP = json.loads(Path(__file__).with_name("erro_i_soldado_sap.json").read_text(encoding="utf-8"))
E, NU, FY = 200000.0, 0.3, 248.211          # A36 do modelo do teste (E = 200 000 MPa)


def test_c2_pela_expressao_da_tabela():
    assert C2_ALMA == pytest.approx(1.307916, abs=1e-6)
    assert C2_MESA == pytest.approx(1.485432, abs=1e-6)
    assert c2_e7(0.20) == pytest.approx(1.381966, abs=1e-6)        # parede de HSS (tabela 1,38)
    assert round(C2_ALMA, 2) == 1.31 and round(C2_MESA, 2) == 1.49


@pytest.mark.parametrize("caso", ["i_curtos", "i_longos"])
def test_pc_do_i_soldado_igual_ao_sap(caso):
    H = SAP[caso]["H"]
    reduzidas = 0
    for k, (d, b, tf, tw) in enumerate(SECS):
        s = secao_parametrica(f"I{k + 1}", "I", "A36", d, b, tf, tw)
        s["SectionName"] = f"I{k + 1}"
        sec = Secao.do_sap(s)
        Pn, det = compressao(sec, E, E / (2 * (1 + NU)), FY, H)
        reduzidas += det["Ae"] < sec.A
        assert Pn / 1.67 == pytest.approx(SAP[caso]["AISC 360-16"][str(k + 1)]["Pc"], rel=1e-5), k + 1  # antes 2,1e-3
    assert reduzidas >= 6                    # alma e/ou mesas esbeltas: a conta passa pela E7.1


def test_passo_a_passo_mostra_o_c2():
    from nucleo.passo.aisc import flambagem_aisc

    class Doc:
        def __init__(self):
            self.t = []

        def par(self, txt, **_):
            self.t.append(txt)

        def eq(self, *a, **_):
            self.t.append(" ".join(map(str, a)))

    d, bf, tf, tw = SECS[2]
    s = secao_parametrica("I3", "I", "A36", d, bf, tf, tw)
    s["SectionName"] = "I3"
    doc = Doc()
    flambagem_aisc(doc, Secao.do_sap(s), E, NU, FY, SAP["i_curtos"]["H"], 1.0)
    txt = "\n".join(map(str, doc.t))
    assert "c.2 = (1 - sqrt(1 - 4*0.18))" in txt and "c.2 = (1 - sqrt(1 - 4*0.22))" in txt
