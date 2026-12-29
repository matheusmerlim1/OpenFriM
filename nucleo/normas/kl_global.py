"""Comprimento de flambagem pela análise de flambagem GLOBAL (opção da verificação, 20/dez).

Em vez de K = 1 com o comprimento do objeto, cada barra comprimida recebe o comprimento de flambagem que leva a sua
força normal à carga crítica da estrutura inteira (AISC 360 Apêndice 7, 7.2.3(b) / NBR 8800 Anexo E com a força
axial de flambagem elástica obtida da análise de estabilidade):

    Ne = λ·N   →   KL = π·√(E·I / (λ·N))     (em cada eixo: I33 → KL3, I22 → KL2)

λ = fator de carga do 1º modo POSITIVO da flambagem elástica da estrutura (solver interno, análise "flamb") na MESMA
combinação; N = maior compressão da barra nessa combinação (1ª ordem). A torção e a FLT usam o comprimento do eixo
lateral (KL2), como o XLLTB do SAP2000, ou o Lz fixo da opção (torção travada nos nós). Barra tracionada (ou sem
λ) fica com K = 1 e o comprimento do objeto.
Os autovalores negativos (carga invertida) não entram: o solver só devolve λ > 0 — sem λ positivo a combinação fica
com K = 1 e aviso.
"""
from __future__ import annotations

import math

from .kl_global_lote import _com_k

AVISO_SEM_LAMBDA = ("combinação sem autovalor positivo de flambagem global: K = 1 (comprimento do objeto) — "
                    "autovalores negativos (carga invertida) são ignorados")


def lambdas(proj, combos: list[str]) -> tuple[dict, list[str]]:
    """{combinação: λ do 1º modo positivo} pela análise "flamb" do solver interno; avisos. Modelo com partes
    independentes (sem nó em comum, nucleo.flambagem_partes): {combinação: Partes} — cada barra com o λ da sua
    parte (23/dez: o 1º modo de uma parte entrava no KL das barras da outra)."""
    out, avisos = {}, []
    faltam = [c for c in dict.fromkeys(combos) if (c, "flamb") not in proj.rodadas]
    if len(faltam) > 1:              # de uma vez: em processos no modelo grande (nucleo.flambagem_processos, 24/dez);
        proj.rodar_varias(faltam, "flamb", "interno")    # a que falhar roda de novo abaixo e o erro sobe como antes
    for c in combos:
        rod = proj.rodadas.get((c, "flamb")) or proj.rodar(c, "flamb", "interno")
        partes = getattr(rod.final, "partes", None) if rod.passos else None
        if partes:
            from ..flambagem_partes import parte_das_barras
            lp = partes["lambdas"]
            out[c] = Partes(lp, parte_das_barras(proj.malha(c)[0], proj.mapa(c), partes))
            avisos += [f"{c}, parte {k + 1} de {len(lp)}: {AVISO_SEM_LAMBDA}" for k, x in enumerate(lp) if not x]
            continue
        pos = [float(lam) for lam, _ in (rod.modos or []) if lam > 0]
        if pos:
            out[c] = min(pos)
        else:
            avisos.append(f"{c}: {AVISO_SEM_LAMBDA}")
    return out, avisos


class Partes:
    """λ de cada parte independente do modelo numa combinação e a parte de cada barra SAP."""
    __slots__ = ("lambdas", "barra")

    def __init__(self, lambdas: list, barra: dict):
        self.lambdas, self.barra = list(lambdas), dict(barra)

    def da_barra(self, f) -> tuple[float | None, int | None]:
        """(λ da parte da barra, nº da parte 0-based)."""
        p = self.barra.get(f)
        return (None, None) if p is None else (self.lambdas[p], p)


def _lam(v, f) -> tuple:
    """(λ, extra do detalhe) da barra f: número (uma parte) ou Partes."""
    if isinstance(v, Partes):
        lam, p = v.da_barra(f)
        return lam, ({} if p is None else {"parte": p + 1, "partes": len(v.lambdas)})
    return v, {}


