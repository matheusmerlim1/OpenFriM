"""Mecanismo pela matriz de rigidez (Verificar modelo, 22/dez): monta a rigidez da malha de cálculo (a mesma do
solver interno: nucleo.sap.mastan + nucleo.solver), tira os GDL presos e os que o solver trava por não terem
rigidez nenhuma, normaliza pela diagonal (Jacobi) e procura autovalores quase nulos. Cada modo quase nulo é um
movimento que a estrutura faz SEM resistência — o solver ainda acha uma resposta (arredondamento), mas absurda
(caso real: apoios colineares + rótulas deram 11 m de deslocamento sem aviso nenhum).

Pega o que a conferência por corpo rígido (conferir_entradas.gdl_livres) não vê: mecanismos INTERNOS (barras
rotuladas formando um quadro que tomba, parte presa só por rótulas alinhadas). Para cada modo diz se é corpo
rígido (giro em torno de X/Y/Z, translação) e quais nós/barras se movem — para a interface destacar.

mecanismos(m) → [{"texto", "nos", "barras"}] (vazio = estável) ou None quando não dá para conferir (modelo com
casca grande demais para a matriz cheia, malha que não monta)."""
from __future__ import annotations

import numpy as np

from nucleo.conferir_entradas import EIXOS

TOL = 1e-11                 # autovalor normalizado abaixo disto = sem rigidez (estável real: ≥ 1e-9 nos testes)
DENSO_MAX = 300             # GDL livres: até aqui autovalores pela matriz cheia; acima, eigsh esparso
CASCA_MAX = 6000            # GDL: com casca/diafragma só a montagem cheia serve (nucleo.solver_montagem._montar)
N_MODOS = 6
# eixos do MASTAN (x = X, y = Z, z = −Y) → do SAP2000/OpenFriM: componente k do SAP = sinal · componente idx do MASTAN
_IDX, _SINAL = (0, 2, 1), (1.0, -1.0, 1.0)


def _malha(m):
    from nucleo.sap import mastan_cargas as MC
    from nucleo.sap.mastan import montar_mastan
    return montar_mastan(m, "verificar", trecho_max=1e12, cargas=MC.cargas_da_combinacao(m, []))   # sem subdividir


def _rigidez(mod):
    """K global (cheia ou esparsa) e os GDL livres que o solver usaria (sem a simplificação de pórtico plano). Só
    barras: a rigidez em lote do solver interno (nucleo.solver_lote.Estrutura, a mesma montagem; 23/dez: o laço
    barra a barra levava ~0,5 s num andaime de 8 mil barras) — sem guardar no cache das análises."""
    from nucleo import solver_montagem as SM
    from nucleo.solver import _sem_rigidez
    ndof = 6 * len(mod.nos)
    restr = np.array([r for no in mod.nos for r in no.restricao], bool).reshape(ndof)
    if getattr(mod, "cascas", None) or getattr(mod, "restricoes_lin", None):
        if ndof > CASCA_MAX:
            return None, None
        K = SM._montar(mod, None)[0]
        livre = ~restr
        livre &= ~_sem_rigidez(mod, K, livre)
        return K, livre
    from nucleo import solver_lote as SL, solver_rapido as SR
    est = SL.Estrutura(mod, SL._liberados(mod))
    return est.K, SR.livres(mod, est, restr)[0]


def _lu(A):
    """SuperLU em modo simétrico (pivô na diagonal, ~3× mais rápido que a LU com pivoteamento num andaime de 14 mil
    GDL livres); falhou ou deu não finito → a LU de antes (MMD de Aᵀ+A com pivoteamento parcial)."""
    from scipy.sparse.linalg import splu
    try:
        lu = splu(A, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options={"SymmetricMode": True})
        if np.all(np.isfinite(lu.solve(np.ones(A.shape[0])))):
            return lu
    except RuntimeError:
        pass
    return splu(A, permc_spec="MMD_AT_PLUS_A")


def _subespaco(Kr, s: np.ndarray, iteracoes: int = 4):
    """Menores autovalores de S·K·S por iteração inversa em bloco (1 fatoração LU + poucas resoluções). Com o
    deslocamento −1e-9, um modo sem rigidez cresce ~10⁴ vezes mais por iteração que o modo real mais flexível:
    4 iterações bastam para separá-los (o eigsh levava 4 s num modelo de 16 mil GDL; isto, ~0,2 s)."""
    from scipy.sparse import csc_matrix, diags, identity
    n = len(s)
    Ks = (diags(s) @ csc_matrix(Kr) @ diags(s)).tocsc()
    lu = _lu((Ks + 1e-9 * identity(n, format="csc")).tocsc())
    X = np.random.default_rng(0).standard_normal((n, min(N_MODOS, n)))
    for _ in range(iteracoes):
        X, _ = np.linalg.qr(lu.solve(X))
    w, Y = np.linalg.eigh(X.T @ (Ks @ X))
    return w, X @ Y


def _modos_nulos(K, livre) -> list[np.ndarray]:
    """Vetores (6n, GDL globais do MASTAN) dos modos com autovalor normalizado < TOL."""
    idx = np.flatnonzero(livre)
    if not len(idx):
        return []
    if hasattr(K, "tocsr"):
        Kr = K.tocsr()[idx][:, idx]
        dg = np.abs(Kr.diagonal())
    else:
        Kr = K[np.ix_(idx, idx)]
        dg = np.abs(np.diag(Kr))
    s = 1.0 / np.sqrt(np.where(dg > 0, dg, 1.0))
    n = len(idx)
    if n <= DENSO_MAX:
        Kd = Kr.toarray() if hasattr(Kr, "toarray") else Kr
        w, v = np.linalg.eigh(s[:, None] * Kd * s[None, :])
    else:
        w, v = _subespaco(Kr, s)
    out = []
    for k in np.argsort(w)[:N_MODOS]:
        if w[k] < TOL:
            u = np.zeros(len(livre))
            u[idx] = s * v[:, k]
            out.append(u)
    return out


