"""nos_no_meio com grade de pontos (17/dez): os mesmos nós em cada barra que a busca antiga (cada barra contra todos
os nós, cópia abaixo); a distância ao nó I pode diferir no último bit (produto matriz × vetor num subconjunto das
linhas), por isso é comparada com tolerância 1e-9 relativa. Contagem de candidatos em vez de tempo."""
from __future__ import annotations

import numpy as np

from nucleo import modelador as M
from nucleo.esboco_modelo import grade as GR
from nucleo.sap import geometria as G
from testes.modelos_grandes import andaime_grande, andaime_solto


def _antigo(m, tol=1.0):
    ids = np.array(list(m.juntas))
    P = np.array([m.juntas[j] for j in ids])
    out = {}
    for f, b in m.barras.items():
        if not b.get("malha_nos", True):
            continue
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        L = float(np.linalg.norm(xj - xi))
        if L <= 2 * tol:
            continue
        u = (xj - xi) / L
        sv = (P - xi) @ u
        dist = np.linalg.norm((P - xi) - np.outer(sv, u), axis=1)
        sel = (dist <= tol) & (sv > tol) & (sv < L - tol)
        if sel.any():
            out[f] = sorted((float(x), int(j)) for x, j in zip(sv[sel], ids[sel]) if j not in (b["i"], b["j"]))
    return out


def _inclinado():
    """Barras longas inclinadas (grade amostrada), nós no eixo, perto do limite de 1 mm e fora dele."""
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("Pipe100STD", "A36"), SectionName="T")
    rng = np.random.default_rng(4)
    for k in range(40):
        a = rng.uniform(-50000, 50000, 3)
        b = a + rng.uniform(-60000, 60000, 3)
        na, nb = len(m.juntas) + 1, len(m.juntas) + 2
        m.juntas[na], m.juntas[nb] = a, b
        m.barras[k + 1] = dict(i=na, j=nb, rel_i=(), rel_j=(), cardinal=10, secao="T")
        v = (b - a) / np.linalg.norm(b - a)
        w = np.cross(v, [0.3, 0.5, 0.8])
        w /= np.linalg.norm(w)
        for t, d in ((0.1, 0.0), (0.5, 0.999), (0.7, 1.001), (0.9, 0.5)):
            m.juntas[len(m.juntas) + 1] = a + t * (b - a) + d * w
    m.barras[1]["malha_nos"] = False
    return m


def _iguais(a, b):
    assert a.keys() == b.keys()
    for f in a:
        assert [j for _, j in a[f]] == [j for _, j in b[f]]
        assert np.allclose([s for s, _ in a[f]], [s for s, _ in b[f]], rtol=1e-9, atol=0)


def test_mesmos_nos_que_a_busca_antiga():
    for m in (andaime_solto(4, 2, 3, n_combos=1), andaime_grande(4, 2, 3, n_combos=1), _inclinado()):
        G._MEIO.clear()
        _iguais(G.nos_no_meio(m), _antigo(m))


def test_candidatos_crescem_pouco(monkeypatch):
    """Nós testados por barra quase constantes com o tamanho (antes: todos os nós em cada barra)."""
    vistos = {"n": 0}
    orig = GR.GradePontos.perto

    def contar(self, a, b, r):
        k = orig(self, a, b, r)
        vistos["n"] += len(k)
        return k
    monkeypatch.setattr(GR.GradePontos, "perto", contar)
    por_barra = []
    for nx in (4, 16):
        m = andaime_solto(nx, 2, 3, n_combos=1)
        G._MEIO.clear()
        vistos["n"] = 0
        G.nos_no_meio(m)
        por_barra.append(vistos["n"] / len(m.barras))
    assert por_barra[1] < 2 * por_barra[0]


def test_celulas_amostradas_cobrem_o_segmento():
    rng = np.random.default_rng(2)
    for _ in range(50):
        a = rng.uniform(-1e4, 1e4, 3)
        b = a + rng.uniform(-3e4, 3e4, 3)
        cel = set(GR.celulas_perto(a, b, 200.0, 1.5))
        for t in np.linspace(0, 1, 400):
            q = a + t * (b - a) + rng.normal(size=3) * 0.8
            assert tuple(np.floor(q / 200.0).astype(int).tolist()) in cel


def _perto_das_pontas():
    """Nós a 1 mm ± 10⁻⁹ das pontas e do eixo (os limites do teste exato), em barras retas e inclinadas."""
    m = _inclinado()
    rng = np.random.default_rng(9)
    for k in range(60):                                   # um nó por barra: cada limite decide a barra sozinho
        a = rng.uniform(-2e4, 2e4, 3)
        b = a + (rng.uniform(-5e3, 5e3, 3) if k % 2 else np.array([0.0, 0.0, 2000.0 + k]))
        na, nb = len(m.juntas) + 1, len(m.juntas) + 2
        m.juntas[na], m.juntas[nb] = a, b
        m.barras[1000 + k] = dict(i=na, j=nb, rel_i=(), rel_j=(), cardinal=10, secao="T")
        L = np.linalg.norm(b - a)
        v = (b - a) / L
        w = np.cross(v, [0.3, 0.5, 0.8])
        w /= np.linalg.norm(w)
        s, d = ((1.0 + 1e-9, 0.0), (1.0 - 1e-9, 0.0), (L - 1.0 - 1e-9, 0.0), (L - 1.0 + 1e-9, 0.0),
                (L / 2, 1.0 - 1e-9), (L / 2 + 3, 1.0 + 1e-9), (L / 3, 1.0), (L / 4, 1.0 - 1e-12))[k % 8]
        m.juntas[len(m.juntas) + 1] = a + s * v + d * w
    return m


def test_filtro_em_lote_nao_muda_nada(monkeypatch):
    """O filtro barras_suspeitas (23/dez) é superconjunto: com ele ou com todas as barras na conta exata, o mesmo
    resultado bit a bit; e comprimentos() = np.linalg.norm barra a barra."""
    from nucleo.sap import nos_meio_lote as NL
    casos = (andaime_solto(4, 2, 3, n_combos=1), andaime_grande(4, 2, 3, n_combos=1), _inclinado(), _perto_das_pontas())
    novos = []
    for m in casos:
        G._MEIO.clear()
        novos.append(G.nos_no_meio(m))
        A = [m.juntas[b["i"]] for b in m.barras.values()]
        B = [m.juntas[b["j"]] for b in m.barras.values()]
        assert NL.comprimentos(A, B).tolist() == [float(np.linalg.norm(q - p)) for p, q in zip(A, B)]
    monkeypatch.setattr(NL, "barras_suspeitas", lambda P, A, B, *a: np.ones(len(A), bool))
    for m, novo in zip(casos, novos):
        G._MEIO.clear()
        assert G.nos_no_meio(m) == novo
    assert novos[3]
