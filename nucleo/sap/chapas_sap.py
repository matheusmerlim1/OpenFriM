"""Malha das chapas (áreas de membrana/placa/casca) feita ANTES das barras, para a chapa ficar ligada às vigas.

Antes (até 15/dez) a malha da área era uma grade própria e só os nós que caíam por acaso nos cortes das barras
ficavam em comum: uma chapa de 8 mm sobre um quadro de vigas ficava presa só nos cantos (flecha 12 mm em vez de
0,01 mm). Agora:
- a malha de cada área já sai com nós nos pontos das barras que estão no plano dela (vigas da borda e vigas que
  passam por baixo/no meio da chapa viram linhas obrigatórias da malha) e nos nós do modelo que caem nela;
- cada barra é partida em todos os nós de malha que caem no eixo dela (``pontos_nas_barras``) — a barra e a chapa
  dividem os mesmos nós ao longo de toda a linha.
Quadrilátero simples (4 nós, sem furo, sem barra por dentro, sem nó na borda) continua com a grade de
``areas.malha`` (a de sempre, conferida com Navier/Timoshenko).
"""
from __future__ import annotations

import math

import numpy as np

from nucleo import areas as AR
from nucleo.malha_poligono import _dentro, _dist_segmentos, malha_3d

TOL = 1.0                    # mm: barra/nó a menos disto do plano (ou da linha) conta como "em cima"


def _no_plano(m, P, c, e3, furos):
    """Barras (segmentos) e nós do modelo no plano da área, dentro ou na borda do contorno."""
    B = np.array([AR.plano(P)[1], AR.plano(P)[2]]).T
    anel = (P - c) @ B
    bordas = np.array([[anel[k], anel[(k + 1) % len(anel)]] for k in range(len(anel))])
    linhas = []
    for b in m.barras.values():
        xi, xj = m.juntas[b["i"]], m.juntas[b["j"]]
        if abs((xi - c) @ e3) <= TOL and abs((xj - c) @ e3) <= TOL:
            linhas.append((xi, xj))
    pontos, juntas = [], []
    if m.juntas:
        ids = np.array(list(m.juntas))
        J = np.array([m.juntas[j] for j in ids], float)
        perto = np.abs((J - c) @ e3) <= TOL
        uv = (J[perto] - c) @ B
        dentro = _dentro(uv, anel) | (_dist_segmentos(uv, bordas) <= TOL)
        for j, q, d in zip(ids[perto], J[perto], dentro):
            if d and not any(np.linalg.norm(q - p) <= TOL for p in P):
                pontos.append(q)
                juntas.append(int(j))
    return linhas, pontos, juntas


def _barra_por_dentro(linhas, P, c, B, furos) -> bool:
    """Alguma barra passa pelo interior do quadrilátero (não só pela borda)?"""
    anel = (P - c) @ B
    bordas = np.array([[anel[k], anel[(k + 1) % len(anel)]] for k in range(len(anel))])
    for a, b in linhas:
        pa, pb = (a - c) @ B, (b - c) @ B
        amostra = pa + (pb - pa) * np.linspace(0.02, 0.98, 25)[:, None]
        if (_dentro(amostra, anel) & (_dist_segmentos(amostra, bordas) > TOL)).any():
            return True
    return False


