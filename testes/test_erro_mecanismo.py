"""Regressão (24/dez): "Singular matrix" no solver interno com mecanismo SEM carga — pilar com a torção livre nas
duas pontas e só compressão (o SAP2000 resolve). O mecanismo é travado por mola com aviso (nucleo/mecanismos); com
carga no mecanismo, desde a erros-22, roda com o aviso de estrutura instável (como o SAP2000). O caso
"pilares_curtos" (mesmo apoio) não falhava porque o modelo é plano (barras e cargas no plano XZ): o solver trava os GDL fora do plano, entre eles a torção do pilar."""
import json
from pathlib import Path

import numpy as np
import pytest
import scipy.sparse as sp

from nucleo import mecanismos as MC
from nucleo import solver_rapido as SR
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from testes import bateria_sap_box as B

SAP = json.loads(Path(__file__).with_name("bateria_sap_box.json").read_text(encoding="utf-8"))
TOPO_LIVRE = (True, True, False, True, False, False)        # torção (RZ) livre no topo e na base (rótula)


def _projeto(tmp_path, m):
    return Projeto.abrir(escrever_s2k(m, tmp_path / "m.$2k"), tmp_path / "t")


def _mola_livre(n: int = 5) -> np.ndarray:
    """GDL 0…n−2: cadeia de molas presa no chão; GDL n−1 e n: duas massas ligadas só entre si (corpo rígido,
    nulidade 1)."""
    K = np.zeros((n + 1, n + 1))
    K[0, 0] = 3.0
    for i in range(n - 2):
        K[np.ix_([i, i + 1], [i, i + 1])] += [[2.0, -2.0], [-2.0, 2.0]]
    K[np.ix_([n - 1, n], [n - 1, n])] += [[1.0, -1.0], [-1.0, 1.0]]
    return K


def test_mistos_com_torcao_livre_resolve_igual_ao_sap2000(tmp_path):
    m = B.mistos()
    assert TOPO_LIVRE in m.restricoes.values()              # o modelo como no SAP2000 (sem o apoio extra de antes)
    pj = _projeto(tmp_path, m)
    rod = pj.rodar("C1", "1a", "interno")
    assert any(a.startswith("Mecanismo sem carga") and "RZ" in a for a in rod.avisos)
    res = pj.verificar_aisc("1a", motor="interno", combos=["C1"])
    of = {pj.sap.nome_barra(f): float(r["razao"]) for f, r in res.items() if r.get("razao") is not None}
    for f, x in SAP["mistos"]["ASD"].items():
        assert of[f] == pytest.approx(x["razao"], rel=5e-3), f


def test_carga_no_mecanismo_roda_com_aviso_como_o_sap(tmp_path):
    """Erros-22: era LinAlgError("Singular matrix") até a tela; o SAP2000 roda com "THE STRUCTURE IS UNSTABLE OR
    ILL-CONDITIONED", a carga do mecanismo fora dos esforços (testes/test_erro_mecanismo_sap.py)."""
    m = B.mistos()
    topo = next(j for j, r in m.restricoes.items() if r == TOPO_LIVRE)
    m.padroes["P"].nos.append((topo, np.array([0, 0, 0, 0, 0, 1000.0])))    # torção no pilar sem apoio à torção
    rod = _projeto(tmp_path, m).rodar("C1", "1a", "interno")
    assert any(a.startswith("Estrutura instável") and "RZ" in a for a in rod.avisos)
    assert not any(a.startswith("Mecanismo sem carga") for a in rod.avisos)


def test_pilares_curtos_sem_aviso(tmp_path):
    rod = _projeto(tmp_path, B.pilares_curtos()).rodar("C1", "1a", "interno")
    assert not any(a.startswith("Mecanismo") for a in rod.avisos)


@pytest.mark.parametrize("esparsa", [False, True])
def test_fatorar_trava_mecanismo_sem_carga(esparsa):
    K = _mola_livre()
    assert np.linalg.matrix_rank(K) == len(K) - 1
    livre = np.ones(len(K), bool)
    r = SR.fatorar(sp.csr_matrix(K) if esparsa else K, livre, esparsa)
    assert len(r.travados) == 1
    b = np.zeros(len(K))
    b[0] = 3.0                                              # só o trecho com apoio carregado
    x = r(b)
    assert np.allclose(K @ x, b, atol=1e-12)
    b2 = np.zeros(len(K))
    b2[-1] = 1.0                                            # carga no corpo rígido: singular de verdade
    assert r.empurrados == []
    x2 = r(b2)                                              # erros-22: roda (como o SAP2000) e marca o GDL
    assert np.all(np.isfinite(x2)) and r.empurrados == list(r.travados)


def test_matriz_boa_nao_passa_pelo_mecanismo():
    K = _mola_livre()
    K[-1, -1] += 5.0                                        # apoio no fim: sem mecanismo
    r = SR.fatorar(K, np.ones(len(K), bool), False)
    assert not hasattr(r, "travados")
    b = np.arange(len(K), dtype=float)
    assert np.allclose(r(b), np.linalg.solve(K, b))


def test_texto_do_aviso():
    nomes = {2: "J7"}
    a = MC.aviso([6 * 1 + 4, 6 * 9 + 0], lambda n: nomes.get(n, f"nó {n}"))
    assert len(a) == 1 and "J7 RZ" in a[0] and "nó 10 UX" in a[0]
