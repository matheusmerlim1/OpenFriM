"""Sobrecarga alternada nas vigas — o "Pattern Live Load Factor" do Steel Frame Design do SAP2000 (20/dez).

Nas barras de projeto "Beam" (horizontais), além dos esforços da combinação, o SAP2000 verifica um 2º conjunto em que
o momento M3 da parcela de sobrecarga (padrões "Live") perde os momentos de extremidade, multiplicado pelo fator
(preferência PatLLF, 0,75 por padrão):

    M3' = M3 − M3_L + f·(M3_L − [M3_L(i) + (M3_L(j) − M3_L(i))·x/L])

(simula a sobrecarga só no vão da viga, com os vizinhos descarregados). Conferido no galpão (barra 24, tubo 4"):
SAP2000 "DESIGN FORCES FOR BEAMS" = 1 093 kN·mm em x = 1 500, contra 783 da análise; a fórmula dá 1 056 com os
esforços do OpenFriM (3 % = a diferença da própria análise). P, V2, V3, T e M2 não mudam.

A parcela de sobrecarga sai da 1ª ordem de cada padrão vivo (superposição, M3_L = Σ fator·M3 do padrão) — as rodadas
desses padrões são tiradas de proj.rodadas no fim (não aparecem no relatório); os esforços ficam em proj._vivos. As combinações a mais vão para o
lote com o nome "<combo>" + MARCA; verificar_modelo devolve o nome original e marca o resultado."""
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
    cache = proj.__dict__.setdefault("_vivos", {})    # (padrão, motor) → Combo; Projeto.atualizar esvazia
    faltam = [p for p in padroes if (p, motor) not in cache]
    if faltam:
        from .lote import combo_da_rodada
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
    unit = {p: cache[(p, motor)] for p in padroes}
    out = []
    for cd in dados:
        if cd.nome in vivas:
            novo = _alternada(cd, vivas[cd.nome], unit, vig, fat)
            if novo is not None:
                out.append(novo)
    return out


def _alternada(cd, viva: list, unit: dict, vig: set, fat: float):
    """Cópia da combinação com M3' nas vigas (None se nenhuma viga mudou)."""
    M3 = cd.M3.copy()
    mudou = False
    for f, s in cd.pos.items():
        if f not in vig:
            continue
        k, j = int(cd.ini[s]), int(cd.fim[s])
        x = np.asarray(cd.xs[k:j], float)
        ml = np.zeros(j - k)
        for p, fp in viva:
            u = unit[p]
            su = u.pos.get(f)
            if su is None:
                continue
            ku, ju = int(u.ini[su]), int(u.fim[su])
            xu = np.asarray(u.xs[ku:ju], float)
            mu = u.M3[ku:ju]
            # np.allclose(xu, x) por extenso (23/dez: ~20 µs por barra só de chamada; finitos: o mesmo teste)
            mesmas = len(xu) == len(x) and bool((np.abs(xu - x) <= 1e-8 + 1e-5 * np.abs(x)).all())
            ml += fp * (mu if mesmas else np.interp(x, xu, mu))
        if not ml.any() or len(x) < 2 or x[-1] <= x[0]:
            continue
        lin = ml[0] + (ml[-1] - ml[0]) * (x - x[0]) / (x[-1] - x[0])
        M3[k:j] = M3[k:j] - ml + fat * (ml - lin)
        mudou = True
    if not mudou:
        return None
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
