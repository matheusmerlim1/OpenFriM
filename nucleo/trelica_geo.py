"""Geometria das treliças espaciais do pau de carga (sem modelo): uma linha com N tubos vira banzos paralelos à linha
(1 = tubo simples, 2 = treliça plana, 3 = seção triangular, 4 = seção retangular) com montantes e diagonais entre
eles; um polígono em planta (o quadrado) sobe como torre com um pilar em cada canto, horizontais em cada nível,
contraventamento nas faces e, se pedido, na planta.

Tudo devolve segmentos (a, b, papel) com papel em "banzo", "montante", "diagonal" ou "planta" (mm, coordenadas
globais)."""
from __future__ import annotations

import math

import numpy as np

PADROES = {"x": "X (duas diagonais por painel)", "warren": "Warren (diagonais alternadas, sem montantes)",
           "simples": "Diagonal simples (todas no mesmo sentido, com montantes)"}
PLANTA = {"nenhum": "Sem contraventamento em planta", "extremos": "X em planta na base e no topo",
          "todos": "X em planta em todos os níveis"}
PAPEIS = ("banzo", "montante", "diagonal", "planta")
PONTAS = {"ambas": "Fechadas no eixo nas duas pontas (pino no pé e na cabeça)", "inicio": "Fechada só no início",
          "fim": "Fechada só no fim", "nenhuma": "Abertas (banzos param na seção)"}


def base_local(d) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Eixos da seção da treliça: e1 ao longo da linha; e3 = "para cima" (projeção de +Z; linha vertical: +X);
    e2 = e3 × e1 (destro)."""
    e1 = np.asarray(d, float) / np.linalg.norm(d)
    cima = np.array([0.0, 0, 1]) if abs(e1[2]) < 0.99 else np.array([1.0, 0, 0])
    e3 = cima - float(cima @ e1) * e1
    e3 /= np.linalg.norm(e3)
    return e1, np.cross(e3, e1), e3


def secao(n: int, b: float, h: float) -> list[tuple[float, float]]:
    """Posição (y, z) de cada banzo na seção, em relação ao eixo da linha (centroide dos banzos)."""
    if n == 1:
        return [(0.0, 0.0)]
    if n == 2:                                               # treliça plana em pé (vertical), boa para o peso próprio
        return [(0.0, -h / 2), (0.0, h / 2)]
    if n == 3:                                               # triângulo: dois banzos embaixo, um em cima
        return [(-b / 2, -h / 3), (b / 2, -h / 3), (0.0, 2 * h / 3)]
    if n == 4:
        return [(-b / 2, -h / 2), (b / 2, -h / 2), (b / 2, h / 2), (-b / 2, h / 2)]
    if n >= 5:                                               # polígono: cantos numa elipse b × h, um embaixo
        return [(b / 2 * math.cos(-math.pi / 2 + 2 * math.pi * k / n), h / 2 * math.sin(-math.pi / 2 + 2 * math.pi * k / n))
                for k in range(n)]
    raise ValueError("número de tubos: 1 ou mais")


def estrutura(c0, c1, paineis: int, padrao: str = "x", fechado: bool = True, planta: str = "nenhum") -> list:
    """Banzos de cada canto de c0 até o canto correspondente de c1, divididos em `paineis` estações; montantes e
    diagonais em cada face (par de cantos vizinhos); contraventamento em planta nas estações pedidas."""
    if padrao not in PADROES:
        raise ValueError(f"padrão de diagonais desconhecido: {padrao}")
    c0, c1 = np.asarray(c0, float), np.asarray(c1, float)
    n, m = len(c0), max(1, int(paineis))
    P = [c0 + (c1 - c0) * k / m for k in range(m + 1)]
    segs = [(P[k][i], P[k + 1][i], "banzo") for i in range(n) for k in range(m)]
    if n == 1:
        return segs
    faces = [(i, i + 1) for i in range(n - 1)] + ([(n - 1, 0)] if fechado and n > 2 else [])
    for fi, (i, j) in enumerate(faces):
        for k in range(m + 1):
            if padrao != "warren" or k in (0, m):
                segs.append((P[k][i], P[k][j], "montante"))
        for k in range(m):
            if padrao == "x":
                segs += [(P[k][i], P[k + 1][j], "diagonal"), (P[k][j], P[k + 1][i], "diagonal")]
            elif padrao == "simples" or (k + fi) % 2 == 0:
                segs.append((P[k][i], P[k + 1][j], "diagonal"))
            else:
                segs.append((P[k][j], P[k + 1][i], "diagonal"))
    if n >= 4 and fechado and planta != "nenhum":
        niveis = range(m + 1) if planta == "todos" else (0, m)
        for k in niveis:
            segs += [(P[k][0], P[k][n // 2], "planta"), (P[k][1], P[k][(1 + n // 2) % n], "planta")]
    return segs


def trelica_linha(a, b, n: int, b0: float, h0: float, b1: float | None = None, h1: float | None = None,
                  painel: float = 1000.0, padrao: str = "x", rot: float = 0.0, pontas: str = "nenhuma") -> list:
    """Treliça ao longo da linha a→b com n tubos; seção b0×h0 no início e b1×h1 no fim (afunilada se diferentes);
    rot gira a seção em torno da linha (graus). pontas fechadas: os banzos convergem para o ponto da linha (pino do
    pé/cabeça da lança) — é por ele que a treliça se liga ao resto do modelo."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    if L < 1e-6:
        raise ValueError("linha sem comprimento")
    _, e2, e3 = base_local(b - a)
    t = math.radians(rot)
    e2, e3 = math.cos(t) * e2 + math.sin(t) * e3, -math.sin(t) * e2 + math.cos(t) * e3
    b1 = b0 if not b1 else b1
    h1 = h0 if not h1 else h1
    c0 = [a + y * e2 + z * e3 for y, z in secao(n, b0, h0)]
    c1 = [b + y * e2 + z * e3 for y, z in secao(n, b1, h1)]
    segs = estrutura(c0, c1, max(1, round(L / painel)), padrao, fechado=n >= 3)
    if n > 1:
        if pontas in ("ambas", "inicio"):
            segs += [(a, c, "banzo") for c in c0]
        if pontas in ("ambas", "fim"):
            segs += [(c, b, "banzo") for c in c1]
    return segs


