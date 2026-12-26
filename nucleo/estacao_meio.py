"""Estação no meio da barra (L/2) entre dois nós da malha, como o SAP2000 (erros-14).

O SAP2000 26 dá os esforços (e dimensiona) nas pontas dos elementos da malha E nas estações de saída da barra:
pilares e diagonais com no mínimo 3 estações (0, L/2, L), vigas com espaçamento máximo de 500 mm (padrões ao
importar o .$2k): numa diagonal de 1 204 mm com malha de 500 mm as estações são 0, 401, 602, 803 e 1 204 mm. Com
carga distribuída o momento máximo do vão pode estar em L/2, fora dos nós da malha.

Os esforços no ponto a do elemento saem do equilíbrio do trecho [0, a] com as forças da ponta i e a carga do
elemento. A carga não precisa ser conhecida: para carga linear por elemento (a do programa: uniforme + variação,
nucleo.carga_linear) as duas equações de equilíbrio (força e momento) de cada direção transversal dão w(0) e w(l)
pelas forças das duas pontas, como em nucleo.sap_api.cargas_aplicadas. Axial e torção: carga uniforme (P e T
lineares entre as pontas). Convenção do MASTAN2 (forças nas pontas do elemento, eixos locais).
"""
from __future__ import annotations

import math

import numpy as np


def forcas_no_ponto(F: np.ndarray, a: np.ndarray, L: np.ndarray) -> np.ndarray:
    """F (n, 12) = forças nas pontas i e j dos elementos; a = distância do ponto à ponta i; L = comprimento do
    elemento. Devolve (n, 12) com as forças da ponta i e, no lugar da ponta j, as da ponta j do trecho [0, a]
    (a = L devolve a ponta j de F)."""
    F = np.array(F, float)
    a = np.asarray(a, float)
    L = np.asarray(L, float)
    xi = a / L
    Fi, Fj = F[:, :6], F[:, 6:]
    out = F.copy()
    s = out[:, 6:]
    # axial e torção: lineares entre as pontas (carga distribuída uniforme)
    s[:, 0] = -Fi[:, 0] + xi * (Fi[:, 0] + Fj[:, 0])
    s[:, 3] = -Fi[:, 3] + xi * (Fi[:, 3] + Fj[:, 3])
    # transversais: w(s) = w0 + w1·s/L; força: w0·L + w1·L/2 = −(Fi + Fj);
    # momento (y: Mz; z: My): Q = ∫₀ᴸ (s − L)·w ds = −w0·L²/2 − w1·L²/6
    Qy = L * Fi[:, 1] - Fi[:, 5] - Fj[:, 5]
    Qz = Fi[:, 4] + Fj[:, 4] + L * Fi[:, 2]
    for c, Q in ((1, Qy), (2, Qz)):
        A = -(Fi[:, c] + Fj[:, c])                      # w0·L + w1·L/2
        B = -Q                                          # w0·L²/2 + w1·L²/6
        w1 = (A * L / 2 - B) * 12 / L ** 2              # (L/2·A − B) = w1·L²/12
        w0 = (A - w1 * L / 2) / L
        W = w0 * a + w1 * a ** 2 / (2 * L)              # resultante do trecho [0, a]
        Qa = -w0 * a ** 2 / 2 - w1 * a ** 3 / (6 * L)   # ∫₀ᵃ (s − a)·w ds
        s[:, c] = -Fi[:, c] - W
        if c == 1:
            s[:, 5] = -Fi[:, 5] + a * Fi[:, 1] - Qa     # Mz(j) = −Mz(i) + a·Fy(i) − Q
        else:
            s[:, 4] = -Fi[:, 4] - a * Fi[:, 2] + Qa     # My(j) = −My(i) − a·Fz(i) + Q
    return out


ESPACAMENTO = 500.0           # mm: espaçamento máximo das estações de saída das vigas (padrão do SAP2000)


def estacoes_saida(est: list, horizontal: bool) -> list[tuple[int, float]]:
    """Estações de saída do SAP2000 que não são cortes da barra (est = cortes, 0…L): [(elemento k, distância à ponta i
    do elemento)]. Padrão do SAP2000 26 ao importar o .$2k (FrameObj.GetOutputStations): viga (barra horizontal) =
    espaçamento máximo de 500 mm (estações em k·L/n, n = ⌈L/500⌉); pilar e diagonal = no mínimo 3 estações (0, L/2,
    L). As pontas dos elementos da malha são sempre estações."""
    if len(est) < 2:
        return []
    x0, L = est[0], est[-1] - est[0]
    if horizontal:
        n = max(1, math.ceil(L / ESPACAMENTO - 1e-9))
        alvo = [x0 + L * k / n for k in range(1, n)]
    else:
        alvo = [x0 + L / 2]
    out = []
    for xm in alvo:
        if any(abs(x - xm) < 1e-6 for x in est):
            continue
        for k in range(len(est) - 1):
            if est[k] < xm < est[k + 1]:
                out.append((k, xm - est[k]))
                break
    return out


def horizontal(xi, xj) -> bool:
    """Barra no plano XY do SAP2000 (Z para cima): viga, para as estações de saída padrão."""
    d = [b - a for a, b in zip(xi, xj)]
    L = math.sqrt(sum(c * c for c in d))
    return L > 0 and abs(d[2]) <= 1e-6 * L
