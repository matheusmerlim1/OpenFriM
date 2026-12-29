"""Curvatura imposta LINEAR ao longo da barra (FRAME LOADS - STRAIN Curvature2/3 com joint pattern) — erros-47.

Medido no SAP2000 26 (testes/bateria_sap_erros47, erros47_sap.json): com padrão de nós a curvatura varia
linearmente de κ·p_i a κ·p_j (no Strain11/12/13 e na Curvature1 a média dos dois nós dá o mesmo nas pontas — é o
que se lê; na curvatura de flexão não: a barra engastada e apoiada difere 1,4 % da média). Padrao.curvaturas guarda a
média (a2, a3) e Padrao.curvaturas_var a variação Δ = a(j) − a(i) (mesma convenção, 1/mm).

Na malha cada elemento [x0, x1] da barra (comprimento L) recebe a média dele, a + Δ·(ξ − ½) (ξ = meio do elemento
/ L), e a parte antissimétrica Δe = Δ·Le/L, cuja forma livre (nó i parado, v'' = −a) é só translação:
v_j = Δe·Le²/12, θ_j = 0 — a mesma de uma distorção imposta γ = Δ·Le²/(12·L) (nucleo/temperatura_barra), com o
engaste exato (−k·d₀). Os esforços nas pontas e ao longo do elemento (sem carga distribuída: estáticos) são os
mesmos da curvatura linear.

No .$2k gravado a variação volta como Curvature2/3 com um padrão de nós próprio por barra ("OFMcv<n>": −Δ/2 no nó
i e +Δ/2 no j, média nula; a média segue no gradiente/curvatura uniforme)."""
from __future__ import annotations

import numpy as np

from nucleo.sap.constantes import SAP_PARA_MASTAN


def da_combinacao(m, casos, padrao) -> dict:
    """barra → Δ global (Δa2·e2 + Δa3·e3, × fator) da combinação."""
    out: dict = {}
    for caso, fc in casos:
        for f, d2, d3 in getattr(padrao(caso), "curvaturas_var", []):
            _, e2, e3 = m.eixos_sap(f)
            out[f] = out.get(f, 0.0) + fc * (d2 * e2 + d3 * e3)
    return out


def rigidos(mod, ids) -> list | None:
    """Quais elementos ids são trecho rígido de offset (nucleo/sap/offsets_barra.secao_rigida); None: nenhum."""
    so = set(mod.__dict__.get("_secoes_off", {}).values())
    if not so:
        return None
    r = [mod.barras[e - 1].secao in so for e in ids]
    return r if any(r) else None


def sem_curvatura(t: tuple) -> tuple:
    """Trecho rígido do offset (erros-47, bateria_sap_erros47b: SAP2000 26 com rz 0,5 e 1): a curvatura imposta não
    age nele (com ela as reações saíam 8 % e 18 % maiores); o axial, a distorção e a torção agem (medido: Strain11,
    ΔT e Strain12 em toda a barra)."""
    return (t[0], 0.0, 0.0) + tuple(t[3:]) if (t[1] or t[2]) else t


def temperaturas(cg: dict, f: int, R, cortes, n: int, tp: tuple, rig: list | None = None) -> list:
    """Barra.temperatura de cada um dos n elementos da barra f (tp = a da barra, mastan_cargas.temperatura); rig =
    rigidos(): o trecho rígido do offset fica sem a curvatura."""
    out = _temperaturas(cg, f, R, cortes, n, tp)
    if rig:
        out = [sem_curvatura(tp) if r else t for t, r in zip(out, rig)]      # tp: sem a parte linear também
    return out


def _temperaturas(cg: dict, f: int, R, cortes, n: int, tp: tuple) -> list:
    dv = cg.get("curv_var", {}).get(f)
    if dv is None or R is None or n <= 0:
        return [tp] * n
    L = float(cortes[n] - cortes[0])
    if L <= 0.0:
        return [tp] * n
    dl = R @ (SAP_PARA_MASTAN @ np.asarray(dv, float))
    base = list(tp) + [0.0] * (7 - len(tp))
    base[3] = 1.0
    out = []
    for k in range(n):
        x0, x1 = float(cortes[k]), float(cortes[k + 1])
        le, xi = x1 - x0, (0.5 * (x0 + x1) - cortes[0]) / L - 0.5
        t = list(base)
        t[1] += float(dl[1]) * xi
        t[2] += float(dl[2]) * xi
        t[4] += float(dl[1]) * le * le / (12.0 * L)
        t[5] += float(dl[2]) * le * le / (12.0 * L)
        out.append(tuple(t))
    return out


def partir(p, f: int, pedacos: list) -> None:
    """Barra f partida (nucleo/edicao/nos_barras) em pedaços [(barra, ξ0, ξ1)] (o 1º é a própria f): as curvaturas
    uniformes já foram copiadas; cada pedaço recebe a correção da média e a sua variação."""
    var = [c for c in getattr(p, "curvaturas_var", []) if c[0] == f]
    if not var:
        return
    p.curvaturas_var = [c for c in p.curvaturas_var if c[0] != f]
    for _, d2, d3 in var:
        for b, x0, x1 in pedacos:
            xi = 0.5 * (x0 + x1) - 0.5
            p.curvaturas.append((b, d2 * xi, d3 * xi))
            p.curvaturas_var.append((b, d2 * (x1 - x0), d3 * (x1 - x0)))


def linhas_s2k(m, F, J) -> tuple[list, list, list]:
    """(linhas de FRAME LOADS - STRAIN, JOINT PATTERN DEFINITIONS, JOINT PATTERN ASSIGNMENTS) das variações:
    Curvature3 = −a2, Curvature2 = −a3 (erros-46); valor 1 × o padrão de nós próprio."""
    st, defs, atr = [], [], []
    n = 0
    for nome, p in m.padroes.items():
        for f, d2, d3 in getattr(p, "curvaturas_var", []):
            if f not in m.barras:
                continue
            for d, comp in ((d2, "Curvature3"), (d3, "Curvature2")):
                if not d:
                    continue
                n += 1
                pn = f"OFMcv{n}"
                defs.append({"Pattern": pn})
                b = m.barras[f]
                atr += [{"Joint": J(b["i"]), "Pattern": pn, "Value": d / 2.0},
                        {"Joint": J(b["j"]), "Pattern": pn, "Value": -d / 2.0}]
                st.append({"Frame": F(f), "LoadPat": nome, "Component": comp, "Curvature": 1.0, "JtPattern": pn})
    return st, defs, atr
