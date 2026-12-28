"""1ª ordem, 2ª ordem e matrizes da flambagem do solver interno sobre a Estrutura em lote (nucleo/solver_lote): a
mesma conta do solver.py (que chama estas funções quando o modelo não tem casca nem diafragma), com a fatoração
guardada por estrutura e apoios — combinações seguintes só resolvem com a fatoração pronta — e a rigidez geométrica
esparsa. Até GDL_ESPARSO graus de liberdade a solução é densa (LU do LAPACK, a mesma do numpy.linalg.solve);
acima, LU esparsa (SuperLU), como antes."""
from __future__ import annotations

import numpy as np

from . import solver_lote as SL
from .modelo import Modelo, Resultados


def _restricoes(mod: Modelo, plano: bool) -> np.ndarray:
    restr = np.array([r for no in mod.nos for r in no.restricao], bool).reshape(-1)
    if plano:
        restr = restr.copy()
        for g in (2, 3, 4):
            restr[g::6] = True
    return restr


def _penalizados(mod: Modelo, ndof: int) -> np.ndarray:
    pen = np.zeros(ndof, bool)
    for a, b, gdl in getattr(mod, "vinculos", None) or []:
        for g, v in enumerate(gdl):
            if v:
                pen[6 * (a - 1) + g] = pen[6 * (b - 1) + g] = True
    from .molas_par import penalizados
    penalizados(mod, pen)                        # apoio nos eixos locais do nó (erros-25)
    return pen


