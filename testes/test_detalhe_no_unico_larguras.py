"""Detalhe de um nó só (EC detalhe B, 29/dez: "os detalhes não têm cotas úteis" — todos os nós caem no mesmo ponto
da vista e não há cadeia): a largura da peça vertical embaixo e a altura da horizontal à esquerda, do contorno."""
from types import SimpleNamespace

import numpy as np

from nucleo.detalhe import detalhe_auto as DT


def test_largura_da_vertical_e_altura_da_horizontal():
    e = np.array([[[0.0, 0.0], [0.0, -300.0]], [[-300.0, 0.0], [300.0, 0.0]]])
    cont = np.array([[[-51.0, 0.0], [-51.0, -300.0]], [[51.0, 0.0], [51.0, -300.0]],
                     [[-300.0, 51.0], [300.0, 51.0]], [[-300.0, -51.0], [300.0, -51.0]]])
    geo = SimpleNamespace(eixos=e, contorno=cont, dono=np.array([0, 0, 1, 1]), barras=[1, 2])
    v = SimpleNamespace(id="d:1", geo=geo, cx=0.0, cy=0.0, escala=10.0, circulo=350.0)
    cs = DT._cadeias(v, {7: ([1, 2], (0.0, 0.0))})
    assert {(c["tipo"], c["texto"]) for c in cs} == {("h", "102"), ("v", "102")}
    assert all("base" in c and "pa" in c for c in cs)
