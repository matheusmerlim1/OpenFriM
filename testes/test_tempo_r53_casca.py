"""Rodada 53 de tempo: análise em CASCAS sem refazer a malha nem a K a cada combinação.

- molde com cascas (nucleo/sap/malha_leve_casca): as cargas das cascas sobre o molde = as de montar_mastan, bit a
  bit; deslocamentos/reações das combinações = os da montagem completa, bit a bit;
- solver_montagem.resolver_1a(sistema=): K, livres e fatoração da 1ª combinação (sem montar a K de novo);
- o sistema guardado sai quando o molde morre (configuração e hash: test_tempo_r53_config)."""
import gc

import numpy as np
import pytest

from nucleo import casca_config as CC
from nucleo import solver_casca_cache as SCC
from nucleo.sap import mastan_cargas as MC


# ---- molde com cascas ------------------------------------------------------------------------------------------
def _modelo():
    from nucleo import modelador as M
    from testes import modelos_grandes as MG
    m = MG.portico(4)
    M.definir_secao_area(m, "CH", "casca", "A36", 8.0)
    a = M.adicionar_area(m, [2, 3, M.adicionar_no(m, 4000, 1500, 3000), M.adicionar_no(m, 0, 1500, 3000)], "CH")
    M.carga_area(m, "Q", a, M.DIRECOES["Gravity"], 0.003)
    m.malha_area = 400.0                                    # a chapa: várias cascas numa área (o caminho geral)
    CC.definir_modelo(m, "cascas")
    return m


def _limpar():
    from nucleo import areas_elemento as AE
    from nucleo import solver_lote as SL
    AE._RIGIDEZES.d.clear()
    AE._LOCAIS.d.clear()
    SCC.limpar()
    SL.limpar()


def _rodar(m, pasta):
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    _limpar()
    pasta.mkdir()
    pj = Projeto.abrir(escrever_s2k(m, pasta / "m.$2k"), pasta / "calc")
    out = {}
    for c in pj.combos:
        r = pj.rodar(c, "1a", "interno").final
        out[c] = (np.array(r.desloc), np.array(r.reacoes))
    return pj, out


def test_molde_com_cascas_igual_a_montagem_completa(tmp_path, monkeypatch):
    m = _modelo()
    pj, novo = _rodar(m, tmp_path / "novo")
    from nucleo.sap.malha_leve import MalhaLeve
    assert all(isinstance(pj._entrada(c)[0], MalhaLeve) for c in pj.combos)     # uma malha só, 4 combinações
    assert len(pj._moldes) == 1 and pj._moldes[0][2]["_casca"] is not None
    monkeypatch.setattr(MC, "molde_valido", lambda mod, cg, molde=None: not mod.cascas and not cg["casca"])
    _, antes = _rodar(m, tmp_path / "antes")
    _limpar()
    assert len(novo) == 4
    for c in novo:
        assert len(novo[c][0]) > 100
        for x, y in zip(novo[c], antes[c]):
            assert np.array_equal(x, y), c


def test_cargas_das_cascas_iguais_as_de_montar_mastan(tmp_path):
    """F da malha leve (nodais + cascas) = n.carga de montar_mastan, bit a bit, em cada combinação."""
    from nucleo.casca_conversao import modelo_analise
    from nucleo.sap.mastan import montar_mastan
    from nucleo.sap.modelo_sap import expandir
    m = _modelo()
    pj, _ = _rodar(m, tmp_path / "a")
    sap = modelo_analise(pj)
    for c in pj.combos:
        ml = pj._entrada(c)[0]
        mod, _ = montar_mastan(sap, c, cargas=MC.cargas_da_combinacao(sap, expandir(sap, c)))
        F = np.array([no.carga for no in mod.nos], float)
        assert np.abs(F).max() > 0 and F.tobytes() == np.asarray(ml.F).tobytes(), c
    _limpar()


def test_ponto_fora_dos_elementos_sem_molde():
    """Ponto da malha que nenhum elemento usa: o nó dele não se sabe — sem molde (montagem completa)."""
    from types import SimpleNamespace as NS
    from nucleo.sap.malha_leve_casca import preparo
    P = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [2, 2, 0]], float)
    mod = NS(cascas=[{"nos": [1, 2, 3, 4]}])
    reg = {"modelo": mod, "mapa": {"cascas": {7: [0]}}, "malhas": {7: {"pts": P, "elem": [(0, 1, 2, 3)]}},
           "trecho": 500.0}
    assert preparo(reg, NS(malha_area=0)) is None and "malhas" not in reg
    reg = {"modelo": mod, "mapa": {"cascas": {7: [0]}}, "malhas": {7: {"pts": P[:4], "elem": [(0, 1, 2, 3)]}},
           "trecho": 500.0}
    pr = preparo(reg, NS(malha_area=0))
    assert pr is not None and pr["idx"].tolist() == [0, 1, 2, 3]