def livres(mod: Modelo, est: SL.Estrutura, restr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(livre, sem_rig): GDL livres sem os sem rigidez (travados para não ficar singular)."""
    livre = ~restr
    sem = SL.sem_rigidez(np.abs(est.K.diagonal()), est.ref, livre, _penalizados(mod, est.ndof))
    return livre & ~sem, sem


def fatorar(K, livre: np.ndarray, esparsa: bool, fixa: bool = False):
    """Função b → K[livre, livre]⁻¹·b. Mecanismo sem carga (pivô ~0) → GDL travado por mola (nucleo/mecanismos;
    a função ganha .travados); singular de verdade → numpy.linalg.LinAlgError (como o numpy.linalg.solve/SuperLU).
    fixa = K não muda depois (a da Estrutura guardada): a cópia de K[livre, livre] não fica com a fatoração (r51)."""
    if not livre.any():
        return lambda b: np.zeros_like(b)
    if esparsa:
        from .molde_esparso import submatriz
        A = submatriz(K, livre)                  # r55: = K[livre][:, livre].tocsc(); 2ª ordem: pelo molde

        def fn(a):                               # r51: a cópia de K[livre, livre] não fica guardada (refeita);
            if a is not A or not fixa:           # outra matriz (mecanismo travado por mola): guardada, como antes
                return lu_simetrica(a)
            return lu_simetrica(a, refazer=lambda: K[livre][:, livre].tocsc(), produto=lambda x: _produto(K, livre, x))
    else:
        Kd = K.toarray() if hasattr(K, "toarray") else K
        A = Kd[np.ix_(livre, livre)]
        fn = _lu_densa
    from .mecanismos import travado
    try:
        resolve = fn(A)
    except np.linalg.LinAlgError:
        return travado(A, fn)
    if getattr(resolve, "pivo_pequeno", False):  # fatorou só por arredondamento: o mecanismo dá ruído no desloc.
        try:
            return travado(A, fn, reserva=resolve)
        except np.linalg.LinAlgError:
            return resolve
    return resolve


def _produto(K, livre: np.ndarray, x: np.ndarray) -> np.ndarray:
    """K[livre, livre]·x sem a cópia de K[livre, livre]: (K·x completo, zero nos presos)[livre] (r51)."""
    xc = np.zeros((K.shape[0],) + x.shape[1:], dtype=np.result_type(K.dtype, x.dtype))
    xc[livre] = x
    return (K @ xc)[livre]


def _lu_densa(A):
    """LU do LAPACK (zero exato no pivô → LinAlgError); pivô ~0 (mecanismo) → a função ganha .pivo_pequeno."""
    from scipy.linalg.lapack import dgetrf, dgetrs
    from .inercia import negativos_densa
    from .mecanismos import pivos_pequenos
    lu, piv, info = dgetrf(A)
    if info > 0:
        raise np.linalg.LinAlgError("Singular matrix")

    def resolve(b):
        x, _ = dgetrs(lu, piv, b)
        return x
    resolve.pivo_pequeno = bool(pivos_pequenos(lu, A).size)
    resolve.negativos = lambda: negativos_densa(A)        # inércia, só quando pedida (2ª ordem: nucleo/inercia)
    return resolve


TOL_RESIDUO = 1e-9
CONFERIDAS = 3          # soluções conferidas pelo resíduo antes de confiar na LU simétrica (r29)
ORDEM_NOS = True        # r32: ordem no grafo dos nós (nucleo.ordem_nos); False = MMD direto na matriz (testes)


def fator_simetrico(A, nos=None) -> tuple:
    """(LU simétrica ou None se a fatoração falhou, ‖A‖∞) — a 1ª parte de lu_simetrica, guardável: a mesma matriz
    com outro lado direito (flambagem de várias combinações da mesma malha, nucleo.flambagem_esparsa) não refatora.
    Matriz grande com nós: ordem MMD no grafo dos nós e a matriz sem os zeros explícitos (nucleo.ordem_nos, r32:
    metade da memória reservada pelo SuperLU). nos = nó de cada coluna (casca-3, ordem_nos.ordem)."""
    from .ordem_nos import Caixa, fatorar as fatorar_nos, matriz
    from .superlu_dono import splu
    X = A                                          # tempo-57: Caixa (com nos) = A solta antes da LU grande
    del A
    if isinstance(X, Caixa) and nos is None:
        X = X.matriz()
    M = X.A if isinstance(X, Caixa) else X
    norma = float(abs(M).sum(axis=1).max()) if M.shape[0] else 0.0   # r56: antes da LU (a cópia |A| não soma ao pico)
    del M
    lu = None
    if ORDEM_NOS:
        try:
            lu = fatorar_nos(X, splu, nos)
        except RuntimeError:                       # pivô nulo nessa ordem: a de antes decide
            lu = None
    if lu is None:
        try:
            lu = splu(matriz(X), permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
        except RuntimeError:
            lu = None
    return lu, norma


def lu_simetrica(A, fator: tuple | None = None, refazer=None, produto=None):
    """Função b → A⁻¹·b da rigidez esparsa (simétrica): SuperLU em modo simétrico (ordem MMD de A + Aᵀ, pivô na
    diagonal) — 22/dez: o mesmo sistema com muito menos preenchimento (andaime de 57 mil GDL: 1,5 → 0,13 s; de 178
    mil: 17 s → ~1 s). Cada solução é conferida pelo resíduo (‖A·x − b‖ ≤ 1e-9·(‖A‖·‖x‖ + ‖b‖)); se não passar
    (matriz indefinida, pivô ruim) ou a fatoração falhar, volta à LU com pivoteamento parcial de antes (COLAMD), que
    fica para as soluções seguintes. Depois de CONFERIDAS soluções aprovadas (lado direito não nulo) a LU é estável
    e as seguintes só conferem se são finitas (r29: o A·x de cada iteração do ARPACK na flambagem, ~13 % do
    resolver). A diferença para a LU de antes é de arredondamento (~1e-11 relativo).
    Singular → numpy.linalg.LinAlgError, como antes. fator = fator_simetrico(A) já feito (o estado da volta à LU
    antiga é sempre novo: igual a fatorar de novo). r51 (memória): com refazer() = a mesma A e produto(x) = A·x
    feito sem ela, a cópia de A não fica com a fatoração (andaime de 19 mil barras: ~100 MB) — volta só se a LU
    antiga for pedida."""
    from .superlu_dono import splu                 # feita e solta na mesma thread (memória volta; rodada 11)
    lu, norma_a = fator_simetrico(A) if fator is None else fator
    estado = {"lu": lu, "antiga": None, "ok": 0, "A": A}
    n = A.shape[0]
    del A                                        # só em estado["A"] (as funções abaixo não guardam a matriz)
    if refazer is not None and produto is not None:
        estado["A"] = None

    def matriz():
        if estado["A"] is None:
            estado["A"] = refazer()
        return estado["A"]

    def antiga():
        if estado["antiga"] is None:
            try:
                estado["antiga"] = splu(matriz())
            except RuntimeError as e:
                raise np.linalg.LinAlgError(str(e)) from None
            estado["lu"] = None
        return estado["antiga"].solve

    def resolve(b):
        lu = estado["lu"]
        if lu is None:
            return antiga()(b)
        x = lu.solve(b)
        if estado["ok"] >= CONFERIDAS:           # a LU já passou na conferência: só os números finitos
            if np.all(np.isfinite(x)):
                return x
            return antiga()(b)
        r = (produto(x) if produto is not None else matriz() @ x) - b
        bmax = float(np.abs(b).max(initial=0.0))
        lim = TOL_RESIDUO * (norma_a * float(np.abs(x).max(initial=0.0)) + bmax)
        if np.all(np.isfinite(x)) and float(np.abs(r).max(initial=0.0)) <= lim:
            estado["ok"] += 1 if bmax > 0 else 0
            return x
        return antiga()(b)
    if estado["lu"] is None:
        antiga()                                 # singular: o erro sobe já na fatoração, como antes
    from .inercia import negativos_superlu
    resolve.negativos = lambda: negativos_superlu(estado["lu"], n)   # inércia, só quando pedida
    return resolve


def _fatoracao(mod: Modelo, est: SL.Estrutura, restr: np.ndarray):
    """(livre, sem_rig, resolve) guardados na estrutura por conjunto de apoios (estados de 2 apoios no máximo)."""
    ch = restr.tobytes()
    with est.trava:
        if est.lu is None:
            est.lu = {}
        if ch not in est.lu:
            livre, sem = livres(mod, est, restr)
            est.lu[ch] = (livre, sem, fatorar(est.K, livre, est.ndof > SL.GDL_ESPARSO, fixa=True))
            while len(est.lu) > 2:
                est.lu.pop(next(iter(est.lu)))
        return est.lu[ch]


def _k_livre_restr(est: SL.Estrutura, restr: np.ndarray, livre: np.ndarray):
    """K[livre][:, restr] (a mesma matriz, guardada por conjunto de apoios: ~5 ms por combinação num andaime de
    114 mil GDL)."""
    ch = (restr.tobytes(), livre.tobytes())
    with est.trava:
        g = est.__dict__.setdefault("_k_lr", {})
        if ch not in g:
            g[ch] = est.K[livre][:, restr]
            while len(g) > 2:
                g.pop(next(iter(g)))
        return g[ch]


def resolver_1a(mod: Modelo, tipo: str = "1a-elastica", est: SL.Estrutura | None = None) -> Resultados:
    est = SL.estrutura(mod) if est is None else est
    F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
    w = np.array([b.carga_unif for b in mod.barras], float).reshape(-1, 3)
    from .temperatura_barra import do_modelo
    tmp = do_modelo(mod)                         # α·ΔT ou (m, 3) com o gradiente (erros-16)
    pres = np.array([v for no in mod.nos for v in no.recalque], float).reshape(-1)
    dw = np.array([b.carga_var for b in mod.barras], float).reshape(-1, 3)
    return resolver_1a_arrays(mod, est, _restricoes(mod, SL.plano(mod)), F, pres, w, tmp, tipo, dw)


def resolver_1a_arrays(mod, est: SL.Estrutura, restr: np.ndarray, F: np.ndarray, pres: np.ndarray, w: np.ndarray,
                       tmp: np.ndarray, tipo: str = "1a-elastica", dw: np.ndarray | None = None) -> Resultados:
    """resolver_1a com as cargas em arrays (F e pres: 6·n; w: (m, 3); tmp: (m)) — a mesma conta, também para a malha
    leve das combinações (nucleo/sap/malha_leve), que não monta o Modelo. mod = malha (ou molde) com os apoios e os
    vínculos (só a geometria é lida)."""
    livre, sem, resolve = _fatoracao(mod, est, restr)
    F, f = est.cargas_arrays(F, w, tmp, dw)
    d = np.zeros(est.ndof)
    d[restr] = pres[restr]
    rhs = F[livre] - _k_livre_restr(est, restr, livre) @ d[restr]
    with est.trava:                              # SuperLU.solve não é garantidamente reentrante
        d[livre] = resolve(rhs)
        emp = empurrados(livre, sem, resolve, F)
    R = est.K @ d - F
    R[livre] = 0.0
    R[sem] = 0.0
    n = est.n
    res = _travados(Resultados(tipo=tipo, fator_carga=1.0, desloc=d.reshape(n, 6), reacoes=R.reshape(n, 6),
                               esforcos=est.esforcos(d, f)), livre, resolve)
    res.empurrados = emp
    return res


def empurrados(livre: np.ndarray, sem, resolve, F: np.ndarray) -> list[int]:
    """GDL globais de mecanismo que recebem carga (erros-22): os empurrados na fatoração (nucleo/mecanismos) e os
    sem rigidez (fora dos livres) com carga — a carga neles não entra no resultado, como no SAP2000 (aviso)."""
    out = np.flatnonzero(livre)[list(getattr(resolve, "empurrados", None) or [])].tolist()
    if sem is not None and np.any(sem):
        a = np.abs(F).reshape(len(F), -1).max(axis=1)
        out += np.flatnonzero(sem & (a > 1e-9 * max(float(a.max(initial=0.0)), 1e-300))).tolist()
    return sorted(set(out))


def _travados(res: Resultados, livre: np.ndarray, resolve) -> Resultados:
    """res.travados = GDL globais de mecanismo sem carga travados na fatoração (nucleo/mecanismos), para o aviso."""
    t = getattr(resolve, "travados", None)
    if t is not None and len(t):
        res.travados = np.flatnonzero(livre)[t].tolist()
    return res


def soma_com_zeros(K, G, guardado: dict | None = None):
    """K + G (CSR) com os mesmos valores da soma do scipy, mas guardando os zeros explícitos dos blocos 12×12 das
    barras (o K + G do scipy os tira): com o padrão completo dos blocos a ordem MMD da LU simétrica acha os nós
    indistinguíveis e preenche bem menos (r30: andaime de 213 mil GDL, 21 → 12 milhões de termos na LU, 1,7 → 0,7 s
    por iteração da 2ª ordem; o mesmo padrão da K da 1ª ordem). Padrão de G dentro do de K (o caso da KG das
    barras): os valores de G somados nas posições de K (guardado = dict da estrutura: as posições ficam para as
    iterações seguintes); senão, a união dos dois padrões."""
    K, G = K.tocsr(), G.tocsr()
    if K.has_canonical_format and G.has_canonical_format:
        pos = _posicoes(K, G, guardado if guardado is not None else {})
        if pos is not None:
            T = K.copy()
            T.data[pos] += G.data                       # o mesmo a + b da soma do scipy, posição a posição
            return T
    from scipy.sparse import coo_matrix
    linhas = np.concatenate([np.repeat(np.arange(K.shape[0]), np.diff(K.indptr)),
                             np.repeat(np.arange(G.shape[0]), np.diff(G.indptr))])
    return coo_matrix((np.concatenate([K.data, G.data]), (linhas, np.concatenate([K.indices, G.indices]))),
                      shape=K.shape).tocsr()


def _posicoes(K, G, guardado: dict):
    """Posição em K.data de cada termo de G (None = G tem termo fora do padrão de K)."""
    ch = (K.shape, K.nnz, G.nnz)
    g = guardado.get("soma")
    if g is not None and g[0] == ch and np.array_equal(g[1], K.indptr) and np.array_equal(g[2], K.indices) \
            and np.array_equal(g[3], G.indptr) and np.array_equal(g[4], G.indices):
        return g[5]
    n = np.int64(K.shape[1])
    chave_k = np.repeat(np.arange(K.shape[0], dtype=np.int64), np.diff(K.indptr)) * n + K.indices
    chave_g = np.repeat(np.arange(G.shape[0], dtype=np.int64), np.diff(G.indptr)) * n + G.indices
    pos = np.searchsorted(chave_k, chave_g)
    if len(pos) and (pos[-1] >= len(chave_k) or not np.array_equal(chave_k[np.minimum(pos, len(chave_k) - 1)],
                                                                    chave_g)):
        return None
    guardado["soma"] = (ch, K.indptr.copy(), K.indices.copy(), G.indptr.copy(), G.indices.copy(), pos)
    return pos


def resolver_2a(mod: Modelo, tol: float = 1e-6, max_iter: int = 50) -> Resultados:
    """P-Δ/P-δ iterado (K + KG(N)) até as forças normais convergirem — solver.resolver_2a_ordem com KG esparsa;
    trechos rígidos como na flambagem (nucleo/trecho_rigido) e KG sem o termo de torção (N·Ip/A), como o SAP2000:
    com ele o U sem offset saía 2 % acima do SAP2000 na P-Δ (24/dez)."""
    from .flambagem_esparsa import normais as normais_medias   # média das pontas I e J (SAP2000)
    from .trecho_rigido import normais, preparar
    r1 = resolver_1a(mod)
    mod, e_rig = preparar(mod)          # trecho rígido como na flambagem (SAP2000); sem ele, o mesmo modelo
    est = SL.estrutura(mod)
    restr = _restricoes(mod, SL.plano(mod))
    livre, _, _ = _fatoracao(mod, est, restr)
    F, f = est.cargas(mod)
    pres = np.array([v for no in mod.nos for v in no.recalque], float).reshape(-1)
    N = normais_medias(r1.esforcos)
    esparsa = est.ndof > SL.GDL_ESPARSO
    from .links_pdelta import iterar, somar as somar_links
    from .molde_esparso import guardando
    N, d_lk = iterar(mod, est.K, N, r1.desloc)           # P-Δ dos links de mola (erros-27): P do link junto do N
    for _ in range(max_iter):
        kg = est.kg(normais(N[:len(mod.barras)], e_rig), torcao=False)     # sem a torção, como o SAP2000 (24/dez)
        kgl = somar_links(mod, est.K, est._esparsa(SL.girar(est.R, kg)), d_lk)
        Kt = soma_com_zeros(est.K, kgl, est.__dict__.setdefault("_soma_kg", {}))
        d = np.zeros(est.ndof)
        d[~livre] = pres[~livre]
        resolve = None                  # a LU da iteração anterior sai antes da nova (r31: não ficam 2 juntas)
        with guardando():               # r55: o mesmo padrão volta na próxima iteração/combinação (molde_esparso)
            resolve = fatorar(Kt, livre, esparsa)
        # r55: sem recalque (d nos presos = 0) o produto é +0 em tudo e F − (+0) = F bit a bit: sem Kt[livre][:, ~livre]
        d[livre] = resolve(F[livre] - Kt[livre][:, ~livre] @ d[~livre] if d[~livre].any() else F[livre])
        emp = empurrados(livre, None, resolve, F)
        esf = est.esforcos(d, f, kg)
        N_novo, d_lk = iterar(mod, est.K, normais_medias(esf), d)
        if np.abs(N_novo - N).max(initial=0.0) <= tol * max(np.abs(N_novo).max(initial=0.0), 1.0):
            N = N_novo
            break
        N = N_novo
    R = Kt @ d - F
    R[livre] = 0.0
    n = est.n
    res = _travados(Resultados(tipo="2a-elastica", fator_carga=1.0, desloc=d.reshape(n, 6),
                               reacoes=R.reshape(n, 6), esforcos=esf), livre, resolve)
    res.empurrados = sorted(set(emp) | set(getattr(r1, "empurrados", None) or []))
    neg = getattr(resolve, "negativos", None)    # K + KG indefinida = acima da carga crítica (nucleo/inercia)
    res.negativos = neg() if neg is not None else None
    return res


def matrizes_flambagem(mod: Modelo, N: np.ndarray, est: SL.Estrutura | None = None):
    """(K, KG, livre) esparsas para a flambagem: todos os GDL (sem o atalho do plano), KG sem torção."""
    est = SL.estrutura(mod) if est is None else est
    KG = est._esparsa(SL.girar(est.R, est.kg(N, torcao=False)))
    livre, _ = livres(mod, est, _restricoes(mod, False))
    return est.K, KG, livre
