"""Rodada 11 de tempo (23/dez): a conferência de equilíbrio depois de cada rodada (nucleo/equilibrio) guarda os eixos
das barras na malha (a geometria do molde é a mesma em todas as combinações; eram 30 mil barras varridas por
combinação no andaime grande, ~6 s no F5 de 132 combinações). Mesmo ΣF, bit a bit, que sem o guardado; outra
malha (outro nº de nós/barras) calcula de novo."""
import numpy as np

from nucleo import equilibrio as EQ
from nucleo.opensees import eixos_lote
from nucleo.sap.mastan import montar_mastan
from testes import modelos_grandes as MG


def _cargas_antes(mod):
    geo, F, w = EQ._geometria(mod)
    x, y, z, L = eixos_lote(geo)
    fb = (w[:, :1] * x + w[:, 1:2] * y + w[:, 2:3] * z) * L[:, None]
    return F.sum(axis=0) + fb.sum(axis=0), float(np.abs(F).sum() + np.abs(fb).sum())


def test_eixos_guardados_e_mesmo_resultado():
    m = MG.andaime_grande(3, 1, 2, 3)
    for c in m.combos:
        mod, _ = montar_mastan(m, c)
        for _ in range(2):                                   # 1ª calcula e guarda; 2ª do guardado
            F, esc = EQ.cargas(mod)
            Fa, esca = _cargas_antes(mod)
            assert F.tobytes() == Fa.tobytes() and esc == esca
        assert "_eixos_equilibrio" in vars(mod)
        menor, _ = montar_mastan(MG.andaime_grande(2, 1, 1, 1), next(iter(m.combos)))
        menor.__dict__["_eixos_equilibrio"] = vars(mod)["_eixos_equilibrio"]   # guardado de outra malha: não vale
        assert EQ.cargas(menor)[0].tobytes() == _cargas_antes(menor)[0].tobytes()
