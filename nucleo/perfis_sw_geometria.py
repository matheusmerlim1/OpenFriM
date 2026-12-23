"""Geometria dos contornos dos perfis do SOLIDWORKS (saiu de nucleo/perfis_sw.py, que tinha 400 linhas — rodada 9 de
organização): contorno do esboço (arcos e círculos em polígono, anéis a partir dos segmentos) e as propriedades exatas
do contorno (área, inércias, produto de inércia, módulos elástico e plástico, cordas). nucleo.perfis_sw reexporta
todos os nomes (os usuários seguem com PS.area_assinada, PS.propriedades…)."""
from __future__ import annotations

import math

import numpy as np

PASSO_ARCO = math.radians(3)           # discretização dos arcos (concordâncias): erro ~0,1 % da área do raio
TOL = 0.02                             # mm — pontas que se encontram


# ---------------------------------------------------------------- contorno

def _arco(sx, sy, ex, ey, cx, cy, sentido) -> list:
    r = math.hypot(sx - cx, sy - cy)
    a0, a1 = math.atan2(sy - cy, sx - cx), math.atan2(ey - cy, ex - cx)
    if sentido >= 0:                                   # anti-horário
        while a1 <= a0:
            a1 += 2 * math.pi
    else:
        while a1 >= a0:
            a1 -= 2 * math.pi
    n = max(2, int(math.ceil(abs(a1 - a0) / PASSO_ARCO)))
    return [(cx + r * math.cos(a0 + (a1 - a0) * k / n), cy + r * math.sin(a0 + (a1 - a0) * k / n))
            for k in range(n + 1)]


def _circulo(cx, cy, r, n=48) -> np.ndarray:
    t = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]


