"""Recursos sobre a chapa, como no SOLIDWORKS: Corte extrudado (contornos de outro esboço atravessam a chapa), Furo
(assistente: furo redondo de passagem para parafuso, ISO 273) e Chanfro nos cantos.

Guardados na definição da chapa (nucleo.chapas): "cortes": [nomes de esboço], "furos_assist": [[x, y, z, d]],
"chanfros": [[x, y, z, d]] (pontos 3D no contorno; d em mm). Valem no sólido e na malha da análise.

O corte usa as próprias regiões do esboço (nucleo.regioes_esboco): as bordas da chapa e os contornos de corte viram
um grafo plano só; ficam as faces que estão dentro da chapa e fora de todo corte — recorte na borda também vale."""
from __future__ import annotations

import math

import numpy as np

from .malha_poligono import _dentro

# furo de passagem (ISO 273, série média/normal): parafuso → diâmetro do furo (mm)
FUROS_ISO273 = {"M6": 6.6, "M8": 9.0, "M10": 11.0, "M12": 13.5, "M16": 17.5, "M20": 22.0, "M22": 24.0, "M24": 26.0,
                "M27": 30.0, "M30": 33.0, "M36": 39.0}
LADOS_FURO = 48


def _no_anel(q, r) -> bool:
    if not _dentro(np.asarray(q, float)[None, :], np.asarray(r["anel"], float))[0]:
        return False
    return not any(_dentro(np.asarray(q, float)[None, :], np.asarray(f, float))[0] for f in r["furos"])


def _circulo(c2, d):
    a = np.linspace(0, 2 * math.pi, LADOS_FURO, endpoint=False)
    return np.c_[c2[0] + d / 2 * np.cos(a), c2[1] + d / 2 * np.sin(a)]


def regioes_de_corte(m, c: dict, p) -> tuple[list[dict], list[str]]:
    """Regiões (2D, no plano p da chapa) que saem da chapa: as dos esboços de corte e os furos. + avisos."""
    from .esboco import planos_do_modelo
    from .esboco_modelo import esbocos as ES
    from .regioes_esboco import padrao, regioes, segmentos
    out, avisos = [], []
    planos = {q.nome: q for q in planos_do_modelo(m)}
    for nome in c.get("cortes") or []:
        q = planos.get(ES.plano_de(m.esboco, nome))
        if q is None:
            avisos.append(f"corte {nome}: esboço sem plano — ignorado")
            continue
        if abs(float(np.asarray(q.normal) @ np.asarray(p.normal))) < 0.999:
            avisos.append(f"corte {nome}: o esboço não é paralelo à chapa — ignorado")
            continue
        rs = regioes(segmentos(m.esboco, q, lambda o, n=nome: o.get("esboco") == n))
        for k in padrao(rs):
            r = rs[k]
            leva = lambda P2, q=q: np.array([p.para_2d(q.para_3d(x)) for x in P2])  # noqa: E731
            out.append({"anel": leva(r["anel"]), "furos": [leva(f) for f in r["furos"]]})
    from .furos_esboco import pontos as pontos_furo
    for fe in c.get("furos_esboco") or []:                  # furos posicionados por esboço (Hole Wizard)
        if fe.get("tipo", "passante") == "passante":
            for q in pontos_furo(m.esboco, fe):
                out.append({"anel": _circulo(p.para_2d(q), float(fe["d"])), "furos": []})
    for x, y, z, d in c.get("furos_assist") or []:
        out.append({"anel": _circulo(p.para_2d(np.array([x, y, z], float)), float(d)), "furos": []})
    return out, avisos


def _arestas(r):
    segs = []
    for L in [r["anel"], *r["furos"]]:
        L = np.asarray(L, float)
        segs += [(L[i], L[(i + 1) % len(L)]) for i in range(len(L))]
    return segs


def _chanfrar(L, q, d, tol):
    L = np.asarray(L, float)
    k = int(np.argmin(np.linalg.norm(L - q, axis=1)))
    if np.linalg.norm(L[k] - q) > tol:
        return L, False
    a, v, b = L[k - 1], L[k], L[(k + 1) % len(L)]
    if d >= min(np.linalg.norm(a - v), np.linalg.norm(b - v)) - 1e-6:
        return L, False
    p1 = v + (a - v) / np.linalg.norm(a - v) * d
    p2 = v + (b - v) / np.linalg.norm(b - v) * d
    return np.vstack([L[:k], [p1, p2], L[k + 1:]]), True


def aplicar(m, c: dict, p, rs: list[dict], tol: float = 1.0) -> tuple[list[dict], list[str]]:
    """Regiões da chapa depois dos cortes, furos e chanfros. + avisos."""
    from .regioes_esboco import _interior, regioes
    cortes, avisos = regioes_de_corte(m, c, p)
    if cortes and rs:
        segs = [s for r in rs for s in _arestas(r)] + [s for r in cortes for s in _arestas(r)]
        novas = regioes(segs)
        fica = []
        for g in novas:
            q = _interior(g)
            if any(_no_anel(q, r) for r in rs) and not any(_no_anel(q, r) for r in cortes):
                fica.append(g)
        rs = fica
    for x, y, z, d in c.get("chanfros") or []:
        q = p.para_2d(np.array([x, y, z], float))
        feito = False
        for r in rs:
            r["anel"], ok = _chanfrar(r["anel"], q, float(d), tol)
            feito = feito or ok
            novos = []
            for f in r["furos"]:
                f2, ok = _chanfrar(f, q, float(d), tol)
                feito = feito or ok
                novos.append(f2)
            r["furos"] = novos
        if not feito:
            avisos.append(f"chanfro de {d:g} mm em ({x:.0f}, {y:.0f}, {z:.0f}): não há canto ali (ou o chanfro é "
                          "maior que o lado) — ignorado")
    return rs, avisos


def canto_mais_perto(m, c: dict, ponto3d, tol: float) -> np.ndarray | None:
    """Vértice do contorno da chapa (sem chanfros) mais perto do ponto, se a menos de tol: ponto 3D."""
    from .chapas import regioes_da
    p, rs = regioes_da(m, {**c, "chanfros": []})
    if p is None:
        return None
    q = p.para_2d(np.asarray(ponto3d, float))
    melhor = None
    for r in rs:
        for L in [r["anel"], *r["furos"]]:
            L = np.asarray(L, float)
            k = int(np.argmin(np.linalg.norm(L - q, axis=1)))
            dist = float(np.linalg.norm(L[k] - q))
            if dist <= tol and (melhor is None or dist < melhor[0]):
                melhor = (dist, L[k])
    return None if melhor is None else p.para_3d(melhor[1])
