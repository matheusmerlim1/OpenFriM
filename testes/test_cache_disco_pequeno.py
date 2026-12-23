"""Rodada 14 de tempo (23/dez): no modelo pequeno ler as rodadas do disco custava mais que refazê-las (o 1º acesso a
cada .pkl novo, ~10 ms, passa do tempo da 1ª ordem do solver interno). A 1ª ordem do interno com menos de
cache_disco.PEQUENO_BARRAS barras (sem áreas) não vai ao disco: a verificação guardada continua valendo e as rodadas
que ela usou são refeitas (os mesmos números, bit a bit). E a verificação guarda só as rodadas que usou (as das suas
combinações e as que ela mesma criou), não todas as que estavam na tela."""
import copy

import numpy as np

from nucleo import cache_disco as CD
from nucleo import modelador as M
from nucleo import projeto as PJ
from nucleo.projeto import Projeto
from testes.test_diagnostico import _balanco

ARGS = dict(analise="1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])


def _contar(monkeypatch, alvo, nome):
    n = []
    orig = getattr(alvo, nome)
    monkeypatch.setattr(alvo, nome, lambda *a, **k: (n.append(1), orig(*a, **k))[1])
    return n


def _reaberto(p, tmp_path):
    q = Projeto(p.arquivo, tmp_path / "trab", copy.deepcopy(p.sap))
    CD.ativar(q, tmp_path / "cache")
    return q


def test_primeira_ordem_pequena_nao_vai_ao_disco_e_a_verificacao_continua_guardada(tmp_path, monkeypatch):
    p = _balanco(tmp_path)
    CD.ativar(p, tmp_path / "cache")
    assert CD.barata(p, "1a", "interno") and not CD.barata(p, "2a", "interno") and not CD.barata(p, "1a", "opensees")
    a1 = p.verificar_aisc(**ARGS)
    r1 = p.rodadas[("C1", "1a")]
    assert not list((tmp_path / "cache").rglob("rodadas/*.pkl"))            # só a verificação foi gravada
    q = _reaberto(p, tmp_path)
    n = _contar(monkeypatch, PJ, "verificar_modelo")
    a2 = q.verificar_aisc(**ARGS)
    r2 = q.rodadas[("C1", "1a")]
    assert not n and a2 == a1 and CD.uso(q) == {"verificacao": 1}          # a norma veio do disco, a rodada refeita
    assert r2.final.desloc.tobytes() == r1.final.desloc.tobytes()
    assert np.asarray(r2.final.esforcos).tobytes() == np.asarray(r1.final.esforcos).tobytes()


def test_modelo_grande_ou_outra_analise_continua_no_disco(tmp_path, monkeypatch):
    p = _balanco(tmp_path)
    CD.ativar(p, tmp_path / "cache")
    p.rodar("C1", "2a", "interno")
    assert len(list((tmp_path / "cache").rglob("rodadas/*.pkl"))) == 1
    monkeypatch.setattr(CD, "PEQUENO_BARRAS", 1)                            # "grande": 1 barra já passa do limite
    p.rodar("C1", "1a", "interno")
    assert len(list((tmp_path / "cache").rglob("rodadas/*.pkl"))) == 2


def test_verificacao_guarda_so_as_rodadas_que_usou(tmp_path, monkeypatch):
    monkeypatch.setattr(CD, "PEQUENO_BARRAS", 0)
    p = _balanco(tmp_path)
    M.definir_combinacao(p.sap, "C2", [("CARGA", 2.0)])
    CD.ativar(p, tmp_path / "cache")
    p.rodar("C2", "1a", "interno")                                         # na tela antes, fora da verificação
    a1 = p.verificar_aisc(**ARGS)
    q = _reaberto(p, tmp_path)
    e = _contar(monkeypatch, Projeto, "_executar")
    assert q.verificar_aisc(**ARGS) == a1 and not e
    assert ("C1", "1a") in q.rodadas and ("C2", "1a") not in q.rodadas     # = refazer a verificação nesta sessão
    assert CD.uso(q) == {"verificacao": 1, "rodadas": 1}
