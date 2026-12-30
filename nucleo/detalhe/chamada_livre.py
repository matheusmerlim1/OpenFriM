"""Geometria das chamadas livres (rodada 8b, 29/dez — coordenador: "a chamada chega na peça pelo lado livre, sem
cruzar outra peça; a seta fica a pelo menos 3 mm de nó, cruzamento de arestas, arco de ângulo e outra seta").

No papel, relativo ao centro da vista de detalhe:
- nos(v): pontos onde 2 ou mais eixos se encontram;
- cantos(v): onde a aresta de uma peça encontra a de outra (cruza ou termina nela);
- perigos(v, c): o que a seta do rótulo c não pode ter a menos de PERTO mm (nós — menos os de dentro da própria
  peça —, cantos, arco/setas/texto do ângulo, as outras setas);
- cruza_pecas(v, c, p, q): quantas arestas de OUTRAS peças a chamada p→q cruza + nós por onde ela passa;
- encerrada(v, f): a peça f está toda dentro de outra (tubo de topo dentro do montante) — não há lado livre."""
from __future__ import annotations

import numpy as np

PERTO = 3.0                 # mm do papel: seta longe de nó, canto, arco e outra seta
PASSA_NO = 1.5              # mm: chamada passando a menos disto de um nó = atravessa o nó


def _rel(v, S) -> np.ndarray:
    S = np.asarray(S, float).reshape(-1, 2, 2)
    return (S - [v.cx, v.cy]) / v.escala if len(S) else np.zeros((0, 2, 2))


def _dono(v) -> np.ndarray:
    d = np.asarray(getattr(v.geo, "dono", ()), int)
    return d if len(d) == len(np.asarray(v.geo.contorno, float).reshape(-1, 2, 2)) else np.full(0, -1)


def dist_segs(p, S) -> np.ndarray:
    """Distância do ponto p a cada segmento S (n, 2, 2)."""
    S = np.asarray(S, float).reshape(-1, 2, 2)
    if not len(S):
        return np.zeros(0)
    p = np.asarray(p, float)
    a, d = S[:, 0], S[:, 1] - S[:, 0]
    t = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0.0, 1.0)
    return np.hypot(*(a + t[:, None] * d - p).T)


def _encontros(A, B, tol: float) -> list:
    """Pontos onde um segmento de A encontra um de B (cruzamento próprio ou ponta a menos de tol do outro)."""
    from nucleo.detalhe.detalhe_lugar import cruzamentos
    out = []
    for a, b in A:
        x = cruzamentos(a, b, B)
        for s in B[x]:
            d1, d2 = b - a, s[1] - s[0]
            den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) > 1e-12:
                t = ((s[0][0] - a[0]) * d2[1] - (s[0][1] - a[1]) * d2[0]) / den
                out.append(tuple(a + t * d1))
        for p in (a, b):
            if len(B) and dist_segs(p, B).min() < tol:
                out.append(tuple(p))
        for s in B:
            for p in s:
                if dist_segs(p, [[a, b]])[0] < tol:
                    out.append(tuple(p))
    return out


def _unicos(ps, tol: float = 0.3) -> np.ndarray:
    out: list = []
    for p in ps:
        if not any(abs(p[0] - q[0]) < tol and abs(p[1] - q[1]) < tol for q in out):
            out.append(p)
    return np.asarray(out, float).reshape(-1, 2)


def nos(v) -> np.ndarray:
    """Nós da vista: onde o eixo de uma barra encontra o de outra."""
    E = _rel(v, v.geo.eixos)
    ps = []
    for k in range(len(E)):
        ps += _encontros(E[k:k + 1], np.delete(E, k, axis=0), 0.5)
    return _unicos(ps)


def cantos(v) -> np.ndarray:
    """Onde a aresta de uma peça encontra a de outra (o encontro do tubo com o montante, o cruzamento de 2 peças) ou
    a linha de centro de outra (CT G: a seta do "Item 1", tubo de topo, onde o eixo do montante corta o círculo)."""
    C, dono, E = _rel(v, v.geo.contorno), _dono(v), _rel(v, v.geo.eixos)
    ps = []
    if len(dono):
        for k in sorted(set(dono.tolist())):
            ps += _encontros(C[dono == k], C[dono > k], 0.2)
        for j in range(len(E)):
            if float(np.hypot(*(E[j][1] - E[j][0]))) > 1e-6:
                ps += _encontros(E[j:j + 1], C[dono != j], 0.05)
    return _unicos(ps)


def pernas(v, angs) -> np.ndarray:
    """Pernas dos ângulos (as linhas que saem do vértice)."""
    from nucleo.detalhe.primitivas import prims_cota
    hw, hh = v.meia
    out = [((p[1], p[2]), (p[3], p[4])) for c in angs if c.get("tipo") == "dang" and not c.get("oculta")
           for p in prims_cota(dict(c, eixo_ate=None), hw, hh, v.escala, v.cx, v.cy)   # com a que é eixo
           if p[0] == "l" and float(np.hypot(p[1] - c["pts"][0][0], p[2] - c["pts"][0][1])) < 1e-6]
    return np.asarray(out, float).reshape(-1, 2, 2)


def cantos_pernas(v, angs) -> np.ndarray:
    """Onde a perna de um ângulo cruza a aresta de uma peça (29/dez, CT H: "Item 4" nesse cruzamento)."""
    P, C = pernas(v, angs), _rel(v, v.geo.contorno)
    return _unicos(_encontros(P, C, 0.2)) if len(P) and len(C) else np.zeros((0, 2))


