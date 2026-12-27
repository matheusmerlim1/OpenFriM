"""Sobrecarga alternada nas vigas — o "Pattern Live Load Factor" do Steel Frame Design do SAP2000 (20/dez).

Nas barras de projeto "Beam" (horizontais), além dos esforços da combinação, o SAP2000 verifica um 2º conjunto em que
o momento M3 da parcela de sobrecarga (padrões "Live") perde os momentos de extremidade, multiplicado pelo fator
(preferência PatLLF, 0,75 por padrão):

    M3' = M3 − M3_L + f·(M3_L − [M3_L(i) + (M3_L(j) − M3_L(i))·x/L])

(simula a sobrecarga só no vão da viga, com os vizinhos descarregados). Conferido no galpão (barra 24, tubo 4"):
SAP2000 "DESIGN FORCES FOR BEAMS" = 1 093 kN·mm em x = 1 500, contra 783 da análise; a fórmula dá 1 056 com os
esforços do OpenFriM (3 % = a diferença da própria análise). P, V2, V3, T e M2 não mudam.

A parcela de sobrecarga sai da 1ª ordem de cada padrão vivo (superposição, M3_L = Σ fator·M3 do padrão) — as rodadas
desses padrões são tiradas de proj.rodadas no fim (não aparecem no relatório); os esforços ficam em proj._vivos. As
combinações a mais vão para o lote com o nome "<combo>" + MARCA; verificar_modelo devolve o nome original e marca o
resultado."""
from __future__ import annotations

import copy

import numpy as np

FATOR_PADRAO = 0.75
MARCA = " ⟨sobrecarga alternada⟩"
VIVOS = ("live", "reduce live", "roof live")
HORIZONTAL = 1e-4                                   # |Δz| / L abaixo disso: barra horizontal = "Beam" do SAP2000


def fator(sap) -> float:
    """PatLLF das preferências de aço (aceita "0,75"); 0,75 se não houver."""
    v = (getattr(sap, "preferencias_aco", None) or {}).get("PatLLF", FATOR_PADRAO)
    try:
        return float(str(v).replace(",", "."))
    except ValueError:
        return FATOR_PADRAO


def vigas(sap) -> set:
    """Barras horizontais (o DesignType "Beam" do SAP2000; inclinadas = Brace, verticais = Column)."""
    out = set()
    for f, b in sap.barras.items():
        d = sap.juntas[b["j"]] - sap.juntas[b["i"]]
        L = float(np.linalg.norm(d))
        if L > 0 and abs(float(d[2])) / L < HORIZONTAL:
            out.add(f)
    return out


def parcela_viva(sap, combo: str) -> list:
    """[(padrão vivo, fator)] da combinação ([] se não tiver sobrecarga ou não for linear)."""
    from ..sap.modelo_sap import expandir
    try:
        pares = expandir(sap, combo)
    except ValueError:
        return []
    return [(p, f) for p, f in pares if f and p in sap.padroes
            and str(getattr(sap.padroes[p], "tipo", "") or "").lower() in VIVOS]


def combos(proj, dados: list, norma: str, motor: str) -> list:
    """Combinações a mais (Combo com o M3 da sobrecarga alternada nas vigas) para o lote; [] quando não se aplica
    (norma fora da AISC — o SAP2000 não tem NBR 8800 —, fator ≤ 0, sem vigas ou sem sobrecarga)."""
    if not str(norma).startswith("AISC"):
        return []
    sap, fat = proj.sap, fator(proj.sap)
    vig = vigas(sap)
    if fat <= 0 or not vig:
        return []
    vivas = {cd.nome: parcela_viva(sap, cd.nome) for cd in dados}
    vivas = {c: v for c, v in vivas.items() if v}
    padroes = sorted({p for v in vivas.values() for p, _ in v})
    if not padroes:
        return []
    unit = unitarios(proj, padroes, motor, next(iter(vivas)))
    out = []
    for cd in dados:
        if cd.nome in vivas:
            novo = _alternada(cd, vivas[cd.nome], unit, vig, fat)
            if novo is not None:
                out.append(novo)
    return out


def unitarios(proj, padroes: list, motor: str, combo_ref: str) -> dict:
    """{padrão: Combo} da 1ª ordem de cada padrão com fator 1 (cache proj._vivos; da superposição das combinações da
    malha de combo_ref quando guardado; senão rodado no motor e as rodadas tiradas de proj.rodadas no fim). Também
    usado pelos B1/B2 sobrescritos (nucleo.normas.b1b2, erros-31)."""
    cache = proj.__dict__.setdefault("_vivos", {})    # (padrão, motor) → Combo; Projeto.atualizar esvazia
    faltam = [p for p in padroes if (p, motor) not in cache]
    if faltam:
        from ..superposicao import vivo_guardado
        from .lote import combo_da_rodada
        for p in faltam:                            # já resolvidos na superposição das combinações (r29)
            if (p, "1a") not in proj.rodadas:
                cd = vivo_guardado(proj, p, motor, combo_ref)
                if cd is not None:
                    cache[(p, motor)] = cd
        faltam = [p for p in faltam if (p, motor) not in cache]
        antes = set(proj.rodadas)
        try:
            if len(faltam) > 1:
                proj.rodar_varias([p for p in faltam if (p, "1a") not in proj.rodadas], "1a", motor)
            for p in faltam:
                rod = proj.rodadas.get((p, "1a")) or proj.rodar(p, "1a", motor)
                cache[(p, motor)] = combo_da_rodada(proj, rod)
        finally:
            for k in set(proj.rodadas) - antes:
                proj.rodadas.pop(k, None)
    return {p: cache[(p, motor)] for p in padroes}


