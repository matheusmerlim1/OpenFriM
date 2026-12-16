"""Cargas e combinações da EN 12811-1:2003 no andaime (pedido de 16/dez): Tabela 3, Figura 6, eqs. (6) e (7),
carga de plataforma nas travessas (uniforme, gaiola, área parcial q2), carga horizontal de trabalho, vento com faixa
nominal, item içado, guarda-corpo, imperfeição, combinações ENU/ENK e verificação das abraçadeiras em 2ª ordem."""
import math

import numpy as np
import pytest

from nucleo import en12811_cargas as C
from nucleo import en12811_combos as EC
from nucleo import en12811_dados as D
from nucleo import en12811_geo as G
from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto

RET = [(0, 0, 0), (7500, 0, 0), (7500, 1200, 0), (0, 1200, 0)]


def _andaime(ret=RET, **par):
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    for k in range(4):
        S.nova_linha(e, ret[k], ret[(k + 1) % 4])
    t = T3.nova(m, "andaime", [e["linhas"][0]["id"]], altura=4000.0, **{"afastados": False, **par})
    return m, t


def _resultante(m, nome, eixo=2):
    p = m.padroes[nome]
    tot = sum(F[eixo] for _, F in p.nos)
    tot += sum(c.direcao[eixo] * sum((b - a) * (qa + qb) / 2 for a, b, qa, qb in c.trechos) for c in p.barras)
    tot += sum(c.direcao[eixo] * c.P for c in p.pontos)
    return tot / 1e3                                                          # kN


def test_tabela3_figura6_e_equacoes_6_e_7():
    assert [D.TABELA3[k]["q1"] for k in range(1, 7)] == [0.75, 1.5, 2.0, 3.0, 4.5, 6.0]
    assert [D.TABELA3[k]["F1"] for k in range(1, 7)] == [1.5, 1.5, 1.5, 3.0, 3.0, 3.0]
    assert all(D.TABELA3[k]["F2"] == 1.0 for k in range(1, 7))
    assert [D.TABELA3[k]["q2"] for k in (4, 5, 6)] == [5.0, 7.5, 10.0]
    assert [D.TABELA3[k]["ap"] for k in (4, 5, 6)] == [0.4, 0.4, 0.5]
    assert D.dados_classe(1)["plataforma"]["q1"] == 1.5                       # 6.2.2.1: classe 1 → plataforma classe 2
    assert [D.FORA_DE_SERVICO[k] for k in range(1, 7)] == [0, 0.25, 0.25, 0.5, 0.5, 0.5]
    assert D.f1_estreita(4, 250) == 1.5 and D.f1_estreita(4, 400) == pytest.approx(2.4)
    assert D.horizontal_trabalho(3.0, 3.0) == 0.3 and D.horizontal_trabalho(6.0, 4.0) == pytest.approx(0.6)
    assert D.cs_normal(0.05) == 1.0 and D.cs_normal(1.0) == pytest.approx(0.25)
    assert D.cs_normal(0.55) == pytest.approx(0.625)
    assert D.tan_psi(41.9, 38.0, 150.0) == pytest.approx(3.9 / 150)
    assert D.tan_psi(41.9, 41.5, 150.0) == 0.01                              # nunca menor que 0,01
    assert D.tan_psi_n(0.02, 4) == pytest.approx(math.sqrt(0.75) * 0.02)       # eq. (7) com raiz
    assert D.tan_psi_n(0.02, 2) == 0.02
    assert D.q_vento_maximo(1.0, 0.7) == pytest.approx(0.7)
    with pytest.raises(ValueError):
        D.q_vento_maximo(1.0, 0.6)
    assert D.LIMITES_FLECHA["guarda_corpo"]["mm"] == 35 and D.LIMITES_FLECHA["tela"]["mm"] == 100
    assert D.LIMITES_FLECHA["plataforma"]["fracao_vao"] == 0.01 and D.LIMITES_FLECHA["plataforma_diferenca"]["mm"] == 25


