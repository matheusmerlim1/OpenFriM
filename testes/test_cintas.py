"""Link-cinta (16/dez: "permita adicionar a opção desse link funcionar como a cinta, caso seja escolhido é mostrado nos
resultados a carga aplicada nessa cinta e qual deveria ser a cinta utilizada") — núcleo, com conta à mão."""
from pathlib import Path

import numpy as np
import pytest

from nucleo import cintas as CI
from nucleo import cintas_tabela as TB
from nucleo import modelador as M
from nucleo import tabelas_sap
from nucleo.projeto import Projeto, motor_disponivel

G = 9.80665e3            # N por t de capacidade


def _mastro(tmp_path, fixacao="manilha", P=10000.0, EA=None):
    """Mastro de 4 m rotulado na base, preso no topo por duas cintas até âncoras em x = ±3 m (cinta de 5 m, 36,87° com
    a vertical); força P em +X no topo. Conta à mão: a cinta do lado −X estica, T·3/5 = P → T = 16,67 kN; a do lado
    +X fica frouxa."""
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("Pipe100STD", "A36"), SectionName="T")
    base, topo = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 4000)
    M.adicionar_barra(m, base, topo, "T")
    M.definir_apoio(m, base, (True, True, True, True, False, True))
    ks = []
    for x in (-3000.0, 3000.0):
        anc = M.adicionar_no(m, x, 0, 0)
        M.definir_apoio(m, anc, M.APOIOS["Rótula (fixo)"])
        k = M.adicionar_link(m, topo, anc, M.prop_link_para(m, [True] * 6))
        CI.definir(m, k, fixacao, EA)
        ks.append(k)
    m.padroes["DEAD"].peso_proprio = 0.0
    M.carga_nodal(m, "DEAD", topo, (P, 0, 0, 0, 0, 0))
    m.arquivo = str(tmp_path / "mastro.$2k")
    return Projeto(Path(m.arquivo), tmp_path / "trab", m), ks


def test_cinta_tracionada_e_comprimida_no_interno(tmp_path):
    p, (esq, dir_) = _mastro(tmp_path)
    r = p.rodar(p.combos[0], "1a", "interno")
    assert CI.tracao(p, r, esq) == pytest.approx(10000 * 5 / 3, rel=1e-4)
    assert CI.tracao(p, r, dir_) == pytest.approx(0.0, abs=1e-6)
    assert any("Cintas (só tração): 2 cinta(s), 2 iteração(ões) — frouxa(s): 2" in a for a in r.avisos)
    assert not any("rigidez finita" in a for a in r.avisos)            # a cinta não é o link "com mola"


@pytest.mark.parametrize("motor", ["opensees", "pynite", "code_aster"])
def test_cinta_nos_outros_motores(tmp_path, motor):
    """Os quatro motores: a cinta é uma barra sem rótula (o PyNite parava com "nó instável" na âncora rotulada quando
    a barra era rotulada nas pontas; o Code_Aster recusava AY = 0) — erros achados ao fazer, 16/dez."""
    if not motor_disponivel(motor):
        pytest.skip(f"{motor} não instalado")
    p, (esq, dir_) = _mastro(tmp_path)
    r = p.rodar(p.combos[0], "1a", motor)
    assert CI.tracao(p, r, esq) == pytest.approx(10000 * 5 / 3, rel=1e-3)
    assert CI.tracao(p, r, dir_) == pytest.approx(0.0, abs=1e-6)


