"""Projeto.geometria guardada por malha (rodada 4 de tempo, 22/dez — nucleo/geometria_malha): igual à conta de
antes, cópia a cada chamada (mexer no que recebeu não estraga a guardada) e refeita quando a malha muda."""
import time

import numpy as np

from nucleo import geometria_malha as GM
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes import modelos_grandes as MG


def _igual(a, b):
    assert a.keys() == b.keys()
    for k in a:
        if isinstance(a[k], np.ndarray):
            assert np.array_equal(a[k], b[k]) and a[k].dtype == b[k].dtype
        else:
            assert a[k] == b[k]


def test_geometria_igual_copia_e_refeita(tmp_path):
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.portico_misto())
    for c in p.combos:
        g = p.geometria(c)
        _igual(g, GM._calcular(p, c))
        g["pontos"][:] = 0.0                                   # mexer na cópia
        g["secao"].append("X")
        g["juntas"].clear()
        _igual(p.geometria(c), GM._calcular(p, c))
    c = p.combos[0]
    n = M.adicionar_no(p.sap, 9000, 9000, 0)                   # modelo editado: atualizar → malha nova
    M.adicionar_barra(p.sap, n, 1, next(iter(p.sap.secoes)))
    p.atualizar()
    g = p.geometria(c)
    _igual(g, GM._calcular(p, c))
    assert n in g["juntas"]


def test_tempo_folgado(tmp_path):
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.andaime_grande(12, 4, 10, 2))
    c = p.combos[0]
    p.geometria(c)
    t0 = time.perf_counter()
    for _ in range(20):
        p.geometria(c)
    assert time.perf_counter() - t0 < 10.0          # medido: ~0,01 s as 20 (antes ~0,05 s cada)


def test_combinacoes_da_mesma_malha_dividem_a_conta(tmp_path, monkeypatch):
    """Rodada 6 (23/dez): combinações do mesmo molde (malha leve) fazem a conta uma vez; o resultado de cada uma é
    o de _calcular dela, e a malha nova (modelo editado) refaz."""
    p = Projeto(tmp_path / "m.$2k", tmp_path / "t", MG.andaime_grande(3, 1, 2, 4))
    contas = []
    orig = GM._calcular
    monkeypatch.setattr(GM, "_calcular", lambda pr, c: contas.append(c) or orig(pr, c))
    for c in p.combos:
        _igual(p.geometria(c), orig(p, c))
    moldes = {id(p.malha_geo(c)) for c in p.combos}
    assert len(contas) == len(moldes) < len(p.combos)
    p.atualizar()
    p.geometria(p.combos[0])
    assert len(contas) == len(moldes) + 1
