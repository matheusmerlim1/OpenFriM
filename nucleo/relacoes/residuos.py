"""Resíduos de cada relação e cota (equações do solver)."""
from __future__ import annotations
from typing import TYPE_CHECKING
import math
import numpy as np
from nucleo.relacoes.constantes import LREF
from nucleo.relacoes.referencias import _base, coord, eh_ponto, existe

if TYPE_CHECKING:
    from nucleo.relacoes.sistema import Sistema


def _u(d):
    n = np.linalg.norm(d)
    return d / n if n > 1e-12 else d


def _cross2(a, b, u, v):
    return (a @ u) * (b @ v) - (a @ v) * (b @ u)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _residuos_relacao(S: Sistema, r) -> list:
    t, refs = r["tipo"], r["refs"]
    b = _base(S.m, r)
    u, v = (b[1], b[2]) if b is not None else (None, None)
    G = S.grupos_de
    out = []
    if t in ("horizontal", "vertical"):
        if b is None:
            return []
        eixo = v if t == "horizontal" else u
        g = G(refs[0]) if len(refs) == 1 else G(refs[0]) + G(refs[1])
        out.append((g[:2], lambda P, w=eixo: np.array([(P[1] - P[0]) @ w])))
    elif t.startswith("ao_longo_"):
        k = "xyz".index(t[-1])
        outros = [i for i in range(3) if i != k]
        g = G(refs[0]) if len(refs) == 1 else G(refs[0]) + G(refs[1])
        out.append((g[:2], lambda P, o=outros: (P[1] - P[0])[o]))
    elif t == "fixa" and r.get("linha") is not None:      # linha fixa: cada ponta fica na reta original
        p0, p1 = (np.asarray(x, float) for x in r["linha"])
        d = _u(p1 - p0)
        for g in G(refs[0]):
            out.append(([g], lambda P, p0=p0, d=d: np.cross(P[0] - p0, d)))
    elif t == "coincidente":
        p, q = refs
        if not eh_ponto(p):
            p, q = q, p
        if eh_ponto(q):
            out.append((G(p) + G(q), lambda P: P[1] - P[0]))
        elif q[0] == "L":
            if b is not None:
                out.append((G(p) + G(q), lambda P, u=u, v=v: np.array([_cross2(P[0] - P[1], _u(P[2] - P[1]), u, v)])))
            else:
                out.append((G(p) + G(q), lambda P: np.cross(P[0] - P[1], _u(P[2] - P[1]))))
        else:
            out.append((G(p) + G(q)[:2], lambda P: np.array([np.linalg.norm(P[0] - P[1]) - np.linalg.norm(P[2] - P[1])])))
    elif t == "ponto_medio":
        p, ln = (refs if eh_ponto(refs[0]) else refs[::-1])
        out.append((G(p) + G(ln), lambda P: P[0] - (P[1] + P[2]) / 2))
    elif t == "colinear":
        for k in (0, 1):
            if b is not None:
                out.append((G(refs[0]) + [G(refs[1])[k]],
                            lambda P, u=u, v=v: np.array([_cross2(P[2] - P[0], _u(P[1] - P[0]), u, v)])))
            else:
                out.append((G(refs[0]) + [G(refs[1])[k]], lambda P: np.cross(P[2] - P[0], _u(P[1] - P[0]))))
    elif t in ("paralela", "perpendicular"):
        g = G(refs[0])[:2] + G(refs[1])[:2]
        if t == "perpendicular":
            out.append((g, lambda P: np.array([_u(P[1] - P[0]) @ _u(P[3] - P[2]) * LREF])))
        elif b is not None:
            out.append((g, lambda P, u=u, v=v: np.array([_cross2(_u(P[1] - P[0]), _u(P[3] - P[2]), u, v) * LREF])))
        else:
            out.append((g, lambda P: np.cross(_u(P[1] - P[0]), _u(P[3] - P[2])) * LREF))
    elif t == "igual":
        g = G(refs[0])[:2] + G(refs[1])[:2]
        out.append((g, lambda P: np.array([np.linalg.norm(P[1] - P[0]) - np.linalg.norm(P[3] - P[2])])))
    elif t == "simetrica":
        p, q, ln = refs
        if b is not None:
            out.append((G(p) + G(q) + G(ln), lambda P, u=u, v=v: np.array([
                _cross2((P[0] + P[1]) / 2 - P[2], _u(P[3] - P[2]), u, v), (P[1] - P[0]) @ _u(P[3] - P[2])])))
        else:
            out.append((G(p) + G(q) + G(ln), lambda P: np.r_[np.cross((P[0] + P[1]) / 2 - P[2], _u(P[3] - P[2])),
                                                               (P[1] - P[0]) @ _u(P[3] - P[2])]))
    elif t == "tangente":
        x, y = refs
        if x[0] == "A" and y[0] == "L":
            x, y = y, x
        if x[0] == "L":                                     # linha–arco: distância do centro à linha = raio
            if b is not None:
                out.append((G(x) + G(y)[:2], lambda P, u=u, v=v: np.array([
                    abs(_cross2(P[2] - P[0], _u(P[1] - P[0]), u, v)) - np.linalg.norm(P[3] - P[2])])))
            else:
                out.append((G(x) + G(y)[:2], lambda P: np.array([
                    np.linalg.norm(np.cross(P[2] - P[0], _u(P[1] - P[0]))) - np.linalg.norm(P[3] - P[2])])))
        else:                                                # arco–arco: externa ou interna, a mais próxima agora
            ext = r.get("modo", "externa") == "externa"
            out.append((G(x)[:2] + G(y)[:2], lambda P, ext=ext: np.array([
                np.linalg.norm(P[2] - P[0]) - (np.linalg.norm(P[1] - P[0]) + np.linalg.norm(P[3] - P[2]) if ext
                                               else abs(np.linalg.norm(P[1] - P[0]) - np.linalg.norm(P[3] - P[2])))])))
    elif t in ("concentrica", "coradial"):
        x, y = refs
        gx = G(x)[:1] if x[0] == "A" and "." not in x else G(x)
        gy = G(y)[:1] if y[0] == "A" and "." not in y else G(y)
        out.append((gx + gy, lambda P: P[1] - P[0]))
        if t == "coradial":
            out.append((G(x)[:2] + G(y)[:2], lambda P: np.array([np.linalg.norm(P[1] - P[0]) - np.linalg.norm(P[3] - P[2])])))
    return out


