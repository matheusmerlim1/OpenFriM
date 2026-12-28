"""Erros-40: AISC 360-16/22 do OpenFriM × Steel Frame Design do SAP2000 26 em seções e esforços pouco usados.

Balanços de testes/bateria_sap_erros40 (W, U, tubo retangular, cantoneira igual e desigual, dupla cantoneira, T) com
as razões do SAP2000 gravadas em erros40_sap.json. Cada variante prende um erro corrigido (antes → depois):
- a16/l16/a22: T — J e Cw recalculados pelo SAP2000 (pilar +0,30 % → 0); cantoneira desigual (eixos principais,
  βw, F10-2/F10-3 com Iz) 360-16 −2,6…+4,9 % e 360-22 −15 % (contra a segurança) → ≤ 0,15 %;
- ow16/owl22/owang16/owang22: sobrescritas em L e 2L — KLTB na compressão (+125 %), Cb da L ignorado no 360-16
  (6,8 %), XLLTB da 2L ignorado (11,5 %), K2 no Lb → 0;
- ang22: cantoneira igual curta no 360-22, teto My (−0,4 % → 0);
- pref_a/pref_l: Ω/φ das preferências (−7,2 % ASD, −11 % LRFD → 0);
- ow16 (AreaRatio): ruptura da área líquida Fu·An (−1,0 % → 0).
Tolerância 0,02 %; cantoneira desigual 0,15 % (βw do SAP2000 não reproduzido exatamente: resíduo medido ≤ 0,1 %).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes import bateria_sap_erros40 as B

SAP = json.loads((Path(__file__).with_name("erros40_sap.json")).read_text(encoding="utf-8"))
DESIGUAL = {"LD", "A1", "A2", "A3", "A4", "A5"}


def _modelo(var: str):
    if var.startswith("ang"):
        return (*B.modelo_angulos(), "ASD")
    if var.startswith("owang"):
        return (*B.modelo_ow_ang(), "ASD")
    return (*B.modelo(), B.VARIANTES[var][1])


def _razoes(var: str, tmp_path: Path) -> tuple[dict, dict]:
    ref = SAP[var]
    m, mapa, metodo = _modelo(var)
    cod = ref["norma"]
    if ref.get("sobrescritas"):
        m.sobrescritas_aco = {cod: {int(float(f)): v for f, v in ref["sobrescritas"].items()}}
    if ref.get("preferencias"):
        m.preferencias_aco = dict(ref["preferencias"])
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "p")
    r = pj.verificar_aisc("1a", motor="interno", norma=cod, metodo=metodo, combos=["C1"])
    return {pj.sap.nome_barra(f): x.get("razao") for f, x in r.items()}, mapa


@pytest.mark.parametrize("var", sorted(SAP))
def test_razoes_como_o_sap2000(var, tmp_path):
    of, mapa = _razoes(var, tmp_path)
    ruins = []
    for f, (sec, caso) in mapa.items():
        rs = SAP[var]["razoes"][str(f)][0]
        tol = 1.5e-3 if sec in DESIGUAL else 2e-4
        if not of.get(f) or abs(of[f] / rs - 1) > tol:
            ruins.append((f, sec, caso, rs, of.get(f)))
    assert not ruins, (var, ruins)


def test_fatores_das_preferencias():
    from nucleo.normas.aisc_fatores import _fator
    from nucleo.normas.sobrescritas import fatores_preferencias
    fat = fatores_preferencias(SAP["pref_a"]["preferencias"])
    assert dict(dict(fat)["ASD"])["b"] == 1.8 and "LRFD" not in dict(fat)
    assert _fator("ASD", None, fat)("b") == pytest.approx(1 / 1.8)
    assert _fator("ASD", None, ())("b") == pytest.approx(1 / 1.67)              # sem preferência: os da norma
    assert fatores_preferencias({"OmegaB": 1.67, "PhiB": 0.9}) == ()
