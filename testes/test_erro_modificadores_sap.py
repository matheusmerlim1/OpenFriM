"""Erros-24: modificadores de propriedade da barra em conjunto (WMod no peso próprio, I2Mod, I3Mod, JMod, AMod,
A2Mod/A3Mod, MMod) × SAP2000 26 — reações, deslocamentos, esforços de ponta e λ da flambagem iguais (nada a
corrigir). Modelo testes/bateria_sap_erros24.modificadores; valores em erros24_sap.json "modificadores"."""
import json
import tempfile
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas

SAP = json.loads(Path(__file__).with_name("erros24_sap.json").read_text(encoding="utf-8"))["modificadores"]


def test_modificadores_iguais_ao_sap():
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros24 import modificadores
    from testes.usuarios.sap_comparar import resultados_of
    with tempfile.TemporaryDirectory() as t:
        of = resultados_of(escrever_s2k(modificadores(), Path(t) / "m.$2k", limpo=True), t, so=["C1"])
    fix = {k: {n.split("|")[-1]: v for n, v in of[k].items()} for k in ("reacoes", "desloc", "pontas")}
    d = diferencas(fix, {k: SAP[k] for k in ("reacoes", "desloc", "pontas")})
    assert d and max(v for v, _ in d.values()) < 1e-3, d
    lam = of["lambda"]["C1"] if isinstance(of["lambda"], dict) else of["lambda"]
    assert list(lam[:3]) == pytest.approx(SAP["lambda"][:3], rel=1e-5)          # o programa guarda 3 modos
