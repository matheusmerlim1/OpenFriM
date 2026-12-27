"""Rodada 47 de tempo — memória da estrutura em lote (nucleo/solver_lote.Estrutura) na 1ª análise: sem rótula a k
condensada é a própria kraw (a cópia só com rótulas), a kgl (12×12 global de cada barra) não fica guardada — só
monta a K — e a K não guarda o pedaço que sobra dos arrays da COO com repetidos (solver_lote.justa). Galpão
galpao(20, 20), 15 716 elementos e 84 mil GDL: estrutura +86 → +44 MB de memória privada, mesmos resultados (repr)."""
import numpy as np

from nucleo import solver as S
from nucleo import solver_lote as SL
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _rodar(mod):
    SL.limpar()
    r = S.resolver_1a_ordem(mod)
    return repr((r.desloc.tolist(), r.reacoes.tolist(), r.esforcos.tolist())), SL.estrutura(mod)


def test_mesmos_resultados_e_menos_arrays(monkeypatch):
    mod, _ = montar_mastan(MG.andaime_grande(3, 2, 2, 1), "C1")
    novo, est = _rodar(mod)
    assert est.ndof > SL.GDL_ESPARSO and "kgl" not in est.__dict__
    if not est.grupos:
        assert est.k is est.kraw
    assert est.K.data.base is None or est.K.data.base.nbytes == est.K.data.nbytes
    kgl = est.kgl                                                     # refeita quando pedida: a mesma de antes
    assert repr(kgl.tolist()) == repr(SL.girar(est.R, est.k).tolist())
    # como era: k sempre copiada, a K dos arrays da COO inteiros
    orig_init = SL.Estrutura.__init__

    def init_antes(self, m, rel):
        orig_init(self, m, rel)
        self.k = self.k.copy()
    monkeypatch.setattr(SL.Estrutura, "__init__", init_antes)
    monkeypatch.setattr(SL, "justa", lambda K: K)
    antes, _ = _rodar(mod)
    assert novo == antes
    SL.limpar()


def test_com_rotulas_a_kraw_nao_muda():
    mod, _ = montar_mastan(MG.andaime_grande(2, 2, 1, 1), "C1")
    rel = SL._liberados(mod)
    rel = [r if i % 7 else (5, 11) for i, r in enumerate(rel)]          # rótula de M3 nas duas pontas em 1/7
    est = SL.Estrutura(mod, rel)
    assert est.grupos and est.k is not est.kraw
    sem = SL.Estrutura(mod, [() for _ in rel])
    assert sem.k is sem.kraw and np.array_equal(est.kraw, sem.kraw)       # a kraw das rotuladas não foi mexida
    es = next(iter(est.grupos.values()))[0]
    assert not np.array_equal(est.k[es], est.kraw[es])


def test_justa_mesmos_valores():
    import scipy.sparse as sp
    i = np.array([0, 0, 1, 1, 2, 2, 0])
    j = np.array([0, 0, 1, 1, 2, 0, 0])
    v = np.array([1.0, 2.0, 0.0, -0.0, 3.0, 4.0, 5.0])
    K = sp.coo_matrix((v, (i, j)), shape=(3, 3)).tocsr()
    ref = (K.indptr.copy(), K.indices.copy(), K.data.copy())
    J = SL.justa(K)
    assert J is K and all(np.array_equal(a, b) for a, b in zip(ref, (J.indptr, J.indices, J.data)))
    assert J.data.base is None or J.data.base.nbytes == J.data.nbytes
