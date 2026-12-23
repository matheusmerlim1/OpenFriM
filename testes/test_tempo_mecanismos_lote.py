"""Conferência de mecanismo (nucleo/verificar_rigidez) com a rigidez em lote e a LU simétrica (rodada 5 de tempo,
23/dez): mesmo resultado que o caminho antigo (rigidez barra a barra + LU com pivoteamento) em modelos estáveis e
com mecanismo, no caminho denso (poucos GDL) e no esparso (iteração em subespaço); e não mais lento."""
import time

import numpy as np
from scipy.sparse.linalg import splu

from nucleo import modelador as M
from nucleo import modelos_prontos as MP
from nucleo import solver_montagem as SM
from nucleo import verificar_rigidez as VR
from nucleo.solver import _sem_rigidez, dados_barra
from testes import modelos_grandes as MG


def _rigidez_antiga(mod):
    ndof = 6 * len(mod.nos)
    if getattr(mod, "cascas", None) or getattr(mod, "restricoes_lin", None):
        return VR._rigidez(mod)
    blocos = []
    for b in mod.barras:
        k, _, T, _ = dados_barra(mod, b)
        blocos.append((np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj], T.T @ k @ T))
    K = SM._montar_esparsa(ndof, blocos, mod)
    livre = ~np.array([r for no in mod.nos for r in no.restricao], bool)
    livre &= ~_sem_rigidez(mod, K, livre)
    return K, livre


def _antigo(monkeypatch, m):
    with monkeypatch.context() as mp:
        mp.setattr(VR, "_rigidez", _rigidez_antiga)
        mp.setattr(VR, "_lu", lambda A: splu(A, permc_spec="MMD_AT_PLUS_A"))
        return VR._mecanismos(m)


def _modelos():
    p = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 1, "pavimentos": 2})
    yield "predio", p
    p2 = MP.gerar("predio", {"vaos_x": 2, "vaos_y": 1, "pavimentos": 2})
    for j in list(p2.restricoes):
        M.definir_apoio(p2, j, (False, False, True, False, False, False))      # só roletes em Z: desliza
    yield "predio-rotulas", p2
    a = MG.andaime_grande(4, 2, 3, 2)                                           # > 300 GDL: subespaço esparso
    yield "andaime", a
    b = MG.andaime_grande(4, 2, 3, 2)
    for j, r in list(b.restricoes.items()):
        b.restricoes[j] = (False, False, True) + tuple(r[3:])                    # só Z preso: desliza em X e Y
    yield "andaime-desliza", b


def test_mesmo_resultado_que_o_caminho_antigo(monkeypatch):
    vistos = []
    for nome, m in _modelos():
        novo, velho = VR._mecanismos(m), _antigo(monkeypatch, m)
        assert novo == velho, nome
        vistos.append(bool(novo))
    assert vistos == [False, True, False, True]


def test_rigidez_igual_a_barra_a_barra():
    m = MG.andaime_grande(4, 2, 3, 2, rotulas=True)
    mod, _ = VR._malha(m)
    K, livre = VR._rigidez(mod)
    K0, livre0 = _rigidez_antiga(mod)
    assert np.array_equal(livre, livre0)
    d = abs(K - K0).max()
    assert d <= 1e-12 * abs(K0).max()


def test_tempo_nao_piora():
    m = MG.andaime_grande(10, 4, 8, 2)
    mod, _ = VR._malha(m)
    t = time.perf_counter()
    _rigidez_antiga(mod)
    t_velho = time.perf_counter() - t
    t = time.perf_counter()
    VR._rigidez(mod)
    t_novo = time.perf_counter() - t
    assert t_novo <= max(1.5 * t_velho, 0.05), (t_novo, t_velho)
