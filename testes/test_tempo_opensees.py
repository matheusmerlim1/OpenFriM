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
    """Referência em numpy. Desde 18/dez só k = 0 é rótula: mola finita (1e9) vai no zeroLength (nucleo.opensees_molas);
    a antiga contava a mola como liberação e o -release saía 0 → ligação rígida."""
    return bool(np.any(np.array([b.lig_i.kz, b.lig_i.ky, b.lig_j.kz, b.lig_j.ky], float) == 0))


def test_liberada_igual_ao_np_isinf():
    vals = (0.0, np.inf, float("inf"), 1e9, np.float64(np.inf), -np.inf)
    for a, b, c, d in itertools.product(vals, repeat=4):
        br = _B(Ligacao(kz=a, ky=b), Ligacao(kz=c, ky=d))
        assert O._liberada(br) == _antiga(br)
    assert not O._liberada(_B(Ligacao(kz=1e9), Ligacao()))                  # mola não é rótula


def test_tcl_igual_com_o_teste_antigo(tmp_path, monkeypatch):
    m = andaime_grande(3, 1, 2, n_combos=1, rotulas=True)
    mod, _ = montar_mastan(m, "C1")
    novo = O.tcl(mod, "1a", tmp_path / "x.out")
    monkeypatch.setattr(O, "_liberada", _antiga)
    assert novo == O.tcl(mod, "1a", tmp_path / "x.out")
    assert "-releasez" in novo
