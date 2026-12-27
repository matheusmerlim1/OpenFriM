"""Erros-28 (2): com diafragma/corpo rígido (mod.restricoes_lin) a 1ª ordem montava a K DENSA mesmo nos modelos
grandes (solver_montagem: esparsa = … and not restricoes_lin) — memória n² (um andaime com laje rígida não cabia).
Agora a penalidade vai também na K esparsa (areas.penalidade_esparsa, a mesma k·c·cᵀ do denso): resultados iguais
aos da montagem densa (aqui forçada abaixando GDL_ESPARSO) a menos de ~1e-7 relativo — fatoração diferente de uma
matriz com penalidade (fator 1e5: o erro da própria penalidade é ~1e-5). Modelos até 600 GDL continuam densos (bits
iguais); acima disso a diferença fica nessa ordem."""
from __future__ import annotations

import numpy as np
import pytest

from nucleo import modelador as MD
from testes.test_areas import _portico_duplo, _rodar


@pytest.mark.parametrize("tipo", ["diafragma", "corpo"])
def test_esparsa_igual_densa(monkeypatch, tipo):
    from nucleo import solver_montagem as SM
    m, _, topo = _portico_duplo()
    MD.definir_secao_area(m, "LAJE", tipo)
    MD.adicionar_area(m, topo, "LAJE")
    _, _, r0, _, _ = _rodar(m)                       # 48 GDL: densa
    vistas = []
    orig = SM._montar_esparsa

    def espia(*a, **k):
        K = orig(*a, **k)
        vistas.append(K)
        return K
    monkeypatch.setattr(SM, "GDL_ESPARSO", 10)
    monkeypatch.setattr(SM, "_montar_esparsa", espia)
    _, _, r1, _, _ = _rodar(m)
    assert vistas and not isinstance(vistas[-1], np.ndarray)       # passou pela esparsa
    esc = np.abs(r0.desloc).max()
    assert np.abs(r1.desloc - r0.desloc).max() <= 1e-6 * esc
    assert np.abs(r1.reacoes - r0.reacoes).max() <= 1e-6 * np.abs(r0.reacoes).max()
    assert np.abs(r1.esforcos - r0.esforcos).max() <= 1e-6 * np.abs(r0.esforcos).max()
