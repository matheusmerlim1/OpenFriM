"""Rodada 9 de tempo (23/dez): atalhos da malha conferidos bit a bit contra as contas de antes (nucleo/sap/mastan.py
fica como estava: a subdivisão das barras está sendo mudada noutro ramo).
- solver_lote._liberados: ponta rígida sem o laço dos GDL;
- malha_leve._bloco: entradas com o mesmo nº de trechos num array só;
- malha_leve.cargas_distribuidas: campo sem carga (Δw de quase toda combinação) guardado no preparo do molde."""
import itertools
import math

import numpy as np
import pytest

from nucleo import solver_lote as SL
from nucleo.modelo import Barra, Ligacao
from nucleo.sap import malha_leve as ML
from nucleo.sap.mastan_cargas import malha
from testes import modelos_grandes as MG


def _bits(v):
    return np.asarray(v, float).tobytes()


def _liberados_antes(mod, molas=False):
    out = []
    for b in mod.barras:
        rel = []
        for base, lig in ((0, b.lig_i), (6, b.lig_j)):
            for gdl, k in ((5, lig.kz), (4, lig.ky)):
                if k == 0:
                    rel.append(base + gdl)
                elif math.isfinite(k) and molas:
                    rel.append((base + gdl, float(k)))
        out.append(tuple(rel))
    return out


def test_liberados_iguais():
    class _M:
        barras = []
    ligs = [Ligacao(), Ligacao(kz=0.0), Ligacao(ky=0.0), Ligacao(kz=0.0, ky=0.0), Ligacao(kz=5e6),
            Ligacao(kz=np.float64(np.inf), ky=0.0), Ligacao(kz=float("nan"))]
    _M.barras = [Barra(k + 1, 1, 2, 1, 1, lig_i=a, lig_j=b) for k, (a, b) in enumerate(itertools.product(ligs, ligs))]
    assert SL._liberados(_M, molas=True) == _liberados_antes(_M, molas=True)

    def mola(lg):
        return any(math.isfinite(k) and k != 0 for k in (lg.kz, lg.ky))
    _M.barras = [b for b in _M.barras if not (mola(b.lig_i) or mola(b.lig_j))]   # sem molas=True: mola é erro
    assert SL._liberados(_M) == _liberados_antes(_M)
    _M.barras = [Barra(1, 1, 2, 1, 1, lig_j=Ligacao(kz=5e6))]
    with pytest.raises(NotImplementedError):
        SL._liberados(_M)


def _bloco_antes(entradas):
    sl = np.array([e[0] for e in entradas], int)
    D = np.array([e[2] for e in entradas], float).reshape(-1, 3)
    T = max(max((len(e[3]) for e in entradas), default=0), 1)
    tra = np.zeros((len(entradas), T, 4))
    nt = np.array([len(e[3]) for e in entradas], int)
    for k, e in enumerate(entradas):
        if e[3]:
            tra[k, :len(e[3])] = e[3]
    return sl, D, tra, nt


@pytest.mark.parametrize("trechos", [[[(0.0, 2.0, -0.0, 3)]] * 4, [[]] * 3,
                                     [[(0.0, 1.0, 1, 1), (1.0, 2.0, 2, np.float64(2.5))]] * 2,
                                     [[(0.0, 1.0, 1, 1)], [], [(0.0, 1.0, 1, 1), (1.0, 2.0, 2, 2)]]])
def test_bloco_igual(trechos):
    ent = [(k, 0, np.array([0.0, -0.0, -1.0]), tr) for k, tr in enumerate(trechos)]
    for a, b in zip(ML._bloco(ent), _bloco_antes(ent)):
        assert a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


@pytest.mark.parametrize("fab", [lambda: MG.andaime_grande(3, 1, 2, 3), lambda: MG.andaime_solto(3, 1, 2, 3),
                                 lambda: MG.portico(3)])
def test_campo_sem_carga_guardado(fab):
    m = fab()
    moldes, cache = [], {}
    for combo in m.combos:
        malha(m, combo, moldes, leve=True, cache=cache)
    for _, _, molde in moldes:
        pr = ML.preparo(molde)
        for est in (None, ML.estrutura_cg(pr, {"barra": {}})):
            for campo in ("media", "var"):
                pr.pop("_sem_carga", None)
                conta = ML.cargas_distribuidas(pr, est, np.ones(1), campo, _conta=True)
                for _ in range(2):                       # 1ª: calcula e guarda; 2ª: do preparo (cópia)
                    w = ML.cargas_distribuidas(pr, est, np.ones(1), campo)
                    assert w.tobytes() == conta.tobytes()
                    w[:] = 7.0                          # a cópia devolvida não muda a guardada
        cg_leve = {"nodais": {}, "recalques": {}, "barra": {}, "deformacoes": {}, "pontuais": {}}
        ml = ML.MalhaLeve(molde, cg_leve, dict(molde["mapa"]), "t")
        assert not ml.dw.any() and not ml.w[ML.preparo(molde)["el"]].any()


def _resultantes_antes(m, p):
    """resultantes_padrao antes da rodada 9 (distribuídas e pontuais uma a uma)."""
    from nucleo.memoria_calculo import calculos as CA
    pad = m.padroes[p]
    F = np.zeros(3)
    if pad.peso_proprio and m.barras:
        F[2] = CA._peso_proprio(m, pad.peso_proprio, F[2])
    if pad.nos:
        F = CA._soma_em_ordem(F, pad.nos)
    for c in pad.barras:
        for a, b, qa, qb in c.trechos:
            F += np.asarray(c.direcao, float) * (b - a) * (qa + qb) / 2
    for c in pad.pontos:
        F += np.asarray(c.direcao, float) * float(c.P)
    return F / 1e3


def test_resultantes_iguais_bit_a_bit():
    from nucleo import modelador as M
    from nucleo.memoria_calculo.calculos import resultantes_padrao
    m = MG.portico(3)
    M.carga_distribuida(m, "Q", 1, "Gravity", 2.0, 7.0, a=300.0, b=2700.0)
    M.carga_distribuida(m, "Q", 1, "Gravity", -1.0, 1.0, a=100.0, b=900.0)
    M.carga_distribuida(m, "H", 3, "X", -1.0, 4.0)
    M.carga_distribuida(m, "H", 1, "X", 0.1, 0.7, a=1000.0 / 3, b=2000.0)
    for p in m.padroes:
        assert resultantes_padrao(m, p).tobytes() == _resultantes_antes(m, p).tobytes(), p


def test_soma_produtos_igual_ao_laco():
    from nucleo.memoria_calculo.calculos import _soma_produtos
    rng = np.random.default_rng(3)
    dirs = [tuple(v) for v in rng.normal(size=(200, 3))] + [(0.0, -0.0, -1.0), (0, 0, 1)]
    e1, e2 = list(rng.normal(size=202) * 1e3), [int(x) for x in rng.integers(-5, 5, 202)]
    F = np.array([0.0, -0.0, 1e-3])
    antes = F.copy()
    for d, a, b in zip(dirs, e1, e2):
        antes += np.asarray(d, float) * a * b / 2
    assert _soma_produtos(F, dirs, e1, e2, 2).tobytes() == antes.tobytes()
    irreg = [(1.0, 0.0, 0.0), (0.0, 1.0)]                 # direção irregular: o laço de antes (erro de forma igual)
    with pytest.raises(ValueError):
        _soma_produtos(F, irreg, [1.0, 2.0])
