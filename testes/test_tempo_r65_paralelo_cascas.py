"""Tempo r65: quantas 2ª ordens do solver interno em paralelo num modelo com CASCAS. A estimativa por rodada
(paralelo.mb_por_rodada) era a dos pórticos (9 kB por GDL); os GDL dos nós de casca reservam 26 a 34 kB no SuperLU
(medido em perfis convertidos em cascas, 14 a 34 mil GDL) e a verificação em 2ª ordem rodava 4 LU de ~1 GB juntas
(pico de memória reservada 3,26 → 2,01 GB no modelo de 28 barras em cascas; razões iguais)."""
from nucleo import paralelo as PA
from nucleo import projeto_rodadas as PR
from nucleo import solver_montagem as SM
from testes.test_tempo_r53_casca import _limpar, _modelo, _rodar


def test_sem_cascas_igual_a_de_antes():
    for gdl in (0, 6000, 112000):
        assert PA.mb_por_rodada(gdl, "interno", "2a") == 50.0 + 0.009 * gdl
        assert PA.mb_por_rodada(gdl, "interno", "2a", 0) == 50.0 + 0.009 * gdl
        for m, a in (("interno", "1a"), ("opensees", "1a"), ("opensees", "2a"), ("pynite", "2a")):
            assert PA.mb_por_rodada(gdl, m, a, gdl) == PA.mb_por_rodada(gdl, m, a)   # só a 2ª ordem do interno


def test_gdl_de_casca_pesam_mais():
    gdl = 34404                                         # medido: 1 140 MB reservados por uma 2ª ordem
    assert PA.mb_por_rodada(gdl, "interno", "2a", gdl) > 1.15 * 1140
    assert PA.mb_por_rodada(gdl, "interno", "2a", gdl // 2) == 50.0 + 0.009 * (gdl - gdl // 2) + 0.040 * (gdl // 2)
    assert PA.mb_por_rodada(gdl, "interno", "2a", 10 * gdl) == PA.mb_por_rodada(gdl, "interno", "2a", gdl)


def test_rodar_varias_conta_os_nos_de_casca(tmp_path, monkeypatch):
    monkeypatch.setattr(SM, "GDL_ESPARSO", 60)
    pj, _ = _rodar(_modelo(), tmp_path / "a")
    pedidos = []
    monkeypatch.setattr(PA, "trabalhadores", lambda n, mb: pedidos.append(mb) or 1)
    monkeypatch.setattr(PR, "em_paralelo", lambda motor, analise: True)
    PR.rodar_varias(pj, pj.combos, "2a", "interno")
    geo = pj.malha_geo(pj.combos[0])
    gdl, gdl_c = 6 * len(geo.nos), 6 * len({n for c in geo.cascas for n in c["nos"]})
    assert 0 < gdl_c <= gdl
    assert pedidos == [PA.mb_por_rodada(gdl, "interno", "2a", gdl_c)]
    _limpar()
