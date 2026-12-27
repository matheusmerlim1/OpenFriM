"""Montagem densa (matriz cheia) do solver interno, barra a barra: o caminho de antes do lote (nucleo/solver_lote).
Segue em uso nos modelos com casca ou diafragma/corpo rígido e como referência nos testes de igualdade do lote."""
from __future__ import annotations

import numpy as np

from .modelo import Modelo, Resultados
from .solver_lote_plano import plano as _plano   # pórtico plano XY: a mesma regra do solver em lote (r25)
from .solver import GDL_ESPARSO, _areas, _kg_barra, _sem_rigidez, _vinculos, dados_barra
from .solver_livre import negativos as _negativos, resolver as _resolver_livre


def _montar_esparsa(ndof: int, blocos: list, mod: Modelo, fator: float = 1e5, extra=None, el=None):
    """K esparsa (CSR) das barras (+ extra: CSR das cascas já montada) + vínculos por penalidade (mesma regra de
    _vinculos). el = restricoes_mestre.Eliminacao (casca-3): as restrições eliminadas saem da penalidade, K vira
    Tᵀ K T e vínculos/molas entre nós/molas de apoio entram depois, com a diagonal da K reduzida (transformados)."""
    from scipy.sparse import coo_matrix
    I = np.concatenate([np.repeat(d, len(d)) for d, _ in blocos]) if blocos else np.zeros(0, int)
    J = np.concatenate([np.tile(d, len(d)) for d, _ in blocos]) if blocos else np.zeros(0, int)
    V = np.concatenate([kg.ravel() for _, kg in blocos]) if blocos else np.zeros(0)
    K = coo_matrix((V, (I, J)), shape=(ndof, ndof)).tocsr()
    if extra is not None:
        K = K + extra
    grupos = getattr(mod, "restricoes_lin", None) if el is None else el.restantes
    d0 = None                                          # diagonal sem as penalidades: escala das molas (erros-34)
    if el is not None and grupos and getattr(el.modelo(mod), "molas_par", None):
        d0 = el.reduzir(K).diagonal().copy()           # a das molas que ficaram na penalidade, no espaço reduzido
    if grupos:                                         # diafragma/corpo por penalidade, esparsa (erros-28)
        dp = K.diagonal().copy()
        d0 = dp if el is None else d0
        K = _penalidades(K, grupos, fator, dp)
    if el is not None:
        K = el.reduzir(K)
        mod = el.modelo(mod)                           # vínculos/molas que ficaram na penalidade

    def somar(K, pi, pj, pv):
        A = coo_matrix((pv, (pi, pj)), shape=(ndof, ndof)).tocsr()
        return K + (A if el is None else el.reduzir(A))
    if getattr(mod, "vinculos", None):
        d = np.abs(K.diagonal())
        pi, pj, pv = [], [], []
        for a, b, gdl in mod.vinculos:
            for g, v in enumerate(gdl):
                if v:
                    ia, ib = 6 * (a - 1) + g, 6 * (b - 1) + g
                    kp = fator * max(d[ia], d[ib], 1.0)
                    pi += [ia, ib, ia, ib]
                    pj += [ia, ib, ib, ia]
                    pv += [kp, kp, -kp, -kp]
        K = somar(K, pi, pj, pv)
    from .molas_par import triplas as triplas_par
    pi, pj, pv = triplas_par(mod, K.diagonal(), d0=d0)   # molas entre nós e apoio local (erros-25; d0: erros-34)
    if pv:
        K = somar(K, pi, pj, pv)
    from .sapatas_molas import triplas
    mi, mj, mv = triplas(mod)                            # molas de apoio (sapatas, 22/dez)
    return somar(K, mi, mj, mv) if mv else K


