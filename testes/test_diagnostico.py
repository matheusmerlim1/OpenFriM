"""Diagnóstico da análise (pedido de 18/dez, nucleo.diagnostico): maior esforço e onde, o que falha e por qual
verificação (flexão, flambagem lateral, compressão/flambagem, tração, cortante, flecha, tubo, abraçadeira), apoios
com as maiores reações e arrancamento, e o que fazer — o próximo perfil do catálogo que passa (conferido refazendo a
verificação com o perfil trocado), travar no meio, contraventar, inércia para a flecha. Modelos pequenos montados
aqui; texto em português com vírgula decimal; seção DIAGNÓSTICO na memória de cálculo (Word)."""
import zipfile

import pytest

from nucleo import diagnostico as D
from nucleo import diagnostico_sugestoes as SG
from nucleo import diagnostico_texto as T
from nucleo import modelador as M
from nucleo.projeto import Projeto


def _modelo(tmp_path, nos, barras, cargas, perfil="W150X29.8", apoios=((0, "Engaste"),)):
    """nos = [(x, y, z)], barras = [(i, j)] (índices de nos), cargas = [(k, (F1, F2, F3, M1, M2, M3) em N)];
    padrão CARGA sem peso próprio (esforços não mudam com o perfil: dá para conferir a troca sugerida)."""
    p = Projeto.novo(tmp_path)
    m = p.sap
    m.secoes["S"] = M.secao_catalogo(perfil, "A36")
    n = [M.adicionar_no(m, *q) for q in nos]
    for k, tipo in apoios:
        M.definir_apoio(m, n[k], M.APOIOS[tipo])
    for i, j in barras:
        M.adicionar_barra(m, n[i], n[j], "S")
    m.padroes["CARGA"] = M.Padrao("CARGA", 0.0)
    for k, F in cargas:
        M.carga_nodal(m, "CARGA", n[k], F)
    M.definir_combinacao(m, "C1", [("CARGA", 1.0)])
    return p


def _balanco(tmp_path, P=-30000.0, perfil="W150X29.8"):
    """Viga em balanço de 4 m (horizontal), engastada no nó 0, carga vertical P (N) na ponta."""
    return _modelo(tmp_path, [(0, 0, 0), (4000, 0, 0)], [(0, 1)], [(1, (0, 0, P, 0, 0, 0))], perfil)


def _verificar(p):
    return p.verificar_aisc("1a", motor="interno", norma="AISC 360-16", metodo="ASD", combos=["C1"])


def test_viga_sobrecarregada_falha_por_flexao_e_o_perfil_sugerido_passa(tmp_path):
    p = _balanco(tmp_path)
    a = _verificar(p)
    d = D.diagnosticar(p, a)
    assert not d["ok"] and d["n_verificadas"] == 1
    fb = next(x for x in d["falhas"] if x["tipo"] == "barra")
    assert fb["razao"] > 1 and fb["modo"] in ("flexao_forte", "flambagem_lateral")
    assert "flexão no eixo forte" in fb["verificacao"]
    troca = next(s for s in fb["sugestoes"] if s["acao"] == "trocar_perfil")
    assert troca["perfil"] and troca["razao"] <= 1 and troca["familia"] == "W (AISC)" and troca["acrescimo"] > 0
    # conferência independente: o modelo com o perfil sugerido, verificado de novo (isostático: mesmos esforços)
    p2 = _balanco(tmp_path / "b", perfil=troca["perfil"])
    m2 = p2.sap                                      # seção com o nome do perfil, como a troca grava (r24: o nome
    m2.secoes[troca["perfil"]] = m2.secoes.pop("S")  # decide se o SAP2000 lê da biblioteca — props_sap.de_projeto)
    for b in m2.barras.values():
        b["secao"] = troca["perfil"]
    r2 = next(iter(_verificar(p2).values()))
    assert r2["razao"] == pytest.approx(troca["razao"], rel=1e-6) and r2["razao"] <= 1
    # o perfil anterior da família (mais leve que o sugerido, mais pesado que o atual) não passaria
    from nucleo.edicao.secoes import catalogo
    cat = catalogo()
    a0, a1 = cat["W150X29.8"]["A"], cat[troca["perfil"]]["A"]
    entre = [k for k, v in cat.items() if v.get("familia") == "W (AISC)" and a0 < v["A"] < a1]
    for k in entre[:5]:
        p3 = _balanco(tmp_path / k.replace(".", "_"), perfil=k)
        assert next(iter(_verificar(p3).values()))["razao"] > 1, k
    # maiores esforços: momento no engaste = P·L = 120 kN·m
    mx = {x["grandeza"]: x for x in d["maximos"]}
    assert mx["Momento fletor M3 (eixo forte)"]["valor"] == pytest.approx(120.0, rel=1e-3)
    assert "barra 1" in mx["Momento fletor M3 (eixo forte)"]["onde"]
    # flecha acima de L/360 com a sugestão de inércia
    ff = next(x for x in d["falhas"] if x["tipo"] == "flecha")
    si = next(s for s in ff["sugestoes"] if s["acao"] == "trocar_perfil")
    assert si["I_necessario"] == pytest.approx(si["I_atual"] * ff["razao"])
    assert cat[si["perfil"]]["Ix"] >= si["I_necessario"]
    assert any(s["acao"] == "reduzir_vao" for s in ff["sugestoes"])
    # ordem: da maior razão para a menor
    assert [x["razao"] for x in d["falhas"]] == sorted((x["razao"] for x in d["falhas"]), reverse=True)


