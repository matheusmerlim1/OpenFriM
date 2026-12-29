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

import math

import numpy as np

from . import solver_lote as SL
from .modelo import Barra, Modelo, Resultados


def eixos_locais(xi: np.ndarray, xj: np.ndarray, beta: float = 0.0) -> np.ndarray:
    """Matriz 3x3 com linhas x', y', z' (cossenos diretores).

    Contas em float do Python, componente a componente — as mesmas operações IEEE, na mesma ordem, da versão com
    vetores numpy (d·d e Y·x' como o produto escalar do numpy: (a₀b₀ + a₁b₁) + a₂b₂; conferido bit a bit, também o
    sinal do zero, em testes/test_eixos_locais_rapido.py), sem criar 5 arrays por chamada: montar_mastan chama isto
    ~70 mil vezes num andaime de 17 mil barras (1,2 s → 0,2 s, 17/dez). cos/sin de β seguem pelo numpy."""
    return np.array(_girar(_eixos_base(xi, xj), beta)).reshape(3, 3)


def _eixos_base(xi, xj) -> tuple:
    """x', y', z' (9 floats) antes do giro β."""
    d0, d1, d2 = float(xj[0]) - float(xi[0]), float(xj[1]) - float(xi[1]), float(xj[2]) - float(xi[2])
    n = math.sqrt(d0 * d0 + d1 * d1 + d2 * d2)
    x0, x1, x2 = d0 / n, d1 / n, d2 / n
    t = 0.0 * x0 + 1.0 * x1 + 0.0 * x2               # Y·x' com Y = (0, 1, 0)
    p0, p1, p2 = 0.0 - t * x0, 1.0 - t * x1, 0.0 - t * x2
    npr = math.sqrt(p0 * p0 + p1 * p1 + p2 * p2)
    if npr < 1e-9:
        # barra vertical: o MASTAN2 usa y' = −X SEMPRE (subindo ou descendo) e depois gira por β — conferido no
        # .mat que ele regrava (caso de validação, 03/dez: barras descendo tinham sido gravadas com +X → esforços
        # com sinal trocado)
        y0, y1, y2 = -1.0, 0.0, 0.0
    else:
        y0, y1, y2 = p0 / npr, p1 / npr, p2 / npr
    z0, z1, z2 = x1 * y2 - x2 * y1, x2 * y0 - x0 * y2, x0 * y1 - x1 * y0
    return x0, x1, x2, y0, y1, y2, z0, z1, z2


def _girar(e: tuple, beta: float) -> tuple:
    """Os 9 floats de _eixos_base com y', z' girados de β em torno de x'."""
    x0, x1, x2, y0, y1, y2, z0, z1, z2 = e
    if beta:
        c, s = float(np.cos(beta)), float(np.sin(beta))
        ms = -s
        y0, y1, y2, z0, z1, z2 = (c * y0 + s * z0, c * y1 + s * z1, c * y2 + s * z2,
                                  ms * y0 + c * z0, ms * y1 + c * z1, ms * y2 + c * z2)
    return x0, x1, x2, y0, y1, y2, z0, z1, z2


_ORIGEM = (0.0, 0.0, 0.0)


def beta_eixos(xm, y_alvo, theta: float = 0.0) -> tuple[float, np.ndarray]:
    """(β, eixos_locais(0, xm, β)) do elemento de eixo xm com y' no rumo de y_alvo, mais θ (eixo principal): o que
    montar_mastan fazia com duas eixos_locais e dois produtos escalares numpy de 3 componentes — aqui uma base só e
    os produtos na ordem do numpy, ((0 + a₀b₀) + a₁b₁) + a₂b₂ — o acumulador começa em +0,0: com todos os termos
    −0,0 o numpy dá +0,0 e atan2(±0, −1) = ±π (rodada 6 de tempo; igual bit a bit, teste)."""
    e = _eixos_base(_ORIGEM, xm)
    beta = beta_alvo(e, y_alvo) + theta
    return beta, np.array(_girar(e, beta)).reshape(3, 3)


def beta_alvo(e: tuple, y_alvo) -> float:
    """atan2(y_alvo·z', y_alvo·y') com x', y', z' = e (_eixos_base): o giro que leva y' para y_alvo."""
    a0, a1, a2 = float(y_alvo[0]), float(y_alvo[1]), float(y_alvo[2])
    return math.atan2(((0.0 + a0 * e[6]) + a1 * e[7]) + a2 * e[8], ((0.0 + a0 * e[3]) + a1 * e[4]) + a2 * e[5])


def eixos_girados(e: tuple, beta: float) -> np.ndarray:
    """eixos_locais(xi, xj, β) a partir de e = _eixos_base(xi, xj) já calculado (vários β no mesmo elemento)."""
    return np.array(_girar(e, beta)).reshape(3, 3)


