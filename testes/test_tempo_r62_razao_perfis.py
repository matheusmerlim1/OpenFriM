"""Tempo r62 (7): vista "Razão (norma)" com os perfis 3D — as normais do sólido saem da geometria guardada
(solidos_base.com_normais, como nas outras vistas de resultado) e as cores de um vetor de floats não passam por
float() ponto a ponto. Galpão de 2 122 barras: trocar a combinação na Razão ~150 → ~60 ms. O sólido desenhado
(pontos, faces, normais, cores) tem de sair igual ao de antes."""
from __future__ import annotations

import numpy as np
import pytest
import pyvista as pv

from interface.janela import solidos_base as SB
from interface.janela import vista_razao as VR
from testes.test_perfis_linhas_resultado import _feixe
from testes import test_simulacoes as TS
from testes.test_tempo_r55_razao_cores import _antigo

app, j, analisar = TS.app, TS.j, TS.analisar         # fixtures da janela (sem import "não usado")


@pytest.mark.parametrize("v", [np.array([], float), np.array([0.5, -0.0, 0.0, np.inf, 1.0, 1.0000001, -1.0]),
                               np.random.default_rng(62).uniform(0, 1.6, 3000)])
def test_cores_de_floats_iguais(v):
    a, b = VR._rgb(v), _antigo(v)
    assert a.dtype == b.dtype and a.shape == b.shape and np.array_equal(a, b)


def _solido(j):
    j.desenhar()
    return pv.wrap(j.vista.renderer.actors["perfil_resultado"].GetMapper().GetInput())


def test_razao_nos_perfis_igual_ao_antigo(j, monkeypatch):
    _feixe(j, 2)
    analisar(j, list(j.proj.sap.combos)[:2])
    j._verificou(j.proj.verificar_aisc("1a", motor="interno"))
    j.ac_diagrama.setChecked(False)
    j.ck_perfis_res.setChecked(True)
    j.mostrar_resultado("Razão (norma)")
    novos = [_solido(j) for _ in range(2)]                     # a 2ª já com a geometria das normais guardada
    monkeypatch.setattr(SB, "com_normais", lambda jj, s: s.compute_normals(**SB.NORMAIS))
    monkeypatch.setattr(VR, "_rgb", _antigo)
    velho = _solido(j)
    for novo in novos:
        assert novo.n_points == velho.n_points and novo.n_cells == velho.n_cells
        for x, y in ((novo.points, velho.points), (novo.faces, velho.faces)):
            assert np.array_equal(np.asarray(x), np.asarray(y))
        assert sorted(novo.point_data.keys()) == sorted(velho.point_data.keys())
        for k in velho.point_data.keys():
            x, y = np.asarray(novo.point_data[k]), np.asarray(velho.point_data[k])
            assert x.dtype == y.dtype and np.array_equal(x, y), k
        for k in velho.cell_data.keys():
            assert np.array_equal(np.asarray(novo.cell_data[k]), np.asarray(velho.cell_data[k])), k