def test_link_rigido_com_comprimento_roda_no_code_aster(tmp_path):
    """Regressão (16/dez): seção sem área de cisalhamento (link com comprimento, trecho rígido) dava AY = 0 e o
    Code_Aster parava com "Mauvaise définition de 'AY'"."""
    if not motor_disponivel("code_aster"):
        pytest.skip("Code_Aster não instalado")
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("Pipe100STD", "A36"), SectionName="T")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 2000, 0, 0)
    M.adicionar_barra(m, a, b, "T")
    M.definir_apoio(m, a, (True,) * 6)
    c = M.adicionar_no(m, 2000, 0, 300)
    M.adicionar_link(m, b, c, M.prop_link_para(m, [True] * 6))
    m.padroes["DEAD"].peso_proprio = 0.0
    M.carga_nodal(m, "DEAD", c, (0, 0, -1000, 0, 0, 0))
    p = Projeto(tmp_path / "x.$2k", tmp_path / "trab", m)
    d_int = p.rodar(p.combos[0], "1a", "interno").final.desloc[:, :3].min()
    d_ca = p.rodar(p.combos[0], "1a", "code_aster").final.desloc[:, :3].min()
    assert d_ca == pytest.approx(d_int, rel=1e-3)


def test_link_comum_continua_rigido_e_cinta_vira_barra(tmp_path):
    p, (esq, dir_) = _mastro(tmp_path)
    m = p.sap
    j0 = M.adicionar_no(m, 0, 500, 4000)
    k = M.adicionar_link(m, 2, j0, M.prop_link_para(m, [True] * 6))
    _, mapa = p.malha(p.combos[0])
    assert set(mapa["cintas"]) == {esq, dir_} and set(mapa["links"]) == {k}
    mod, _ = p.malha(p.combos[0])
    e = mapa["cintas"][esq][0]
    assert mod.secoes[mod.barras[e - 1].secao - 1].A * mod.materiais[0].E == pytest.approx(TB.EA_PADRAO)


def test_duas_cintas_verticais_esticadas(tmp_path):
    """Duas cintas verticais em paralelo, uma em cada ponta da barra, 6 kN em cada ponta: 6 kN em cada cinta,
    nenhuma frouxa (rigidez EA própria de 500 kN)."""
    m = M.novo_modelo()
    m.secoes["T"] = dict(M.secao_catalogo("Pipe100STD", "A36"), SectionName="T")
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 1000, 0, 0)
    M.adicionar_barra(m, a, b, "T")
    ks = []
    for j in (a, b):
        t = M.adicionar_no(m, m.juntas[j][0], 0, 2000)
        M.definir_apoio(m, t, (True,) * 6)
        k = M.adicionar_link(m, j, t, M.prop_link_para(m, [True] * 6))
        CI.definir(m, k, "manilha", 5e5)
        ks.append(k)
    M.definir_apoio(m, a, (False, True, False, False, False, False))
    M.definir_apoio(m, b, (True, True, False, True, False, True))
    m.padroes["DEAD"].peso_proprio = 0.0
    M.carga_nodal(m, "DEAD", a, (0, 0, -6000, 0, 0, 0))
    M.carga_nodal(m, "DEAD", b, (0, 0, -6000, 0, 0, 0))
    p = Projeto(tmp_path / "x.$2k", tmp_path / "trab", m)
    r = p.rodar(p.combos[0], "1a", "interno")
    assert [CI.tracao(p, r, k) for k in ks] == pytest.approx([6000, 6000], rel=1e-3)
    assert not CI.resultados(p)[0]["frouxa"]


def test_escolha_da_cor_e_fator_de_modo():
    """WLL.req = T/M; a menor capacidade ≥ WLL.req. 15 kN reta (M = 1): req 15 kN ≤ 19,61 kN → verde 2 t, FU 0,765.
    16 kN enforcada (M = 0,8): req 20 kN > 19,61 kN → amarela 3 t. 1 t exata reta → violeta."""
    r = CI.recomendar(15e3, "manilha")
    assert (r["cor"], r["cap"], r["M"]) == ("Verde", 2.0, 1.0) and r["FU"] == pytest.approx(15 / 19.6133, rel=1e-6)
    r = CI.recomendar(16e3, "enforcada")
    assert r["M"] == 0.8 and r["wll_req"] == pytest.approx(20e3) and (r["cor"], r["cap"]) == ("Amarela", 3.0)
    assert CI.recomendar(15e3, "enforcada")["cor"] == "Verde"                    # 18,75 kN ≤ 19,61 kN
    assert CI.recomendar(1 * G, "manilha")["cor"] == "Violeta"
    assert [CI.recomendar(c * G, "manilha")["cor"] for c in (4, 5, 6, 7, 10)] == \
        ["Cinza", "Vermelha", "Marrom", "Azul", "Laranja"]
    r = CI.recomendar(10.5 * G, "manilha")
    assert r["especial"] and r["cor"] is None and "cinta especial ou mais de uma" in CI.texto_cinta(r)
    with pytest.raises(ValueError):
        CI.fator_modo("laço duplo")


