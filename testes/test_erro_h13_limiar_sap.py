"""Erros-23: limiar da H1.3 (flexão "só no eixo forte") nos perfis I da AISC 360 igual ao SAP2000 26.

O programa usava a H1.3 (H1.3a/b, que tira o termo de Mry e troca a/2 por a(1,5 − 0,5a)) até Mry/Mcy < 0,05 — um
palpite do r24, medido só com Mry = 0. O SAP2000 26 usa a H1.3 só até Mry/Mcy = 0,001: viga W200X26.6 de 6 m com
5 kN de compressão e Mry/Mcy = 0,0009/0,0010 → "H1.3b,H1-2"; 0,0011 em diante → H1-1b, com Mrx de 4,5, 9 e 18 kN·m
(testes/bateria_sap_erros23.h13_limiar). Achado no pórtico espacial em 2ª ordem (vigas com Mry/Mcy ≈ 0,02: razão
3,5 % menor que a do SAP2000). Perfis U, tubos e cantoneiras não usam a H1.3 (galpão sem mudança)."""
import json
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros23_sap.json").read_text(encoding="utf-8"))


def _razoes(m, pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    pj = Projeto.abrir(escrever_s2k(m, Path(pasta) / "m.$2k", limpo=True), Path(pasta) / "p")
    rz = pj.verificar_aisc("1a", motor="interno", combos=["C1"])
    return ({pj.sap.nome_barra(f): float(v["razao"]) for f, v in rz.items()},
            {pj.sap.nome_barra(f): v["eq"] for f, v in rz.items()})


@pytest.mark.parametrize("chave, args", [("h13_limiar", ()),
                                         ("h13_fino", ((0.0009, 0.0011, 0.0012, 0.0013, 0.0014), (2.0, 1.0, 4.0)))])
def test_limiar_da_h13_igual_ao_sap(tmp_path, chave, args):
    from testes.bateria_sap_erros23 import h13_limiar
    rz, eq = _razoes(h13_limiar(*args), tmp_path)
    assert rz == pytest.approx(SAP[chave]["razoes"], rel=2e-5)
    for f, e in SAP[chave]["eq"].items():
        assert ("H1.3" in e) == ("H1.3" in eq[f]), (f, e, eq[f])


def test_constante_e_regra():
    from nucleo.normas import aisc_h1 as H
    assert H.MY_H13 == 0.001
    c = (1.0, 2.0e7, 2.0e7, 0.0, 4.0e7, 2.0e7, 1.0)          # Mc no plano (H1.3a) maior
    r0, eq0, _, _ = H.razao(-1000.0, 8.0e6, 0.0, 1.0e5, 1.0e5, 2.0e7, 1.0e7, c, 1.0)
    r1, eq1, _, _ = H.razao(-1000.0, 8.0e6, 2.0e4, 1.0e5, 1.0e5, 2.0e7, 1.0e7, c, 1.0)     # 0,002 > 0,001
    assert eq0.startswith("H1.3") and eq1 == "H1-1b" and r1 > r0
