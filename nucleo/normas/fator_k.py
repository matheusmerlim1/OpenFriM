"""Fator de comprimento efetivo K dos pilares em pórtico deslocável, como o Steel Frame Design do SAP2000 26 calcula
para as normas de tensões admissíveis (AISC-ASD89 e API RP2A-WSD2014; "Moment Frame", o padrão dele) — erros-11.

Antes o programa usava K = 1 em todas as barras na AISC ASD 1989 e na API RP 2A-WSD; o SAP2000 calcula K pelo ábaco
de alinhamento com o pórtico livre para deslocar, e as razões dos pilares saíam até 24 % abaixo das do SAP2000
(contra a segurança). Algoritmo (manual de projeto de aço do SAP2000, "Effective Length Factor (K)", conferido com o
SAP2000 26 nas baterias erros-11):

- classificação: barra paralela ao eixo Z global = pilar; no plano XY = viga; as demais = contraventamento. Vigas e
  contraventamentos ficam com K = 1;
- em cada nó, somas de E·I/L dos pilares e das vigas (I da análise: × I3Mod/I2Mod): o E·I33/L e o E·I22/L de cada
  barra decompostos pelos eixos locais 3 e 2 — o SAP2000 guarda o tensor 2 × 2 inteiro no plano XY (com o termo XY):
  o pilar girado 30° (bateria portico_upe) só bate assim; só com os termos X e Y, K 6 % a 21 % fora. Barra rotulada
  (M3/M2 liberado) no nó não entra; rotulada na outra ponta entra com 50 %; viga sem pilar na outra ponta (balanço)
  não entra;
- G de cada ponta do pilar, em torno dos eixos 3 e 2 dele: soma dos pilares ÷ soma das vigas, as somas do nó levadas
  ao eixo do pilar. Sem viga = infinito; pilar rotulado nessa ponta = 10; rotação do nó impedida pelo apoio nesse eixo
  = engaste. O "infinito" e o engaste do SAP2000 não são exatos: G_INF e G_ENGASTE abaixo, medidos (K = 1,999726 do
  balanço, 1,279498 e 1,000313 dos pilares do pórtico plano);
- K: raiz de (α²·GA·GB − 36) / (6·(GA + GB)) = α / tan α, K = π / α. Infinito nas duas pontas ou rótula nas duas
  pontas → K = 1."""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

G_INF = 8404.0              # "infinito" do SAP2000 26 (nó sem viga na direção)
G_ENGASTE = 0.000914        # rotação impedida pelo apoio
G_ROTULA = 10.0             # pilar com M3/M2 liberado nessa ponta
TOL = 1e-6                  # |cos| do eixo da barra com Z: pilar ≥ 1 − TOL, viga ≤ TOL
NORMAS_K = ("AISC ASD 1989", "API RP 2A-WSD")


def k_desloc(ga: float, gb: float) -> float:
    """K do ábaco do pórtico deslocável: raiz α ∈ (0, π) de (α²·GA·GB − 36)/(6(GA + GB)) = α/tan α, K = π/α."""
    def f(a):
        return (a * a * ga * gb - 36.0) / (6.0 * (ga + gb)) - a / math.tan(a)
    lo, hi = 1e-9, math.pi - 1e-12                  # f(lo) < 0 < f(hi), f crescente em (0, π): bisseção
    while hi - lo > 1e-15:
        m = 0.5 * (lo + hi)
        if m in (lo, hi):
            break
        if f(m) < 0:
            lo = m
        else:
            hi = m
    return math.pi / (0.5 * (lo + hi))


def _tipo(d: np.ndarray) -> str:
    z = abs(float(d[2]))
    return "pilar" if z >= 1 - TOL else ("viga" if z <= TOL else "contraventamento")


def _liberado(b: dict, ponta: str, m: str) -> bool:
    return m + ponta.upper() in set(b.get(f"rel_{ponta}") or ())


def _inercias(s: dict) -> tuple[float, float]:
    """(I33, I22) da análise: as da seção × os modificadores (o SAP2000 usa essas nas somas de E·I/L)."""
    def v(k, m):
        return float(s.get(k, 0.0) or 0.0) * float(s.get(m, 1.0) if s.get(m) not in (None, "") else 1.0)
    return v("I33", "I3Mod"), v("I22", "I2Mod")


def fatores_k(sap) -> dict:
    """{barra: (K33, K22)} dos pilares (as demais barras ficam de fora = 1,0)."""
    if not hasattr(sap, "eixos"):
        return {}
    J = sap.juntas
    tipo, rig, eixos = {}, {}, {}
    nos = defaultdict(list)
    for f, b in sap.barras.items():
        xi, xj = np.asarray(J[b["i"]], float), np.asarray(J[b["j"]], float)
        L = float(np.linalg.norm(xj - xi))
        if L <= 0:
            continue
        s = sap.secoes.get(b["secao"], {})
        E = float(sap.materiais.get(s.get("Material"), {}).get("E", 0.0) or 0.0)
        tipo[f] = _tipo((xj - xi) / L)
        i33, i22 = _inercias(s)
        rig[f] = (E * i33 / L, E * i22 / L)
        eixos[f] = sap.eixos(f)
        nos[b["i"]].append(f)
        nos[b["j"]].append(f)
    tem_pilar = {n for n, fs in nos.items() if any(tipo[f] == "pilar" for f in fs)}
    restr = getattr(sap, "restricoes", {})

    def soma(no, classe) -> np.ndarray:
        """ΣEI/L das barras da classe no nó como tensor 2 × 2 no plano XY (eixo de flexão e·eᵀ de cada barra)."""
        out = np.zeros((2, 2))
        for f in nos[no]:
            if tipo[f] != classe:
                continue
            b = sap.barras[f]
            ponta, outra = ("i", "j") if b["i"] == no else ("j", "i")
            if classe == "viga" and b[outra] not in tem_pilar:
                continue                             # balanço: sem pilar na outra ponta
            _, e2, e3 = eixos[f]
            for r, e, m in ((rig[f][0], e3, "M3"), (rig[f][1], e2, "M2")):
                if _liberado(b, ponta, m):
                    continue                         # rotulada neste nó: não entra
                fator = 0.5 if _liberado(b, outra, m) else 1.0
                out += fator * r * np.outer(e[:2], e[:2])
        return out

    def g(no, f, ponta, e, m) -> float:
        if _liberado(sap.barras[f], ponta, m):
            return G_ROTULA
        r = restr.get(no)
        if r is not None and any(r[3 + k] and abs(e[k]) > TOL for k in range(3)):
            return G_ENGASTE
        p = e[:2]
        sc, sb = float(p @ soma(no, "pilar") @ p), float(p @ soma(no, "viga") @ p)
        return G_INF if sb <= 0 else min(sc / sb, G_INF)

    out = {}
    for f, t in tipo.items():
        if t != "pilar":
            continue
        b = sap.barras[f]
        _, e2, e3 = eixos[f]
        ks = []
        for e, m in ((e3, "M3"), (e2, "M2")):
            gi, gj = g(b["i"], f, "i", e, m), g(b["j"], f, "j", e, m)
            rot = _liberado(b, "i", m) and _liberado(b, "j", m)
            ks.append(1.0 if rot or (gi >= G_INF and gj >= G_INF) else k_desloc(gi, gj))
        out[f] = tuple(ks)
    return out
