"""Forma do elemento da malha das áreas de casca (casca-4, pedido de 29/dez) — como o "Tipo de malha" do SOLIDWORKS
Simulation e o "Mesh Areas" do SAP2000:

- "quad": quadriláteros (o de sempre). Área de 4 nós = grade estruturada; contorno qualquer = Delaunay com cada
  triângulo partido em 3 quadriláteros (nucleo.malha_poligono);
- "tri": triângulos (o triângulo é um elemento de 4 nós com o último repetido: placa DKT no Fino, casca_dkq). Grade
  estruturada → cada quadrilátero vira 2 triângulos pela diagonal mais curta; contorno qualquer → os triângulos do
  Delaunay direto (lado ≈ tamanho do elemento);
- "misto": quadriláteros com triângulos na transição (como o SOLIDWORKS): no contorno qualquer, pares de triângulos
  vizinhos que formam um quadrilátero bom (convexo, ângulos 45°–135°) viram quadriláteros (o melhor primeiro) e
  sobram triângulos onde não fecha; grade estruturada = só quadriláteros (não há transição).

Não existe elemento de casca "hexagonal" (nem no SAP2000 nem no SOLIDWORKS): as cascas são de 3 ou 4 nós.
As paredes das barras convertidas (nucleo.casca_conversao) ficam sempre em quadriláteros (faixas ao longo do eixo).
Em BARRAS a forma não muda nada (a malha é a de sempre)."""
from __future__ import annotations

import numpy as np

FORMAS = {"quad": "Quadriláteros", "tri": "Triângulos", "misto": "Misto (quadriláteros + triângulos)"}
K_FORMA = "CascaFormaElem"
COS_LIM = np.cos(np.radians(45.0))     # misto: ângulo interno do quadrilátero entre 45° e 135°


def forma_geral(m) -> str:
    from .casca_config import _v
    f = str(_v(m).get(K_FORMA) or "quad")
    return f if f in FORMAS else "quad"


def definir_geral(m, forma: str) -> None:
    from .casca_config import _v
    if forma not in FORMAS:
        raise ValueError(f"forma do elemento {forma!r}: use {', '.join(FORMAS)}")
    if forma == "quad":
        _v(m).pop(K_FORMA, None)
    else:
        _v(m)[K_FORMA] = forma


def forma_area(m, k: int) -> str:
    """Forma da área k: a própria (Configurar cascas) ou a geral; em BARRAS sempre "quad"."""
    from .casca_config import da_area, em_cascas
    if not em_cascas(m):
        return "quad"
    f = da_area(m, k).get("forma") or forma_geral(m)
    return f if f in FORMAS else "quad"


def e_triangulo(e) -> bool:
    return len(set(int(i) for i in e)) == 3


def contagem(elem) -> tuple[int, int]:
    """(quadriláteros, triângulos)."""
    nt = sum(1 for e in elem if e_triangulo(e))
    return len(elem) - nt, nt


def dividir(pts, elem) -> list:
    """Cada quadrilátero → 2 triângulos (a, b, c, c) pela diagonal mais curta; triângulos ficam."""
    P = np.asarray(pts, float)
    out = []
    for e in elem:
        a, b, c, d = (int(i) for i in e)
        if e_triangulo(e):
            out.append((a, b, c, d))
        elif np.linalg.norm(P[c] - P[a]) <= np.linalg.norm(P[d] - P[b]) * (1 + 1e-9):
            out += [(a, b, c, c), (a, c, d, d)]
        else:
            out += [(a, b, d, d), (b, c, d, d)]
    return out


def _quad_bom(XY, q) -> float:
    """Qualidade do quadrilátero (a, b, c, d) anti-horário: −1 = inválido; senão 1 − pior |cos| dos 4 ângulos."""
    P = XY[list(q)]
    pior = 0.0
    for k in range(4):
        u, w = P[k - 1] - P[k], P[(k + 1) % 4] - P[k]
        cr = (P[(k + 1) % 4] - P[k])[0] * (P[k - 1] - P[k])[1] - (P[(k + 1) % 4] - P[k])[1] * (P[k - 1] - P[k])[0]
        if cr <= 0:                                       # não convexo (ou degenerado)
            return -1.0
        c = abs(float(u @ w)) / max(np.linalg.norm(u) * np.linalg.norm(w), 1e-12)
        if c > COS_LIM:
            return -1.0
        pior = max(pior, c)
    return 1.0 - pior


def juntar(XY, tri, travadas=frozenset()) -> list:
    """Misto: triângulos anti-horários (n, 3) → quadriláteros onde dois vizinhos formam um bom (aresta comum fora de
    `travadas` — bordas e linhas internas); os que sobram ficam triângulos (a, b, c, c)."""
    XY = np.asarray(XY, float)
    tri = [tuple(int(i) for i in t) for t in tri]
    dono: dict = {}
    for n, t in enumerate(tri):
        for k in range(3):
            dono.setdefault((min(t[k], t[(k + 1) % 3]), max(t[k], t[(k + 1) % 3])), []).append(n)
    cand = []
    for ar, ts in dono.items():
        if len(ts) != 2 or ar in travadas:
            continue
        n1, n2 = ts
        t1, t2 = tri[n1], tri[n2]
        k = next(i for i in range(3) if t1[i] not in ar)          # vértice de t1 fora da aresta comum
        op = next(v for v in t2 if v not in ar)
        q = (t1[k], t1[(k + 1) % 3], op, t1[(k + 2) % 3])          # mantém o sentido anti-horário de t1
        qual = _quad_bom(XY, q)
        if qual > 0:
            cand.append((-qual, n1, n2, q))
    usado = [False] * len(tri)
    out = []
    for _, n1, n2, q in sorted(cand):
        if not usado[n1] and not usado[n2]:
            usado[n1] = usado[n2] = True
            out.append(q)
    out += [(t[0], t[1], t[2], t[2]) for n, t in enumerate(tri) if not usado[n]]
    return out
