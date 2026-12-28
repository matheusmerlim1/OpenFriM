"""Erros-39: temperatura uniforme e deformação axial (Strain11) das barras com padrão de nós (Joint Pattern). Antes
ficavam fora com aviso (o pórtico sem a carga). Medido no SAP2000 26 (bateria_sap_erros39 "temp_jp"/"def_jp":
pórtico plano, ΔT 30 °C / 5e-4 × padrão 1; 0,5; 2; 3 nos nós): o valor varia linearmente entre os nós e as juntas
do modelo só sentem o alongamento total — α·ΔT·(média dos dois nós) por barra (temperatura_sap.fator_padrao).
Reações, deslocamentos e esforços nas pontas a 1e-4 (giros a 1e-3: 6 casas do SAP2000)."""
import json
import tempfile
from pathlib import Path

import pytest

from testes.bateria_sap_util import diferencas
from testes.test_erro_momento_barra_sap import _of

SAP = json.loads(Path(__file__).with_name("erros39_sap.json").read_text(encoding="utf-8"))


def s2k(pasta, nome) -> Path:
    from nucleo.edicao.exportar_sap import escrever_s2k
    from testes.bateria_sap_erros37 import _trocar_tabelas
    from testes.bateria_sap_erros39 import portico_jp
    tb = {k: v for k, v in SAP[nome]["tabelas"].items() if v}
    tb["JOINT PATTERN DEFINITIONS"] = [{"Pattern": "JP1"}]
    return _trocar_tabelas(escrever_s2k(portico_jp(), Path(pasta) / f"{nome}.$2k", limpo=True), tb)


@pytest.mark.parametrize("nome", ["temp_jp", "def_jp"])
def test_igual_ao_sap(nome):
    with tempfile.TemporaryDirectory() as t:
        of = _of(s2k(t, nome), t)
    assert not any("pattern" in a for a in of["avisos"]), of["avisos"]
    d = diferencas(of, SAP[nome])
    assert d
    for k, (v, onde) in d.items():
        assert v < (1e-3 if k.startswith("desloc.R") else 1e-4), (k, v, onde)


def test_fator_padrao():
    from nucleo.sap.temperatura_sap import fator_padrao
    from testes.bateria_sap_erros39 import portico_jp
    m = portico_jp()
    f = next(iter(m.barras))
    b = m.barras[f]
    jp = {"JP1": {b["i"]: 1.0, b["j"]: 2.0}}
    assert fator_padrao(m, jp, f, {"JtPattern": "JP1"}) == 1.5
    assert fator_padrao(m, jp, f, {"JtPattern": "None"}) == 1.0
    assert fator_padrao(m, jp, f, {"JtPattern": "OUTRO"}) == 0.0