def _penalidades(K, grupos, fator: float, d0):
    """K + a penalidade de cada grupo (areas.penalidade_esparsa; d0 = a mesma diagonal para todos), na ordem dos
    grupos. r52: cada grupo vai à 1ª CAMADA depois das de todos os grupos anteriores com GDL em comum; numa camada
    os grupos não se tocam (as CSR juntas sem soma nenhuma) e as camadas vão a K em ordem — cada termo de K recebe
    as mesmas parcelas na mesma ordem (bit a bit a soma grupo a grupo). Eram ~90 cópias da K inteira no galpão em
    cascas (45 312 cascas: 3,3 → ~0,1 s). Constraint de terceiros (eqs.esparsa, erros-31): as camadas até ela vão
    a K e ela usa a sua."""
    from .areas import penalidade_csr
    camadas: list = []
    ultima: dict = {}                     # GDL → última camada que o tocou
    for nos, eqs in grupos:
        pen = getattr(eqs, "esparsa", None)
        if pen is not None:
            K, camadas, ultima = _somar_camadas(K, camadas), [], {}
            K = pen(K, nos, eqs, fator, d0)
            continue
        A = penalidade_csr(K.shape, d0, nos, eqs, fator)
        if A is None:
            continue
        g = {6 * (nos[i] - 1) + k for e in eqs for i, k, _ in e}
        c = 1 + max((ultima.get(d, -1) for d in g), default=-1)
        if c == len(camadas):
            camadas.append([])
        camadas[c].append(A.tocoo())
        for d in g:
            ultima[d] = c
    return _somar_camadas(K, camadas)


def _somar_camadas(K, camadas: list):
    from scipy.sparse import coo_matrix
    for cam in camadas:
        if len(cam) == 1:
            K = K + cam[0].tocsr()
            continue
        dados = (np.concatenate([a.data for a in cam]), (np.concatenate([a.row for a in cam]),
                                                         np.concatenate([a.col for a in cam])))
        K = K + coo_matrix(dados, shape=K.shape).tocsr()
    return K


def _resolver(K: np.ndarray, F: np.ndarray) -> np.ndarray:
    """K·d = F; sistema grande por LU esparsa (a matriz de pórtico é quase toda zero). Singular → LinAlgError."""
    if len(K) <= GDL_ESPARSO:
        return np.linalg.solve(K, F)
    from scipy.sparse import csc_matrix
    from scipy.sparse.linalg import splu
    try:
        return splu(csc_matrix(K)).solve(F)
    except RuntimeError as e:
        raise np.linalg.LinAlgError(str(e)) from None


