"""Várias polilinhas numa malha só (rodada 12 de tempo, 23/dez): a vista Cargas fazia um pv.lines_from_points + um
add_mesh por trecho de carga distribuída — 71 mil atores no andaime grande (~2 s por figura da memória só em add_mesh,
e o clear/Render seguintes andavam por todos eles). Os mesmos segmentos, na mesma ordem, com a mesma cor e espessura:
o desenho é o mesmo."""
from __future__ import annotations

import numpy as np
import pyvista as pv


def polilinhas(lista) -> pv.PolyData:
    """Uma PolyData com os segmentos de cada polilinha de `lista` (arrays (n, 3)), como pv.lines_from_points de cada
    uma, em sequência: pontos concatenados e, de cada polilinha, as células (k, k+1) com o deslocamento dos pontos
    das anteriores."""
    arr = [np.asarray(x, float).reshape(-1, 3) for x in lista]
    arr = [a for a in arr if len(a)]
    if not arr:
        return pv.PolyData()
    pts = np.concatenate(arr)
    n = np.array([len(a) for a in arr])
    ini = np.concatenate([[0], np.cumsum(n)[:-1]])
    seg = n - 1
    base = np.repeat(ini, seg) + (np.arange(int(seg.sum())) - np.repeat(np.cumsum(seg) - seg, seg))
    cells = np.column_stack([base, base + 1]).astype(pv.ID_TYPE)
    poly = pv.PolyData()
    poly.points = pts
    poly.lines = pv.CellArray.from_regular_cells(cells)
    return poly