@pytest.mark.parametrize("afastados", [False, True])
def test_geometria_e_carga_de_plataforma(afastados):
    m, t = _andaime(afastados=afastados)
    geo = G.geometria(m, t)
    assert geo["xu"] == [0, 2500, 5000, 7500] and geo["xv"] == [0, 1200] and geo["z"] == [0, 2000, 4000]
    assert [u for u, _ in G.travessas(geo, 2000)] == [0, 2500, 5000, 7500]
    assert len(G.nos_montantes(m, geo, 2000)) == 8
    tot = C.plataforma(m, geo, 2000, "EN_X", 3.0)
    assert tot == pytest.approx(3.0 * 7.5 * 1.2)
    assert _resultante(m, "EN_X") == pytest.approx(-3.0 * 7.5 * 1.2, rel=1e-6)   # tudo nas travessas
    trav = dict(G.travessas(geo, 2000))
    c_ponta = next(c for c in m.padroes["EN_X"].barras if c.barra in trav[0.0])
    c_meio = next(c for c in m.padroes["EN_X"].barras if c.barra in trav[2500.0])
    assert c_ponta.trechos[0][2] == pytest.approx(3e-3 * 1250) and c_meio.trechos[0][2] == pytest.approx(3e-3 * 2500)


def test_gaiola_6m2_e_area_parcial_q2():
    m, t = _andaime([(0, 0, 0), (6000, 0, 0), (6000, 4000, 0), (0, 4000, 0)], vao_c=2000.0, vao_l=2000.0)
    geo = G.geometria(m, t)
    assert G.gaiola(geo) and G.montante_central(geo) == (2000.0, 2000.0)
    u0, u1, v0, v1 = G.retangulo_gaiola(geo, 6.0)
    assert (u1 - u0) * (v1 - v0) == pytest.approx(6e6)
    tot = C.plataforma(m, geo, 2000, "EN_G", 0.75, (u0, u1, v0, v1), 3.0)
    assert tot == pytest.approx(0.75 * 24 + (3.0 - 0.75) * 6)                 # 6.2.2.6
    assert _resultante(m, "EN_G") == pytest.approx(-tot, rel=1e-6)
    r = G.retangulo_q2(geo, 0.5)                                              # Fig. 5d: √ap·l × √ap·w nos 4 vãos
    assert r == pytest.approx((2000 - 2000 * 0.5 ** 0.5, 2000 + 2000 * 0.5 ** 0.5, 2000 - 2000 * 0.5 ** 0.5,
                               2000 + 2000 * 0.5 ** 0.5))
    m2, t2 = _andaime()
    assert G.retangulo_q2(G.geometria(m2, t2), 0.4) == (2500 - 1000, 2500 + 1000, 0.0, 1200)   # Fig. 5c