def resolver_1a(mod: Modelo, tipo: str = "1a-elastica", sistema: dict | None = None) -> Resultados:
    """1ª ordem pela montagem barra a barra (cascas, diafragmas, molas na ponta). sistema (r53) = dict guardado
    pela malha leve no molde das CASCAS (malha_leve.MalhaLeve.resolver_1a): combinações da mesma malha (mesma
    geometria, apoios e elementos; só as cargas mudam) usam a K, os GDL livres e a fatoração da 1ª — sem montar
    a K de novo, sem o hash das cascas e da matriz livre e sem as cópias de K (~0,8 s e ~0,6 GB transitórios no
    galpão em cascas). As mesmas matrizes e as mesmas contas com as cargas: o mesmo resultado, bit a bit."""
    n = len(mod.nos)
    ndof = 6 * n
    esparsa = ndof > GDL_ESPARSO      # casca também (22/dez); diafragma/corpo também (erros-28: eram densas)
    F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
    plano = _plano(mod)
    feito = sistema.get(plano) if sistema is not None and esparsa else None
    cache, blocos = [], []
    for b in mod.barras:
        k, f, T, L = dados_barra(mod, b)
        dofs = np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj]
        if feito is None:
            blocos.append((dofs, T.T @ k @ T))
        F[dofs] -= T.T @ f
        cache.append((k, f, T, dofs))
    pres = np.array([v for no in mod.nos for v in no.recalque])
    if feito is not None:
        K, livre, restr, sem_rig, Klr, resolve, el = feito
        F = F if el is None else el.forca(F)
        d = np.zeros(ndof)
        d[restr] = pres[restr]
        d[livre] = resolve(F[livre] - Klr @ d[restr])
        return _fim(mod, tipo, K, d if el is None else el.expandir(d), F, livre, sem_rig, cache)
    restr = _presos(mod, plano)
    el = _eliminacao(mod, restr)                 # casca-3: corpo rígido/diafragma por mestre-escravo
    if esparsa:                 # andaime com milhares de nós: a matriz cheia não cabe na memória (andaime real: 22 GB)
        from . import solver_casca_cache as CC     # cascas montadas e fatoração guardadas (rodada 5, 23/dez)
        K = _montar_esparsa(ndof, blocos, mod, extra=CC.cascas_esparsa(mod, ndof), el=el)
    else:
        K = _montar_densa(mod, blocos, ndof, el)
    del blocos
    livre = ~restr
    if el is not None:
        livre &= ~el.escravo
        F = el.forca(F)
    # GDL sem rigidez (ex.: rotação de nó só com barras rotuladas) → trava para não ficar singular
    sem_rig = _sem_rigidez(mod, K, livre)
    livre &= ~sem_rig
    d = np.zeros(ndof)
    d[restr] = pres[restr]
    if esparsa:
        Kl = K[livre]
        Klr = Kl[:, restr]
        A = Kl[:, livre].tocsc()
        del Kl
        resolve = CC.fatorada(A, *(_sem_copia(K, livre) if sistema is not None else (None, None)),
                              nos=np.flatnonzero(livre) // 6)      # casca-3: ordem MMD no grafo dos nós
        del A
        d[livre] = resolve(F[livre] - Klr @ d[restr])
        if sistema is not None:
            sistema[plano] = (K, livre, restr, sem_rig, Klr, resolve, el)
    else:
        Kff = K[np.ix_(livre, livre)]
        d[livre] = _resolver(Kff, F[livre] - K[np.ix_(livre, restr)] @ d[restr])
    return _fim(mod, tipo, K, d if el is None else el.expandir(d), F, livre, sem_rig, cache)


def _presos(mod: Modelo, plano: bool) -> np.ndarray:
    """GDL presos em apoio (pórtico plano XY: + UZ, RX, RY, como o MASTAN2)."""
    restr = np.array([r for no in mod.nos for r in no.restricao], bool)
    if plano:
        restr = restr.copy()
        for g in (2, 3, 4):
            restr[g::6] = True
    return restr


def _eliminacao(mod: Modelo, restr: np.ndarray):
    """restricoes_mestre.Eliminacao das restrições lineares de mod (None sem elas: nada muda)."""
    if not getattr(mod, "restricoes_lin", None):
        return None
    from .restricoes_mestre import preparar
    return preparar(mod, restr)


def _montar_densa(mod: Modelo, blocos: list, ndof: int, el=None) -> np.ndarray:
    """K cheia: barras, cascas e restrições (_areas), vínculos/molas (_vinculos); com el (casca-3) as restrições
    eliminadas saem da penalidade, K vira Tᵀ K T e os vínculos/molas entram transformados (diagonal reduzida)."""
    K = np.zeros((ndof, ndof))
    for dofs, kg in blocos:
        K[np.ix_(dofs, dofs)] += kg
    if el is None:
        _vinculos(mod, K, d0=_areas(mod, K))
        return K
    d0 = None                                          # erros-34: as molas na penalidade pela diagonal sem ela
    if el.restantes and getattr(el.modelo(mod), "molas_par", None):
        _areas(mod, K, [])
        d0 = np.diag(el.reduzir(K)).copy()
        _areas(_SoRestricoes(), K, el.restantes)
    else:
        _areas(mod, K, el.restantes)
    K = el.reduzir(K)
    P = K.copy()
    _vinculos(el.modelo(mod), P, d0=d0)
    return K + el.reduzir(P - K)


class _SoRestricoes:
    """Modelo sem cascas: _areas só com as penalidades dos grupos dados."""
    cascas = None


def _sem_copia(K, livre) -> tuple:
    """(refazer, produto) de lu_simetrica pela K guardada no sistema: a fatoração não segura a cópia da matriz livre
    (~120 MB no galpão em cascas). produto(x) = A·x pela K inteira com zeros nos GDL presos — a mesma soma, linha a
    linha, na ordem das colunas (os termos a mais são ±0); só com a K canônica (colunas em ordem, sem repetidas)."""
    if not getattr(K, "has_canonical_format", False):
        return ()

    def refazer():
        A = K[livre][:, livre].tocsc()
        A.sort_indices()
        return A

    def produto(x):
        xc = np.zeros(K.shape[0])
        xc[livre] = x
        return (K @ xc)[livre]
    return refazer, produto


def _fim(mod: Modelo, tipo: str, K, d: np.ndarray, F: np.ndarray, livre, sem_rig, cache: list) -> Resultados:
    """Reações e esforços das barras (o fim de resolver_1a)."""
    n = len(mod.nos)
    R = K @ d - F
    R[livre] = 0.0
    R[sem_rig] = 0.0
    esf = np.zeros((len(mod.barras), 12))
    for e, (k, f, T, dofs) in enumerate(cache):
        esf[e] = k @ (T @ d[dofs]) + f
    res = Resultados(tipo=tipo, fator_carga=1.0, desloc=d.reshape(n, 6), reacoes=R.reshape(n, 6), esforcos=esf)
    res.conferir_exato = _exato(mod)
    return res


def _exato(mod) -> bool:
    """Equilíbrio conferido a 1e-6 da carga (nucleo/equilibrio.exato): cascas e restrições lineares, que vão por
    mestre-escravo desde a casca-3."""
    return bool(getattr(mod, "cascas", None) or getattr(mod, "restricoes_lin", None))



def esparsa_2a(mod: Modelo) -> bool:
    """2ª ordem e flambagem da montagem barra a barra em matriz esparsa (erros-31: com diafragma/corpo/casca eram
    sempre densas — memória n²)? Acima de GDL_ESPARSO e sem mola na ponta (flambagem_molas.estender é densa)."""
    from .solver_molas_ponta import tem
    return 6 * len(mod.nos) > GDL_ESPARSO and not tem(mod)


def _montar(mod: Modelo, forcas_normais: np.ndarray | None, esparsa: bool = False, el=None, desloc=None):
    """(K, KG, F, cache) barra a barra; esparsa=True: K pela _montar_esparsa (a da 1ª ordem esparsa) e KG em CSR.
    casca-3: el = restricoes_mestre.Eliminacao → K já reduzida (Tᵀ K T; KG e F NÃO: quem chama soma os links e
    reduz); desloc (n, 6) → + KG das cascas pelas tensões de membrana (nucleo/casca_kg)."""
    if esparsa:
        K, KG, F, cache = _montar_csr(mod, forcas_normais, el)
    else:
        n = len(mod.nos)
        KG = np.zeros((6 * n, 6 * n))
        F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
        cache, blocos = [], []
        for e, b in enumerate(mod.barras):
            k, f, T, L = dados_barra(mod, b)
            dofs = np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj]
            blocos.append((dofs, T.T @ k @ T))
            F[dofs] -= T.T @ f
            kg = np.zeros((12, 12))
            if forcas_normais is not None:
                kg = _kg_barra(mod, b, forcas_normais[e], torcao=False)     # P-Δ do SAP2000: sem a torção
                KG[np.ix_(dofs, dofs)] += T.T @ kg @ T
            cache.append((k, kg, f, T, dofs))
        K = _montar_densa(mod, blocos, 6 * n, el)
    if desloc is not None and getattr(mod, "cascas", None):
        from .casca_kg import kg_cascas
        G = kg_cascas(mod, desloc, K.shape[0])
        KG = KG + (G.toarray() if isinstance(KG, np.ndarray) else G)
    return K, KG, F, cache


