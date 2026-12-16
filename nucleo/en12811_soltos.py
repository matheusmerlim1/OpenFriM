"""Andaime de tubos soltos (ex.: importado do SOLIDWORKS, sem feature Andaime) para as cargas da EN 12811-1
(nucleo.en12811_combos.gerar): os tubos de seção Pipe fora das features (nucleo.abracadeiras._tubos_soltos, cabo e
cinta fora — eh_tubo) viram uma pseudo-feature {"tipo": "soltos", "nome", "barras", "segmentos", "tubos"} que
nucleo.en12811_geo.geometria entende como a de um Andaime.

Papéis: vertical = montante; horizontais na direção de maior comprimento total = longarinas (eixo U); na
perpendicular = travessas (V); outros horizontais = diagonal de planta; inclinados = diagonais. Como os tubos reais
ficam afastados (a abraçadeira deixa um ao lado do outro), o "eixo" de cada tubo é ajustado à grade: cotas dos
horizontais agrupadas em níveis (até FAIXA_NIVEL × Ø; o nível fica na cota mais alta — a das travessas, onde a
plataforma apoia) e a longarina/travessa levada à linha de montantes mais próxima (até FAIXA_GRADE × Ø)."""
from __future__ import annotations

import numpy as np

NOME = "Tubos soltos (sem feature)"
FAIXA_NIVEL = 2.5               # × Ø: horizontais com cotas até essa distância são o mesmo nível
FAIXA_GRADE = 1.5               # × Ø: longarina/travessa até essa distância da linha de montantes vai para ela


def _agrupar(vals: list[float], tol: float) -> list[list[float]]:
    out: list[list[float]] = []
    for v in sorted(vals):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def _perto(x: float, alvos: list[float], tol: float) -> float:
    if not alvos:
        return x
    y = min(alvos, key=lambda a: abs(a - x))
    return y if abs(y - x) <= tol else x


def _direcao_principal(hor: list) -> np.ndarray:
    """Direção horizontal (unitária) de maior comprimento total, ± e com tolerância de 1°."""
    soma: dict = {}
    for a, b in hor:
        d = (b - a)[:2]
        ang = round(float(np.degrees(np.arctan2(d[1], d[0]))) % 180.0)
        soma[ang % 180] = soma.get(ang % 180, 0.0) + float(np.linalg.norm(d))
    ang = np.radians(max(soma, key=soma.get))
    return np.array([np.cos(ang), np.sin(ang), 0.0])


def feature(m) -> dict | None:
    """Pseudo-feature dos tubos soltos; None se não há montantes e horizontais nas duas direções."""
    from nucleo import abracadeiras as AB
    from nucleo import andaime as A
    from nucleo import trelica3d as T3
    from nucleo.esboco import esboco_do_modelo
    usadas: set = set()
    for t in T3.lista(esboco_do_modelo(m)):
        usadas |= set(t.get("barras", []))
    soltos = AB._tubos_soltos(m, usadas)
    hor = [(a, b) for (a, b, p), _ in soltos if p == "travessa"]
    if not hor or not any(p == "montante" for (_, _, p), _ in soltos):
        return None
    U = _direcao_principal(hor)
    V = np.cross([0.0, 0.0, 1.0], U)
    diam = max(float(m.secoes[m.barras[g[0]]["secao"]].get("t3", 48.3) or 48.3) for _, g in soltos)
    papeis = []
    for (a, b, p), g in soltos:
        if p == "travessa":
            u = (b - a) / np.linalg.norm(b - a)
            p = "longarina" if abs(float(u @ U)) > 0.9998 else "travessa" if abs(float(u @ V)) > 0.9998 else "planta"
        papeis.append(p)
    if "longarina" not in papeis or "travessa" not in papeis:
        return None
    mont = [x for ((a, b, _), _), p in zip(soltos, papeis) if p == "montante" for x in (a, b)]
    p0 = mont[0]
    xs_u = [g[0] for g in _agrupar([float((q - p0) @ U) for q in mont], 1.0)]
    xs_v = [g[0] for g in _agrupar([float((q - p0) @ V) for q in mont], 1.0)]
    zs = [float(q[2]) for ((a, b, _), _), p in zip(soltos, papeis) if p in ("longarina", "travessa") for q in (a, b)]
    nivel = {z: max(g) for g in _agrupar(zs, FAIXA_NIVEL * diam) for z in g}
    segs, tubos, barras = [], [], []
    for ((a, b, _), g), p in zip(soltos, papeis):
        ea, eb = np.array(a, float), np.array(b, float)
        if p in ("longarina", "travessa"):
            for q in (ea, eb):
                q[2] = nivel.get(float(q[2]), float(q[2]))
            eixo, alvos = (V, xs_v) if p == "longarina" else (U, xs_u)
            off = float((ea - p0) @ eixo)
            d = _perto(off, alvos, FAIXA_GRADE * diam) - off
            ea, eb = ea + d * eixo, eb + d * eixo
        segs.append((ea, eb, p))
        tubos.append((np.asarray(a, float), np.asarray(b, float), p, A.chave(ea, eb)))
        barras += g
    return {"tipo": "soltos", "nome": NOME, "barras": barras, "segmentos": segs, "tubos": tubos}


def andaimes_ou_soltos(m) -> list[dict]:
    """As features Andaime do modelo; sem nenhuma, a pseudo-feature dos tubos soltos (se houver)."""
    from nucleo.en12811_geo import andaimes
    lst = andaimes(m)
    if lst:
        return lst
    t = feature(m)
    return [t] if t else []