def test_horizontal_vento_icamento_guarda_corpo_e_imperfeicao():
    m, t = _andaime()
    geo = G.geometria(m, t)
    tot, faltam = C.horizontal_trabalho(m, geo, 2000, "EN_H", 3.0, "U")
    assert faltam == 0 and tot == pytest.approx(3 * 0.3)                      # 2,5 % × 3 × 3 m² < 0,3 kN
    assert _resultante(m, "EN_H", 0) == pytest.approx(0.9)
    fs = C.barras_vento(m, t)
    tw = C.vento(m, geo, fs, [4000], "EN_V", "+V", 0.2, 0.8, 400)
    tubos = sum(0.8 * 1.3 * 0.2e-3 * 48.3 * float(np.linalg.norm(np.cross(
        (m.juntas[m.barras[f]["j"]] - m.juntas[m.barras[f]["i"]]), geo["V"]))) for f in fs) / 1e3
    faixa = 0.8 * 1.3 * 0.2e-3 * 400 * 7500 / 1e3                             # 400 mm × 7,5 m na face v = 0
    assert tw == pytest.approx(tubos + faixa) and _resultante(m, "EN_V", 1) == pytest.approx(tw)
    no = next(iter(m.juntas))
    ic = C.icamento(m, no, 10.0, True, True, geo)
    assert _resultante(m, ic["vertical"]) == pytest.approx(-12.0)              # +20 %
    assert _resultante(m, ic["horizontal"]["U"], 0) == pytest.approx(1.0)      # 10 %
    gc = C.protecao_lateral(m, geo, [t["barras"][-1]], [t["barras"][-1]])
    assert _resultante(m, gc["baixo"]) == pytest.approx(-1.25) and _resultante(m, gc["cima"]) == pytest.approx(0.3)
    assert "rodape" in gc
    C.plataforma(m, geo, 2000, "EN_Q", 2.0)
    pad, _ = C.imperfeicao(m, ["EN_Q", "DEAD"], "EN_IMP", geo["U"], 0.01)
    peso = sum(m.materiais["A36"]["gama"] * m.secoes[b["secao"]]["Area"] *
               np.linalg.norm(m.juntas[b["j"]] - m.juntas[b["i"]]) for b in m.barras.values()) / 1e3
    assert _resultante(m, "EN_IMP", 0) == pytest.approx(0.01 * (2.0 * 9.0 + peso), rel=1e-6)


def test_combinacoes_servico_fora_de_servico_e_fatores():
    m, t = _andaime()
    m.padroes["SC"] = M.Padrao("SC", 0.0, tipo="Live")
    antes = dict(m.padroes)
    r = EC.gerar(m, t, EC.Opcoes(classe=2, niveis=[1, 2], q50=0.6, fator_estatistico=0.7, cs_normal=0.7,
                                 servico=["SC"]))
    assert all(p in m.padroes for p in antes)                                 # nada do usuário apagado
    enu = {k: dict(v["casos"]) for k, v in m.combos.items() if k.startswith("ENU")}
    enk = {k: dict(v["casos"]) for k, v in m.combos.items() if k.startswith("ENK")}
    assert len(enu) == len(enk) and all(EC.eh_combo_en(k) for k in enu)
    assert all(v["aco"] is None for v in m.combos.values())                   # não mexe na verificação de aço
    for k, c in enu.items():
        assert all(f == pytest.approx(1.5 * enk[EC.gemea(k)][p]) for p, f in c.items())
    desc = {k: m.combos[k]["descricao"] for k in enu}
    serv = next(k for k, d in desc.items() if "serviço: q1 no nível 1" in d and "vento de serviço +V" in d)
    c = enk[EC.gemea(serv)]
    assert c["EN_Q1_N1"] == 1.0 and c["EN_Q1_N2"] == 0.5 and c["SC"] == 1.0 and c["EN_VSPV"] == 1.0
    assert c["EN_IMP_Q1_N1_V"] == 1.0 and c["EN_IMP_G_V"] == 1.0 and c["DEAD"] == 1.0
    ht = next(k for k, d in desc.items() if "serviço: q1 no nível 2" in d and "horizontal de trabalho -U" in d)
    c = enk[EC.gemea(ht)]
    assert c["EN_H_N2_U"] == -1.0 and c["EN_H50_N1_U"] == -1.0 and c["EN_Q1_N1"] == 0.5   # topo: vizinho abaixo
    fora = next(k for k, d in desc.items() if d.endswith("25% de q1 no nível 1 + vento máximo +U"))
    c = enk[EC.gemea(fora)]
    assert c["EN_Q1_N1"] == 0.25 and c["EN_VMPU"] == 1.0 and "SC" not in c     # classe 2: 25 %
    assert any("sem carga de plataforma" in d and "vento máximo" in d for d in desc.values())
    assert not any(x in d for d in desc.values() for x in ("q2",))           # classe 2: sem q2
    assert any("0,7 × 0,6" in ln or "0.7 × 0.6" in ln for ln in r.memoria)
    n = len(m.combos)
    EC.gerar(m, t, EC.Opcoes(classe=1, niveis=[2]))                           # gerar de novo substitui
    assert len(m.combos) < n and "EN_Q1_N1" not in m.padroes
    assert not any("fora de serviço: " in m.combos[k]["descricao"] for k in m.combos)   # classe 1: 0 %


