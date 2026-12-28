"""Tempo r57: memória da fatoração em CASCAS (galpão (3,4) em cascas: 1,6 M GDL, MemoryError em 1/3 da RAM).
- ordem_nos.perm_mmd: a ordem MMD do grafo dos nós pela ILU sem termos (a mesma perm_c da LU, sem a reserva de
  ~20 vezes os termos da LU de C: +1,8 GB transitórios);
- ordem_nos.grupos por faixas de colunas (as mesmas somas inteiras, sem 4 vetores de 8 bytes por termo);
- ordem_nos.Caixa: a matriz livre sai da memória assim que a permutada existe (eram K, A e A[p][:, p] vivas
  durante a reserva do SuperLU). Tudo bit a bit o de antes."""
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from nucleo import ordem_nos as ON
from nucleo import solver_casca_cache as SCC
from nucleo import solver_montagem as SM
from nucleo.projeto import Projeto
from testes.test_tempo_casca_esparsa import _laje


def _grafo(n, seed):
    rng = np.random.default_rng(seed)
    A = sp.random(n, n, density=min(1.0, 6 / n), random_state=rng, format="csr")
    A.data[:] = -1.0
    C = A + A.T
    return (C + sp.diags(np.asarray(abs(C).sum(axis=1)).ravel() * 2.0 + 1.0)).tocsc()


def test_perm_mmd_igual_a_da_lu():
    for n, seed in ((50, 0), (900, 1), (6000, 2)):
        C = _grafo(n, seed)
        lu = splu(C, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
        assert np.array_equal(ON.perm_mmd(C), np.asarray(lu.perm_c))


def test_grupos_por_faixas_iguais(monkeypatch):
    rng = np.random.default_rng(3)
    for n in (12, 400, 3000):
        A = sp.random(n, n, density=0.02, random_state=rng, format="csc")      # com colunas vazias
        monkeypatch.setattr(ON, "FAIXA", 10 ** 9)
        ref = ON.grupos(A)
        for f in (1, 5, 97):
            monkeypatch.setattr(ON, "FAIXA", f)
            assert np.array_equal(ON.grupos(A), ref)


def _mod(tmp_path):
    p = Projeto(tmp_path / "x.$2k", tmp_path / "x", _laje(malha=100.0))      # ~10 mil GDL: ordem dos nós
    return p.malha(p.combos[0])[0]


def test_caixa_solta_a_e_o_resultado_nao_muda(tmp_path, monkeypatch):
    """resolver_1a com o sistema (Caixa: A solta antes da LU) = sem o sistema (A viva), bit a bit; a Caixa soltou."""
    mod = _mod(tmp_path)
    soltas = []
    orig = ON.Caixa.soltar

    def soltar(self):
        orig(self)
        soltas.append(self.A)
    monkeypatch.setattr(ON.Caixa, "soltar", soltar)
    SCC.limpar()
    rc = SM.resolver_1a(mod, sistema={})
    assert soltas == [None]                                  # a matriz livre saiu antes da LU
    SCC.limpar()
    rs = SM.resolver_1a(mod)
    assert len(soltas) == 1                                  # sem o sistema (sem refazer/produto): não solta
    for a, b in ((rc.desloc, rs.desloc), (rc.reacoes, rs.reacoes)):
        assert np.asarray(a).tobytes() == np.asarray(b).tobytes()


def test_caixa_volta_a_lu_antiga_pelo_refazer():
    """Pivô nulo na ordem dos nós depois de soltar: a LU de antes usa a matriz refeita."""
    C = _grafo(3000, 4)
    feitas = []

    def refazer():
        feitas.append(1)
        return C.copy()
    caixa = ON.Caixa(C.copy(), refazer)
    nos = np.arange(3000) // 3

    def splu_falha(A, **kw):
        if kw.get("permc_spec") == "NATURAL":
            raise RuntimeError("Factor is exactly singular")
        return splu(A, **kw)
    lu = None                                                  # a falha sobe de fatorar (quem chama decide)
    try:
        ON.fatorar(caixa, splu_falha, nos)
    except RuntimeError:
        lu = "falhou"
    assert lu == "falhou" and caixa.A is None
    assert ON.matriz(caixa).nnz == C.nnz and feitas == [1]


def test_k_em_disco_mesmos_bytes_e_contas():
    from nucleo import matriz_disco as MD
    K = sp.random(3000, 3000, density=0.01, format="csr", random_state=np.random.default_rng(5))
    D = MD.em_disco(K)
    for a, b in ((K.data, D.data), (K.indices, D.indices), (K.indptr, D.indptr)):
        assert a.dtype == b.dtype and a.tobytes() == b.tobytes()
    x = np.random.default_rng(6).random(3000)
    assert (K @ x).tobytes() == (D @ x).tobytes()
    assert D.has_canonical_format and not D.data.flags.writeable


def test_primeira_ordem_com_k_em_disco_igual(tmp_path, monkeypatch):
    """resolver_1a com o sistema e a K no arquivo mapeado = com a K na memória, bit a bit (também a 2ª combinação,
    que usa o sistema guardado)."""
    from nucleo import matriz_disco as MD
    mod = _mod(tmp_path)
    res = {}
    for fr in (1e9, 0.0):
        monkeypatch.setattr(MD, "FRACAO", fr)
        SCC.limpar()
        sis = {}
        r1 = SM.resolver_1a(mod, sistema=sis)
        r2 = SM.resolver_1a(mod, sistema=sis)
        K = next(iter(sis.values()))[0]
        assert isinstance(K.data, np.memmap) == (fr == 0.0)
        res[fr] = [np.asarray(x).tobytes() for r in (r1, r2) for x in (r.desloc, r.reacoes)]
    assert res[1e9] == res[0.0]
