"""Erros-31 (1b): a 2ª ordem e a flambagem com diafragma/corpo/casca (montagem barra a barra, solver_montagem)
montavam K e KG DENSAS sempre — memória n² (o erros-28 só tinha levado a 1ª ordem para a esparsa). Agora, acima de
GDL_ESPARSO e sem mola na ponta (solver_montagem.esparsa_2a), K pela mesma _montar_esparsa da 1ª ordem e KG em CSR
(LU esparsa na 2ª ordem; autovalores esparsos na flambagem). Resultados iguais aos da montagem densa (forçada aqui
subindo GDL_ESPARSO) a menos da fatoração: < 1e-8 com eixos globais; até ~1e-5 com o diafragma inclinado
(penalidade com teto Rayleigh, constraints_sap._kp — a mesma ordem da diferença para o SAP2000); os mesmos do SAP2000 (test_erro_constraints_terceiros:
o prédio tem 618 GDL e já vai pela esparsa)."""
from __future__ import annotations

import numpy as np
import pytest

from nucleo import solver_montagem as SM
from nucleo.conversor_sap import montar_mastan
from testes.bateria_sap_erros31 import modelo


def _mod(nome):
    mod, _ = montar_mastan(modelo(nome), "C1")
    return mod


@pytest.mark.parametrize("nome", ["diaf_degrau_auto", "corpo_parcial"])
def test_2a_ordem_esparsa_igual_densa(monkeypatch, nome):
    from nucleo.solver import resolver_2a_ordem
    vistas = []
    orig = SM._montar_csr
    monkeypatch.setattr(SM, "_montar_csr", lambda *a: vistas.append(1) or orig(*a))
    monkeypatch.setattr(SM, "GDL_ESPARSO", 10)
    r1 = resolver_2a_ordem(_mod(nome))
    assert vistas                                            # foi pela esparsa
    monkeypatch.setattr(SM, "GDL_ESPARSO", 10 ** 6)
    n = len(vistas)
    r0 = resolver_2a_ordem(_mod(nome))
    assert len(vistas) == n                                  # densa
    for a, b in ((r1.desloc, r0.desloc), (r1.reacoes, r0.reacoes), (r1.esforcos, r0.esforcos)):
        assert np.abs(a - b).max() <= 5e-5 * np.abs(b).max()


@pytest.mark.parametrize("nome", ["diaf", "corpo"])
def test_flambagem_esparsa_igual_densa(monkeypatch, nome):
    from nucleo.solver import flambagem_elastica
    vistas = []
    orig = SM._montar_csr
    monkeypatch.setattr(SM, "_montar_csr", lambda *a: vistas.append(1) or orig(*a))
    monkeypatch.setattr(SM, "GDL_ESPARSO", 10)
    l1, _ = flambagem_elastica(_mod(nome), 3)
    assert vistas
    monkeypatch.setattr(SM, "GDL_ESPARSO", 10 ** 6)
    l0, _ = flambagem_elastica(_mod(nome), 3)
    assert l1[:3] == pytest.approx(l0[:3], rel=1e-7)
