"""Erros-18 (26/dez): Fa da AISC ASD 1989 / API RP 2A do I com bf > d 0,21 % acima do SAP2000 26 no pilar curto
(pendência da erros-14, I10 = 250 × 260 × 6 × 5). Causa: o KL/r do I era só o da flexão (46,98); o SAP2000 usa também
a esbeltez equivalente da torção pura, π·√(E/Fez) com Fez = (π²·E·Cw/(K·L)² + G·J)/(Ix + Iy) (47,49), como o
programa já fazia na flexo-torção do U. Nos outros 19 pilares a flexão governa e nada muda.
Valores do SAP2000 26 em erro_i_soldado_sap.json."""
import json
import math
from pathlib import Path

import pytest

from nucleo.edicao.secoes import secao_parametrica
from nucleo.normas.aisc360_16 import Secao
from nucleo.normas.asd89 import fa_aisc, klr_u, qs_u
from testes.test_erro_i_soldado_sap import SECS, modelo

SAP = json.loads(Path(__file__).with_name("erro_i_soldado_sap.json").read_text(encoding="utf-8"))
E, NU, FY = 200000.0, 0.3, 248.211


def _sec(k, kk=2.0):
    d, b, tf, tw = SECS[k - 1]
    s = secao_parametrica(f"I{k}", "I", "A36", d, b, tf, tw)
    s["SectionName"] = f"I{k}"
    sec = Secao.do_sap(s)
    sec.kx = sec.ky = kk                       # pilar em balanço: K = 2 do ábaco
    return sec


def test_klr_do_i_com_a_torcao():
    sec = _sec(10)
    L = SAP["i_curtos"]["H"]
    flex = 2 * L / sec.ry
    G = E / (2 * (1 + NU))
    tors = math.pi * math.sqrt(E * (sec.Ix + sec.Iy) / (math.pi**2 * E * sec.Cw / (2 * L) ** 2 + G * sec.J))
    assert tors > flex
    assert klr_u(sec, E, NU, L) == pytest.approx(tors)
    assert fa_aisc(E, FY, tors, qs_u(sec, FY))[0] == pytest.approx(SAP["i_curtos"]["AISC-ASD89"]["10"]["Fa"],
                                                                    rel=1e-4)
    for k in range(1, 10):                     # flexão governa: igual a antes
        s = _sec(k)
        assert klr_u(s, E, NU, L) == pytest.approx(2 * L / min(s.rx, s.ry))


@pytest.mark.parametrize("cod,norma", [("AISC-ASD89", "AISC ASD 1989"), ("API RP2A-WSD2014", "API RP 2A-WSD")])
def test_fa_e_razao_do_i10_iguais_ao_sap(tmp_path, cod, norma):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    s = SAP["i_curtos"]
    pj = Projeto.abrir(escrever_s2k(modelo(s["H"], s["F"], s["LAT"]), tmp_path / "m.$2k"), tmp_path / "t")
    res = {pj.sap.nome_barra(f): r for f, r in pj.verificar_aisc("1a", motor="interno", norma=norma,
                                                                  combos=["C1"]).items()}
    for b, ref in s[cod].items():
        assert res[b]["detalhes"]["Fa"] == pytest.approx(ref["Fa"], rel=2e-5), b      # I10 antes +0,21 %
        assert res[b]["razao"] == pytest.approx(ref["razao"], rel=5e-4), b
