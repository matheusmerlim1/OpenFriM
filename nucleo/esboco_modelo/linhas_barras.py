"""Barras do modelo → linhas de esboço com o perfil (linhas_das_barras; saiu de membros.py, que estava no limite de
400 linhas). Rodada 7 de tempo (23/dez): o laço barra a barra (grade.candidatos + _cobre + grade.por, ~0,6 s ao
abrir o andaime de 17 mil barras, 6 700 linhas novas) virou contas em lote + um laço Python só com as decisões.

Por que dá o mesmo resultado: no laço antigo, uma barra só podia ser coberta por um segmento listado na célula da
sua ponta I, e a grade é conservadora (todo ponto a ≤ tol do segmento cai numa célula marcada). Logo "coberta" =
"_cobre verdadeiro contra algum segmento já posto" — a grade só poupava contas. Aqui os pares (barra, segmento) que
PODEM dar _cobre verdadeiro saem de uma vez (célula da ponta I dentro da caixa de células do segmento, um
superconjunto), o teste exato é o mesmo (_nos_segmentos linha a linha, as mesmas contas) e o laço final decide na
mesma ordem: coberta por linha nova de barra anterior ou por linha sem perfil já adotada → pula; senão a 1ª linha
sem perfil livre que cobre (menor índice = a 1ª da lista da célula) e tem o mesmo comprimento é adotada; senão
linha nova (id, a, b, perfil). Conferido contra o laço antigo em testes/test_tempo_linhas_das_barras.py."""
from __future__ import annotations

import numpy as np

from nucleo.esboco_modelo.linhas import esboco_do_modelo

CAIXA_MAX = 64            # células na caixa do segmento; acima disso, o segmento testa os pontos pela caixa direto


