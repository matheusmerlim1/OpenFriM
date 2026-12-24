"""Regressão (24/dez): cantoneira simples na opção "NBR 8800 + NBR 14762" dava razão infinita (NÃO ATENDE em toda
treliça de cantoneira): nucleo/normas/nbr8800 não tem cantoneira e dividia por MRd = 0. Agora o lado da NBR 8800
vai pelas contas do perfil composto (laminado, paredes pelo Anexo F) e Z ausente (0) sai das abas de canto vivo."""
import math
import warnings

import pytest

from nucleo.normas import composto as C
from nucleo.normas import nbr14762 as N
from nucleo.normas.aisc360_16 import Secao
from testes import bateria_sap_modelos as A

EST = {"C1": [{"x": x, "P": -20000.0, "V2": 100.0, "V3": 0.0, "T": 0.0, "M2": 2.0e4, "M3": 1.0e5 * (1 + x / 1000)}
              for x in (0.0, 500.0, 1000.0)]}


def _sec():
    return Secao.do_sap(A.cantoneira("L", 63.5, 63.5, 6.35))


def test_cantoneira_nas_duas_normas_da_razao_finita():
    sec = _sec()
    assert sec.Zx == 0.0 and sec.Zy == 0.0                          # como vem do SAP2000
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)              # nada de divisão por zero
        r = N.verificar_ambas(sec, 200000.0, 0.3, 250.0, 1000.0, EST, "Normais (γa1 = 1,10)")
    rz = r.detalhes["razoes_normas"]
    assert all(math.isfinite(v) and 0 < v < 5 for v in rz.values())
    assert r.razao == pytest.approx(max(rz.values()))
    s14 = N.verificar_barra(sec, 200000.0, 0.3, 250.0, 1000.0, EST, "Normais (γa1 = 1,10)")
    assert rz[C.N14762] == pytest.approx(s14.razao)


def test_z_das_abas_de_canto_vivo():
    s = N._cantoneira_8800(_sec())
    t, b = 6.35, 63.5
    # cantoneira de abas iguais: a linha neutra plástica corta a aba paralela ao eixo (A/2 abaixo dela)
    A_ = 2 * b * t - t * t
    yp = A_ / 2 / b                                                 # dentro da aba de baixo (yp < t)
    assert yp < t
    z = b * yp ** 2 / 2 + b * (t - yp) ** 2 / 2 + t * (b - t) * ((t + b) / 2 - yp)
    assert s.Zx == pytest.approx(z, rel=1e-9) and s.Zy == pytest.approx(z, rel=1e-9)
    assert s.composto["formado_frio"] is False


def test_trelica_de_cantoneira_pelo_programa(tmp_path):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    m = A.CASOS["trelica_l_1"]()
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    res = pj.verificar_aisc("1a", motor="interno", norma="NBR 8800 + NBR 14762")
    assert res and all(math.isfinite(float(r["razao"])) for r in res.values())
