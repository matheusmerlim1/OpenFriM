"""Tempo r44 (memória): as reações das rodadas guardadas só nos nós com reação (nucleo/reacoes_esparsas) — no galpão
galpao(20, 20) 40 de 14 058 linhas tinham valor (47 MB → 0,15 MB nas 70 combinações). Ler Resultados.reacoes devolve o
mesmo array de antes (repr igual), só de leitura; tabelas, verificação e pickle iguais."""
import copy
import pickle

import numpy as np
import pytest

from nucleo import flambagem_memoria as FM, reacoes_esparsas as RE
from nucleo.modelador import escrever_s2k
from nucleo.modelo import Resultados
from nucleo.projeto import Projeto, Rodada
from testes.modelos_galpao import galpao


def _esparso(n=40):
    a = np.zeros((n, 6))
    a[3] = [1.5, -2.0, 0.0, 0.0, 7.0, 0.0]
    a[10, 2] = -0.0                                       # o sinal do zero importa
    a[20, 5] = np.nan
    return a


def test_compactar_expandir_igual():
    a = _esparso()
    c = RE.compactar(a)
    assert type(c) is tuple and list(c[2]) == [3, 10, 20]
    b = RE.expandir(c)
    assert repr(b) == repr(a) and b.dtype == a.dtype and np.signbit(b[10, 2]) and not b.flags.writeable
    cheio = np.ones((40, 6))
    assert RE.compactar(cheio) is cheio                   # mais de 1/4 das linhas: fica cheio
    for x in (np.zeros((40, 6), int), np.zeros((4, 6)), np.zeros(40), None, [[0.0] * 6] * 40):
        assert RE.compactar(x) is x
    z = RE.compactar(np.zeros((40, 6)))
    assert len(z[2]) == 0 and repr(RE.expandir(z)) == repr(np.zeros((40, 6)))


def test_resultados_guardado_compacto():
    a = _esparso()
    r = Resultados("1a-elastica", 1.0, desloc=np.ones((40, 6)), reacoes=a.copy())
    assert r.reacoes is r.__dict__[RE.CHAVE]               # antes de guardar: o array como veio, gravável
    r.reacoes[0, 0] = 0.0
    Rodada("C", "1a", "interno", [r], 0.0)                 # a Rodada compacta
    assert type(r.__dict__[RE.CHAVE]) is tuple
    v = r.reacoes
    assert repr(v) == repr(a) and r.reacoes is v           # mesmo objeto enquanto alguém o segura
    with pytest.raises(ValueError):
        v[0, 0] = 1.0
    s = pickle.dumps(r)
    cheio = pickle.dumps(Resultados("1a-elastica", 1.0, desloc=np.ones((40, 6)), reacoes=a.copy()))
    assert len(s) < len(cheio) - a.nbytes / 2
    for o in (pickle.loads(s), copy.copy(r), copy.deepcopy(r)):
        assert repr(o.reacoes) == repr(a) and repr(o) == repr(r)
    r.reacoes = np.ones((40, 6))                           # atribuir: cheio de novo
    assert r.reacoes.flags.writeable and r.reacoes.sum() == 240
    r.reacoes = None
    assert r.reacoes is None


def test_pickle_antigo():
    """Resultados gravado antes (cache em disco: 'reacoes' no __dict__) continua legível."""
    r = Resultados.__new__(Resultados)
    r.__dict__.update(tipo="1a-elastica", fator_carga=1.0, desloc=None, reacoes=_esparso(), esforcos=None,
                      bimomento=None, escoou=None)
    assert repr(r.reacoes) == repr(_esparso())


def _rodar(tmp_path, nome):
    p = Projeto.abrir(escrever_s2k(galpao(3, 6, n_combos=6, n_strength=6), tmp_path / f"{nome}.$2k"))
    combos = list(p.sap.combos)
    p.rodar_varias(combos, "1a", "interno")
    res = p.verificar_aisc("1a", motor="interno")
    out = {c: repr([(s.desloc.tolist(), s.reacoes.tolist(), s.esforcos.tolist()) for s in p.rodadas[(c, "1a")].passos])
           for c in combos}
    tab = repr([p.reacoes(r) for r in p.rodadas.values()])
    guard = sum(RE.compactar(s.__dict__[RE.CHAVE]) is not s.__dict__[RE.CHAVE] or type(s.__dict__[RE.CHAVE]) is tuple
                for r in p.rodadas.values() for s in r.passos)
    return out, repr(res), tab, guard


def test_resultados_iguais_aos_sem_compactar(tmp_path, monkeypatch):
    novo = _rodar(tmp_path, "a")
    assert novo[3] > 0                                     # houve reações compactadas
    monkeypatch.setattr(RE, "compactar", lambda a: a)
    FM.limpar()            # r56: a flambagem do mesmo modelo viria da memória (as mesmas Rodadas, já compactadas)
    antes = _rodar(tmp_path, "b")
    assert antes[3] == 0 and novo[:3] == antes[:3]
