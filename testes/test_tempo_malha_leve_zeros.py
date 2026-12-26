"""Tempo r43 (memória): a malha leve de cada combinação guarda os arrays só de zeros (recalques, temperatura, Δw,
cargas nodais) como uma vista de um zero (nucleo/sap/malha_leve.compacto, 0 bytes) — no galpão de 14 mil nós eram
~1,5 MB por combinação. Os resultados (1ª ordem interna, verificação) saem iguais em repr aos de antes."""
import numpy as np
import pytest

from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from nucleo.sap import malha_leve as ML
from testes.modelos_galpao import galpao


def test_compacto_so_zero_positivo():
    a = np.zeros((5, 6))
    c = ML.compacto(a)
    assert c.shape == a.shape and c.dtype == a.dtype and c.nbytes == a.nbytes and c.strides == (0, 0)
    assert not c.flags.writeable and np.array_equal(c, a)
    with pytest.raises(ValueError):
        c[0, 0] = 1.0
    assert c.reshape(-1).shape == (30,) and c.tolist() == a.tolist()
    b = np.zeros(4)
    b[2] = -0.0                                             # o sinal do zero importa: fica como está
    assert ML.compacto(b) is b
    d = np.array([0.0, 1.0])
    assert ML.compacto(d) is d
    e = np.zeros((0, 3))
    assert ML.compacto(e) is e
    i = np.zeros(3, int)
    assert ML.compacto(i) is i


def _rodar(tmp_path, nome, sem):
    p = Projeto.abrir(escrever_s2k(galpao(3, 6, n_combos=6, n_strength=6), tmp_path / f"{nome}.$2k"))
    combos = list(p.sap.combos)
    p.rodar_varias(combos, "1a", "interno")
    leves = [p._malhas[c][0] for c in combos]
    res = p.verificar_aisc("1a", motor="interno")
    out = {c: repr([(s.desloc.tolist(), s.reacoes.tolist(), s.esforcos.tolist()) for s in p.rodadas[(c, "1a")].passos])
           for c in combos}
    return out, repr(res), leves


def test_resultados_iguais_aos_sem_compactar(tmp_path, monkeypatch):
    novo, vnovo, leves = _rodar(tmp_path, "a", False)
    assert any(isinstance(m, ML.MalhaLeve) and m.pres.strides == (0, 0) for m in leves)   # houve zeros compactados
    monkeypatch.setattr(ML, "compacto", lambda a: a)
    antes, vantes, leves2 = _rodar(tmp_path, "b", True)
    assert all(m.pres.strides != (0, 0) for m in leves2 if isinstance(m, ML.MalhaLeve))
    assert novo == antes and vnovo == vantes
