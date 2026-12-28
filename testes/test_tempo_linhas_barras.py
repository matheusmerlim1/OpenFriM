"""linhas_das_barras com grade espacial (17/dez): mesmo resultado do teste contra todas as linhas (referência abaixo,
cópia do algoritmo antigo) e número de testes exatos bem menor — sem medir segundos (máquina carregada)."""
from __future__ import annotations

import copy

import numpy as np

from nucleo import modelador as M
from nucleo.esboco_modelo import linhas_barras as MB
from nucleo.esboco_modelo.linhas import esboco_do_modelo
from testes.modelos_grandes import andaime_grande, andaime_solto


def _referencia(m, tol=1.0):
    """Algoritmo antigo (O(barras × linhas))."""
    e = esboco_do_modelo(m)
    ls = e["linhas"]
    A, B = [], []
    for ln in ls:
        if ln["perfil"]:
            A.append(ln["a"])
            B.append(ln["b"])
    sem = [ln for ln in ls if not ln["perfil"]]
    SA = np.array([ln["a"] for ln in sem], float).reshape(-1, 3)
    SB = np.array([ln["b"] for ln in sem], float).reshape(-1, 3)
    livre = np.ones(len(sem), bool)
    for f, b in m.barras.items():
        a, c = m.juntas[b["i"]], m.juntas[b["j"]]
        if np.linalg.norm(c - a) <= tol:
            continue
        if A and MB._cobre(a, c, np.array(A), np.array(B), tol).any():
            continue
        ks = np.flatnonzero(livre & MB._cobre(a, c, SA, SB, tol)) if len(sem) else []
        if len(ks) and np.linalg.norm(SB[ks[0]] - SA[ks[0]]) - np.linalg.norm(c - a) <= tol:
            sem[ks[0]]["perfil"] = b["secao"]
            livre[ks[0]] = False
            A.append(sem[ks[0]]["a"])
            B.append(sem[ks[0]]["b"])
            continue
        ln = {"id": e["prox_id"], "a": np.asarray(a, float).copy(), "b": np.asarray(c, float).copy(),
              "plano": "Modelo", "perfil": b["secao"], "construcao": False, "centro": False}
        e["prox_id"] += 1
        ls.append(ln)
        A.append(ln["a"])
        B.append(ln["b"])


def _caso_dificil():
    """Barras sobrepostas, colineares, inclinadas, repetidas, nulas e linhas sem perfil (iguais e maiores)."""
    m = andaime_grande(4, 2, 3, n_combos=1)
    sec = next(iter(m.secoes))
    rng = np.random.default_rng(3)

    def barra(p, q):
        a, b = M.adicionar_no(m, *p), M.adicionar_no(m, *q)
        if a != b:
            M.adicionar_barra(m, a, b, sec)
    for _ in range(60):
        p = rng.uniform(-3000, 9000, 3)
        q = p + rng.uniform(-4000, 4000, 3)
        barra(p, q)
        barra(p, p + 0.5 * (q - p))                     # metade colinear (coberta pela anterior)
        barra(p + 0.25 * (q - p), p + 0.75 * (q - p))
    barra((0, 0, 0), (0, 0, 0.5))                       # quase nula
    e = esboco_do_modelo(m)
    for f in list(m.barras)[::7]:
        b = m.barras[f]
        a, c = m.juntas[b["i"]], m.juntas[b["j"]]
        e["linhas"].append({"id": e["prox_id"], "a": a.copy(), "b": c + (c - a) * (f % 3) * 0.2, "plano": "Modelo",
                            "perfil": "", "construcao": False, "centro": False})
        e["prox_id"] += 1
    return m


def _linhas(m):
    return [(ln["id"], tuple(np.round(ln["a"], 9)), tuple(np.round(ln["b"], 9)), ln["perfil"], ln["plano"])
            for ln in esboco_do_modelo(m)["linhas"]]


def test_mesmo_resultado_que_o_antigo():
    for m in (_caso_dificil(), andaime_solto(3, 1, 2, n_combos=1), andaime_grande(5, 2, 4, n_combos=1)):
        ref = copy.deepcopy(m)
        _referencia(ref)
        MB.linhas_das_barras(m)
        assert _linhas(m) == _linhas(ref)


def test_testes_exatos_crescem_pouco(monkeypatch):
    """Cada barra testa só os segmentos perto da ponta I: o total de testes exatos fica perto de linear no tamanho."""
    contagem = {"n": 0}
    orig = MB._cobre_pares

    def contar(a, c, A, B, tol):
        contagem["n"] += len(A)
        return orig(a, c, A, B, tol)
    monkeypatch.setattr(MB, "_cobre_pares", contar)
    n = {}
    for k in (6, 24):
        m = andaime_grande(k, 3, 4, n_combos=1)
        contagem["n"] = 0
        MB.linhas_das_barras(m)
        n[k] = (contagem["n"], len(m.barras))
    (t1, b1), (t2, b2) = n[6], n[24]
    assert t2 / b2 < 3 * max(t1 / b1, 1.0)               # antes: testes por barra ∝ nº de linhas (≈ 4× aqui)


def test_nos_segmentos_igual_ao_np_cross():
    """_nos_segmentos com o produto vetorial à mão dá o mesmo booleano da conta com np.cross (bit a bit)."""
    rng = np.random.default_rng(9)
    for _ in range(300):
        n = int(rng.integers(1, 40))
        A = rng.normal(size=(n, 3)) * 10 ** rng.uniform(-1, 4)
        B = A + rng.normal(size=(n, 3)) * 10 ** rng.uniform(-1, 4)
        p = A[0] + (B[0] - A[0]) * rng.uniform(-0.1, 1.1) + rng.normal(size=3) * rng.uniform(0, 2)
        V = B - A
        L = np.linalg.norm(V, axis=1)
        U = V / L[:, None]
        s = np.einsum("ij,ij->i", p - A, U)
        d = np.linalg.norm(np.cross(p - A, U), axis=1)
        ref = (s >= -1.0) & (s <= L + 1.0) & (d <= 1.0)
        assert np.array_equal(MB._nos_segmentos(p, A, B, 1.0), ref)


