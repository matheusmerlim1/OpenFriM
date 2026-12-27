"""Tempo r56: memória da 1ª ordem em CASCAS (galpão sintético convertido: 129–142 mil cascas, ~800 mil GDL, não cabia
em 1/3 da RAM). A K das cascas vai direto à CSR (solver_casca_cache._csr_quads: sem as triplas I, J, V, as k em
blocos), com data/indices justos (_justa), a das cascas grande não fica guardada quando o molde guarda o sistema
(guardar=None) e ‖A‖∞ sai antes da LU (solver_rapido.fator_simetrico). Tudo bit a bit o de antes."""
import numpy as np
from scipy.sparse import coo_matrix

from nucleo import solver_casca_cache as SCC
from nucleo import solver_montagem as SM
from nucleo.areas_lote import k_cascas_modelo
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG
from testes.test_tempo_casca_esparsa import _laje


def _antiga(mod, ndof):
    """A montagem de antes (commit 2cd55b6e): triplas I, J, V → coo_matrix → CSR."""
    cascas = mod.cascas
    con = np.array([n for c in cascas for n in c["nos"]], np.int64)
    ks = k_cascas_modelo(mod, cascas)
    d = (6 * (con.reshape(-1, 4) - 1))[:, :, None] + np.arange(6)
    d = d.reshape(len(cascas), 24).astype(SCC._tipo_indice(ndof, len(cascas) * 576))
    V = np.concatenate([k.ravel() for k in ks])
    return coo_matrix((V, (np.repeat(d, 24, axis=1).ravel(), np.tile(d, (1, 24)).ravel())),
                      shape=(ndof, ndof)).tocsr()


def _iguais(A, B):
    assert A.indptr.dtype == B.indptr.dtype and A.indices.dtype == B.indices.dtype
    assert np.array_equal(A.indptr, B.indptr) and np.array_equal(A.indices, B.indices)
    assert A.data.tobytes() == B.data.tobytes()


def _malha(tmp_path, m):
    p = Projeto(tmp_path / "x.$2k", tmp_path / "x", m)
    return p, p.malha(p.combos[0])[0]


def test_csr_direto_igual_as_triplas_em_blocos(tmp_path, monkeypatch):
    for k, m in enumerate((_laje(malha=400.0), MG.portico_misto(casca=True))):
        _, mod = _malha(tmp_path / str(k), m)
        ndof = 6 * len(mod.nos)
        ref = _antiga(mod, ndof)
        for bloco in (SCC.BLOCO_K, 7, 1):                   # um bloco, vários, uma casca por vez
            monkeypatch.setattr(SCC, "BLOCO_K", bloco)
            SCC.limpar()
            K = SCC.cascas_esparsa(mod, ndof)
            _iguais(K, ref)
            assert K.has_canonical_format
            assert K.data.base is None or K.data.base.size == K.data.size     # justa (sem o vetor das triplas)


def test_grande_nao_fica_guardada_com_o_sistema(tmp_path, monkeypatch):
    _, mod = _malha(tmp_path, _laje(malha=400.0))
    ndof = 6 * len(mod.nos)
    SCC.limpar()
    monkeypatch.setattr(SCC, "_orcamento", lambda: 1e9)
    SCC.cascas_esparsa(mod, ndof, None)
    assert len(SCC._cascas) == 1                            # pequena: fica
    SCC.limpar()
    monkeypatch.setattr(SCC, "_orcamento", lambda: 0.0)
    K = SCC.cascas_esparsa(mod, ndof, None)
    assert not SCC._cascas and K is not None                # grande: não fica
    SCC.cascas_esparsa(mod, ndof)
    assert len(SCC._cascas) == 1                            # sem o sistema (2ª ordem, flambagem): fica


def test_primeira_ordem_igual_bit_a_bit(tmp_path, monkeypatch):
    """resolver_1a com o sistema (o do molde) e a montagem nova = com a montagem antiga, sem soltar a das cascas."""
    _, mod = _malha(tmp_path, _laje(malha=400.0))
    monkeypatch.setattr(SCC, "_orcamento", lambda: 0.0)     # a das cascas não fica guardada
    SCC.limpar()
    rn = SM.resolver_1a(mod, sistema={})
    monkeypatch.setattr(SCC, "_csr_quads", lambda mod_, cascas, con, ndof: _antiga(mod_, ndof))
    monkeypatch.setattr(SCC, "_orcamento", lambda: 1e12)
    SCC.limpar()
    rv = SM.resolver_1a(mod)
    for a, b in ((rn.desloc, rv.desloc), (rn.reacoes, rv.reacoes)):
        assert np.asarray(a).tobytes() == np.asarray(b).tobytes()


def test_norma_antes_da_lu_a_mesma(monkeypatch):
    from scipy.sparse import random as sprandom, identity
    from nucleo import solver_rapido as SR
    A = sprandom(300, 300, density=0.02, random_state=3)
    A = (A + A.T + identity(300) * 5.0).tocsc()
    lu, norma = SR.fator_simetrico(A)
    assert lu is not None and norma == float(abs(A).sum(axis=1).max())
