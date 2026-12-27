"""Rodada 52 de tempo: análise em CASCAS de perfis (pórtico convertido) sem mudar resultados.

- nucleo/areas_pilha: rigidez das cascas em pilha IGUAL BIT A BIT à de um elemento por vez (areas_elemento._k_casca
  e _local_calc) — as de giro relativo/deslocamento (casca_formulacao.k_elemento) são guardadas em lote antes;
- areas.nodais_uniforme de UM elemento (1 por área nas cascas de perfil) em floats do Python: igual bit a bit à
  conta em arrays;
- pórtico em cascas: deslocamentos iguais bit a bit aos da conta de um por vez."""
import numpy as np
import pytest

from nucleo import areas as AR
from nucleo import areas_elemento as AE
from nucleo import areas_lote as AL
from nucleo import areas_pilha as AP


def _limpar():
    from nucleo import solver_casca_cache as SCC
    AE._RIGIDEZES.d.clear()
    AE._LOCAIS.d.clear()
    from nucleo import solver_lote as SL
    SCC.limpar()                         # K/LU guardadas por conteúdo: refeitas
    SL.limpar()


def _elementos(r, m):
    base = np.array([[0, 0, 0], [500, 10, 3], [520, 480, 0], [-5, 500, 2]], float)
    P = base[None] + r.normal(0, 30, (m, 4, 3))
    return P @ np.linalg.qr(r.normal(size=(3, 3)))[0] * r.uniform(0.01, 20.0, (m, 1, 1))


@pytest.mark.parametrize("tipo", ("casca", "membrana", "placa"))
def test_pilha_igual_ao_laco_bit_a_bit(tipo):
    r = np.random.default_rng(52)
    P = _elementos(r, 200)
    K, xy, R, ok = AP.k_pilha(P, 200000.0, 0.3, 6.3, tipo)
    assert ok.all()
    for k, p in enumerate(P):
        p = np.ascontiguousarray(p)
        assert np.array_equal(K[k], AE._k_casca(p, 200000.0, 0.3, 6.3, tipo)), k
        xy0, R0 = AE._local_calc(p)
        assert np.array_equal(xy[k], xy0) and np.array_equal(R[k], R0), k


def test_pilha_deixa_para_o_laco_os_degenerados():
    q = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    P = np.array([q, [q[0], q[0], q[2], q[3]], [q[0], q[1], q[1] * 2, q[1] * 3]])    # repetido; alinhado
    _, _, _, ok = AP.k_pilha(P, 1.0, 0.3, 1.0)
    assert ok.tolist() == [True, False, False]


def test_k_cascas_modelo_especiais_iguais_ao_laco():
    """Giro relativo e deslocamento (k_elemento) com a k guardada pela pilha = a conta de um por vez."""
    from types import SimpleNamespace as NS
    from nucleo.casca_formulacao import k_elemento
    r = np.random.default_rng(3)
    P = _elementos(r, 30)
    nos = [NS(x=x, y=y, z=z) for x, y, z in P.reshape(-1, 3)]
    cascas = []
    for i in range(30):
        c = {"nos": [4 * i + 1, 4 * i + 2, 4 * i + 3, 4 * i + 4], "E": 200000.0, "nu": 0.3, "t": 6.3,
             "tipo": ("casca", "membrana", "placa")[i % 3]}
        c.update(({"giro": True}, {"exc": 3.0}, {"giro": True, "exc": -2.0}, {"fina": True})[i % 4])
        cascas.append(c)
    _limpar()
    ks = AL.k_cascas_modelo(NS(nos=nos), cascas)
    _limpar()
    for k, c, p in zip(ks, cascas, P):
        assert np.array_equal(k, k_elemento(p, c))
    _limpar()


def test_nodais_um_elemento_igual_aos_arrays():
    r = np.random.default_rng(11)
    for _ in range(3000):
        P = r.normal(0, 1, (6, 3)) * r.uniform(1e-3, 1e4)
        e = [tuple(r.permutation(6)[:4])]
        if r.random() < 0.3:
            e = [(e[0][0], e[0][1], e[0][1], e[0][2])]                     # triângulo (nó repetido)
        q = r.normal(0, 1e-3, 3)
        for qq in (q, q.tolist()):
            assert np.array_equal(AR.nodais_uniforme(P, e, qq), _arrays(P, e, qq)), (P, e, q)


def _arrays(P, e, q):
    """O caminho de arrays de antes (nucleo.areas.nodais_uniforme sem o atalho), para um elemento."""
    F = np.zeros((len(P), 3))
    q = np.asarray(q)
    u = list(dict.fromkeys(e[0]))
    n = len(u)
    Q = P[np.array([u])]
    c = Q.mean(axis=1)
    s = np.cross(Q[:, 0] - c, Q[:, 1 % n] - c)
    for k in range(1, n):
        s = s + np.cross(Q[:, k] - c, Q[:, (k + 1) % n] - c)
    A = 0.5 * np.linalg.norm(s, axis=1)
    f = q * A[:, None] / n
    np.add.at(F, np.array(u), np.repeat(f, n, axis=0))
    return F