def test_erro_nao_muda_o_modelo():
    m, t = _andaime()
    EC.gerar(m, t, EC.Opcoes(niveis=[1]))
    pads, combos = set(m.padroes), set(m.combos)
    with pytest.raises(ValueError):
        EC.gerar(m, t, EC.Opcoes(niveis=[1], icamento={"no": 99999, "peso": 1.0}))
    assert set(m.padroes) == pads and set(m.combos) == combos


def test_abracadeiras_em_segunda_ordem_e_sem_en_igual_a_antes(tmp_path):
    from nucleo import abracadeiras as AB
    m, t = _andaime(afastados=True)
    M.definir_combinacao(m, "W", [("DEAD", 1.0)])
    EC.gerar(m, t, EC.Opcoes(classe=3, niveis=[2], q50=0.5))
    p = Projeto(tmp_path / "a.$2k", tmp_path / "t", m)
    base = AB.verificar(p, ["W"], motor="interno")
    assert EC.verificar_abracadeiras(p, ["W"], motor="interno")["abracadeiras"] == base["abracadeiras"]
    res = EC.verificar_abracadeiras(p, ["W", "ENU01", "ENK01"], motor="interno")
    assert ("ENU01", "2a") in p.rodadas and ("ENK01", "2a") not in p.rodadas   # a gêmea ENK sai
    assert set(res["combos"]) == {"ENU01", "W"} and res["avisos_en"]
    u = AB.verificar(p, ["ENU01"], gama_f=1.0, motor="interno", analise="2a")
    assert max(a["razao"] for a in res["abracadeiras"]) == pytest.approx(
        max(max(a["razao"] for a in u["abracadeiras"]), max(a["razao"] for a in base["abracadeiras"])))
    te = res["tubos_en"]                         # tubos da eq. (9) juntam as duas partes (erro do merge de 16/dez)
    assert set(te["combos"]) == {"ENU01", "W"}
    assert max(x["razao"] for x in te["tubos"]) == pytest.approx(
        max(max(x["razao"] for x in u["tubos_en"]["tubos"]), max(x["razao"] for x in base["tubos_en"]["tubos"])))


def test_toda_carga_tem_direcao_com_nome_do_sap2000_e_salva(tmp_path):
    """Erro de 16/dez: a imperfeição em −U virava direção (−1, 0, 0) e a aba Cargas do editor quebrava."""
    from nucleo.edicao.nos_barras import direcao_nome
    m, t = _andaime([(0, 0, 0), (5000, 3000, 0), (3800, 5000, 0), (-1200, 2000, 0)])     # andaime girado na planta
    EC.gerar(m, t, EC.Opcoes(niveis=[1, 2], q50=0.5, guarda_corpo=[t["barras"][-1]],
                             icamento={"no": next(iter(m.juntas)), "peso": 2.0, "horizontal": True}))
    for p in m.padroes.values():
        for c in p.barras + p.pontos:
            direcao_nome(c.direcao)
    p = Projeto(tmp_path / "a.$2k", tmp_path / "t", m)
    p.salvar(tmp_path / "b.$2k")
    m2 = Projeto.abrir(tmp_path / "b.$2k").sap
    assert {k for k in m2.combos if EC.eh_combo_en(k)} == {k for k in m.combos if EC.eh_combo_en(k)}
    for nome in ("EN_VMPV", "EN_IMP_G_U"):
        assert _resultante(m2, nome, 0) == pytest.approx(_resultante(m, nome, 0), rel=1e-6)
