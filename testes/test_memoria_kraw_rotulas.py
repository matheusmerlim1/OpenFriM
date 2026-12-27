"""Memória r51: na Estrutura com rótulas (k condensada é outra matriz) a kraw — a rigidez local antes das rótulas,
que só serve para as referências da diagonal na montagem — não fica guardada: est.kraw a refaz igual quando pedida
(1 152 B por elemento; andaime de ~80 mil elementos: 94 MB). Sem rótula a k continua sendo a própria kraw. K,
referências e resultados iguais byte a byte aos de antes (kraw guardada)."""
import numpy as np

from nucleo import solver_lote as SL, solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _malha(rotulas):
    m = MG.andaime_grande(3, 1, 3, 2, rotulas=rotulas)
    return montar_mastan(m, next(iter(m.combos)))[0]


def test_com_rotulas_kraw_refeita_igual(monkeypatch):
    mod = _malha(True)
    rel = SL._liberados(mod)
    est = SL.Estrutura(mod, rel)
    assert est.grupos and est._kraw is None
    guardada = []
    orig = SL.Estrutura._k_local
    monkeypatch.setattr(SL.Estrutura, "_k_local", lambda self: guardada.append(1) or orig(self))
    k1 = est.kraw
    assert guardada == [1] and k1.tobytes() == est._k_local().tobytes()
    monkeypatch.setattr(SL.Estrutura, "_k_local", orig)
    assert est.ref.tobytes() == est._referencia(mod).tobytes()
    assert not np.array_equal(est.k, k1)                               # k condensada ≠ kraw


def test_sem_rotulas_k_e_a_kraw():
    est = SL.Estrutura(_malha(False), SL._liberados(_malha(False)))
    assert est._kraw is not None and est.k is est.kraw and est.kraw is est.kraw


def test_resultados_iguais_com_kraw_guardada(monkeypatch):
    mod = _malha(True)
    SL.limpar()
    novo = SR.resolver_1a(mod)
    SL.limpar()
    orig = SL.Estrutura.__init__

    def guardando(self, *a, **k):                                      # como antes: a kraw fica
        orig(self, *a, **k)
        self._kraw = self._k_local()
    monkeypatch.setattr(SL.Estrutura, "__init__", guardando)
    velho = SR.resolver_1a(mod)
    SL.limpar()
    assert novo.desloc.tobytes() == velho.desloc.tobytes()
    assert np.asarray(novo.esforcos).tobytes() == np.asarray(velho.esforcos).tobytes()


def test_k_com_indices_int32_igual_a_de_antes():
    """r51: os índices da COO já em int32 (o tipo que o scipy escolhia, convertendo os int64): a K é a mesma."""
    from scipy.sparse import coo_matrix
    for rot in (True, False):
        mod = _malha(rot)
        est = SL.Estrutura(mod, SL._liberados(mod))
        d, kgl = est.dofs, SL.girar(est.R, est.k)                      # dofs em int64, como antes
        antes = SL.justa(coo_matrix((kgl.ravel(), (np.repeat(d, 12, axis=1).ravel(), np.tile(d, (1, 12)).ravel())),
                                    shape=(est.ndof, est.ndof)).tocsr())
        K = est._esparsa(kgl)
        for nome in ("data", "indices", "indptr"):
            a, b = getattr(K, nome), getattr(antes, nome)
            assert a.dtype == b.dtype and a.tobytes() == b.tobytes()
