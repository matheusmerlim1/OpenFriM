"""Restrições lineares (corpo rígido / diafragma das áreas, corpo rígido das pontas da análise em CASCAS, constraints
de terceiros) por ELIMINAÇÃO MESTRE-ESCRAVO no solver interno (casca-3, 27/dez) — no lugar da penalidade.

Motivo: com penalidade (areas.penalizar: fator × a diagonal) os corpos rígidos das pontas das barras em cascas
ficavam com 4,5e17 nas translações e as molas das rótulas por cima deles com ~1e21 nos giros, contra 6,6e5–1e12
na diagonal normal: a soma das reações do galpão em cascas dava 24 168 para 24 420 de carga (1 %) e mudar só a ordem
de eliminação da LU mudava os deslocamentos em 3,7 %.

Cada equação Σ c·u = 0 liga GDL; os GDL ligados por equações formam componentes. Em cada componente uns GDL viram
ESCRAVOS, escritos pelos outros (mestres): u_e = G·u_m. Com u = T·u' (T = identidade nos mestres, linhas G nos
escravos, colunas dos escravos nulas) a rigidez fica K' = Tᵀ K T e as cargas F' = Tᵀ F, no MESMO espaço de GDL (os
escravos saem dos livres, como um apoio). Exato: sem número grande, o equilíbrio fecha no arredondamento.

- caminho direto (corpo rígido/constraints em estrela): cada equação tem um GDL só dela (o do nó escravo, coef. 1);
- caminho geral (diafragma inclinado, nós em vários grupos): Gauss-Jordan na matriz densa do componente, pivô de
  coeficiente grande (giro pesado pelo tamanho do componente) e coluna com menos termos;
- GDL de apoio nunca é escravo; componente que só fecharia escravizando um apoio, ou grande demais para a conta
  densa (MAX_GDL), fica com a penalidade de antes (restantes)."""
from __future__ import annotations

import numpy as np

MAX_GDL = 1500          # componente maior (diafragma de laje com centenas de nós): fica na penalidade
TOL = 1e-10


class Eliminacao:
    """T (CSR ndof × ndof), escravo (bool ndof) e o que ficou na penalidade: grupos (nos, eqs) em restantes,
    vínculos e molas entre nós (penalidade) em vinculos / molas_par (as listas de mod sem os eliminados)."""

    def __init__(self, T, escravo: np.ndarray, restantes: list, vinculos: list, molas_par: list):
        self.T, self.escravo, self.restantes = T, escravo, restantes
        self.vinculos, self.molas_par = vinculos, molas_par
        self._Tt = T.T.tocsr()

    def reduzir(self, A):
        """Tᵀ A T (A esparsa → CSR canônica; densa → densa)."""
        if isinstance(A, np.ndarray):
            Td = self.T.toarray()
            return Td.T @ A @ Td
        B = (self._Tt @ A.tocsr() @ self.T).tocsr()
        B.sum_duplicates()
        B.sort_indices()
        return B

    def modelo(self, mod):
        """mod com os vínculos e molas entre nós que ficaram na penalidade (o resto lido do próprio mod)."""
        return _Restante(mod, self.vinculos, self.molas_par)

    def forca(self, F: np.ndarray) -> np.ndarray:
        return self._Tt @ F

    def expandir(self, d: np.ndarray) -> np.ndarray:
        """u = T·u' (vetor ou colunas de modos)."""
        return self.T @ d


class _Restante:
    """Vista de mod com vinculos / molas_par trocados (Eliminacao.modelo)."""

    def __init__(self, mod, vinculos, molas_par):
        self._mod, self.vinculos, self.molas_par = mod, vinculos, molas_par

    def __getattr__(self, nome):
        return getattr(self._mod, nome)


def _limpa(pares) -> list:
    """[(gdl, coef)] sem os coeficientes ~0 (somados por GDL)."""
    cmax = max((abs(v) for _, v in pares), default=0.0)
    termos: dict = {}
    for k, v in pares:
        if abs(v) > 1e-12 * cmax:
            termos[k] = termos.get(k, 0.0) + float(v)
    return list(termos.items())