def _k_local(E, G, A, Iz, Iy, J, L, Ay=np.inf, Az=np.inf, ysc=0.0, zsc=0.0, acop=1.0) -> np.ndarray:
    """Rigidez local 12x12 (ordem u v w θx θy θz em i, depois em j). ysc, zsc = centro de cisalhamento em relação ao
    centroide (eixos y', z'): flexão e torção referidas a ele, passadas para os GDL do centroide; acop =
    solver_lote.acoplamento_sap."""
    return SL.centro_cisalhamento(_k_local_cc(E, G, A, Iz, Iy, J, L, Ay, Az)[None], np.array([ysc]),
                                  np.array([zsc]), np.array([acop]), np.array([L]))[0] if ysc or zsc \
        else _k_local_cc(E, G, A, Iz, Iy, J, L, Ay, Az)


def _k_local_cc(E, G, A, Iz, Iy, J, L, Ay=np.inf, Az=np.inf) -> np.ndarray:
    """_k_local com o centro de cisalhamento no centroide."""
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
                raise NotImplementedError(f"barra {b.id}: ligação semirrígida (mola k={k:g}) não suportada "
                                          "pelo solver interno — troque o motor para OpenSees (Analisar → Motor), "
                                          "que tem a mola")
        rel += [base + g for g in lig.soltos]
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
    k = _k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop)
    f = _fef_uniforme(*b.carga_unif, L)
    if any(b.carga_var):                           # carga linear: parte Δw·(ξ − ½) (nucleo.carga_linear)
        from .carga_linear import fef_var, phi
        f = f + fef_var(b.carga_var, L, phi(m.E, m.G, s.Izz, s.Ayy, L), phi(m.E, m.G, s.Iyy, s.Azz, L))[0]
    t = b.temperatura                              # deformação imposta: α·ΔT (Strain11) e gradiente (erros-16)
    if t[3] and any(t[:3]):                        # engastada: comprime se alonga (força do apoio sobre a barra)
        from .temperatura_barra import fef as _fef_temp
        f = f + _fef_temp(t, m.E, s.A, s.Izz, s.Iyy)
    k, f = _condensa_ponta(b, k, f)
    if any(t[4:]):                                 # distorção/torção imposta (erros-47): −k_condensada·d₀
        from .temperatura_barra import arrays, d0
        f = f - k @ d0(arrays([t]), L)[0]
    return k, f, T, L


def _condensa_ponta(b: Barra, k: np.ndarray, f: np.ndarray):
    """Rótulas (_condensa) e, com mola na ponta (Partial Fixity), a condensação de nucleo/solver_molas_ponta."""
    from .solver_molas_ponta import condensa, molas
    ms = molas(b)
    if not ms:
        return _condensa(k, f, _liberados(b))
    return condensa(k, f, [base + g for base, lig in ((0, b.lig_i), (6, b.lig_j)) for g in lig.zerados()], ms)


def _vinculos(mod: Modelo, K: np.ndarray, fator: float = 1e5, d0=None) -> None:
    """GDL iguais entre dois nós (link de comprimento nulo) por penalidade: mola de rigidez fator × o maior termo da
    diagonal DESSE GDL nos dois nós (erro relativo ~1/fator). Com o maior termo da matriz toda (rotação, ~1e10) a
    translação ficava mal condicionada: 0,07 % de carga perdida no teste dos balanços rotulados (09/dez)."""
    from .sapatas_molas import somar_denso
    somar_denso(mod, K)                                  # molas de apoio (sapatas, 22/dez)
    from .molas_par import somar_denso as _par
    _par(mod, K, d0=d0)                                  # molas entre nós e apoio local (erros-25; d0: erros-34)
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


def _areas(mod: Modelo, K: np.ndarray, grupos=None):
    """Cascas (elemento plano de 4 nós) e restrições de diafragma/corpo (penalidade) — nucleo/areas.py. grupos = as
    restrições que ficam na penalidade (casca-3: as outras vão por mestre-escravo, nucleo/restricoes_mestre). Devolve
    a diagonal antes das penalidades (None sem diafragma/corpo) para as molas de _vinculos (erros-34)."""
    cascas = getattr(mod, "cascas", None)
    restr = getattr(mod, "restricoes_lin", None) if grupos is None else grupos
    if not cascas and not restr:
        return
    from . import areas as AR
    from .areas_lote import k_cascas_modelo
    for c, k in zip(cascas or [], k_cascas_modelo(mod, cascas or [])):
        dofs = np.r_[[6 * (n - 1) + g for n in c["nos"] for g in range(6)]]
        np.add.at(K, (dofs[:, None], dofs[None, :]), k)        # nó repetido (triângulo) soma
    d0 = np.diag(K).copy() if restr else None          # a mesma diagonal para todos os grupos (27/dez)
    for nos, eqs in restr or []:
        getattr(eqs, "penalizar", AR.penalizar)(K, nos, eqs, diag=d0)     # constraint de terceiros (erros-31)
    return d0


