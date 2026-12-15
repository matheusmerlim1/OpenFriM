"""Solver de pórtico espacial — 1ª ordem elástica, com a mesma convenção do MASTAN2.

Serve para (1) conferir os modelos gerados para o MASTAN2 e (2) validar a conversão SAP2000 → MASTAN2.
Elemento: viga 3D de Euler-Bernoulli (+ deformação por cortante quando Ayy/Azz finitos), rótulas nas pontas
(kz/ky = 0) por condensação estática, carga uniforme local (wx, wy, wz).
Saída no formato do MASTAN2: deslocamentos e reações globais (n,6); esforços locais nas pontas (m,12),
'forças sobre o elemento' (ele_for do MASTAN2: P_i>0 = compressão).

Eixos locais (regra do MASTAN2, conferida nos Benchmark Problems): y' = projeção do eixo global Y
perpendicular a x' (para barra vertical ao longo de +Y, y' = −X; ao longo de −Y, y' = +X), girado de β em torno de x'.
"""
from __future__ import annotations

import numpy as np

from .modelo import Barra, Modelo, Resultados


def eixos_locais(xi: np.ndarray, xj: np.ndarray, beta: float = 0.0) -> np.ndarray:
    """Matriz 3x3 com linhas x', y', z' (cossenos diretores)."""
    ex = (xj - xi) / np.linalg.norm(xj - xi)
    Y = np.array([0.0, 1.0, 0.0])
    proj = Y - (Y @ ex) * ex
    if np.linalg.norm(proj) < 1e-9:
        # barra vertical: o MASTAN2 usa y' = −X SEMPRE (subindo ou descendo) e depois gira por β — conferido no
        # .mat que ele regrava (caso de validação, 03/dez: barras descendo tinham sido gravadas com +X → esforços com sinal trocado)
        ey = np.array([-1.0, 0.0, 0.0])
    else:
        ey = proj / np.linalg.norm(proj)
    ez = np.cross(ex, ey)
    if beta:
        c, s = np.cos(beta), np.sin(beta)
        ey, ez = c * ey + s * ez, -s * ey + c * ez
    return np.vstack([ex, ey, ez])


def _k_local(E, G, A, Iz, Iy, J, L, Ay=np.inf, Az=np.inf) -> np.ndarray:
    """Rigidez local 12x12 (ordem u v w θx θy θz em i, depois em j)."""
    phy = 12 * E * Iz / (G * Ay * L**2) if np.isfinite(Ay) and Ay > 0 else 0.0   # flexão no plano x'y' (cortante Vy)
    phz = 12 * E * Iy / (G * Az * L**2) if np.isfinite(Az) and Az > 0 else 0.0
    k = np.zeros((12, 12))
    ea, gj = E * A / L, G * J / L
    k[0, 0] = k[6, 6] = ea
    k[0, 6] = k[6, 0] = -ea
    k[3, 3] = k[9, 9] = gj
    k[3, 9] = k[9, 3] = -gj
    # plano x'y' (v, θz) — Iz
    a = E * Iz / ((1 + phy) * L**3)
    idx = [1, 5, 7, 11]
    sub = a * np.array([[12, 6 * L, -12, 6 * L],
                        [6 * L, (4 + phy) * L**2, -6 * L, (2 - phy) * L**2],
                        [-12, -6 * L, 12, -6 * L],
                        [6 * L, (2 - phy) * L**2, -6 * L, (4 + phy) * L**2]])
    k[np.ix_(idx, idx)] += sub
    # plano x'z' (w, θy) — Iy (sinais trocados nos termos de acoplamento)
    b = E * Iy / ((1 + phz) * L**3)
    idx = [2, 4, 8, 10]
    sub = b * np.array([[12, -6 * L, -12, -6 * L],
                        [-6 * L, (4 + phz) * L**2, 6 * L, (2 - phz) * L**2],
                        [-12, 6 * L, 12, 6 * L],
                        [-6 * L, (2 - phz) * L**2, 6 * L, (4 + phz) * L**2]])
    k[np.ix_(idx, idx)] += sub
    return k


def _fef_uniforme(wx, wy, wz, L) -> np.ndarray:
    """Forças de engastamento perfeito (sobre o elemento, sentido oposto às cargas equivalentes) — ordem local."""
    f = np.zeros(12)
    f[0] = f[6] = -wx * L / 2
    f[1] = f[7] = -wy * L / 2
    f[5], f[11] = -wy * L**2 / 12, wy * L**2 / 12
    f[2] = f[8] = -wz * L / 2
    f[4], f[10] = wz * L**2 / 12, -wz * L**2 / 12
    return f


