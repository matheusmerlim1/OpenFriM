"""Rodada 26 de tempo: tensao_elementos (resumo de cada combinação na memória e figuras de tensão — 140× numa memória
de 70 combinações) juntava as propriedades da seção elemento a elemento num laço Python; agora por barra (np.unique)
e espalhadas por índice. Os mesmos números, bit a bit (conta antiga copiada aqui)."""
import tempfile

import numpy as np
import pytest

from nucleo import projeto_rodadas as PR
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _antigo(proj, rod, tipo="normal", passo=-1):
    F = np.asarray(rod.passos[passo].esforcos, float)
    barra = PR.barras_dos_elementos(proj, rod.combo)
    out = np.zeros(len(F))
    props, idx, linhas = {}, [], []
    for e, f in enumerate(barra[:len(F)]):
        b = proj.sap.barras.get(int(f))
        if b is None:
            continue
        nm = b["secao"]
        if nm not in props:
            props[nm] = PR._props_tensao(proj.sap.secoes[nm])
        idx.append(e)
        linhas.append(props[nm])
    idx = np.asarray(idx)
    A, S33, S22, Av2, Av3, J, t = (np.asarray(c, float) for c in zip(*linhas))
    val = np.zeros(len(idx))
    for o in (0, 6):
        P, V2, V3, T, M2, M3 = np.abs(F[idx, o:o + 6]).T
        ax = PR._div(P, A)
        fl = PR._div(M3, S33) + PR._div(M2, S22)
        if tipo == "axial":
            v = ax
        elif tipo == "flexao":
            v = fl
        elif tipo == "normal":
            v = ax + fl
        else:
            c2, c3 = PR._div(V2, Av2), PR._div(V3, Av3)
            tau = np.where(c3 > c2, c3, c2) + PR._div(T * t, J)
            v = np.sqrt(PR._quadrado(ax + fl) + 3 * PR._quadrado(tau))
        val = np.where(v > val, v, val)
    out[idx] = val
    return out


@pytest.fixture(scope="module")
def proj():
    p = Projeto.novo(tempfile.mkdtemp())
    p.sap = galpao(3, 8, n_combos=3, n_strength=1)
    p.atualizar()
    for c in ("C1", "C2"):
        p.rodar(c, "1a", "interno")
    return p


@pytest.mark.parametrize("tipo", sorted(PR.TENSOES))
def test_tensao_por_barra_igual_bit_a_bit(proj, tipo):
    for c in ("C1", "C2"):
        rod = proj.rodadas[(c, "1a")]
        a, b = _antigo(proj, rod, tipo), PR.tensao_elementos(proj, rod, tipo)
        assert np.array_equal(a, b) and a.max() > 0


def test_barra_que_saiu_do_modelo_fica_com_zero(proj):
    rod = proj.rodadas[("C1", "1a")]
    f = next(iter(proj.sap.barras))
    b = proj.sap.barras.pop(f)
    try:
        assert np.array_equal(_antigo(proj, rod, "von_mises"), PR.tensao_elementos(proj, rod, "von_mises"))
    finally:
        proj.sap.barras[f] = b