def fatores(sec, E: float, L: float, lam: float | None, N: float, lz: float | None = None) -> dict | None:
    """{kx, ky, kz, KL3, KL2, Lz, lambda, N} da barra (N > 0 compressão, N); None = sem compressão / sem λ.
    lz = comprimento à torção / FLT fixo (mm); sem ele, Lz = KL2."""
    if not lam or N <= 1e-9 or L <= 0:
        return None
    kl3 = math.pi * math.sqrt(E * sec.Ix / (lam * N))
    kl2 = math.pi * math.sqrt(E * sec.Iy / (lam * N))
    lz_ = float(lz) if lz else kl2
    return {"kx": kl3 / L, "ky": kl2 / L, "kz": lz_ / L, "KL3": kl3, "KL2": kl2, "Lz": lz_, "lambda": lam, "N": N,
            "L": L}


def verificar(func, itens: list, dados: list, metodo, opc: dict, lams: dict, lz: float | None = None,
              lote: tuple | None = None) -> list:
    """Como lote.verificar, combinação a combinação, com a Secao de cada barra levando os k da flambagem global.
    itens = [(sec, E, nu, Fy, L, f)]. O resultado guarda detalhes["kl_global"] da combinação que governou.
    lote = (preparar, razoes) da norma: a combinação que governa é escolhida em lote (nucleo.normas.kl_global_lote,
    r29) e a verificar_barra roda só nela; sem lote, 1 combinação ou linhas incompatíveis: o laço barra a barra."""
    from .aisc360_16 import Resultado
    esc = None
    if lote and lote[0] is not None and len(dados) > 1:
        from .kl_global_lote import escolher
        esc = escolher(lote[0], lote[1], itens, dados, metodo, opc, lams, lz, fatores, _lam)
    if esc is None:
        return [_laco(func, it, dados, metodo, opc, lams, lz) for it in itens]
    venc, kv, inteira = esc
    out = []
    for i, it in enumerate(itens):
        if inteira[i]:
            out.append(_laco(func, it, dados, metodo, opc, lams, lz))
            continue
        if venc[i] < 0:
            out.append(Resultado())
            continue
        sec, E, nu, Fy, L, f = it
        cd, k = dados[venc[i]], kv[i]
        r = func(sec if k is None else _com_k(sec, k), E, nu, Fy, L, {cd.nome: cd.pontos(cd.pos[f])}, metodo, **opc)
        if k is not None:
            r.detalhes = {**(r.detalhes or {}), "kl_global": k}
        out.append(r)
    return out


def _laco(func, item, dados: list, metodo, opc: dict, lams: dict, lz):
    """Uma barra combinação a combinação (o laço de antes da r29)."""
    from .aisc360_16 import Resultado
    sec, E, nu, Fy, L, f = item
    melhor, kl_m = Resultado(), None
    for cd in dados:
        s = cd.pos.get(f)
        if s is None:
            continue
        pts = cd.pontos(s)
        N = max((-float(p["P"]) for p in pts), default=0.0)
        lam, extra = _lam(lams.get(cd.nome), f)
        k = fatores(sec, E, L, lam, N, lz)
        if k is not None and extra:
            k.update(extra)
        sc = sec if k is None else _com_k(sec, k)       # = replace(sec, kx=…, ky=…, kz=…), sem o __init__ (r62)
        r = func(sc, E, nu, Fy, L, {cd.nome: pts}, metodo, **opc)
        if r.razao > melhor.razao:
            melhor, kl_m = r, k
    if kl_m is not None:
        melhor.detalhes = {**(melhor.detalhes or {}), "kl_global": kl_m}
    return melhor


def preparar_opcoes(proj, dados: list, extra: list, opc: dict) -> dict:
    """opc["kl_global"] = True → {combinação: λ} (+ "kl_avisos"). As combinações da sobrecarga alternada
    ("<combo>" + MARCA) mudam só o M3 das vigas: usam o λ da combinação de origem."""
    if opc.get("kl_global") is not True:
        return opc
    from .sobrecarga_alternada import MARCA
    lams, avisos = lambdas(proj, [cd.nome for cd in dados])
    lams = {**lams, **{e.nome: lams[e.nome[: -len(MARCA)]] for e in extra if e.nome[: -len(MARCA)] in lams}}
    return {**opc, "kl_global": lams, "kl_avisos": avisos}


def avisar(res: dict, opc: dict) -> None:
    """Avisos do KL pela flambagem global nas barras que não receberam o KL global."""
    for r in res.values():
        if opc.get("kl_avisos") and r.get("combo") and "kl_global" not in (r.get("detalhes") or {}):
            r["aviso_kl"] = "; ".join(opc["kl_avisos"])