def _liberados(b: Barra) -> list[int]:
    rel = []
    for base, lig in ((0, b.lig_i), (6, b.lig_j)):
        for gdl, k in ((5, lig.kz), (4, lig.ky)):
            if k == 0:
                rel.append(base + gdl)
            elif np.isfinite(k):
                raise NotImplementedError(f"barra {b.id}: ligação semirrígida (k={k}) ainda não suportada")
    return rel


def _condensa(k: np.ndarray, f: np.ndarray, rel: list[int]):
    if not rel:
        return k, f
    c = [i for i in range(12) if i not in rel]
    kcc = k[np.ix_(c, c)]
    kcr = k[np.ix_(c, rel)]
    krr = k[np.ix_(rel, rel)]
    krr_inv = np.linalg.inv(krr)
    kk = np.zeros_like(k)
    ff = np.zeros_like(f)
    kk[np.ix_(c, c)] = kcc - kcr @ krr_inv @ kcr.T
    ff[c] = f[c] - kcr @ krr_inv @ f[rel]
    return kk, ff


def dados_barra(mod: Modelo, b: Barra):
    s = mod.secoes[b.secao - 1]
    m = mod.materiais[b.material - 1]
    xi = np.array([mod.no(b.ni).x, mod.no(b.ni).y, mod.no(b.ni).z])
    xj = np.array([mod.no(b.nj).x, mod.no(b.nj).y, mod.no(b.nj).z])
    L = float(np.linalg.norm(xj - xi))
    R = eixos_locais(xi, xj, b.beta)
    T = np.kron(np.eye(4), R)
    k = _k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz)
    f = _fef_uniforme(*b.carga_unif, L)
    e0 = b.temperatura[0] * b.temperatura[3]       # deformação axial imposta (Strain11 do SAP2000 = α·ΔT)
    if e0:                                         # engastada: comprime se alonga (força do apoio sobre a barra)
        f = f.copy()
        f[0] += m.E * s.A * e0
        f[6] -= m.E * s.A * e0
    k, f = _condensa(k, f, _liberados(b))
    return k, f, T, L


def _vinculos(mod: Modelo, K: np.ndarray, fator: float = 1e5) -> None:
    """GDL iguais entre dois nós (link de comprimento nulo) por penalidade: mola de rigidez fator × o maior termo da
    diagonal DESSE GDL nos dois nós (erro relativo ~1/fator). Com o maior termo da matriz toda (rotação, ~1e10) a
    translação ficava mal condicionada: 0,07 % de carga perdida no teste dos balanços rotulados (09/dez)."""
    if not getattr(mod, "vinculos", None):
        return
    d = np.abs(np.diag(K)).copy()
    for a, b, gdl in mod.vinculos:
        for g, v in enumerate(gdl):
            if v:
                ia, ib = 6 * (a - 1) + g, 6 * (b - 1) + g
                kp = fator * max(d[ia], d[ib], 1.0)
                K[ia, ia] += kp
                K[ib, ib] += kp
                K[ia, ib] -= kp
                K[ib, ia] -= kp


def _areas(mod: Modelo, K: np.ndarray) -> None:
    """Cascas (elemento plano de 4 nós) e restrições de diafragma/corpo (penalidade) — nucleo/areas.py."""
    cascas, restr = getattr(mod, "cascas", None), getattr(mod, "restricoes_lin", None)
    if not cascas and not restr:
        return
    from . import areas as AR
    for c in cascas or []:
        xyz = np.array([[mod.no(n).x, mod.no(n).y, mod.no(n).z] for n in c["nos"]])
        k = AR.k_casca(xyz, c["E"], c["nu"], c["t"], c["tipo"])
        dofs = np.r_[[6 * (n - 1) + g for n in c["nos"] for g in range(6)]]
        np.add.at(K, (dofs[:, None], dofs[None, :]), k)        # nó repetido (triângulo) soma
    for nos, eqs in restr or []:
        AR.penalizar(K, nos, eqs)


