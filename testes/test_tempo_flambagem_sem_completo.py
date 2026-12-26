"""Memória da flambagem de muitas combinações (rodada 37 de tempo): o Modelo completo de cada combinação (cópia da
malha com as cargas em objetos Python, ~33 MB por combinação no galpão sintético de 2 660 barras / 16 mil elementos)
ficava guardado em proj._completos e na malha leve depois da flambagem do interno — com 50 combinações e KL pela
flambagem global, +1,4 GB de pico (3,6 → 2,2 GB) e MemoryError num galpão real. Agora a flambagem usa um completo de
uso único: λ, modos e a verificação pela norma iguais bit a bit aos de antes (completo guardado), e proj.malha()
continua montando e guardando o completo para quem pedir depois."""
import numpy as np

from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _projeto(tmp_path, nome):
    d = tmp_path / nome
    d.mkdir()
    m = galpao(3, 6, n_combos=4, n_strength=4)
    m.verificacao = {"Norma": "NBR 8800 + NBR 14762", "KLGlobal": "Yes"}
    proj = Projeto.abrir(str(escrever_s2k(m, d / "g.$2k")), d / "trab")
    return proj, list(proj.sap.combos)[:4]


def _modos(proj, combos):
    out = []
    for c in combos:
        rod = proj.rodadas[(c, "flamb")]
        out.append([(lam, d.tobytes()) for lam, d in rod.modos])
    return out


def test_flambagem_nao_guarda_o_completo_e_da_o_mesmo(tmp_path):
    novo, combos = _projeto(tmp_path, "novo")
    velho, _ = _projeto(tmp_path, "velho")
    for c in combos:                                   # o de antes: o completo guardado antes da flambagem
        velho.malha(c)
    for p in (novo, velho):
        rods = p.rodar_varias(combos, "flamb", "interno")
        assert not [r for r in rods if isinstance(r, Exception)], rods
    assert not novo.__dict__.get("_completos")
    assert all(novo._entrada(c)[0]._modelo is None for c in combos)
    assert _modos(novo, combos) == _modos(velho, combos)
    vn = novo.verificar_aisc("1a", motor="interno")
    vv = velho.verificar_aisc("1a", motor="interno")
    assert repr(vn) == repr(vv) and vn
    mod, _ = novo.malha(combos[0])                     # quem pede o completo depois: montado e guardado
    assert novo.malha(combos[0])[0] is mod and novo._completos[combos[0]][1] is mod
    vel = velho.malha(combos[0])[0]
    assert np.array_equal(np.array([n.carga for n in mod.nos]), np.array([n.carga for n in vel.nos]))


def test_guardar_falso_devolve_o_guardado_se_houver(tmp_path):
    proj, combos = _projeto(tmp_path, "g")
    mod, _ = proj.malha(combos[0])
    assert proj.malha(combos[0], guardar=False)[0] is mod
    tmp, _ = proj.malha(combos[1], guardar=False)
    assert tmp is not proj.malha(combos[1])[0]
