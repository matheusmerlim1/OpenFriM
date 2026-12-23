"""Motor PyNite (PyNiteFEA, licença MIT — https://github.com/JWock82/Pynite): 1ª ordem e 2ª ordem (P-Δ) elásticas.

A malha de cálculo (convenção MASTAN2, Y vertical) vai para um FEModel3D com os MESMOS eixos locais do solver interno
(a rotação de cada barra no PyNite é escolhida para o y' dele coincidir com o nosso). Os esforços voltam pela força
de extremidade GLOBAL do PyNite projetada nos nossos eixos — não depende da convenção de eixos dele.

O que o PyNite não tem (falha com mensagem clara em vez de dar resultado diferente):
  vínculos entre nós, cascas, diafragmas, ligações semirrígidas (só rígida ou rótula) e temperatura.
Deformação por cortante (Ayy/Azz) não existe no elemento dele: fica como aviso.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np

from .modelo import Modelo, Resultados
from .solver import eixos_locais

ANALISES = ("1a", "2a")
CASO, COMBO = "Caso 1", "Combo 1"
DIR_NO = ("FX", "FY", "FZ", "MX", "MY", "MZ")
DIR_DESL = ("DX", "DY", "DZ", "RX", "RY", "RZ")
REACAO = ("RxnFX", "RxnFY", "RxnFZ", "RxnMX", "RxnMY", "RxnMZ")


# o instalador (opção PyNite) extrai os pacotes aqui; o .exe não leva o PyNite dentro
PASTA = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "PyNite"


def _usar_pasta():
    if PASTA.is_dir() and str(PASTA) not in sys.path:
        sys.path.append(str(PASTA))


def disponivel() -> bool:
    import importlib.util
    _usar_pasta()
    return importlib.util.find_spec("Pynite") is not None


def _exigir():
    _usar_pasta()
    try:
        from Pynite import FEModel3D
    except ImportError:
        raise RuntimeError("PyNite não está instalado — rode o instalador do OpenFriM e marque "
                           "PyNite (ou, pelo código: pip install PyNiteFEA)") from None
    return FEModel3D


def plano_xy(mod: Modelo) -> bool:
    """Pórtico plano XY (como o MASTAN2 e o solver interno): aí UZ, RX e RY ficam travados."""
    from .solver_lote import carga_fora_do_plano
    return (not getattr(mod, "cascas", None) and not getattr(mod, "restricoes_lin", None)
            and all(no.z == 0 for no in mod.nos)
            and not any(no.carga[g] or no.recalque[g] for no in mod.nos for g in (2, 3, 4))
            and all(abs(np.sin(2 * b.beta)) < 1e-9 for b in mod.barras) and not carga_fora_do_plano(mod))


def nao_suportado(mod: Modelo) -> list[str]:
    """O que o PyNite não representa (vazio = pode rodar)."""
    faltas = []
    if getattr(mod, "vinculos", None):
        faltas.append("vínculos entre nós (links)")
    if getattr(mod, "cascas", None):
        faltas.append("cascas (áreas)")
    if getattr(mod, "restricoes_lin", None):
        faltas.append("diafragma / corpo rígido")
    for b in mod.barras:
        for lig in (b.lig_i, b.lig_j):
            for k in (lig.kz, lig.ky):
                if k != 0 and not np.isinf(k):
                    faltas.append(f"ligação semirrígida (barra {b.id})")
                    break
        if any(b.temperatura[:3]) and b.temperatura[3]:
            faltas.append(f"temperatura (barra {b.id})")
    return list(dict.fromkeys(faltas))


def _rotacao(membro, ey: np.ndarray) -> float:
    """Ângulo (graus) que leva o y' do PyNite (sem rotação) ao nosso y'."""
    membro.rotation = 0.0
    R0 = np.asarray(membro.T())[:3, :3]
    return math.degrees(math.atan2(float(ey @ R0[2]), float(ey @ R0[1])))


def montar(mod: Modelo):
    """FEModel3D com a malha; devolve (modelo PyNite, avisos)."""
    FEModel3D = _exigir()
    faltas = nao_suportado(mod)
    if faltas:
        sug = ("troque o motor para OpenSees (Analisar → Motor), que tem a mola" if any("semirrígida" in f for f in faltas)
               else "use o solver interno ou o OpenSees")
        raise ValueError("o PyNite não representa: " + "; ".join(faltas) + " — " + sug)
    fe = FEModel3D()
    avisos = []
    plano = plano_xy(mod)
    for no in mod.nos:
        fe.add_node(f"N{no.id}", no.x, no.y, no.z)
    for m in mod.materiais:
        fe.add_material(f"M{m.id}", m.E, m.G, m.nu, m.peso or 0.0, m.Fy)
    for s in mod.secoes:
        fe.add_section(f"S{s.id}", s.A, s.Iyy, s.Izz, s.J)
        if np.isfinite(s.Ayy) or np.isfinite(s.Azz):
            avisos.append("PyNite: deformação por cortante desprezada (elemento de Euler-Bernoulli)")
    ligadas = set()
    for b in mod.barras:
        nome = f"B{b.id}"
        fe.add_member(nome, f"N{b.ni}", f"N{b.nj}", f"M{b.material}", f"S{b.secao}")
        ligadas.update((b.ni, b.nj))
        xi = np.array([mod.no(b.ni).x, mod.no(b.ni).y, mod.no(b.ni).z])
        xj = np.array([mod.no(b.nj).x, mod.no(b.nj).y, mod.no(b.nj).z])
        mem = fe.members[nome]
        mem.rotation = _rotacao(mem, eixos_locais(xi, xj, b.beta)[1])
        rz_i, ry_i, rz_j, ry_j = b.lig_i.kz == 0, b.lig_i.ky == 0, b.lig_j.kz == 0, b.lig_j.ky == 0
        if rz_i or ry_i or rz_j or ry_j:
            fe.def_releases(nome, Ryi=ry_i, Rzi=rz_i, Ryj=ry_j, Rzj=rz_j)
        for k, (w, dw) in enumerate(zip(b.carga_unif, b.carga_var)):    # carga linear: w̄ ∓ Δw/2 nas pontas
            if w or dw:
                fe.add_member_dist_load(nome, ("Fx", "Fy", "Fz")[k], w - dw / 2, w + dw / 2, case=CASO)
    for no in mod.nos:
        r = list(no.restricao)
        if plano:
            r[2] = r[3] = r[4] = True
        if no.id not in ligadas:
            r = [True] * 6                       # nó solto: sem rigidez
        if any(r):
            fe.def_support(f"N{no.id}", *r)
        for g in range(6):
            if no.restricao[g] and no.recalque[g]:
                fe.def_node_disp(f"N{no.id}", DIR_DESL[g], no.recalque[g])
            if no.carga[g]:
                fe.add_node_load(f"N{no.id}", DIR_NO[g], no.carga[g], case=CASO)
    fe.add_load_combo(COMBO, {CASO: 1.0})
    return fe, list(dict.fromkeys(avisos))


def _resultados(mod: Modelo, fe, tipo: str) -> Resultados:
    n = len(mod.nos)
    d = np.zeros((n, 6))
    R = np.zeros((n, 6))
    for i, no in enumerate(mod.nos):
        pn = fe.nodes[f"N{no.id}"]
        d[i] = [getattr(pn, k).get(COMBO, 0.0) for k in DIR_DESL]
        if any(no.restricao):
            R[i] = [getattr(pn, k).get(COMBO, 0.0) for k in REACAO]
    esf = np.zeros((len(mod.barras), 12))
    for e, b in enumerate(mod.barras):
        xi = np.array([mod.no(b.ni).x, mod.no(b.ni).y, mod.no(b.ni).z])
        xj = np.array([mod.no(b.nj).x, mod.no(b.nj).y, mod.no(b.nj).z])
        T = np.kron(np.eye(4), eixos_locais(xi, xj, b.beta))
        esf[e] = T @ np.asarray(fe.members[f"B{b.id}"].F(COMBO), dtype=float).ravel()
    return Resultados(tipo=tipo, fator_carga=1.0, desloc=d, reacoes=R, esforcos=esf)


def rodar(mod: Modelo, analise: str) -> tuple[list[Resultados], list[str], str]:
    """(passos, avisos, log). analise = "1a" (linear) ou "2a" (P-Δ do PyNite)."""
    if analise not in ANALISES:
        raise ValueError("o PyNite faz 1ª e 2ª ordem elástica — flambagem e inelástica são do OpenSees "
                         "(flambagem também no solver interno e no Code_Aster)")
    fe, avisos = montar(mod)
    try:
        if analise == "1a":
            fe.analyze_linear(check_stability=True)
        else:
            fe.analyze_PDelta(check_stability=True)
    except Exception as e:                      # o PyNite levanta Exception genérica para instabilidade
        raise RuntimeError(f"PyNite: {e}") from None
    tipo = "1a-elastica" if analise == "1a" else "2a-elastica"
    log = f"PyNite: {len(mod.nos)} nós, {len(mod.barras)} barras — {tipo}"
    return [_resultados(mod, fe, tipo)], avisos, log