def test_comprimento_comercial_arredonda_para_cima():
    assert CI.comprimento_comercial(5000) == 5.0
    assert CI.comprimento_comercial(5001) == 5.5
    assert CI.comprimento_comercial(1499) == 1.5
    assert CI.comprimento_comercial(300) == TB.COMPRIMENTO_MINIMO


def test_resultados_tabela_e_enforcada(tmp_path):
    """Enforcada: T = 16,67 kN → req = 20,83 kN → amarela 3 t; L = 5 m; 36,87° com a vertical; comercial 5,0 m."""
    p, (esq, dir_) = _mastro(tmp_path, "enforcada")
    p.rodar(p.combos[0], "1a", "interno")
    r1, r2 = CI.resultados(p)
    assert r1["T"] == pytest.approx(16666.7, rel=1e-4) and r1["combo"] == p.combos[0] and not r1["frouxa"]
    assert r1["L"] == pytest.approx(5000) and r1["angulo"] == pytest.approx(36.8699, abs=1e-3)
    assert (r1["cor"], r1["comercial"]) == ("Amarela", 5.0) and r1["wll_req"] == pytest.approx(16666.7 / 0.8, rel=1e-4)
    assert r2["frouxa"] == [p.combos[0]]
    nome, cols, lin = CI.tabela(p)
    assert nome == "Cintas" and len(lin) == 2 and all(len(x) == len(cols) for x in lin)
    assert lin[0][cols.index("Cinta recomendada")] == "Amarela 3 t" and lin[1][cols.index("Frouxa (comprimida) em")] == "DEAD"
    assert "Cintas" in [t[0] for t in tabelas_sap.todas(p)]


def test_unidades_tf_no_log_e_na_tabela(tmp_path):
    from nucleo.grafico import OpcoesGrafico
    from nucleo.unidades import converter_tabela
    p, _ = _mastro(tmp_path)
    p.rodar(p.combos[0], "1a", "interno")
    opc = OpcoesGrafico(un_forca="tf")
    linhas = CI.linhas_log(p, None, opc)
    assert "T k,máx = 1.7 tf" in linhas[0] and "Verde 2 t" in linhas[0] and "fabricante" in linhas[-1]
    _, cols, lin = converter_tabela(CI.tabela(p), opc)
    assert lin[0][cols.index("T k,máx (tf)")] == pytest.approx(16.6667 / 9.80665, rel=1e-4)


def test_gravar_abrir_e_hook_do_sap2000(tmp_path):
    p, (esq, dir_) = _mastro(tmp_path, "enforcada", EA=8e5)
    arq = tmp_path / "m.$2k"
    M.escrever_s2k(p.sap, arq)
    txt = arq.read_text(encoding="utf-8")
    assert "LINK PROPERTY DEFINITIONS 06 - HOOK" in txt and "LinkType=Hook" in txt
    assert "TransK=160" in txt                                          # EA/L = 800 000 N / 5 000 mm
    m2 = Projeto.abrir(arq).sap
    assert CI.cintas(m2) == [esq, dir_] and m2.links[esq]["cinta"] == {"fixacao": "enforcada", "EA": 8e5}
    assert m2.links[esq]["prop"] == CI.PROP and not any(k.startswith("CINTA_") for k in m2.props_link)
    assert not any("Hook" in a for a in m2.avisos)
    limpo = tmp_path / "sap.s2k"                                         # cópia só para o SAP2000
    M.exportar_sap(p.sap, limpo)
    assert CI.TABELA not in limpo.read_text(encoding="utf-8")
    m3 = Projeto.abrir(limpo).sap                                        # sem a tabela própria: link Hook comum
    assert not CI.cintas(m3) and m3.props_link["CINTA_1"]["gdl"][0] == pytest.approx(160.0)
    assert "Hook" in CI.aviso_sap(p.sap) and CI.aviso_sap(m3) is None