def test_portico_em_cascas_igual_a_conta_de_um_por_vez(tmp_path, monkeypatch):
    """Pórtico convertido em cascas: deslocamentos com a pilha + atalho das cargas = sem eles, bit a bit."""
    from nucleo import casca_config as CC
    from nucleo import modelador as MD
    from nucleo.edicao.exportar_sap import escrever_s2k
    from nucleo.projeto import Projeto
    from nucleo.edicao.secoes import secao_para
    m = MD.novo_modelo()
    sec = secao_para(m, "W200X26.6", "A36")
    p = [MD.adicionar_no(m, x, 0, z) for x, z in ((0, 0), (0, 3000), (4000, 3000), (4000, 0))]
    for i, j in zip(p, p[1:]):
        MD.adicionar_barra(m, i, j, sec)
    for k in (p[0], p[3]):
        MD.definir_apoio(m, k, (True,) * 6)
    MD.carga_nodal(m, "DEAD", p[1], [5000.0, 0, 0, 0, 0, 0])
    MD.carga_distribuida(m, "DEAD", 2, "Gravity", 10.0)
    CC.definir_modelo(m, "cascas")

    def rodar(pasta):
        _limpar()
        pj = Projeto.abrir(escrever_s2k(m, tmp_path / f"{pasta}.$2k"), tmp_path / pasta)
        return np.array(pj.rodar(pj.combos[0], "1a", "interno").final.desloc)
    novo = rodar("novo")
    monkeypatch.setattr(AL, "_guardar_especiais", lambda *a: None)
    monkeypatch.setattr(AR, "_nodais_um", lambda F, P, e, q: _arrays(P, [e], q))       # o caminho de arrays
    antes = rodar("antes")
    _limpar()
    assert len(novo) > 500 and np.array_equal(novo, antes)


def test_penalidades_juntas_iguais_grupo_a_grupo():
    """solver_montagem._penalidades (grupos sem GDL em comum somados antes) = K + penalidade_esparsa de cada grupo
    na ordem, bit a bit (dados, índices e ponteiros da CSR) — com nós em dois grupos e constraint de terceiros."""
    from scipy.sparse import eye, random as sprandom
    from nucleo import solver_montagem as SM

    class Terceiro(list):
        def esparsa(self, K, nos, eqs, fator, d0):
            return AR.penalidade_esparsa(K, nos, eqs, fator * 0.5, d0)
    r = np.random.default_rng(9)
    n = 40
    K = sprandom(6 * n, 6 * n, density=0.05, random_state=1, format="csr")
    K = (K + K.T + eye(6 * n) * 10).tocsr()
    grupos = []
    for k in range(25):
        nos = [int(x) for x in r.choice(np.arange(1, n + 1), 3, replace=False)]
        eqs = [[(0, g, 1.0), (i, g, -r.uniform(0.5, 2.0))] for i in (1, 2) for g in range(6)]
        grupos.append((nos, Terceiro(eqs) if k == 7 else eqs))
    d0 = K.diagonal().copy()
    ref = K
    for nos, eqs in grupos:
        ref = getattr(eqs, "esparsa", AR.penalidade_esparsa)(ref, nos, eqs, 1e5, d0)
    novo = SM._penalidades(K, grupos, 1e5, d0)
    for a in ("data", "indices", "indptr"):
        assert np.array_equal(getattr(novo, a), getattr(ref, a)), a


def test_cascas_esparsa_triplas_iguais_as_do_laco():
    """solver_casca_cache.cascas_esparsa com as triplas vetorizadas (todas de 4 nós) = a montagem de antes (uma
    lista de arrays por casca), bit a bit."""
    from types import SimpleNamespace as NS
    from scipy.sparse import coo_matrix
    from nucleo import solver_casca_cache as SCC
    r = np.random.default_rng(4)
    P = _elementos(r, 40)
    nos = [NS(x=x, y=y, z=z) for x, y, z in P.reshape(-1, 3)]
    con = r.permutation(len(nos)).reshape(-1, 4) + 1
    cascas = [{"nos": [int(n) for n in c], "E": 2e5, "nu": 0.3, "t": 6.3, "tipo": "casca",
               **({"giro": True} if i % 2 else {})} for i, c in enumerate(con)]
    mod = NS(nos=nos, cascas=cascas, no=lambda n: nos[n - 1])
    ndof = 6 * len(nos)
    _limpar()
    K = SCC.cascas_esparsa(mod, ndof)
    ks = AL.k_cascas_modelo(mod, cascas)
    I, J, V = [], [], []
    for c, k in zip(cascas, ks):
        d = np.array([6 * (n - 1) + g for n in c["nos"] for g in range(6)])
        I.append(np.repeat(d, len(d)))
        J.append(np.tile(d, len(d)))
        V.append(k.ravel())
    ref = coo_matrix((np.concatenate(V), (np.concatenate(I), np.concatenate(J))), shape=(ndof, ndof)).tocsr()
    _limpar()
    for a in ("data", "indices", "indptr"):
        assert np.array_equal(getattr(K, a), getattr(ref, a)), a
