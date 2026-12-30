"""Memória da 2ª ordem de muitas combinações (rodada 66 de tempo): Projeto.rodar guardava o Modelo completo de cada
combinação (cópia da malha com as cargas, ~7,7 MB por combinação no galpão de 2 122 barras) em proj._completos e na
malha leve — a flambagem do interno já não guardava (r37). Galpão a.$2k, 2ª ordem do OpenSees nas 72 combinações:
memória comprometida ao fim 1 244 → 773 MB, deslocamentos iguais (o mesmo hash). Aqui: 2ª ordem (interno e OpenSees)
sem o completo guardado dá passos iguais bit a bit aos de antes (completo guardado antes de rodar), e proj.malha()
continua montando e guardando o completo para quem pedir depois."""
import numpy as np
import pytest

from nucleo import opensees as O
from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _projeto(tmp_path, nome):
    d = tmp_path / nome
    d.mkdir()
    m = galpao(2, 3, n_combos=3, n_strength=3)
    proj = Projeto.abrir(str(escrever_s2k(m, d / "g.$2k")), d / "trab")
    return proj, list(proj.sap.combos)[:3]


def _passos(proj, combos, analise):
    out = []
    for c in combos:
        for r in proj.rodadas[(c, analise)].passos:
            out.append((r.fator_carga, r.desloc.tobytes(), r.esforcos.tobytes()))
    return out


@pytest.mark.parametrize("motor", ["interno", "opensees"])
def test_2a_nao_guarda_o_completo_e_da_o_mesmo(tmp_path, motor):
    if motor == "opensees" and not O.OPENSEES.exists():
        pytest.skip("OpenSees não instalado")
    novo, combos = _projeto(tmp_path, "novo")
    velho, _ = _projeto(tmp_path, "velho")
    for c in combos:                                   # o de antes: o completo guardado antes da 2ª ordem
        velho.malha(c)
    for p in (novo, velho):
        rods = p.rodar_varias(combos, "2a", motor)
        assert not [r for r in rods if isinstance(r, Exception)], rods
    assert not novo.__dict__.get("_completos")
    assert all(novo._entrada(c)[0]._modelo is None for c in combos)
    assert _passos(novo, combos, "2a") == _passos(velho, combos, "2a")
    mod, _ = novo.malha(combos[0])                     # quem pede o completo depois: montado e guardado
    assert novo.malha(combos[0])[0] is mod and novo._completos[combos[0]][1] is mod
    vel = velho.malha(combos[0])[0]
    assert np.array_equal(np.array([n.carga for n in mod.nos]), np.array([n.carga for n in vel.nos]))
