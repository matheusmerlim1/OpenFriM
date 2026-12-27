"""Casca-3: ordem de eliminação MMD no grafo dos NÓS na 1ª ordem das cascas (ordem_nos.ordem(nos=)). Nas cascas os
GDL de translação, giro e giro normal têm padrões diferentes e os grupos por padrão não se formavam (MMD direto na
matriz). Com o corpo rígido por mestre-escravo o resultado não depende mais da ordem (era 3,7 % no galpão), e a
ordem pelos nós é mais rápida: galpão em cascas (270 mil GDL) fatoração 1,78 → 1,47 s, LU com 20 % menos termos,
deslocamentos iguais a 6e-9."""
import numpy as np


def _laje(n=24):
    from nucleo.modelo import Modelo, No
    mod, ids = Modelo(), {}
    for j in range(n + 1):
        for i in range(n + 1):
            ids[i, j] = len(mod.nos) + 1
            preso = i in (0, n) or j in (0, n)
            mod.nos.append(No(ids[i, j], 250.0 * i, 250.0 * j, 0.0, restricao=(preso,) * 6,
                              carga=(0, 0, -100.0, 0, 0, 0)))
    mod.cascas = [{"nos": [ids[i, j], ids[i + 1, j], ids[i + 1, j + 1], ids[i, j + 1]], "E": 2e5, "nu": 0.3, "t": 10.0,
                   "tipo": "casca", "area": 1} for j in range(n) for i in range(n)]
    return mod


def test_ordem_pelos_nos_quando_os_padroes_nao_agrupam():
    import scipy.sparse as sp
    from nucleo import ordem_nos as ON
    from nucleo.superlu_dono import splu
    n = (ON.MIN_GDL // 3 + 1) * 3
    rng = np.random.default_rng(1)
    B = sp.random(n, n, density=4.0 / n, random_state=rng)
    A = (B + B.T + sp.identity(n) * 10).tocsc()
    assert ON.ordem(A, splu) is None                           # cada coluna com padrão próprio
    p = ON.ordem(A, splu, np.arange(n) // 3)                   # 3 GDL por nó
    assert sorted(p.tolist()) == list(range(n))
    assert all(len({int(x) // 3 for x in p[k:k + 3]}) == 1 for k in range(0, n, 3))     # nó inteiro junto


def test_primeira_ordem_das_cascas_usa_os_nos_e_nao_depende_da_ordem(monkeypatch):
    from nucleo import solver_casca_cache as CC, solver_montagem as SM, solver_rapido as SR
    nos = []
    orig = SR.fator_simetrico
    monkeypatch.setattr(SR, "fator_simetrico", lambda A, n=None: nos.append(n) or orig(A, n))
    CC.limpar()
    r1 = SM.resolver_1a(_laje())
    assert nos and nos[-1] is not None
    CC.limpar()
    monkeypatch.setattr(SR, "ORDEM_NOS", False)                # MMD direto na matriz
    r2 = SM.resolver_1a(_laje())
    CC.limpar()
    assert np.abs(r1.desloc - r2.desloc).max() <= 1e-8 * np.abs(r2.desloc).max()