def _residuos_cota(S: Sistema, c) -> list:
    t, refs, val = c["tipo"], c["refs"], float(c["valor"])
    b = _base(S.m, c)
    G = S.grupos_de
    if t == "comprimento":
        return [(G(refs[0])[:2], lambda P: np.array([np.linalg.norm(P[1] - P[0]) - val]))]
    if t == "distancia":
        return [(G(refs[0])[:1] + G(refs[1])[:1], lambda P: np.array([np.linalg.norm(P[1] - P[0]) - val]))]
    if t in ("distancia_h", "distancia_v"):
        w = b[1] if t == "distancia_h" else b[2]
        # lado atual (sinal) fixo nesta resolução: abs() trava o Gauss–Newton quando a distância está em 0
        d0 = (coord(S.m.esboco, refs[1]) - coord(S.m.esboco, refs[0])) @ w
        sg = -1.0 if d0 < -1e-9 else 1.0
        return [(G(refs[0])[:1] + G(refs[1])[:1], lambda P, sg=sg: np.array([(P[1] - P[0]) @ w - sg * val]))]
    if t in ("distancia_ponto_linha", "distancia_linhas"):
        p, ln = (refs[0], refs[1]) if t == "distancia_ponto_linha" else (refs[1] + ".a", refs[0])
        if t == "distancia_ponto_linha" and not eh_ponto(p):
            p, ln = ln, p
        if b is not None:
            e = S.m.esboco
            a0 = coord(e, ln + ".a")
            d0 = _cross2(coord(e, p) - a0, _u(coord(e, ln + ".b") - a0), b[1], b[2])
            sg = -1.0 if d0 < -1e-9 else 1.0                 # lado atual fixo (abs trava em 0)
            return [(G(p)[:1] + G(ln)[:2], lambda P, sg=sg: np.array([
                _cross2(P[0] - P[1], _u(P[2] - P[1]), b[1], b[2]) - sg * val]))]
        return [(G(p)[:1] + G(ln)[:2], lambda P: np.array([np.linalg.norm(np.cross(P[0] - P[1], _u(P[2] - P[1]))) - val]))]
    if t == "angulo":
        alvo = math.radians(float(c["alvo"]))
        u, v = b[1], b[2]
        return [(G(refs[0])[:2] + G(refs[1])[:2], lambda P: np.array([_wrap(
            math.atan2(_cross2(P[1] - P[0], P[3] - P[2], u, v), (P[1] - P[0]) @ (P[3] - P[2])) - alvo) * LREF]))]
    if t == "angulo_eixo":
        alvo = math.radians(float(c["alvo"]))
        u, v = b[1], b[2]
        return [(G(refs[0])[:2], lambda P: np.array([_wrap(math.atan2((P[1] - P[0]) @ v, (P[1] - P[0]) @ u) - alvo) * LREF]))]
    if t in ("raio", "diametro"):
        k = 1.0 if t == "raio" else 2.0
        return [(G(refs[0])[:2], lambda P: np.array([k * np.linalg.norm(P[1] - P[0]) - val]))]
    raise ValueError(f"cota desconhecida: {t}")


def _todas_existem(e, refs) -> bool:
    return all(existe(e, r.split(".")[0] if r != "O" else r) for r in refs)