def _equacoes(mod) -> list:
    """[(origem, [(gdl, coef)], equação original)]: origem ("g", grupo) de mod.restricoes_lin, ("v", i) dos
    vínculos (GDL iguais) e ("m", i) das molas entre nós com penalidade (apoio nos eixos locais, rótula da casca:
    e·(u_a − u_b) = 0 em cada direção presa — os autovetores de autovalor 1 de M = Σ e·eᵀ)."""
    out = []
    for gi, (nos, eqs) in enumerate(getattr(mod, "restricoes_lin", None) or []):
        for e in eqs:
            t = _limpa([(6 * (int(nos[i]) - 1) + int(g), v) for i, g, v in e])
            if t:
                out.append((("g", gi), t, e))
    for vi, (a, b, gdl) in enumerate(getattr(mod, "vinculos", None) or []):
        for g, v in enumerate(gdl):
            if v:
                out.append((("v", vi), [(6 * (a - 1) + g, 1.0), (6 * (b - 1) + g, -1.0)], g))
    for mi, (a, b, Mt, pen) in enumerate(getattr(mod, "molas_par", None) or []):
        if pen is not True or len(Mt) != 36:
            continue
        M = np.array(Mt, float).reshape(6, 6)
        for s in (0, 3):
            w, V = np.linalg.eigh(M[s:s + 3, s:s + 3])
            for k in np.flatnonzero(w > 0.5):
                e = V[:, k]
                t = _limpa([(6 * (a - 1) + s + j, e[j]) for j in range(3)] +
                           [(6 * (b - 1) + s + j, -e[j]) for j in range(3)])
                if t:
                    out.append((("m", mi), t, None))
    return out


