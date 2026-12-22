"""Regressão de QA da treliça (22/dez)."""
import warnings

import numpy as np

from nucleo import trelica_geo as TG


def test_pontas_fechadas_com_banzo_na_linha_sem_barra_de_comprimento_zero():
    """Bug: com ref_h "baixo"/"cima" o banzo cai sobre o ponto da linha e as pontas fechadas geravam um "banzo" de
    comprimento zero (a → a) — NaN na divisão por L em trelica3d._cortados (RuntimeWarning)."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        for ref in ("baixo", "cima", "centro"):
            segs = TG.trelica_linha((0, 0, 0), (6000, 0, 0), 2, 600.0, 600.0, pontas="ambas", ref_h=ref)
            assert all(np.linalg.norm(np.subtract(b, a)) > 1e-6 for a, b, _ in segs), ref
