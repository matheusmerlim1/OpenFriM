"""Análise otimizada — núcleo (pedido de 22/dez): faixas (alturas no passo, N perfis menores e maiores da mesma
família, produto e limite), variáveis do modelo (treliça, seções), variante aplicada numa CÓPIA sem mexer no
original, ótima pelo fator e o relatório comparativo (o que aumenta e diminui) numa treliça pequena."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import esboco as S
from nucleo import modelador as M
from nucleo import trelica3d as T3
from nucleo.otimizacao import faixas as F
from nucleo.otimizacao import relatorio as RL
from nucleo.otimizacao import rodar as R
from nucleo.otimizacao import variaveis as V
from nucleo.projeto import Projeto
from nucleo.sap.modelo_sap import Padrao

H0 = "trelica:Treliça-1:h0"
BANZO = "trelica:Treliça-1:p_banzo"
NORMAS = ["AISC 360-16"]


def trelica_pequena(pasta: Path, viga: bool = False) -> Projeto:
    """Treliça plana de 6 m (h = 600 mm, painel 1 m), banzos Pipe50STD, 4 kN em cada nó de cima; viga=True põe
    também uma viga W200X26.6 solta (seção fora de feature)."""
    m = M.novo_modelo()
    ln = S.nova_linha(S.esboco_do_modelo(m), (0, 0, 0), (6000, 0, 0))
    T3.nova(m, "linha", [ln["id"]], tubos=2, h0=600.0, painel=1000.0, p_banzo="Pipe50STD", p_montante="Pipe32XS",
            p_diagonal="Pipe32XS")
    pontas = [j for j, c in m.juntas.items() if np.allclose(c, (0, 0, 0)) or np.allclose(c, (6000, 0, 0))]
    M.definir_apoio(m, pontas[0], M.APOIOS["Rótula (fixo)"])
    M.definir_apoio(m, pontas[1], (False, True, True, False, False, False))
    m.padroes["LIVE"] = Padrao("LIVE", tipo="Live")
    for j, c in list(m.juntas.items()):
        if c[2] > 1:
            M.carga_nodal(m, "LIVE", j, (0, 0, -4000, 0, 0, 0))
    if viga:
        m.secoes["W200X26.6"] = M.secao_catalogo("W200X26.6", "A36")
        a, b = M.adicionar_no(m, 0, 3000, 0), M.adicionar_no(m, 4000, 3000, 0)
        M.adicionar_barra(m, a, b, "W200X26.6")
        M.definir_apoio(m, a, M.APOIOS["Rótula (fixo)"])
        M.definir_apoio(m, b, M.APOIOS["Garfo (U1 U2 U3 R1)"])
    arq = M.escrever_s2k(m, pasta / "tr.$2k")
    return Projeto.abrir(arq, pasta / "t")


@pytest.fixture
def pj(tmp_path):
    return trelica_pequena(tmp_path)


# ---- faixas -----------------------------------------------------------------------------------------------------
def test_alturas_no_passo_com_menores_e_maiores():
    assert F.alturas(1300, 100, 5, 5) == [800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700, 1800]
    assert F.alturas(600, 50, 2, 1) == [500, 550, 600, 650]
    assert F.alturas(100, 100, 3, 0) == [100]                       # nunca ≤ 0
    assert F.texto_valores(F.alturas(1300, 100, 5, 5)) == "800, 900, …, 1 800 mm (11 valores)"


def test_vizinhos_na_mesma_familia_do_catalogo():
    v = F.vizinhos("W200X26.6", 2, 2)
    assert len(v) == 5 and v[2] == "W200X26.6" and all(x.startswith("W") for x in v)
    from nucleo.edicao.secoes import catalogo
    A = [catalogo()[x]["A"] for x in v]
    assert A == sorted(A)                                         # ordem pela massa por metro
    s = F.vizinhos("W200X26.6", 3, 3, mesma_serie=True)
    assert all(F.serie(x) == "W200" for x in s) and "W200X26.6" in s
    por_d = F.vizinhos("W200X26.6", 2, 2, ordem="altura")
    d = [catalogo()[x]["d"] for x in por_d]
    assert d == sorted(d)
    assert F.vizinhos("Pipe50STD", 1, 1) == ["Pipe40XS", "Pipe50STD", "Pipe50XS"]
    assert F.vizinhos("SECAO-QUE-NAO-EXISTE", 3, 3) == ["SECAO-QUE-NAO-EXISTE"]


def test_vizinhos_parametricos_da_trelica():
    v = F.vizinhos('L 1.1/2"x1/8"', 2, 2)
    assert len(v) == 5 and v[2] == 'L 1.1/2"x1/8"' and all(x.startswith("L ") for x in v)


def test_total_produto_e_limite():
    val = {"a": [1, 2, 3], "b": ["x", "y"], "c": [7]}
    assert F.total(val) == 6 and F.total({}) == 1
    cs = F.combinacoes(val)
    assert len(cs) == 6 and {"a": 2, "b": "y", "c": 7} in cs
    assert len(F.combinacoes({"a": list(range(30)), "b": list(range(30))})) == F.LIMITE_RODADAS


# ---- variáveis e aplicar ------------------------------------------------------------------------------------------
def test_variaveis_da_trelica_e_das_secoes(tmp_path):
    p = trelica_pequena(tmp_path, viga=True)
    vs = {v["chave"]: v for v in V.descobrir(p.sap)}
    assert {H0, BANZO, "trelica:Treliça-1:p_montante", "trelica:Treliça-1:p_diagonal",
            "trelica:Treliça-1:painel", "secao:W200X26.6"} <= set(vs)
    assert vs[H0]["tipo"] == "cota" and vs[H0]["atual"] == 600.0 and vs[BANZO]["atual"] == "Pipe50STD"
    assert len(vs["secao:W200X26.6"]["barras"]) == 1


def test_aplicar_numa_copia_nao_muda_o_original(tmp_path):
    p = trelica_pequena(tmp_path, viga=True)
    vs = V.descobrir(p.sap)
    antes = (len(p.sap.barras), np.array(p.sap.juntas[1], float))
    m0 = V.massa(p.sap)
    c = V.copiar(p.sap)
    V.aplicar(c, vs, {H0: 800.0, BANZO: "Pipe50XS", "secao:W200X26.6": "W200X35.9"})
    t = c.esboco["trelicas"][0]
    assert t["h0"] == 800.0 and t["p_banzo"] == "Pipe50XS"
    zs = sorted({round(float(x[2])) for x in c.juntas.values()})
    assert 400 in zs and -400 in zs                                 # banzos a ±h/2
    assert any(b["secao"].startswith("W200X35.9") for b in c.barras.values())
    assert V.massa(c) > m0
    assert p.sap.esboco["trelicas"][0]["h0"] == 600.0 and len(p.sap.barras) == antes[0]   # original intacto
    assert np.allclose(p.sap.juntas[1], antes[1]) and V.massa(p.sap) == pytest.approx(m0)


# ---- rodadas, ótima e relatório -----------------------------------------------------------------------------------
def test_rodar_variantes_e_otima(pj):
    vs = V.descobrir(pj.sap)
    val = {H0: [400.0, 600.0, 800.0]}
    res = R.rodar_todas(pj, vs, val, NORMAS, 0.8, "interno")
    assert [r["nome"] for r in res] == ["Atual", "V1", "V2"] and res[0]["valores"] == {H0: 600.0}
    assert all(r["erro"] is None and r["razao_max"] > 0 and r["massa"] > 0 for r in res)
    alt = {r["valores"][H0]: r for r in res}
    assert alt[400.0]["razao_max"] > alt[600.0]["razao_max"] > alt[800.0]["razao_max"]   # mais alta, menos razão
    assert alt[400.0]["desloc"] > alt[800.0]["desloc"] and alt[400.0]["massa"] < alt[800.0]["massa"]
    k = R.otimo(res, 0.8)
    boas = [r for r in res if r["razao_max"] <= 0.8]
    assert res[k]["massa"] == min(r["massa"] for r in boas)
    assert R.otimo(res, 0.0001) is None                              # nenhuma atende
    assert pj.sap.esboco["trelicas"][0]["h0"] == 600.0 and not pj.rodadas   # modelo do usuário intacto


def test_cancelar_para_e_devolve_as_prontas(pj):
    vs = V.descobrir(pj.sap)
    n = {"k": 0}

    def cancelar():
        n["k"] += 1
        return n["k"] > 2
    res = R.rodar_todas(pj, vs, {H0: [400.0, 500.0, 600.0, 700.0]}, NORMAS, 0.8, "interno", cancelar=cancelar)
    assert 0 < len(res) < 4


def test_relatorio_comparativo_o_que_aumenta_e_diminui(pj, tmp_path):
    vs = V.descobrir(pj.sap)
    res = R.rodar_todas(pj, vs, {H0: [400.0, 600.0, 800.0]}, NORMAS, 0.8, "interno")
    cab, lin = RL.tabela_variacao(res, NORMAS)
    assert cab[:2] == ["Variante", "Massa"] and len(lin) == 2
    baixa = next(r for r, x in zip(lin, res[1:]) if x["valores"][H0] == 400.0)
    assert "diminui" in baixa[1] and "aumenta" in baixa[2]            # treliça mais baixa: mais leve, mais razão
    texto = " ".join(RL.conclusao(res, vs, NORMAS, 0.8))
    assert "O modelo atual tem massa de" in texto and "AISC 360-16" in texto
    out = RL.gerar({k: tmp_path / "rel" / "comp" for k in ("word", "smath", "excel")}, res, vs, NORMAS, 0.8,
                   {H0: "400, 600, 800 mm (3 valores)"}, "tr")
    assert set(out) == {"word", "smath", "excel"} and all(Path(a).exists() for a in out.values())
    import docx
    d = docx.Document(str(out["word"]))
    corpo = "\n".join(p.text for p in d.paragraphs)
    assert "Comparação com o modelo atual" in corpo and "Conclusão" in corpo and len(d.tables) >= 3
    assert len(d.inline_shapes) == 3                         # massa × razão, razão por norma e tensão (29/dez)
    assert "aumenta" in Path(out["smath"]).read_text(encoding="utf-8-sig")
    import openpyxl
    assert "Resultados de cada variante" in openpyxl.load_workbook(out["excel"]).sheetnames
