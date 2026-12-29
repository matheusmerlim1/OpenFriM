"""Deformação imposta das barras da malha (campo Barra.temperatura = (dT, grad y', grad z', α)) — erros-16.

Até a erros-15 só a parte axial (ε₀ = α·dT, o Strain11 do SAP2000) entrava no solver interno; o gradiente do .$2k
(FRAME LOADS - TEMPERATURE, Type = Gradient2/Gradient3) era ignorado com aviso e o OpenSees recusava qualquer
deformação imposta. Agora, como no SAP2000, a variação linear da temperatura na seção vira curvatura imposta:
ε(y', z') = ε₀ + a_y·y' + a_z·z', com a = α·gradiente (°C/mm → 1/mm).

Forças de engastamento perfeito (sobre o elemento, ordem local u v w θx θy θz em i e em j) = −k·d₀, com d₀ a forma
livre do elemento (nó i parado): u_j = ε₀·L; plano x'y' (fibra +y' alonga → v'' = −a_y): v_j = −a_y·L²/2,
θz_j = −a_y·L; plano x'z' (w'' = −a_z, θy = −w'): w_j = −a_z·L²/2, θy_j = a_z·L. Momento constante, sem cortante
— vale também para Timoshenko — e só flexão (sem torção: o centro de cisalhamento não muda nada):
f[0] = E·A·ε₀, f[6] = −E·A·ε₀; f[5] = −E·Iz·a_y, f[11] = E·Iz·a_y; f[4] = E·Iy·a_z, f[10] = −E·Iy·a_z.
Rótula e ligação semirrígida: a condensação de quem chama trata (como na carga distribuída).

tmp: (m,) = ε₀ quando nenhuma barra tem gradiente (o caminho de sempre, mesmas operações) ou (m, 3) = ε₀, a_y, a_z.

erros-47: distorção e torção impostas (Strain12/13 e Curvature1 do SAP2000) em Barra.temperatura[4:7] = γy', γz',
κx' (sem α; a tupla antiga de 4 vale como zeros). Forma livre (nó i parado, seção sem giro, como no SAP2000 26):
v_j = γy'·L, w_j = γz'·L, θx_j = κx'·L; f = −k·d₀ com a k JÁ condensada (rótulas e molas: −kc·d₀ é a condensação
de −k·d₀) — cortante e momento linear com a flexibilidade de Timoshenko da própria barra. tmp vira (m, 6)."""
from __future__ import annotations

import numpy as np


N = 7                    # dT, grad y', grad z', α, γy', γz', κx'


def matriz(T) -> np.ndarray:
    """(m, 7) de Barra.temperatura (tuplas de 4 — sem distorção — ou de 7, misturadas ou não)."""
    try:
        A = np.asarray(T, float)
    except ValueError:                           # tuplas de tamanhos diferentes
        A = np.array([tuple(t) + (0.0,) * (N - len(t)) for t in T], float)
    A = A.reshape(-1, A.shape[-1]) if A.ndim > 1 else A.reshape(1, -1) if A.size in (4, N) else A.reshape(-1, 4)
    return A if A.shape[1] == N else np.pad(A, ((0, 0), (0, N - A.shape[1])))


def arrays(T4) -> np.ndarray:
    """(m, 4|7) de Barra.temperatura → tmp: (m,) = dT·α sem gradiente; (m, 3) = α·(dT, grad y', grad z') com;
    (m, 6) = esses três + γy', γz', κx' quando alguma barra tem distorção/torção imposta (erros-47)."""
    T = matriz(T4)
    if T[:, 4:].any():
        return np.c_[T[:, :3] * T[:, 3:4], T[:, 4:]]
    if not T[:, 1:3].any():
        return T[:, 0] * T[:, 3]
    return T[:, :3] * T[:, 3:4]


def do_modelo(mod) -> np.ndarray:
    return arrays([b.temperatura for b in mod.barras])


def somar(f: np.ndarray, E, A, Iz, Iy, tmp: np.ndarray) -> None:
    """Soma em f (m, 12), no lugar, as forças de engastamento da deformação imposta tmp (arrays)."""
    if tmp.ndim == 1:
        ea = E * A * tmp
        f[:, 0] += ea
        f[:, 6] -= ea
        return
    ea = E * A * tmp[:, 0]
    f[:, 0] += ea
    f[:, 6] -= ea
    mz, my = E * Iz * tmp[:, 1], E * Iy * tmp[:, 2]
    f[:, 5] -= mz
    f[:, 11] += mz
    f[:, 4] += my
    f[:, 10] -= my


