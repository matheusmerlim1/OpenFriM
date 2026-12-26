"""Erros-11 (25/dez): AISC ASD 1989 e API RP 2A-WSD como o SAP2000 26 (AISC-ASD89, API RP2A-WSD2014).

1. K dos pilares: o programa usava K = 1 em todas as barras; o SAP2000 (pórtico "Moment Frame", o padrão) calcula o
   K do pórtico deslocável pelo ábaco de alinhamento (nucleo/normas/fator_k.py). Razões dos pilares até 24 % ABAIXO
   das do SAP2000 (pórtico plano 1,10 × 1,45; balanço de tubo 0,566 × 0,609).
2. Cm (só AISC ASD 89): 1,0 no eixo em que as pontas da barra não têm momento (viga biapoiada comprimida: 1,07 ×
   1,24 com o 0,85 de antes); na API o SAP2000 usa o 0,85 sempre.
3. Tração + flexão (H2-1): a maior de fa/Ft + fb/máx(Fb; 0,60·Fy) e só a flexão com o Fb da FLT (viga tracionada
   com FLT: 0,562 × 0,555).
Valores do SAP2000 em bateria_sap_erros11.json (testes/bateria_sap_erros11.py)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_erros11 as B

SAP = json.loads(Path(__file__).with_name("bateria_sap_erros11.json").read_text(encoding="utf-8"))
# tubo retangular, L e 2L verificados pela ASD 89/API desde a erros-13 (nucleo/normas/asd89_formas.py)
SEM_ASD = ()
# U paramétrico na ASD 89: Fa do SAP2000 0,7 % menor (KL/r 65,0 × 63,8) — era a flambagem por flexo-torção do U, que
# o SAP2000 considera no K·L/r (asd89.klr_u, erros-12): 0,37 % → 0,03 %
# erros-13, pendentes: tubo 300×150 com tf 3 < tw 6 e as duas paredes esbeltas (box_mistos K4: S efetivo do SAP2000
# não reproduzido — ASD 89 1,0 % abaixo, API 3,1 % acima); L e 2L: o SAP2000 tem a estação do MEIO da barra (L/2)
# além dos nós da malha e o momento máximo do vão cai nela (0,3–0,5 %)
TOL = {("box_mistos", "AISC-ASD89"): 0.011, ("box_mistos", "API RP2A-WSD2014"): 0.032,
       ("trelica_l", "AISC-ASD89"): 0.003, ("trelica_l", "API RP2A-WSD2014"): 0.003,
       ("trelica_2l", "AISC-ASD89"): 0.005, ("trelica_2l", "API RP2A-WSD2014"): 0.005}


@pytest.mark.parametrize("nome", list(B.CASOS))
def test_k_dos_pilares_igual_ao_sap2000(nome):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.normas.fator_k import fatores_k
    from nucleo.projeto import Projeto
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(B.CASOS[nome](), Path(t) / "m.$2k"), Path(t) / "t")
        ks = {pj.sap.nome_barra(f): k for f, k in fatores_k(pj.sap).items()}
    for fr, (a, b) in SAP[nome]["k"].items():
        o = ks.get(fr, (1.0, 1.0))
        assert o[0] == pytest.approx(a, rel=1e-4) and o[1] == pytest.approx(b, rel=1e-4), (fr, o, (a, b))


@pytest.mark.parametrize("codigo", ["AISC-ASD89", "API RP2A-WSD2014"])
@pytest.mark.parametrize("nome", [n for n in B.CASOS if n not in SEM_ASD])
def test_razoes_iguais_ao_sap2000(tmp_path, nome, codigo):
    of = B.razoes(B.CASOS[nome](), tmp_path, codigo)
    dif, onde = B.pior(of, SAP[nome]["razoes"][codigo])
    assert dif < TOL.get((nome, codigo), 0.0005), f"{nome} {codigo}: {dif:.3%} na barra {onde}"


def test_k_abaco_casos_conhecidos():
    from nucleo.normas.fator_k import k_desloc
    assert k_desloc(1e-9, 1e9) == pytest.approx(2.0, rel=1e-6)          # engaste × livre
    assert k_desloc(1.0, 1.0) == pytest.approx(1.3173, rel=1e-4)        # ábaco do pórtico deslocável
    assert k_desloc(1e-9, 1e-9) == pytest.approx(1.0, rel=1e-6)


def test_aisc_360_nao_muda(tmp_path):
    """K só na ASD 89/API: na AISC 360-16 (análise direta, K = 1) as razões continuam as do SAP2000."""
    for nome in ("portico_plano", "balanco_pipe", "viga_biaxial_w"):
        of = B.razoes(B.CASOS[nome](), tmp_path / nome, "AISC 360-16")
        assert B.pior(of, SAP[nome]["razoes"]["AISC 360-16"])[0] < 1e-4


def test_lote_igual_a_norma_inteira(tmp_path):
    """O lote (nucleo.normas.lote) e a verificar_barra da ASD 89 dão a mesma razão com os Cm por eixo e a H2 nova."""
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.normas import NORMAS
    from nucleo.projeto import Projeto
    for nome in ("portico_espacial", "viga_biaxial_w", "portico_tubos"):
        m = B.CASOS[nome]()
        m.combos["C2"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [(p, -0.7) for p in m.padroes]}
        pj = Projeto.abrir(escrever_s2k(m, tmp_path / f"{nome}.$2k"), tmp_path / nome)
        com = pj.verificar_aisc("1a", motor="interno", norma="AISC ASD 1989", combos=["C1", "C2"])
        orig = NORMAS["AISC ASD 1989"]["lote"]
        try:
            NORMAS["AISC ASD 1989"]["lote"] = (None, None)
            sem = pj.verificar_aisc("1a", motor="interno", norma="AISC ASD 1989", combos=["C1", "C2"])
        finally:
            NORMAS["AISC ASD 1989"]["lote"] = orig
        for f in com:
            assert com[f]["razao"] == sem[f]["razao"] and com[f]["combo"] == sem[f]["combo"], (nome, f)
