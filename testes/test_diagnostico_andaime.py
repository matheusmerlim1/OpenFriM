"""Diagnóstico de ANDAIME (pedido de 18/dez: "sugestões acionáveis para andaime — +tubo no feixe, abraçadeira de
segurança, mudar apoio/carga…", nucleo.diagnostico_andaime e nucleo.diagnostico_apoios): cada sugestão diz o que
mudar e onde (ferramenta/feature e campo), com a estimativa conferida aqui contra a conta independente, e pede para
rodar de novo. Andaimes gerados pela ferramenta Andaime (nucleo.trelica3d) e modelos pequenos montados no teste."""
import numpy as np
import pytest

from nucleo import abracadeiras as AB
from nucleo import diagnostico as D
from nucleo import diagnostico_andaime as DA
from nucleo import diagnostico_apoios as DP
from nucleo import diagnostico_texto as T
from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.projeto import Projeto
from nucleo.sap.modelo_sap import CargaPonto


def _andaime(tmp_path, H=3000.0, V=-12000.0, ponto=6000.0, nivel=2000.0, vao_c=3000.0, diagonais="zigue"):
    """Andaime 3 × 1,5 m × 4 m da ferramenta (tubos afastados + abraçadeiras), carga (H, 0, V) N em cada nó do topo e
    uma carga concentrada `ponto` (N, para baixo) no meio da longarina do nível de 2 m. -> (projeto, feature, barra
    da carga pontual, posição da carga ao longo da barra)."""
    m = M.novo_modelo()
    e = S.esboco_do_modelo(m)
    P = [(0, 0, 0), (3000, 0, 0), (3000, 1500, 0), (0, 1500, 0)]
    ids = [S.nova_linha(e, P[k], P[(k + 1) % 4])["id"] for k in range(4)]
    t = T3.nova(m, "andaime", ids[:1], altura=4000.0, nivel=nivel, vao_c=vao_c, vao_l=1500.0, diagonais=diagonais)
    m.padroes["LIVE"] = M.Padrao("LIVE", 0.0)
    for n, c in m.juntas.items():
        if abs(c[2] - 4000) < 1:
            M.carga_nodal(m, "LIVE", n, (H, 0, V, 0, 0, 0))
    fp, dist = None, None
    if ponto:
        for f in t["barras"]:
            pi, pj = (np.asarray(m.juntas[m.barras[f][q]]) for q in ("i", "j"))
            if abs(pi[2] - 2000) < 1 and abs(pj[2] - 2000) < 1 and abs(pi[1] - pj[1]) < 1 and abs(pj[0] - pi[0]) > 2000:
                fp, dist = f, float(np.linalg.norm(pj - pi)) / 2
                m.padroes["LIVE"].pontos.append(CargaPonto(f, np.array([0, 0, -1.0]), dist, ponto))
                break
    M.definir_combinacao(m, "D+L", [("DEAD", 1.0), ("LIVE", 1.0)])
    return Projeto(tmp_path / "a.$2k", tmp_path / "t", m), t, fp, dist


@pytest.fixture(scope="module")
def carregado(tmp_path_factory):
    p, t, fp, dist = _andaime(tmp_path_factory.mktemp("and"))
    a = p.verificar_aisc("1a", True, "interno")
    ab = AB.verificar(p, ["D+L"])
    return p, t, fp, dist, a, ab, D.diagnosticar(p, a, ab)


def _sug(x, acao):
    return next((s for s in x["sugestoes"] if s["acao"] == acao), None)


def test_feixe_na_longarina_que_falha_por_flexao(carregado):
    p, t, fp, _, a, _, d = carregado
    x = next(x for x in d["falhas"] if x["tipo"] == "barra" and x["barra"] == fp)
    s = _sug(x, "feixe")
    assert s and s["n"] == 1 and s["razao"] <= 1 < x["razao"] and s["feature"] == t["nome"]
    # flexão pura (AISC F8 com P ≈ 0): resistência ∝ nº de tubos → razão ≈ razão/n2; com n2 − 1 não passaria
    assert s["razao"] == pytest.approx(x["razao"] / s["n2"], rel=0.05)
    assert x["razao"] / (s["n2"] - 1) > 1
    assert "'Tubos juntos (feixe)' = " + str(s["n2"]) in s["texto"] and "'Tubos em cada longarina'" in s["texto"]
    assert "Ajustar tubo" in s["texto"] and "rode a análise de novo" in s["texto"] and "da longarina" in s["texto"]
    assert x["sugestoes"][0]["acao"] == "feixe"                       # andaime primeiro, o catálogo depois


