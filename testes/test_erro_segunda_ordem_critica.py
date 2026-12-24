"""Regressão (24/dez): a 2ª ordem do solver interno com a carga acima da crítica de flambagem (λ < 1) devolvia um
equilíbrio instável sem aviso (piperack pronto: λ = 0,35, deslocamento 5,5× o da 1ª ordem). Agora a inércia de
K + KG (pivôs negativos, nucleo/inercia) gera aviso na rodada, como o SAP2000 avisa autovalores negativos."""
import numpy as np
import pytest
import scipy.sparse as sp

from nucleo import inercia as IN
from nucleo import solver_rapido as SR
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes import bateria_sap_box as B


def _rodada(tmp_path, m, analise):
    tmp_path.mkdir(parents=True, exist_ok=True)
    pj = Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")
    return pj.rodar(pj.combos[0], analise, "interno")


def _sim(autovalores, semente=3):
    rng = np.random.default_rng(semente)
    Q, _ = np.linalg.qr(rng.normal(size=(len(autovalores),) * 2))
    return Q @ np.diag(autovalores) @ Q.T


@pytest.mark.parametrize("ev,neg", [((1.0, 2.0, 3.0, 4.0), 0), ((-1.0, 2.0, 3.0, 4.0), 1),
                                    ((-1.0, -2.0, 3.0, 4.0, 5.0), 2)])
def test_negativos_densa_e_esparsa(ev, neg):
    A = _sim(ev)
    assert IN.negativos_densa(A) == neg
    assert SR._lu_densa(A).negativos() == neg
    n = SR.lu_simetrica(sp.csc_matrix(A)).negativos()
    assert n in (neg, None)                    # None só se o SuperLU trocou linha fora da diagonal


def test_negativos_esparsa_rigidez_tipica():
    n = 50
    K = sp.diags([-np.ones(n - 1), 2.0 * np.ones(n), -np.ones(n - 1)], [-1, 0, 1]).tocsc()   # positiva
    assert SR.lu_simetrica(K).negativos() == 0
    G = (K - sp.identity(n) * 0.5).tocsc()     # autovalores 2 − 2cos(kπ/(n+1)) − 0,5: alguns negativos
    esperado = int((np.linalg.eigvalsh(G.toarray()) < 0).sum())
    assert esperado > 0 and SR.lu_simetrica(G).negativos() == esperado


def test_aviso_na_segunda_ordem_acima_da_critica(tmp_path):
    rf = _rodada(tmp_path / "f", B.biaxial_compressao(), "flamb")
    assert rf.modos[0][0] < 1.0                                       # λ = 0,84: a carga passa da crítica
    r2 = _rodada(tmp_path / "s", B.biaxial_compressao(), "2a")
    assert any("autovalor(es) negativo(s)" in a for a in r2.avisos)


def test_sem_aviso_abaixo_da_critica(tmp_path):
    r2 = _rodada(tmp_path, B.quadrado_compacto(), "2a")
    assert not any("autovalor" in a for a in r2.avisos)
    assert IN.aviso(0) == [] and "C9" in IN.aviso(2, "C9")[0]
