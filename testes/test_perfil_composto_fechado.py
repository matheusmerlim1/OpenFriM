"""Perfil composto com parte girada em ângulo livre, seção fechada (Bredt) e verificação pela NBR 8800 / NBR 14762
(20/dez). Caso real: banzo superior de treliça — U 3"×1/8" com a alma por cima e cantoneira L 1½"×1/8" girada 45°,
vértice para cima, apoiada pelas duas pontas na face da alma. Valores de referência calculados antes à mão
(integração própria e memorial). Convenção: a referência chama de 33 o eixo VERTICAL da seção (I = ∫x²) e de 22 o
horizontal; no programa x = eixo local 3, y = eixo 2, então I33 = ∫y² (horizontal) — os índices aparecem trocados."""
import json
import math

import numpy as np
import pytest

from nucleo import perfil_composto as PC
from nucleo import perfil_composto_celula as CEL
from nucleo import perfil_composto_modelos as PM
from nucleo.normas import composto as C
from nucleo.normas import composto_elastico as CE
from nucleo.normas import nbr8800
from nucleo.normas.aisc360_16 import Secao

MODELO = "U + cantoneira por cima (vértice para cima)"
BASE = 'U 3"x1/8" + L 1.1/2"x1/8"'


def _banzo(solda=True, frio=False):
    return PC.secao("BANZO", "A36", PM.aplicar(MODELO, BASE), opcoes={"solda_continua": solda, "formado_frio": frio})


def test_rotacao_livre_45_graus():
    L = {"perfil": 'L 1.1/2"x1/8"'}
    r0 = PC.aneis_parte(PC.normalizar(L))[0]
    r45 = PC.aneis_parte(PC.normalizar(dict(L, rot=45)))[0]
    a = math.radians(45)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    assert np.allclose(sorted(map(tuple, np.round(r45, 6))), sorted(map(tuple, np.round(r0 @ R.T, 6))))
    s0, s45 = PC.secao("a", "A36", [L]), PC.secao("b", "A36", [dict(L, rot=45)])
    assert s45["Area"] == pytest.approx(s0["Area"])
    assert s45["I33"] + s45["I22"] == pytest.approx(s0["I33"] + s0["I22"])        # invariante
    assert s45["AS2"] + s45["AS3"] == pytest.approx(s0["AS2"] + s0["AS3"])
    assert PC.normalizar(dict(L, rot=90))["rot"] == 90 and isinstance(PC.normalizar(dict(L, rot=90))["rot"], int)


def test_modelo_pronto_geometria_do_caso_real():
    u, l_ = PM.aplicar(MODELO, BASE)
    assert u["rot"] == 270 and l_["rot"] == 135
    rs = PC.aneis_parte(l_)[0]
    topo_alma = 38.1 / 2
    assert rs[:, 1].min() == pytest.approx(topo_alma, abs=1e-3)                   # pontas na face da alma
    assert rs[:, 1].max() - topo_alma == pytest.approx(29.19, abs=0.01)           # vértice externo
    pontas = rs[np.isclose(rs[:, 1], rs[:, 1].min(), atol=1e-3)]
    assert sorted(np.round(np.abs(pontas[:, 0]), 2)) == [24.70, 24.70]            # canto interno toca a alma
    assert np.abs(rs[:, 0]).max() == pytest.approx(26.94, abs=0.01)               # pontas externas ±26,94


def test_propriedades_do_caso_real():
    s = _banzo()
    assert s["Area"] == pytest.approx(694.5, rel=0.02)
    assert s["I22"] == pytest.approx(464585, rel=0.02)            # referência "I33" (eixo vertical)
    assert s["I33"] == pytest.approx(172708, rel=0.02)            # referência "I22"
    assert s["Z22"] == pytest.approx(15693, rel=0.02) and s["Z33"] == pytest.approx(8045, rel=0.02)
    assert min(s["S22Left"], s["S22Right"]) == pytest.approx(12180, rel=0.02)
    assert s["S33Top"] == pytest.approx(5463, rel=0.02) and s["S33Bot"] == pytest.approx(4848, rel=0.02)
    topo_alma = 38.1 / 2 - (s["t3"] / 2 - 38.1 / 2)                # alma da U no centro da caixa do composto
    assert topo_alma - s["CGOffset2"] == pytest.approx(2.47, abs=0.1)   # centroide 2,47 mm abaixo da face da alma
    d = s["CompostoDados"]
    assert d["fechada"] and d["celulas"] == 1
    assert d["J_bredt"] == pytest.approx(61173, rel=0.01)
    assert s["TorsConst"] == pytest.approx(61173, rel=0.02)
    assert s["TorsConst"] / PC.secao_parte(PC.normalizar({"perfil": 'U 3"x1/8"'}))["TorsConst"] > 35
    assert d["x0_calc"] == pytest.approx(0, abs=0.05) and d["y0_calc"] > 0       # centro de cisalhamento acima