def test_estrutura_folgada_atende(tmp_path):
    p = _balanco(tmp_path, P=-500.0)
    d = D.diagnosticar(p, _verificar(p))
    assert d["ok"] and not d["falhas"]
    assert "ATENDE" in T.veredito(d) and "NÃO" not in T.veredito(d)


def test_pilar_esbelto_flambagem_e_travamento(tmp_path):
    p = _modelo(tmp_path, [(0, 0, 0), (0, 0, 6000)], [(0, 1)], [(1, (0, 0, -250000, 0, 0, 0))])
    a = _verificar(p)
    d = D.diagnosticar(p, a)
    fb = next(x for x in d["falhas"] if x["tipo"] == "barra")
    assert fb["modo"] == "flambagem" and "Fcr" in fb["verificacao"]
    tv = next(s for s in fb["sugestoes"] if s["acao"] == "travar")
    assert tv["L2"] == pytest.approx(3000) and tv["razao"] < fb["razao"]
    assert any("contraventamento" in g for g in d["gerais"])        # pilar que falha por flambagem


def test_tirante_tracionado(tmp_path):
    p = _modelo(tmp_path, [(0, 0, 0), (2000, 0, 0)], [(0, 1)], [(1, (900000, 0, 0, 0, 0, 0))])
    fb = next(x for x in D.diagnosticar(p, _verificar(p))["falhas"] if x["tipo"] == "barra")
    assert fb["modo"] == "tracao" and fb["verificacao"].startswith("tração")
    assert not any(s["acao"] == "travar" for s in fb["sugestoes"])


def test_reacoes_e_arrancamento(tmp_path):
    p = _balanco(tmp_path, P=+2000.0)                                 # carga para cima: o engaste puxa para baixo
    d = D.diagnosticar(p, _verificar(p))
    r = d["reacoes"]
    assert r["maiores"][0]["F"] == pytest.approx(2.0, rel=1e-6)
    assert r["arrancamento"] and r["arrancamento"][0]["F3"] == pytest.approx(-2.0, rel=1e-6)
    txt = T.texto(d)
    assert "Arrancamento no nó" in txt and "-2,0 kN" in txt


def test_classificar_sintetico():
    r = {"razao": 0.05 + 1.2, "eq": "H1-1b", "norma": "AISC 360-16", "metodo": "ASD", "L": 3000,
         "detalhes": {"Pr": 10e3, "Pc": 100e3, "Mrx": 12e6, "Mcx": 10e6, "Mry": 0.0, "Mcy": 5e6, "Cb": 1.0}}
    assert D.classificar(r)["modo"] == "flexao_forte"
    r2 = {"razao": 0.6 + 8 / 9 * 0.6, "eq": "H1-1a", "norma": "AISC 360-16", "metodo": "ASD", "L": 3000,
          "detalhes": {"Pr": -60e3, "Pc": -100e3, "Mrx": 6e6, "Mcx": 10e6, "Mry": 0.0, "Mcy": 5e6, "Cb": 1.0}}
    c2 = D.classificar(r2)
    assert c2["modo"] == "combinada" and "flexo-compressão" in c2["texto"] and "%" in c2["texto"]


