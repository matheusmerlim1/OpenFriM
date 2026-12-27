"""Tempo r51: solver_molas_ponta.tem (pode() do solver em lote, 1× por combinação) num laço só — andaime de 86 mil
elementos 32 → 9 ms por chamada. A resposta é a da forma de antes (dois any com geradores) em todos os casos: rígida,
rótula (0), mola finita, ∞ do numpy, NaN, negativo e mola de P/V2/V3/T."""
import math
from types import SimpleNamespace as NS

import numpy as np

from nucleo import solver_molas_ponta as MP
from nucleo.modelo import Ligacao
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG
from testes.cronometro import mais_rapida


def _antes(mod) -> bool:
    return any(0 < k < math.inf for b in mod.barras for lig in (b.lig_i, b.lig_j) for k in (lig.kz, lig.ky)) or \
        any(lig.molas_ptv for b in mod.barras for lig in (b.lig_i, b.lig_j))


def _mod(*ligs):
    rig = Ligacao()
    return NS(barras=[NS(lig_i=rig, lig_j=rig)] * 3 + [NS(lig_i=rig, lig_j=lig) for lig in ligs])


def test_mesma_resposta():
    casos = [(), (Ligacao(kz=0.0, ky=0.0),), (Ligacao(kz=1e6),), (Ligacao(ky=5.0),), (Ligacao(kz=np.inf, ky=np.inf),),
             (Ligacao(kz=float("nan")),), (Ligacao(kz=-1.0),), (Ligacao(kz=-np.inf),),
             (Ligacao(molas_ptv=((0, 1e3),)),),
             (Ligacao(kz=0.0), Ligacao(ky=np.float64(2.0))), (Ligacao(kz=np.float64(0.0)),)]
    for ligs in casos:
        mod = _mod(*ligs)
        assert MP.tem(mod) is _antes(mod), ligs
    for rot in (False, True):
        m = MG.andaime_grande(3, 1, 2, 2, rotulas=rot)
        mod = montar_mastan(m, next(iter(m.combos)))[0]
        assert MP.tem(mod) is _antes(mod) is False


def test_mais_rapida():
    m = MG.andaime_grande(8, 3, 6, 2)
    mod = montar_mastan(m, next(iter(m.combos)))[0]
    mais_rapida(lambda: MP.tem(mod), lambda: _antes(mod), fator=0.7)
