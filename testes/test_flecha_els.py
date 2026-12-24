"""Flecha em serviço pela NBR 8800 Anexo C (20/dez): elemento = barras colineares entre apoios (não cada trecho),
combinações de serviço (geradas com fatores 1,0 e retiradas do modelo; ou as "Deflection" do modelo), limite da
Tabela C.1 e balanço com L = 2 × comprimento."""
from types import SimpleNamespace

import numpy as np
import pytest

from nucleo.memoria_calculo import flecha_els as FE
from testes.test_simulacoes import XZ, G_de, app, desenhar, distribuida, fixar, j, props  # noqa: F401


def _modelo(juntas, barras, apoios=(), links=None):
    return SimpleNamespace(juntas={k: np.array(p, float) for k, p in juntas.items()},
                           barras={f: {"i": i, "j": jj, "secao": "S"} for f, (i, jj) in barras.items()},
                           restricoes={k: (True,) * 3 + (False,) * 3 for k in apoios}, links=links or {})


def test_elemento_atravessa_no_de_trelica_e_para_no_apoio():
    # banzo 1-2-3-4-5 com diagonal chegando no nó 3; apoios em 1 e 5; continua além do 5 (balanço 5-6)
    m = _modelo({1: (0, 0, 0), 2: (500, 0, 0), 3: (1000, 0, 0), 4: (1500, 0, 0), 5: (2000, 0, 0), 6: (2500, 0, 0),
                 7: (500, 0, 500), 8: (0, 0, 2000)},
                {1: (1, 2), 2: (3, 2), 3: (3, 4), 4: (4, 5), 5: (5, 6), 6: (3, 7), 7: (1, 8)}, apoios=(1, 5))
    els = {tuple(f for f, _ in e["barras"]): e for e in FE.elementos(m)}
    vao = els[(1, 2, 3, 4)]
    assert vao["L"] == pytest.approx(2000) and vao["balanco"] is None and vao["tipo"] == "viga"
    assert [s for _, s in vao["barras"]] == [1, -1, 1, 1]                   # barra 2 desenhada ao contrário
    assert els[(5,)]["balanco"] == "j"
    assert els[(7,)]["tipo"] == "pilar"


def test_gerar_servico_fatores_1():
    pads = {"DEAD": SimpleNamespace(tipo="Dead", peso_proprio=1.0), "SC": SimpleNamespace(tipo="Live", peso_proprio=0),
            "VENTO": SimpleNamespace(tipo="Wind", peso_proprio=0)}
    g = FE.gerar_servico(pads)
    assert g == {"ELS-01": [("DEAD", 1.0), ("SC", 1.0)], "ELS-02": [("DEAD", 1.0), ("SC", 1.0), ("VENTO", 1.0)]}


def test_servico_segue_as_combinacoes_do_modelo():
    """20/dez: carga móvel em várias posições (um padrão por posição, uma combinação de projeto por posição) — o
    serviço não pode somar todas as posições; sai uma combinação ELS por combinação de projeto, fatores 1,0."""
    pads = {"DEAD": SimpleNamespace(tipo="Dead", peso_proprio=1.0)}
    pads.update({f"Q{k}": SimpleNamespace(tipo="Live", peso_proprio=0) for k in range(3)})
    combos = {f"ELU_Q{k}": {"tipo": "Linear Add", "casos": [("DEAD", 1.25), (f"Q{k}", 1.725)]} for k in range(3)}
    combos["ELU_Q0_bis"] = {"tipo": "Linear Add", "casos": [("DEAD", 1.0), ("Q0", 1.2)]}        # mesmo conjunto
    combos["ENV"] = {"tipo": "Envelope", "casos": [("ELU_Q0", 1.0), ("ELU_Q1", 1.0)]}           # de combinações: fora
    g = FE.gerar_servico(pads, combos)
    assert sorted(g.values()) == [[("DEAD", 1.0), (f"Q{k}", 1.0)] for k in range(3)]
    assert all(len(c) == 2 for c in g.values())                                 # nunca as 3 posições juntas


