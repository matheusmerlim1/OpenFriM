"""Rodada 9 de tempo (23/dez): atalhos da montagem da malha conferidos bit a bit contra as contas de antes.
- mastan.para_mastan = SAP_PARA_MASTAN @ p (zeros com sinal incluídos);
- mastan._cortes: barra só com a grade (sem carga, pontual nem nó no meio) sem montar o conjunto ordenado;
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
from nucleo.sap import mastan as MS
from nucleo.sap.constantes import SAP_PARA_MASTAN
from nucleo.sap.mastan_cargas import malha
from testes import modelos_grandes as MG


def _bits(v):
    return np.asarray(v, float).tobytes()


def test_para_mastan_igual_ao_produto():
    vals = [0.0, -0.0, 2.5, -2.5, 1e-300, -7.0e12]
    for p in itertools.product(vals, repeat=3):
        a = np.array(p)
        assert _bits(MS.para_mastan(a)) == _bits(SAP_PARA_MASTAN @ a), p
        assert _bits(MS.para_mastan(list(p))) == _bits(SAP_PARA_MASTAN @ a), p


def _cortes_antes(b, f, L, trecho_max, cargas_barra, pontuais, internos, nas_barras):
    """O trecho de montar_mastan antes da rodada 9."""
    cortes = {0.0, L}
    nseg = 1 if b.get("cabo") else max(1, math.ceil(L / trecho_max))
    cortes |= {L * k / nseg for k in range(1, nseg)}
    for _, tr in cargas_barra.get(f, []):
        for a, c, _, _ in tr:
            cortes |= {a, c}
    for x, _ in pontuais.get(f, []):
        cortes.add(min(max(float(x), 0.0), L))
    meio = internos.get(f, [])
    xs_j = [x for x, _ in meio]
    meio = [(x, ("P", q)) for x, q in nas_barras.get(f, []) if all(abs(x - y) > 1e-3 for y in xs_j)] + meio
    for x, _ in meio:
        cortes = {c for c in cortes if abs(c - x) > 1e-3} | {x}
    cortes = sorted(c for c in cortes if -1e-9 <= c <= L + 1e-9)
    cortes = [c for k, c in enumerate(cortes) if k == 0 or c - cortes[k - 1] > 1e-6]
    return cortes, meio


def test_cortes_iguais():
    rng = np.random.default_rng(9)
    Ls = [1e-7, 5e-4, 1.0, 499.9, 500.0, 500.0000001, 1234.5, 3000.0, 2 ** 0.5 * 1000, 17999.3]
    Ls += list(rng.uniform(1, 20000, 60))
    casos = [({}, {}, {}, {}), ({1: [(None, [(0.0, 300.0, 1, 1), (250.0, 900.0, 1, 2)])]}, {}, {}, {}),
             ({}, {1: [(-5.0, None), (120.0, None)]}, {}, {}), ({}, {}, {1: [(250.0, 7), (250.0005, 8)]}, {}),
             ({}, {}, {1: [(400.0, 7)]}, {1: [(400.0002, (0, 0, 0)), (800.0, (1, 1, 1))]})]
    for L in Ls:
        for cabo in (False, True):
            for tmax in (500.0, 250.0, L / 7, L / 3e3):        # até ~3 mil trechos (L/1e-8 seria 1e8)
                for cg, pt, it, nb in casos:
                    b = {"cabo": True} if cabo else {}
                    novo = MS._cortes(b, 1, L, tmax, cg, pt, it, nb)
                    meio = novo.pop()
                    antes, meio_a = _cortes_antes(b, 1, L, tmax, cg, pt, it, nb)
                    assert _bits(novo) == _bits(antes) and len(novo) == len(antes), (L, cabo, tmax)
                    assert meio == meio_a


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