def _montar_esparsa(ndof: int, blocos: list, mod: Modelo, fator: float = 1e5):
    """K esparsa (CSR) das barras + vínculos por penalidade (mesma regra de _vinculos)."""
    from scipy.sparse import coo_matrix
    I = np.concatenate([np.repeat(d, 12) for d, _ in blocos]) if blocos else np.zeros(0, int)
    J = np.concatenate([np.tile(d, 12) for d, _ in blocos]) if blocos else np.zeros(0, int)
    V = np.concatenate([kg.ravel() for _, kg in blocos]) if blocos else np.zeros(0)
    K = coo_matrix((V, (I, J)), shape=(ndof, ndof)).tocsr()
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
        K = K + coo_matrix((pv, (pi, pj)), shape=(ndof, ndof)).tocsr()
    return K


def _sem_rigidez(mod: Modelo, K: np.ndarray, livre: np.ndarray) -> np.ndarray:
    """GDL livres sem rigidez (travados para não ficar singular). A referência é o maior termo da diagonal FORA dos
    GDL com penalidade (diafragma/corpo/vínculo): com ela a referência subia a ~1e17 e a translação das colunas
    (~1e3) era travada como 'sem rigidez' — a carga lateral sumia nas reações (teste do diafragma, 09/dez)."""
    diag = np.abs(K.diagonal())                 # matriz cheia ou esparsa
    pen = np.zeros(len(diag), bool)
    for nos, eqs in getattr(mod, "restricoes_lin", None) or []:
        for e in eqs:
            for i, g, _ in e:
                pen[6 * (nos[i] - 1) + g] = True
    for a, b, gdl in getattr(mod, "vinculos", None) or []:
        for g, v in enumerate(gdl):
            if v:
                pen[6 * (a - 1) + g] = pen[6 * (b - 1) + g] = True
    ref = diag[~pen].max() if (~pen).any() else diag.max()
    return livre & (diag < 1e-12 * max(ref, 1.0))


GDL_ESPARSO = 600          # acima disto a fatoração esparsa ganha (muito, no navegador: versão web)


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


def resolver_1a_ordem(mod: Modelo, tipo: str = "1a-elastica") -> Resultados:
    n = len(mod.nos)
    ndof = 6 * n
    esparsa = ndof > GDL_ESPARSO and not getattr(mod, "cascas", None) and not getattr(mod, "restricoes_lin", None)
    F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
    cache, blocos = [], []
    for b in mod.barras:
        k, f, T, L = dados_barra(mod, b)
        dofs = np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj]
        blocos.append((dofs, T.T @ k @ T))
        F[dofs] -= T.T @ f
        cache.append((k, f, T, dofs))
    if esparsa:                 # andaime com milhares de nós: a matriz cheia não cabe na memória (andaime real: 22 GB)
        K = _montar_esparsa(ndof, blocos, mod)
    else:
        K = np.zeros((ndof, ndof))
        for dofs, kg in blocos:
            K[np.ix_(dofs, dofs)] += kg
        _areas(mod, K)
        _vinculos(mod, K)
    restr = np.array([r for no in mod.nos for r in no.restricao])
    if (not getattr(mod, "cascas", None) and not getattr(mod, "restricoes_lin", None)
            and all(no.z == 0 for no in mod.nos) and not any(no.carga[g] or no.recalque[g] for no in mod.nos for g in (2, 3, 4))
            and all(abs(np.sin(2 * b.beta)) < 1e-9 for b in mod.barras)):   # eixo principal fora do plano (cantoneira): 3D
        restr = restr.copy()          # pórtico plano XY (como o MASTAN2): trava UZ, RX, RY
        for g in (2, 3, 4):
            restr[g::6] = True
    pres = np.array([v for no in mod.nos for v in no.recalque])
    livre = ~restr
    # GDL sem rigidez (ex.: rotação de nó só com barras rotuladas) → trava para não ficar singular
    sem_rig = _sem_rigidez(mod, K, livre)
    livre &= ~sem_rig
    d = np.zeros(ndof)
    d[restr] = pres[restr]
    if esparsa:
        from scipy.sparse.linalg import splu
        Kl = K[livre]
        try:
            d[livre] = splu(Kl[:, livre].tocsc()).solve(F[livre] - Kl[:, restr] @ d[restr])
        except RuntimeError as e:
            raise np.linalg.LinAlgError(str(e)) from None
    else:
        Kff = K[np.ix_(livre, livre)]
        d[livre] = _resolver(Kff, F[livre] - K[np.ix_(livre, restr)] @ d[restr])
    R = K @ d - F
    R[livre] = 0.0
    R[sem_rig] = 0.0
    esf = np.zeros((len(mod.barras), 12))
    for e, (k, f, T, dofs) in enumerate(cache):
        esf[e] = k @ (T @ d[dofs]) + f
    return Resultados(tipo=tipo, fator_carga=1.0, desloc=d.reshape(n, 6), reacoes=R.reshape(n, 6), esforcos=esf)