def test_sem_solda_continua_fica_aberto_com_aviso():
    s = _banzo(solda=False)
    assert s["TorsConst"] < 3000 and not s["CompostoDados"]["fechada"]
    av = PC.montar(PM.aplicar(MODELO, BASE))["avisos"]
    assert any("Solda contínua" in a for a in av)
    av = PC.montar(PM.aplicar("2 cantoneiras pelas pontas (U)", 'L 1.1/2"x1/8"'), {"solda_continua": True})["avisos"]
    assert any("não cercam" in a for a in av)


def test_bredt_tubo_quadrado_exato():
    sq = [np.array([[0, 0], [10, 0], [10, 10], [0, 10]], float), np.array([[1, 1], [1, 9], [9, 9], [9, 1]], float)]
    cel = CEL.celulas([sq])
    assert len(cel) == 1
    b = CEL.bredt(cel[0], [sq])
    assert b["Am"] == pytest.approx(81) and b["J"] == pytest.approx(4 * 81 ** 2 / 36)
    assert CEL.centro_cisalhamento(b["linha"], b["t"]) == pytest.approx((5, 5), abs=1e-6)


def test_caixoes_antigos_continuam_detectados():
    for m, base in (("2 cantoneiras formando caixão", 'L 2"x3/16"'), ("2 U formando caixão (pelas abas)",
                                                                       'U 4"x2"x1/4"')):
        mt = PC.montar(PM.aplicar(m, base))
        assert len(mt["celulas"]) == 1, m
        s = PC.secao("c", "A36", mt["partes"], opcoes={"solda_continua": True})
        assert s["TorsConst"] > 10 * sum(x["TorsConst"] for x in mt["secoes"])


def _sec(frio=False):
    s = _banzo(frio=frio)
    sec = Secao.do_sap(s)
    sec.kx, sec.ky, sec.kz = 500 / 1830, 1.0, 1.0           # no plano: nós a 500 mm; lateral 1,83 m
    return sec


EST = {"NBR": [{"x": x, "P": -70.9e3, "M2": 0.0, "M3": 0.262e6} for x in (0.0, 915.0, 1830.0)]}


def test_nbr8800_caso_real():
    sec = _sec()
    assert sec.composto and sec.forma == "General"
    r = nbr8800.verificar_barra(sec, 200000, 0.3, 250, 1830, EST)
    dc = r.detalhes["compressao"]
    assert dc["modo"] == "flexo-torção" and dc["Q"] == 1.0
    # referência 265,7 kN usa y0 ≈ 22 mm (centro de cisalhamento da U aberta); o programa usa o da célula (~12,7)
    assert dc["Ne"] == pytest.approx(265.7e3, rel=0.03)
    assert dc["chi"] == pytest.approx(0.761, rel=0.01)
    assert -r.detalhes["Pc"] == pytest.approx(120.1e3, rel=0.01)
    assert r.tipo == "5.5.1.2 a)" and r.razao == pytest.approx(0.734, rel=0.02)


def test_nbr14762_caso_real():
    sec = _sec(frio=True)
    r = nbr8800.verificar_barra(sec, 200000, 0.3, 250, 1830, EST)
    assert r.detalhes["norma_composto"] == C.N14762 and r.tipo == "NBR 14762 9.9"
    assert -r.detalhes["Pc"] == pytest.approx(110.1e3, rel=0.01)
    assert r.detalhes["Mcx"] == pytest.approx(1.102e6, rel=0.01)                  # W·fy/1,10
    assert r.razao == pytest.approx(0.885, rel=0.02)


def test_ne_cubica_reduz_aos_casos_da_norma():
    sec = _sec()
    E, G, L = 200000, 77000, 1830
    Ne, modo, d = CE.ne(sec, E, G, L, L, L, 0.0, 0.0)
    assert Ne == pytest.approx(min(d["Ne1"], d["Ne2"], d["Nez"]))
    Ne, _, d = CE.ne(sec, E, G, L, L, L, 0.0, 20.0)                # monossimétrica: E.1.2 com y0
    r02 = d["r0"] ** 2
    H = 1 - 20 ** 2 / r02
    Ney, Nez = d["Ne2"], d["Nez"]
    ref = (Ney + Nez) / (2 * H) * (1 - math.sqrt(1 - 4 * Ney * Nez * H / (Ney + Nez) ** 2))
    assert Ne == pytest.approx(min(ref, d["Ne1"]), rel=1e-6)