def _montar_csr(mod: Modelo, forcas_normais: np.ndarray | None, el=None):
    from scipy.sparse import coo_matrix
    from . import solver_casca_cache as CC
    ndof = 6 * len(mod.nos)
    F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
    cache, blocos, gi, gv = [], [], [], []
    for e, b in enumerate(mod.barras):
        k, f, T, L = dados_barra(mod, b)
        dofs = np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj]
        blocos.append((dofs, T.T @ k @ T))
        F[dofs] -= T.T @ f
        kg = np.zeros((12, 12))
        if forcas_normais is not None:
            kg = _kg_barra(mod, b, forcas_normais[e], torcao=False)
            gi.append(dofs)
            gv.append((T.T @ kg @ T).ravel())
        cache.append((k, kg, f, T, dofs))
    K = _montar_esparsa(ndof, blocos, mod, extra=CC.cascas_esparsa(mod, ndof), el=el)
    I = np.concatenate([np.repeat(d, 12) for d in gi]) if gi else np.zeros(0, int)
    J = np.concatenate([np.tile(d, 12) for d in gi]) if gi else np.zeros(0, int)
    KG = coo_matrix((np.concatenate(gv) if gv else np.zeros(0), (I, J)), shape=(ndof, ndof)).tocsr()
    return K, KG, F, cache