# ---------------------------------------------------------------- 2ª ordem elástica e flambagem elástica

def _kg_local(P: float, L: float, A: float, Iz: float, Iy: float) -> np.ndarray:
    """Rigidez geométrica 12x12 (McGuire, Gallagher & Ziemian, eq. 9.18 simplificada: só força normal; P>0 = tração)."""
    k = np.zeros((12, 12))
    c = P / L
    # translações transversais e rotações de flexão (plano x'y': v, θz; plano x'z': w, θy)
    for (v, t, sg) in ((1, 5, 1.0), (2, 4, -1.0)):
        idx = [v, t, v + 6, t + 6]
        sub = c * np.array([[6 / 5, sg * L / 10, -6 / 5, sg * L / 10],
                            [sg * L / 10, 2 * L**2 / 15, -sg * L / 10, -L**2 / 30],
                            [-6 / 5, -sg * L / 10, 6 / 5, -sg * L / 10],
                            [sg * L / 10, -L**2 / 30, -sg * L / 10, 2 * L**2 / 15]])
        k[np.ix_(idx, idx)] += sub
    # torção (Wagner, seção duplamente simétrica: r0² = (Iy+Iz)/A)
    r2 = (Iy + Iz) / A
    k[3, 3] = k[9, 9] = c * r2
    k[3, 9] = k[9, 3] = -c * r2
    return k


def _kg_condensada(k: np.ndarray, kg: np.ndarray, rel: list[int]) -> np.ndarray:
    """K_G com os giros liberados eliminados pela MESMA relação da rigidez elástica (θr = −krr⁻¹·krc·u): linearização
    consistente de k + λ·kg. Condensar kg sozinha erra a barra rotulada só numa ponta e
    é singular quando a força normal é zero."""
    if not rel:
        return kg
    c = [i for i in range(12) if i not in rel]
    T = np.zeros((12, 12))
    T[c, c] = 1.0
    T[np.ix_(rel, c)] = -np.linalg.solve(k[np.ix_(rel, rel)], k[np.ix_(rel, c)])
    return T.T @ kg @ T


def _kg_barra(mod: Modelo, b: Barra, N: float, torcao: bool = True) -> np.ndarray:
    s, m = mod.secoes[b.secao - 1], mod.materiais[b.material - 1]
    L = mod.comprimento(b)
    kg = _kg_local(N, L, s.A, s.Izz, s.Iyy)
    if not torcao:
        kg[[3, 3, 9, 9], [3, 9, 3, 9]] = 0.0
    return _kg_condensada(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz), kg, _liberados(b))


def _montar(mod: Modelo, forcas_normais: np.ndarray | None):
    n = len(mod.nos)
    K = np.zeros((6 * n, 6 * n))
    KG = np.zeros((6 * n, 6 * n))
    F = np.array([c for no in mod.nos for c in no.carga], dtype=float)
    cache = []
    for e, b in enumerate(mod.barras):
        k, f, T, L = dados_barra(mod, b)
        dofs = np.r_[6 * (b.ni - 1):6 * b.ni, 6 * (b.nj - 1):6 * b.nj]
        K[np.ix_(dofs, dofs)] += T.T @ k @ T
        F[dofs] -= T.T @ f
        kg = np.zeros((12, 12))
        if forcas_normais is not None:
            kg = _kg_barra(mod, b, forcas_normais[e])
            KG[np.ix_(dofs, dofs)] += T.T @ kg @ T
        cache.append((k, kg, f, T, dofs))
    _areas(mod, K)
    _vinculos(mod, K)
    return K, KG, F, cache


