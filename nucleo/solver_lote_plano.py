"""Quando o solver interno em lote cobre o modelo (pode) e quando vale o atalho do pórtico plano XY (plano,
plano_geometrico, carga_fora_do_plano). Saiu de nucleo/solver_lote.py (370 linhas — rodada 25 de organização), que
reexporta os quatro; nucleo.solver_montagem usa o mesmo plano (a cópia _plano de lá foi unida a esta)."""
from __future__ import annotations

import numpy as np

from .modelo import Modelo


def pode(mod: Modelo) -> bool:
    """O lote cobre o modelo? Cascas, diafragmas/corpo rígido e mola na ponta da barra (erros-16,
    nucleo/solver_molas_ponta) seguem pela montagem barra a barra do solver.py."""
    from .solver_molas_ponta import tem
    return not getattr(mod, "cascas", None) and not getattr(mod, "restricoes_lin", None) and not tem(mod)


def plano_geometrico(mod: Modelo) -> bool:
    """Geometria de pórtico plano XY: nós em z = 0, eixos principais no plano e nenhuma barra com centro de
    cisalhamento fora do centroide (U: a força no plano torce o perfil — RX acoplado a v —, então o atalho de travar
    UZ, RX, RY tirava a torção; 24/dez: balanço de U com força só no plano, giro 0 contra R1 = 0,1984 rad do
    SAP2000)."""
    if getattr(mod, "molas_par", None):        # mola acoplada/apoio local (erros-25): pode ligar fora do plano
        return False
    if not (pode(mod) and all(no.z == 0 for no in mod.nos)
            and all(abs(np.sin(2 * b.beta)) < 1e-9 for b in mod.barras)):
        return False
    usadas = {b.secao for b in mod.barras}
    return not any(s.ysc or s.zsc for k, s in enumerate(mod.secoes, start=1) if k in usadas)


def plano(mod: Modelo) -> bool:
    """Pórtico plano XY (como o MASTAN2): trava UZ, RX, RY — mesma regra do solver.py."""
    return (plano_geometrico(mod)
            and not any(no.carga[g] or no.recalque[g] for no in mod.nos for g in (2, 3, 4))
            and not carga_fora_do_plano(mod))


def carga_fora_do_plano(mod: Modelo, w=None, dw=None) -> bool:
    """Carga distribuída de barra com componente em Z global (fora do plano XY): aí o atalho do pórtico plano não
    vale. Antes só as cargas NODAIS contavam — o pilar desenhado no plano XZ do SAP2000 com vento em Y perdia a carga
    (deslocamento e giro 0 contra R1 = 0,000976 rad do SAP2000, 23/dez). w, dw: as cargas (local) por elemento,
    quando não são as do Modelo (malha leve)."""
    from .solver import eixos_locais
    w = np.array([b.carga_unif for b in mod.barras], float) if w is None else np.asarray(w, float)
    dw = np.array([b.carga_var for b in mod.barras], float) if dw is None else np.asarray(dw, float)
    w, dw = w.reshape(-1, 3), dw.reshape(-1, 3)
    tol = 1e-9 * max(float(np.abs(w).max(initial=0.0)), float(np.abs(dw).max(initial=0.0)))   # resto de cos(π/2)
    for k in np.flatnonzero((w[:, 1:] != 0).any(axis=1) | (dw[:, 1:] != 0).any(axis=1)):   # axial: no plano
        b = mod.barras[k]
        a, c = mod.no(b.ni), mod.no(b.nj)
        R = eixos_locais(np.array([a.x, a.y, a.z]), np.array([c.x, c.y, c.z]), b.beta)
        if abs(R[1, 2] * w[k, 1] + R[2, 2] * w[k, 2]) > tol or abs(R[1, 2] * dw[k, 1] + R[2, 2] * dw[k, 2]) > tol:
            return True
    return False