def casco(v, f) -> np.ndarray | None:
    """Contorno convexo da peça f (papel)."""
    from nucleo.detalhe.aparar import _casco
    dono = _dono(v)
    if f not in v.geo.barras or not len(dono):
        return None
    C = _rel(v, v.geo.contorno)[dono == list(v.geo.barras).index(f)]
    return _casco(C.reshape(-1, 2)) if len(C) >= 2 else None


def dentro(p, poli, eps: float = 0.2) -> bool:
    """O ponto p está dentro do polígono convexo anti-horário (recuado eps das faces)."""
    if poli is None or len(poli) < 3:
        return False
    from nucleo.detalhe.aparar import _no_poli
    return _no_poli(np.asarray(p, float), poli, eps)


def encerrada(v, f) -> bool:
    """Todos os pontos da aresta da peça f estão dentro de outra peça: não há lado livre para a chamada."""
    from nucleo.detalhe.detalhe_rota import _arestas
    if f not in v.geo.barras:
        return False
    A = _arestas(v, f)
    if not len(A):
        return False
    outros = [casco(v, g) for g in v.geo.barras if g != f]
    pts = [a + t * (b - a) for a, b in A for t in np.linspace(0.0, 1.0, 5)]
    return all(any(dentro(p, P, -0.05) for P in outros if P is not None) for p in pts)


def setas(v, c, rots=(), sols=()) -> list:
    """Pontas das outras setas: rótulos, soldas e ângulos (v.evitar_pontas)."""
    out = [tuple(x) for x in getattr(v, "evitar_pontas", None) or ()]
    out += [tuple(x) for s in sols if s.get("ponta") is not None for x in [s["ponta"]] + list(s.get("pontas2") or ())]
    out += [tuple(o["ponta"]) for o in rots if o is not c and o.get("ponta") is not None]
    return out


def perigos(v, c, rots=(), sols=(), base=None) -> tuple:
    """(pontos, segmentos) que a seta do rótulo c não pode ter perto: nós (menos os de dentro da própria peça),
    cantos, outras setas; o arco, as setas e o texto do ângulo (v.linhas_ang). base = (nos, cantos) já calculados."""
    N, K = base if base is not None else (nos(v), cantos(v))
    P = casco(v, c.get("barra"))
    ns = [tuple(n) for n in N if not dentro(n, P, 0.0)]
    pts = ns + [tuple(x) for x in K] + setas(v, c, rots, sols)
    return np.asarray(pts, float).reshape(-1, 2), np.asarray(getattr(v, "linhas_ang", None) or (), float).reshape(
        -1, 2, 2)


def perto(p, H, tol: float = PERTO) -> int:
    """Quantos perigos H = (pontos, segmentos) ficam a menos de tol mm do ponto p."""
    pts, segs = H
    p = np.asarray(p, float)
    n = int((np.hypot(*(pts - p).T) < tol).sum()) if len(pts) else 0
    return n + (int((dist_segs(p, segs) < tol).any()) if len(segs) else 0)


def outras(v, f) -> np.ndarray:
    """Arestas das OUTRAS peças (contorno, sem as linhas de centro)."""
    dono = _dono(v)
    C = _rel(v, v.geo.contorno)
    if f not in v.geo.barras or not len(dono):
        return C
    return C[dono != list(v.geo.barras).index(f)]


def cascos(v, f) -> list:
    """Contornos convexos das OUTRAS peças."""
    return [x for x in (casco(v, g) for g in v.geo.barras if g != f) if x is not None]


def por_dentro(p, q, Q) -> int:
    """Em quantas peças (cascos Q) a chamada p→q entra (29/dez, CT K: o "Item 35" corria por dentro do U 4"
    horizontal sem cruzar aresta nenhuma — a ponta da peça estava fora do círculo)."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    pts = p + np.linspace(0.08, 0.96, 12)[:, None] * (q - p)
    lo, hi = pts.min(0), pts.max(0)
    n = 0
    for P in Q:
        if (P.max(0) < lo).any() or (P.min(0) > hi).any():
            continue
        a, e = P, np.roll(P, -1, axis=0) - P
        L = np.maximum(np.hypot(*e.T), 1e-12)
        x = (e[:, 0] * (pts[:, None, 1] - a[:, 1]) - e[:, 1] * (pts[:, None, 0] - a[:, 0])) / L   # (pontos, faces)
        n += int((x >= 0.05).all(1).any())
    return n


def cruza_pecas(v, c, p, q, O=None, N=None, P=None, Q=None) -> int:
    """Arestas de outras peças que a chamada p→q cruza + peças por dentro das quais ela passa + nós por onde ela
    passa (fora da ponta p). O, N, P, Q: arestas das outras peças, nós, casco da própria e das outras já calculados."""
    from nucleo.detalhe.detalhe_lugar import cruzamentos
    O = outras(v, c.get("barra")) if O is None else O
    n = int(cruzamentos(p, q, O).sum())
    n += por_dentro(p, q, cascos(v, c.get("barra")) if Q is None else Q)
    P = casco(v, c.get("barra")) if P is None else P
    p, q = np.asarray(p, float), np.asarray(q, float)
    for x in nos(v) if N is None else N:
        if dentro(x, P, 0.0) or float(np.hypot(*(x - p))) < PERTO:
            continue
        n += int(dist_segs(x, [[p, q]])[0] < PASSA_NO)
    return n
