"""Tempo r62 (6): os pontos iguais do sólido deformado são fundidos com numpy (solidos_fundir.fundir) no lugar do
PolyData.merge([]) do vtk — tem de sair igual bit a bit ao merge: pontos, faces, dados por ponto e por célula, tipos,
escalar ativo e as normais calculadas depois."""
from types import SimpleNamespace

import numpy as np
import pyvista as pv

from interface.janela import solidos_base as SB
from interface.janela.solidos_fundir import fundir
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG
from testes.modelos_galpao import galpao


def _vtk(pts, F, res, elem):
    sol = pv.PolyData(pts, faces=F)
    sol.point_data["resultado"] = res
    sol.cell_data["elem"] = elem
    return sol.merge([])


def _iguais(a, c):
    assert type(a) is type(c)
    for x, y in ((a.points, c.points), (a.faces, c.faces)):
        x, y = np.asarray(x), np.asarray(y)
        assert x.dtype == y.dtype and np.array_equal(x, y, equal_nan=x.dtype.kind == "f")
    for d1, d2 in ((a.point_data, c.point_data), (a.cell_data, c.cell_data)):
        assert list(d1.keys()) == list(d2.keys())
        for k in d1.keys():
            x, y = np.asarray(d1[k]), np.asarray(d2[k])
            assert x.dtype == y.dtype and np.array_equal(x, y), k
        assert d1.active_scalars_name == d2.active_scalars_name


def test_fundir_igual_ao_merge_casos_limite():
    r = np.random.default_rng(62)
    p = r.integers(0, 3, (300, 3)).astype(float)          # muitos repetidos, −0,0 misturado com 0,0
    p[r.random(300) < 0.3] *= -1
    F = []
    for _ in range(200):                                   # polígonos de 3 a 6 lados
        n = int(r.integers(3, 7))
        F += [n] + list(r.integers(0, 300, n))
    F = np.array(F)
    res, elem = r.normal(size=300), np.arange(200)
    _iguais(fundir(p, F, res, elem), _vtk(p, F, res, elem))
    poucos = np.array([3, 0, 1, 2, 4, 5, 6, 7, 8])           # pontos sem face continuam no sólido
    _iguais(fundir(p, poucos, res, elem[:2]), _vtk(p, poucos, res, elem[:2]))
    q = p.copy()
    q[7] = np.nan                                          # não finito: cai no merge do vtk
    _iguais(fundir(q, F, res, elem), _vtk(q, F, res, elem))
    u = np.unique(r.normal(size=(50, 3)), axis=0)          # nada repetido
    tri = np.c_[np.full(16, 3), np.arange(48).reshape(16, 3)].ravel()
    _iguais(fundir(u, tri, np.arange(50.0), np.arange(16)), _vtk(u, tri, np.arange(50.0), np.arange(16)))


def test_solidos_dos_modelos_iguais_ao_merge(tmp_path):
    r = np.random.default_rng(6)
    for sap in (MG.portico_misto(), galpao(2, 4, n_combos=3, n_strength=1)):
        j = SimpleNamespace(proj=Projeto(tmp_path / "m.$2k", tmp_path / "t", sap))
        combo = j.proj.combos[0]
        g = j.proj.geometria(combo)
        b = SB.base(j, combo)
        assert b["partes"] > 1
        n = len(g["pontos"])
        for D in (np.zeros((n, 3)), -np.zeros((n, 3)), r.normal(0, 25, (n, 3)), np.round(r.normal(0, 3, (n, 3)), 1)):
            t = b["t"]
            pts = b["V"] + D[b["ni"]] * (1 - t) + D[b["nj"]] * t
            for res in (np.arange(len(pts), dtype=float), r.normal(size=len(pts))):
                a, c = SB.deformados(b, D, None), _vtk(pts, b["F"], np.zeros(len(pts)), b["elem_c"])
                _iguais(a, c)
                a, c = fundir(pts, b["F"], res, b["elem_c"]), _vtk(pts, b["F"], res, b["elem_c"])
                _iguais(a, c)
                _iguais(a.compute_normals(**SB.NORMAIS), c.compute_normals(**SB.NORMAIS))


def _indices_laco(F):
    conta = np.zeros(len(F), bool)
    k = 0
    while k < len(F):
        conta[k] = True
        k += int(F[k]) + 1
    return ~conta


def test_posicoes_dos_indices_iguais_ao_laco():
    """r62 (8): as posições dos índices de ponto no vetor de faces saem dos inícios de face do vtk (era um laço)."""
    from interface.janela import solidos_fundir as SF
    r = np.random.default_rng(8)
    F = []
    for _ in range(500):
        n = int(r.integers(1, 9))
        F += [n] + list(r.integers(0, 40, n))
    for f in (np.array(F), np.array([3, 0, 1, 2]), np.zeros(0, np.int64)):
        SF._POS.clear()
        assert np.array_equal(SF._indices(f), _indices_laco(f))
