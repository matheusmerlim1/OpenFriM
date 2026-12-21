"""Chumbador de catálogo (produto com ETA) pela EN 1992-4:2018, método de cálculo do ETA (unidades: N, mm, MPa).

Mesmas forças do ACI (nucleo/chumbadores_aci.forcas: placa rígida, tração linear dos momentos com o lado comprimido
desprezado, corte ÷ n + torção) e a mesma geometria (nucleo/chumbadores_geom: placa = linhas × colunas, borda única
do lado +X do grupo, a ca,min do chumbador mais próximo; ressalto = circunferência, as 4 faces do ressalto cortam
Ac,N e Ac,V, peça estreita com h'ef (7.2.1.4(9)) e c1 limitado (7.2.2.5)). Resistência de cálculo = característica
do ETA ÷ γM. fck = f'c digitado, limitado à maior classe do ETA; ψc em degraus (maior classe do ETA com fck ≤ o informado).

Tração (7.2.1):
- aço, 7.2.1.3: NRd,s = NRk,s/γMs,N, no chumbador mais tracionado;
- cone de concreto, 7.2.1.4: N0Rk,c = k1·√fck·hef^1,5 (k1 = kcr,N fissurado / kucr,N não fissurado);
  NRk,c = N0Rk,c·Ac,N/A0c,N·ψs,N·ψre,N·ψec,N, scr,N = 3·hef, ccr,N = 1,5·hef, A0c,N = scr,N²,
  ψs,N = 0,7 + 0,3·c/ccr,N ≤ 1, ψre,N = 0,5 + hef/200 ≤ 1, ψec,N = 1/(1 + 2·eN/scr,N) em cada direção;
- arrancamento combinado com cone (aderência), 7.2.1.6: N0Rk,p = NRk,p(C20/25, ETA)·ψc (ψsus = 1: carga
  permanente ≤ ψ0sus), τRk = N0Rk,p/(π·d·hef); NRk,p = N0Rk,p·Ap,N/A0p,N·ψg,Np·ψs,Np·ψre,N·ψec,Np com
  scr,Np = 7,3·d·√τRk,ucr ≤ 3·hef, ccr,Np = scr,Np/2; ψ0g,Np = √n − (√n − 1)·(τRk/τRk,c)^1,5 ≥ 1,
  τRk,c = k3/(π·d)·√(hef·fck) (k3 = kcr,N / kucr,N), ψg,Np = ψ0g,Np + (s/scr,Np)^0,5·(1 − ψ0g,Np) ≥ 1;
- fendilhamento, 7.2.1.7: concreto fissurado → dispensado (7.2.1.7(2)b: resistências de concreto fissurado e
  armadura que limita as fissuras); sem borda ou com c ≥ 1,0·ccr,sp (um) / 1,2·ccr,sp (grupo) e h ≥ hmin →
  dispensado; senão NRk,sp = N0Rk,sp·Ac,N/A0c,N·ψs,N·ψre,N·ψec,N com ccr,sp, scr,sp e N0Rk,sp do ETA (espessura
  padrão se ha ≥ h, senão a mínima; o maior dos casos 1 e 2; ψh,sp = 1, sem ψc — a favor da segurança).
γMc = γc·γinst (concreto, aderência e fendilhamento à tração).

Corte (7.2.2): aço sem braço de alavanca, 7.2.2.3: VRd,s = k7·V0Rk,s/γMs,V no mais solicitado (placa encostada no
concreto ou argamassa ≤ d/2); pry-out, 7.2.2.4: VRk,cp = k8·min(NRk,c; NRk,p) do grupo todo, centrado; ruptura da
borda, 7.2.2.5 (só com borda; corte todo para a borda, ψα,V = ψec,V = ψre,V = ψs,V = 1): V0Rk,c =
k9·dnom^α·lf^β·√fck·c1^1,5 (k9 = 1,7 fissurado / 2,4), α = 0,1·(lf/c1)^0,5, β = 0,1·(dnom/c1)^0,2, lf ≤ hef e
≤ 12·dnom, A0c,V = 4,5·c1², Ac,V com profundidade min(1,5·c1; h), ψh,V = (1,5·c1/h)^0,5 ≥ 1; a pior entre a fila
perto da borda e a fila longe, cada uma com todo o corte.

Interação, 7.2.3 (Tabela 7.3): aço (βN,s)² + (βV,s)² ≤ 1; concreto βN^1,5 + βV^1,5 ≤ 1 (β = maior razão das rupturas
de concreto/aderência); vale a maior. Só quando há tração e corte."""
from __future__ import annotations