def _gdl_livres(mod: Modelo, K: np.ndarray, el=None):
    livre = ~_presos(mod, _plano(mod))
    if el is not None:
        livre &= ~el.escravo
    livre &= ~_sem_rigidez(mod, K, livre)
    return livre


def resolver_2a(mod: Modelo, tol: float = 1e-6, max_iter: int = 50) -> Resultados:
    """2ª ordem elástica por iteração de P-Δ/P-δ (K + KG(N)) até convergir as forças normais (com recalques);
    trechos rígidos como na flambagem (nucleo/trecho_rigido); KG sem o termo de torção (solver_rapido.resolver_2a).
    casca-3: restrições por mestre-escravo; cascas com a KG das tensões de membrana do passo anterior (critério
    também nos deslocamentos — sem barra a lista de normais é vazia)."""
    from .flambagem_esparsa import normais as normais_medias   # média das pontas I e J (SAP2000)
    from .trecho_rigido import normais, preparar
    r1 = resolver_1a(mod)
    mod, e_rig = preparar(mod)
    pres = np.array([v for no in mod.nos for v in no.recalque], float)
    from .links_pdelta import iterar, somar
    N, d_lk = normais_medias(r1.esforcos), r1.desloc      # tração positiva; P-Δ dos links de mola (erros-27)
    nb = len(mod.barras)
    esparsa = esparsa_2a(mod)                    # erros-31: K e KG esparsas nos modelos grandes
    el = _eliminacao(mod, _presos(mod, _plano(mod)))
    d_c = np.asarray(r1.desloc, float).reshape(-1) if getattr(mod, "cascas", None) else None
    if d_c is not None:
        from .solver_casca_cache import soltar_fatoradas
        soltar_fatoradas()                       # a fatoração da 1ª ordem (centenas de MB no galpão) não serve aqui
    K, ok, resolve = None, False, None
    for it in range(max_iter):
        if K is None or nb:                      # só cascas: K, F e cache não mudam entre iterações
            K, KG, F, cache = _montar(mod, normais(N[:nb], e_rig), esparsa, el, d_c)
            F = F if el is None else el.forca(F)
            livre = _gdl_livres(mod, K, el)
        else:
            from .casca_kg import kg_cascas
            KG = kg_cascas(mod, d_c, K.shape[0])
            KG = KG.toarray() if isinstance(K, np.ndarray) else KG
        KG = somar(mod, K, KG, d_lk)
        Kt = K + (KG if el is None else el.reduzir(KG))
        del KG
        d = np.zeros(len(F))
        d[~livre] = pres[~livre]                 # recalques de apoio (zero nos demais GDL presos)
        resolve = None                           # solta a LU anterior antes da nova (galpão: duas não cabem)
        d[livre], resolve = _resolver_livre(Kt, F, d, livre)
        d = d if el is None else el.expandir(d)
        esf = np.array([(k + kg) @ (T @ d[dofs]) + f for k, kg, f, T, dofs in cache])
        N_novo, d_lk = iterar(mod, K, normais_medias(esf), d)
        if len(N_novo) != len(N):
            N = np.r_[N, np.zeros(len(N_novo) - len(N))]
        ok = not len(N_novo) or np.abs(N_novo - N).max() <= tol * max(np.abs(N_novo).max(), 1.0)
        if d_c is not None:
            ok = ok and np.abs(d - d_c).max() <= tol * max(np.abs(d).max(), 1e-30)
            d_c = d
        N = N_novo
        if ok:
            break
    R = Kt @ d - F
    R[livre] = 0.0
    n = len(mod.nos)
    res = Resultados(tipo="2a-elastica", fator_carga=1.0, desloc=d.reshape(n, 6), reacoes=R.reshape(n, 6),
                     esforcos=esf.reshape(len(cache), -1) if len(cache) else np.zeros((0, 12)))
    res.conferir_exato = _exato(mod)
    res.negativos = _negativos(Kt, livre, resolve, ok)     # acima da carga crítica (nucleo/inercia)
    return res