def pares_caixa(P, A, B, h: float, r: float) -> tuple[np.ndarray, np.ndarray]:
    """Pares (ponto, segmento) com a célula do ponto (floor(P/h), a de GradeSegmentos.candidatos) dentro da caixa de
    células do segmento alargado de r (limites_celulas) — contém todo par em que o ponto fica a ≤ r do segmento."""
    from nucleo.esboco_modelo.grade import chave_celulas, limites_celulas
    P = np.asarray(P, float).reshape(-1, 3)
    A = np.asarray(A, float).reshape(-1, 3)
    B = np.asarray(B, float).reshape(-1, 3)
    if not len(P) or not len(A):
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    CP = np.floor(P / h).astype(np.int64)
    lo, hi = limites_celulas(A, B, h, r)
    nn = hi - lo + 1
    n = np.prod(nn, axis=1)
    grande = n > CAIXA_MAX
    chave = chave_celulas(CP, lo, hi)
    if chave is None:                                            # chave não cabe em int64: todos pela caixa
        grande[:] = True
    ip, iseg = [], []
    pq = np.flatnonzero(~grande)
    if len(pq):
        ordem = np.argsort(chave(CP), kind="stable")
        kp = chave(CP)[ordem]
        rep = n[pq]
        seg = np.repeat(pq, rep)
        t = np.arange(len(seg)) - np.repeat(np.cumsum(rep) - rep, rep)
        ny, nz = nn[seg, 1], nn[seg, 2]
        cel = lo[seg] + np.stack([t // (ny * nz), (t // nz) % ny, t % nz], axis=1)
        kc = chave(cel)
        ini = np.searchsorted(kp, kc, "left")
        cnt = np.searchsorted(kp, kc, "right") - ini
        iseg.append(np.repeat(seg, cnt))
        ip.append(ordem[np.repeat(ini, cnt) + np.arange(int(cnt.sum())) - np.repeat(np.cumsum(cnt) - cnt, cnt)])
    for s in np.flatnonzero(grande).tolist():
        k = np.flatnonzero(np.all((CP >= lo[s]) & (CP <= hi[s]), axis=1))
        ip.append(k)
        iseg.append(np.full(len(k), s, np.int64))
    if not ip:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    return np.concatenate(ip).astype(np.int64), np.concatenate(iseg).astype(np.int64)


def _cobre_pares(a, c, A, B, tol) -> np.ndarray:
    """_cobre linha a linha: o segmento A[k]–B[k] contém os pontos a[k] e c[k] (o mesmo filtro de caixa e as mesmas
    contas de _nos_segmentos)."""
    out = np.zeros(len(A), bool)
    if not len(A):
        return out
    lo = np.minimum(A, B) - tol
    hi = np.maximum(A, B) + tol
    k = np.flatnonzero(np.all((a >= lo) & (a <= hi) & (c >= lo) & (c <= hi), axis=1))
    if len(k):
        out[k] = _nos_segmentos(a[k], A[k], B[k], tol) & _nos_segmentos(c[k], A[k], B[k], tol)
    return out


def _cobertos(J, A, B, h, r, tol) -> dict[int, list[int]]:
    """{barra: [segmentos que a cobrem, em ordem crescente]} (J[k] = pontas da barra k)."""
    ib, iseg = pares_caixa(J[:, 0], A, B, h, r)
    if not len(ib):
        return {}
    ok = _cobre_pares(J[ib, 0], J[ib, 1], A[iseg], B[iseg], tol)
    out: dict[int, list[int]] = {}
    for b, s in zip(ib[ok].tolist(), iseg[ok].tolist()):
        out.setdefault(b, []).append(s)
    for v in out.values():
        v.sort()
    return out


def _linha_igual(J, A, B) -> np.ndarray:
    """Barras com as pontas byte a byte iguais às de uma linha (em qualquer ordem) de comprimento > 0 e finita: para
    essas _cobre é verdadeiro sem conta (ponta sobre ponta: s = 0 ou L, d = 0) — é o caso de todo projeto salvo
    (cada barra já tem a sua linha). tempo-59: andaime de 11 mil barras, _cobertos 30 ms → ~3 ms."""
    out = np.zeros(len(J), bool)
    if not len(A) or not len(J):
        return out
    ok = np.all(np.isfinite(A), axis=1) & np.all(np.isfinite(B), axis=1) & np.any(A != B, axis=1)
    tipo = np.dtype((np.void, 48))

    def chaves(X):
        return np.ascontiguousarray(X, dtype=float).view(tipo).ravel().tolist()
    conj = set(chaves(np.concatenate([A[ok], B[ok]], axis=1)))
    for X in (J.reshape(-1, 6), J[:, ::-1].reshape(-1, 6)):
        out |= np.fromiter((k in conj for k in chaves(X)), bool, len(J))
    return out


def linhas_das_barras(m, tol: float = 1.0) -> int:
    """Toda barra do modelo (aberta do SAP2000, criada na aba Barras, importada) passa a ter uma linha de esboço
    com o perfil dela — assim dá para selecionar, trocar o perfil ou apagar pelo esboço. Devolve quantas entraram."""
    from nucleo.esboco_modelo.grade import GradeSegmentos, barras_curtas, tamanho_celula
    e = esboco_do_modelo(m)
    ls = e["linhas"]
    nb = len(m.barras)
    if not nb:
        return 0
    J = np.array([m.juntas[b[k]] for b in m.barras.values() for k in ("i", "j")], float).reshape(-1, 2, 3)
    r = np.sqrt(2.0) * tol * 1.001 + 1e-9               # ponto "na linha": a ≤ tol do eixo e ≤ tol além da ponta
    h = GradeSegmentos(tamanho_celula(J[:, 0], J[:, 1], tol), r).h
    com = [ln for ln in ls if ln["perfil"]]
    A0 = np.array([ln["a"] for ln in com], float).reshape(-1, 3)
    B0 = np.array([ln["b"] for ln in com], float).reshape(-1, 3)
    ja = _linha_igual(J, A0, B0)                         # já cobertas pelas linhas com perfil de antes
    resto = np.flatnonzero(~ja)
    if len(resto):
        ja[resto[list(_cobertos(J[resto], A0, B0, h, r, tol))]] = True
    sem = [ln for ln in ls if not ln["perfil"]]
    SA = np.array([ln["a"] for ln in sem], float).reshape(-1, 3)
    SB = np.array([ln["b"] for ln in sem], float).reshape(-1, 3)
    R = np.flatnonzero(~(barras_curtas(J, tol) | ja))
    if not len(R):
        return 0
    JR = J[R]
    por_barra = _cobertos(JR, JR[:, 0], JR[:, 1], h, r, tol)    # índices em R (linha nova de outra barra)
    por_sem = _cobertos(JR, SA, SB, h, r, tol)                  # índices em sem
    livre = [True] * len(sem)
    propria = [False] * len(R)                                   # a barra R[k] ganhou linha nova
    bs = list(m.barras.values())
    n = 0
    for k, kb in enumerate(R.tolist()):
        cs = por_sem.get(k, ())
        if any(propria[q] for q in por_barra.get(k, ()) if q < k) or any(not livre[s] for s in cs):
            continue
        b = bs[kb]
        s0 = next((s for s in cs if livre[s]), None)
        a, c = J[kb, 0], J[kb, 1]
        if s0 is not None and np.linalg.norm(SB[s0] - SA[s0]) - np.linalg.norm(c - a) <= tol:
            sem[s0]["perfil"] = b["secao"]                    # a linha sem perfil era exatamente esta barra
            livre[s0] = False
            continue
        ls.append({"id": e["prox_id"], "a": np.asarray(m.juntas[b["i"]], float).copy(),
                   "b": np.asarray(m.juntas[b["j"]], float).copy(),
                   "plano": "Modelo", "perfil": b["secao"], "construcao": False, "centro": False})
        e["prox_id"] += 1                              # id direto: nova_linha chamaria garantir() a cada linha (O(n²))
        propria[k] = True
        n += 1
    return n


def _cobre(a, c, A, B, tol) -> np.ndarray:
    """Segmentos A[k]–B[k] que contêm os dois pontos a e c. Antes, filtro pela caixa envolvente (barato), para o
    teste exato só rodar nos poucos candidatos — andaime de milhares de tubos abre em fração de segundo."""
    lo = np.minimum(A, B) - tol
    hi = np.maximum(A, B) + tol
    k = np.flatnonzero(np.all((a >= lo) & (a <= hi) & (c >= lo) & (c <= hi), axis=1))
    out = np.zeros(len(A), bool)
    if len(k):
        out[k] = _nos_segmentos(a, A[k], B[k], tol) & _nos_segmentos(c, A[k], B[k], tol)
    return out


def _nos_segmentos(p, A, B, tol) -> np.ndarray:
    """_no_segmento de um ponto contra vários segmentos A[k]–B[k] de uma vez (segmento nulo → False)."""
    V = B - A
    L = np.linalg.norm(V, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        U = V / L[:, None]
        W = p - A
        s = np.einsum("ij,ij->i", W, U)
        # produto vetorial à mão: as mesmas contas do np.cross (bit a bit), sem o custo dele por chamada (17/dez)
        C = np.empty_like(W)
        C[:, 0] = W[:, 1] * U[:, 2] - W[:, 2] * U[:, 1]
        C[:, 1] = W[:, 2] * U[:, 0] - W[:, 0] * U[:, 2]
        C[:, 2] = W[:, 0] * U[:, 1] - W[:, 1] * U[:, 0]
        d = np.linalg.norm(C, axis=1)
        return (s >= -tol) & (s <= L + tol) & (d <= tol)
