"""Rodada 48 de tempo/organização: nucleo/solver_lote (400 linhas) dividido por assunto — as matrizes de cada barra
(eixos, k_local, centro_cisalhamento, acoplamento_sap, kg_timoshenko, kg_local, girar) foram para
nucleo/solver_lote_elem, sem mudança. O solver_lote as reexporta: quem usa solver_lote.k_local etc. recebe a MESMA
função, e a Estrutura monta a mesma rigidez (bit a bit)."""
from pathlib import Path

import numpy as np

from nucleo import solver_lote as SL
from nucleo import solver_lote_elem as SE

NOMES = ("eixos", "k_local", "centro_cisalhamento", "acoplamento_sap", "kg_timoshenko", "kg_local", "girar")


def test_reexportadas_sao_as_mesmas():
    for nome in NOMES:
        assert getattr(SL, nome) is getattr(SE, nome), nome
        assert nome in SL.__all__


def test_arquivos_com_folga():
    raiz = Path(__file__).resolve().parent.parent / "nucleo"
    for arq in ("solver_lote.py", "solver_lote_elem.py"):
        assert len((raiz / arq).read_text(encoding="utf-8").splitlines()) < 390, arq


def test_mesma_rigidez_que_a_conta_direta():
    rng = np.random.default_rng(48)
    m = 7
    xi, xj = rng.normal(size=(m, 3)), rng.normal(size=(m, 3))
    beta = rng.uniform(-1, 1, m)
    E, G = np.full(m, 2e5), np.full(m, 7.7e4)
    A, Iz, Iy, J = (rng.uniform(1, 3, m) * f for f in (1e3, 1e6, 5e5, 1e4))
    L = np.linalg.norm(xj - xi, axis=1)
    R = SE.eixos(xi, xj, beta)
    k = SE.k_local(E, G, A, Iz, Iy, J, L, A / 2, A / 3, 5.0, -3.0, 1.1)
    kg = SL.girar(R, k)
    T = np.zeros((m, 12, 12))
    for b in range(4):
        T[:, 3 * b:3 * b + 3, 3 * b:3 * b + 3] = R
    assert np.allclose(kg, np.swapaxes(T, 1, 2) @ k @ T, rtol=1e-12, atol=1e-6)
    assert np.allclose(k, np.swapaxes(k, 1, 2))