def _faixas(k: np.ndarray, n: np.ndarray) -> np.ndarray:
    """Índices k[0]…k[0]+n[0]−1, k[1]…, juntos (estações de cada barra, em sequência)."""
    ini = np.cumsum(n) - n
    return np.repeat(k - ini, n) + np.arange(int(n.sum()))


def _alternada(cd, viva: list, unit: dict, vig: set, fat: float):
    """Cópia da combinação com M3' nas vigas (None se nenhuma viga mudou). Rodada 10 de tempo (23/dez): todas as
    vigas de uma vez (eram ~0,3 s por combinação no laço barra a barra do andaime grande, 118 combinações) — as
    mesmas contas elemento a elemento (ml += fp·mu padrão a padrão, a reta entre as pontas, M3 − ml + f·(ml − lin));
    viga cujas estações não batem com as do padrão segue pelo np.interp de antes, uma a uma."""
    fs = [f for f in cd.pos if f in vig]
    if not fs:
        return None
    sv = np.fromiter((cd.pos[f] for f in fs), np.int64, len(fs))
    k = np.asarray(cd.ini, np.int64)[sv]
    n = np.asarray(cd.fim, np.int64)[sv] - k
    tem = n > 0                                     # viga sem estação: ml vazio, fica como está
    if not tem.all():
        fs, k, n = [f for f, t in zip(fs, tem.tolist()) if t], k[tem], n[tem]
        if not fs:
            return None
    ini = np.cumsum(n) - n                          # 1ª posição de cada viga no vetor das estações juntas
    idx = _faixas(k, n)
    X = np.asarray(cd.xs, float)
    x = X[idx]
    loc = idx - np.repeat(k, n)                     # posição da estação dentro da viga
    ml = np.zeros(len(idx))
    for p, fp in viva:
        u = unit[p]
        su = np.fromiter((u.pos.get(f, -1) for f in fs), np.int64, len(fs))
        ha = su >= 0
        if not ha.any():
            continue
        s0 = np.where(ha, su, 0)
        ku = np.where(ha, np.asarray(u.ini, np.int64)[s0], 0)
        nu = np.where(ha, np.asarray(u.fim, np.int64)[s0] - ku, -1)
        Xu = np.asarray(u.xs, float)
        eq = ha & (nu == n)                         # mesmo nº de estações: confere as posições (np.allclose)
        req = np.repeat(eq, n)
        iu = np.where(req, np.repeat(ku, n) + loc, 0)
        perto = np.abs(Xu[iu] - x) <= 1e-8 + 1e-5 * np.abs(x)
        mesmas = eq & np.logical_and.reduceat(perto | ~req, ini)
        rm = np.repeat(mesmas, n)
        ml[rm] += fp * u.M3[iu[rm]]
        for b in np.flatnonzero(ha & ~mesmas).tolist():     # estações diferentes: interpoladas, como antes
            a0, kb, kub = int(ini[b]), int(k[b]), int(ku[b])
            sl = slice(a0, a0 + int(n[b]))
            ml[sl] += fp * np.interp(X[kb:kb + int(n[b])], Xu[kub:kub + int(nu[b])], u.M3[kub:kub + int(nu[b])])
    fim = ini + n - 1
    x0, x1 = x[ini], x[fim]
    ok = np.logical_or.reduceat(ml != 0, ini) & (n >= 2) & ~(x1 <= x0)
    if not ok.any():
        return None
    ro = np.repeat(ok, n)
    m0, m1 = np.repeat(ml[ini], n)[ro], np.repeat(ml[fim], n)[ro]
    xa, xb = np.repeat(x0, n)[ro], np.repeat(x1, n)[ro]
    mo, xo = ml[ro], x[ro]
    lin = m0 + (m1 - m0) * (xo - xa) / (xb - xa)
    M3 = cd.M3.copy()
    io = idx[ro]
    M3[io] = M3[io] - mo + fat * (mo - lin)
    novo = copy.copy(cd)
    novo.nome, novo.M3, novo._mh = cd.nome + MARCA, M3, None
    return novo


def desmarcar(out: dict, fat: float) -> None:
    """Resultado governado pela sobrecarga alternada: nome original da combinação + aviso nos detalhes."""
    for r in out.values():
        c = r.get("combo") or ""
        if c.endswith(MARCA):
            r["combo"] = c[: -len(MARCA)]
            r["detalhes"] = {**(r.get("detalhes") or {}), "sobrecarga_alternada": fat}