def malhas_areas(m, tamanho: float, tipo_de) -> tuple[dict, set]:
    """Em CASCAS o tamanho da área pode vir do ajuste próprio (nucleo.casca_config.tamanho_area).
    {área: {"pts": (n, 3) coordenadas SAP, "elem": [(a, b, c, d)]}} das áreas com rigidez, e as juntas do modelo
    que viraram nó de alguma malha (entram na análise como ligadas)."""
    from nucleo.casca_config import tamanho_area
    from nucleo.casca_controle import Campo, listar
    from nucleo.casca_forma import dividir, forma_area
    from nucleo.casca_config import tolerancia
    out, usadas, com_ctrl, tol_uniao = {}, set(), bool(listar(m)), tolerancia(m)
    for k, a in sorted(m.areas.items()):
        if tipo_de(a) not in AR.COM_RIGIDEZ:
            continue
        P = AR.cantos(m, k)
        if a.get("perfil"):                    # casca de perfil (nucleo/casca_conversao): já é o elemento da malha
            out[k] = {"pts": P, "elem": [(0, 1, 2, 3) if len(P) == 4 else (0, 1, 2, 2)]}   # casca-6: triângulo
            continue
        c, e1, e2, e3 = AR.plano(P)
        B = np.array([e1, e2]).T
        furos = [np.asarray(f, float) for f in a.get("furos", []) or []]
        linhas, pontos, juntas = _no_plano(m, P, c, e3, furos)
        linhas += [(np.asarray(p0, float), np.asarray(p1, float)) for p0, p1 in a.get("linhas_casca") or ()]  # casca-5
        usadas |= set(juntas)
        tam = tamanho_area(m, k, a, tamanho)               # tamanho próprio da chapa (controle de malha)
        forma = forma_area(m, k)                           # casca-4: quadriláteros / triângulos / misto
        campo = Campo(m, tam) if com_ctrl else None          # casca-4: controle de malha (nucleo.casca_controle)
        campo = campo if campo and campo.alcanca(P) else None
        simples = not furos and not pontos and not _barra_por_dentro(linhas, P, c, B, furos) and campo is None
        if simples and (len(P) == 4 or _triangulo_cabe(P, tam)):
            pts, elem = AR.malha(P, tam)        # casca-4: triângulo que cabe no tamanho = 1 elemento, como o SAP2000
            if forma == "tri":
                elem = dividir(pts, elem)
        else:
            pts, elem, _ = malha_3d(P, furos, linhas, pontos, tam, tol=min(0.5, tol_uniao), forma=forma, campo=campo)
        out[k] = {"pts": np.asarray(pts, float), "elem": [tuple(int(i) for i in e) for e in elem]}
    return out, usadas


def _triangulo_cabe(P, tam: float) -> bool:
    """Área de 3 nós com os 3 lados ≤ tamanho do elemento: o SAP2000 26 não a divide (Maximum Size) — fica UM
    elemento triangular (a placa DKT do Shell-Thin, casca_dkq). Antes virava 3 quadriláteros (malha_3d) e a placa
    apoiada em triângulos saía 0,9 % mais flexível que no SAP2000 (bateria_sap_casca4 "tri_s")."""
    return len(P) == 3 and all(np.linalg.norm(P[(i + 1) % 3] - P[i]) <= tam * (1 + 1e-9) for i in range(3))


def pontos_nas_barras(m, malhas: dict, tol: float = TOL) -> dict:
    """{barra: [(distância ao nó I, ponto SAP)]} — nós de malha que caem no eixo da barra (sem as pontas)."""
    if not malhas:
        return {}
    Q = np.unique(np.round(np.vstack([d["pts"] for d in malhas.values()]), 6), axis=0)
    lo, hi = Q.min(axis=0) - tol, Q.max(axis=0) + tol
    out = {}
    for f, b in m.barras.items():
        xi, xj = np.asarray(m.juntas[b["i"]], float), np.asarray(m.juntas[b["j"]], float)
        if (np.maximum(xi, xj) < lo).any() or (np.minimum(xi, xj) > hi).any():
            continue
        L = float(np.linalg.norm(xj - xi))
        if L <= 2 * tol:
            continue
        u = (xj - xi) / L
        s = (Q - xi) @ u
        d = np.linalg.norm((Q - xi) - np.outer(s, u), axis=1)
        sel = (d <= tol) & (s > tol) & (s < L - tol)
        if sel.any():
            out[f] = sorted(((float(x), Q[i]) for x, i in zip(s[sel], np.flatnonzero(sel))), key=lambda t: t[0])
    return out


class Localizador:
    """Nó já criado a menos de tol de um ponto (grade de células de lado tol) — junta chapa, barras e cantos."""

    def __init__(self, tol: float = TOL):
        self.tol, self.cel = tol, {}

    def _k(self, p):
        t = self.tol                                   # math.floor = int(np.floor(·)) (sem o custo do numpy)
        return (math.floor(p[0] / t), math.floor(p[1] / t), math.floor(p[2] / t))

    def por(self, p, no: int):
        self.cel.setdefault(self._k(p), []).append((np.asarray(p, float), no))

    def achar(self, p):
        k = self._k(p)
        melhor, dm = None, self.tol
        cel = self.cel
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q, no in cel.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        d = float(np.linalg.norm(q - p))
                        if d <= dm:
                            melhor, dm = no, d
        return melhor


def ligacao_rotulada(m, a: dict) -> bool:
    """A área é de uma chapa rotulada nas vigas (nucleo.chapas, "ligacao")."""
    if not a.get("chapa"):
        return False
    ch = (getattr(m, "esboco", None) or {}).get("chapas", [])
    return any(c["nome"] == a["chapa"] and c.get("ligacao") == "rotulada" for c in ch)
