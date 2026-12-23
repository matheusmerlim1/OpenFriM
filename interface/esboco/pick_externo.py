"""Escolher na vista entidades de QUALQUER esboço (não só do aberto): pontos (pontas de linha/arco, centros, pontos)
e linhas, com o pré-realce do SOLIDWORKS ao passar o mouse. Usado pelo PropertyManager Plano (nó/ponto como
referência) e pelo Converter entidades (linhas de outro esboço/plano)."""
from __future__ import annotations

import numpy as np
import pyvista as pv

TOL_PX = 10.0
COR_SOB = "#ff8c00"          # pré-seleção (laranja, como o SW)


def pontos_esboco(e) -> list[tuple[np.ndarray, str]]:
    """[(ponto 3D, ref)] de todos os esboços: L<id>.a/.b, A<id>.c/.a/.b, P<id>."""
    out = []
    for ln in e.get("linhas", []):
        out += [(np.asarray(ln["a"], float), f"L{ln['id']}.a"), (np.asarray(ln["b"], float), f"L{ln['id']}.b")]
    for o in e.get("arcos", []):
        out.append((np.asarray(o["c"], float), f"A{o['id']}.c"))
        if not o.get("circulo"):
            out += [(np.asarray(o["a"], float), f"A{o['id']}.a"), (np.asarray(o["b"], float), f"A{o['id']}.b")]
    out += [(np.asarray(o["p"], float), f"P{o['id']}") for o in e.get("pontos", [])]
    return out


def linha_qualquer(ctrl, x, y, tol_px: float = TOL_PX, so_de_fora: bool = False) -> int | None:
    """Índice da linha sob o cursor, de qualquer esboço (so_de_fora: só as que não são do esboço aberto)."""
    ls = ctrl.linhas
    if not ls:
        return None
    A, B = ctrl._tela([ln["a"] for ln in ls]), ctrl._tela([ln["b"] for ln in ls])
    c = np.array([x, y], float)
    V = B - A
    s = np.clip(np.einsum("ij,ij->i", c - A, V) / np.maximum(np.einsum("ij,ij->i", V, V), 1e-12), 0, 1)
    d = np.linalg.norm(A + V * s[:, None] - c, axis=1)
    if so_de_fora:
        d[[ctrl._meu(ln) and ctrl._no_plano(ln["a"], ln["b"]) for ln in ls]] = np.inf
    k = int(np.argmin(d))
    return k if d[k] < tol_px else None


def desenhar_sob(ctrl, pl, ref: dict | None, nome: str = "pick_sob"):
    """Pré-realce do nó/ponto/linha sob o cursor."""
    if not ref:
        return
    if ref["tipo"] == "linha":
        ln = next((x for x in ctrl.linhas if x["id"] == ref["id"]), None)
        if ln is not None:
            pl.add_mesh(pv.Line(ln["a"], ln["b"]), color=COR_SOB, line_width=6, pickable=False, name=nome)
        return
    if ref["tipo"] == "no":
        q = ctrl.m.juntas.get(ref["id"])
    else:
        q = ref.get("p")
    if q is not None:
        pl.add_mesh(pv.PolyData(np.array([q], float)), color=COR_SOB, point_size=18, render_points_as_spheres=True,
                    pickable=False, name=nome)