def _sap(vec3) -> np.ndarray:
    return np.array([_SINAL[k] * vec3[_IDX[k]] for k in range(3)])


def _descrever(mod, u: np.ndarray) -> str:
    """'giro em torno de X' / 'translação Z' (corpo rígido) ou 'mecanismo interno, sobretudo translação Y'."""
    U = u.reshape(-1, 6)
    P = np.array([[no.x, no.y, no.z] for no in mod.nos], float)
    T = np.array([_sap(t) for t in U[:, :3]])
    Rt = np.array([_sap(r) for r in U[:, 3:]])
    mov = np.linalg.norm(T, axis=1)
    if mov.max() < 1e-12:                                       # só giro de nós (sem translação)
        k = int(np.argmax(np.abs(Rt).sum(axis=0)))
        return f"giro dos nós em torno de {EIXOS[k]}"
    Psap = np.array([_sap(p) for p in P])
    sel = mov > 1e-3 * mov.max()
    c = Psap[sel].mean(axis=0)
    esc = max(float(np.ptp(Psap, axis=0).max()), 1.0)
    # u = t + ω × (p − c) nas translações e θ = ω nos giros (linhas dos giros × esc: mesma ordem de grandeza)
    lin = [np.hstack([np.eye(3), -np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]])])
           for r in Psap[sel] - c]
    lin += [np.hstack([np.zeros((3, 3)), esc * np.eye(3)])] * int(sel.sum())
    A, y = np.vstack(lin), np.r_[T[sel].ravel(), esc * Rt[sel].ravel()]
    x, *_ = np.linalg.lstsq(A, y, rcond=None)
    resto = np.linalg.norm(A @ x - y) / (np.linalg.norm(y) or 1.0)
    tr, gi = np.abs(x[:3]), np.abs(x[3:]) * esc
    if gi.max() > 0.1 * tr.max():                     # o giro define o movimento (a translação depende do centro)
        nome = f"giro em torno de {EIXOS[int(np.argmax(gi))]}"
    else:
        nome = f"translação {EIXOS[int(np.argmax(tr))]}"
    return (f"move-se como corpo rígido ({nome})" if resto < 0.05 else
            f"mecanismo interno (sobretudo {nome})")


def _quem_move(m, mapa, mod, u: np.ndarray) -> tuple[list, list]:
    """Nós (do modelo) e barras que se movem no modo: os que andam > 10 % do maior deslocamento."""
    U = u.reshape(-1, 6)
    mov = np.linalg.norm(U[:, :3], axis=1)
    if mov.max() < 1e-12:
        mov = np.linalg.norm(U[:, 3:], axis=1)
    lim = 0.1 * mov.max()
    movem = {k + 1 for k in np.flatnonzero(mov > lim)}
    nos = sorted(j for j, k in mapa["juntas"].items() if k in movem and j in m.juntas)
    barras = []
    for f, d in mapa["barras"].items():
        els = [mod.barras[e - 1] for e in d.get("elementos", ()) if 0 < e <= len(mod.barras)]
        if f in m.barras and any(b.ni in movem or b.nj in movem for b in els):
            barras.append(f)
    return nos, sorted(barras)


_GUARDADOS: dict = {}               # hash do modelo → resultado (os 4 últimos)


def mecanismos(m) -> list[dict] | None:
    """Modos sem rigidez da estrutura (ver o cabeçalho). None = não deu para conferir. Guardado pelo hash do
    conteúdo do modelo (22/dez: o Analisar refazia a malha e a fatoração a cada F5 — ~0,4 s; o hash custa ~0,02 s
    num andaime de 2 410 barras); devolve cópia."""
    import copy
    from types import SimpleNamespace
    from nucleo import cache_disco as CD
    ch = CD.chave_modelo(SimpleNamespace(sap=m))           # a mesma chave do cache em disco (esboço sem prox_id)
    if ch is None:
        return _mecanismos(m)
    if ch not in _GUARDADOS:
        _GUARDADOS[ch] = _mecanismos(m)
        while len(_GUARDADOS) > 4:
            _GUARDADOS.pop(next(iter(_GUARDADOS)))
    return copy.deepcopy(_GUARDADOS[ch])


def _mecanismos(m) -> list[dict] | None:
    if not m.barras or not m.restricoes:
        return []
    try:
        mod, mapa = _malha(m)
        K, livre = _rigidez(mod)
        if K is None:
            return None
        modos = _modos_nulos(K, livre)
    except Exception:  # noqa: BLE001 — conferência auxiliar: o resto da verificação segue
        from nucleo import registro_erros as R
        R.anotar("verificar modelo: rigidez")
        return None
    if not modos:
        return []
    nos, barras, desc = set(), set(), []
    for u in modos:                     # vários modos nulos: um item só (a combinação deles é arbitrária)
        n, b = _quem_move(m, mapa, mod, u)
        nos.update(n)
        barras.update(b)
        d = _descrever(mod, u)
        if d not in desc:
            desc.append(d)
    qt = "um movimento" if len(modos) == 1 else f"{len(modos)}{'+' if len(modos) >= N_MODOS else ''} movimentos"
    return [{"texto": f"Mecanismo: a estrutura não tem rigidez para {qt} — {'; '.join(desc)}. O solver acharia "
                      "deslocamentos enormes. Confira apoios (alinhados?) e rótulas/liberações nos nós destacados.",
             "nos": sorted(nos), "barras": sorted(barras)}]