def test_viga_em_4_barras_flecha_do_vao_inteiro(j):
    L, q, n = 6000.0, 10.0, 4
    m = desenhar(j, XZ, [((k * L / n, 0), L / n, 0) for k in range(n)])
    fixar(j, [(0, 0, 0), (L, 0, 0)], "Garfo (U1 U2 U3 R1)")
    distribuida(j, "Q", [((k + 0.5) * L / n, 0, 0) for k in range(n)], q)
    j.editor.m.padroes["Q"].tipo = "Live"
    j.editor._editou()
    antes = dict(m.combos)
    rods, geradas = FE.rodadas_servico(j.proj)
    assert geradas and m.combos == antes and not any(c.startswith("ELS-") for c, _ in j.proj.rodadas)
    lin = FE.verificar(j.proj, rods)
    assert len(lin) == 1 and lin[0]["L"] == pytest.approx(L) and len(lin[0]["barras"]) == n
    s, E, gama = props(m)
    qt = q + s["Area"] * gama * sum(p.peso_proprio for p in m.padroes.values())     # todos com fator 1,0
    esperado = 5 * qt * L ** 4 / (384 * E * s["I33"]) + qt * L ** 2 / (8 * G_de(m) * s["AS2"])
    assert lin[0]["delta"] == pytest.approx(esperado, rel=5e-3)
    assert lin[0]["x"] == pytest.approx(L / 2, abs=L / n)
    assert lin[0]["adm"] == pytest.approx(L / 350) and lin[0]["limite"] == "L/350"
    lin2 = FE.verificar(j.proj, rods, {"viga": "viga_cobertura"})
    assert lin2[0]["adm"] == pytest.approx(L / 250)
    # combinação de serviço do próprio modelo ("Deflection", como no SAP2000): é a usada
    m.combos["SERV"] = {"tipo": "Linear Add", "aco": FE.SERVICO, "casos": [("Q", 1.0)]}
    rods, geradas = FE.rodadas_servico(j.proj)
    assert not geradas and list(rods) == ["SERV"]


def test_montante_e_diagonal_de_trelica_nao_sao_pilar():
    """20/dez: Tabela C.1 só para viga (≤ 30°) e pilar nascendo em apoio — montante (vertical sem apoio na base) e
    diagonal de treliça ficam fora (antes: montante de 600 mm verificado como pilar de galpão, H/300)."""
    import numpy as np
    m = SimpleNamespace(restricoes={1: (True,) * 6})
    def t(a, b, ia=1, ib=2):
        p0, p1 = np.array(a, float), np.array(b, float)
        return FE._tipo(m, (p1 - p0) / np.linalg.norm(p1 - p0), ia, ib, p0, p1)
    assert t((0, 0, 0), (0, 0, 5000)) == "pilar"                      # nasce no apoio 1
    assert t((0, 0, 5000), (0, 0, 5600), 3, 4) is None                # montante da treliça
    assert t((0, 0, 5000), (500, 0, 5600), 3, 4) is None              # diagonal ~50°
    assert t((0, 0, 5000), (6000, 0, 5000), 3, 4) == "viga"
    assert t((0, 0, 5000), (6000, 0, 6000), 3, 4) == "viga"           # cobertura inclinada ~9°


def test_viga_so_com_carga_direta():
    """20/dez: treliçamento sem carga própria não é viga da Tabela C.1; viga com carga no nó interno ou na barra é."""
    import numpy as np
    j = {1: (0, 0, 0), 2: (1000, 0, 0), 3: (2000, 0, 0), 4: (0, 500, 0), 5: (2000, 500, 0)}
    barras = {1: {"i": 1, "j": 2}, 2: {"i": 2, "j": 3}, 3: {"i": 4, "j": 5}}
    pad = SimpleNamespace(barras=[], pontos=[], nos=[(2, np.zeros(6))], areas=[])
    m = SimpleNamespace(juntas={k: np.array(v, float) for k, v in j.items()}, barras=barras, padroes={"Q": pad},
                        restricoes={1: (True,) * 6, 3: (True,) * 6, 4: (True,) * 6, 5: (True,) * 6}, links={})
    els = FE.elementos(m)
    assert [sorted(f for f, _ in e["barras"]) for e in els] == [[1, 2]]           # a 3 (sem carga) sai
    pad.nos = []
    assert len(FE.elementos(m)) == 2                                              # sem carga nenhuma: todas ficam
