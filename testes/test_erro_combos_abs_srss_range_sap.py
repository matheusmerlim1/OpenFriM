"""Erros-37: combinações Absolute Add, SRSS e Range marcadas para o aço não eram analisadas ("ficam só para gravar")
— o programa verificava só as lineares e a razão saía MENOR que a do SAP2000 26 (pórtico "casos" de
testes/bateria_sap_erros37 com ABS marcada: viga 0,7221 (C1) × SAP 0,8003). Agora entram pelos passos Max/Min da
envoltória (nucleo/normas/envoltoria_aco) com a regra de cada tipo sobre os casos somados (fator × resultado):
razões das três = SAP2000 a 1e-6 (pilar com Pr do passo Min e M3 do Max). Valores em erros37_sap.json."""
import json
import tempfile
from pathlib import Path

import pytest

SAP = json.loads(Path(__file__).with_name("erros37_sap.json").read_text(encoding="utf-8"))


def _razoes(marcar: str | None):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from testes.bateria_sap_erros37 import casos
    m = casos()
    if marcar:
        m.combos[marcar]["aco"] = "Strength"
    with tempfile.TemporaryDirectory() as t:
        pj = Projeto.abrir(str(escrever_s2k(m, Path(t) / "m.$2k")), Path(t) / "of")
        res = pj.verificar_aisc("1a", motor="interno")
        return pj, {pj.sap.nome_barra(f): (float(r["razao"]), r.get("combo")) for f, r in res.items()}


@pytest.mark.parametrize("combo", ["ABS", "SRSS", "RNG"])
def test_razoes_iguais_ao_sap(combo):
    _pj, of = _razoes(combo)
    for b, v in SAP[f"aco_{combo}"]["razoes"].items():
        assert abs(of[b][0] - v) < 2e-6, (combo, b, of[b], v)
    assert of["2"][1] == f"{combo} Min"                  # pilar: Pr do passo Min (compressão), M3 do Max


def test_sem_marcar_fica_como_antes_e_textos():
    from nucleo.normas.envoltoria_aco import do_passo, linhas_tabela, texto_passo
    pj, of = _razoes(None)
    assert {b: c for b, (_, c) in of.items()} == {"1": "C1", "2": "C1", "3": "C1"}
    assert abs(of["3"][0] - 0.722117) < 2e-6             # a C1 do SAP2000 (antes: também com ABS marcada)
    m = pj.sap
    m.combos["ABS"]["aco"] = "Strength"
    assert do_passo(m, "ABS Max") == ("ABS", "Max", ["CG", "CW"])
    assert "Absolute Add" in texto_passo(m, "ABS Min")
    assert ["ABS", "Absolute Add (passos Max e Min) de 1,2 × CG, 1 × CW"] in linhas_tabela(m, list(m.combos))