def _gdl_livres(mod: Modelo, K: np.ndarray):
    restr = np.array([r for no in mod.nos for r in no.restricao])
    if (not getattr(mod, "cascas", None) and not getattr(mod, "restricoes_lin", None)
            and all(no.z == 0 for no in mod.nos) and not any(no.carga[g] or no.recalque[g] for no in mod.nos for g in (2, 3, 4))
            and all(abs(np.sin(2 * b.beta)) < 1e-9 for b in mod.barras)):   # eixo principal fora do plano (cantoneira): 3D
        restr = restr.copy()
        for g in (2, 3, 4):
            restr[g::6] = True
    livre = ~restr
    livre &= ~_sem_rigidez(mod, K, livre)
    return livre


def resolver_2a_ordem(mod: Modelo, tol: float = 1e-6, max_iter: int = 50) -> Resultados:
    """2ª ordem elástica por iteração de P-Δ/P-δ (K + KG(N)) até convergir as forças normais (com recalques)."""
    r1 = resolver_1a_ordem(mod)
    pres = np.array([v for no in mod.nos for v in no.recalque], float)
    N = -r1.esforcos[:, 0]                       # tração positiva
    for it in range(max_iter):
        K, KG, F, cache = _montar(mod, N)
        Kt = K + KG
        livre = _gdl_livres(mod, K)
        d = np.zeros(len(F))
        d[~livre] = pres[~livre]                 # recalques de apoio (zero nos demais GDL presos)
        d[livre] = _resolver(Kt[np.ix_(livre, livre)], F[livre] - Kt[np.ix_(livre, ~livre)] @ d[~livre])
        esf = np.array([(k + kg) @ (T @ d[dofs]) + f for k, kg, f, T, dofs in cache])
        N_novo = -esf[:, 0]
        if np.abs(N_novo - N).max() <= tol * max(np.abs(N_novo).max(), 1.0):
            N = N_novo
            break
        N = N_novo
    R = Kt @ d - F
    R[livre] = 0.0
    n = len(mod.nos)
    return Resultados(tipo="2a-elastica", fator_carga=1.0, desloc=d.reshape(n, 6), reacoes=R.reshape(n, 6), esforcos=esf)


def flambagem_elastica(mod: Modelo, n_modos: int = 5) -> tuple[np.ndarray, np.ndarray]:
    """Fatores de carga crítica elástica (autovalores de K φ = −λ KG(N₁) φ, N₁ da 1ª ordem) e modos (n_gdl, n_modos).

    Usa todos os GDL, também na estrutura plana: o atalho de _gdl_livres trava o que sai do plano e escondia a
    flambagem no eixo fraco (pilar em balanço: λ = 133 em vez de 43,6; corrigido em 13/dez). Só flambagem por flexão,
    como a do OpenSees; a torção da barra fica para a verificação da norma."""
    import scipy.linalg as sla
    r1 = resolver_1a_ordem(mod)
    N = -r1.esforcos[:, 0]
    K, _, F, cache = _montar(mod, None)
    KG = np.zeros_like(K)
    for e, b in enumerate(mod.barras):
        _, _, _, T, dofs = cache[e]              # sem a torção: sem a rigidez ao empenamento (Cw) ela daria λ baixo
        KG[np.ix_(dofs, dofs)] += T.T @ _kg_barra(mod, b, N[e], torcao=False) @ T
    livre = ~np.array([r for no in mod.nos for r in no.restricao])
    livre &= ~_sem_rigidez(mod, K, livre)
    Kf, Gf = K[np.ix_(livre, livre)], KG[np.ix_(livre, livre)]
    n = len(Kf)
    if not n:
        return np.zeros(0), np.zeros((len(F), 0))
    # −KG φ = μ K φ, λ = 1/μ; só os λ > 0
    G, M = -(Gf + Gf.T) / 2, (Kf + Kf.T) / 2
    if n <= GDL_ESPARSO:
        mu, vec = sla.eigh(G, M, subset_by_index=[max(0, n - n_modos), n - 1])
    else:
        from scipy.sparse import csc_matrix
        from scipy.sparse.linalg import LinearOperator, eigsh, splu
        M = csc_matrix(M)
        inv = LinearOperator((n, n), splu(M).solve, dtype=float)
        mu, vec = eigsh(csc_matrix(G), n_modos, M, which="LA", Minv=inv, v0=np.ones(n))
    ordem = [k for k in np.argsort(-mu) if mu[k] > 1e-12]
    modos = np.zeros((len(F), len(ordem)))
    modos[livre] = vec[:, ordem]
    return 1.0 / mu[ordem], modos