import math

import numpy as np

from nucleo import chumbadores_aci as A
from nucleo import chumbadores_catalogo as K
from nucleo import chumbadores_geom as G

ROTULOS = {"aco_tracao": "aço à tração (EN 1992-4 7.2.1.3)", "cone": "ruptura do cone de concreto (7.2.1.4)",
           "pullout": "arrancamento combinado com cone — aderência (7.2.1.6)",
           "fendilhamento": "fendilhamento (7.2.1.7)", "aco_corte": "aço ao corte (7.2.2.3)",
           "borda": "ruptura da borda ao corte (7.2.2.5)", "pryout": "pry-out — alavanca (7.2.2.4)",
           "interacao": "interação tração × corte (7.2.3)"}
TRACAO, CORTE = ("aco_tracao", "cone", "pullout", "fendilhamento"), ("aco_corte", "borda", "pryout")
NOTA = ("Chumbador de catálogo pela EN 1992-4 com os dados do ETA do fabricante (resistência característica ÷ γM do "
        "ETA). Placa de base rígida (mesma distribuição de forças do chumbador genérico); fck = f'c informado, ψc "
        "em degraus pela classe do concreto; carga permanente sem redução de aderência (ψsus = 1); corte sem braço "
        "de alavanca.")


def _it(ch) -> dict:
    return K.item(ch["produto"], ch["d"])


def _fck(ch) -> float:
    return min(float(ch["fc"]), float(K.familia(ch["produto"])["fck_max"]))


def _largura(v: np.ndarray, scr: float, ccr_menos: float, ccr_mais: float) -> float:
    """Largura projetada numa direção: ccr de cada lado e os vãos entre chumbadores limitados a scr."""
    u = np.unique(np.round(v, 6))
    return ccr_menos + ccr_mais + float(np.minimum(np.diff(u), scr).sum())


def fator_area(ch: dict, P: np.ndarray, T: np.ndarray | None, scr: float, ccr: float) -> float:
    """Ac/A0 · ψs · ψec · ψre para os chumbadores P (os tracionados; T = trações ou None = centrado). Bordas de
    nucleo/chumbadores_geom (placa: só a do lado +X; ressalto: as 4 faces)."""
    c = G.bordas(ch, P)
    lado = {f: ccr if v is None else min(ccr, max(v, 0.0)) for f, v in c.items()}
    Ac = _largura(P[:, 0], scr, lado["-x"], lado["+x"]) * _largura(P[:, 1], scr, lado["-y"], lado["+y"])
    cm = G.c_min(ch, P)
    psi_s = 1.0 if cm is None else min(1.0, 0.7 + 0.3 * max(cm, 0.0) / ccr)
    psi_ec = 1.0
    if T is not None and T.sum() > 0:
        for k in (0, 1):
            e = abs(float((T * P[:, k]).sum() / T.sum() - P[:, k].mean()))
            psi_ec *= 1.0 / (1.0 + 2.0 * e / scr)
    psi_re = min(1.0, 0.5 + float(ch["hef"]) / 200.0)
    return Ac / (scr * scr) * psi_s * psi_ec * psi_re


def hef_estreita(ch: dict, P: np.ndarray, scr: float, ccr: float) -> float:
    """hef do cone com três ou mais bordas a menos de ccr,N: h'ef = max(cmax/ccr,N; smax/scr,N)·hef (7.2.1.4(9))."""
    hef = float(ch["hef"])
    perto = [v for v in G.bordas(ch, P).values() if v is not None and v < ccr]
    if len(perto) < 3:
        return hef
    return min(hef, max(max(perto) / ccr * hef, G.s_max(P) / scr * hef))


def n_cone(ch: dict, P: np.ndarray, T: np.ndarray | None = None) -> float:
    """NRk,c (N), 7.2.1.4 (peça estreita: h'ef, com scr,N e ccr,N na mesma proporção)."""
    it, hef = _it(ch), float(ch["hef"])
    k1 = it["kcr"] if ch["fissurado"] else it["kucr"]
    scr, ccr = it["scrn_hef"] * hef, it["ccrn_hef"] * hef
    h = hef_estreita(ch, P, scr, ccr)
    q = h / hef
    return k1 * math.sqrt(_fck(ch)) * h ** 1.5 * fator_area({**ch, "hef": h}, P, T, scr * q, ccr * q)