def torre(cantos, altura: float, painel: float = 1000.0, padrao: str = "x", planta: str = "nenhum",
          inverter: bool = False) -> list:
    """Torre que sobe do polígono `cantos` (em planta, na ordem do contorno): um pilar em cada canto, na normal do
    plano do polígono (para +Z se possível; `inverter` desce)."""
    c0 = np.asarray(cantos, float)
    if len(c0) < 3:
        raise ValueError("a torre precisa de um contorno fechado com 3 ou mais cantos")
    ctr = c0.mean(axis=0)
    nrm = np.zeros(3)
    for i in range(len(c0)):                                 # normal de Newell (polígono qualquer)
        nrm += np.cross(c0[i] - ctr, c0[(i + 1) % len(c0)] - ctr)
    if np.linalg.norm(nrm) < 1e-9:
        raise ValueError("os cantos da torre estão alinhados")
    nrm /= np.linalg.norm(nrm)
    if nrm[2] < -1e-9 or (abs(nrm[2]) <= 1e-9 and nrm[0] + nrm[1] < 0):
        nrm = -nrm
    if inverter:
        nrm = -nrm
    return estrutura(c0, c0 + nrm * altura, max(1, round(altura / painel)), padrao, fechado=True, planta=planta)


def contorno_fechado(linhas: list[dict], k0: int, tol: float = 1.0) -> list[np.ndarray] | None:
    """Cantos do contorno fechado (laço de linhas do esboço) que contém a linha k0, na ordem; None se não fecha."""
    def igual(p, q):
        return float(np.linalg.norm(np.asarray(p) - np.asarray(q))) <= tol
    ln0 = linhas[k0]
    cantos, usadas = [np.asarray(ln0["a"], float)], {k0}
    atual = np.asarray(ln0["b"], float)
    while not igual(atual, cantos[0]):
        prox = next(((k, ln) for k, ln in enumerate(linhas) if k not in usadas and not ln.get("construcao")
                     and (igual(ln["a"], atual) or igual(ln["b"], atual))), None)
        if prox is None:
            return None
        k, ln = prox
        usadas.add(k)
        cantos.append(atual)
        atual = np.asarray(ln["b"] if igual(ln["a"], atual) else ln["a"], float)
    return cantos if len(cantos) >= 3 else None