def _com_esboco_parcial():
    """Esboço já com linhas de perfil (modelo reaberto) e barras novas depois: sobrepostas, colineares, repetidas."""
    m = _caso_dificil()
    MB.linhas_das_barras(m)
    sec = next(iter(m.secoes))
    rng = np.random.default_rng(11)
    js = list(m.juntas)
    for _ in range(80):
        a, b = (int(x) for x in rng.choice(js, 2, replace=False))
        M.adicionar_barra(m, a, b, sec)
        pa, pb = m.juntas[a], m.juntas[b]
        c = M.adicionar_no(m, *(pa + 0.5 * (pb - pa)))
        if c != a:
            M.adicionar_barra(m, a, c, sec)
    return m


def test_lote_das_ja_cobertas_igual_ao_antigo():
    """Rodada 2 de tempo: as barras já cobertas pelas linhas de antes saem num teste em lote; rodada 7: as demais
    também (pares em lote + laço só de decisões) — o mesmo resultado do algoritmo antigo."""
    for m in (_com_esboco_parcial(), andaime_grande(5, 2, 4, n_combos=1)):
        if not esboco_do_modelo(m)["linhas"]:
            MB.linhas_das_barras(m)                     # esboço completo: todas as barras saem pelo lote
        ref, antes = copy.deepcopy(m), len(esboco_do_modelo(m)["linhas"])
        n = MB.linhas_das_barras(m)
        _referencia(ref)
        assert _linhas(m) == _linhas(ref)
        assert n == len(esboco_do_modelo(m)["linhas"]) - antes


def test_reabrir_nao_testa_barra_a_barra(monkeypatch):
    """Modelo com esboço completo (reaberto): nenhuma busca em lote — tempo-59: as barras com linha de pontas iguais
    saem por _linha_igual (antes, 1 busca contra as linhas de antes)."""
    m = andaime_grande(6, 3, 4, n_combos=1)
    MB.linhas_das_barras(m)
    n = {"lote": 0}
    orig = MB._cobertos

    def lote(*a):
        n["lote"] += 1
        return orig(*a)
    monkeypatch.setattr(MB, "_cobertos", lote)
    assert MB.linhas_das_barras(m) == 0
    assert n == {"lote": 0}


def test_pares_caixa_contem_todos_os_pares_da_caixa():
    """Superconjunto: todo ponto dentro da caixa (± r) de um segmento sai como par — caixas pequenas, grandes
    (acima de CAIXA_MAX células) e pontos na borda das células."""
    rng = np.random.default_rng(5)
    for h, escala in ((200.0, 3000.0), (50.0, 20000.0), (1000.0, 500.0)):
        P = np.round(rng.uniform(-escala, escala, (400, 3)) / h) * h + rng.choice([0.0, 1e-9, -1e-9, 0.7], (400, 3))
        A = P[rng.integers(0, 400, 150)]
        B = A + rng.normal(size=(150, 3)) * rng.choice([1.0, h, 10 * h], (150, 1))
        r = 1.5
        ip, iseg = MB.pares_caixa(P, A, B, h, r)
        dados = set(zip(ip.tolist(), iseg.tolist()))
        lo, hi = np.minimum(A, B) - r, np.maximum(A, B) + r
        dentro = np.all((P[:, None, :] >= lo[None]) & (P[:, None, :] <= hi[None]), axis=2)
        assert set(zip(*np.nonzero(dentro))) <= dados
        assert len(dados) == len(ip)                    # sem par repetido


def test_membros_continua_com_as_mesmas_funcoes():
    """membros.py dividido (rodada 7): nucleo.esboco e adotar usam linhas_barras; _no_segmento fica em membros."""
    from nucleo import esboco as S
    from nucleo.esboco_modelo import adotar, membros
    assert S.linhas_das_barras is MB.linhas_das_barras is adotar.linhas_das_barras
    assert callable(membros._no_segmento)


def test_limites_e_barras_curtas_iguais_as_contas_por_barra():
    """Rodada 9: limites das células e o teste "barra curta" em lote dão o mesmo da conta por barra (copiada)."""
    import numpy as np
    from nucleo.esboco_modelo import grade as G
    rng = np.random.default_rng(4)
    J = rng.uniform(-5000, 5000, (3000, 2, 3))
    J[:500, 1] = J[:500, 0] + rng.normal(size=(500, 3)) * 0.6          # perto da tolerância
    J[500:510, 1] = J[500:510, 0]
    J[510, 1] = J[510, 0] + np.array([1.0, 0.0, 0.0])                   # exatamente na tolerância
    h, r = 777.0, np.sqrt(2.0) * 1.001 + 1e-9
    LO, HI = G.limites_celulas(J[:, 0], J[:, 1], h, r)
    curta = G.barras_curtas(J, 1.0)
    for k, (a, b) in enumerate(J):
        lo = np.floor((np.minimum(a, b) - r) / h).astype(np.int64)
        hi = np.floor((np.maximum(a, b) + r) / h).astype(np.int64)
        assert np.array_equal(lo, LO[k]) and np.array_equal(hi, HI[k])
        assert G.celulas_perto(a, b, h, r) == G.celulas_perto(a, b, h, r, (LO[k], HI[k]))
        assert bool(curta[k]) == bool(np.linalg.norm(b - a) <= 1.0)
