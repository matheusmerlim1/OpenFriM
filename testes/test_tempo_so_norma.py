"""Rodada 41 de tempo — trocar só a norma não refaz as análises (nucleo.assinatura_analise): Projeto.atualizar
mantém malhas e rodadas (1ª ordem e flambagem do KL global) quando a edição foi só no que a verificação lê; a
verificação com a outra norma sai igual à de um projeto novo. Galpão de 2 538 barras, AISC 360-16 → NBR 8800: F6
seguinte 8,0 → 1,0 s. Qualquer mudança que a análise lê descarta tudo, como antes; a chave das rodadas do cache em
disco também ignora a norma."""
import numpy as np
import pytest

from nucleo import assinatura_analise as AA
from nucleo import cache_disco as CD
from nucleo import modelador as M
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _proj(tmp_path, nome, norma="AISC 360-16"):
    d = tmp_path / nome
    d.mkdir()
    m = galpao(3, 6, n_combos=5, n_strength=3)
    m.verificacao = {"Norma": norma, "KLGlobal": "Yes"}
    return Projeto.abrir(str(M.escrever_s2k(m, d / "g.$2k")), d / "trab")


def _sig(res):
    return {f: repr(r) for f, r in res.items()}


@pytest.mark.parametrize("norma", ["NBR 8800:2008", "AISC ASD 1989"])
def test_troca_de_norma_mantem_rodadas_e_resultado(tmp_path, norma):
    p = _proj(tmp_path, "a")
    p.verificar_aisc("1a", motor="interno")
    rods = dict(p.rodadas)
    assert any(k[1] == "flamb" for k in rods)
    p.sap.verificacao["Norma"] = norma
    p.sap.verificacao["Cm"] = "0.85"
    p.sap.preferencias_aco["Provision"] = "LRFD"
    p.atualizar()
    assert p.rodadas == rods and all(p.rodadas[k] is r for k, r in rods.items())
    novo = p.verificar_aisc("1a", motor="interno")
    assert all(p.rodadas[k] is r for k, r in rods.items())          # nada refeito
    q = _proj(tmp_path, "b", norma)
    q.sap.verificacao["Cm"] = "0.85"
    q.sap.preferencias_aco["Provision"] = "LRFD"
    assert _sig(novo) == _sig(q.verificar_aisc("1a", motor="interno"))
    p.sap.verificacao["Norma"] = "AISC 360-16"                       # e de volta: ainda as mesmas
    p.atualizar()
    assert all(p.rodadas[k] is r for k, r in rods.items())


def test_marca_verificar_aco_mantem(tmp_path):
    p = _proj(tmp_path, "a")
    p.rodar_varias(p.combos, "1a", "interno")
    rods = dict(p.rodadas)
    c = next(k for k, d in p.sap.combos.items() if not d.get("aco"))
    p.sap.combos[c]["aco"] = "Strength"
    p.atualizar()
    assert p.rodadas == rods


@pytest.mark.parametrize("mudar", ["no", "carga", "casos", "feixe", "nada"])
def test_outra_mudanca_descarta(tmp_path, mudar):
    p = _proj(tmp_path, "a")
    p.rodar_varias(p.combos, "1a", "interno")
    assert p.rodadas
    m = p.sap
    m.verificacao["Norma"] = "NBR 8800:2008"                        # junto com a norma, outra coisa
    if mudar == "no":
        j = next(iter(m.juntas))
        m.juntas[j] = m.juntas[j] + np.array([0.0, 0.0, 10.0])
    elif mudar == "carga":
        c = next(iter(m.combos))
        m.combos[c]["casos"] = [(n, 1.1 * f) for n, f in m.combos[c]["casos"]]
    elif mudar == "casos":
        m.combos.pop(next(iter(m.combos)))
    elif mudar == "feixe":
        m.verificacao["FeixeConjunto"] = "Não"
    else:
        m.verificacao["Norma"] = "AISC 360-16"                     # nada da norma mudou: atualizar de sempre
    p.atualizar()
    assert not p.rodadas and not p._malhas


def test_sem_resultados_nao_calcula_hash(tmp_path, monkeypatch):
    p = _proj(tmp_path, "a")
    feitas = []
    orig = AA.assinatura
    monkeypatch.setattr(AA, "assinatura", lambda m: (feitas.append(1), orig(m))[1])
    p.sap.verificacao["Norma"] = "NBR 8800:2008"
    p.atualizar()
    assert not feitas
    p.rodar_varias(p.combos, "1a", "interno")
    assert len(feitas) == 1                                          # a da 1ª malha
    j = next(iter(p.sap.juntas))
    p.sap.juntas[j] = p.sap.juntas[j] + 1.0
    p.atualizar()                                                    # geometria: sem hash (a norma não mudou)
    assert len(feitas) == 1 and not p.rodadas


def test_chave_das_rodadas_em_disco_sem_a_norma(tmp_path):
    p = _proj(tmp_path, "a")
    CD.ativar(p, tmp_path / "cache")
    try:
        ch = CD.chave_rodada(p, p.combos[0], "flamb", "interno")
        mod = CD.chave_modelo(p)
        p.sap.verificacao["Norma"] = "NBR 8800:2008"
        assert CD.chave_rodada(p, p.combos[0], "flamb", "interno") == ch
        assert CD.chave_modelo(p) != mod                             # a verificação guardada é outra
        p.sap.juntas[next(iter(p.sap.juntas))] += 1.0
        assert CD.chave_rodada(p, p.combos[0], "flamb", "interno") != ch
    finally:
        CD.desativar(p)
