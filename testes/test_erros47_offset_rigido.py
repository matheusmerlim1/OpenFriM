"""Regressão (erros-47): trecho rígido dos offsets de ponta (FRAME OFFSET ALONG LENGTH, nucleo/sap/offsets_barra)
contra o SAP2000 26.
- Rigidez: o trecho rígido tinha I = 30 × a maior barra e cedia — pórtico do erros-37 com rz 0,5/1 e liberação até
  0,2 % fora (reações M2, M3 das pontas), barra com carga distribuída e rz = 1 0,17 % (bateria_sap_erros47b "CQ") e
  distorção imposta 0,9 % ("CG"). Agora a rigidez do link rígido (× LINK_FATOR): ≤ 1e-5 (liberação 1,3e-4).
- Curvatura imposta (Curvature3, e o gradiente de temperatura que vai pelo mesmo caminho): o SAP2000 não a aplica no
  trecho rígido — reações 8 % (rz 0,5) e 18 % (rz 1) maiores antes ("CK"); axial, ΔT e Strain12 agem na barra toda."""
import json
import tempfile
from pathlib import Path

import pytest

from testes import bateria_sap_erros47b as B
from testes.test_erros46_sap import _confere

SAP = json.loads((Path(__file__).with_name("erros47b_sap.json")).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def of(tmp_path_factory):
    return B.resultados_of(tmp_path_factory.mktemp("e47b"), SAP["tabelas"])


@pytest.mark.parametrize("combo", B.COMBOS)
def test_offsets_com_deformacao_imposta_e_carga(of, combo):
    assert not of["avisos"], of["avisos"]
    _confere(of, combo, tol=5e-4, sap=SAP)                 # giros impressos com 3–4 algarismos


def test_portico_do_erros37_mais_justo():
    from testes.test_erro_offsets_barra_sap import SAP as S37, _arquivo, _of, diferencas
    for v, tol in (("off_rz05", 1e-5), ("off_rz1", 1e-5), ("off_rel", 5e-4)):
        with tempfile.TemporaryDirectory() as t:
            d = diferencas(_of(_arquivo(t, v), t), S37[v])
        for k in ("pontas.V2", "pontas.M3", "reacoes.F1", "reacoes.M2"):
            assert d[k][0] < tol, (v, k, d[k])
