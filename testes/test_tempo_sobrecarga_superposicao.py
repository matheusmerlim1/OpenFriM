"""Rodada 29 de tempo — sobrecarga alternada sem resolver de novo os padrões vivos: quando as combinações foram
analisadas por superposição (nucleo.superposicao), a 1ª ordem de cada padrão de sobrecarga fica guardada na sessão
(com o mapa da malha das combinações) e a sobrecarga alternada usa essa solução em vez de rodar o padrão no motor
(galpão de 1 913 barras e 70 combinações: interno 0,21 → 0,01 s; OpenSees 0,5–0,8 → 0,01 s, uma análise a menos).
M3 da parcela viva igual ao do padrão analisado sozinho (interno: 1e-12 do maior valor, o arredondamento da
superposição; OpenSees: igual), verificação igual; Projeto.atualizar descarta o guardado."""
import numpy as np
import pytest

from nucleo import superposicao as S
from nucleo.modelador import escrever_s2k
from nucleo.projeto import Projeto
from testes.modelos_galpao import galpao


def _proj(tmp_path, nome):
    d = tmp_path / nome
    d.mkdir()
    return Projeto.abrir(str(escrever_s2k(galpao(3, 6, n_combos=20, n_strength=5), d / "g.$2k")), d / "trab")


def _verificar(tmp_path, nome, monkeypatch, guardado: bool):
    proj = _proj(tmp_path, nome)
    proj.rodar_varias(proj.combos, "1a", "interno")             # 7 padrões, 20 combinações: superposição
    rodou = []
    orig = Projeto.rodar
    monkeypatch.setattr(Projeto, "rodar", lambda self, c, *a, **k: (rodou.append(c), orig(self, c, *a, **k))[1])
    if not guardado:
        monkeypatch.setattr(S, "vivo_guardado", lambda *a, **k: None)
    res = proj.verificar_aisc("1a", motor="interno")
    monkeypatch.undo()
    return proj, res, rodou


def test_padrao_vivo_da_superposicao_e_verificacao_igual(tmp_path, monkeypatch):
    pa, ra, rodou_a = _verificar(tmp_path, "a", monkeypatch, True)
    pb, rb, rodou_b = _verificar(tmp_path, "b", monkeypatch, False)
    assert "SC" not in rodou_a and "SC" in rodou_b                # o padrão vivo não foi ao motor
    ua, ub = pa._vivos[("SC", "interno")], pb._vivos[("SC", "interno")]
    assert ua.frames == ub.frames and np.array_equal(ua.xs, ub.xs)
    assert np.abs(ua.M3 - ub.M3).max() <= 1e-12 * np.abs(ub.M3).max()
    assert ra.keys() == rb.keys()
    for f in ra:
        assert ra[f]["razao"] == pytest.approx(rb[f]["razao"], rel=1e-9, abs=1e-12), f
        assert (ra[f]["eq"], ra[f]["combo"], ra[f]["estacao"]) == (rb[f]["eq"], rb[f]["combo"], rb[f]["estacao"])


def test_atualizar_descarta_e_sem_superposicao_roda_como_antes(tmp_path, monkeypatch):
    proj = _proj(tmp_path, "c")
    proj.rodar_varias(proj.combos, "1a", "interno")
    assert list(next(iter(proj.__dict__["_sup_vivos"].values()))[2]) == ["SC"]     # só os vivos ficam guardados
    proj.atualizar()
    assert "_sup_vivos" not in proj.__dict__
    assert S.vivo_guardado(proj, "SC", "interno", "C1") is None
    proj.rodar_varias(proj.combos_aco(), "1a", "interno")      # 5 combinações, 7 padrões: sem superposição
    assert "_sup_vivos" not in proj.__dict__
    proj.verificar_aisc("1a", motor="interno")
    assert ("SC", "interno") in proj._vivos and ("SC", "1a") not in proj.rodadas
