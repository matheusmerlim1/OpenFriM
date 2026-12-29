"""Regressão (erros-48): atualizar com o documento relido (nucleo/origem_atualizar) vira para o sentido do modelo as
barras que o documento traz com I↔J trocados, mas só levava as DISTÂNCIAS das cargas: o gradiente (a3), a distorção
(γ12), a variação a(j) − a(i) e o giro do ângulo ficavam nos eixos locais do documento — outra deformação imposta
(as reações mudavam de sinal/valor). Agora vão pelos vetores globais: as reações do documento ficam as mesmas."""
import copy
import json
from pathlib import Path

import numpy as np
import pytest

from testes import bateria_sap_erros46 as B46
from testes import bateria_sap_erros47 as B47
from testes.test_erros47_curvatura_jp import _forcas

DADOS = Path(__file__).parent


def _virado(doc, padrao):
    """O modelo do usuário: as mesmas barras com I↔J trocados (ângulo −θ: a mesma seção) e sem o padrão."""
    v = copy.deepcopy(doc)
    for b in v.barras.values():
        b["i"], b["j"] = b["j"], b["i"]
        if b.get("ang"):
            b["ang"] = -b["ang"]
    v.padroes.pop(padrao)
    return v


@pytest.mark.parametrize("bat,padrao,combo,json_", [(B46, "S", "CS", "erros46_sap.json"),
                                                    (B47, "SJ", "CSJ", "erros47_sap.json")])
def test_deformacoes_locais_seguem_a_barra_virada(tmp_path, bat, padrao, combo, json_):
    from nucleo import origem_atualizar as OA
    from nucleo.conversor_sap import ler_sap
    tab = json.loads((DADOS / json_).read_text(encoding="utf-8"))["tabelas"]
    doc = ler_sap(bat.s2k(tmp_path, tab))
    p = doc.padroes[padrao]
    assert p.distorcoes and (p.curvaturas or p.curvaturas_var)
    ref = _forcas(doc, combo)
    novo = copy.deepcopy(doc)
    OA.atualizar(_virado(doc, padrao), novo)
    assert all(novo.barras[f]["i"] == doc.barras[f]["j"] for f in doc.barras)      # viradas para o modelo
    r = _forcas(novo, combo)
    for j, v in ref.items():
        esc = max(1.0, max(abs(x) for x in v))
        assert np.allclose(r[j], v, rtol=1e-6, atol=1e-6 * esc), (j, r[j], v)
