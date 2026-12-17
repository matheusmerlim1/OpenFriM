"""Script Tcl do OpenSees mais rápido (17/dez): _liberada com math.isinf dá o mesmo que com np.isinf e o script de um
modelo com rótulas sai igual ao gerado com o teste antigo."""
from __future__ import annotations

import itertools

import numpy as np

from nucleo import opensees as O
from nucleo.modelo import Ligacao
from nucleo.sap.mastan import montar_mastan
from testes.modelos_grandes import andaime_grande


class _B:
    def __init__(self, li, lj):
        self.lig_i, self.lig_j = li, lj


def _antiga(b):
    return not all(np.isinf(x) for x in (b.lig_i.kz, b.lig_i.ky, b.lig_j.kz, b.lig_j.ky))


def test_liberada_igual_ao_np_isinf():
    vals = (0.0, np.inf, float("inf"), 1e9, np.float64(np.inf), -np.inf)
    for a, b, c, d in itertools.product(vals, repeat=4):
        br = _B(Ligacao(kz=a, ky=b), Ligacao(kz=c, ky=d))
        assert O._liberada(br) == _antiga(br)


def test_tcl_igual_com_o_teste_antigo(tmp_path, monkeypatch):
    m = andaime_grande(3, 1, 2, n_combos=1, rotulas=True)
    mod, _ = montar_mastan(m, "C1")
    novo = O.tcl(mod, "1a", tmp_path / "x.out")
    monkeypatch.setattr(O, "_liberada", _antiga)
    assert novo == O.tcl(mod, "1a", tmp_path / "x.out")
    assert "-releasez" in novo