def scr_np(ch: dict) -> float:
    it, hef = _it(ch), float(ch["hef"])
    tau_ucr = it["nrkp_ucr"] * 1e3 / (math.pi * it["d_mm"] * hef)
    return min(7.3 * it["d_mm"] * math.sqrt(tau_ucr), 3.0 * hef)


def n_aderencia(ch: dict, P: np.ndarray, T: np.ndarray | None = None) -> float:
    """NRk,p (N), 7.2.1.6 — arrancamento combinado com cone do chumbador aderente."""
    it, hef, d = _it(ch), float(ch["hef"]), float(_it(ch)["d_mm"])
    n0 = it["nrkp_cr" if ch["fissurado"] else "nrkp_ucr"] * 1e3 * K.psi_c(ch["produto"], ch["d"], float(ch["fc"]))
    scr = scr_np(ch)
    n = len(P)
    psi_g = 1.0
    if n > 1:
        tau = n0 / (math.pi * d * hef)
        tau_c = (it["kcr"] if ch["fissurado"] else it["kucr"]) / (math.pi * d) * math.sqrt(hef * _fck(ch))
        psi0 = max(1.0, math.sqrt(n) - (math.sqrt(n) - 1.0) * (tau / tau_c) ** 1.5)
        vaos = [g for k in (0, 1) for g in np.diff(np.unique(np.round(P[:, k], 6)))]
        s = min(float(np.mean(vaos)), scr) if vaos else scr
        psi_g = max(1.0, psi0 + math.sqrt(s / scr) * (1.0 - psi0))
    return n0 * psi_g * fator_area(ch, P, T, scr, scr / 2.0)


def n_fendilhamento(ch: dict, P: np.ndarray, T: np.ndarray | None = None) -> float | None:
    """NRk,sp (N), 7.2.1.7, ou None quando a verificação é dispensada."""
    it, hef, borda, ha = _it(ch), float(ch["hef"]), G.c_min(ch), ch.get("ha")
    if ch["fissurado"] or borda is None:
        return None
    pad = ha is not None and ha >= it["h_std"] - 1e-6
    casos = (("c1", "c2") if pad else ("m1", "m2"))
    ccr_min = min(it[f"{c}_ccrsp_hef"] for c in casos) * hef
    lim = 1.0 if len(A.posicoes(ch)) == 1 else 1.2
    if float(borda) >= lim * ccr_min and ha is not None and ha >= it["hmin"] - 1e-6:
        return None
    out = []
    for c in casos:
        ccr = it[f"{c}_ccrsp_hef"] * hef
        out.append(it[f"{c}_n0"] * 1e3 * fator_area(ch, P, T, it["scr_sp_ccr"] * ccr, ccr))
    return max(out)


def _v_borda(ch: dict, c1: float) -> float:
    """VRk,c (N) de uma fila paralela à borda a c1 da borda, todo o corte para a borda, 7.2.2.5."""
    it, ha = _it(ch), ch.get("ha")
    dnom = float(it["dnom"])
    lf = min(float(it["lf"]), float(ch["hef"]), 12.0 * dnom)
    k9 = 1.7 if ch["fissurado"] else 2.4
    a, b = 0.1 * (lf / c1) ** 0.5, 0.1 * (dnom / c1) ** 0.2
    V0 = k9 * dnom ** a * lf ** b * math.sqrt(_fck(ch)) * c1 ** 1.5
    ny, sy = int(ch["linhas"]), float(ch["sy"])
    larg = (ny - 1) * min(sy, 3.0 * c1) + 3.0 * c1
    prof = 1.5 * c1 if not ha else min(1.5 * c1, float(ha))
    psi_h = max(1.0, math.sqrt(1.5 * c1 / float(ha))) if ha else 1.0
    return larg * prof / (4.5 * c1 * c1) * psi_h * V0


