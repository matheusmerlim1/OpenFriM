"""Rodada 55 de tempo — moldes da 2ª ordem (nucleo.molde_esparso, nucleo.ordem_nos_cache): a 2ª ordem refatora
K + KG(N) com o mesmo padrão a cada iteração e em cada combinação; a submatriz dos GDL livres, a ordem MMD do grafo
dos nós e a permutação A[p][:, p] saem do que foi guardado (indptr/indices conferidos termo a termo). Galpão
sintético de 1 913 barras (64 mil GDL): fatoração de uma iteração 82 → 53 ms; 2ª ordem de 70 combinações
22,8 → 20,3 s (4 threads). Mesmos arrays no SuperLU → resultados iguais bit a bit. Só a 2ª ordem guarda
(molde_esparso.guardando): a 1ª ordem e a flambagem fatoram cada matriz uma vez."""
import numpy as np
import pytest

from nucleo import molde_esparso as ME
from nucleo import ordem_nos as ON
from nucleo import ordem_nos_cache as OC
from nucleo import solver_lote as SL
from nucleo import solver_rapido as SR
from nucleo.sap.mastan import montar_mastan
from nucleo.superlu_dono import splu
from testes import modelos_grandes as MG
from testes.cronometro import mais_rapida


@pytest.fixture
def A():
    SL.limpar()
    mod, _ = montar_mastan(MG.andaime_grande(6, 2, 3, 1), "C1")
    est = SL.estrutura(mod)
    livre, _ = SR.livres(mod, est, SR._restricoes(mod, False))
    A = est.K[livre][:, livre].tocsc()
    assert A.shape[0] >= ON.MIN_GDL
    with ME.guardando():
        yield A
    OC.limpar()
    ME.limpar()


def _sem_cache(A):
    p = ON.ordem(A, splu)
    return p, A[p][:, p].tocsc()


def _arrays(M):
    return M.indptr.tobytes(), M.indices.tobytes(), M.data.tobytes()


def test_mesma_permutada_que_o_scipy(A):
    OC.limpar()
    p0, A0 = _sem_cache(A)
    p1, A1 = OC.permutada(A, lambda M: ON.ordem(M, splu))       # 1ª: calcula e guarda
    assert len(OC._moldes.itens) == 1
    B = A.copy()
    B.data = B.data * 1.37 + 0.5                                 # outros valores, o mesmo padrão
    p2, A2 = OC.permutada(B, lambda M: pytest.fail("não devia recalcular a ordem"))
    q, Bs = _sem_cache(B)
    assert np.array_equal(p0, p1) and np.array_equal(p0, p2) and np.array_equal(p0, q)
    assert _arrays(A0) == _arrays(A1)
    assert _arrays(Bs) == _arrays(A2)


def test_lu_igual_bit_a_bit(A):
    b = np.random.default_rng(5).standard_normal(A.shape[0])
    OC.limpar()
    x0 = ON.fatorar(A, splu).solve(b)                            # calcula e guarda
    x1 = ON.fatorar(A, splu).solve(b)                            # do guardado
    OC._moldes.guardar, guardar = 0, OC._moldes.guardar
    try:
        x2 = ON.fatorar(A, splu).solve(b)                        # sem o cache
    finally:
        OC._moldes.guardar = guardar
    assert x0.tobytes() == x1.tobytes() == x2.tobytes()


def test_outro_padrao_nao_reaproveita(A):
    OC.limpar()
    OC.permutada(A, lambda M: ON.ordem(M, splu))
    B = A.tolil()
    B[0, A.shape[0] - 1] = B[A.shape[0] - 1, 0] = 1.0            # um termo novo: outro padrão
    B = B.tocsc()
    chamou = []
    p, Bp = OC.permutada(B, lambda M: (chamou.append(1), ON.ordem(M, splu))[1])
    assert chamou and _arrays(Bp) == _arrays(_sem_cache(B)[1])
    assert len(OC._moldes.itens) == 2
    for _ in range(OC._moldes.guardar + 1):                              # nunca mais que GUARDAR padrões
        C = B.copy()
        C.indices = C.indices.copy()
        OC.permutada(C, lambda M: ON.ordem(M, splu))
    assert len(OC._moldes.itens) <= OC._moldes.guardar


def test_mais_rapida_com_o_padrao_guardado(A):
    OC.limpar()
    ordem = lambda M: ON.ordem(M, splu)                          # noqa: E731
    OC.permutada(A, ordem)
    mais_rapida(lambda: OC.permutada(A, ordem), lambda: _sem_cache(A), fator=0.8)


def test_limpar_do_solver_lote_esquece(A):
    OC.permutada(A, lambda M: ON.ordem(M, splu))
    assert OC._moldes.itens
    SL.limpar()
    assert not OC._moldes.itens


def test_fora_da_2a_ordem_nao_guarda():
    SL.limpar()
    mod, _ = montar_mastan(MG.andaime_grande(6, 2, 3, 1), "C1")
    est = SL.estrutura(mod)
    livre, _ = SR.livres(mod, est, SR._restricoes(mod, False))
    A = est.K[livre][:, livre].tocsc()
    ON.fatorar(A, splu)
    ME.submatriz(est.K, livre)
    assert not OC._moldes.itens and not ME._sub.itens


def test_submatriz_igual_ao_scipy():
    SL.limpar()
    mod, _ = montar_mastan(MG.andaime_grande(6, 2, 3, 1), "C1")
    est = SL.estrutura(mod)
    livre, _ = SR.livres(mod, est, SR._restricoes(mod, False))
    K = est.K.tocsr()
    with ME.guardando():
        a0 = ME.submatriz(K, livre)
        assert len(ME._sub.itens) == 1
        K2 = K.copy()
        K2.data = K2.data * 0.73 - 2.0
        a1 = ME.submatriz(K2, livre)
        outro = livre.copy()
        outro[np.flatnonzero(livre)[0]] = False                 # outros livres: outro molde
        a2 = ME.submatriz(K2, outro)
    assert _arrays(a0) == _arrays(K[livre][:, livre].tocsc())
    assert _arrays(a1) == _arrays(K2[livre][:, livre].tocsc())
    assert _arrays(a2) == _arrays(K2[outro][:, outro].tocsc())
    assert len(ME._sub.itens) == 2
    with ME.guardando():
        mais_rapida(lambda: ME.submatriz(K2, livre), lambda: K2[livre][:, livre].tocsc(), fator=0.8)
    ME.limpar()


def _rodar_2a(tmp_path, nome):
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    from testes.modelos_galpao import galpao
    m = galpao(4, 10, n_combos=3, n_strength=1)
    d = tmp_path / nome
    d.mkdir()
    p = Projeto.abrir(str(M.escrever_s2k(m, d / "g.$2k")), d / "t")
    return [(r.desloc.tobytes(), r.reacoes.tobytes(), r.esforcos.tobytes() if hasattr(r.esforcos, "tobytes")
             else repr(r.esforcos)) for r in (x.final for x in p.rodar_varias(p.combos, "2a", "interno"))]


def test_2a_igual_sem_os_moldes(tmp_path, monkeypatch):
    SL.limpar()
    com = _rodar_2a(tmp_path, "a")
    assert ME._sub.itens                                         # a 2ª ordem usou o molde da submatriz
    SL.limpar()
    monkeypatch.setattr(OC._moldes, "guardar", 0)
    monkeypatch.setattr(ME._sub, "guardar", 0)
    monkeypatch.setattr(ME, "submatriz", lambda K, livre: K[livre][:, livre].tocsc())
    sem = _rodar_2a(tmp_path, "b")
    assert com == sem
    SL.limpar()