def test_cortante_estimativa(tmp_path):
    p = _balanco(tmp_path)
    s = p.sap.secoes["S"]
    pts = {"C": [{"x": 0.0, "P": 0.0, "V2": 100e3, "V3": 0.0, "T": 0.0, "M2": 0.0, "M3": 0.0}]}
    v = SG.cortante(p, 1, pts, "AISC 360-16", "ASD")
    fy = p.sap.materiais[s["Material"]]["Fy"]                     # A36 do SAP2000: 36 ksi = 248,21 MPa
    assert v["eixo"] == "V2" and v["razao"] == pytest.approx(100e3 / (0.6 * fy * s["AS2"] / 1.67), rel=1e-3)
    assert SG.fator_cortante("AISC 360-16", "LRFD")[0] == 0.9
    assert SG.fator_cortante("NBR 8800:2008", "")[0] == pytest.approx(1 / 1.10)


def test_tubos_e_abracadeiras_en12811(tmp_path):
    p = _balanco(tmp_path, P=-500.0)
    res = {"tubos_en": {"tubos": [{"barra": 1, "razao": 1.3, "combo": "C1", "governa": "9"}]},
           "abracadeiras": [{"no": 2, "razao": 1.1, "combo": "C1", "tipo": "RA", "governa": "Fs1"},
                            {"no": 1, "razao": 0.5, "combo": "C1", "tipo": "RA", "governa": "Fs1"}]}
    d = D.diagnosticar(p, _verificar(p), res)
    tipos = [x["tipo"] for x in d["falhas"]]
    assert tipos == ["tubo", "abracadeira"]
    assert "segurança" in d["falhas"][1]["sugestoes"][0]["texto"]


def test_texto_html_e_sem_verificacao(tmp_path):
    p = _balanco(tmp_path)
    p.rodar("C1", "1a", "interno")
    d0 = D.diagnosticar(p)                                            # só rodou: maiores esforços, sem barras
    assert d0["n_verificadas"] == 0 and "Verificar norma" in T.veredito(d0)
    d = D.diagnosticar(p, _verificar(p))
    txt = T.texto(d)
    for t in ("RESUMO", "MAIORES ESFORÇOS", "ONDE A ESTRUTURA FALHA E O QUE FAZER", "→ trocar S por W", "NÃO ATENDE"):
        assert t in txt, t
    assert "120,00 kN·m" in txt
    h = T.html(d)
    assert "<h3>" in h and "&#8594;" in h


def test_secao_na_memoria_word(tmp_path):
    from nucleo import memoria_mc
    from nucleo import relatorio_analise as R
    p = _balanco(tmp_path)
    a = _verificar(p)
    res = R.resumos(p, ["C1"], "1a")
    arq = memoria_mc.gerar(p, tmp_path / "mc.docx", res, {}, a, {"conteudo": ["verificacao", "diagnostico"]}, "1a")
    with zipfile.ZipFile(arq) as z:
        x = z.read("word/document.xml").decode("utf-8")
    assert "DIAGNÓSTICO" in x and "NÃO ATENDE" in x and "Onde a estrutura falha e o que fazer" in x
    arq2 = memoria_mc.gerar(p, tmp_path / "mc2.docx", res, {}, a, {"conteudo": ["verificacao"]}, "1a")
    with zipfile.ZipFile(arq2) as z:
        assert "DIAGNÓSTICO" not in z.read("word/document.xml").decode("utf-8")


def test_limite_zero_nao_verifica_flecha_por_barra(monkeypatch):
    """20/dez: memória com critério do Anexo C (flecha por vão, combinações de serviço) passa limite 0 — o diagnóstico
    não repete a flecha barra a barra (que olhava diagonais de treliça e combinações últimas)."""
    import nucleo.diagnostico as DG
    chamado = []
    monkeypatch.setattr(DG, "flechas", lambda *a, **k: chamado.append(1) or [])
    import inspect
    src = inspect.getsource(DG._diagnosticar)
    assert "limite_flecha > 0" in src