def test_cinta_precisa_de_comprimento():
    m = M.novo_modelo()
    a, b = M.adicionar_no(m, 0, 0, 0), M.adicionar_no(m, 0, 0, 50.0)
    m.juntas[b] = np.array([0.0, 0.0, 0.0])                              # dois nós no mesmo lugar
    k = M.adicionar_link(m, a, b, M.prop_link_para(m, [True] * 6))
    with pytest.raises(ValueError, match="pontos afastados"):
        CI.definir(m, k)
    c = M.adicionar_no(m, 0, 0, 1000)
    k2 = M.adicionar_link(m, a, c, M.prop_link_para(m, [True] * 6))
    with pytest.raises(ValueError):
        CI.definir(m, k2, EA=0)
    CI.definir(m, k2)
    CI.tirar(m, k2)
    assert not CI.cintas(m) and np.isclose(CI.angulo_vertical(m, k2), 0.0)


def test_quadro_cintas_no_relatorio_word(tmp_path):
    docx = pytest.importorskip("docx")
    from nucleo.relatorio_analise import _cintas_word
    p, _ = _mastro(tmp_path, "enforcada")
    p.rodar(p.combos[0], "1a", "interno")
    d = docx.Document()
    _cintas_word(p, d)
    txt = "\n".join(c.text for t in d.tables for row in t.rows for c in row.cells)
    assert "Amarela 3 t" in txt and "Cintas" in d.paragraphs[0].text and "protetor de canto" in d.paragraphs[-1].text


def test_tk_so_de_combinacao_caracteristica_e_td(tmp_path):
    """Regressão (16/dez): ENU (aco None, já majorada ×1,5) entrava como característica e a T k saía majorada.
    T k vem só da ENK; T d da ENU; sem combinação de cálculo, T d = γF·T k."""
    p, (esq, _) = _mastro(tmp_path, "enforcada")
    m = p.sap
    m.combos["ENU01"] = {"tipo": "Linear Add", "aco": None, "casos": [("DEAD", 1.5)]}
    m.combos["ENK01"] = {"tipo": "Linear Add", "aco": None, "casos": [("DEAD", 1.0)]}
    for c in ("ENU01", "ENK01"):
        p.rodar(c, "1a", "interno")
    assert CI.de_calculo(m, "ENU01") and not CI.de_calculo(m, "ENK01")
    r = next(x for x in CI.resultados(p) if x["link"] == esq)
    assert r["T"] == pytest.approx(16666.7, rel=1e-4) and r["combo"] == "ENK01" and not r["so_resistencia"]
    assert r["T_d"] == pytest.approx(1.5 * 16666.7, rel=1e-4) and r["combo_d"] == "ENU01"
    so_k = next(x for x in CI.resultados(p, [p.rodadas[("ENK01", "1a")]]) if x["link"] == esq)
    assert so_k["T_d"] == pytest.approx(CI.GAMA_F * so_k["T"]) and so_k["combo_d"] == "ENK01"
    so_u = next(x for x in CI.resultados(p, [p.rodadas[("ENU01", "1a")]]) if x["link"] == esq)
    assert so_u["so_resistencia"] and so_u["T"] == pytest.approx(1.5 * 16666.7, rel=1e-4)
