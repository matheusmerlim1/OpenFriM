"""Fusão dos pontos iguais do sólido deformado sem o vtkAppendFilter (tempo r62): sol.merge([]) com tolerância 0
funde os pontos de coordenadas exatamente iguais (vtkMergePoints compara com ==), na ordem da 1ª aparição, guarda
os dados do 1º ponto de cada grupo e renumera as faces — o mesmo que np.unique das coordenadas (−0,0 = 0,0) com a
ordem da 1ª aparição. Galpão de 2 122 barras (277 mil pontos): 0,17 → 0,05 s a cada combinação na Deformada.
Coordenada não finita (NaN/inf: o vtk não funde NaN): o merge do vtk, como antes."""
from __future__ import annotations

import numpy as np
import pyvista as pv

_POS: dict = {}                     # id(faces) → (faces, posições dos índices de ponto no vetor de faces)


def _indices(F: np.ndarray) -> np.ndarray:
    """Máscara das posições de F (formato do vtk: n, i0…in-1, n, …) que são índices de ponto (não contagens)."""
    c = _POS.get(id(F))
    if c is not None and c[0] is F:
        return c[1]
    F = np.asarray(F)
    off = pv.convert_array(pv.CellArray(F).GetOffsetsArray())     # início de cada face na conectividade (r62 (8):
    conta = np.zeros(len(F), bool)                                 # era um laço em Python, 42 ms no galpão)
    conta[np.asarray(off[:-1], np.int64) + np.arange(len(off) - 1)] = True
    _POS.clear()
    _POS[id(F)] = (F, ~conta)
    return ~conta


def fundir(pts: np.ndarray, F: np.ndarray, resultado: np.ndarray, elem: np.ndarray) -> pv.PolyData:
    """= pv.PolyData(pts, faces=F) com point_data["resultado"] e cell_data["elem"], .merge([])."""
    pts = np.asarray(pts, float)
    if not np.isfinite(pts).all():
        sol = pv.PolyData(pts, faces=F)
        sol.point_data["resultado"] = resultado
        sol.cell_data["elem"] = elem
        return sol.merge([])
    q = np.ascontiguousarray(pts + 0.0)             # −0,0 + 0,0 = 0,0: os bytes iguais quando == dá True
    v = q.view(np.dtype((np.void, q.dtype.itemsize * 3))).ravel()
    _, idx, inv = np.unique(v, return_index=True, return_inverse=True)
    ordem = np.argsort(idx, kind="stable")          # grupos na ordem da 1ª aparição
    novo = np.empty(len(ordem), np.int64)
    novo[ordem] = np.arange(len(ordem))
    manter = idx[ordem]
    F2 = np.array(F, np.int64, copy=True)
    pos = _indices(F)
    F2[pos] = novo[inv.ravel()][F2[pos]]
    sol = pv.PolyData(pts[manter], faces=F2)
    sol.point_data["resultado"] = np.asarray(resultado)[manter]
    sol.cell_data["elem"] = elem
    return sol