@pytest.mark.parametrize("n", (3, 4))
def test_um_elemento_em_arrays_igual_ao_de_um_por_vez(n):
    from nucleo import areas as AR
    from nucleo.sap.malha_leve_casca import _um_elemento
    r = np.random.default_rng(53 + n)
    P = r.normal(0, 1, (400, n, 3)) * r.uniform(1e-3, 1e4, (400, 1, 1))
    q = r.normal(0, 1e-3, (400, 3))
    f = _um_elemento(P, q)
    for k in range(400):
        ref = AR.nodais_uniforme(P[k], [tuple(range(n))], q[k])
        assert np.array_equal(np.repeat(f[k][None], n, axis=0), ref), k


def test_resolver_das_cascas_sem_copiar_as_cascas(tmp_path, monkeypatch):
    """resolver_1a das cascas pelo molde: o Modelo de leitura (MalhaLeve._modelo_leitura) não faz Modelo.copia
    (deepcopy das cascas) e o molde não muda; resultados = os da montagem completa (teste acima)."""
    import copy
    from nucleo.modelo import Modelo
    copias = []
    orig = Modelo.copia
    monkeypatch.setattr(Modelo, "copia", lambda self: copias.append(len(self.cascas)) or orig(self))
    m = _modelo()
    pj, _ = _rodar(m, tmp_path / "a")
    base = pj._moldes[0][2]["modelo"]
    antes = copy.deepcopy((base.cascas, base.vinculos, base.restricoes_lin, [n.carga for n in base.nos]))
    for c in pj.combos:
        ml = pj._entrada(c)[0]
        copias.clear()
        r = ml.resolver_1a()
        assert copias == [] and ml._modelo is None and np.array_equal(r.desloc, pj.rodar(c, "1a", "interno").final.desloc)
        leit = ml._modelo_leitura()
        assert leit.cascas is base.cascas and leit.nos[0] is not base.nos[0]
        assert [n.carga for n in leit.nos] == [n.carga for n in ml.modelo(guardar=False).nos]
    assert antes == (base.cascas, base.vinculos, base.restricoes_lin, [n.carga for n in base.nos])
    _limpar()


# ---- sistema guardado -----------------------------------------------------------------------------------------
def test_segunda_combinacao_nao_monta_a_k(tmp_path, monkeypatch):
    from nucleo import solver_montagem as SM
    contar = []
    orig = SM._montar_esparsa
    monkeypatch.setattr(SM, "GDL_ESPARSO", 60)
    monkeypatch.setattr(SM, "_montar_esparsa", lambda *a, **k: contar.append(1) or orig(*a, **k))
    pj, _ = _rodar(_modelo(), tmp_path / "a")
    assert len(contar) == 1 and len(SCC._sistemas) == 1
    pj._moldes.clear()
    pj._malhas.clear()
    pj.__dict__.pop("_completos", None)
    del pj
    gc.collect()
    assert not SCC._sistemas                            # o molde morreu: o sistema (e a fatoração) saem
    _limpar()


def test_produto_pela_k_inteira_igual_a_matriz_livre():
    from scipy.sparse import random as sprandom, eye
    from nucleo.solver_montagem import _sem_copia
    K = sprandom(120, 120, density=0.08, random_state=3, format="csr")
    K = (K + K.T + eye(120) * 5).tocsr()
    livre = np.ones(120, bool)
    livre[::7] = False
    refazer, produto = _sem_copia(K, livre)
    A = K[livre][:, livre].tocsc()
    A.sort_indices()
    x = np.random.default_rng(2).normal(size=livre.sum())
    assert np.array_equal(produto(x), A @ x)
    B = refazer()
    assert all(np.array_equal(getattr(A, k), getattr(B, k)) for k in ("data", "indices", "indptr"))


def test_k_das_cascas_com_indices_int32_igual_a_de_antes(tmp_path, monkeypatch):
    """cascas_esparsa com I/J já em int32 (sem as cópias da coo) = a CSR de antes (I/J em int64), bit a bit."""
    from scipy.sparse import coo_matrix
    from nucleo.areas_lote import k_cascas_modelo
    pj, _ = _rodar(_modelo(), tmp_path / "a")
    mod = pj._moldes[0][2]["modelo"]
    ndof = 6 * len(mod.nos)
    SCC.limpar()
    K = SCC.cascas_esparsa(mod, ndof)
    con = np.array([c["nos"] for c in mod.cascas], np.int64)
    assert con.shape[1] == 4 and K.indices.dtype == np.int32
    d = ((6 * (con - 1))[:, :, None] + np.arange(6)).reshape(len(con), 24)
    V = np.concatenate([k.ravel() for k in k_cascas_modelo(mod, mod.cascas)])
    K0 = coo_matrix((V, (np.repeat(d, 24, axis=1).ravel(), np.tile(d, (1, 24)).ravel())), shape=(ndof, ndof)).tocsr()
    for k in ("data", "indices", "indptr"):
        assert getattr(K, k).dtype == getattr(K0, k).dtype and np.array_equal(getattr(K, k), getattr(K0, k))
    assert SCC._tipo_indice(10, 2**31) is np.int64
    _limpar()
