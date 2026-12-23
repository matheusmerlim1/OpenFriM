"""Liberações das pontas de barra na vista (modelo): rótula = bolinha perto da ponta; mola (ligação semirrígida,
Partial Fixity) = zigue-zague laranja ao longo da barra, a partir da ponta, com "k" ao lado — distinto da rótula.

Só no modelo (não sobre a deformada) e com "Apoios" ligado. Fica na camada de cima: aparece mesmo com os perfis 3D.
Rótulas só quando são poucas (≤ MAX_ROTULAS): num andaime cada abraçadeira tem pontas rotuladas e as bolinhas
cobririam o modelo inteiro; as molas (raras e importantes) aparecem sempre."""
from __future__ import annotations

import numpy as np

COR_ROTULA = "#00897b"
COR_MOLA = "#ef6c00"
DENTES = 6                        # trechos do zigue-zague
MAX_ROTULAS = 200                 # acima disso as rótulas não são desenhadas (poluem a vista)


def _perpendicular(u: np.ndarray) -> np.ndarray:
    a = np.array([0.0, 0.0, 1.0]) if abs(u[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    p = np.cross(u, a)
    return p / np.linalg.norm(p)


def _rotulas_sem_mola(m, bs, tam: float):
    """(L, ponto da rótula na ponta I, na ponta J) de cada barra de bs numa conta só (rodada 7 de tempo, 23/dez: o
    andaime grande tem milhares de pontas rotuladas e o laço barra a barra levava ~0,15 s a cada desenho do modelo).
    As mesmas contas de antes, em vetor: L = √(((0 + d₀²) + d₁²) + d₂²) = np.linalg.norm bit a bit, u = d / L,
    comp = min(0.05·tam, 0.3·L), rótula = p0 + u·(0.25·comp)."""
    J = m.juntas
    PI = np.array([J[b["i"]] for b in bs], float).reshape(-1, 3)
    PJ = np.array([J[b["j"]] for b in bs], float).reshape(-1, 3)
    D = PJ - PI
    L = np.sqrt(((0.0 + D[:, 0] * D[:, 0]) + D[:, 1] * D[:, 1]) + D[:, 2] * D[:, 2])
    with np.errstate(divide="ignore", invalid="ignore"):
        a, c = 0.05 * tam, 0.3 * L
        comp = np.where(c < a, c, a)                       # min(a, c) do Python
        RI = PI + (D / L[:, None]) * (0.25 * comp)[:, None]
        RJ = PJ + ((PI - PJ) / L[:, None]) * (0.25 * comp)[:, None]
    return L.tolist(), RI, RJ


def geometria(m, tam: float) -> tuple[list, list, list]:
    """(pontos das rótulas, zigue-zagues [array (DENTES+3) × 3], pontos do rótulo "k") das pontas com liberação.
    Rótula: liberação sem mola na ponta; mola: alguma liberação com k > 0. Barra sem molas: conta em lote
    (_rotulas_sem_mola); com molas: barra a barra (_com_molas)."""
    rot, zig, ks = [], [], []
    bs = []
    for b in m.barras.values():
        rel = (tuple(b.get("rel_i") or ()), tuple(b.get("rel_j") or ()))
        if rel[0] or rel[1]:
            bs.append((b, rel))
    if not bs:
        return rot, zig, ks
    Ls, RI, RJ = _rotulas_sem_mola(m, [b for b, _ in bs], tam)
    for (b, rel), L, ri, rj in zip(bs, Ls, RI, RJ):
        if L < 1e-9:
            continue
        if b.get("mola"):
            _com_molas(m, b, {"I": rel[0], "J": rel[1]}, tam, rot, zig, ks)
            continue
        if rel[0]:
            rot.append(ri)
        if rel[1]:
            rot.append(rj)
    return rot, zig, ks


def _com_molas(m, b, rel, tam, rot, zig, ks):
    """Pontas de uma barra com molas (o laço de antes): rótula e/ou zigue-zague com "k"."""
    pi, pj = (np.asarray(m.juntas[b[x]], float) for x in ("i", "j"))
    L = float(np.linalg.norm(pj - pi))
    molas = b.get("mola") or {}
    comp = min(0.05 * tam, 0.3 * L)                    # trecho da ponta ocupado pelo símbolo
    for ponta, p0, u in (("I", pi, (pj - pi) / L), ("J", pj, (pi - pj) / L)):
        if not rel[ponta]:
            continue
        com_mola = [r for r in rel[ponta] if float(molas.get(r, 0.0) or 0.0) > 0]
        if len(com_mola) < len(rel[ponta]):            # alguma liberação livre: rótula
            rot.append(p0 + u * (0.25 * comp if not com_mola else 1.2 * comp))
        if com_mola:
            n = _perpendicular(u) * 0.22 * comp
            s = np.linspace(0.15 * comp, comp, DENTES + 1)
            pts = [p0 + u * 0.05 * comp]
            pts += [p0 + u * t + (n if k % 2 else -n) * (0 < k < DENTES) for k, t in enumerate(s)]
            pts.append(p0 + u * 1.05 * comp)
            zig.append(np.array(pts))
            ks.append(p0 + u * 0.6 * comp + 2.5 * n)


def desenhar_liberacoes(j, pl) -> tuple[int, int]:
    """Desenha rótulas e molas das pontas no plotter; devolve (nº de rótulas, nº de molas)."""
    import pyvista as pv
    rot, zig, ks = geometria(j.proj.sap, j._tam())
    if len(rot) > MAX_ROTULAS:
        rot = []
    if rot:
        at = pl.add_mesh(pv.PolyData(np.array(rot)), color=COR_ROTULA, point_size=8, render_points_as_spheres=True,
                         pickable=False, name="liberacoes_rotulas")
        j._por_cima(pl, at)
    if zig:
        linhas = pv.merge([pv.lines_from_points(z) for z in zig])
        at = pl.add_mesh(linhas, color=COR_MOLA, line_width=3, pickable=False, name="liberacoes_molas")
        j._por_cima(pl, at)
        j._rotulos(pl, np.array(ks), ["k"] * len(ks), cor=COR_MOLA)
    return len(rot), len(zig)