def test_feixe_conferido_rodando_de_novo(tmp_path):
    """A sugestão aplicada de verdade (Ajustar tubo com n2 tubos) e a análise refeita: a longarina passa."""
    p, t, fp, _ = _andaime(tmp_path, H=0.0, V=-2000.0)
    a = p.verificar_aisc("1a", True, "interno")
    x = next(x for x in D.diagnosticar(p, a)["falhas"] if x["tipo"] == "barra" and x["barra"] == fp)
    s = _sug(x, "feixe")
    pi = np.asarray(p.sap.juntas[p.sap.barras[fp]["i"]])
    T3.ajustar_tubo(p.sap, fp, s["n2"], 48.3, 3.2)
    p.rodadas.clear()
    a2 = p.verificar_aisc("1a", True, "interno")
    novo = [f for f in a2 if np.allclose(p.sap.juntas[p.sap.barras[f]["i"]], pi)
            and p.sap.secoes[p.sap.barras[f]["secao"]].get("Tubos") == s["n2"]]
    assert novo and a2[novo[0]]["razao"] == pytest.approx(s["razao"], rel=0.25) and a2[novo[0]]["razao"] <= 1.05


def test_tubo_en12811_feixe_pela_equacao_9(carregado):
    from nucleo.normas import en12811 as EN
    p, _, _, _, _, ab, d = carregado
    x = next(x for x in d["falhas"] if x["tipo"] == "tubo")
    s = _sug(x, "feixe")
    te = next(y for y in ab["tubos_en"]["tubos"] if y["barra"] == x["barra"])
    k = 1 / s["n2"]
    conta = EN.verificar_secao(te["N"] * k, te["M"] * k, te["V"] * k, te["D"], te["t"], te["fy"])["razao"]
    assert s["razao"] == pytest.approx(conta) and s["razao"] <= 1
    if s["n2"] > 2:
        k = 1 / (s["n2"] - 1)
        assert EN.verificar_secao(te["N"] * k, te["M"] * k, te["V"] * k, te["D"], te["t"], te["fy"])["razao"] > 1
    assert not any("tubo duplo" in y["texto"] for y in x["sugestoes"])   # o genérico sai: o feixe já diz onde


def test_carga_concentrada_no_meio_do_vao(carregado):
    p, _, fp, dist, _, _, d = carregado
    x = next(x for x in d["falhas"] if x["tipo"] == "barra" and x["barra"] == fp)
    mc, tv = _sug(x, "mover_carga"), _sug(x, "transversal")
    assert mc and tv
    # vão entre as abraçadeiras dos montantes (pontas da barra) e a carga no meio: M = P·a·b/L
    m = p.sap
    L = float(np.linalg.norm(m.juntas[m.barras[fp]["j"]] - m.juntas[m.barras[fp]["i"]]))
    assert mc["Lv"] == pytest.approx(L, abs=1.0) and mc["P"] == pytest.approx(6.0)
    assert mc["M"] == pytest.approx(6.0 * dist * (L - dist) / L / 1e3, rel=1e-6)
    assert mc["M2"] == pytest.approx(6.0 * DA.PERTO * (L - DA.PERTO) / L / 1e3, rel=1e-6)
    assert "padrão LIVE" in mc["texto"] and "Incluir tubo" in tv["texto"] and "Travessa" in tv["texto"]


def test_montante_com_flambagem_travar_no_meio(tmp_path):
    p, t, _, _ = _andaime(tmp_path, H=0.0, V=-12000.0, ponto=0.0, nivel=4000.0, vao_c=1500.0, diagonais="nenhum")
    a = p.verificar_aisc("1a", True, "interno")
    d = D.diagnosticar(p, a)
    x = next(x for x in d["falhas"] if x["tipo"] == "barra" and x["modo"] == "flambagem")
    s = _sug(x, "travar")
    assert s["papel"] == "montante" and s["L2"] == pytest.approx(s["L"] / 2) and s["razao"] < x["razao"]
    from nucleo import diagnostico_sugestoes as SG
    assert s["razao"] == pytest.approx(SG.razao_com(p, x["barra"], a[x["barra"]], SG.estacoes_todas(p, x["barra"]),
                                                    L=s["L"] / 2))
    assert "Contraventamento" in s["texto"] and "'Altura de cada nível' 4000 → 2000 mm" in s["texto"]
    assert sum(y["acao"] == "travar" for y in x["sugestoes"]) == 1    # o genérico sai: o do andaime diz onde
    assert any(g.startswith("Andaime:") and "Analisar abraçadeiras" in g for g in d["gerais"])


