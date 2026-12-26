"""Erros-21: casos que faltava comparar com o SAP2000 26 e que JÁ batiam (registro, sem correção).

1. Tubo retangular e caixão (mesa ≠ alma) em balanço com axial, flexão biaxial e torção juntos: reações,
   deslocamentos, esforços, Pc, Mc nos dois eixos, Vn/Ω e razão (H1-1b / H3-6) iguais na AISC 360-16 ASD e LRFD.
   (O Cb do caixão aparecia 1 no programa e 1,67–3 no SAP2000 — igual desde a erros-22: test_erro_cb_caixao_sap.)
2. Barras inclinadas com carga distribuída em X global (vento), projetada (Grav/X/Y/Z Proj), nos eixos locais 1/2/3
   (trapezoidal parcial) e pontual local: o .$2k escrito como o SAP2000 grava (bateria_sap_erros21.inclinada_s2k)
   dá reações, deslocamentos e esforços iguais. O SAP2000 26 grava a direção projetada como "Grav Proj"/"X Proj".
Valores em erros21_sap.json."""
import json
import tempfile
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros21_sap.json").read_text(encoding="utf-8"))


def _of_s2k(arq, pasta):
    from testes.usuarios.sap_comparar import resultados_of
    return resultados_of(arq, pasta, so=["C1"])


def test_caixao_analise_igual_ao_sap():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros21 import caixao
    with tempfile.TemporaryDirectory() as t:
        d = diferencas(_of_s2k(escrever_s2k(caixao(), Path(t) / "m.$2k", limpo=True), t), SAP["caixao"])
    assert d and max(v for v, _ in d.values()) < 1e-3, d


@pytest.mark.parametrize("metodo", ["ASD", "LRFD"])
def test_caixao_biaxial_torcao_igual_ao_sap(metodo):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros21 import caixao
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(escrever_s2k(caixao(), Path(t) / "m.$2k", limpo=True), Path(t) / "p")
        res = pj.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo=metodo, combos=["C1"])
        of = {pj.sap.nome_barra(f): r for f, r in res.items()}
    for fr, s in SAP["projeto"][f"caixao|{metodo}"].items():
        d = of[fr]["detalhes"]
        assert abs(d["Pc"]) == pytest.approx(s["PcComp"], rel=2e-4), fr
        assert d["Mcx"] == pytest.approx(s["McMajor"], rel=2e-4), fr
        assert d["Mcy"] == pytest.approx(s["McMinor"], rel=2e-4), fr
        assert d["Vc2"] == pytest.approx(s["Vc2"], rel=2e-4), fr
        assert d["Vc3"] == pytest.approx(s["Vc3"], rel=2e-4), fr
        assert of[fr]["razao"] == pytest.approx(s["TotalRatio"], abs=2e-4), fr
        assert of[fr]["eq"] in s["Equation"], fr


def test_cargas_em_barra_inclinada_iguais_ao_sap():
    from testes.bateria_sap_erros21 import inclinada_s2k
    with tempfile.TemporaryDirectory() as t:
        d = diferencas(_of_s2k(inclinada_s2k(t), t), SAP["inclinada"])
    assert d and max(v for v, _ in d.values()) < 1e-3, d


def test_validar_recusa_valor_com_espaco_sem_aspas(tmp_path):
    """O runner do SAP2000 recusa 'Dir=Gravity Projected' sem aspas (o leitor do programa leria só 'Gravity')."""
    from testes.bateria_sap_erros21 import inclinada_s2k
    from testes.sap_rodar_norma import validar
    arq = inclinada_s2k(tmp_path)
    assert validar(arq)["erros"] == []
    arq.write_text(arq.read_text(encoding="utf-8").replace('Dir="Grav', "Dir=Grav"), encoding="utf-8")
    assert any("fora de Campo=valor" in e for e in validar(arq)["erros"])