def area_assinada(a: np.ndarray) -> float:
    x, y = a[:, 0], a[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def dentro(p, anel: np.ndarray) -> bool:
    x, y = p
    xs, ys = anel[:, 0], anel[:, 1]
    xs2, ys2 = np.roll(xs, -1), np.roll(ys, -1)
    cruza = (ys > y) != (ys2 > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xi = xs + (y - ys) * (xs2 - xs) / (ys2 - ys)
    return bool(np.sum(cruza & (x < xi)) % 2)


def aneis_de_segmentos(segs: list) -> list[np.ndarray]:
    """Segmentos do esboço → anéis fechados; o 1º é o externo (anti-horário), os furos ficam horários.
    Erro (ValueError) se o contorno não fechar."""
    aneis, abertos = [], []
    for s in segs:
        if s[0] == "C":
            aneis.append(_circulo(*s[1:4]))
        elif s[0] == "L":
            abertos.append([(s[1], s[2]), (s[3], s[4])])
        elif s[0] == "A":
            abertos.append(_arco(*s[1:8]))
        else:
            raise ValueError(f"segmento desconhecido {s[:2]}")
    perto = lambda p, q: abs(p[0] - q[0]) <= TOL and abs(p[1] - q[1]) <= TOL  # noqa: E731
    abertos = [c for c in abertos if not (len(c) == 2 and perto(c[0], c[1]))]   # linhas de comprimento nulo
    while abertos:
        cad = abertos.pop(0)
        while not perto(cad[0], cad[-1]) or len(cad) < 3:
            for i, c in enumerate(abertos):
                if perto(c[0], cad[-1]):
                    cad += c[1:]
                elif perto(c[-1], cad[-1]):
                    cad += c[::-1][1:]
                else:
                    continue
                abertos.pop(i)
                break
            else:
                raise ValueError("contorno aberto")
        aneis.append(np.array(cad[:-1], float))
    if not aneis:
        raise ValueError("esboço vazio")
    aneis.sort(key=lambda a: -abs(area_assinada(a)))
    ext = aneis[0]
    out = [ext if area_assinada(ext) > 0 else ext[::-1]]
    for a in aneis[1:]:
        if not dentro(a.mean(axis=0) if len(a) > 40 else a[0], out[0]):
            raise ValueError("mais de um contorno externo")
        out.append(a if area_assinada(a) < 0 else a[::-1])
    return out


# ---------------------------------------------------------------- propriedades

def _integrais(aneis) -> tuple:
    """A, ∫x, ∫y, ∫x², ∫y², ∫xy (anéis orientados: externo +, furos −)."""
    A = Sx = Sy = Ixx = Iyy = Ixy = 0.0
    for a in aneis:
        x0, y0 = a[:, 0], a[:, 1]
        x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
        c = x0 * y1 - x1 * y0
        A += c.sum() / 2
        Sx += ((x0 + x1) * c).sum() / 6
        Sy += ((y0 + y1) * c).sum() / 6
        Iyy += ((x0 ** 2 + x0 * x1 + x1 ** 2) * c).sum() / 12
        Ixx += ((y0 ** 2 + y0 * y1 + y1 ** 2) * c).sum() / 12
        Ixy += ((x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) * c).sum() / 24
    return A, Sx, Sy, Iyy, Ixx, Ixy


def _cortar(anel: np.ndarray, eixo: int, c: float) -> np.ndarray:
    """Parte do anel com coordenada[eixo] ≥ c (Sutherland–Hodgman com um semiplano)."""
    out = []
    n = len(anel)
    for i in range(n):
        p, q = anel[i], anel[(i + 1) % n]
        dp, dq = p[eixo] - c, q[eixo] - c
        if dp >= 0:
            out.append(p)
        if (dp >= 0) != (dq >= 0):
            out.append(p + (q - p) * (dp / (dp - dq)))
    return np.array(out) if len(out) >= 3 else np.zeros((0, 2))


def _metade(aneis, eixo: int, c: float) -> tuple[float, float]:
    """Área e momento estático (em relação a c) da parte com coordenada ≥ c."""
    A = M = 0.0
    for a in aneis:
        p = _cortar(a, eixo, c)
        if len(p):
            ai, sx, sy, *_ = _integrais([p])
            A += ai
            M += (sx if eixo == 0 else sy) - c * ai
    return A, M


def modulo_plastico(aneis, eixo: int) -> float:
    """Z em relação à linha neutra plástica perpendicular a 'eixo' (0 → linha vertical → Z22; 1 → Z33)."""
    tot = _integrais(aneis)[0]
    lo = min(a[:, eixo].min() for a in aneis)
    hi = max(a[:, eixo].max() for a in aneis)
    for _ in range(60):
        c = (lo + hi) / 2
        if _metade(aneis, eixo, c)[0] > tot / 2:
            lo = c
        else:
            hi = c
    c = (lo + hi) / 2
    _, M_sup = _metade(aneis, eixo, c)
    A, sx, sy, *_ = _integrais(aneis)
    M_tot = (sx if eixo == 0 else sy) - c * A                 # momento estático total em relação à LNP
    return 2 * M_sup - M_tot                                  # = Q acima − Q abaixo (este é negativo)


def corda(aneis, eixo: int, c: float) -> float:
    """Comprimento de material na linha coordenada[eixo] = c (soma dos trechos dentro da seção)."""
    outro = 1 - eixo
    xs = []
    for a in aneis:
        p, q = a, np.roll(a, -1, axis=0)
        cruza = (p[:, eixo] > c) != (q[:, eixo] > c)
        t = (c - p[cruza, eixo]) / (q[cruza, eixo] - p[cruza, eixo])
        xs += list(p[cruza, outro] + t * (q[cruza, outro] - p[cruza, outro]))
    xs.sort()
    return float(sum(xs[i + 1] - xs[i] for i in range(0, len(xs) - 1, 2)))


def propriedades(aneis) -> dict:
    A, Sx, Sy, Iyy0, Ixx0, Ixy0 = _integrais(aneis)
    cx, cy = Sx / A, Sy / A
    tudo = np.vstack(aneis)
    xmin, ymin = tudo.min(axis=0)
    xmax, ymax = tudo.max(axis=0)
    return dict(A=A, cx=cx, cy=cy, I33=Ixx0 - A * cy * cy, I22=Iyy0 - A * cx * cx, I23=Ixy0 - A * cx * cy,
                xmin=xmin, xmax=xmax, ymin=ymin, ymax=ymax, Z33=modulo_plastico(aneis, 1),
                Z22=modulo_plastico(aneis, 0),
                perimetro=sum(float(np.linalg.norm(np.roll(a, -1, axis=0) - a, axis=1).sum()) for a in aneis))