def _v_fila(ch: dict, fila: dict) -> float:
    """VRk,c (N) de uma fila do ressalto (nucleo/chumbadores_geom.linhas_corte), todo o corte para a face: Ac,V com
    a largura cortada pelas faces laterais e vãos ≤ 3·c1, ψs,V = 0,7 + 0,3·c2/(1,5·c1) ≤ 1; peça estreita (c2 dos
    dois lados e h < 1,5·c1): c1 = max(c2,max/1,5; h/1,5; s/3) (7.2.2.5(9))."""
    it, ha = _it(ch), float(ch["ha"])
    c1, (c2a, c2b), ao = fila["ca1"], fila["c2"], fila["ao_longo"]
    u = np.unique(np.round(ao, 6))
    if max(c2a, c2b) < 1.5 * c1 and ha < 1.5 * c1:
        c1 = min(c1, max(max(c2a, c2b) / 1.5, ha / 1.5, float(np.diff(u).max()) / 3.0 if len(u) > 1 else 0.0))
    dnom = float(it["dnom"])
    lf = min(float(it["lf"]), float(ch["hef"]), 12.0 * dnom)
    k9 = 1.7 if ch["fissurado"] else 2.4
    a, b = 0.1 * (lf / c1) ** 0.5, 0.1 * (dnom / c1) ** 0.2
    V0 = k9 * dnom ** a * lf ** b * math.sqrt(_fck(ch)) * c1 ** 1.5
    larg = (float(np.minimum(np.diff(u), 3.0 * c1).sum()) + min(1.5 * c1, max(c2a, 0.0))
            + min(1.5 * c1, max(c2b, 0.0)))
    psi_s = min(1.0, 0.7 + 0.3 * max(min(c2a, c2b), 0.0) / (1.5 * c1))
    psi_h = max(1.0, math.sqrt(1.5 * c1 / ha))
    return larg * min(1.5 * c1, ha) / (4.5 * c1 * c1) * psi_s * psi_h * V0


def resistencias(ch: dict, f: dict) -> dict:
    """Resistência de cálculo (N) de cada verificação: {chave: NRd/VRd} — None = não se aplica."""
    it = _it(ch)
    g_c = it["g_mc"] * it["g_inst"]
    P, T = f["P"], f["T"]
    trac = T > 1e-9
    Pt, Tt = (P[trac], T[trac]) if trac.any() else (P, None)
    out = {"aco_tracao": it["nrks"] * 1e3 / it["g_msn"], "cone": n_cone(ch, Pt, Tt) / g_c,
           "pullout": n_aderencia(ch, Pt, Tt) / g_c, "aco_corte": it["k7"] * it["vrks"] * 1e3 / it["g_msv"]}
    sp = n_fendilhamento(ch, Pt, Tt)
    out["fendilhamento"] = None if sp is None else sp / g_c
    out["pryout"] = it["k8"] * min(n_cone(ch, P), n_aderencia(ch, P)) / it["g_mc"]
    borda = ch.get("borda")
    out["borda"] = None
    if G.ressalto(ch):
        filas = G.linhas_corte(ch, P)
        out["borda"] = min(_v_fila(ch, x) for x in filas) / it["g_mc"] if filas else None
    elif borda is not None:
        longe = float(borda) + (int(ch["colunas"]) - 1) * float(ch["sx"])
        out["borda"] = min(_v_borda(ch, float(borda)), _v_borda(ch, longe)) / it["g_mc"]
    return out


def razoes(ch: dict, f: dict) -> dict:
    """{chave: razão} (solicitação ÷ resistência de cálculo; None = não verificada), com a interação 7.2.3."""
    rd = resistencias(ch, f)
    T, V = f["T"], f["V"]
    sol = {"aco_tracao": T.max(), "cone": T.sum(), "pullout": T.sum(), "fendilhamento": T.sum(),
           "aco_corte": V.max(), "borda": V.sum(), "pryout": V.sum()}
    r = {k: (float(sol[k]) / rd[k] if rd.get(k) else None) for k in ROTULOS if k != "interacao"}
    rn = max([r[k] for k in TRACAO[1:] if r[k] is not None], default=0.0)
    rv = max([r[k] for k in CORTE[1:] if r[k] is not None], default=0.0)
    r["interacao"] = None
    if T.max() > 1e-9 and V.max() > 1e-9:
        r["interacao"] = max(r["aco_tracao"] ** 2 + r["aco_corte"] ** 2, rn ** 1.5 + rv ** 1.5)
    return r