def test_paredes_esbeltas_reduzem_e_avisam():
    par = CE.paredes([{"Shape": "Angle", "t3": 100, "t2": 100, "tf": 3, "tw": 3}])
    Q, _ = CE.fator_q_8800(par, 591, 200000, 250)
    assert Q < 1 and CE.esbeltas_8800(par, 200000, 250)
    assert CE.area_efetiva_14762(par, 591, 200000, 250) < 591
    s = PC.secao("L", "A36", [{"forma": "L", "dims": {"d": 100, "bf": 100, "tf": 3, "tw": 3, "r": 0}},
                              {"forma": "L", "dims": {"d": 100, "bf": 100, "tf": 3, "tw": 3, "r": 0}, "x": 100,
                               "espelho": True}])
    sec = Secao.do_sap(s)
    r = nbr8800.verificar_barra(sec, 200000, 0.3, 250, 1000, {"c": [{"x": 0, "P": -1e4, "M2": 0, "M3": 0}]})
    assert any("b/t" in a for a in r.detalhes["avisos"]) and r.detalhes["compressao"]["Q"] < 1
    assert any("centro de cisalhamento" in a for a in r.detalhes["avisos"])     # aberta sem x0/y0


def test_lote_igual_a_norma_inteira_e_gravacao(tmp_path):
    from nucleo import modelador as M
    s = _banzo()
    sec = Secao.do_sap(s)
    assert C.preparar_lote(sec, 200000, 0.3, 250, 1830) is None                  # FLT em M2 (I22 > I33)
    m = M.novo_modelo()
    m.secoes["BANZO"] = s
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1830, 0, 0)
    M.adicionar_barra(m, a, b, "BANZO")
    out = M.secao_para_sap("BANZO", s)
    assert "CompostoDados" not in out and out["TorsConst"] == pytest.approx(s["TorsConst"])
    arq = tmp_path / "b.$2k"
    M.escrever_s2k(m, arq)
    from nucleo.projeto import Projeto
    s2 = Projeto.abrir(arq).sap.secoes["BANZO"]
    assert s2["CompostoDados"]["fechada"] and s2["Composto"][1]["rot"] == 135
    assert json.dumps(s2["CompostoDados"], sort_keys=True) == json.dumps(s["CompostoDados"], sort_keys=True)


def test_composto_antigo_sem_dados_e_verificado():
    s = _banzo()
    s.pop("CompostoDados")
    assert C.dados(s)["paredes"] and Secao.do_sap(s).composto is not None


def _projeto(tmp_path, frio=False):
    from nucleo import modelador as M
    from nucleo.projeto import Projeto
    m = M.novo_modelo()
    m.padroes["DEAD"].peso_proprio = 0.0
    m.secoes["BANZO"] = _banzo(frio=frio)
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1830, 0, 0)
    M.adicionar_barra(m, a, b, "BANZO")
    M.definir_apoio(m, a, M.APOIOS["Engaste"])
    m.padroes["P"] = M.Padrao("P")
    M.carga_nodal(m, "P", b, [-30e3, 0, -100.0, 0, 0, 0])
    m.combos["C1"] = {"tipo": "Linear Add", "aco": "Strength", "casos": [("P", 1.0)]}
    m.verificacao = {"Norma": "NBR 8800:2008"}
    pj = Projeto.abrir(M.escrever_s2k(m, tmp_path / "b.$2k"), tmp_path / "trab")
    return pj, pj.verificar_aisc("1a", motor="interno", norma="NBR 8800:2008")


@pytest.mark.parametrize("frio", [False, True])
def test_projeto_verifica_composto_e_gera_passo_a_passo(tmp_path, frio):
    docx = pytest.importorskip("docx")
    from nucleo import relatorio_analise as R
    from nucleo.detalhes_verificacao import parcelas_norma
    pj, res = _projeto(tmp_path, frio)
    assert len(res) == 1
    r = next(iter(res.values()))
    assert r["razao"] > 0 and r["detalhes"]["norma_composto"] == (C.N14762 if frio else C.N8800)
    p = parcelas_norma(r)
    assert sum(t["valor"] for t in p["termos"]) == pytest.approx(r["razao"], rel=1e-6)
    w = R.gerar_word(pj, tmp_path / "r.docx", R.resumos(pj), aisc=res)
    texto = "\n".join(x.text for x in docx.Document(str(w)).paragraphs)
    assert "BANZO" in texto
    sm = R.gerar_smath(pj, tmp_path / "r.sm", R.resumos(pj), aisc=res)
    xml = sm.read_text(encoding="utf-8")
    assert "perfil composto" in xml and ("9.9" in xml if frio else "5.5.1.2" in xml)