def d0(tmp: np.ndarray, L) -> np.ndarray | None:
    """(m, 12) forma livre da distorção/torção imposta (tmp (m, 6)); None sem ela. f −= k_condensada·d₀."""
    if tmp.ndim != 2 or tmp.shape[1] < 6 or not tmp[:, 3:].any():
        return None
    d = np.zeros((len(tmp), 12))
    d[:, 7:10] = tmp[:, 3:6] * np.asarray(L, float).reshape(-1, 1)
    return d


def fef(t, E: float, A: float, Iz: float, Iy: float) -> np.ndarray:
    """f (12) de uma barra (Barra.temperatura t) — solver.dados_barra."""
    f = np.zeros((1, 12))
    somar(f, E, A, Iz, Iy, arrays([t]))
    return f[0]


def ativa(T) -> bool:
    """Alguma deformação imposta nas linhas de Barra.temperatura (malha leve: leve.temp)?"""
    return bool(np.asarray(arrays(T)).any())


def tem(mod) -> bool:
    return any((b.temperatura[3] and any(b.temperatura[:3])) or any(b.temperatura[4:]) for b in mod.barras)


def nodais_equivalentes(mod, T4=None, aux: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(F (n, 6) global, f (m, 12) local) da deformação imposta para os motores externos (OpenSees): f = forças de
    engastamento condensadas pelas rótulas e F = −Tᵀ·f nos nós (como nucleo.carga_linear.nodais_equivalentes); os
    esforços de ponta voltam com + f (carga_linear.corrigir_esforcos). Ponta com mola: a barra termina no nó auxiliar
    do zeroLength (nucleo.opensees_molas), então a parte dessa ponta vai em aux[(id da barra, 0/1)] (somada), não em
    F (erros-17; a barra fica sem condensação, a mola está fora dela); aux None com mola → ValueError."""
    from .opensees_molas import tem_mola
    from .solver import _condensa, _k_local, eixos_locais
    T = matriz([b.temperatura for b in mod.barras] if T4 is None else T4)
    E3 = np.c_[T[:, :3] * T[:, 3:4], T[:, 4:]]
    F = np.zeros((len(mod.nos), 6))
    f = np.zeros((len(mod.barras), 12))
    idx = {no.id: k for k, no in enumerate(mod.nos)}
    for e in np.flatnonzero(E3.any(axis=1)):
        b = mod.barras[e]
        if aux is None and (tem_mola(b.lig_i) or tem_mola(b.lig_j)):
            raise ValueError(f"deformação imposta (temperatura) na barra {b.id} com mola na ponta (Partial Fixity): "
                             "use o solver interno")
        s, m = mod.secoes[b.secao - 1], mod.materiais[b.material - 1]
        ni, nj = mod.no(b.ni), mod.no(b.nj)
        xi, xj = np.array([ni.x, ni.y, ni.z]), np.array([nj.x, nj.y, nj.z])
        fe = np.zeros((1, 12))
        somar(fe, m.E, s.A, s.Izz, s.Iyy, E3[e][None])
        fe = fe[0]
        rel = [base + g for base, lig in ((0, b.lig_i), (6, b.lig_j)) for g in lig.zerados()]
        dd = d0(E3[e][None], float(np.linalg.norm(xj - xi)))
        if rel or dd is not None:
            L = float(np.linalg.norm(xj - xi))
            kc, fe = _condensa(_k_local(m.E, m.G, s.A, s.Izz, s.Iyy, s.J, L, s.Ayy, s.Azz, s.ysc, s.zsc, s.acop),
                               fe, rel)
            if dd is not None:                       # distorção/torção (erros-47): −kc·d₀
                fe = fe - kc @ dd[0]
        f[e] = fe
        g = np.kron(np.eye(4), eixos_locais(xi, xj, b.beta)).T @ fe
        espalhar(F, idx, b, g, aux)
    return F, f


def espalhar(F: np.ndarray, idx: dict, b, g: np.ndarray, aux: dict | None) -> None:
    """F[nó] −= g (12, global) nas duas pontas; ponta com mola e aux dado: em aux[(b.id, 0/1)] (nó auxiliar)."""
    from .opensees_molas import tem_mola
    for k, (no, lig) in enumerate(((b.ni, b.lig_i), (b.nj, b.lig_j))):
        if aux is not None and tem_mola(lig):
            aux[(b.id, k)] = aux.get((b.id, k), 0.0) - g[6 * k:6 * k + 6]
        else:
            F[idx[no]] -= g[6 * k:6 * k + 6]
