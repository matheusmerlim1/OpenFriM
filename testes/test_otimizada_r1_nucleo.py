"""Análise otimizada r1 — núcleo (pedidos de 29/dez): a maior tensão em cada variante, as séries dos gráficos na
ordem da faixa (razão, razão por norma, tensão, deslocamento, reação, eficiência) e a troca de família de perfil
(W → tubo quadrado, circular…: os perfis das famílias marcadas juntos, pela massa por metro)."""
import pytest

from nucleo.otimizacao import familias as FM
from nucleo.otimizacao import grafico as G
from nucleo.otimizacao import rodar as R
from nucleo.otimizacao import variaveis as V
from testes.test_otimizacao_nucleo import BANZO, H0, NORMAS, trelica_pequena


@pytest.fixture(scope="module")
def rodadas(tmp_path_factory):
    p = trelica_pequena(tmp_path_factory.mktemp("r1"))
    vs = V.descobrir(p.sap)
    val = {H0: [400.0, 600.0, 800.0], BANZO: ["Pipe40STD", "Pipe50STD"]}
    return p, vs, val, R.rodar_todas(p, vs, val, NORMAS, 0.8, "interno")


def test_tensao_maxima_por_variante(rodadas):
    _, _, _, res = rodadas
    assert all(r["tensao"] and r["tensao"] > 0 for r in res)
    t = {(r["valores"][H0], r["valores"][BANZO]): r["tensao"] for r in res}
    assert t[(400.0, "Pipe40STD")] > t[(600.0, "Pipe40STD")] > t[(800.0, "Pipe40STD")]   # mais alta, menos tensão
    assert t[(600.0, "Pipe50STD")] < t[(600.0, "Pipe40STD")]                               # banzo maior, menos


def test_series_na_ordem_da_faixa(rodadas):
    _, _, val, res = rodadas
    s = G.serie(res, "razao", NORMAS, val)
    assert s["x"] == ["400 · Pipe40STD", "400 · Pipe50STD", "600 · Pipe40STD", "600 · Pipe50STD",
                      "800 · Pipe40STD", "800 · Pipe50STD"]
    assert s["fator"] and [res[i]["razao_max"] for i in s["idx"]] == s["linhas"][0][1]
    assert G.serie(res, "normas", NORMAS, val)["linhas"][0][0] == "AISC 360-16"
    t = G.serie(res, "tensao", NORMAS, val, fator_un=1e-3)                  # MPa → GPa (conversão da janela)
    assert not t["fator"] and t["linhas"][0][1][0] == pytest.approx(res[t["idx"][0]]["tensao"] * 1e-3)
    e = G.serie(res, "eficiencia", NORMAS, val)["linhas"][0][1]
    r0 = res[G.ordem(res, val)[0]]
    assert e[0] == pytest.approx(r0["razao_max"] / (r0["massa"] / 1000))
    for modo in ("desloc", "reacao"):
        assert all(y and y > 0 for y in G.serie(res, modo, NORMAS, val)["linhas"][0][1])
    so_um = {BANZO: ["Pipe40STD", "Pipe50STD"]}
    assert G.rotulo(res[0], so_um) == "Pipe50STD"                          # o nome do perfil no eixo
    with pytest.raises(ValueError):
        G.serie(res, "massa_razao", NORMAS, val)


def test_variante_com_erro_fica_sem_ponto():
    res = [{"nome": "Atual", "valores": {}, "razao_max": 0.5, "massa": 100.0, "tensao": 50.0},
           {"nome": "V1", "valores": {}, "erro": "ValueError: x", "razao_max": None, "massa": None}]
    s = G.serie(res, "tensao")
    assert s["linhas"][0][1] == [50.0, None] and s["x"] == ["Atual", "V1"]


def test_familias_juntas_pela_massa():
    assert FM.familia_de("W250X38.5") == "W (AISC)" and FM.familia_de("SHS 50x3") == "param:SHS"
    assert FM.familia_de("PERFIL_DO_MODELO_XYZ") is None
    tipos = {f["chave"]: f["tipo"] for f in FM.disponiveis()}
    assert tipos["W (AISC)"] == "I" and tipos["param:SHS"] == "quadrado" and tipos["param:TUBO"] == "circular"
    assert tipos["param:RHS"] == "retangular" and tipos["param:L"] == "L" and tipos["U (Gerdau)"] == "C"
    so_w = FM.vizinhos("W250X38.5", ["W (AISC)"], 2, 2)
    assert so_w[2] == "W250X38.5" and len(so_w) == 5
    mix = FM.vizinhos("W250X38.5", ["W (AISC)", "param:SHS"], 3, 3)
    assert mix[3] == "W250X38.5" and len(mix) == 7
    tubos = FM.vizinhos("W250X38.5", ["param:SHS"], 3, 3)            # só tubos: o W entra como referência
    assert tubos[-1] == "W250X38.5" and all(n.startswith("SHS") for n in tubos[:-1])
    from nucleo import trelica_perfis as TP
    areas = [TP.secao_dict(None, n, "A36")["Area"] if TP.parametrico(n) else None for n in tubos[:-1]]
    assert areas == sorted(areas)                                     # pela massa por metro
    assert "W (AISC)" in FM.texto(["W (AISC)", "param:SHS"])


def test_trocar_de_familia_no_modelo(tmp_path):
    p = trelica_pequena(tmp_path, viga=True)
    vs = V.descobrir(p.sap)
    c = V.copiar(p.sap)
    V.aplicar(c, vs, {"secao:W200X26.6": "SHS 100x5"})
    sec = next(b["secao"] for b in c.barras.values() if b["secao"].startswith("SHS"))
    assert c.secoes[sec]["Material"] == p.sap.secoes["W200X26.6"]["Material"]
