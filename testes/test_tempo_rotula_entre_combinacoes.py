"""Rodada 38 de tempo: a correção da carga uniforme em barra rotulada (nucleo/opensees_rotula) guarda as contas ENTRE
chamadas — Δf por chave (mesma barra, mesmas propriedades, mesma carga) e o comprimento/Tᵀ por geometria da barra.

Na análise do andaime (40 combinações de 2ª ordem no OpenSees, em threads) o Python de cada combinação segura o GIL e
as combinações repetem as mesmas barras com as mesmas cargas: a correção caiu de ~13 para ~3 ms por combinação
(56 combinações do andaime: 2,4 → 1,8 s; resultados de todos os passos iguais bit a bit). O resultado de cada chamada
tem de ser o de antes, número a número, com o guardado cheio, vazio ou esvaziado no meio."""
from __future__ import annotations

import numpy as np
import pytest

from nucleo import modelos_prontos as MP
from nucleo import opensees_rotula as R
from nucleo import solver as S
from nucleo.edicao.exportar_sap import escrever_s2k
from nucleo.projeto import Projeto
from nucleo.sap.mastan import montar_mastan
from testes.test_tempo_rotula_correcao import _antiga


@pytest.fixture(scope="module")
def modelos(tmp_path_factory):
    p = tmp_path_factory.mktemp("rot38")
    proj = Projeto.abrir(escrever_s2k(MP.gerar("plataforma"), p / "p.$2k"), p / "t")
    return [montar_mastan(proj.sap, c)[0] for c in list(proj.sap.combos)[:4]]


def _igual(a, b):
    return a is not None and b is not None and np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])


def test_igual_a_de_antes_e_sem_refazer_contas(modelos, monkeypatch):
    R._DF.clear()
    R._T.clear()
    refs = [_antiga(mod) for mod in modelos]
    for mod, ref in zip(modelos, refs):
        assert _igual(R.correcao(mod), ref)
    n = []
    orig = S._condensa
    monkeypatch.setattr(S, "_condensa", lambda *a: (n.append(1), orig(*a))[1])
    for mod, ref in zip(modelos, refs):                     # 2ª vez: tudo guardado, nenhuma condensação
        assert _igual(R.correcao(mod), ref)
    assert not n


def test_guardado_esvaziado_no_meio_da_o_mesmo(modelos, monkeypatch):
    monkeypatch.setattr(R, "MAX_GUARDADOS", 3)
    R._DF.clear()
    R._T.clear()
    for mod in modelos:
        assert _igual(R.correcao(mod), _antiga(mod))
        assert len(R._DF) <= 3 and len(R._T) <= 3
    R._DF.clear()
    R._T.clear()