def test_abracadeira_que_escorrega(carregado):
    _, _, _, _, _, ab, d = carregado
    ra = next(x for x in d["falhas"] if x["tipo"] == "abracadeira" and x["tipo_abr"] == "RA")
    r = ra["razao"]
    seg, cl, dv = (_sug(ra, k) for k in ("abracadeira_seguranca", "abracadeira_classe", "dividir_carga"))
    assert seg["razao"] == pytest.approx(r / 2) and "abraçadeira de segurança encostada" in seg["texto"]
    assert cl["razao"] == pytest.approx(r * 15 / 25) and "'Classe da abraçadeira' = BB" in cl["texto"]
    assert dv["razao"] == pytest.approx(r * ra["tubos"] / (ra["tubos"] + 1)) and "Tubos juntos" in dv["texto"]
    sw = next(x for x in d["falhas"] if x["tipo"] == "abracadeira" and x["tipo_abr"] == "SW")
    fx = _sug(sw, "abracadeira_fixa")
    assert fx["razao"] == pytest.approx(sw["razao"] * 15 / 25) and "mesmo Fs,k = 15 kN" in fx["texto"]
    assert "giratória (SW) por ortogonal/fixa (RA)" in fx["texto"]


def test_abracadeira_sintetica_classe_a_e_arrancamento():
    x = {"razao": 1.5, "governa": "Fs2", "tipo_abr": "RA", "tubos": 2, "papel2": "travessa", "feature": "Andaime-1"}
    s = {y["acao"]: y for y in DP.sugestoes_abracadeira(x, {"classe": "A"})}
    assert s["abracadeira_classe"]["razao"] == pytest.approx(1.5 * 10 / 25)
    assert s["dividir_carga"]["razao"] == pytest.approx(1.5 * 2 / 3) and "(2 → 3)" in s["dividir_carga"]["texto"]
    assert "na travessa (tubo 2)" in s["abracadeira_seguranca"]["texto"]
    assert DP.sugestoes_abracadeira({**x, "governa": "Fp"}, {"classe": "B"}) == []


def test_apoio_com_arrancamento_e_reacao_alta(tmp_path):
    p, t, _, _ = _andaime(tmp_path, H=6000.0, V=-1000.0, ponto=0.0)
    a = p.verificar_aisc("1a", True, "interno")
    d = D.diagnosticar(p, a)
    arr = d["reacoes"]["arrancamento"]
    assert arr
    anc = next(s for s in arr[0]["sugestoes"] if s["acao"] == "ancorar")
    assert anc["F"] == pytest.approx(-arr[0]["F3"]) and f"{anc['F'] * 1e3 / 9.81:.0f} kg" in anc["texto"]
    assert any("'Diagonal em planta'" in s["texto"] for s in arr[0]["sugestoes"])
    mr = [s for r in d["reacoes"]["maiores"] for s in r.get("sugestoes", [])]
    assert any(s["acao"] == "mudar_apoio" and "'Apoio dos montantes'" in s["texto"] for s in mr)
    txt = T.texto(d)
    assert "o pé levanta" in txt and "→ reação horizontal" in txt


def test_reacao_alta_distribuir(carregado):
    _, t, _, _, _, _, d = carregado
    r = d["reacoes"]
    dist = [s for x in r["maiores"] for s in x.get("sugestoes", []) if s["acao"] == "distribuir"]
    assert dist and dist[0]["F"] >= DP.FATOR_ALTA * r["media"]
    assert "'Vão máx. / distância (compr.)' 3000 → 1500 mm" in dist[0]["texto"]


def test_modelo_sem_andaime_fica_como_antes(tmp_path):
    from testes.test_diagnostico import _balanco, _verificar
    p = _balanco(tmp_path)
    assert DA.mapa(p.sap) is None
    d = D.diagnosticar(p, _verificar(p))
    acoes = {s["acao"] for x in d["falhas"] for s in x["sugestoes"]}
    assert not acoes & {"feixe", "mover_carga", "abracadeira_seguranca"}
    assert not any(g.startswith("Andaime:") for g in d["gerais"])