def _sem_rigidez(mod: Modelo, K: np.ndarray, livre: np.ndarray) -> np.ndarray:
    """GDL livres sem rigidez (travados para não ficar singular). A referência é o maior termo da diagonal FORA dos
    GDL com penalidade (diafragma/corpo/vínculo): com ela a referência subia a ~1e17 e a translação das colunas
    (~1e3) era travada como 'sem rigidez' — a carga lateral sumia nas reações (teste do diafragma, 09/dez). Desde
    16/dez a referência é LOCAL (a das barras que chegam no nó, solver_lote.sem_rigidez): um link rígido no modelo
    também subia a referência global e travava a translação dos nós internos dos tubos (andaime 30× mais rígido)."""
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
    from .molas_par import penalizados
    penalizados(mod, pen)
    return SL.sem_rigidez(diag, SL.referencia(mod), livre, pen)


GDL_ESPARSO = 600          # acima disto a fatoração esparsa ganha (muito, no navegador: versão web)


def resolver_1a_ordem(mod: Modelo, tipo: str = "1a-elastica", lote: bool = True, est=None) -> Resultados:
    """1ª ordem elástica. lote=False: montagem densa barra a barra (referência dos testes). est = a
    solver_lote.Estrutura desta malha já em mãos (flambagem: sem refazer o hash do modelo; rodada 27)."""
    if lote and SL.pode(mod):
        from .solver_rapido import resolver_1a
        return resolver_1a(mod, tipo, est)
    from .solver_montagem import resolver_1a
    return resolver_1a(mod, tipo)


# ---------------------------------------------------------------- 2ª ordem elástica e flambagem elástica

def _kg_local(P: float, L: float, A: float, Iz: float, Iy: float, phy: float = 0.0, phz: float = 0.0) -> np.ndarray:
    """Rigidez geométrica 12x12 (McGuire, Gallagher & Ziemian, eq. 9.18 simplificada: só força normal; P>0 = tração);
    com deformação por cortante (φ > 0) os termos de Timoshenko (solver_lote.kg_timoshenko), como o SAP2000."""
    from .solver_lote import kg_timoshenko
    k = np.zeros((12, 12))
    c = P / L
    # translações transversais e rotações de flexão (plano x'y': v, θz; plano x'z': w, θy)
    for (v, t, sg, ph) in ((1, 5, 1.0, phy), (2, 4, -1.0, phz)):
        idx = [v, t, v + 6, t + 6]
        if ph:
            sub = c * np.array([[float(x) for x in lin] for lin in kg_timoshenko(L, sg, ph)])
        else:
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
    from .carga_linear import phi
    kg = _kg_local(N, L, s.A, s.Izz, s.Iyy, float(phi(m.E, m.G, s.Izz, s.Ayy, L)),
                   float(phi(m.E, m.G, s.Iyy, s.Azz, L)))
    if not torcao:
        kg[[3, 3, 9, 9], [3, 9, 3, 9]] = 0.0
    k = _k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop)
    from .solver_molas_ponta import kg as _kg_molas, molas
    ms = molas(b)
    if ms:                                         # mola na ponta: q = T·u da condensação (erros-16)
        return _kg_molas(k, kg, [base + g for base, lig in ((0, b.lig_i), (6, b.lig_j)) for g in lig.zerados()], ms)
    return _kg_condensada(k, kg, _liberados(b))


def resolver_2a_ordem(mod: Modelo, tol: float = 1e-6, max_iter: int = 50, lote: bool = True) -> Resultados:
    """2ª ordem elástica por iteração de P-Δ/P-δ (K + KG(N)) até convergir as forças normais (com recalques);
    rigidez geométrica esparsa no lote. lote=False: montagem densa (referência dos testes)."""
    if lote and SL.pode(mod):
        from .solver_rapido import resolver_2a
        return resolver_2a(mod, tol, max_iter)
    from .solver_montagem import resolver_2a
    return resolver_2a(mod, tol, max_iter)


def flambagem_elastica(mod: Modelo, n_modos: int = 5, lote: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Fatores de carga crítica elástica (autovalores de K φ = −λ KG(N₁) φ, N₁ da 1ª ordem) e modos (n_gdl, n_modos).

    Usa todos os GDL, também na estrutura plana: o atalho de _gdl_livres trava o que sai do plano e escondia a
    flambagem no eixo fraco (pilar em balanço: λ = 133 em vez de 43,6; corrigido em 13/dez). Só flambagem por flexão,
    como a do OpenSees; a torção da barra fica para a verificação da norma. lote=False: montagem densa (testes)."""
    from .flambagem_esparsa import flambagem_normais, normais    # K e KG esparsas, autovalores com pouca memória
    r1 = resolver_1a_ordem(mod, lote=lote)
    return flambagem_normais(mod, normais(r1.esforcos), n_modos, lote, getattr(r1, "travados", None), r1.desloc)
