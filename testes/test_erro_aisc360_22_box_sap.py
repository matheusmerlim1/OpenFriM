"""Erros-11 (25/dez): tubo retangular (Box/Tube) pela AISC 360-22 como o SAP2000 26 ("AISC 360-22").

O programa usava na 360-22 as contas da 360-16; o SAP2000 26 muda duas coisas na 360-22:
1. Flexão (F7): mesa e alma NÃO compactas pela interpolação linear Mp − (Mp − Fy·S)(λ − λp)/(λr − λp) (F7-2 e F7-6
   da 360-22; λr = 1,49 na mesa e 5,70 na alma, × √(E/Fy)). Com a F7-2 da 360-16 (3,57·λ·√(Fy/E) − 4,0) o Mn do
   tubo 150 × 3,5 saía 4 % menor: razão 0,158 × 0,1515 (4,3 %) no box_mistos, 1,06 % no pórtico de tubo.
2. Torção (H3-6): só o MAIOR dos dois cortantes, (Pr/Pc + Mrx/Mcx + Mry/Mcy) + (máx(Vr2/Vc2; Vr3/Vc3) + Tr/Tc)²
   (a 360-16 soma os dois): razão 1,367 × 1,304 (4,8 %) no box_torcao_varias.
SAP2000 26, instância própria oculta, ASD (preferência 3 = 2,0), malha 500 mm: os 11 casos de bateria_sap_box
(erro_aisc360_22_box_sap.json) e os da bateria da erros-11 com tubo retangular (bateria_sap_erros11.json)."""
import json
from pathlib import Path

import pytest

from testes import bateria_sap_box as BX
from testes import bateria_sap_erros11 as B

SAP = json.loads(Path(__file__).with_name("erro_aisc360_22_box_sap.json").read_text(encoding="utf-8"))
SAP11 = json.loads(Path(__file__).with_name("bateria_sap_erros11.json").read_text(encoding="utf-8"))
COD = "AISC 360-22"


@pytest.mark.parametrize("nome", list(SAP))
def test_box_360_22_igual_ao_sap2000(tmp_path, nome):
    of = B.razoes(BX.CASOS[nome](), tmp_path, COD)
    dif, onde = B.pior(of, SAP[nome])
    assert dif < 0.0005, f"{nome}: {dif:.3%} na barra {onde}"


@pytest.mark.parametrize("nome", ["portico_tubo_ret", "balanco_tubo_ret", "box_mistos"])
def test_bateria_erros11_360_22(tmp_path, nome):
    of = B.razoes(B.CASOS[nome](), tmp_path, COD)
    dif, onde = B.pior(of, SAP11[nome]["razoes"][COD])
    assert dif < 0.0005, f"{nome}: {dif:.3%} na barra {onde}"


def test_360_16_nao_muda(tmp_path):
    """Na 360-16 continuam a F7-2/F7-5 dela e a soma dos dois cortantes na H3-6 (razões do SAP2000 "AISC 360-16")."""
    for nome in ("torcao_varias", "mistos"):
        of = B.razoes(BX.CASOS[nome](), tmp_path / nome, "AISC 360-16")
        box = json.loads(Path(__file__).with_name("bateria_sap_box.json").read_text(encoding="utf-8"))[nome]["ASD"]
        sap = {b: v["razao_pmm"] for b, v in box.items()}
        assert B.pior(of, sap)[0] < 0.0005, nome


def test_lote_igual_a_norma_inteira(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.normas import NORMAS
    from nucleo.projeto import Projeto
    m = BX.CASOS["torcao_varias"]()
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    com = pj.verificar_aisc("1a", motor="interno", norma=COD, metodo="ASD", combos=["C1"])
    orig = NORMAS[COD]["lote"]
    try:
        NORMAS[COD]["lote"] = (None, None)
        sem = pj.verificar_aisc("1a", motor="interno", norma=COD, metodo="ASD", combos=["C1"])
    finally:
        NORMAS[COD]["lote"] = orig
    for f in com:
        assert com[f]["razao"] == pytest.approx(sem[f]["razao"], rel=1e-9), f


def test_parcela_h3_6():
    from nucleo.normas.aisc_tubo_ret import parcela_detalhe
    d = {"Vr2": 1.0, "Vc2": 10.0, "Vr3": 2.0, "Vc3": 10.0, "Tr": 5.0, "Tc": 10.0}
    assert parcela_detalhe(d) == pytest.approx(0.8)
    assert parcela_detalhe(dict(d, Vmax=True)) == pytest.approx(0.7)
