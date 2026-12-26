"""Achado na rodada 37 de tempo (usuário simulado andaime/iniciante): as figuras do relatório de OUTRA combinação usavam
o passo da barra de passos da tela (o da rodada mostrada). Rodada com menos passos: IndexError no desenho (16 figuras
"Deformada" do andaime saíam cinzas, "vista indisponível"); com mais passos: a figura mostrava um passo intermediário.
Agora a figura de outra rodada usa o passo em que ela abre (escolha_resultado.passo_inicial); a da rodada da tela,
o passo escolhido na barra, como antes."""
import copy
import sys

from interface.janela.escolha_resultado import passo_inicial
from nucleo import registro_erros as R
from testes.test_abracadeiras_vista import _verificado
from testes.test_simulacoes import app, j  # noqa: F401


def test_figura_de_outra_rodada_usa_o_passo_dela(j, tmp_path, monkeypatch):  # noqa: F811
    _verificado(j, tmp_path, "todas")
    an = j.cb_analise.currentData()
    outra, ro = "W", j.proj.rodadas[("W", an)]
    assert len(ro.passos) == 1
    tela = "W2"                                          # a mesma rodada com 3 passos, mostrada na tela
    rt = j.proj.rodadas[(tela, an)] = copy.copy(ro)
    rt.combo = tela
    monkeypatch.setitem(j.proj.sap.combos, tela, {"tipo": "Linear Add", "casos": [("W", 1.0)]})
    j.cb_combo.addItem(tela)
    p0 = copy.copy(rt.passos[-1])
    p0.desloc = rt.passos[-1].desloc * 0.0                # passo 0 da tela: nada deslocado
    rt.passos = [p0, p0, rt.passos[-1]]
    j.cb_combo.setCurrentText(tela)
    j._rodada_mudou()
    j.sl_passo.setValue(2)
    erros = []
    monkeypatch.setattr(R, "anotar", lambda origem, contexto="": erros.append((origem, contexto, repr(sys.exc_info()[1]))))
    vistos = []
    orig = type(j.proj).deslocamentos_sap

    def desl(self, rod, passo=-1):
        vistos.append((rod.combo, passo))
        return orig(self, rod, passo)
    monkeypatch.setattr(type(j.proj), "deslocamentos_sap", desl)
    j.imagem_analise(tmp_path / "outra.png", outra, "Deformada", (400, 300), camera="iso")
    assert not erros and vistos and all(v == (outra, 0) for v in vistos), (erros, vistos)
    vistos.clear()
    j.sl_passo.setValue(1)                               # a rodada da tela: o passo da barra, como antes
    j.imagem_analise(tmp_path / "tela.png", tela, "Deformada", (400, 300), camera="iso")
    assert not erros and vistos and all(v == (tela, 1) for v in vistos), (erros, vistos)
    assert j._passo_fig is None and j.sl_passo.value() == 1


def test_passo_inicial():
    class Rod:
        analise, passos = "1a", [0, 1, 2]
    assert passo_inicial(Rod()) == 2 and passo_inicial(None) == 0
