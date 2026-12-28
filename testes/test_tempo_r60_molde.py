"""Tempo r60 (2): moldes da 2ª ordem (nucleo.molde_esparso) em matrizes grandes — a conferência "origens todas
distintas" sem np.unique (o de hash do numpy 2 levava ~1,6 s em 5 milhões de termos: o 1º molde do andaime de 11 mil
barras custava 7 s), a origem em int32 (metade da memória) e, acima do teto fixo de 4 milhões de termos, o molde
guardado quando cabe em 10 % do orçamento de memória. Os mesmos arrays (bit a bit) da operação do scipy e da 2ª
ordem sem molde."""
import numpy as np
import pytest
from scipy.sparse import random as sprandom

from nucleo import molde_esparso as ME
from nucleo import ordem_nos_cache as OC
from nucleo import paralelo as PA
from nucleo import solver_lote as SL
from nucleo import solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _antigo(A, operacao):
    """molde de antes da r60 (np.unique, origem int64)."""
    if not A.has_canonical_format:
        return None
    n = A.nnz
    marca = A.__class__((np.arange(1, n + 1, dtype=np.float64), A.indices, A.indptr), shape=A.shape)
    T = operacao(marca)
    origem = T.data.astype(np.int64) - 1
    if T.nnz > n or not np.array_equal(T.data, origem + 1.0) or origem.min(initial=0) < 0 or \
            np.unique(origem).size != T.nnz:
        return None
    return T.indptr.copy(), T.indices.copy(), origem, T.shape, T.__class__


def _arrays(M):
    return M.indptr.tobytes(), M.indices.tobytes(), M.data.tobytes(), M.shape, M.format


@pytest.fixture
def K():
    A = sprandom(400, 400, density=0.05, format="csr", random_state=3)
    return (A + A.T + sprandom(400, 400, density=0.0, format="csr")).tocsr()


OPS = {"sub": lambda M: M[np.arange(0, 400, 3)][:, np.arange(0, 400, 3)].tocsc(),
       "perm": lambda M: M[np.arange(399, -1, -1)][:, np.arange(399, -1, -1)].tocsc(),
       "repete": lambda M: M[[0, 0, 5, 5]].tocsr(),             # o mesmo termo duas vezes: sem molde
       "soma": lambda M: (M + M.T).tocsr()}                    # termos somados: sem molde


@pytest.mark.parametrize("nome", list(OPS))
def test_mesmo_molde_que_antes(K, nome):
    op = OPS[nome]
    a, b = _antigo(K, op), ME.molde(K, op)
    assert (a is None) == (b is None)
    if a is None:
        return
    assert b[2].dtype == np.int32 and np.array_equal(a[2], b[2])
    assert all(np.array_equal(x, y) for x, y in zip(a[:2], b[:2])) and a[3:] == b[3:]
    K2 = K.copy()
    K2.data = K2.data * 1.7 - 0.3
    assert _arrays(ME.aplicar(K2, b)) == _arrays(op(K2)) == _arrays(ME.aplicar(K2, a))


def test_origem_fora_da_matriz_sem_molde(K):
    assert ME.molde(K, lambda M: (M * 3.0).tocsr()) is None   # valores que não são posições


def test_acima_do_teto_pelo_orcamento(K, monkeypatch):
    m = ME.Moldes(max_termos=10)
    monkeypatch.setattr(PA, "orcamento_mb", lambda: 1e-6)
    assert not m.guardavel(K)
    monkeypatch.setattr(PA, "orcamento_mb", lambda: 1000.0)   # 10 % de 1 GB ÷ 24 B ≈ 4,4 milhões de termos
    assert m.guardavel(K)
    monkeypatch.setattr(PA, "orcamento_mb", lambda: (_ for _ in ()).throw(OSError("sem medida")))
    assert not m.guardavel(K)
    assert ME.Moldes(max_termos=10 ** 9).guardavel(K) and not ME.Moldes(guardar=0).guardavel(K)


def _resolver_2a(mod):
    SL.limpar()
    OC.limpar()
    ME.limpar()
    r = SR.resolver_2a(mod)
    return r.desloc.tobytes(), r.reacoes.tobytes(), r.esforcos.tobytes()


def test_2a_ordem_igual_com_e_sem_molde_grande(monkeypatch):
    mod, _ = montar_mastan(MG.andaime_grande(6, 2, 3, 1), "C1")
    for m in (OC._moldes, ME._sub):
        monkeypatch.setattr(m, "max_termos", 1)                 # a matriz passa do teto fixo
    usados = []
    orig = OC._moldes.achar
    monkeypatch.setattr(OC._moldes, "achar", lambda A, extra=b"": (lambda g: (usados.append(g is not None), g)[1])(
        orig(A, extra)))
    monkeypatch.setattr(ME, "_termos_memoria", lambda: 0.0)    # sem molde (só o teto fixo)
    sem = _resolver_2a(mod)
    assert not any(usados)
    monkeypatch.setattr(ME, "_termos_memoria", lambda: 1e12)   # com molde (cabe no orçamento)
    com = _resolver_2a(mod)
    assert any(usados) and com == sem
    SL.limpar()
    OC.limpar()
    ME.limpar()