def _componentes(eqs: list, ndof: int) -> list[list[int]]:
    """Índices das equações de cada componente (GDL ligados pelas equações)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    a, b = [], []
    for _, t, _ in eqs:
        d0 = t[0][0]
        for d, _ in t[1:]:
            a.append(d0)
            b.append(d)
    G = coo_matrix((np.ones(len(a)), (a, b)), shape=(ndof, ndof))
    _, lab = connected_components(G, directed=False)
    comp: dict = {}
    for k, (_, t, _) in enumerate(eqs):
        comp.setdefault(int(lab[t[0][0]]), []).append(k)
    return list(comp.values())


def _direto(termos: list, restr: np.ndarray):
    """[(escravo, [(mestre, g)])] se cada equação tem um GDL só dela (fora de apoio, coeficiente ≥ ½ do maior);
    None se não."""
    cont: dict = {}
    for t in termos:
        for d, _ in t:
            cont[d] = cont.get(d, 0) + 1
    out = []
    for t in termos:
        cmax = max(abs(v) for _, v in t)
        esc = next(((d, v) for d, v in t if cont[d] == 1 and not restr[d] and abs(v) >= 0.5 * cmax), None)
        if esc is None:
            return None
        out.append((esc[0], [(d, -v / esc[1]) for d, v in t if d != esc[0]]))
    return out


def _geral(termos: list, restr: np.ndarray, X: np.ndarray | None):
    """Gauss-Jordan denso do componente: [(escravo, [(mestre, g)])] ou None (apoio escravo / grande demais)."""
    gdl = sorted({d for t in termos for d, _ in t})
    n = len(gdl)
    if n > MAX_GDL:
        return None
    col = {d: k for k, d in enumerate(gdl)}
    A = np.zeros((len(termos), n))
    for r, t in enumerate(termos):
        for d, v in t:
            A[r, col[d]] += v
    g = np.array(gdl)
    nos = np.unique(g // 6)
    L = 1.0
    if X is not None and len(nos) > 1:
        L = max(float(np.ptp(X[nos], axis=0).max()), 1.0)
    w = np.where(g % 6 >= 3, 1.0 / L, 1.0)                # giro × tamanho: coeficiente comparável à translação
    preso = restr[g]
    usados = np.zeros(n, bool)
    pivos = []
    for r in range(len(A)):
        s = np.abs(A[r]) * w
        ref = float(s.max(initial=0.0))
        cand = np.where(~usados & ~preso, s, 0.0)
        if ref == 0.0 or cand.max() <= TOL * ref:
            if ref > 0.0 and np.abs(A[r][preso]).max(initial=0.0) * 1.0 > TOL * float(np.abs(A[r]).max()):
                return None                                # só fecha escravizando um apoio: penalidade
            continue                                       # equação redundante
        bons = np.flatnonzero(cand >= 0.5 * cand.max())
        nnz = (np.abs(A[:, bons]) > TOL * ref).sum(axis=0)
        j = int(bons[np.argmin(nnz)])
        A[r] /= A[r, j]
        A[r, j] = 1.0
        outras = np.flatnonzero(A[:, j])
        outras = outras[outras != r]
        if outras.size:
            A[outras] -= np.outer(A[outras, j], A[r])
            A[outras, j] = 0.0
        usados[j] = True
        pivos.append((r, j))
    out = []
    for r, j in pivos:
        m = np.flatnonzero((np.abs(A[r]) > 1e-14) & ~usados)
        out.append((int(g[j]), [(int(g[k]), -float(A[r, k])) for k in m]))
    return out


def preparar(mod, restr: np.ndarray) -> Eliminacao | None:
    """Eliminacao das restrições de mod (restr = GDL presos em apoio, bool 6·n) ou None sem restrição eliminada."""
    from scipy.sparse import coo_matrix
    grupos = getattr(mod, "restricoes_lin", None) or []
    if not grupos:
        return None
    vinc, molas = list(getattr(mod, "vinculos", None) or []), list(getattr(mod, "molas_par", None) or [])
    ndof = 6 * len(mod.nos)
    eqs = _equacoes(mod)
    if not eqs:
        return None
    X = np.array([[n.x, n.y, n.z] for n in mod.nos], float)
    restr = np.asarray(restr, bool)
    escravo = np.zeros(ndof, bool)
    rel, sobra = [], set()
    for comp in _componentes(eqs, ndof):
        termos = [eqs[k][1] for k in comp]
        r = _direto(termos, restr)
        if r is None:
            r = _geral(termos, restr, X)
        if r is None:
            sobra.update(comp)
            continue
        rel += r
        for e, _ in r:
            escravo[e] = True
    if not rel:
        return None
    restantes, por_grupo, vsobra, msobra = [], {}, {}, set()
    for k in sorted(sobra):                             # o que ficou na penalidade
        (tipo, i), _, e = eqs[k]
        if tipo == "g":
            por_grupo.setdefault(i, []).append(e)
        elif tipo == "v":
            vsobra.setdefault(i, set()).add(e)
        else:
            msobra.add(i)
    for gi, lista in sorted(por_grupo.items()):
        nos, gq = grupos[gi]
        restantes.append((nos, lista if type(gq) is list else type(gq)(lista)))
    elim_v = {o[1] for o, _, _ in eqs if o[0] == "v"}
    vinc = [(a, b, tuple(g in vsobra[i] for g in range(len(gdl)))) if i in vsobra else (a, b, gdl)
            for i, (a, b, gdl) in enumerate(vinc) if i not in elim_v or i in vsobra]
    elim_m = {o[1] for o, _, _ in eqs if o[0] == "m"}
    molas = [m for i, m in enumerate(molas) if i not in elim_m or i in msobra]
    I = [int(d) for d in np.flatnonzero(~escravo)]
    J, V = list(I), [1.0] * len(I)
    for e, ms in rel:
        for m, c in ms:
            I.append(e)
            J.append(m)
            V.append(c)
    T = coo_matrix((V, (I, J)), shape=(ndof, ndof)).tocsr()
    return Eliminacao(T, escravo, restantes, vinc, molas)

