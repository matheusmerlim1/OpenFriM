"""Momento DISTRIBUÍDO em barra do SAP2000 (FRAME LOADS - DISTRIBUTED com Type=Moment), erros-37.

O programa não tem carga de momento distribuído no elemento; antes a carga era ignorada (com aviso). Agora a parte
de flexão (componentes do momento nos eixos 2 e 3 da barra) vira o sistema de forças de MESMO TRABALHO virtual
(integração por partes de ∫ m·θ dx, θ = derivada do deslocamento transversal): com M(x) = vetor do momento por
comprimento, linear de M_a (em a) a M_b (em c), e1 = eixo da barra,
    força concentrada  M_b × e1 em c  e  −M_a × e1 em a;  distribuída  −(M_b − M_a) × e1 / (c − a) em [a, c].
O diagrama de momento fletor e os deslocamentos dos nós saem os mesmos (viga de Euler-Bernoulli; com a deformação
por cortante a diferença é pequena), as reações também; o CORTANTE dentro de [a, c] difere do SAP2000 pelo próprio
m(x) (o SAP2000 mostra V = dM/dx − m). A parte de TORÇÃO (componente no eixo 1) vira momentos concentrados
(Padrao.momentos) em N_TOR+ pedaços de até PASSO_TOR mm: cada um com a resultante exata do pedaço, no centroide dele
— reações, giros e o diagrama de torção nas pontas dos pedaços certos; entre elas, degraus de t·Δ."""
from __future__ import annotations

import numpy as np

from nucleo.sap.modelo_sap import CargaBarra, CargaPonto

N_TOR, PASSO_TOR = 8, 250.0


def equivalentes(f: int, e1, d, a: float, c: float, ma: float, mb: float):
    """(cargas distribuídas, forças concentradas, momentos concentrados de torção) do momento distribuído d·m(x), m
    de ma (em a) a mb (em c), N·mm/mm, na barra f de eixo e1 (vetores globais)."""
    e1, d = np.asarray(e1, float), np.asarray(d, float)
    t1 = float(e1 @ d)
    momentos = _torcao(f, e1, a, c, ma * t1, mb * t1) if abs(t1) > 1e-12 else []
    d = d - t1 * e1                                          # só a flexão (a torção já saiu)
    Ma, Mb = ma * d, mb * d
    barras, pontos = [], []
    for x, F in ((c, np.cross(Mb, e1)), (a, -np.cross(Ma, e1))):
        n = float(np.linalg.norm(F))
        if n > 1e-12:
            pontos.append(CargaPonto(f, F / n, float(x), n))
    if c - a > 1e-9:
        w = -np.cross(Mb - Ma, e1) / (c - a)
        n = float(np.linalg.norm(w))
        if n > 1e-15:
            barras.append(CargaBarra(f, w / n, [(float(a), float(c), n, n)]))
    return barras, pontos, momentos


def _torcao(f: int, e1, a: float, c: float, ta: float, tb: float) -> list:
    """Torção distribuída t(x) linear de ta a tb em [a, c] → momentos concentrados (resultante e centroide de cada
    pedaço)."""
    n = max(N_TOR, int(np.ceil((c - a) / PASSO_TOR - 1e-9)))
    xs = np.linspace(a, c, n + 1)
    t = lambda x: ta + (tb - ta) * (x - a) / (c - a)  # noqa: E731
    out = []
    for x0, x1 in zip(xs[:-1], xs[1:]):
        t0, t1 = t(x0), t(x1)
        R = 0.5 * (t0 + t1) * (x1 - x0)
        if abs(R) < 1e-12:
            continue
        xc = x0 + (x1 - x0) * (t0 + 2 * t1) / (3 * (t0 + t1)) if abs(t0 + t1) > 1e-12 else 0.5 * (x0 + x1)
        xc = min(max(xc, x0), x1)
        out.append(CargaPonto(f, e1 * np.sign(R), float(xc), abs(R)))
    return out


def ler(m, f: int, r: dict, L: float, fF: float, fL: float, aviso, sis: dict | None) -> None:
    """Linha da FRAME LOADS - DISTRIBUTED com Type=Moment → cargas equivalentes no padrão (MOverLA/MOverLB em
    força·comprimento/comprimento = força: × fF)."""
    from nucleo.sap.conferencia import _direcao, _distancias
    d = _direcao(m, f, dict(r, Type="Force"), aviso, sis)
    if d is None:
        return
    a, c = _distancias(r, L, fL, "AbsDistA", "RelDistA"), _distancias(r, L, fL, "AbsDistB", "RelDistB")
    e1 = m.eixos_sap(f)[0]
    ma, mb = (float(r.get(k, 0.0) or 0.0) * fF * d[1] for k in ("MOverLA", "MOverLB"))
    barras, pontos, momentos = equivalentes(f, e1, d[0], a, c, ma, mb)
    p = m.padroes[r["LoadPat"]]
    p.barras += barras
    p.pontos += pontos
    p.momentos += momentos
    if barras or pontos:
        aviso(f"momento distribuído na barra {m.nome_barra(f)} lido como forças de mesmo trabalho: momentos, reações e "
              "deslocamentos como no SAP2000; o cortante dentro do trecho carregado difere pelo momento por "
              "comprimento")
